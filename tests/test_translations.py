"""Test the names of the programs."""

import json
from pathlib import Path

import pytest

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface import Feature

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
