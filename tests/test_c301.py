"""Test the chunmi.cooker.c301, which provides the same as the chunmi.cooker.eh3."""

from homeassistant.core import HomeAssistant

from custom_components.xiaomi_miio_cooker.devices import COOKERS

from .conftest import MODEL_C301, MODEL_EH3, FakeCooker
from .test_controls import START, STOP, press, select, sent_profile, setup, value
from .test_wy import MENU_ID, NO_PAN_FLAG, SENSOR, STATUS, sent_actions


def test_mapping() -> None:
    """Test the model is part of its own mapping."""
    c301, eh3 = COOKERS[MODEL_C301], COOKERS[MODEL_EH3]
    assert c301._mappings == {MODEL_C301: eh3._mappings[MODEL_EH3]}


async def test_start_and_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the profile of 176 bytes is sent and cooking can be stopped."""
    await setup(hass, cooker, MODEL_C301)
    await select(hass, "extra_quick_rice")
    await press(hass, START)
    profile = sent_profile(cooker)
    assert len(profile) == 176
    assert profile[6] == 1

    cooker.sent.clear()
    await press(hass, STOP)
    assert sent_actions(cooker) == [(3, 2)]


async def test_boiling_water(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test boiling water isn't shown as a missing pot."""
    cooker.wy_properties.update({STATUS: 2, MENU_ID: 8, NO_PAN_FLAG: True})
    await setup(hass, cooker, MODEL_C301)
    assert value(hass, f"{SENSOR}error") == "none"
    assert value(hass, f"{SENSOR}program") == "instant_noodles"
