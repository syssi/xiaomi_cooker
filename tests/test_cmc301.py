"""Test the differences between the xiaomi.cooker.cmc301 and the chunmi.cooker.eh3."""

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.devices.xiaomi.cooker.cmc301 import Cmc301

from .conftest import HOST, MODEL_CMC301, TOKEN, FakeCooker, build_device_error
from .test_controls import START, STOP, press, select, select_taste, sent_profile
from .test_controls import setup as setup_model
from .test_controls import value as state
from .test_device_settings import DISPLAY_ALWAYS_ON, change
from .test_wy import SENSOR, sent_actions

STATUS = (2, 1)
FAULT = (2, 2)
RECIPE_ID = (2, 19)
LEFT_TIME = (2, 21)
HISTORY = (2, 28)
REMOTE_CONTROLLABLE = (7, 1)
CANCEL_COOKING = (2, 2)
START_COOKING = (2, 6)
SET_SETTING = (6, 1)
GET_SETTING = (6, 2)


@pytest.fixture(autouse=True)
def confirmation_delay() -> Generator[None]:
    """Don't wait before a program is started."""
    with patch("custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy.time"):
        yield


async def setup(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Set up the cooker."""
    await setup_model(hass, cooker, MODEL_CMC301)


@pytest.mark.parametrize(
    ("status", "recipe_id", "remaining"),
    [
        (1, 2, 0),
        (2, 2, 35),
        (3, 2, 35),
        # Kept warm after cooking
        (4, 2, 0),
        # The program keep warm. The remaining time is reported.
        (4, 4, 35),
        (2, 4, 35),
        (7, 2, 0),
    ],
)
async def test_remaining(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    recipe_id: int,
    remaining: int,
) -> None:
    """Test the remaining time."""
    cooker.cmc301_properties.update(
        {STATUS: status, RECIPE_ID: recipe_id, LEFT_TIME: 2159}
    )
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}remaining") == str(remaining)


@pytest.mark.parametrize(
    ("fault", "error"),
    [
        (0, "none"),
        (5, "top_sensor_failure"),
        (6, "bottom_sensor_failure"),
        (7, "communication_failure"),
        (1, "Error 1"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, fault: int, error: str
) -> None:
    """Test the reason of a failure."""
    cooker.cmc301_properties[FAULT] = fault
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}error") == error


@pytest.mark.parametrize(
    ("status", "recipe_id", "history", "temperature"),
    [
        (2, 1, "0000191eaa2d", "45"),
        (2, 2, "0000191eaa2d", "45"),
        (2, 2, "", STATE_UNKNOWN),
        (2, 2, "?", STATE_UNKNOWN),
        (2, 2, None, STATE_UNKNOWN),
        (2, 3, "0000191eaa2d", "45"),
        # Recorded at a real cooker, which was still waiting for the delayed start
        (3, 3, "", STATE_UNKNOWN),
        (3, 3, "1a", STATE_UNKNOWN),
        (3, 3, "1a1a1a", "26"),
        (3, 2, "1a1a1a1a1a", "26"),
        (4, 2, "0000191eaa2d", STATE_UNKNOWN),
        (1, 2, "0000191eaa2d", STATE_UNKNOWN),
    ],
)
async def test_temperature(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    recipe_id: int,
    history: str | None,
    temperature: str,
) -> None:
    """Test the history is a property instead of the result of an action."""
    cooker.cmc301_properties.update(
        {STATUS: status, RECIPE_ID: recipe_id, HISTORY: history}
    )
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}temperature") == temperature


@pytest.mark.parametrize(
    ("status", "recipe_id", "phase", "taste"),
    [
        (2, 2, "1", "1"),
        # The stages of the program are unknown
        (2, 3, STATE_UNKNOWN, "1"),
        (3, 2, STATE_UNKNOWN, STATE_UNKNOWN),
    ],
)
async def test_stage(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    recipe_id: int,
    phase: str,
    taste: str,
) -> None:
    """Test the stage is known while cooking rice only."""
    cooker.cmc301_properties.update({STATUS: status, RECIPE_ID: recipe_id})
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}program_phase_id") == phase
    assert state(hass, f"{SENSOR}taste") == taste


async def test_start_and_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the actions."""
    await setup(hass, cooker)
    await select(hass, "fine_rice")
    await select_taste(hass, "rigid")
    await press(hass, START)
    assert sent_actions(cooker) == [START_COOKING]
    profile = sent_profile(cooker)
    assert len(profile) == 176
    assert (profile[6], profile[19]) == (2, 2)

    cooker.sent.clear()
    cooker.cmc301_properties[STATUS] = 2
    await press(hass, STOP)
    assert CANCEL_COOKING in sent_actions(cooker)


async def test_disabled_remote_control(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test nothing is started if the remote control is disabled."""
    cooker.cmc301_properties[REMOTE_CONTROLLABLE] = False
    await setup(hass, cooker)
    with pytest.raises(HomeAssistantError, match="remote control is disabled"):
        await press(hass, START)
    assert not cooker.sent


async def test_unknown_remote_control(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test cooking is started if the cooker doesn't report the remote control."""
    del cooker.cmc301_properties[REMOTE_CONTROLLABLE]
    await setup(hass, cooker)
    await press(hass, START)
    assert sent_actions(cooker) == [START_COOKING]


@pytest.mark.parametrize(
    ("error", "is_raised"),
    [(build_device_error(-4003), False), (DeviceException("No response"), True)],
)
def test_request_property(error: Exception, is_raised: bool) -> None:
    """Test a rejected request is ignored but a missing connection isn't."""
    device = Cmc301(HOST, TOKEN)
    with patch.object(device, "get_property_by", side_effect=error):
        if is_raised:
            with pytest.raises(DeviceException, match="No response"):
                device._request_property(*HISTORY)
        else:
            assert device._request_property(*HISTORY) is None


async def test_display_always_on(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the other settings are retained."""
    results: dict[int, Any] = {1: "00050101"}
    cooker.wy_results[GET_SETTING] = results
    await setup(hass, cooker)
    assert state(hass, DISPLAY_ALWAYS_ON) == "off"
    await change(hass, DISPLAY_ALWAYS_ON, "on")
    assert sent_actions(cooker) == [SET_SETTING]
    assert cooker.sent[0][1]["in"] == [{"piid": 1, "value": "01050101"}]
