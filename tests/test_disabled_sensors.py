"""Test the sensors which are disabled by default."""

from homeassistant.config_entries import SOURCE_IMPORT, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.xiaomi_miio_cooker.const import DEFAULT_NAME, DOMAIN

from .conftest import HOST, TOKEN, UNIQUE_ID, FakeCooker

DISABLED = {"program_id", "favorite_id", "program_phase_id", "rice_id", "taste_phase"}


@pytest.fixture(autouse=True)
def enable_all_entities() -> None:
    """Keep the defaults."""


@pytest.mark.parametrize(
    ("source", "data", "disabled"),
    [
        (SOURCE_USER, {}, DISABLED),
        (SOURCE_IMPORT, {CONF_NAME: DEFAULT_NAME}, set()),
    ],
)
async def test_disabled_sensors(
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
