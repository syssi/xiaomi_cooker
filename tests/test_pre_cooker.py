"""Test the chunmi.pre_cooker.eh1."""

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
from syrupy.assertion import SnapshotAssertion

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
    correct_checksum,
)

from .conftest import MODEL_MULTI, MODEL_PRE, FakeCooker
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
    set_number,
    setup,
    switch,
    value,
)
from .test_models import get_states
from .test_services import sent_profile, start

PROGRAMS = COOKERS[MODEL_PRE].programs
REMAINING = "sensor.xiaomi_miio_cooker_remaining"
STAGE = "sensor.xiaomi_miio_cooker_program_phase"

STATUS = {
    "running": {
        "status": 2, "s_cook1": 4, "t_left": 2100, "temp": 112, "kpa": 45,
    },
    "keep_warm": {"status": 3, "s_cook1": 6, "temp": 68},
    "pre_cook": {"status": 4, "t_left": 0},
    "pressurized": {"kpa": 30, "temp": 105},
    "finished": {"status": 9, "s_cook1": 7},
    "lid_unlocked": {"status": 10, "c_lock": 2, "c_status": 1},
    "unknown_stage": {"status": 2, "s_cook1": 12},
}  # fmt: skip


def modify(profile: str, position: int, number: int) -> str:
    """Return the profile with another byte and a valid checksum."""
    data = bytearray.fromhex(profile)
    data[position] = number
    return correct_checksum(data.hex())


@pytest.mark.parametrize("status", STATUS)
async def test_states(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, status: str
) -> None:
    """Test the states."""
    cooker.pre_properties.update(STATUS[status])
    await setup(hass, cooker, MODEL_PRE)
    assert get_states(hass) == snapshot


@pytest.mark.parametrize(
    ("status", "mode", "cooking"),
    [
        (1, "waiting", STATE_OFF),
        (2, "running", STATE_ON),
        (3, "auto_keep_warm", STATE_ON),
        (4, "pre_cook", STATE_ON),
        (5, STATE_UNKNOWN, STATE_ON),
        (6, STATE_UNKNOWN, STATE_OFF),
        (8, STATE_UNKNOWN, STATE_OFF),
        (9, "finished", STATE_OFF),
        (10, "lid_unlocked", STATE_OFF),
    ],
)
async def test_modes(
    hass: HomeAssistant, cooker: FakeCooker, status: int, mode: str, cooking: str
) -> None:
    """Test cooking can be started in a single mode only."""
    cooker.pre_properties["status"] = status
    await setup(hass, cooker, MODEL_PRE)
    assert value(hass, MODE) == mode
    assert value(hass, COOKING) == cooking

    if status == 1:
        await press(hass, START)
        assert len(cooker.sent) == 1
    else:
        with pytest.raises(HomeAssistantError, match=f"isn't ready: {mode}"):
            await press(hass, START)
        assert not cooker.sent


async def test_delayed_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the remaining time is unknown before a delayed start."""
    cooker.pre_properties["status"] = 4
    await setup(hass, cooker, MODEL_PRE)
    assert value(hass, REMAINING) == STATE_UNKNOWN


async def test_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the parameter consists of the name and the profile."""
    await setup(hass, cooker, MODEL_PRE)
    await press(hass, START)
    name = "标准煮饭".encode("gbk").hex()
    assert cooker.sent == [
        ("set_start", [f"{name}{'0' * 12},,,{PROGRAMS['fine_rice']}"])
    ]
    # The cooker reads the profile at this position
    assert cooker.sent[0][1][0].index(PROGRAMS["fine_rice"]) == 31


@pytest.mark.parametrize(
    ("program", "name", "minutes"),
    [("warm_up_rice", "热米饭", "3"), ("reheat", "再加热", "8")],
)
async def test_fixed_duration(
    hass: HomeAssistant, cooker: FakeCooker, program: str, name: str, minutes: str
) -> None:
    """Test the programs which hold the pressure for a fixed time."""
    await setup(hass, cooker, MODEL_PRE)
    await select(hass, program)
    assert value(hass, DURATION) == STATE_UNAVAILABLE
    await press(hass, START)
    parameter = name.encode("gbk").ljust(14, b"\0").hex()
    assert cooker.sent == [("set_start", [f"{parameter},,,{PROGRAMS[program]}"])]
    profile = COOKERS[MODEL_PRE].profile_class(PROGRAMS[program])
    assert str(profile.duration) == minutes


async def test_settings(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the duration and auto keep warm."""
    await setup(hass, cooker, MODEL_PRE)
    await select(hass, "poultry")
    assert value(hass, DURATION) == "15"
    assert value(hass, START_DELAY) == STATE_UNAVAILABLE
    await set_number(hass, DURATION, 60)
    await switch(hass, "off")
    await press(hass, START)

    data = sent_profile(cooker)
    expected = bytearray.fromhex(PROGRAMS["poultry"])
    expected[15] = 0
    # The pressure is held for additional 5 minutes by another phase
    expected[156:165] = bytes([0, 55, 0] * 3)
    assert data[:-2] == expected[:-2]

    await select(hass, "keep_warm")
    assert value(hass, DURATION) == STATE_UNAVAILABLE
    assert value(hass, AUTO_KEEP_WARM) == STATE_UNAVAILABLE


@pytest.mark.parametrize("program", PROGRAMS)
def test_duration(program: str) -> None:
    """Test the limits of the duration of each program."""
    cooker = COOKERS[MODEL_PRE]("127.0.0.1", "0" * 32)
    limits = cooker.parse_profile(PROGRAMS[program])
    if not limits.is_duration_adjustable:
        with pytest.raises(CookerException, match="fixed"):
            limits.set_duration(10)
        return

    for minutes in (limits.min_duration, limits.max_duration):
        profile = cooker.parse_profile(PROGRAMS[program])
        profile.set_duration(minutes)
        assert cooker.parse_profile(profile.to_hex()).duration == minutes
    for minutes in (limits.min_duration - 1, limits.max_duration + 1):
        with pytest.raises(CookerException, match="Invalid duration"):
            limits.set_duration(minutes)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        ({"kpa": 5}, "isn't ready: pressurized"),
        ({"c_lock": 2}, "closed and locked"),
        ({"c_status": 1}, "closed and locked"),
    ],
)
async def test_not_ready(
    hass: HomeAssistant, cooker: FakeCooker, status: dict[str, int], error: str
) -> None:
    """Test the current state is checked instead of the last known one."""
    await setup(hass, cooker, MODEL_PRE)
    cooker.pre_properties.update(status)
    with pytest.raises(HomeAssistantError, match=error):
        await press(hass, START)
    assert not cooker.sent


@pytest.mark.parametrize("result", [2, 4])
async def test_refused_start(
    hass: HomeAssistant, cooker: FakeCooker, result: int
) -> None:
    """Test an error is raised if the cooker refuses to start."""
    await setup(hass, cooker, MODEL_PRE)
    cooker.pre_result = result
    with pytest.raises(HomeAssistantError, match=rf"refused to start: \[{result}\]"):
        await press(hass, START)


@pytest.mark.parametrize(
    "profile",
    [
        COOKERS[MODEL_MULTI].programs["fine_rice"],
        # Heating curve, pressure, taste, schedule, duration and recipe id
        modify(PROGRAMS["pork"], 76, 1),
        modify(PROGRAMS["pork"], 154, 80),
        modify(PROGRAMS["pork"], 150, 255),
        modify(PROGRAMS["pork"], 14, 0x80 | 12),
        modify(PROGRAMS["pork"], 160, 255),
        modify(PROGRAMS["pork"], 6, 99),
        # Checksum and length
        PROGRAMS["pork"][:-4] + "0000",
        PROGRAMS["pork"][:-2],
    ],
)
async def test_invalid_profile(
    hass: HomeAssistant, cooker: FakeCooker, profile: str
) -> None:
    """Test profiles which aren't known to be safe are rejected."""
    await setup(hass, cooker, MODEL_PRE)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=profile)
    assert not cooker.sent


async def test_service(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the options of the service."""
    await setup(hass, cooker, MODEL_PRE)
    with pytest.raises(ServiceValidationError, match="schedule"):
        await start(hass, profile=PROGRAMS["pork"], schedule=60)
    with pytest.raises(ServiceValidationError, match="auto keep warm"):
        await start(hass, profile=PROGRAMS["keep_warm"], auto_keep_warm=True)
    assert not cooker.sent

    await start(hass, profile=PROGRAMS["pork"], duration=30, schedule=0)
    assert sent_profile(cooker)[156:165] == bytes([0, 20, 0] * 3)


@pytest.mark.parametrize("result", [1, 2])
async def test_stop(hass: HomeAssistant, cooker: FakeCooker, result: int) -> None:
    """Test cooking is stopped and the remaining pressure is shown."""
    cooker.pre_properties.update(STATUS["running"])
    await setup(hass, cooker, MODEL_PRE)
    assert value(hass, STAGE) == "holding_pressure"

    cooker.pre_result = result
    cooker.pre_properties.update(status=1, s_cook1=0)
    await press(hass, STOP)
    assert cooker.sent == [("cancel_cooking", [])]
    assert value(hass, MODE) == "pressurized"
    assert value(hass, COOKING) == STATE_OFF


@pytest.mark.parametrize("status", [2, 9, 10])
async def test_stop_without_response(
    hass: HomeAssistant,
    cooker: FakeCooker,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
) -> None:
    """Test a missing response is ignored only if the cooker is idle."""
    cooker.pre_properties["status"] = status
    await setup(hass, cooker, MODEL_PRE)
    send = cooker.send

    def fail(command: str, parameters: object = None) -> object:
        if command == "cancel_cooking":
            raise DeviceException("Invalid json")
        return send(command, parameters)

    monkeypatch.setattr(cooker, "send", fail)
    if status == 2:
        with pytest.raises(HomeAssistantError, match="Invalid json"):
            await press(hass, STOP)
    else:
        await press(hass, STOP)


async def test_unreachable(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test stopping an unreachable cooker isn't reported as successful."""
    await setup(hass, cooker, MODEL_PRE)
    cooker.disconnect()
    with pytest.raises(HomeAssistantError, match="No response"):
        await press(hass, STOP)
