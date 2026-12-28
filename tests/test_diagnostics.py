"""Test the diagnostics."""

import json

from homeassistant.core import HomeAssistant
import pytest

from custom_components.xiaomi_miio_cooker.const import SUPPORTED_MODELS
from custom_components.xiaomi_miio_cooker.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import HOST, IDLE, MAC, TOKEN, UNIQUE_ID, FakeCooker
from .test_controls import setup


async def test_diagnostics(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the values reported by the cooker are provided."""
    entry = await setup(hass, cooker)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["device_info"] == {
        "model": "chunmi.cooker.normal2",
        "fw_ver": "1.2.8",
        "mcu_fw_ver": "0026",
        "wifi_fw_ver": None,
        "hw_ver": "ESP8266",
    }
    assert "FAVORITE" in diagnostics["features"]
    assert list(diagnostics["status"]["data"].values()) == IDLE
    assert diagnostics["last_update_success"]


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_no_sensitive_data(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the token and the addresses are removed at all models."""
    entry = await setup(hass, cooker, model)
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    for sensitive in (TOKEN, HOST, MAC, UNIQUE_ID, MAC.replace(":", "")):
        assert sensitive.lower() not in text.lower()
