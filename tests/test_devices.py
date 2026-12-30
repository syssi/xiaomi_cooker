"""Test the code of the devices is independent of Home Assistant."""

import ast
from datetime import datetime
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker import devices
from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.classic import (
    ClassicCooker,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface import Cooker
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    ClassicProfile,
)

from .conftest import RUNNING, FakeCooker
from .test_controls import STOP, press, setup, value
from .test_services import RICE, start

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
    if cooker.programs:
        assert set(cooker.program_names.values()) == set(cooker.programs)
    else:
        # The names are used to show the program which was started at the cooker
        names = cooker.program_names.values()
        assert len(set(names)) == len(names)


def test_no_model_names() -> None:
    """Test the other parts of the integration don't distinguish the models."""
    for path in DEVICES.parent.glob("*.py"):
        assert "chunmi." not in path.read_text().replace(".devices.chunmi.", ""), path
        assert "imibar." not in path.read_text(), path


def test_independent_models() -> None:
    """Test no model is based on another one."""
    models = set(COOKERS.values())
    for model in models:
        assert not models & set(model.__mro__[1:])


def test_independent_programs() -> None:
    """Test the programs of a model can be changed without affecting another one."""
    programs = [id(cooker.programs) for cooker in COOKERS.values()]
    assert len(set(programs)) == len(programs)


class StatusCooker(ClassicCooker):
    """Cooker which can't be started by Home Assistant."""

    _supported_models = ["chunmi.cooker.status"]
    profile_class = None
    features = frozenset()


async def test_without_programs(
    hass: HomeAssistant, cooker: FakeCooker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test the state and the stop button are provided only."""
    model = "chunmi.cooker.status"
    monkeypatch.setitem(COOKERS, model, StatusCooker)
    cooker.properties = RUNNING
    await setup(hass, cooker, model)
    controls = [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ]
    assert controls == [STOP]
    assert value(hass, "sensor.xiaomi_miio_cooker_mode") == "running"
    assert value(hass, "sensor.xiaomi_miio_cooker_program") == "Recipe 1"

    with pytest.raises(ServiceValidationError, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent
    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end02"])]


def test_commands_of_other_models(cooker: FakeCooker) -> None:
    """Test nothing is sent if a command isn't supported by the model."""
    device = COOKERS["imibar.cooker.mbihr3"]("127.0.0.1", "0" * 32)
    profile = ClassicProfile(RICE)
    for command, *arguments in (
        (device.pause,),
        (device.resume,),
        (device.set_favorite, profile),
        (device.set_device_setting, "display_always_on", True),
        (device.set_clock, datetime(2026, 1, 1)),
        (device.silence_reminder,),
    ):
        with pytest.raises(NotImplementedError):
            command(*arguments)
    assert not cooker.requests
    assert not cooker.sent


def test_incomplete_model(cooker: FakeCooker) -> None:
    """Test a model must provide its state and its command to stop."""
    device = Cooker("127.0.0.1", "0" * 32)
    for command in (device.status, device.stop):
        with pytest.raises(NotImplementedError):
            command()
    assert not cooker.requests
    assert not cooker.sent


def test_options_of_other_profiles() -> None:
    """Test a profile isn't changed by an option which it doesn't support."""
    cooker = COOKERS["chunmi.cooker.eh402"]("127.0.0.1", "0" * 32)
    profile = cooker.parse_profile(cooker.programs["fine_rice"])
    original = profile.to_hex()
    for change, *arguments in (
        (profile.set_taste, 50),
        (profile.set_power_level, 50),
        (profile.set_target_temperature, 50),
        (profile.mark_as_favorite,),
    ):
        with pytest.raises(NotImplementedError):
            change(*arguments)
    assert profile.to_hex() == original
