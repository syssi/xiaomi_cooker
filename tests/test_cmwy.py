"""Test the differences between the chunmi.cooker.cmwy3 and cmwy4 and the wy3 and wy4."""

from homeassistant.core import HomeAssistant
import pytest

from custom_components.xiaomi_miio_cooker.devices import COOKERS

from .conftest import MODEL_CMWY3, MODEL_CMWY4, MODEL_WY3, MODEL_WY4, FakeCooker
from .test_controls import START, STOP, press, select, sent_profile, setup
from .test_wy import sent_actions

MODELS = [(MODEL_CMWY3, MODEL_WY3), (MODEL_CMWY4, MODEL_WY4)]


@pytest.mark.parametrize(("model", "similar"), MODELS)
def test_programs(model: str, similar: str) -> None:
    """Test the device type and the duration of a single program differ only."""
    programs, others = COOKERS[model].programs, COOKERS[similar].programs
    assert list(programs) == list(others)
    for name, profile in programs.items():
        data, other = bytes.fromhex(profile), bytes.fromhex(others[name])
        assert data[:2].hex() == "0110"
        # The durations are followed by the heating curve and the checksum
        start = 14 if name == "stewed_soup" else 2
        assert data[start:-2] == other[start:-2]


@pytest.mark.parametrize(("model", "maximum"), [(MODEL_CMWY3, 120), (MODEL_CMWY4, 240)])
def test_duration_of_stewed_soup(model: str, maximum: int) -> None:
    """Test the durations of the program."""
    cooker = COOKERS[model]
    assert cooker.profile_class is not None
    profile = cooker.profile_class(cooker.programs["stewed_soup"])
    assert profile.duration == 120
    assert (profile.min_duration, profile.max_duration) == (60, maximum)


@pytest.mark.parametrize("model", [MODEL_CMWY3, MODEL_CMWY4])
async def test_start_and_stop(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the profile of the model is sent and cooking can be stopped."""
    await setup(hass, cooker, model)
    await select(hass, "quick_rice")
    await press(hass, START)
    assert sent_profile(cooker).hex() == COOKERS[model].programs["quick_rice"]

    cooker.sent.clear()
    await press(hass, STOP)
    assert sent_actions(cooker) == [(3, 2)]
