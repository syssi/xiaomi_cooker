"""Test the cooking robot imibar.cooker.mbihr3."""

from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.const import DOMAIN
from custom_components.xiaomi_miio_cooker.devices.imibar.cooker.mbihr3 import decode

from .conftest import MODEL_ROBOT, ROBOT_IDLE, FakeCooker
from .test_controls import MODE, STOP, press, setup, value
from .test_services import RICE, start

RICE_COOK, STATE, HOURS, MINUTES, PALATE, COOK, TIME_S = 0, 1, 9, 10, 13, 18, 19


def robot(**changes: Any) -> list[Any]:
    """Return the properties of a robot which is ready in 1 hour and 44 minutes."""
    properties: list[Any] = [*ROBOT_IDLE]
    properties[HOURS] = "1"
    properties[MINUTES] = "*"
    for name, new in changes.items():
        properties[globals()[name]] = new
    return properties


def sensor(hass: HomeAssistant, name: str) -> str:
    """Return the state of a sensor."""
    return value(hass, f"sensor.xiaomi_miio_cooker_{name}")


@pytest.mark.parametrize(
    ("character", "number"),
    [
        ("0", 0), ("9", 9), (":", 10), ("?", 15), ("H", 24), ("[", 43), ("*", 44),
        ("]", 45), ("_", 47), ("+", 48), ("a", 49), ("k", 59), (7, 7),
        ("l", None), ("/", None), ("", None), ("10", None), (None, None),
    ],
)  # fmt: skip
def test_decode(character: Any, number: int | None) -> None:
    """Test the numbers are encoded as a single character."""
    assert decode(character) == number


@pytest.mark.parametrize(
    ("state", "mode", "remaining", "stage"),
    [
        ("0", "Waiting", STATE_UNKNOWN, STATE_UNKNOWN),
        ("1", "PreCook", "104", "Waiting for the delayed start"),
        ("2", "Running", "104", "Adding rice"),
        ("3", "Running", "104", "Washing rice"),
        ("4", "Running", "104", "Cooking"),
        (4, "Running", "104", "Cooking"),
        ("5", "Running", "104", "Adding water"),
        ("6", "Running", "104", "Heating over a slow fire"),
        ("7", "Running", "104", "Boiling at full load"),
        ("8", "Running", "104", "Braising rice"),
        ("9", "AutoKeepWarm", STATE_UNKNOWN, "Keeping warm"),
        (":", "Cleaning", STATE_UNKNOWN, "Cleaning"),
        (";", "Disinfecting", STATE_UNKNOWN, "Disinfecting"),
        ("<", "EmptyingRiceBox", STATE_UNKNOWN, "Emptying the rice box"),
        ("=", "Unknown", STATE_UNKNOWN, STATE_UNKNOWN),
        ("", "Unknown", STATE_UNKNOWN, STATE_UNKNOWN),
    ],
)
async def test_states(
    hass: HomeAssistant,
    cooker: FakeCooker,
    state: Any,
    mode: str,
    remaining: str,
    stage: str,
) -> None:
    """Test all states."""
    cooker.robot_properties = robot(STATE=state)
    entry = await setup(hass, cooker, MODEL_ROBOT)
    assert value(hass, MODE) == mode
    assert sensor(hass, "remaining") == remaining
    assert sensor(hass, "stage_name") == stage
    assert sensor(hass, "temperature") == STATE_UNKNOWN
    assert entry.runtime_data.data.status.is_idle == (state == "0")


@pytest.mark.parametrize(
    ("changes", "program", "program_id", "duration", "rice_id"),
    [
        ({"PALATE": "6"}, "sweet_rice", "6", STATE_UNKNOWN, "1"),
        ({"PALATE": "5"}, "Recipe 5", "5", STATE_UNKNOWN, "1"),
        ({"RICE_COOK": "2", "TIME_S": "3"}, "soup", "101", "180", STATE_UNKNOWN),
        (
            {"RICE_COOK": "2", "COOK": "4", "TIME_S": "?"},
            "steamed_fish", "104", "15", STATE_UNKNOWN,
        ),
        (
            {"RICE_COOK": "2", "COOK": "4", "TIME_S": "~"},
            "steamed_fish", "104", STATE_UNKNOWN, STATE_UNKNOWN,
        ),
        (
            {"RICE_COOK": "2", "COOK": "=", "TIME_S": "5"},
            "warm_up_rice", "113", STATE_UNKNOWN, STATE_UNKNOWN,
        ),
    ],
)  # fmt: skip
async def test_program(
    hass: HomeAssistant,
    cooker: FakeCooker,
    changes: dict[str, Any],
    program: str,
    program_id: str,
    duration: str,
    rice_id: str,
) -> None:
    """Test the rice programs are distinguished from the other ones."""
    cooker.robot_properties = robot(STATE="4", **changes)
    await setup(hass, cooker, MODEL_ROBOT)
    assert sensor(hass, "program") == program
    assert sensor(hass, "program_id") == program_id
    assert sensor(hass, "duration") == duration
    assert sensor(hass, "rice_id") == rice_id


async def test_unknown_remaining_time(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test an unknown character isn't shown as a number."""
    cooker.robot_properties = robot(STATE="4", MINUTES="~")
    await setup(hass, cooker, MODEL_ROBOT)
    assert sensor(hass, "remaining") == STATE_UNKNOWN


async def test_incomplete_state(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test an incomplete response is rejected."""
    entry = await setup(hass, cooker, MODEL_ROBOT)
    cooker.robot_properties = ROBOT_IDLE[:20]
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert value(hass, MODE) == STATE_UNAVAILABLE


# The second response is a reminder: There is rice in the pot already
@pytest.mark.parametrize("response", [["0", "0"], [0, 0], ["0", ";"]])
async def test_stop(
    hass: HomeAssistant, cooker: FakeCooker, response: list[Any]
) -> None:
    """Test the cooker can be stopped but not started."""
    cooker.robot_properties = robot(STATE="4")
    cooker.stop_response = response
    await setup(hass, cooker, MODEL_ROBOT)
    controls = [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ]
    assert controls == [STOP]

    with pytest.raises(ServiceValidationError, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent
    await press(hass, STOP)
    assert cooker.sent == [("Set_Off", ["1"])]


@pytest.mark.parametrize("response", [["4", "1"], ["4"], []])
async def test_rejected_stop(
    hass: HomeAssistant, cooker: FakeCooker, response: list[Any]
) -> None:
    """Test the user is informed if the cooker wasn't stopped."""
    cooker.stop_response = response
    await setup(hass, cooker, MODEL_ROBOT)
    with pytest.raises(HomeAssistantError, match="refused to stop"):
        await press(hass, STOP)
    with pytest.raises(HomeAssistantError, match="refused to stop"):
        await hass.services.async_call(DOMAIN, "stop", blocking=True)
