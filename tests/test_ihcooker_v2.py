"""Test the chunmi.ihcooker.v2."""

from typing import Any

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.ihcooker.v2 import IhCookerV2

from .conftest import MODEL_IHCOOKER_V2, FakeCooker
from .test_controls import STOP, press, setup, value
from .test_services import RICE, start

SENSOR = "sensor.xiaomi_miio_cooker_"
LEFT_TIME = (2, 5)
MENU = (3, 1)
PHASE = (3, 2)
STATUS = (3, 3)
COOK_TIME = (3, 4)
TEMPERATURE = (3, 7)
TARGET_TEMPERATURE = (3, 8)
POWER_LEVEL = (3, 9)
ERROR_CODE = (3, 13)
FINISH = (3, 27)
CANCEL_COOKING = (2, 2)
# The recipe is called Rice
HEATING = {
    MENU: "080000001e" + "52696365" + "00" * 9,
    PHASE: 3,
    STATUS: 2,
    COOK_TIME: 75,
    LEFT_TIME: 70,
    TEMPERATURE: 60,
    TARGET_TEMPERATURE: 65,
    POWER_LEVEL: 20,
}


def values(hass: HomeAssistant, *keys: str) -> tuple[str | None, ...]:
    """Return the states of the sensors."""
    return tuple(value(hass, SENSOR + key) for key in keys)


@pytest.mark.parametrize(
    ("status", "mode", "remaining", "power_level", "target", "is_idle"),
    [
        (1, "waiting", "0", "0", STATE_UNKNOWN, True),
        (2, "running", "70", "20", "65", False),
        (4, "pre_cook", STATE_UNKNOWN, "20", "65", False),
        (8, "error", "70", "20", "65", False),
        (9, "timing", "70", "20", "65", False),
        (10, "running", "70", "20", "65", False),
        (11, "shutdown", "0", "0", STATE_UNKNOWN, True),
        (12, "pause", "70", "20", "65", False),
        (14, "add_ingredients", "70", "20", "65", False),
        (18, "finished", "0", "0", STATE_UNKNOWN, True),
        (19, "finished", "0", "0", STATE_UNKNOWN, True),
        (20, "updating", "0", "0", STATE_UNKNOWN, True),
        # An unknown state isn't handled as idle
        (21, "21", "70", "20", "65", False),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    mode: str,
    remaining: str,
    power_level: str,
    target: str,
    is_idle: bool,
) -> None:
    """Test the state in all modes. Previous values are ignored if it's idle."""
    cooker.ihcooker_v2_properties.update({**HEATING, STATUS: status})
    entry = await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert values(hass, "mode", "remaining", "power_level", "target_temperature") == (
        mode,
        remaining,
        power_level,
        target,
    )
    assert values(
        hass, "program", "recipe_name", "duration", "temperature", "program_phase_id"
    ) == ("Recipe 30", "Rice", "75", "60", "3")
    state = entry.runtime_data.data.status
    assert state.is_idle == is_idle
    assert state.device_settings is None
    assert state.favorite is None


@pytest.mark.parametrize(
    ("status", "mode"), [(1, "finished"), (2, "running"), (8, "error")]
)
async def test_finish(
    hass: HomeAssistant, cooker: FakeCooker, status: int, mode: str
) -> None:
    """Test the end is shown but never hides that the cooker is heating."""
    cooker.ihcooker_v2_properties.update({**HEATING, STATUS: status, FINISH: 1})
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert values(hass, "mode") == (mode,)


async def test_fixed_power_level(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test there is no target temperature if the power level is fixed."""
    cooker.ihcooker_v2_properties.update({**HEATING, TARGET_TEMPERATURE: 0})
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert values(hass, "power_level", "target_temperature") == ("20", STATE_UNKNOWN)


@pytest.mark.parametrize(
    ("code", "error"),
    [
        (0, "none"),
        (2, "no_pot"),
        (5, "pot_too_hot"),
        (12, "electronics_failure"),
        (6, "Error 6"),
    ],
)
async def test_error(
    hass: HomeAssistant, cooker: FakeCooker, code: int, error: str
) -> None:
    """Test the reason of a failure."""
    cooker.ihcooker_v2_properties[ERROR_CODE] = code
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert values(hass, "error") == (error,)


@pytest.mark.parametrize("menu", [None, "", "08", "xy"])
async def test_missing_values(
    hass: HomeAssistant, cooker: FakeCooker, menu: str | None
) -> None:
    """Test the state is sufficient."""
    properties: dict[tuple[int, int], Any] = {STATUS: 2, MENU: menu}
    cooker.ihcooker_v2_properties = properties
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert values(hass, "mode") == ("running",)
    keys = ("program", "recipe_name", "temperature", "remaining", "duration", "error")
    assert set(values(hass, *keys)) == {STATE_UNKNOWN}


def test_missing_state(cooker: FakeCooker) -> None:
    """Test the state is required."""
    cooker.model = MODEL_IHCOOKER_V2
    del cooker.ihcooker_v2_properties[STATUS]
    with pytest.raises(CookerException, match="Missing properties: status"):
        IhCookerV2("127.0.0.1", "0" * 32).status()


async def test_stop_only(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the cooker can be stopped but not started."""
    cooker.ihcooker_v2_properties.update(HEATING)
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    assert [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ] == [STOP]

    with pytest.raises(ServiceValidationError, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent

    await press(hass, STOP)
    assert cooker.sent == [
        ("action", {"did": "call-2-2", "siid": 2, "aiid": 2, "in": []})
    ]


async def test_rejected_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the user is informed if the cooker rejects the command."""
    cooker.wy_errors[CANCEL_COOKING] = -4005
    await setup(hass, cooker, MODEL_IHCOOKER_V2)
    with pytest.raises(HomeAssistantError, match="Error -4005"):
        await press(hass, STOP)
