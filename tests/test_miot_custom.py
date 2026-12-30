"""Test the chunmi.cooker.r2, chunmi.cooker.r401 and chunmi.cooker.zwz02."""

from datetime import datetime
from typing import Any
from unittest.mock import patch

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.miot_custom import (
    CustomProfile,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.r2 import R2
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.zwz02 import Zwz02

from .conftest import (
    CUSTOM_MODELS,
    MODEL_R2,
    MODEL_R401,
    MODEL_ZWZ02,
    FakeCooker,
    build_device_error,
)
from .test_controls import (
    COOKING,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    select_taste,
    sent_profile,
    set_number,
    setup,
    switch,
    value,
)
from .test_device_settings import DISPLAY_ALWAYS_ON

NOW = datetime(2026, 1, 15, 23, 30)
SENSOR = "sensor.xiaomi_miio_cooker_"

STATUS = (4, 17)
MENU = (4, 19)
DURATION = (4, 20)
LEFT_TIME = (4, 21)
PRE_TIME = (4, 22)
TEMPERATURE = (4, 30)
SHOW_LED = (4, 34)
HISTORY = (4, 6)


@pytest.mark.parametrize(
    ("properties", "mode", "remaining", "cooking"),
    [
        ({STATUS: 1}, "waiting", "0", STATE_OFF),
        ({STATUS: 2, LEFT_TIME: 2530}, "running", "42", STATE_ON),
        ({STATUS: 3, LEFT_TIME: 300}, "auto_keep_warm", "0", STATE_ON),
        ({STATUS: 6}, "adjusting", "0", STATE_OFF),
        ({STATUS: 9}, "9", "0", STATE_ON),
        # The elapsed time is reported by some of the programs
        (
            {STATUS: 3, MENU: "00000000000004", DURATION: 1440, LEFT_TIME: 2400},
            "auto_keep_warm",
            "1400",
            STATE_ON,
        ),
        (
            {STATUS: 2, MENU: "00000000000004", DURATION: 1440, LEFT_TIME: 2400},
            "running",
            "1400",
            STATE_ON,
        ),
        (
            {STATUS: 2, MENU: "0000000000000c", DURATION: 90, LEFT_TIME: 2400},
            "running",
            "50",
            STATE_ON,
        ),
        (
            {STATUS: 2, MENU: "0000000000000c", DURATION: 90, LEFT_TIME: 6000},
            "running",
            "0",
            STATE_ON,
        ),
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
    """Test the operation modes."""
    cooker.custom_properties.update(properties)
    await setup(hass, cooker, MODEL_R2)
    assert value(hass, f"{SENSOR}mode") == mode
    assert value(hass, f"{SENSOR}remaining") == remaining
    assert value(hass, COOKING) == cooking


@pytest.mark.parametrize(
    ("model", "pre_time"), [(MODEL_R2, 81059), (MODEL_R401, 81059), (MODEL_ZWZ02, 1350)]
)
async def test_delayed_start(
    hass: HomeAssistant, cooker: FakeCooker, model: str, pre_time: int
) -> None:
    """Test the unit of the time until the meal is ready depends on the model."""
    cooker.custom_properties.update({STATUS: 4, PRE_TIME: pre_time})
    await setup(hass, cooker, model)
    assert value(hass, f"{SENSOR}mode") == "pre_cook"
    assert value(hass, f"{SENSOR}remaining") == "1350"


@pytest.mark.parametrize("status", [2, 3])
@pytest.mark.parametrize(
    ("duration", "reports"),
    [
        # The counter overflows after 65535 seconds
        (1440, [(65500, 349), (4, 348), (20000, 15), (20864, 0)]),
        # The update interval doesn't matter
        (1440, [(40000, 774), (4464, 274)]),
        # Another start
        (1440, [(600, 1430), (0, 1440)]),
        (1440, [(65500, 349), (10000, 182), (0, 1440)]),
        # A program which is too short
        (600, [(35000, 17), (0, 600)]),
    ],
)
def test_overflow_of_elapsed_time(
    cooker: FakeCooker, status: int, duration: int, reports: list[tuple[int, int]]
) -> None:
    """Test the remaining time if keep warm takes more than 18 hours."""
    cooker.model = MODEL_ZWZ02
    cooker.custom_properties.update(
        {STATUS: status, MENU: "00000000000004", DURATION: duration}
    )
    device = Zwz02("127.0.0.1", "0" * 32)
    for left_time, remaining in reports:
        cooker.custom_properties[LEFT_TIME] = left_time
        assert device.status().remaining == remaining


def test_elapsed_time_after_stop(cooker: FakeCooker) -> None:
    """Test the overflow is forgotten if the program is stopped."""
    cooker.model = MODEL_ZWZ02
    keep_warm = {STATUS: 3, MENU: "00000000000004", DURATION: 1440}
    device = Zwz02("127.0.0.1", "0" * 32)
    cooker.custom_properties.update({**keep_warm, LEFT_TIME: 65500})
    assert device.status().remaining == 349
    cooker.custom_properties.update({STATUS: 1})
    assert device.status().remaining == 0
    cooker.custom_properties.update({**keep_warm, LEFT_TIME: 60})
    assert device.status().remaining == 1439


@pytest.mark.parametrize("model", [MODEL_R2, MODEL_R401])
def test_elapsed_time_without_overflow(cooker: FakeCooker, model: str) -> None:
    """Test values above 65535 seconds are supported."""
    cooker.model = model
    cooker.custom_properties.update(
        {STATUS: 3, MENU: "00000000000004", DURATION: 1440, LEFT_TIME: 72000}
    )
    assert COOKERS[model]("127.0.0.1", "0" * 32).status().remaining == 240


@pytest.mark.parametrize(
    ("menu", "program"),
    [
        ("00000000000001", "fine_rice"),
        # The quotation marks may be part of the value
        ('"0000000000000f"', "extra_quick_rice"),
        ("ffff00000003e8", "Recipe 1000"),
    ],
)
async def test_menu(
    hass: HomeAssistant, cooker: FakeCooker, menu: str, program: str
) -> None:
    """Test the recipe id is located at the end of the menu."""
    cooker.custom_properties[MENU] = menu
    await setup(hass, cooker, MODEL_R2)
    assert value(hass, f"{SENSOR}program") == program


@pytest.mark.parametrize("menu", ["", "xyz", 5])
def test_unexpected_menu(cooker: FakeCooker, menu: Any) -> None:
    """Test an invalid recipe id is reported."""
    cooker.model = MODEL_R2
    cooker.custom_properties[MENU] = menu
    with pytest.raises(CookerException, match="Unexpected menu"):
        R2("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize("key", [STATUS, MENU, DURATION, LEFT_TIME, PRE_TIME])
def test_missing_property(cooker: FakeCooker, key: tuple[int, int]) -> None:
    """Test the essential values are required."""
    cooker.model = MODEL_R2
    del cooker.custom_properties[key]
    with pytest.raises(CookerException, match="Missing properties"):
        R2("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize(
    ("history", "phase"),
    [
        ("191eaa2d", "1"),
        ('"191eaa2daa"', "2"),
        ("19", "0"),
        ("191", STATE_UNKNOWN),
        ("", STATE_UNKNOWN),
        (5, STATE_UNKNOWN),
    ],
)
async def test_history(
    hass: HomeAssistant, cooker: FakeCooker, history: Any, phase: str
) -> None:
    """Test the stage is taken from the history but the temperature isn't."""
    cooker.custom_properties.update({STATUS: 2, TEMPERATURE: 97})
    cooker.wy_results[HISTORY] = {32: history}
    await setup(hass, cooker, MODEL_R2)
    assert value(hass, f"{SENSOR}program_phase_id") == phase
    assert value(hass, f"{SENSOR}temperature") == "97"


@pytest.mark.parametrize(
    ("status", "recipe_id", "requested"),
    [(1, 1, False), (2, 1, True), (2, 2, True), (2, 3, False), (3, 1, False)],
)
async def test_history_of_rice(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    recipe_id: int,
    requested: bool,
) -> None:
    """Test the history is requested only if the cooker records it."""
    cooker.custom_properties.update({STATUS: status, MENU: f"{recipe_id:014x}"})
    await setup(hass, cooker, MODEL_R2)
    actions = [
        (parameters["siid"], parameters["aiid"])
        for command, parameters in cooker.requests
        if command == "action"
    ]
    assert (HISTORY in actions) == requested


@pytest.mark.parametrize("code", [-9999, -30001, -4003])
async def test_device_error_of_history(
    hass: HomeAssistant, cooker: FakeCooker, code: int
) -> None:
    """Test the cooker is available if it doesn't provide the history."""
    cooker.custom_properties[STATUS] = 2
    with patch.object(cooker, "call_miot_action", side_effect=build_device_error(code)):
        await setup(hass, cooker, MODEL_R2)
    assert value(hass, f"{SENSOR}mode") == "running"
    assert value(hass, f"{SENSOR}program_phase_id") == STATE_UNKNOWN


async def test_unknown_temperature(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the temperature is optional."""
    del cooker.custom_properties[TEMPERATURE]
    await setup(hass, cooker, MODEL_R2)
    assert value(hass, f"{SENSOR}temperature") == STATE_UNKNOWN


@pytest.mark.parametrize("model", CUSTOM_MODELS)
async def test_start(hass: HomeAssistant, cooker: FakeCooker, model: str) -> None:
    """Test the settings are part of the profile."""
    await setup(hass, cooker, model)
    await select_taste(hass, "rigid")
    await set_number(hass, START_DELAY, 90)
    await press(hass, START)
    profile = sent_profile(cooker)
    # Ready in 2:30 hours. The food is kept warm.
    assert profile[14:16] == bytes([0x80 | 2, 0x80 | 30])
    assert profile[19] == 2
    # The button of the cooker keeps its position
    assert profile[2] == 0

    cooker.sent.clear()
    await select(hass, "oden")
    await press(hass, START)
    assert sent_profile(cooker)[2] == 5


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the action of the button."""
    await setup(hass, cooker, MODEL_R2)
    await press(hass, STOP)
    assert cooker.sent == [
        ("action", {"did": "call-4-2", "siid": 4, "aiid": 2, "in": []})
    ]


@pytest.mark.parametrize("status", [2, 3, 4, 6, 9, None])
async def test_start_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, status: int | None
) -> None:
    """Test a running program isn't replaced."""
    await setup(hass, cooker, MODEL_R2)
    cooker.custom_properties[STATUS] = status
    with pytest.raises(HomeAssistantError, match="must be idle"):
        await press(hass, START)
    assert not cooker.sent


@pytest.mark.parametrize(("state", "number"), [("on", 1), ("off", 0)])
async def test_display(
    hass: HomeAssistant, cooker: FakeCooker, state: str, number: int
) -> None:
    """Test the display setting."""
    cooker.custom_properties[SHOW_LED] = 1 - number
    await setup(hass, cooker, MODEL_R2)
    assert value(hass, DISPLAY_ALWAYS_ON) == (STATE_OFF if number else STATE_ON)
    await switch(hass, state, DISPLAY_ALWAYS_ON)
    ((command, action),) = cooker.sent
    assert command == "action"
    assert (action["siid"], action["aiid"]) == (4, 7)
    assert action["in"] == [{"piid": 34, "value": number}]


@pytest.mark.parametrize(
    ("model", "device_type"),
    [(MODEL_R2, "0201"), (MODEL_R401, "0102"), (MODEL_ZWZ02, "0201")],
)
def test_device_type(model: str, device_type: str) -> None:
    """Test the profiles belong to the model."""
    for profile in COOKERS[model].programs.values():
        assert profile.startswith(device_type)


@pytest.mark.parametrize("model", CUSTOM_MODELS)
def test_delay_of_quick_rice(model: str) -> None:
    """Test the duration doesn't depend on the delay."""
    profile = CustomProfile(COOKERS[model].programs["extra_quick_rice"])
    profile.set_schedule(60, NOW)
    # 60 minutes of delay and 30 minutes of cooking
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0x80 | 1, 0x80 | 30])
