"""Test the names of the programs, the program phases and the modes."""

import json
from pathlib import Path

import pytest

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface import (
    Feature,
    Mode,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.stages import (
    DESCRIBED_STAGES,
)

COMPONENT = Path(__file__).parents[1] / "custom_components" / "xiaomi_miio_cooker"


@pytest.mark.parametrize("file", ["strings.json", "translations/en.json"])
def test_programs(file: str) -> None:
    """Test each program has got a name."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    for model, cooker in COOKERS.items():
        programs = set(cooker.programs)
        assert programs <= set(entities["select"]["program"]["state"]), model
        assert programs <= set(entities["sensor"]["program"]["state"]), model
        if Feature.SHOW_FAVORITE in cooker.features:
            assert programs <= set(entities["sensor"]["favorite"]["state"]), model


@pytest.mark.parametrize("file", ["strings.json", "translations/en.json"])
def test_program_phases(file: str) -> None:
    """Test each program phase has got a name and a description if required."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    phases = {name for cooker in COOKERS.values() for name in cooker.stage_names}
    assert phases == set(entities["sensor"]["program_phase"]["state"])
    descriptions = entities["sensor"]["program_phase_description"]["state"]
    assert set(descriptions) == set(DESCRIBED_STAGES) <= phases


@pytest.mark.parametrize("file", ["strings.json", "translations/en.json"])
def test_modes(file: str) -> None:
    """Test each mode has got a name and each cooker provides its modes."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    assert set(entities["sensor"]["mode"]["state"]) == set(Mode)
    for model, cooker in COOKERS.items():
        assert {Mode.WAITING, Mode.RUNNING} <= set(cooker.modes) <= set(Mode), model
