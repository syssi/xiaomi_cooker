"""Test the chunmi.pre_cooker.mini1 which uses the MIoT protocol."""

from datetime import datetime
from typing import Any

from homeassistant.const import (
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
    correct_checksum,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.pre_cooker.mini1 import (
    PreMini1,
    PreMini1Profile,
)

from .conftest import MODEL_MINI1, FakeCooker, build_device_error
from .test_controls import (
    AUTO_KEEP_WARM,
    COOKING,
    DURATION,
    MODE,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    sent_profile,
    set_number,
    switch,
    value,
)
from .test_controls import setup as setup_model
from .test_services import start

NOW = datetime(2026, 1, 15, 23, 30)
PROGRAMS = PreMini1.programs
SENSOR = "sensor.xiaomi_miio_cooker_"
LID_LOCK = "binary_sensor.xiaomi_miio_cooker_lid_lock"

LEFT_TIME = (2, 5)
TEMPERATURE = (2, 7)
TASTE = (5, 2)
STATUS = (5, 4)
RECIPE_ID = (5, 7)
PRESSURE = (5, 8)
COOK_TIME = (5, 9)
LID = (5, 11)
FINISHED = (5, 12)
ERROR = (5, 15)

CANCEL = ("action", {"did": "call-5-4", "siid": 5, "aiid": 4, "in": []})
CONFIRM = (
    "set_properties",
    [{"did": "finish_flag", "siid": 5, "piid": 12, "value": 0}],
)


async def setup(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Set up the cooker."""
    await setup_model(hass, cooker, MODEL_MINI1)


def modify(profile: str, position: int, number: int) -> str:
    """Return the profile with another byte and a valid checksum."""
    data = bytearray.fromhex(profile)
    data[position] = number
    return correct_checksum(data.hex())


@pytest.mark.parametrize(
    ("properties", "mode", "remaining", "cooking"),
    [
        ({STATUS: 1}, "waiting", "0", STATE_OFF),
        ({STATUS: 1, FINISHED: 1}, "finished", "0", STATE_OFF),
        ({STATUS: 2, LEFT_TIME: 42}, "running", "42", STATE_ON),
        # Food is kept warm after cooking
        ({STATUS: 3, LEFT_TIME: 1400}, "auto_keep_warm", "0", STATE_ON),
        ({STATUS: 3, FINISHED: 1}, "auto_keep_warm", "0", STATE_ON),
        (
            {STATUS: 3, LEFT_TIME: 1400, RECIPE_ID: "00000005"},
            "auto_keep_warm",
            "1400",
            STATE_ON,
        ),
        # The time until the meal is ready
        ({STATUS: 4, LEFT_TIME: 150}, "pre_cook", "150", STATE_ON),
        ({STATUS: 5}, "5", "0", STATE_OFF),
        ({STATUS: 6}, "6", "0", STATE_OFF),
        ({STATUS: 7}, "lid_unlocked", "0", STATE_OFF),
        ({STATUS: 8}, "error", "0", STATE_ON),
        ({STATUS: 9}, "9", "0", STATE_ON),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    properties: dict[tuple[int, int], Any],
    mode: str,
    remaining: str,
    cooking: str,
) -> None:
    """Test the operation modes and the unit of the remaining time."""
    cooker.mini1_properties.update(properties)
    await setup(hass, cooker)
    assert value(hass, MODE) == mode
    assert value(hass, f"{SENSOR}remaining") == remaining
    assert value(hass, COOKING) == cooking


@pytest.mark.parametrize(
    ("pressure", "phase"),
    [
        (0, STATE_UNKNOWN),
        (1, "heating_up"),
        (2, "building_up_pressure"),
        (3, "holding_pressure"),
        (4, STATE_UNKNOWN),
        (None, STATE_UNKNOWN),
    ],
)
async def test_stages(
    hass: HomeAssistant, cooker: FakeCooker, pressure: int | None, phase: str
) -> None:
    """Test the stages of cooking under pressure."""
    cooker.mini1_properties.update({STATUS: 2, PRESSURE: pressure})
    await setup(hass, cooker)
    assert value(hass, f"{SENSOR}program_phase") == phase


@pytest.mark.parametrize(
    ("reported", "taste"),
    [(0, "2"), (1, "1"), (2, "0"), (255, STATE_UNKNOWN), (None, STATE_UNKNOWN)],
)
async def test_taste(
    hass: HomeAssistant, cooker: FakeCooker, reported: int | None, taste: str
) -> None:
    """Test the order matches the one of the rice cookers."""
    cooker.mini1_properties.update({STATUS: 2, PRESSURE: 1, TASTE: reported})
    await setup(hass, cooker)
    assert value(hass, f"{SENSOR}taste") == taste


@pytest.mark.parametrize(
    ("properties", "entity", "state"),
    [
        ({TEMPERATURE: 97.6}, "temperature", "97"),
        ({TEMPERATURE: None}, "temperature", STATE_UNKNOWN),
        ({COOK_TIME: 72}, "duration", "72"),
        ({RECIPE_ID: "0000000c"}, "program", "pork"),
        # Not provided by the integration
        ({RECIPE_ID: "00000007"}, "program", "Recipe 7"),
        ({RECIPE_ID: ""}, "program", STATE_UNKNOWN),
        ({RECIPE_ID: "?"}, "program", STATE_UNKNOWN),
        ({RECIPE_ID: 7}, "program", STATE_UNKNOWN),
        ({ERROR: 5}, "error", "pot_too_hot"),
        ({ERROR: 9}, "error", "Error 9"),
        ({ERROR: None}, "error", STATE_UNKNOWN),
    ],
)
async def test_sensors(
    hass: HomeAssistant,
    cooker: FakeCooker,
    properties: dict[tuple[int, int], Any],
    entity: str,
    state: str,
) -> None:
    """Test the values of the sensors."""
    cooker.mini1_properties.update(properties)
    await setup(hass, cooker)
    assert value(hass, f"{SENSOR}{entity}") == state


@pytest.mark.parametrize("key", [STATUS, RECIPE_ID, LEFT_TIME, COOK_TIME])
def test_missing_property(cooker: FakeCooker, key: tuple[int, int]) -> None:
    """Test the essential values are required."""
    cooker.model = MODEL_MINI1
    del cooker.mini1_properties[key]
    with pytest.raises(CookerException, match="Missing properties"):
        PreMini1("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize(
    ("status", "mode"),
    [
        (2, "running"),
        (3, "auto_keep_warm"),
        (4, "pre_cook"),
        (5, "5"),
        (6, "6"),
        (7, "lid_unlocked"),
        (8, "error"),
    ],
)
async def test_start_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, status: int, mode: str
) -> None:
    """Test a running program isn't replaced."""
    await setup(hass, cooker)
    cooker.mini1_properties[STATUS] = status
    with pytest.raises(HomeAssistantError, match=f"isn't ready: {mode}"):
        await press(hass, START)
    assert not cooker.sent


@pytest.mark.parametrize("state", [0, None])
@pytest.mark.parametrize("finished", [0, 1])
async def test_start_with_unlocked_lid(
    hass: HomeAssistant, cooker: FakeCooker, state: int | None, finished: int
) -> None:
    """Test the lid must be locked."""
    cooker.mini1_properties.update({LID: state, FINISHED: finished})
    await setup(hass, cooker)
    assert value(hass, LID_LOCK) == STATE_ON
    with pytest.raises(HomeAssistantError, match="closed and locked"):
        await press(hass, START)
    assert not cooker.sent


async def test_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the profile is the only parameter."""
    await setup(hass, cooker)
    assert value(hass, LID_LOCK) == STATE_OFF
    await press(hass, START)
    ((command, action),) = cooker.sent
    assert command == "action"
    assert (action["siid"], action["aiid"]) == (5, 1)
    assert action["in"] == [
        {"piid": 1, "value": modify(PROGRAMS["fine_rice"], 2, 10)},
    ]


async def test_start_of_finished_cooker(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the end of the previous program is confirmed first."""
    cooker.mini1_properties[FINISHED] = 1
    await setup(hass, cooker)
    await press(hass, START)
    assert cooker.sent[0] == CONFIRM
    assert [command for command, _ in cooker.sent] == ["set_properties", "action"]


async def test_rejected_confirmation(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test cooking isn't started if the end can't be confirmed."""
    cooker.mini1_properties[FINISHED] = 1
    cooker.mini1_set_error = -4005
    await setup(hass, cooker)
    with pytest.raises(HomeAssistantError, match="Error -4005"):
        await press(hass, START)
    assert cooker.sent == [CONFIRM]


async def test_rejected_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if the cooker rejects the profile."""
    await setup(hass, cooker)
    cooker.wy_errors[5, 1] = 1
    with pytest.raises(HomeAssistantError, match="Error 1"):
        await press(hass, START)


async def test_options(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the settings are part of the profile."""
    await setup(hass, cooker)
    await select(hass, "congee")
    assert value(hass, DURATION) == "28"
    await set_number(hass, DURATION, 60)
    await set_number(hass, START_DELAY, 90)
    await switch(hass, "on", AUTO_KEEP_WARM)
    await press(hass, START)
    expected = bytearray.fromhex(PROGRAMS["congee"])[:-2]
    expected[2] = 10
    # 14 minutes to build up pressure, 60 minutes, 30 minutes and the delay
    expected[14:16] = bytes([0x80 | 3, 0x80 | 14])
    expected[64:66] = bytes([0x81, 0])
    assert sent_profile(cooker)[:-2] == expected


@pytest.mark.parametrize(
    ("program", "duration", "limits"),
    [
        ("fine_rice", 16, (6, 25)),
        ("congee", 28, (10, 60)),
        ("poultry", 18, (10, 60)),
        ("beef_and_lamb", 28, (10, 60)),
        ("pork", 18, (9, 60)),
        ("beans_and_tendons", 33, (10, 60)),
        ("stewed_soup", 18, (10, 60)),
    ],
)
def test_adjustable_duration(
    program: str, duration: int, limits: tuple[int, int]
) -> None:
    """Test the time the pressure is held."""
    profile = PreMini1Profile(PROGRAMS[program])
    assert profile.duration == duration
    assert (profile.min_duration, profile.max_duration) == limits

    # The default isn't written
    profile.set_duration(duration)
    assert profile.to_hex() == PROGRAMS[program]

    for minutes in limits:
        profile.set_duration(minutes)
        assert profile.duration == minutes
    for minutes in (limits[0] - 1, limits[1] + 1):
        with pytest.raises(CookerException, match="Invalid duration"):
            profile.set_duration(minutes)


@pytest.mark.parametrize("program", ["keep_warm", "warm_up_rice", "reheat"])
async def test_fixed_duration(
    hass: HomeAssistant, cooker: FakeCooker, program: str
) -> None:
    """Test the programs without an adjustable time."""
    await setup(hass, cooker)
    await select(hass, program)
    assert value(hass, DURATION) == STATE_UNAVAILABLE
    with pytest.raises(CookerException, match="is fixed"):
        PreMini1Profile(PROGRAMS[program]).set_duration(15)


@pytest.mark.parametrize(
    ("program", "duration"), [("warm_up_rice", 10), ("reheat", 10)]
)
def test_time_in_minutes(program: str, duration: int) -> None:
    """Test the time is stored in minutes without a flag."""
    assert PreMini1Profile(PROGRAMS[program]).duration == duration


def test_schedule() -> None:
    """Test the delay is limited to 24 hours including the cooking time."""
    profile = PreMini1Profile(PROGRAMS["fine_rice"])
    # 19 minutes to build up pressure, 16 minutes and 20 minutes
    for minutes in (1, 1440 - 55 - 1):
        profile.set_schedule(minutes, NOW)
        hours, rest = divmod(minutes + 55, 60)
        data = bytes.fromhex(profile.to_hex())
        assert data[14:16] == bytes([0x80 | hours, rest])
    with pytest.raises(CookerException, match="24 hours"):
        profile.set_schedule(1440 - 55, NOW)
    profile.set_schedule(0, NOW)
    assert profile.to_hex() == PROGRAMS["fine_rice"]


@pytest.mark.parametrize(
    ("recipe_id", "position", "expected"),
    [(77, 0, 10), (77, 4, 10), (5, 0, 10), (5, 4, 4)],
)
async def test_own_recipe(
    hass: HomeAssistant,
    cooker: FakeCooker,
    recipe_id: int,
    position: int,
    expected: int,
) -> None:
    """Test other profiles are accepted and don't replace a stored recipe."""
    profile = modify(PROGRAMS["poultry"], 6, recipe_id)
    # Another heating curve
    profile = modify(modify(profile, 40, 0x50), 2, position)
    await setup(hass, cooker)
    await start(hass, profile=profile)
    assert sent_profile(cooker).hex() == modify(profile, 2, expected)


@pytest.mark.parametrize("level", [0, 10, 255])
async def test_invalid_level(
    hass: HomeAssistant, cooker: FakeCooker, level: int
) -> None:
    """Test a profile of an unknown duration is rejected."""
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=modify(PROGRAMS["poultry"], 131, level))
    assert not cooker.sent


async def test_profile_of_other_model(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a profile of another length is rejected."""
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile="00" * 176)
    assert not cooker.sent


async def test_service(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the service accepts the options."""
    await setup(hass, cooker)
    await start(
        hass,
        profile=PROGRAMS["pork"],
        duration=40,
        schedule=120,
        auto_keep_warm=True,
    )
    profile = PreMini1Profile(sent_profile(cooker).hex())
    assert profile.duration == 40
    # 12 minutes to build up pressure, 40 minutes, 20 minutes and the delay
    assert sent_profile(cooker)[14:16] == bytes([0x80 | 3, 0x80 | 12])
    assert profile.auto_keep_warm


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test cooking is stopped."""
    cooker.mini1_properties[STATUS] = 2
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == [CANCEL]


async def test_stop_keeping_warm(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the end of cooking is confirmed, too."""
    cooker.mini1_properties.update({STATUS: 3, FINISHED: 1})
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == [CANCEL, CONFIRM]


@pytest.mark.parametrize(("finished", "sent"), [(0, [CANCEL]), (1, [CANCEL, CONFIRM])])
async def test_stop_of_idle_cooker(
    hass: HomeAssistant, cooker: FakeCooker, finished: int, sent: list[Any]
) -> None:
    """Test the end is confirmed although there is nothing to stop."""
    cooker.mini1_properties[FINISHED] = finished
    cooker.wy_errors[5, 4] = 1
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == sent
    assert value(hass, MODE) == "waiting"


async def test_rejected_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if the cooker continues."""
    cooker.mini1_properties[STATUS] = 2
    cooker.wy_errors[5, 4] = 1
    await setup(hass, cooker)
    with pytest.raises(HomeAssistantError, match="Error 1"):
        await press(hass, STOP)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (build_device_error(-4005), "user ack timeout"),
        (build_device_error(-9999), "Unable to recover"),
        (DeviceException("No response from the device"), "No response"),
    ],
)
def test_failed_stop(
    cooker: FakeCooker,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    message: str,
) -> None:
    """Test a failure isn't hidden as long as the cooker is running."""
    cooker.model = MODEL_MINI1
    cooker.mini1_properties[STATUS] = 2

    def fail(action: dict[str, Any]) -> None:
        raise error

    monkeypatch.setattr(cooker, "call_miot_action", fail)
    with pytest.raises(DeviceException, match=message):
        PreMini1("127.0.0.1", "0" * 32).stop()


async def test_stop_without_confirmation(
    hass: HomeAssistant, cooker: FakeCooker, caplog: pytest.LogCaptureFixture
) -> None:
    """Test stopping succeeds if the end can't be confirmed."""
    cooker.mini1_properties.update({STATUS: 3, FINISHED: 1})
    cooker.mini1_set_error = -4005
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == [CANCEL, CONFIRM]
    assert "couldn't be confirmed" in caplog.text


def test_stop_without_state(
    cooker: FakeCooker,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test stopping succeeds if the cooker doesn't respond afterwards."""

    def fail(names: list[Any]) -> None:
        raise DeviceException("No response from the device")

    monkeypatch.setattr(cooker, "get_properties", fail)
    cooker.model = MODEL_MINI1
    PreMini1("127.0.0.1", "0" * 32).stop()
    assert cooker.sent == [CANCEL]
    assert "No response" in caplog.text


async def test_unconfirmed_end(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if there is nothing but the end to confirm."""
    cooker.mini1_properties[FINISHED] = 1
    cooker.mini1_set_error = -4005
    cooker.wy_errors[5, 4] = 1
    await setup(hass, cooker)
    with pytest.raises(HomeAssistantError, match="Error -4005"):
        await press(hass, STOP)


@pytest.mark.parametrize("response", [["ok"], [], None])
def test_unexpected_confirmation(
    cooker: FakeCooker, monkeypatch: pytest.MonkeyPatch, response: Any
) -> None:
    """Test an incomplete response is reported."""
    cooker.wy_errors[5, 4] = 1
    device = PreMini1("127.0.0.1", "0" * 32)
    monkeypatch.setattr(device, "set_property", lambda key, value: response)
    cooker.model = MODEL_MINI1
    cooker.mini1_properties[FINISHED] = 1
    with pytest.raises(CookerException, match="Unexpected response"):
        device.stop()
