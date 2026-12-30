"""Test the differences between the chunmi.cooker.eh3 and the chunmi.cooker.wy3."""

from collections.abc import Generator
from unittest.mock import patch

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.eh3 import (
    Eh3,
    Eh3Profile,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy4 import Wy4

from .conftest import MODEL_EH3, FakeCooker
from .test_controls import START, TASTE, press, select, select_taste, sent_profile
from .test_controls import setup as setup_model
from .test_controls import value as state
from .test_device_settings import DISPLAY_ALWAYS_ON, change
from .test_services import start
from .test_wy import (
    FAULT,
    GET_SETTING,
    MENU_ID,
    NO_PAN_FLAG,
    NOW,
    SENSOR,
    SET_SETTING,
    STATUS,
    sent_actions,
)


@pytest.fixture(autouse=True)
def confirmation_delay() -> Generator[None]:
    """Don't wait before a program is started."""
    with patch("custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy.time"):
        yield


async def setup(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Set up the cooker."""
    await setup_model(hass, cooker, MODEL_EH3)


@pytest.mark.parametrize(
    ("fault", "error"),
    [
        (0, "none"),
        (1, "high_voltage"),
        (2, "low_voltage"),
        (3, "pot_too_hot"),
        (4, "lid_too_hot"),
        (5, "top_sensor_failure"),
        (6, "bottom_sensor_failure"),
        (7, "communication_failure"),
        (8, "Error 8"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, fault: int, error: str
) -> None:
    """Test the numbers differ from the ones of the chunmi.cooker.wy3."""
    cooker.wy_properties[FAULT] = fault
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}error") == error


async def test_boiling_water(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test boiling water isn't shown as a missing pot."""
    cooker.wy_properties.update({STATUS: 2, NO_PAN_FLAG: True})
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}error") == "none"
    requested = [
        (item["siid"], item["piid"])
        for command, parameters in cooker.requests
        if command == "get_properties"
        for item in parameters
    ]
    assert STATUS in requested
    assert NO_PAN_FLAG not in requested


@pytest.mark.parametrize(
    ("menu_id", "program"),
    [(1, "extra_quick_rice"), (2, "fine_rice"), (5, "stew"), (99, "Recipe 99")],
)
async def test_program(
    hass: HomeAssistant, cooker: FakeCooker, menu_id: int, program: str
) -> None:
    """Test the recipe ids of the programs."""
    cooker.wy_properties[MENU_ID] = menu_id
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}program") == program


@pytest.mark.parametrize(
    ("program", "recipe_id", "position", "flags"),
    [
        # Belong to the menu of the cooker
        ("extra_quick_rice", 1, 0, 0xE1),
        ("fine_rice", 2, 1, 0xE1),
        ("keep_warm", 4, 3, 0x0C),
        # The recipe which is stored at the cooker isn't replaced
        ("stew", 5, 5, 0x67),
        ("brown_rice", 13, 5, 0x61),
    ],
)
async def test_position(
    hass: HomeAssistant,
    cooker: FakeCooker,
    program: str,
    recipe_id: int,
    position: int,
    flags: int,
) -> None:
    """Test the position at the menu and the favorite flag of the sent profile."""
    await setup(hass, cooker)
    await select(hass, program)
    await press(hass, START)
    profile = sent_profile(cooker)
    assert len(profile) == 176
    assert (profile[2], profile[6], profile[7]) == (position, recipe_id, flags)


async def test_taste(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the taste of the program fine rice, which has got the recipe id 2."""
    await setup(hass, cooker)
    await select(hass, "fine_rice")
    for taste, number in (("soft", 0), ("moderate", 1), ("rigid", 2)):
        cooker.sent.clear()
        await select_taste(hass, taste)
        await press(hass, START)
        assert sent_profile(cooker)[19] == number

    await select(hass, "extra_quick_rice")
    assert state(hass, TASTE) == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("program", "delay", "hours", "minutes"),
    [
        ("fine_rice", 60, 2, 0),
        # 40 instead of 28 minutes cooking if the start is delayed
        ("extra_quick_rice", 60, 1, 40),
        ("extra_quick_rice", 1, 0, 41),
        ("extra_quick_rice", 1399, 23, 59),
    ],
)
def test_schedule(program: str, delay: int, hours: int, minutes: int) -> None:
    """Test the minutes until the meal is ready are sent."""
    profile = Eh3Profile(Eh3.programs[program])
    duration = profile.duration
    profile.set_schedule(delay, NOW)
    # Auto keep warm and the duration are retained
    data = bytes.fromhex(profile.to_hex())
    assert data[14:16] == bytes([0x80 | hours, 0x80 | minutes])
    assert profile.duration == duration


def test_rejected_schedule() -> None:
    """Test the longer duration is part of the limit."""
    with pytest.raises(CookerException, match="24 hours"):
        Eh3Profile(Eh3.programs["extra_quick_rice"]).set_schedule(1400, NOW)
    with pytest.raises(CookerException, match="schedule"):
        Eh3Profile(Eh3.programs["yogurt"]).set_schedule(60, NOW)


async def test_profile_of_another_model(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the profiles of the chunmi.cooker.wy4 are rejected."""
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError, match="length of 133 bytes"):
        await start(hass, profile=Wy4.programs["congee"])
    assert not cooker.sent


async def test_display_always_on(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the last byte, which is used by this model, is retained."""
    cooker.wy_results[GET_SETTING] = {12: "00050101"}
    await setup(hass, cooker)
    await change(hass, DISPLAY_ALWAYS_ON, "on")
    assert sent_actions(cooker) == [SET_SETTING]
    assert cooker.sent[0][1]["in"] == [{"piid": 12, "value": "01050101"}]
