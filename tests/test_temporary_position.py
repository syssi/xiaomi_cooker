"""Test the recipes which are stored at the cooker aren't replaced."""

from homeassistant.core import HomeAssistant
import pytest

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    correct_checksum,
)

from .conftest import (
    MODEL_EH402,
    MODEL_K1PRO1,
    MODEL_MULTI,
    MODEL_NORMALCD1,
    MODEL_NORMALCD2,
    FakeCooker,
)
from .test_controls import setup
from .test_services import sent_profile, start

MODELS = (MODEL_MULTI, MODEL_EH402, MODEL_K1PRO1, MODEL_NORMALCD1, MODEL_NORMALCD2)


def build_recipe(model: str, recipe_id: int, position: int, flags: int) -> bytes:
    """Return a recipe based on a provided program."""
    data = bytearray.fromhex(COOKERS[model].programs["congee"])
    data[2] = position
    data[3:7] = recipe_id.to_bytes(4, "big")
    data[7] = flags
    return bytes.fromhex(correct_checksum(data.hex()))


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("recipe_id", [5, 405])
async def test_recipe(
    hass: HomeAssistant, cooker: FakeCooker, model: str, recipe_id: int
) -> None:
    """Test other recipes are sent as temporary ones."""
    await setup(hass, cooker, model)
    recipe = build_recipe(model, recipe_id, 1, 0xE2)
    await start(hass, profile=recipe.hex())
    assert sent_profile(cooker) == build_recipe(model, recipe_id, 5, 0x62)


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("program", ["fine_rice", "quick_rice", "congee", "keep_warm"])
async def test_button_programs(
    hass: HomeAssistant, cooker: FakeCooker, model: str, program: str
) -> None:
    """Test the programs of the buttons keep their position."""
    await setup(hass, cooker, model)
    profile = COOKERS[model].programs[program]
    await start(hass, profile=profile)
    assert sent_profile(cooker).hex() == profile


@pytest.mark.parametrize("model", MODELS)
async def test_provided_programs(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test no provided program replaces a stored recipe."""
    await setup(hass, cooker, model)
    for profile in COOKERS[model].programs.values():
        await start(hass, profile=profile)
        sent = sent_profile(cooker)
        original = bytes.fromhex(profile)
        assert sent[3:7] == original[3:7]
        assert sent[8:-2] == original[8:-2]
        if int.from_bytes(sent[3:7], "big") > 4:
            assert sent[2] == 5
            assert not sent[7] & 0x80
