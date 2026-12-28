"""Test the chunmi.ihcooker.v1."""

from binascii import crc_hqx

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant.common import (
    mock_restore_cache_with_extra_data,
)

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.ihcooker.v1 import (
    IhCookerV1,
    IhCookerV1Profile,
    IhCookerV1Status,
)

from .conftest import IHCOOKER_V1_IDLE, MODEL_IHCOOKER_V1, FakeCooker
from .test_controls import (
    AUTO_KEEP_WARM,
    DURATION,
    PROGRAM,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    sent_profile,
    set_number,
    setup,
    switch,
    value,
)
from .test_services import RICE, start

SENSOR = "sensor.xiaomi_miio_cooker_"
POWER_LEVEL = "number.xiaomi_miio_cooker_power_level"
TARGET_TEMPERATURE = "number.xiaomi_miio_cooker_target_temperature"
PAUSE = "button.xiaomi_miio_cooker_pause"
RESUME = "button.xiaomi_miio_cooker_resume"
WIFI_LIGHT = "switch.xiaomi_miio_cooker_wi_fi_light"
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
    assert value(hass, f"{SENSOR}program_phase_id") == "3"
    assert value(hass, f"{SENSOR}power_level") == ("0" if is_idle else "20")
    assert value(hass, f"{SENSOR}target_temperature") == (
        STATE_UNKNOWN if is_idle else "60"
    )
    assert value(hass, f"{SENSOR}recipe_name") == "Steam/boil"
    assert value(hass, f"{SENSOR}error") == "none"
    assert value(hass, f"{SENSOR}voltage") == "230"
    assert value(hass, f"{SENSOR}electronics_temperature") == "23"
    assert value(hass, f"{SENSOR}program") == "Recipe 2"
    for name in ("favorite_id", "rice_id", "taste", "program_phase"):
        assert value(hass, SENSOR + name) == STATE_UNKNOWN
    # The device doesn't answer other queries
    assert {command for command, _ in cooker.requests} == {"miIO.info", "get_prop"}


@pytest.mark.parametrize(
    ("code", "error"),
    [
        ("2", "no_pot"),
        ("6", "pot_too_hot"),
        ("a", "bottom_sensor_failure"),
        ("f", "Error f"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, code: str, error: str
) -> None:
    """Test the values are unknown if the error code is reported instead of them."""
    cooker.ihcooker_properties = build_response("error", action=code)
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, f"{SENSOR}mode") == "Error"
    assert value(hass, f"{SENSOR}error") == error
    for name in (
        "temperature",
        "program_phase_id",
        "power_level",
        "target_temperature",
    ):
        assert value(hass, SENSOR + name) == STATE_UNKNOWN


async def test_fixed_power_level(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test there is no target temperature if the power level is fixed."""
    cooker.ihcooker_properties = build_response("running", action="00503200c8")
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, f"{SENSOR}power_level") == "50"
    assert value(hass, f"{SENSOR}target_temperature") == STATE_UNKNOWN


async def test_missing_values(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the optional values may be missing."""
    cooker.ihcooker_properties = IHCOOKER_V1_IDLE[:6]
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, f"{SENSOR}mode") == "Waiting"
    assert value(hass, f"{SENSOR}voltage") == STATE_UNKNOWN
    assert value(hass, f"{SENSOR}electronics_temperature") == STATE_UNKNOWN
    assert value(hass, WIFI_LIGHT) == STATE_UNAVAILABLE


async def test_wifi_light(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the Wi-Fi light can be switched."""
    entry = await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, WIFI_LIGHT) == STATE_OFF
    await switch(hass, "on", WIFI_LIGHT)
    await switch(hass, "off", WIFI_LIGHT)
    assert cooker.sent == [
        ("set_wifi_state", ["030101"]),
        ("set_wifi_state", ["030100"]),
    ]
    cooker.ihcooker_properties = [*IHCOOKER_V1_IDLE[:6], "01", IHCOOKER_V1_IDLE[7]]
    await entry.runtime_data.async_refresh()
    assert value(hass, WIFI_LIGHT) == STATE_ON


async def test_power_level(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the power level is applied as soon as heating is started."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert hass.states.get(START_DELAY) is None
    assert hass.states.get(AUTO_KEEP_WARM) is None
    assert value(hass, POWER_LEVEL) == STATE_UNAVAILABLE

    await select(hass, "medium_heat")
    assert value(hass, POWER_LEVEL) == "50"
    assert value(hass, TARGET_TEMPERATURE) == STATE_UNAVAILABLE
    await set_number(hass, POWER_LEVEL, 35)
    await set_number(hass, DURATION, 45)
    assert not cooker.sent

    await press(hass, START)
    expected = bytearray.fromhex(IhCookerV1.programs["medium_heat"])[:-2]
    expected[43] = 35
    expected[23] = expected[40] = 45
    assert sent_profile(cooker)[:-2] == expected

    # Selecting a program restores its defaults
    await select(hass, "high_heat")
    assert value(hass, POWER_LEVEL) == "80"


async def test_target_temperature(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the target temperature is applied as soon as heating is started."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, TARGET_TEMPERATURE) == "90"
    await set_number(hass, TARGET_TEMPERATURE, 75)
    await press(hass, START)
    expected = bytearray.fromhex(IhCookerV1.programs["simmer"])[:-2]
    expected[41] = expected[42] = expected[50] = 75
    assert sent_profile(cooker)[:-2] == expected


@pytest.mark.parametrize(
    ("data", "entity_id", "expected"),
    [
        ({"program": "low_heat", "power_level": 33}, POWER_LEVEL, "33"),
        ({"program": "low_heat", "power_level": 100}, POWER_LEVEL, "20"),
        ({"program": "low_heat", "power_level": None}, POWER_LEVEL, "20"),
        ({"program": "simmer", "power_level": 33}, POWER_LEVEL, STATE_UNAVAILABLE),
        ({"program": "simmer", "target_temperature": 70}, TARGET_TEMPERATURE, "70"),
        ({"program": "simmer", "target_temperature": 230}, TARGET_TEMPERATURE, "90"),
    ],
)
async def test_restore_settings(
    hass: HomeAssistant,
    cooker: FakeCooker,
    data: dict,
    entity_id: str,
    expected: str,
) -> None:
    """Test valid settings are restored only."""
    mock_restore_cache_with_extra_data(hass, [(State(PROGRAM, "simmer"), data)])
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, entity_id) == expected


def test_invalid_heat_settings() -> None:
    """Test invalid and unsupported values are rejected."""
    fixed = IhCookerV1Profile(IhCookerV1.programs["low_heat"])
    controlled = IhCookerV1Profile(IhCookerV1.programs["simmer"])
    for power_level in (0, 100):
        with pytest.raises(CookerException, match="Invalid power level"):
            fixed.set_power_level(power_level)
    for temperature in (39, 191):
        with pytest.raises(CookerException, match="Invalid target temperature"):
            controlled.set_target_temperature(temperature)
    with pytest.raises(CookerException, match="is fixed"):
        controlled.set_power_level(50)
    with pytest.raises(CookerException, match="is fixed"):
        fixed.set_target_temperature(50)
    multiple_steps = IhCookerV1Profile(modify(40, 5))
    assert multiple_steps.power_level is None
    assert multiple_steps.target_temperature is None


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
    with pytest.raises(HomeAssistantError, match="isn't ready") as error:
        await start(hass, profile=IhCookerV1.programs["simmer"])
    # The profile is valid
    assert error.value.translation_key == "command_failed"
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
    with pytest.raises(ServiceValidationError, match=error):
        await start(hass, profile=profile)
    assert not cooker.sent


async def test_options(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the unsupported options are rejected."""
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    recipe = IhCookerV1.programs["low_heat"]
    for option in ({"schedule": 30}, {"auto_keep_warm": True}):
        with pytest.raises(ServiceValidationError, match="doesn't support"):
            await start(hass, profile=recipe, **option)
    # The duration is made up of multiple steps
    with pytest.raises(ServiceValidationError, match="is fixed"):
        await start(hass, profile=modify(40, 5), duration=20)
    assert not cooker.sent

    await start(hass, profile=recipe, schedule=0, auto_keep_warm=False)
    assert cooker.sent == [("set_start", [recipe])]


@pytest.mark.parametrize(
    ("func", "button", "command"),
    [
        ("running", PAUSE, "pause030301"),
        ("timing", PAUSE, "pause030301"),
        ("pause", RESUME, "run030301"),
        ("pause_time", RESUME, "run030301"),
    ],
)
async def test_pause_and_resume(
    hass: HomeAssistant, cooker: FakeCooker, func: str, button: str, command: str
) -> None:
    """Test the button which suits the state is available only."""
    cooker.ihcooker_properties = build_response(func)
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    other = RESUME if button == PAUSE else PAUSE
    assert value(hass, button) == STATE_UNKNOWN
    assert value(hass, other) == STATE_UNAVAILABLE
    await press(hass, button)
    assert cooker.sent == [("set_func", [command])]

    # The state was changed at the device in the meantime
    cooker.sent.clear()
    changed = {"running": "pause", "timing": "error"}.get(func, "finish")
    cooker.ihcooker_properties = build_response(changed)
    with pytest.raises(HomeAssistantError):
        await press(hass, button)
    assert not cooker.sent


@pytest.mark.parametrize("func", ["waiting", "shutdown", "finish", "error", "set02"])
async def test_pause_unavailable(
    hass: HomeAssistant, cooker: FakeCooker, func: str
) -> None:
    """Test both buttons are unavailable otherwise."""
    cooker.ihcooker_properties = build_response(func)
    await setup(hass, cooker, MODEL_IHCOOKER_V1)
    assert value(hass, PAUSE) == STATE_UNAVAILABLE
    assert value(hass, RESUME) == STATE_UNAVAILABLE
