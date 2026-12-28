"""Support for the Xiaomi rice cookers."""

from datetime import datetime
from typing import Any

from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.core import HassJob, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .const import CONF_MODEL, DEFAULT_NAME, DOMAIN, PLATFORMS, SUPPORTED_MODELS
from .coordinator import XiaomiCookerConfigEntry, XiaomiCookerCoordinator
from .services import async_setup_services

IMPORT_RETRY_INTERVAL = 60
ISSUE_IMPORT_FAILED = "deprecated_yaml_import_failed"

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_TOKEN): vol.All(
                    cv.string, vol.Length(min=32, max=32)
                ),
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
                vol.Optional(CONF_MODEL): vol.In(SUPPORTED_MODELS),
                vol.Optional(CONF_SCAN_INTERVAL): cv.time_period,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services and import the YAML configuration."""
    async_setup_services(hass)

    if DOMAIN in config:
        hass.async_create_task(_async_import_yaml(hass, config[DOMAIN]))

    return True


async def _async_import_yaml(hass: HomeAssistant, config: dict[str, Any]) -> None:
    """Import the YAML configuration and inform the user."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_IMPORT}, data=config
    )
    reason = result.get("reason")

    if result["type"] is FlowResultType.ABORT and reason != "already_configured":
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_IMPORT_FAILED,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=f"{ISSUE_IMPORT_FAILED}_{reason}",
            translation_placeholders={"host": config[CONF_HOST]},
        )

        if reason == "cannot_connect":

            async def _async_retry(_now: datetime) -> None:
                await _async_import_yaml(hass, config)

            # The cooker is probably unplugged
            async_call_later(
                hass,
                IMPORT_RETRY_INTERVAL,
                HassJob(_async_retry, cancel_on_shutdown=True),
            )
        return

    ir.async_delete_issue(hass, DOMAIN, ISSUE_IMPORT_FAILED)
    ir.async_create_issue(
        hass,
        HOMEASSISTANT_DOMAIN,
        f"deprecated_yaml_{DOMAIN}",
        is_fixable=False,
        issue_domain=DOMAIN,
        severity=ir.IssueSeverity.WARNING,
        translation_key="deprecated_yaml",
        translation_placeholders={
            "domain": DOMAIN,
            "integration_title": DEFAULT_NAME,
        },
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: XiaomiCookerConfigEntry
) -> bool:
    """Set up a cooker from a config entry."""
    coordinator = XiaomiCookerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Registered at the end because the firmware versions are stored during the setup
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def _async_reload_entry(
    hass: HomeAssistant, entry: XiaomiCookerConfigEntry
) -> None:
    """Apply changed options and recipes."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: XiaomiCookerConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
