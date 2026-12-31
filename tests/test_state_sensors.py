"""Test the sensors which are provided by some models only."""

from typing import Any
from unittest.mock import patch

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from miio import DeviceError
import pytest

from .conftest import (
    IDLE,
    INDUCTION_SHUTDOWN,
    MODEL_C301,
    MODEL_CMC301,
    MODEL_CMK7,
    MODEL_CMWY3,
    MODEL_CMWY4,
    MODEL_EH3,
    MODEL_EH402,
    MODEL_INDUCTION,
    MODEL_K1PRO1,
    MODEL_MULTI,
    MODEL_NORMAL2,
    MODEL_NORMALCD1,
    MODEL_NORMALCD2,
    MODEL_PRE,
    MODEL_R2,
    MODEL_ROBOT,
    MODEL_WY3,
    MODEL_WY4,
    NORMALCD1_IDLE,
    ROBOT_IDLE,
    FakeCooker,
)
from .test_controls import MODE, setup, value

MODEL_PRESS1 = "chunmi.cooker.press1"
SENSOR = "sensor.xiaomi_miio_cooker_"
ERROR = f"{SENSOR}error"
LID = "binary_sensor.xiaomi_miio_cooker_lid"
LID_LOCK = "binary_sensor.xiaomi_miio_cooker_lid_lock"


def set_error(cooker: FakeCooker, code: Any) -> None:
    """Report an error number by all models."""
    cooker.multi_properties["code"] = code
    cooker.k1pro1_properties["errorcode"] = code
    cooker.pre_properties["e_code"] = code
    cooker.normalcd1_properties = [*NORMALCD1_IDLE[:-1], code]
    cooker.normalcd2_properties = [*NORMALCD1_IDLE[:-1], code]
    cooker.wy_properties[2, 2] = code
    cooker.cmk7_properties[2, 2] = code
    cooker.cmc301_properties[2, 2] = code
    cooker.custom_properties[4, 29] = code


@pytest.mark.parametrize(
    "model",
    [
        MODEL_CMK7,
        MODEL_R2,
        MODEL_MULTI,
        MODEL_EH402,
        MODEL_K1PRO1,
        MODEL_NORMALCD1,
        MODEL_NORMALCD2,
        MODEL_PRE,
    ],
)
@pytest.mark.parametrize(
    ("code", "error"),
    [
        (0, "none"),
        ("0", "none"),
        (9, "top_sensor_failure"),
        ("10", "bottom_sensor_failure"),
        (11, "communication_failure"),
        (12, "Error 12"),
        ("?", "Error ?"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, model: str, code: Any, error: str
) -> None:
    """Test the reason of a failure."""
    set_error(cooker, code)
    await setup(hass, cooker, model)
    assert value(hass, ERROR) == error


@pytest.mark.parametrize(
    ("model", "error"),
    [
        (MODEL_K1PRO1, "no_pot"),
        (MODEL_NORMALCD1, "no_pot"),
        # The numbers differ from the ones of the other models
        (MODEL_WY3, "high_voltage"),
        (MODEL_WY4, "high_voltage"),
        (MODEL_CMWY3, "high_voltage"),
        (MODEL_CMWY4, "high_voltage"),
        (MODEL_EH3, "low_voltage"),
        (MODEL_C301, "low_voltage"),
        # The meaning is known for the failures of the sensors only
        (MODEL_MULTI, "Error 2"),
        (MODEL_PRE, "Error 2"),
        (MODEL_CMK7, "Error 2"),
        (MODEL_CMC301, "Error 2"),
        (MODEL_R2, "Error 2"),
    ],
)
async def test_error_of_models(
    hass: HomeAssistant, cooker: FakeCooker, model: str, error: str
) -> None:
    """Test a number isn't translated if its meaning is unknown."""
    set_error(cooker, 2)
    await setup(hass, cooker, model)
    assert value(hass, ERROR) == error


@pytest.mark.parametrize(
    "model", ["normal1", "normal2", "normal3", "normal4", "normal5", "najpn1", "naeg1"]
)
@pytest.mark.parametrize(
    ("func", "stage", "error"),
    [
        ("error", "3", "high_voltage"),
        ("error", "42", "Error 42"),
        ("waiting", "null", "none"),
        ("running", "01000042ff", "none"),
    ],
)
async def test_error_of_classic_cookers(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    func: str,
    stage: str,
    error: str,
) -> None:
    """Test the error number replaces the cooking stage."""
    cooker.properties = [func, IDLE[1], stage, *IDLE[3:]]
    await setup(hass, cooker, f"chunmi.cooker.{model}")
    assert value(hass, ERROR) == error


async def test_missing_pot(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the response of a chunmi.cooker.normal2 which was started without a pot."""
    cooker.properties = [
        *("error", "0002", "2", "22", "40", "-1", "40", "060f", "050415", "0003001a"),
        *("0104", "ffffffffffff011effff010a00001618"),
    ]
    await setup(hass, cooker, MODEL_NORMAL2)
    assert value(hass, ERROR) == "no_pot"
    assert value(hass, f"{SENSOR}mode") == "error"
    assert value(hass, f"{SENSOR}temperature") == "22"


async def test_no_error_sensor(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the sensors aren't provided if the cooker doesn't report the values."""
    await setup(hass, cooker, "chunmi.cooker.press1")
    for entity_id in (ERROR, LID, LID_LOCK, f"{SENSOR}pressure", f"{SENSOR}reminder"):
        assert hass.states.get(entity_id) is None


@pytest.mark.parametrize("response", [[], DeviceError({"code": -1, "message": "?"})])
@pytest.mark.parametrize(
    ("model", "names"),
    [
        (MODEL_EH402, ["code"]),
        (MODEL_K1PRO1, ["errorcode", "c_enable"]),
        (MODEL_PRE, ["e_code"]),
    ],
)
async def test_missing_property(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    names: list[str],
    response: Any,
) -> None:
    """Test the cooker is available if it doesn't know the additional properties."""
    get_properties = cooker.get_properties
    cooker.k1pro1_properties["status"] = 2

    def get(requested: list[str]) -> list[Any]:
        if requested[0] not in names:
            return get_properties(requested)
        if isinstance(response, Exception):
            raise response
        return response

    with patch.object(cooker, "get_properties", get):
        await setup(hass, cooker, model)
        assert value(hass, MODE) in ("waiting", "running")
        assert value(hass, ERROR) == STATE_UNKNOWN
        if model == MODEL_K1PRO1:
            assert value(hass, LID) == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("status", "c_enable", "state"),
    [(2, 1, STATE_ON), (2, 0, STATE_OFF), (3, "1", STATE_ON), (1, 1, STATE_UNKNOWN)],
)
async def test_lid_of_k1pro1(
    hass: HomeAssistant, cooker: FakeCooker, status: int, c_enable: Any, state: str
) -> None:
    """Test the lid is monitored unless the cooker is idle."""
    cooker.k1pro1_properties.update(status=status, c_enable=c_enable)
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, LID) == state
    assert hass.states.get(LID_LOCK) is None


async def test_response_of_press1(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the response of a real chunmi.cooker.press1 (#1)."""
    cooker.properties = [
        "waiting", "0001", "null", "34", "60", "-1", "60", "1c0f", "05040f",
        "00010026", "021e", "0b00ffffffff011effff011e",
    ]  # fmt: skip
    await setup(hass, cooker, MODEL_PRESS1)
    assert value(hass, MODE) == "waiting"
    assert value(hass, f"{SENSOR}program") == "fine_rice"
    assert value(hass, f"{SENSOR}favorite") == "Recipe 542"
    assert value(hass, f"{SENSOR}temperature") == "34"
    assert value(hass, f"{SENSOR}duration") == "60"
    assert value(hass, f"{SENSOR}remaining") == "0"
    assert value(hass, "switch.xiaomi_miio_cooker_display_always_on") == STATE_OFF
    assert value(hass, "switch.xiaomi_miio_cooker_delayed_lid_warning") == STATE_ON


@pytest.mark.parametrize(
    ("c_status", "c_lock", "lid", "lock"),
    [
        (2, 1, STATE_OFF, STATE_OFF),
        (2, 2, STATE_OFF, STATE_ON),
        (1, 2, STATE_ON, STATE_ON),
    ],
)
async def test_pressure_cooker(
    hass: HomeAssistant,
    cooker: FakeCooker,
    c_status: int,
    c_lock: int,
    lid: str,
    lock: str,
) -> None:
    """Test the pressure and the state of the lid."""
    cooker.pre_properties.update(status=2, kpa=70, c_status=c_status, c_lock=c_lock)
    await setup(hass, cooker, MODEL_PRE)
    assert value(hass, f"{SENSOR}pressure") == "70"
    assert value(hass, LID) == lid
    assert value(hass, LID_LOCK) == lock


@pytest.mark.parametrize(
    ("func", "action", "expected"),
    [
        # Step, temperature, power level, mode and target temperature
        ("running", "033c140000", ("3", "20", STATE_UNKNOWN, "none")),
        ("running", "033c14083c", ("3", "20", "60", "none")),
        ("finish", "033c14083c", ("3", "0", STATE_UNKNOWN, "none")),
        ("error", "2", (STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN, "no_pot")),
        ("error", "F", (STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN, "Error F")),
    ],
)
async def test_induction_cooker(
    hass: HomeAssistant,
    cooker: FakeCooker,
    func: str,
    action: str,
    expected: tuple[str, ...],
) -> None:
    """Test the details of the chunmi.ihcooker.exp1."""
    name = "Steam\nboil".encode("gbk").ljust(28, b"\0")
    menu = (b"\x01" + name + (30).to_bytes(4, "big")).hex()
    cooker.induction_properties = [func, menu, action, *INDUCTION_SHUTDOWN[3:]]
    await setup(hass, cooker, MODEL_INDUCTION)
    keys = ("program_phase_id", "power_level", "target_temperature", "error")
    assert tuple(value(hass, SENSOR + key) for key in keys) == expected
    assert value(hass, f"{SENSOR}recipe_name") == "Steam boil"


@pytest.mark.parametrize(
    ("remain", "remind", "error", "expected"),
    [
        ("?", "0", "0", ("75", "none", "none")),
        ("D", "7", "0", ("100", "refill_rice", "none")),
        ("0", ":", "3", ("0", "check_drain", "Error 3")),
        ("0", "@", ":", ("0", "Reminder 16", "Error 10")),
        ("", "", "", (STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN)),
    ],
)
async def test_robot(
    hass: HomeAssistant,
    cooker: FakeCooker,
    remain: str,
    remind: str,
    error: str,
    expected: tuple[str, ...],
) -> None:
    """Test the remaining rice, the reminders and the error number."""
    cooker.robot_properties = [
        *ROBOT_IDLE[:5], remain, remind, *ROBOT_IDLE[7:20], error,
    ]  # fmt: skip
    await setup(hass, cooker, MODEL_ROBOT)
    keys = ("remaining_rice", "reminder", "error")
    assert tuple(value(hass, SENSOR + key) for key in keys) == expected
