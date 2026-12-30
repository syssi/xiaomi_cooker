"""Test the entities, the states and the commands of each model.

The snapshots contain everything a user or a cooker can notice. They must not change
if the code is restructured.
"""

from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry
from syrupy.assertion import SnapshotAssertion

from custom_components.xiaomi_miio_cooker.const import SUPPORTED_MODELS

from .conftest import (
    FINISHED,
    IDLE,
    KEEP_WARM,
    MODEL_EH402,
    MODEL_MULTI,
    MODEL_NORMAL2,
    MODEL_NORMALCD1,
    MULTI_MODELS,
    NORMALCD1_IDLE,
    NORMALCD1_RUNNING,
    NORMALCD1_STOPPED,
    RUNNING,
    FakeCooker,
)
from .test_controls import (
    AUTO_KEEP_WARM,
    COOKING,
    DURATION,
    FAVORITE,
    MODELS_WITH_PROGRAMS,
    PROGRAM,
    START,
    START_DELAY,
    STOP,
    SYNCHRONIZE_CLOCK,
    TASTE,
    press,
    select,
    select_taste,
    set_number,
    setup,
    switch,
    value,
)

ATTRIBUTES = (
    "options", "min", "max", "step", "unit_of_measurement", "device_class",
    "state_class", "friendly_name",
)  # fmt: skip

CLASSIC_STATUS = {
    "waiting": IDLE,
    "running": RUNNING,
    "autokeepwarm": KEEP_WARM,
    "finished": FINISHED,
    "precook": [
        "precook", "0001", "00000064ff", "45", "26", "1108", "60",
        "0204", "050415", "0003001a", "0100", IDLE[11],
    ],
    "set01": ["set01", "0001", "clocktime", *IDLE[3:]],
    # Never observed but known by python-miio
    "finish": ["finish", *IDLE[1:]],
    "cancel": ["cancel", *IDLE[1:]],
    # The custom property of the press1 is shorter
    "short_custom": [*RUNNING[:11], RUNNING[11][:24]],
}  # fmt: skip


NORMALCD1_STATUS = {
    "idle": NORMALCD1_IDLE,
    "running": NORMALCD1_RUNNING,
    "stopped": NORMALCD1_STOPPED,
    # Never observed
    "keep_warm": [3, *NORMALCD1_RUNNING[1:]],
    "precook": [4, *NORMALCD1_IDLE[1:]],
    "error": [8, *NORMALCD1_IDLE[1:]],
    "unknown": [6, *NORMALCD1_IDLE[1:]],
    # The elapsed time is reported
    "keep_warm_program": [2, "0000000004", 0, 0, *NORMALCD1_RUNNING[4:]],
}


def get_entities(
    hass: HomeAssistant, entry: MockConfigEntry
) -> dict[str, dict[str, Any]]:
    """Return all entities of a cooker."""
    registry = er.async_get(hass)
    entities = {}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        state = hass.states.get(entity.entity_id)
        assert state is not None
        entities[entity.entity_id] = {
            "unique_id": entity.unique_id,
            "entity_category": entity.entity_category,
            "state": state.state,
            **{key: state.attributes.get(key) for key in ATTRIBUTES},
        }
    return dict(sorted(entities.items()))


def get_states(hass: HomeAssistant) -> dict[str, str]:
    """Return the states of all entities."""
    return {
        state.entity_id: state.state
        for state in sorted(hass.states.async_all(), key=lambda state: state.entity_id)
        if "xiaomi_miio_cooker" in state.entity_id
    }


@pytest.fixture(autouse=True)
def time(freezer: FrozenDateTimeFactory) -> None:
    """Freeze the time because the start delay depends on it."""
    freezer.move_to("2026-01-15 17:00:00+00:00")


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_entities(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, model: str
) -> None:
    """Test the entities of an idle cooker."""
    entry = await setup(hass, cooker, model)
    assert get_entities(hass, entry) == snapshot


@pytest.mark.parametrize("status", CLASSIC_STATUS)
async def test_states(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, status: str
) -> None:
    """Test the states of the chunmi.cooker.normal2."""
    cooker.properties = CLASSIC_STATUS[status]
    cooker.history = "262d2eaa"
    await setup(hass, cooker, MODEL_NORMAL2)
    assert get_states(hass) == snapshot


@pytest.mark.parametrize("status", [1, 2, 3, 4, 6])
async def test_states_of_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, status: int
) -> None:
    """Test the states of the chunmi.cooker.eh1."""
    cooker.multi_properties.update(status=status, phase=status, t_pre=17)
    cooker.history = "262d2eaa"
    await setup(hass, cooker, MODEL_MULTI)
    assert get_states(hass) == snapshot


@pytest.mark.parametrize("status", [1, 2, 3, 4, 6, 8, 10])
async def test_states_of_eh402(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, status: int
) -> None:
    """Test the states of the chunmi.cooker.eh402."""
    cooker.multi_properties.update(status=status, phase=status, t_pre=17)
    cooker.multi_properties["favs"] = "00000123"
    cooker.history = "262d2eaa"
    await setup(hass, cooker, MODEL_EH402)
    assert get_states(hass) == snapshot


@pytest.mark.parametrize("status", NORMALCD1_STATUS)
async def test_states_of_normalcd1(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, status: str
) -> None:
    """Test the states of the chunmi.cooker.normalcd1."""
    cooker.normalcd1_properties = NORMALCD1_STATUS[status]
    await setup(hass, cooker, MODEL_NORMALCD1)
    assert get_states(hass) == snapshot


@pytest.mark.parametrize("model", MODELS_WITH_PROGRAMS)
async def test_programs(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, model: str
) -> None:
    """Test the profiles sent by default and after changing all settings."""
    await setup(hass, cooker, model)
    state = hass.states.get(PROGRAM)
    assert state is not None

    for program in state.attributes["options"]:
        await select(hass, program)
        await press(hass, START)

        if value(hass, DURATION) != STATE_UNAVAILABLE:
            duration = hass.states.get(DURATION)
            assert duration is not None
            maximum = duration.attributes["max"]
            if model in MULTI_MODELS and program == "keep_warm":
                # There must be time left for the start delay
                maximum = 600
            await set_number(hass, DURATION, maximum)
        if (
            hass.states.get(START_DELAY)
            and value(hass, START_DELAY) != STATE_UNAVAILABLE
        ):
            await set_number(hass, START_DELAY, 90)
        if (
            hass.states.get(AUTO_KEEP_WARM)
            and value(hass, AUTO_KEEP_WARM) != STATE_UNAVAILABLE
        ):
            is_on = value(hass, AUTO_KEEP_WARM) == STATE_ON
            await switch(hass, "off" if is_on else "on")
        if hass.states.get(TASTE) and value(hass, TASTE) != STATE_UNAVAILABLE:
            await select_taste(hass, "rigid")
        await press(hass, START)

    assert cooker.sent == snapshot


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_communication(
    hass: HomeAssistant, cooker: FakeCooker, snapshot: SnapshotAssertion, model: str
) -> None:
    """Test all commands including the queries of the state."""
    await setup(hass, cooker, model)
    if hass.states.get(FAVORITE):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": FAVORITE, "option": "yogurt"},
            blocking=True,
        )
    if hass.states.get("number.xiaomi_miio_cooker_display_timeout"):
        await set_number(hass, "number.xiaomi_miio_cooker_display_timeout", 7)
    if hass.states.get(SYNCHRONIZE_CLOCK):
        await press(hass, SYNCHRONIZE_CLOCK)

    cooker.properties = RUNNING
    cooker.multi_properties["status"] = 2
    cooker.normalcd1_properties = NORMALCD1_RUNNING
    cooker.normalcd2_properties = NORMALCD1_RUNNING
    cooker.k1pro1_properties["status"] = 2
    if hass.states.get(COOKING):
        await switch(hass, "on", COOKING)
    cooker.pre_properties["status"] = 2
    cooker.wy_properties[2, 1] = 2
    cooker.cmk7_properties[2, 1] = 2
    cooker.custom_properties[4, 17] = 2
    cooker.mini1_properties[5, 4] = 2
    await press(hass, STOP)
    assert cooker.requests == snapshot
