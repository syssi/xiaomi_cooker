"""Diagnostics of the Xiaomi Miio Cooker integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_TOKEN, CONF_UNIQUE_ID
from homeassistant.core import HomeAssistant

from .coordinator import XiaomiCookerConfigEntry

# The MAC address is part of the unique id and of the discovery keys
TO_REDACT = {CONF_HOST, CONF_TOKEN, CONF_UNIQUE_ID, "discovery_keys"}
# The remaining values describe the network of the user
DEVICE_INFO = ("model", "fw_ver", "mcu_fw_ver", "wifi_fw_ver", "hw_ver")


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: XiaomiCookerConfigEntry
) -> dict[str, Any]:
    """Return the state as reported by the cooker."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "device_info": {
            key: coordinator.device_info.raw.get(key) for key in DEVICE_INFO
        },
        "features": sorted(feature.name for feature in coordinator.cooker.features),
        "last_update_success": coordinator.last_update_success,
        "status": vars(coordinator.data.status),
        "temperature_history": coordinator.data.temperature_history,
    }
