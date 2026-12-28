"""Test the recipes which are added by the user."""

from collections.abc import Generator
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER, ConfigSubentryData
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, UnknownHandler
from miio import DeviceException
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.xiaomi_miio_cooker.config_flow import (
    CONF_CORRECT_CHECKSUM,
    CONF_TEMPLATE,
)
from custom_components.xiaomi_miio_cooker.const import (
    CONF_MODEL,
    CONF_PROFILE,
    DOMAIN,
    SUBENTRY_TYPE_RECIPE,
    SUPPORTED_MODELS,
)
from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface import (
    Feature,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    correct_checksum,
)

from .conftest import (
    HOST,
    IDLE,
    MODEL_INDUCTION,
    MODEL_NORMAL2,
    MODEL_PRE,
    MODEL_ROBOT,
    TOKEN,
    UNIQUE_ID,
    FakeCooker,
)
from .test_controls import FAVORITE, PROGRAM, START, press, select, value

PROGRAMS = COOKERS[MODEL_NORMAL2].programs
CAKE = PROGRAMS["cake"]
# Another id of the recipe
OWN = correct_checksum("0123" + CAKE[4:])
WRONG_CHECKSUM = "0123" + CAKE[4:]
SUPPORTED = [m for m in SUPPORTED_MODELS if Feature.OWN_RECIPES in COOKERS[m].features]


def recipe(name: str, profile: str) -> ConfigSubentryData:
    """Return a stored recipe."""
    return ConfigSubentryData(
        data={CONF_PROFILE: profile},
        subentry_type=SUBENTRY_TYPE_RECIPE,
        title=name,
        unique_id=None,
    )


async def setup(
    hass: HomeAssistant,
    cooker: FakeCooker,
    *recipes: ConfigSubentryData,
    model: str = MODEL_NORMAL2,
) -> MockConfigEntry:
    """Set up a cooker including its recipes."""
    cooker.model = model
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=UNIQUE_ID,
        title="Kitchen",
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_MODEL: model},
        subentries_data=recipes,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def start_flow(
    hass: HomeAssistant, entry: MockConfigEntry, template: str = "cake"
) -> dict[str, Any]:
    """Select the template of a new recipe."""
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_RECIPE), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await submit(hass, result, **{CONF_TEMPLATE: template})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "recipe"
    return result


async def submit(
    hass: HomeAssistant, result: dict[str, Any], **data: Any
) -> dict[str, Any]:
    """Submit a form."""
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], data
    )
    await hass.async_block_till_done()
    return result


def suggested(result: dict[str, Any]) -> dict[str, Any]:
    """Return the suggested values of a form."""
    return {
        str(key): (key.description or {}).get("suggested_value")
        for key in result["data_schema"].schema
    }


def options(hass: HomeAssistant, entity_id: str) -> list[str]:
    """Return the options of a selection."""
    state = hass.states.get(entity_id)
    assert state is not None
    return state.attributes["options"]


@pytest.mark.parametrize("model", SUPPORTED)
async def test_add_recipe(hass: HomeAssistant, cooker: FakeCooker, model: str) -> None:
    """Test every provided program can be used as template and started afterwards."""
    entry = await setup(hass, cooker, model=model)
    programs = COOKERS[model].programs
    for program, profile in programs.items():
        result = await start_flow(hass, entry, program)
        assert suggested(result) == {CONF_NAME: None, CONF_PROFILE: profile}
        name = f"My {program}"
        result = await submit(hass, result, name=f" {name} ", profile=profile)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["title"] == name
        assert result["data"] == {CONF_PROFILE: profile}

    # Available without a restart, the provided programs come first
    names = [f"My {program}" for program in programs]
    assert options(hass, PROGRAM) == [*programs, *names]
    # The recipe is sent like the provided program
    commands = []
    for program in (next(iter(programs)), names[0]):
        await select(hass, program)
        cooker.sent.clear()
        await press(hass, START)
        commands.append([*cooker.sent])
    assert commands[0] == commands[1] != []


async def test_provided_programs_are_kept(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test neither the class nor the names of the programs are affected."""
    before = dict(PROGRAMS)
    entry = await setup(
        hass, cooker, recipe("My cake", CAKE), recipe("cake", OWN), recipe("Own", OWN)
    )
    assert COOKERS[MODEL_NORMAL2].programs == before
    programs = entry.runtime_data.cooker.programs
    assert programs == {**before, "My cake": CAKE, "Own": OWN}
    assert value(hass, FAVORITE) == "cake"
    # The cooker reports the id only
    assert "My cake" not in options(hass, FAVORITE)


async def test_favorite(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a recipe with its own id can be used as favorite."""
    await setup(hass, cooker, recipe("Own", OWN))
    assert "Own" in options(hass, FAVORITE)
    cooker.properties = [*IDLE[:10], "0123", *IDLE[11:]]
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": FAVORITE, "option": "Own"},
        blocking=True,
    )
    assert [command for command, _ in cooker.sent] == ["set_menu"]
    assert value(hass, FAVORITE) == "Own"
    assert value(hass, "sensor.xiaomi_miio_cooker_favorite") == "Own"


@pytest.mark.parametrize(
    ("data", "errors"),
    [
        ({CONF_NAME: " "}, {CONF_NAME: "invalid_name"}),
        ({CONF_NAME: "x" * 101}, {CONF_NAME: "invalid_name"}),
        ({CONF_NAME: "Fine Rice"}, {CONF_NAME: "name_exists"}),
        ({CONF_NAME: "existing"}, {CONF_NAME: "name_exists"}),
        ({CONF_PROFILE: "xyz"}, {CONF_PROFILE: "invalid_profile"}),
        ({CONF_PROFILE: ""}, {CONF_PROFILE: "invalid_profile"}),
        ({CONF_PROFILE: CAKE[:-2]}, {CONF_PROFILE: "invalid_profile"}),
        (
            {CONF_PROFILE: COOKERS["chunmi.cooker.eh1"].programs["cake"]},
            {CONF_PROFILE: "invalid_profile"},
        ),
        # 2 hours exceed the maximum of 1 hour
        (
            {CONF_PROFILE: correct_checksum(CAKE[:6] + "0200" + CAKE[10:])},
            {CONF_PROFILE: "invalid_duration"},
        ),
        ({CONF_PROFILE: WRONG_CHECKSUM}, {CONF_PROFILE: "invalid_checksum"}),
    ],
)
async def test_error_and_recovery(
    hass: HomeAssistant, cooker: FakeCooker, data: dict, errors: dict
) -> None:
    """Test the input is retained and can be corrected."""
    entry = await setup(hass, cooker, recipe("Existing", OWN))
    result = await start_flow(hass, entry)
    user_input = {CONF_NAME: "New", CONF_PROFILE: CAKE, **data}
    result = await submit(hass, result, **user_input)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert suggested(result).items() >= user_input.items()

    good = {CONF_NAME: "New", CONF_PROFILE: CAKE}
    if CONF_CORRECT_CHECKSUM in suggested(result):
        good[CONF_CORRECT_CHECKSUM] = False
    result = await submit(hass, result, **good)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_correct_checksum(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the checksum is corrected as soon as the user agrees."""
    entry = await setup(hass, cooker)
    result = await start_flow(hass, entry)
    assert CONF_CORRECT_CHECKSUM not in suggested(result)
    # Whitespace and upper case letters are accepted
    profile = f" {WRONG_CHECKSUM[:50].upper()}\n{WRONG_CHECKSUM[50:]}"
    data = {CONF_NAME: "Own", CONF_PROFILE: profile}
    for _ in range(2):
        result = await submit(hass, result, **data)
        assert result["errors"] == {CONF_PROFILE: "invalid_checksum"}
        data[CONF_CORRECT_CHECKSUM] = False

    result = await submit(hass, result, **{**data, CONF_CORRECT_CHECKSUM: True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_PROFILE: OWN}


async def test_change_rename_and_remove(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test changes are applied immediately."""
    entry = await setup(hass, cooker, recipe("Own", OWN), recipe("Other", OWN))
    await select(hass, "Own")
    subentry_id = next(iter(entry.subentries))

    result = await entry.start_subentry_reconfigure_flow(hass, subentry_id)
    assert result["step_id"] == "reconfigure"
    assert suggested(result) == {CONF_NAME: "Own", CONF_PROFILE: OWN}
    result = await submit(hass, result, name="Other", profile=OWN)
    assert result["errors"] == {CONF_NAME: "name_exists"}
    # The name can be kept
    result = await submit(hass, result, name="Own", profile=CAKE)
    assert result["reason"] == "reconfigure_successful"
    assert entry.runtime_data.cooker.programs["Own"] == CAKE
    assert value(hass, PROGRAM) == "Own"

    hass.config_entries.async_update_subentry(
        entry, entry.subentries[subentry_id], title="Renamed"
    )
    await hass.async_block_till_done()
    assert options(hass, PROGRAM) == [*PROGRAMS, "Renamed", "Other"]

    await select(hass, "Renamed")
    hass.config_entries.async_remove_subentry(entry, subentry_id)
    await hass.async_block_till_done()
    assert options(hass, PROGRAM) == [*PROGRAMS, "Other"]
    assert value(hass, PROGRAM) == "fine_rice"


@pytest.mark.parametrize("model", [MODEL_PRE, MODEL_ROBOT, MODEL_INDUCTION])
async def test_unsupported_model(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the models which don't accept other profiles."""
    entry = await setup(hass, cooker, model=model)
    assert model not in SUPPORTED
    assert not entry.supported_subentry_types
    with pytest.raises(UnknownHandler):
        await start_flow(hass, entry)


async def test_unreachable_cooker(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test recipes can be added while the cooker is unplugged."""
    cooker.error = DeviceException("offline")
    entry = await setup(hass, cooker)
    result = await submit(hass, await start_flow(hass, entry), name="Own", profile=CAKE)
    assert result["type"] is FlowResultType.CREATE_ENTRY

    cooker.error = None
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert "Own" in options(hass, PROGRAM)


@pytest.fixture
def reloads(hass: HomeAssistant) -> Generator[list[str]]:
    """Count the reloads."""
    entry_ids: list[str] = []
    schedule = hass.config_entries.async_schedule_reload

    def count(entry_id: str) -> None:
        entry_ids.append(entry_id)
        schedule(entry_id)

    with patch.object(hass.config_entries, "async_schedule_reload", count):
        yield entry_ids


async def test_single_reload(
    hass: HomeAssistant, cooker: FakeCooker, reloads: list[str]
) -> None:
    """Test a loaded cooker is reloaded once and the setup itself doesn't."""
    entry = await setup(hass, cooker)
    assert not reloads
    result = await entry.start_reconfigure_flow(hass)
    data = {CONF_HOST: "192.168.1.16", CONF_TOKEN: TOKEN}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], data)
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert reloads == [entry.entry_id]
    assert entry.runtime_data.cooker.ip == "192.168.1.16"


def test_translations() -> None:
    """Test the templates have got the same names as the programs."""
    path = Path(__file__).parents[1] / "custom_components" / DOMAIN / "strings.json"
    strings = json.loads(path.read_text())
    names = strings["entity"]["select"]["program"]["state"]
    assert strings["selector"]["program"]["options"] == names
    assert {p for m in SUPPORTED for p in COOKERS[m].programs} <= set(names)
