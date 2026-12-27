"""Services of the Xiaomi Miio Cooker integration."""

import asyncio
from binascii import crc_hqx
from collections.abc import Callable
import logging
from typing import Any

from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
import homeassistant.helpers.config_validation as cv
from miio import Cooker, DeviceException
from miio.cooker import CookerException, OperationMode
import voluptuous as vol

from .const import DOMAIN
from .cooker_multi import MODEL_MULTI
from .cooking_profile import FIRST_FAVORITE_ID, MINUTES_PER_DAY, CookerProfile
from .coordinator import XiaomiCookerCoordinator

_LOGGER = logging.getLogger(__name__)

ATTR_PROFILE = "profile"
ATTR_DURATION = "duration"
ATTR_SCHEDULE = "schedule"
ATTR_AUTO_KEEP_WARM = "auto_keep_warm"

SERVICE_START = "start"
SERVICE_STOP = "stop"
SERVICE_SET_FAVORITE = "set_favorite"

DEVICE_SCHEMA: dict[vol.Marker, Any] = {
    vol.Optional(ATTR_DEVICE_ID): vol.All(
        cv.ensure_list, vol.Length(min=1), [cv.string]
    ),
}
SERVICE_SCHEMA_START = vol.Schema(
    {
        **DEVICE_SCHEMA,
        vol.Required(ATTR_PROFILE): cv.string,
        vol.Optional(ATTR_DURATION): cv.positive_int,
        vol.Optional(ATTR_SCHEDULE): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=MINUTES_PER_DAY)
        ),
        vol.Optional(ATTR_AUTO_KEEP_WARM): cv.boolean,
    }
)
SERVICE_SCHEMA_STOP = vol.Schema(DEVICE_SCHEMA)
SERVICE_SCHEMA_SET_FAVORITE = vol.Schema(
    {**DEVICE_SCHEMA, vol.Required(ATTR_PROFILE): cv.string}
)


def correct_checksum(profile: str) -> str:
    """Return the profile with a valid checksum.

    The last two bytes are the CRC-16/XMODEM of the profile.
    """
    try:
        data = bytes.fromhex(profile)
    except ValueError:
        # Malformed profiles are rejected by python-miio
        return profile

    checksum = crc_hqx(data[:-2], 0)
    if checksum == int.from_bytes(data[-2:], "big"):
        return profile

    _LOGGER.warning(
        "The checksum of the cooking profile is invalid and will be corrected. "
        "Please make sure the profile is complete and unaltered"
    )
    return f"{profile[:-4]}{checksum:04X}"


def _get_coordinators(call: ServiceCall) -> list[XiaomiCookerCoordinator]:
    """Return the coordinators of the selected cookers or of all cookers."""
    entries = call.hass.config_entries.async_loaded_entries(DOMAIN)
    if ATTR_DEVICE_ID not in call.data:
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_cooker_found"
            )
        return [entry.runtime_data for entry in entries]

    device_registry = dr.async_get(call.hass)
    coordinators = []
    for device_id in dict.fromkeys(call.data[ATTR_DEVICE_ID]):
        device = device_registry.async_get(device_id)
        entry = next(
            (
                entry
                for entry in entries
                if device is not None and entry.entry_id in device.config_entries
            ),
            None,
        )
        if entry is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_device",
                translation_placeholders={"device_id": device_id},
            )
        coordinators.append(entry.runtime_data)

    return coordinators


def _get_selected_coordinators(call: ServiceCall) -> list[XiaomiCookerCoordinator]:
    """Return the coordinators. The cooker must be selected if there are multiple."""
    coordinators = _get_coordinators(call)
    if len(coordinators) > 1 and ATTR_DEVICE_ID not in call.data:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="device_required"
        )
    return coordinators


def _prepare_arguments(model: str, call: ServiceCall) -> tuple[Any, ...]:
    """Return the validated arguments of the start command."""
    profile = call.data[ATTR_PROFILE]
    options = (
        call.data.get(ATTR_DURATION),
        call.data.get(ATTR_SCHEDULE),
        call.data.get(ATTR_AUTO_KEEP_WARM),
    )

    if model == MODEL_MULTI:
        return (profile, *options)

    profile = correct_checksum(profile)
    if any(option is not None for option in options):
        cooker_profile = CookerProfile(profile)
        cooker_profile.apply_options(*options)
        profile = cooker_profile.to_hex()
    return (profile,)


async def _async_send(
    coordinator: XiaomiCookerCoordinator, command: Callable[..., None], *args: Any
) -> str | None:
    """Send a command and return the error if the cooker doesn't respond."""
    try:
        await coordinator.hass.async_add_executor_job(command, *args)
    except CookerException:
        # Invalid profile
        raise
    except DeviceException as err:
        return f"{coordinator.config_entry.title} ({coordinator.cooker.ip}): {err}"
    return None


def _raise_on_errors(results: list[str | None]) -> None:
    """Report the failed cookers after all cookers were processed."""
    if errors := [error for error in results if error is not None]:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"errors": ", ".join(errors)},
        )


async def _async_start(call: ServiceCall) -> None:
    """Start cooking."""
    coordinators = _get_selected_coordinators(call)

    # Don't start any cooker if the options are invalid
    arguments = [
        _prepare_arguments(coordinator.model, call) for coordinator in coordinators
    ]
    _raise_on_errors(
        [
            await _async_send(coordinator, coordinator.start_cooking, *args)
            for coordinator, args in zip(coordinators, arguments, strict=True)
        ]
    )


async def _async_stop(call: ServiceCall) -> None:
    """Stop cooking."""
    # An unreachable cooker must not delay or prevent stopping the others
    _raise_on_errors(
        await asyncio.gather(
            *(
                _async_send(coordinator, coordinator.stop_cooking)
                for coordinator in _get_coordinators(call)
            )
        )
    )


async def _async_set_favorite(call: ServiceCall) -> None:
    """Assign a recipe to the favorite button. Cooking isn't started."""
    coordinators = _get_selected_coordinators(call)
    for coordinator in coordinators:
        # The eh1 has no favorite. The others don't respond unless they are idle.
        if (
            coordinator.model == MODEL_MULTI
            or coordinator.data.mode != OperationMode.Waiting
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="favorite_not_changeable",
                translation_placeholders={"cooker": coordinator.config_entry.title},
            )

    profile = CookerProfile(correct_checksum(call.data[ATTR_PROFILE]))
    if profile.recipe_id < FIRST_FAVORITE_ID:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_favorite",
            translation_placeholders={"recipe_id": str(profile.recipe_id)},
        )
    profile.mark_as_favorite()

    results = []
    for coordinator in coordinators:
        assert isinstance(coordinator.cooker, Cooker)
        results.append(
            await _async_send(
                coordinator, coordinator.cooker.set_menu, profile.to_hex()
            )
        )
        await coordinator.async_refresh()
    _raise_on_errors(results)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the services."""
    hass.services.async_register(
        DOMAIN, SERVICE_START, _async_start, schema=SERVICE_SCHEMA_START
    )
    hass.services.async_register(
        DOMAIN, SERVICE_STOP, _async_stop, schema=SERVICE_SCHEMA_STOP
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_FAVORITE,
        _async_set_favorite,
        schema=SERVICE_SCHEMA_SET_FAVORITE,
    )
