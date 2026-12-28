"""Test the icons."""

import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

import custom_components.xiaomi_miio_cooker as integration
from custom_components.xiaomi_miio_cooker.const import SUPPORTED_MODELS

from .conftest import FakeCooker
from .test_controls import setup

ICONS = json.loads((Path(integration.__file__).parent / "icons.json").read_text())


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_icons(
    hass: HomeAssistant,
    cooker: FakeCooker,
    entity_registry: er.EntityRegistry,
    model: str,
) -> None:
    """Test each entity has got an icon unless its device class provides one."""
    entry = await setup(hass, cooker, model)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        icons = ICONS["entity"].get(entity.domain, {})
        assert entity.translation_key in icons or entity.original_device_class
