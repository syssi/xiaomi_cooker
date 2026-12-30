"""Test the sensors."""

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import SOURCE_IMPORT, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_TOKEN, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.xiaomi_miio_cooker.const import (
    CONF_MODEL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.classic import (
    PROPERTIES,
)

from .conftest import (
    FINISHED,
    HOST,
    IDLE,
    KEEP_WARM,
    MODEL_MULTI,
    RUNNING,
    TOKEN,
    UNIQUE_ID,
    FakeCooker,
)
from .test_controls import setup

PREFIX = "sensor.xiaomi_miio_cooker_"
SENSORS = {
    "mode", "temperature", "remaining", "duration", "favorite",
    "rice_id", "taste", "taste_phase", "program_phase", "program_phase_id",
    "program_phase_description",
    "program", "error",
}  # fmt: skip
# The entity ids of the YAML setup must never change
YAML_KEYS = {
    "program_phase": "stage_name",
    "program_phase_id": "state",
    "program_phase_description": "stage_description",
}


def get_state(hass: HomeAssistant, name: str) -> str:
    """Return the state of a sensor."""
    state = hass.states.get(PREFIX + name)
    assert state is not None
    return state.state


def assert_options(hass: HomeAssistant, name: str, model: str, current: str) -> None:
    """Check the possible values consist of the programs and the current value."""
    state = hass.states.get(PREFIX + name)
    assert state is not None
    assert state.attributes["device_class"] == SensorDeviceClass.ENUM
    options = state.attributes["options"]
    assert set(options) == {*COOKERS[model].programs, current}
    assert len(options) == len(set(options))


async def update(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Trigger the next update."""
    freezer.tick(DEFAULT_SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(
    ("source", "title", "prefix", "keys"),
    [
        (SOURCE_USER, "Xiaomi Miio Cooker", PREFIX, {}),
        (SOURCE_USER, "Kitchen", "sensor.kitchen_", {}),
        # The ids of the YAML setup didn't depend on the name
        (SOURCE_IMPORT, "Kitchen", PREFIX, YAML_KEYS),
    ],
)
async def test_entity_ids(
    hass: HomeAssistant,
    cooker: FakeCooker,
    entity_registry: er.EntityRegistry,
    source: str,
    title: str,
    prefix: str,
    keys: dict[str, str],
) -> None:
    """Test the ids follow the name of the cooker unless it was imported."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        source=source,
        title=title,
        unique_id=UNIQUE_ID,
        data={
            CONF_HOST: HOST,
            CONF_TOKEN: TOKEN,
            CONF_MODEL: "chunmi.cooker.normal2",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entities = [
        entity
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if entity.domain == "sensor"
    ]
    assert {entity.entity_id: entity.unique_id for entity in entities} == {
        prefix + keys.get(key, key): f"{UNIQUE_ID}_{key}" for key in SENSORS
    }
    state = hass.states.get(prefix + keys.get("program_phase", "program_phase"))
    assert state is not None
    assert state.name == f"{title} Program phase"


async def test_update_and_availability(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test the sensors follow the cooker."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "mode") == "Waiting"
    assert get_state(hass, "favorite") == "cake"
    assert get_state(hass, "program_phase") == STATE_UNKNOWN

    cooker.properties = RUNNING
    cooker.history = "262d2e"
    await update(hass, freezer)
    assert get_state(hass, "mode") == "Running"
    assert get_state(hass, "remaining") == "58"
    assert get_state(hass, "temperature") == "46"
    assert get_state(hass, "program_phase") != STATE_UNKNOWN

    cooker.disconnect()
    await update(hass, freezer)
    assert all(get_state(hass, name) == STATE_UNAVAILABLE for name in SENSORS)

    cooker.error = None
    cooker.properties = IDLE
    await update(hass, freezer)
    assert get_state(hass, "mode") == "Waiting"
    assert get_state(hass, "temperature") == "29"
    assert get_state(hass, "program_phase") == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("stage", "name"),
    [
        (0, "Quickly preheat"),
        (1, "Absorb water at moderate temp."),
        (2, "Absorb water at moderate temp."),
        (3, "Operate at full load to boil rice"),
        (6, "Operate at full load to boil rice"),
        (7, "High temperature gelatinization"),
        (8, "Steaming"),
        (9, "Unknown stage"),
        (10, "Cook rice over a slow fire"),
        (11, "Cook rice over a slow fire"),
        (16, "Cooking finished"),
        (17, "Cooking finished"),
    ],
)
async def test_program_phase(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    stage: int,
    name: str,
) -> None:
    """Test the names of the cooking stages."""
    cooker.properties = [*RUNNING[:2], f"{stage:02x}000064ff", *RUNNING[3:]]
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "program_phase_id") == str(stage)
    assert get_state(hass, "program_phase") == name


@pytest.mark.parametrize(
    ("mode", "stage"),
    [("set01", "clocktime"), ("set02", "precook"), ("set03", "cooktime")],
)
async def test_unknown_mode(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    mode: str,
    stage: str,
) -> None:
    """Test the entities stay available if python-miio doesn't know the mode."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    cooker.properties = [mode, IDLE[1], stage, *IDLE[3:]]
    await update(hass, freezer)
    assert get_state(hass, "mode") == mode
    assert get_state(hass, "temperature") == "29"
    assert get_state(hass, "program_phase") == STATE_UNKNOWN
    # The favorite can be changed in idle mode only
    favorite = hass.states.get("select.xiaomi_miio_cooker_favorite")
    assert favorite is not None
    assert favorite.state == STATE_UNAVAILABLE

    cooker.properties = IDLE
    await update(hass, freezer)
    assert get_state(hass, "mode") == "Waiting"


@pytest.mark.parametrize(
    ("properties", "history", "temperature"),
    [
        pytest.param(IDLE, "0", "29", id="idle"),
        pytest.param(RUNNING, "262d2e", "46", id="history"),
        pytest.param(RUNNING, "262d2eaa", "46", id="history-ends-with-marker"),
        pytest.param(RUNNING, "aa", "47", id="history-without-measurement"),
        pytest.param(RUNNING, "0", "47", id="no-history"),
        pytest.param(KEEP_WARM, "0", "97", id="keep-warm"),
        pytest.param(FINISHED, "0", "87", id="stopped-while-keeping-warm"),
        pytest.param([*FINISHED[:-1], "ff"], "0", STATE_UNKNOWN, id="no-custom"),
    ],
)
async def test_temperature(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    properties: list[str],
    history: str,
    temperature: str,
) -> None:
    """Test the sources of the temperature."""
    cooker.properties = properties
    cooker.history = history
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "temperature") == temperature


@pytest.mark.parametrize(
    ("taste", "phase"),
    [(0, "0"), (1, "1"), (2, "2"), (33, "1"), (66, "2"), (100, "2")],
)
async def test_taste_phase(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    taste: int,
    phase: str,
) -> None:
    """Test the taste is reported in percent or in three steps."""
    cooker.properties = [*RUNNING[:2], f"010000{taste:02x}ff", *RUNNING[3:]]
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "taste") == str(taste)
    assert get_state(hass, "taste_phase") == phase


async def test_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker, freezer: FrozenDateTimeFactory
) -> None:
    """Test the sensors of the chunmi.cooker.eh1."""
    cooker.model = MODEL_MULTI
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_NAME,
        unique_id=UNIQUE_ID,
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_MODEL: MODEL_MULTI},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "mode") == "Waiting"
    assert get_state(hass, "temperature") == "29"

    cooker.multi_properties["status"] = 2
    cooker.multi_properties["phase"] = 2
    cooker.history = "262d2f"
    await update(hass, freezer)
    assert get_state(hass, "mode") == "Running"
    assert get_state(hass, "remaining") == "94"
    assert get_state(hass, "temperature") == "47"
    assert get_state(hass, "taste") == "3"
    assert get_state(hass, "rice_id") == "7"


@pytest.mark.parametrize(
    ("model", "menu", "program"),
    [
        ("chunmi.cooker.normal2", "0001", "fine_rice"),
        ("chunmi.cooker.normal2", "0004", "keep_warm"),
        ("chunmi.cooker.normal2", "0100", "cake"),
        ("chunmi.cooker.normal2", "0103", "steaming"),
        ("chunmi.cooker.normal2", "064f", "stewed_soup"),
        ("chunmi.cooker.normal2", "0123", "Recipe 291"),
        ("chunmi.cooker.press1", "0003", "congee"),
        ("chunmi.cooker.press1", "0105", "extra_quick_rice"),
        # Not provided for this model
        ("chunmi.cooker.normal2", "0105", "Recipe 261"),
        (MODEL_MULTI, "0101" + "0" * 35 + "2", "quick_rice"),
        (MODEL_MULTI, "0505" + "0" * 35 + "9", "cake"),
        (MODEL_MULTI, "0505" + "0" * 32 + "0afe", "cake"),
        (MODEL_MULTI, "0505" + "0" * 35 + "c", "oden"),
        (MODEL_MULTI, "0606" + "0" * 34 + "10", "Recipe 16"),
    ],
)
async def test_program(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    menu: str,
    program: str,
) -> None:
    """Test the name of the program."""
    cooker.properties = [IDLE[0], menu, *IDLE[2:]]
    cooker.multi_properties["menu"] = menu
    await setup(hass, cooker, model)
    assert get_state(hass, "program") == program
    assert_options(hass, "program", model, program)


@pytest.mark.parametrize(
    ("model", "reported", "favorite"),
    [
        ("chunmi.cooker.normal2", "0101", "yogurt"),
        ("chunmi.cooker.normal2", "0123", "Recipe 291"),
        ("chunmi.cooker.press1", "0105", "extra_quick_rice"),
        # Not provided for this model
        ("chunmi.cooker.normal2", "0105", "Recipe 261"),
    ],
)
async def test_favorite(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    reported: str,
    favorite: str,
) -> None:
    """Test the name of the favorite."""
    cooker.properties = [*IDLE[:10], reported, *IDLE[11:]]
    await setup(hass, cooker, model)
    assert get_state(hass, "favorite") == favorite
    assert_options(hass, "favorite", model, favorite)


@pytest.mark.parametrize(
    ("reported", "favorite"),
    [
        ("0", STATE_UNKNOWN),
        ("00000009", "cake"),
        ("00000afe", "cake"),
        ("00000123", "Recipe 291"),
        # Not a hexadecimal number
        ("null", STATE_UNKNOWN),
        ("", STATE_UNKNOWN),
        (None, STATE_UNKNOWN),
    ],
)
async def test_favorite_of_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker, reported: str | None, favorite: str
) -> None:
    """Test the favorite of the eh1. There is none by default."""
    cooker.multi_properties["favs"] = reported
    await setup(hass, cooker, MODEL_MULTI)
    assert get_state(hass, "favorite") == favorite


@pytest.mark.parametrize(
    ("values", "remaining"),
    [
        # The duration is reported instead of the time for a moment
        ({"func": "running", "stage": "precook", "t_func": "10"}, STATE_UNKNOWN),
        ({"func": "precook", "stage": "precook", "t_func": "10"}, STATE_UNKNOWN),
        # The meal is ready at 0:20. It's 19:11 and 0:05
        ({"func": "precook", "stage": "00010000ff", "t_func": "1151"}, "309"),
        ({"func": "precook", "stage": "00010000ff", "t_func": "5"}, "15"),
        ({"func": "running", "stage": "00010000ff", "t_func": "9"}, "9"),
        ({"func": "autokeepwarm", "stage": "1001000000", "t_func": "3"}, "0"),
        ({"func": "waiting", "stage": "null", "t_func": "70"}, "0"),
    ],
)
async def test_remaining(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    values: dict[str, str],
    remaining: str,
) -> None:
    """Test the remaining time is provided only if it's known."""
    status = {**dict(zip(PROPERTIES, RUNNING, strict=True)), "t_precook": "20"}
    cooker.properties = list({**status, **values}.values())
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert get_state(hass, "remaining") == remaining
