"""Test the chunmi.ihcooker.v1."""

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.ihcooker.v1 import (
    IhCookerV1Status,
)

from .conftest import IHCOOKER_V1_IDLE, MODEL_IHCOOKER_V1, FakeCooker
from .test_controls import STOP, press, setup, value
from .test_services import RICE, start

SENSOR = "sensor.xiaomi_miio_cooker_"
MENU = IHCOOKER_V1_IDLE[1]
ACTION = "033c14083c"
# Duration 1:30, recipe 1:10, timer 0:25, pause 2:30
TIME = "011e010a0019021e"


def build_response(func: str, action: str = ACTION, time: str = TIME) -> list[str]:
    """Return the response of a cooker in another mode."""
    return [func, MENU, action, time, *IHCOOKER_V1_IDLE[4:]]


@pytest.mark.parametrize(
    ("func", "mode", "is_idle", "remaining"),
    [
        ("waiting", "Waiting", True, 0),
        ("running", "Running", False, 70),
        ("timing", "Timing", False, 25),
        ("pause", "Pause", False, 70),
        ("pause_time", "PauseTime", False, 25),
        ("set02", "set02", False, 70),
        ("set03", "set03", False, 70),
        ("finish", "Finish", True, 0),
        ("shutdown", "Shutdown", True, 0),
        ("unknown", "unknown", False, 70),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    func: str,
    mode: str,
    is_idle: bool,
    remaining: int,
) -> None:
    """Test the state in each mode."""
    cooker.ihcooker_properties = build_response(func)
    assert IhCookerV1Status(cooker.ihcooker_properties).is_idle == is_idle

    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, f"{SENSOR}mode") == mode
    assert value(hass, f"{SENSOR}remaining") == str(remaining)
    assert value(hass, f"{SENSOR}duration") == "90"
    assert value(hass, f"{SENSOR}temperature") == "60"
    assert value(hass, f"{SENSOR}state") == "3"
    assert value(hass, f"{SENSOR}program") == "Recipe 2"
    for name in ("favorite_id", "rice_id", "taste", "stage_name"):
        assert value(hass, SENSOR + name) == STATE_UNKNOWN
    # The device doesn't answer other queries
    assert {command for command, _ in cooker.requests} == {"miIO.info", "get_prop"}


async def test_error(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the values are unknown if the error code is reported instead of them."""
    cooker.ihcooker_properties = build_response("error", action="2")
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, f"{SENSOR}mode") == "Error"
    assert value(hass, f"{SENSOR}temperature") == STATE_UNKNOWN
    assert value(hass, f"{SENSOR}state") == STATE_UNKNOWN


async def test_incomplete_response(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the entities are unavailable if the response is incomplete."""
    entry = await setup(hass, cooker, MODEL_IHCOOKER_V1)
    cooker.ihcooker_properties = ["running"]
    await entry.runtime_data.async_refresh()
    assert value(hass, f"{SENSOR}mode") == STATE_UNAVAILABLE


async def test_stop_only(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the device can be stopped but not started."""
    cooker.ihcooker_properties = build_response("running")
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    controls = [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ]
    assert controls == [STOP]

    with pytest.raises(CookerException, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent

    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end030301"])]
