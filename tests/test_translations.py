"""Test the names of the programs, the program phases and the modes."""

import json
from pathlib import Path
import re
from typing import Any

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
TRANSLATIONS = sorted(
    f"translations/{path.name}" for path in (COMPONENT / "translations").glob("*.json")
)
FILES = ["strings.json", *TRANSLATIONS]


def flatten(texts: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Return the texts by their path."""
    result: dict[str, str] = {}
    for key, value in texts.items():
        if isinstance(value, dict):
            result |= flatten(value, f"{prefix}{key}.")
        else:
            result[f"{prefix}{key}"] = value
    return result


@pytest.mark.parametrize("file", TRANSLATIONS)
def test_complete(file: str) -> None:
    """Test each text is translated and uses the same placeholders."""
    source = flatten(json.loads((COMPONENT / "strings.json").read_text("utf-8")))
    texts = flatten(json.loads((COMPONENT / file).read_text("utf-8")))
    assert set(texts) == set(source)
    for key, text in texts.items():
        placeholders = set(re.findall(r"{\w+}", source[key]))
        assert text, key
        assert set(re.findall(r"{\w+}", text)) == placeholders, key


@pytest.mark.parametrize("file", FILES)
def test_programs(file: str) -> None:
    """Test each program has got a name."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    for model, cooker in COOKERS.items():
        programs = set(cooker.programs)
        assert programs <= set(entities["select"]["program"]["state"]), model
        # Some programs can be started at the cooker only
        reported = set(cooker("127.0.0.1", "0" * 32).program_names.values())
        assert programs <= reported <= set(entities["sensor"]["program"]["state"]), (
            model
        )
        if Feature.SHOW_FAVORITE in cooker.features:
            assert programs <= set(entities["sensor"]["favorite"]["state"]), model


@pytest.mark.parametrize("file", FILES)
def test_program_phases(file: str) -> None:
    """Test each program phase has got a name and a description if required."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    phases = {name for cooker in COOKERS.values() for name in cooker.stage_names}
    assert phases == set(entities["sensor"]["program_phase"]["state"])
    descriptions = entities["sensor"]["program_phase_description"]["state"]
    assert set(descriptions) == set(DESCRIBED_STAGES) <= phases


@pytest.mark.parametrize("file", FILES)
def test_modes(file: str) -> None:
    """Test each mode has got a name and each cooker provides its modes."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    assert set(entities["sensor"]["mode"]["state"]) == set(Mode)
    for model, cooker in COOKERS.items():
        assert {Mode.WAITING, Mode.RUNNING} <= set(cooker.modes) <= set(Mode), model


@pytest.mark.parametrize("file", FILES)
def test_errors_and_reminders(file: str) -> None:
    """Test each failure and each reminder has got a name."""
    entities = json.loads((COMPONENT / file).read_text(encoding="utf-8"))["entity"]
    for model, cooker in COOKERS.items():
        assert set(cooker.errors) <= set(entities["sensor"]["error"]["state"]), model
        assert set(cooker.reminders) <= set(entities["sensor"]["reminder"]["state"])
        assert (Feature.ERROR not in cooker.features) or "none" in cooker.errors, model
