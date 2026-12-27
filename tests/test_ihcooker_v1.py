"""Test the chunmi.ihcooker.v1."""

from binascii import crc_hqx

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.ihcooker.v1 import (
    IhCookerV1,
    IhCookerV1Profile,
    IhCookerV1Status,
)

from .conftest import IHCOOKER_V1_IDLE, MODEL_IHCOOKER_V1, FakeCooker
from .test_controls import START, STOP, press, setup, value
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


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test heating can be stopped."""
    cooker.ihcooker_properties = build_response("running")
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end030301"])]


@pytest.mark.parametrize("func", ["waiting", "shutdown", "finish"])
async def test_start(hass: HomeAssistant, cooker: FakeCooker, func: str) -> None:
    """Test heating can be started if the cooker is idle."""
    cooker.ihcooker_properties = build_response(func)
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    await press(hass, START)
    assert cooker.sent == [("set_start", [IhCookerV1.programs["simmer"]])]


@pytest.mark.parametrize(
    "func", ["running", "timing", "pause", "pause_time", "set02", "error", "unknown"]
)
async def test_start_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, func: str
) -> None:
    """Test the current state is requested and nothing is sent to a busy cooker."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    cooker.ihcooker_properties = build_response(func)
    with pytest.raises(CookerException, match="isn't ready"):
        await start(hass, profile=IhCookerV1.programs["simmer"])
    assert not cooker.sent


@pytest.mark.parametrize(
    ("program", "position", "maximum"),
    [
        ("simmer", 46, 240),
        ("keep_warm", 46, 240),
        ("low_heat", 38, 60),
        ("medium_heat", 38, 60),
        ("high_heat", 38, 60),
    ],
)
def test_duration(program: str, position: int, maximum: int) -> None:
    """Test the duration of the recipe and of its main step are changed only."""
    original = bytes.fromhex(IhCookerV1.programs[program])
    profile = IhCookerV1Profile(original.hex())
    assert (profile.min_duration, profile.max_duration) == (1, maximum)
    assert not profile.is_schedule_supported
    assert not profile.is_auto_keep_warm_supported

    profile.set_duration(maximum)
    data = bytes.fromhex(profile.to_hex())
    hours = maximum // 60
    assert data[22:24] == bytes((hours, 0))
    assert data[position + 1 : position + 3] == bytes((0x80 | hours, 0))
    changed = {i for i in range(177) if data[i] != original[i]}
    assert changed <= {22, 23, position + 1, position + 2}

    for minutes in (0, maximum + 1):
        with pytest.raises(CookerException, match="Invalid duration"):
            profile.set_duration(minutes)


def modify(position: int, value: int) -> str:
    """Return a modified recipe with a valid checksum."""
    data = bytearray.fromhex(IhCookerV1.programs["low_heat"])[:-2]
    data[position] = value
    return (data + crc_hqx(data, 0).to_bytes(2, "big")).hex()


@pytest.mark.parametrize(
    ("profile", "error"),
    [
        (RICE, "Unexpected length"),
        (IhCookerV1.programs["low_heat"][:-4] + "0000", "Checksum error"),
        # Made for the chunmi.ihcooker.exp1
        (modify(1, 4), "another model"),
        (modify(2, 1), "stored at the cooker"),
        (modify(2, 8), "stored at the cooker"),
    ],
)
async def test_invalid_profile(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, error: str
) -> None:
    """Test unsuitable recipes are rejected."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    with pytest.raises(CookerException, match=error):
        await start(hass, profile=profile)
    assert not cooker.sent


async def test_options(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the unsupported options are rejected."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    recipe = IhCookerV1.programs["low_heat"]
    for option in ({"schedule": 30}, {"auto_keep_warm": True}):
        with pytest.raises(CookerException, match="doesn't support"):
            await start(hass, profile=recipe, **option)
    # The duration is made up of multiple steps
    with pytest.raises(CookerException, match="is fixed"):
        await start(hass, profile=modify(40, 5), duration=20)
    assert not cooker.sent

    await start(hass, profile=recipe, schedule=0, auto_keep_warm=False)
    assert cooker.sent == [("set_start", [recipe])]
