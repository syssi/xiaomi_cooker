"""Test the xiaomi.cooker.cmk7 which uses the MIoT protocol."""

from datetime import datetime
from typing import Any
from unittest.mock import patch

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.xiaomi.cooker.cmk7 import (
    Cmk7,
    Cmk7Profile,
)

from .conftest import MODEL_CMK7, FakeCooker, build_device_error
from .test_controls import (
    AUTO_KEEP_WARM,
    COOKING,
    DURATION,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    select_taste,
    set_number,
    switch,
)
from .test_controls import setup as setup_model
from .test_controls import value as state

NOW = datetime(2026, 1, 15, 23, 30)
SENSOR = "sensor.xiaomi_miio_cooker_"

STATUS = (2, 1)
LEFT_TIME = (2, 7)
TARGET_TIME = (2, 8)
RECIPE_ID = (2, 9)
HISTORY = (2, 17)


async def setup(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Set up the cooker."""
    await setup_model(hass, cooker, MODEL_CMK7)


def sent_parameters(cooker: FakeCooker) -> list[tuple[int, Any]]:
    """Return the parameters of the start command in front of the profile."""
    ((command, action),) = cooker.sent
    assert command == "action"
    assert (action["siid"], action["aiid"]) == (2, 1)
    return [(item["piid"], item["value"]) for item in action["in"][:-1]]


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
        # The elapsed time is reported by the program keep warm
        (
            {STATUS: 4, RECIPE_ID: 7, TARGET_TIME: 720, LEFT_TIME: 2400},
            "auto_keep_warm",
            "680",
            STATE_ON,
        ),
        (
            {STATUS: 2, RECIPE_ID: 7, TARGET_TIME: 720, LEFT_TIME: 2400},
            "running",
            "680",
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
    cooker.cmk7_properties.update(properties)
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}mode") == mode
    assert state(hass, f"{SENSOR}remaining") == remaining
    assert state(hass, COOKING) == cooking


@pytest.mark.parametrize(
    ("history", "phase", "temperature"),
    [
        ("0000191eaa2d", "1", "45"),
        ("0000", STATE_UNKNOWN, STATE_UNKNOWN),
        ("0000191", STATE_UNKNOWN, STATE_UNKNOWN),
        (5, STATE_UNKNOWN, STATE_UNKNOWN),
        (None, STATE_UNKNOWN, STATE_UNKNOWN),
    ],
)
async def test_history(
    hass: HomeAssistant, cooker: FakeCooker, history: Any, phase: str, temperature: str
) -> None:
    """Test the stage and the temperature are taken from the history."""
    cooker.cmk7_properties.update({STATUS: 2, HISTORY: history})
    await setup(hass, cooker)
    assert state(hass, f"{SENSOR}mode") == "running"
    assert state(hass, f"{SENSOR}program_phase_id") == phase
    assert state(hass, f"{SENSOR}temperature") == temperature


@pytest.mark.parametrize("code", [-9999, -30001, -4003])
async def test_device_error_of_history(
    hass: HomeAssistant, cooker: FakeCooker, code: int
) -> None:
    """Test the cooker is available if it doesn't provide the history."""
    get_property = cooker.get_miot_property

    def fail(item: dict[str, Any]) -> dict[str, Any]:
        if (item["siid"], item["piid"]) == HISTORY:
            raise build_device_error(code)
        return get_property(item)

    cooker.cmk7_properties[STATUS] = 2
    with patch.object(cooker, "get_miot_property", fail):
        await setup(hass, cooker)
    assert state(hass, f"{SENSOR}mode") == "running"
    assert state(hass, f"{SENSOR}temperature") == STATE_UNKNOWN


def test_disconnect_during_request_of_history(cooker: FakeCooker) -> None:
    """Test a missing response isn't ignored."""
    cooker.model = MODEL_CMK7
    cooker.cmk7_properties[STATUS] = 2
    get_property = cooker.get_miot_property

    def fail(item: dict[str, Any]) -> dict[str, Any]:
        if (item["siid"], item["piid"]) == HISTORY:
            raise DeviceException("No response from the device")
        return get_property(item)

    with (
        patch.object(cooker, "get_miot_property", fail),
        pytest.raises(DeviceException, match="No response"),
    ):
        Cmk7("127.0.0.1", "0" * 32).status()


@pytest.mark.parametrize("response", [{"code": 0}, {"value": "0000191eaa2d"}, None])
async def test_unexpected_response_of_history(
    hass: HomeAssistant, cooker: FakeCooker, response: dict[str, Any] | None
) -> None:
    """Test the cooker is available if the response is incomplete."""
    get_property = cooker.get_miot_property

    def respond(item: dict[str, Any]) -> Any:
        if (item["siid"], item["piid"]) == HISTORY:
            return response and {**item, **response}
        return get_property(item)

    cooker.cmk7_properties[STATUS] = 2
    with patch.object(cooker, "get_miot_property", respond):
        await setup(hass, cooker)
    assert state(hass, f"{SENSOR}mode") == "running"
    assert state(hass, f"{SENSOR}temperature") == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("status", "recipe_id", "requested"),
    [(1, 1, False), (2, 1, True), (2, 2, False), (4, 1, False)],
)
async def test_history_of_fine_rice(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    recipe_id: int,
    requested: bool,
) -> None:
    """Test the history is requested only if the cooker records it."""
    cooker.cmk7_properties.update({STATUS: status, RECIPE_ID: recipe_id})
    await setup(hass, cooker)
    properties = [
        (item["siid"], item["piid"])
        for command, parameters in cooker.requests
        if command == "get_properties"
        for item in parameters
    ]
    assert (HISTORY in properties) == requested


@pytest.mark.parametrize("key", [STATUS, LEFT_TIME, TARGET_TIME, RECIPE_ID])
def test_missing_property(cooker: FakeCooker, key: tuple[int, int]) -> None:
    """Test the essential values are required."""
    cooker.model = MODEL_CMK7
    del cooker.cmk7_properties[key]
    with pytest.raises(CookerException, match="Missing properties"):
        Cmk7("127.0.0.1", "0" * 32).status()


async def test_parameters(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the order, the types and the values match the profile."""
    await setup(hass, cooker)
    await press(hass, START)
    # Duration, auto keep warm, rice, taste, ready time and recipe id
    parameters = [(8, 0), (6, True), (12, 1), (14, 1), (10, 0), (9, 1)]
    assert sent_parameters(cooker) == parameters
    # A number is rejected by the cooker
    assert sent_parameters(cooker)[1][1] is True

    cooker.sent.clear()
    await select_taste(hass, "rigid")
    await set_number(hass, START_DELAY, 90)
    await switch(hass, "off", AUTO_KEEP_WARM)
    await press(hass, START)
    parameters = [(8, 0), (6, False), (12, 1), (14, 2), (10, 150), (9, 1)]
    assert sent_parameters(cooker) == parameters

    cooker.sent.clear()
    await select(hass, "congee")
    await set_number(hass, DURATION, 120)
    await press(hass, START)
    parameters = [(8, 120), (6, True), (12, 1), (14, 1), (10, 0), (9, 3)]
    assert sent_parameters(cooker) == parameters

    cooker.sent.clear()
    await select(hass, "keep_warm")
    await press(hass, START)
    parameters = [(8, 720), (6, False), (12, 1), (14, 1), (10, 0), (9, 7)]
    assert sent_parameters(cooker) == parameters


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the action of the button."""
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == [
        ("action", {"did": "call-2-2", "siid": 2, "aiid": 2, "in": []})
    ]


async def test_start_of_finished_cooker(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the end of the previous program needn't be confirmed."""
    cooker.cmk7_properties[STATUS] = 7
    await setup(hass, cooker)
    await press(hass, START)
    assert len(cooker.sent) == 1


@pytest.mark.parametrize("status", [2, 3, 4, 5, 6, 8, None])
async def test_start_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, status: int | None
) -> None:
    """Test a running program isn't replaced."""
    await setup(hass, cooker)
    cooker.cmk7_properties[STATUS] = status
    with pytest.raises(HomeAssistantError, match="must be idle"):
        await press(hass, START)
    assert not cooker.sent


async def test_rejected_start(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if the cooker rejects the profile."""
    await setup(hass, cooker)
    cooker.wy_errors[2, 1] = -4005
    with pytest.raises(HomeAssistantError, match="Error -4005"):
        await press(hass, START)


@pytest.mark.parametrize(("hardness", "taste"), [(33, 0), (66, 1), (100, 2)])
def test_taste(hardness: int, taste: int) -> None:
    """Test the profile contains the percentage."""
    profile = Cmk7Profile(Cmk7.programs["fine_rice"])
    profile.set_taste(hardness)
    assert bytes.fromhex(profile.to_hex())[19] == hardness
    assert profile.taste == taste


@pytest.mark.parametrize(
    ("program", "before", "after"),
    [("fine_rice", 4, 4), ("congee", 0, 4), ("keep_warm", 0, 0)],
)
def test_keep_warm_duration(program: str, before: int, after: int) -> None:
    """Test the food is kept warm for 4 hours if the profile doesn't define it."""
    profile = Cmk7Profile(Cmk7.programs[program])
    assert bytes.fromhex(profile.to_hex())[23:25] == bytes([before, 0])
    profile.set_keep_warm_duration()
    assert bytes.fromhex(profile.to_hex())[23:25] == bytes([after, 0])


def test_schedule() -> None:
    """Test the minutes until the meal is ready are sent."""
    profile = Cmk7Profile(Cmk7.programs["fine_rice"])
    assert profile.ready_time == 0
    profile.set_schedule(95, NOW)
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0x80 | 2, 0x80 | 35])
    assert profile.ready_time == 155
