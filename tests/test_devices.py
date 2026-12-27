"""Test the code of the devices is independent of Home Assistant."""

import ast
from pathlib import Path

import pytest

from custom_components.xiaomi_miio_cooker import devices
from custom_components.xiaomi_miio_cooker.devices import COOKERS

DEVICES = Path(devices.__file__).parent


@pytest.mark.parametrize(
    "path", DEVICES.rglob("*.py"), ids=lambda path: str(path.relative_to(DEVICES))
)
def test_no_home_assistant(path: Path) -> None:
    """Test neither Home Assistant nor other parts of the integration are used."""
    depth = len(path.relative_to(DEVICES).parts)
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            modules = [name.name for name in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level <= depth
            modules = [node.module or ""]
        else:
            continue
        assert not any(module.startswith("homeassistant") for module in modules)
        # The classes of the cookers aren't used
        assert not any(module.startswith("miio.cooker") for module in modules)


@pytest.mark.parametrize("model", COOKERS)
def test_programs(model: str) -> None:
    """Test the profiles are valid and each program has a unique recipe id."""
    cooker = COOKERS[model]("127.0.0.1", "0" * 32)
    for profile in cooker.programs.values():
        assert cooker.parse_profile(profile).to_hex() == profile
    assert set(cooker.program_names.values()) == set(cooker.programs)
