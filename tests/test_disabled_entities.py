"""Test the entities which are disabled by default."""

from homeassistant.config_entries import SOURCE_IMPORT, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.xiaomi_miio_cooker.const import (
    DEFAULT_NAME,
    DOMAIN,
    SUPPORTED_MODELS,
)
from custom_components.xiaomi_miio_cooker.devices import COOKERS

from .conftest import (
    HOST,
    MODEL_IHCOOKER_V1,
    MODEL_IHCOOKER_V2,
    MODEL_INDUCTION,
    MODEL_MINI1,
    MODEL_NORMAL2,
    MODEL_PRE,
    MODEL_ROBOT,
    TOKEN,
    UNIQUE_ID,
    FakeCooker,
)

BUTTONS = {"start", "stop"}
STOP_ONLY_MODELS = [m for m in SUPPORTED_MODELS if not COOKERS[m].programs]
SENSORS = {"program_phase_id", "rice_id", "taste_phase"}


@pytest.fixture(autouse=True)
def enable_all_entities() -> None:
    """Keep the defaults."""


@pytest.mark.parametrize(
    ("source", "data", "disabled"),
    [
        (SOURCE_USER, {}, BUTTONS | SENSORS),
        (SOURCE_IMPORT, {CONF_NAME: DEFAULT_NAME}, BUTTONS),
    ],
)
async def test_disabled_entities(
    hass: HomeAssistant,
    cooker: FakeCooker,
    entity_registry: er.EntityRegistry,
    source: str,
    data: dict[str, str],
    disabled: set[str],
) -> None:
    """Test the sensors of the YAML setup are still enabled."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": source},
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, **data},
    )
    await hass.async_block_till_done()

    entities = er.async_entries_for_config_entry(
        entity_registry, result["result"].entry_id
    )
    assert {
        entity.unique_id.removeprefix(f"{UNIQUE_ID}_")
        for entity in entities
        if entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    } == disabled


@pytest.mark.parametrize(
    ("model", "disabled"),
    [
        (MODEL_NORMAL2, {"start", "stop"}),
        (MODEL_IHCOOKER_V1, {"start", "stop"}),
        # The stop button confirms an unlocked lid
        (MODEL_PRE, {"start"}),
        (MODEL_MINI1, {"start"}),
        # There is no switch if the cooker can't be started
        *((model, set()) for model in STOP_ONLY_MODELS),
    ],
)
async def test_disabled_buttons(
    hass: HomeAssistant,
    cooker: FakeCooker,
    entity_registry: er.EntityRegistry,
    model: str,
    disabled: set[str],
) -> None:
    """Test the buttons are disabled only if the switch replaces them."""
    cooker.model = model
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN},
    )
    await hass.async_block_till_done()

    assert {
        entity.unique_id.removeprefix(f"{UNIQUE_ID}_")
        for entity in er.async_entries_for_config_entry(
            entity_registry, result["result"].entry_id
        )
        if entity.domain == "button" and entity.disabled_by is not None
    } == disabled


def test_stop_only_models() -> None:
    """Test the models which can't be started are known."""
    assert {MODEL_ROBOT, MODEL_INDUCTION, MODEL_IHCOOKER_V2} <= set(STOP_ONLY_MODELS)
    assert MODEL_IHCOOKER_V1 not in STOP_ONLY_MODELS
