"""Services of the Xiaomi Miio Cooker integration."""

import asyncio
from collections.abc import Callable
from typing import Any

from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
import homeassistant.helpers.config_validation as cv
from homeassistant.util import dt as dt_util
from miio import DeviceException
import probatio as vol

from .const import DOMAIN
from .coordinator import XiaomiCookerCoordinator
from .devices.chunmi.cooker.interface import Feature, Mode
from .devices.chunmi.cooker.profile import (
    FIRST_FAVORITE_ID,
    MINUTES_PER_DAY,
    CookerException,
    CookingProfile,
)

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
                if device is not None and entry.entry_id == device.config_entry_id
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


def _parse_profile(
    coordinator: XiaomiCookerCoordinator, call: ServiceCall
) -> CookingProfile:
    """Return the validated profile."""
    try:
        return coordinator.cooker.parse_profile(call.data[ATTR_PROFILE])
    except CookerException as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_profile",
            translation_placeholders={
                "cooker": coordinator.config_entry.title,
                "error": str(err),
            },
        ) from err


def _build_profile(coordinator: XiaomiCookerCoordinator, call: ServiceCall) -> str:
    """Return the validated profile including the options."""
    profile = _parse_profile(coordinator, call)
    try:
        profile.apply_options(
            call.data.get(ATTR_DURATION),
            call.data.get(ATTR_SCHEDULE),
            call.data.get(ATTR_AUTO_KEEP_WARM),
            now=dt_util.now(),
        )
    except CookerException as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_option",
            translation_placeholders={
                "cooker": coordinator.config_entry.title,
                "error": str(err),
            },
        ) from err
    return profile.to_hex()


async def _async_send(
    coordinator: XiaomiCookerCoordinator, command: Callable[..., None], *args: Any
) -> str | None:
    """Send a command, refresh the state and return the error if it fails."""
    try:
        await coordinator.hass.async_add_executor_job(command, *args)
    except DeviceException as err:
        return f"{coordinator.config_entry.title} ({coordinator.cooker.ip}): {err}"
    # Not debounced to show the result immediately
    await coordinator.async_refresh()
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
    profiles = [_build_profile(coordinator, call) for coordinator in coordinators]
    _raise_on_errors(
        [
            await _async_send(coordinator, coordinator.cooker.start, profile)
            for coordinator, profile in zip(coordinators, profiles, strict=True)
        ]
    )


async def _async_stop(call: ServiceCall) -> None:
    """Stop cooking."""
    # An unreachable cooker must not delay or prevent stopping the others
    _raise_on_errors(
        await asyncio.gather(
            *(
                _async_send(coordinator, coordinator.cooker.stop)
                for coordinator in _get_coordinators(call)
            )
        )
    )


async def _async_set_favorite(call: ServiceCall) -> None:
    """Store a recipe as favorite. Cooking isn't started."""
    coordinators = _get_selected_coordinators(call)
    for coordinator in coordinators:
        # A cooker doesn't respond to the command unless it's idle
        if (
            Feature.FAVORITE not in coordinator.cooker.features
            or coordinator.data.status.mode != Mode.WAITING
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="favorite_not_changeable",
                translation_placeholders={"cooker": coordinator.config_entry.title},
            )

    profile = _parse_profile(coordinators[0], call)
    if profile.recipe_id < FIRST_FAVORITE_ID:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_favorite",
            translation_placeholders={"recipe_id": str(profile.recipe_id)},
        )

    _raise_on_errors(
        [
            await _async_send(coordinator, coordinator.cooker.set_favorite, profile)
            for coordinator in coordinators
        ]
    )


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
