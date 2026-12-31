"""Test the chunmi.cooker.wy3 and chunmi.cooker.wy4 which use the MIoT protocol."""

from collections.abc import Generator
from datetime import datetime
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy import (
    WyCooker,
    WyProfile,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy3 import Wy3
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy4 import Wy4

from .conftest import (
    MODEL_CMC301,
    MODEL_WY3,
    MODEL_WY4,
    WY_MODELS,
    FakeCooker,
    build_device_error,
)
from .test_controls import COOKING, START, STOP, press, select, sent_profile, setup
from .test_controls import value as state
from .test_device_settings import DISPLAY_ALWAYS_ON, change
from .test_services import build_profile, start

NOW = datetime(2026, 1, 15, 23, 30)
# Recorded at a real chunmi.cooker.wy3 while cooking
INSPECTION_DATA = (
    '"Voltage_234","TopTemp_91","BottomTemp_84","IgbtTemp_48","CommunicationState_0"'
)
SENSOR = "sensor.xiaomi_miio_cooker_"
FINE_RICE = Wy3.programs["fine_rice"]
# Header, recipe id, flags, duration, maximum, minimum, schedule, auto keep warm
CUSTOM = build_profile("010609 00000c0b e1 0100 0400 0100 0080", 133)

STATUS = (2, 1)
FAULT = (2, 2)
MENU_ID = (3, 1)
COOK_TOTAL_TIME = (3, 2)
LEFT_TIME = (3, 3)
NO_PAN_FLAG = (3, 21)
START_COOKING = (3, 1)
CANCEL_COOKING = (3, 2)
SET_SETTING = (3, 5)
GET_SETTING = (3, 6)
GET_INSPECTION_DATA = (3, 7)
GET_HISTORY = (3, 9)


def sent_actions(cooker: FakeCooker) -> list[tuple[int, int]]:
    """Return the actions which change something."""
    assert all(command == "action" for command, _ in cooker.sent)
    return [(action["siid"], action["aiid"]) for _, action in cooker.sent]


@pytest.fixture(autouse=True)
def confirmation_delay() -> Generator[MagicMock]:
    """Don't wait before a program is started."""
    with patch(
        "custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.wy.time"
    ) as mock:
        yield mock.sleep


@pytest.mark.parametrize(
    ("properties", "mode", "remaining", "cooking"),
    [
        ({STATUS: 1}, "waiting", "0", STATE_OFF),
        ({STATUS: 2, LEFT_TIME: 2530}, "running", "42", STATE_ON),
        # The time until the meal is ready
        ({STATUS: 3, LEFT_TIME: 9000}, "pre_cook", "150", STATE_ON),
        ({STATUS: 4, LEFT_TIME: 300}, "auto_keep_warm", "0", STATE_ON),
        ({STATUS: 5}, "error", "0", STATE_ON),
        ({STATUS: 6}, "updating", "0", STATE_OFF),
        ({STATUS: 7}, "finished", "0", STATE_OFF),
        ({STATUS: 8}, "8", "0", STATE_ON),
        # The elapsed time is reported while keeping warm
        (
            {STATUS: 2, MENU_ID: 4, COOK_TOTAL_TIME: 1440, LEFT_TIME: 2400},
            "running",
            "1400",
            STATE_ON,
        ),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    properties: dict[tuple[int, int], int],
    mode: str,
    remaining: str,
    cooking: str,
) -> None:
    """Test the operation modes."""
    cooker.wy_properties.update(properties)
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}mode") == mode
    assert state(hass, f"{SENSOR}remaining") == remaining
    assert state(hass, COOKING) == cooking


@pytest.mark.parametrize(
    ("history", "phase", "stage", "temperature"),
    [
        ("0000191e", "0", "preheating", "30"),
        ("0000191eaa2d", "1", "soaking", "45"),
        ("000019aa2daa62aa63aa64", "4", "simmering", "100"),
        # The next stage has just been started
        ("000019aa", "1", "soaking", "25"),
        ("000019aa1aaa1baa1caa1daa1e", "5", STATE_UNKNOWN, "30"),
        ("0000", STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN),
        ("", STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN),
        ("0000191", STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN),
        (None, STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN),
    ],
)
async def test_stage(
    hass: HomeAssistant,
    cooker: FakeCooker,
    history: str | None,
    phase: str,
    stage: str,
    temperature: str,
) -> None:
    """Test the stage and the temperature are taken from the history."""
    cooker.wy_properties[STATUS] = 2
    cooker.wy_results[GET_HISTORY] = {18: history}
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}program") == "fine_rice"
    assert state(hass, f"{SENSOR}program_phase_id") == phase
    assert state(hass, f"{SENSOR}program_phase") == stage
    assert state(hass, f"{SENSOR}temperature") == temperature
    assert state(hass, f"{SENSOR}taste") == "1"


@pytest.mark.parametrize(
    ("status", "menu_id", "requested"),
    [(1, 1, False), (2, 2, True), (2, 3, False), (3, 1, False), (4, 1, False)],
)
async def test_history_of_rice_programs(
    hass: HomeAssistant, cooker: FakeCooker, status: int, menu_id: int, requested: bool
) -> None:
    """Test the history is requested only if the cooker records it."""
    cooker.wy_properties.update({STATUS: status, MENU_ID: menu_id})
    await setup(hass, cooker, MODEL_WY3)
    actions = [
        (parameters["siid"], parameters["aiid"])
        for command, parameters in cooker.requests
        if command == "action"
    ]
    assert (GET_HISTORY in actions) == requested


@pytest.mark.parametrize("model", [*WY_MODELS])
@pytest.mark.parametrize("status", [1, 2, 3, 4])
async def test_lid_temperature(
    hass: HomeAssistant, cooker: FakeCooker, status: int, model: str
) -> None:
    """Test the temperature is known at any time and independent of the history."""
    cooker.wy_properties.update({STATUS: status, MENU_ID: 3})
    cooker.wy_results[GET_INSPECTION_DATA] = {15: INSPECTION_DATA}
    cooker.wy_results[GET_HISTORY] = {18: "0000"}
    await setup(hass, cooker, model)
    expected = STATE_UNKNOWN if model == MODEL_CMC301 else "91"
    assert state(hass, f"{SENSOR}temperature") == expected


@pytest.mark.parametrize(
    ("data", "temperature"),
    [
        (INSPECTION_DATA, "91"),
        ("TopTemp_0", "0"),
        # The last temperature of the history
        ('"BottomTemp_84"', "45"),
        ('"TopTemp_"', "45"),
        ("", "45"),
        (None, "45"),
        (7, "45"),
    ],
)
async def test_inspection_data(
    hass: HomeAssistant, cooker: FakeCooker, data: Any, temperature: str
) -> None:
    """Test the history is used if the temperature of the lid is missing."""
    cooker.wy_properties[STATUS] = 2
    cooker.wy_results[GET_INSPECTION_DATA] = {15: data}
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}temperature") == temperature
    assert state(hass, f"{SENSOR}program_phase") == "soaking"


async def test_optional_values(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the cooker is available if it rejects the additional requests."""
    cooker.wy_properties.update({STATUS: 2, LEFT_TIME: 60})
    for key in (FAULT, (3, 8), (3, 9), NO_PAN_FLAG):
        del cooker.wy_properties[key]
    cooker.wy_errors = dict.fromkeys(
        (GET_SETTING, GET_INSPECTION_DATA, GET_HISTORY), -4004
    )
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}mode") == "running"
    for name in ("temperature", "error", "rice_id", "taste"):
        assert state(hass, f"{SENSOR}{name}") == STATE_UNKNOWN
    assert state(hass, DISPLAY_ALWAYS_ON) == STATE_UNAVAILABLE


@pytest.mark.parametrize(("model", "device"), [(MODEL_WY3, Wy3), (MODEL_WY4, Wy4)])
@pytest.mark.parametrize("key", [STATUS, MENU_ID, COOK_TOTAL_TIME, LEFT_TIME])
def test_missing_property(
    cooker: FakeCooker, key: tuple[int, int], model: str, device: type[WyCooker]
) -> None:
    """Test the essential values are required."""
    cooker.model = model
    del cooker.wy_properties[key]
    with pytest.raises(CookerException, match="Missing properties"):
        device("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize(
    ("fault", "no_pan", "error"),
    [
        (0, 0, "none"),
        (0, 1, "no_pot"),
        (1, 0, "no_pot"),
        (5, 0, "lid_too_hot"),
        (11, 0, "electronics_failure"),
        (12, 0, "Error 12"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, fault: int, no_pan: int, error: str
) -> None:
    """Test the reason of a failure."""
    cooker.wy_properties.update({FAULT: fault, NO_PAN_FLAG: no_pan})
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}error") == error


async def test_start_and_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the actions of the buttons."""
    await setup(hass, cooker, MODEL_WY3)
    await press(hass, START)
    assert cooker.sent == [
        (
            "action",
            {
                "did": "call-3-1",
                "siid": 3,
                "aiid": 1,
                "in": [{"piid": 10, "value": FINE_RICE}],
            },
        )
    ]

    cooker.sent.clear()
    await press(hass, STOP)
    assert cooker.sent == [
        ("action", {"did": "call-3-2", "siid": 3, "aiid": 2, "in": []})
    ]


async def test_start_of_finished_cooker(
    hass: HomeAssistant, cooker: FakeCooker, confirmation_delay: MagicMock
) -> None:
    """Test the end of the previous program is confirmed first."""
    cooker.wy_properties[STATUS] = 7
    await setup(hass, cooker, MODEL_WY3)
    await press(hass, START)
    assert sent_actions(cooker) == [CANCEL_COOKING, START_COOKING]
    confirmation_delay.assert_called_once_with(0.5)


@pytest.mark.parametrize("status", [2, 3, 4, 5, 6, 8, None])
async def test_start_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, status: int | None
) -> None:
    """Test a running program isn't replaced."""
    await setup(hass, cooker, MODEL_WY3)
    cooker.wy_properties[STATUS] = status
    with pytest.raises(HomeAssistantError, match="must be idle"):
        await press(hass, START)
    assert not cooker.sent


async def test_start_without_status(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test nothing is started if the response of the cooker is empty."""
    await setup(hass, cooker, MODEL_WY3)
    with (
        patch.object(cooker, "get_properties", return_value=[]),
        pytest.raises(HomeAssistantError, match="must be idle"),
    ):
        await press(hass, START)
    assert not cooker.sent


async def test_rejected_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if the cooker rejects the profile."""
    await setup(hass, cooker, MODEL_WY3)
    cooker.wy_errors[START_COOKING] = -4005
    with pytest.raises(HomeAssistantError, match="Error -4005"):
        await press(hass, START)


@pytest.mark.parametrize(
    ("model", "program", "recipe_id", "position", "flags"),
    [
        # Belong to the buttons of the cooker
        (MODEL_WY3, "fine_rice", 1, 1, 0xE1),
        (MODEL_WY3, "congee", 3, 3, 0xE2),
        (MODEL_WY4, "congee", 3, 3, 0xE2),
        # The recipe which is stored at the cooker isn't replaced
        (MODEL_WY3, "brown_rice", 5, 5, 0x61),
        (MODEL_WY3, "cake", 7, 5, 0x08),
        # The recipe ids of the models differ
        (MODEL_WY4, "brown_rice", 10, 5, 0x61),
        (MODEL_WY4, "cake", 6, 5, 0x08),
    ],
)
async def test_position(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    program: str,
    recipe_id: int,
    position: int,
    flags: int,
) -> None:
    """Test the position at the menu and the favorite flag of the sent profile."""
    await setup(hass, cooker, model)
    await select(hass, program)
    await press(hass, START)
    profile = sent_profile(cooker)
    assert (profile[2], profile[6], profile[7]) == (position, recipe_id, flags)


async def test_service(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a profile which isn't provided by the integration."""
    await setup(hass, cooker, MODEL_WY3)
    await start(hass, profile=CUSTOM, duration=100, auto_keep_warm=False)
    assert sent_profile(cooker)[:16].hex() == "01060500000c0b610128040001000000"


@pytest.mark.parametrize("profile", [CUSTOM[:-4] + "0000", CUSTOM[2:], "xy"])
async def test_invalid_profile(
    hass: HomeAssistant, cooker: FakeCooker, profile: str
) -> None:
    """Test nothing is sent if the profile is malformed."""
    await setup(hass, cooker, MODEL_WY3)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=profile)
    assert not cooker.sent


@pytest.mark.parametrize(
    ("setting", "before", "after", "sent"),
    [
        # The other settings are retained
        ("000501", STATE_OFF, STATE_ON, "01050100"),
        ("010500", STATE_ON, STATE_OFF, "00050000"),
        # The last byte is retained if it's reported
        ("00050102", STATE_OFF, STATE_ON, "01050102"),
    ],
)
async def test_display_always_on(
    hass: HomeAssistant,
    cooker: FakeCooker,
    setting: str,
    before: str,
    after: str,
    sent: str,
) -> None:
    """Test the display setting."""
    cooker.wy_results[GET_SETTING] = {12: setting}
    await setup(hass, cooker, MODEL_WY3)
    assert state(hass, DISPLAY_ALWAYS_ON) == before

    await change(hass, DISPLAY_ALWAYS_ON, after)
    assert sent_actions(cooker) == [SET_SETTING]
    assert cooker.sent[0][1]["in"] == [{"piid": 12, "value": sent}]


@pytest.mark.parametrize("setting", ["01", "0105000", "0105000000", "zz0500", None])
async def test_unexpected_settings(
    hass: HomeAssistant, cooker: FakeCooker, setting: str | None
) -> None:
    """Test nothing is written if the other settings are unknown."""
    await setup(hass, cooker, MODEL_WY3)
    cooker.wy_results[GET_SETTING] = {12: setting}
    with pytest.raises(HomeAssistantError, match="Unexpected settings"):
        await change(hass, DISPLAY_ALWAYS_ON, "on")
    assert not cooker.sent


@pytest.mark.parametrize("response", [["ok"], [{"code": 0}], {"out": [1]}])
def test_unexpected_response(response: Any) -> None:
    """Test a response which doesn't belong to the MIoT protocol."""
    device = Wy3("127.0.0.1", "0" * 32)
    # Already known by Home Assistant
    device._model = MODEL_WY3
    with patch.object(device, "send", return_value=response):
        with pytest.raises(CookerException, match="Unexpected response"):
            device.status()
        with pytest.raises(CookerException, match="Unexpected response"):
            device.stop()


@pytest.mark.parametrize("code", [-9999, -30001, -4003])
async def test_device_error_of_optional_action(
    hass: HomeAssistant, cooker: FakeCooker, code: int
) -> None:
    """Test an unknown command doesn't affect the state."""
    call = cooker.call_miot_action

    def fail(action: dict[str, Any]) -> dict[str, Any]:
        if (action["siid"], action["aiid"]) == GET_SETTING:
            raise build_device_error(code)
        return call(action)

    with patch.object(cooker, "call_miot_action", fail):
        await setup(hass, cooker, MODEL_WY3)
    assert state(hass, f"{SENSOR}mode") == "waiting"
    assert state(hass, DISPLAY_ALWAYS_ON) == STATE_UNAVAILABLE


def test_disconnect_during_optional_action(cooker: FakeCooker) -> None:
    """Test a missing response isn't ignored."""
    cooker.model = MODEL_WY3
    error = DeviceException("No response from the device")
    with (
        patch.object(cooker, "call_miot_action", side_effect=error),
        pytest.raises(DeviceException, match="No response"),
    ):
        Wy3("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize(("hardness", "taste"), [(33, 0), (66, 1), (100, 2)])
def test_taste(hardness: int, taste: int) -> None:
    """Test the hardness is sent in three steps."""
    profile = WyProfile(FINE_RICE)
    profile.set_taste(hardness)
    assert bytes.fromhex(profile.to_hex())[19] == taste


def test_schedule() -> None:
    """Test the minutes until the meal is ready are sent regardless of the clock."""
    profile = WyProfile(FINE_RICE)
    profile.set_schedule(95, NOW)
    # 95 minutes delay + 60 minutes cooking, auto keep warm is retained
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0x80 | 2, 0x80 | 35])
    profile.set_schedule(0, NOW)
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0, 0x80])


def test_rejected_options() -> None:
    """Test options which aren't supported by the profile."""
    with pytest.raises(CookerException, match="24 hours"):
        WyProfile(FINE_RICE).set_schedule(1380, NOW)
    with pytest.raises(CookerException, match="is fixed"):
        WyProfile(FINE_RICE).set_duration(70)

    keep_warm = WyProfile(Wy3.programs["keep_warm"])
    with pytest.raises(CookerException, match="schedule"):
        keep_warm.set_schedule(10, NOW)
    with pytest.raises(CookerException, match="keep warm"):
        keep_warm.set_auto_keep_warm(True)
