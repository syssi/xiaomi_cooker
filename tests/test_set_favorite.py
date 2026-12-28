"""Test the service which stores a recipe at the cooker."""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.const import DOMAIN
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)

from .conftest import IDLE, KEEP_WARM, MODEL_MULTI, RUNNING, FakeCooker
from .test_controls import FAVORITE, setup, value
from .test_services import (  # noqa: F401
    MULTI,
    RICE,
    build_profile,
    setup_cooker,
    two_cookers,
)

CUSTOM = build_profile("0123 66 001e 0100 000a 0105", 121)
# Includes the flag of a favorite
STORED = build_profile("0123 e6 001e 0100 000a 0105", 121)


async def set_favorite(hass: HomeAssistant, **data: Any) -> None:
    """Call the service."""
    await hass.services.async_call(DOMAIN, "set_favorite", data, blocking=True)


@pytest.mark.parametrize("profile", [CUSTOM, STORED, CUSTOM[:-4] + "0000"])
async def test_set_favorite(
    hass: HomeAssistant, cooker: FakeCooker, profile: str
) -> None:
    """Test the recipe is stored and shown immediately."""
    await setup(hass, cooker)
    assert value(hass, FAVORITE) == "cake"
    cooker.properties = [*IDLE[:10], "0123", *IDLE[11:]]
    await set_favorite(hass, profile=profile)
    assert cooker.sent == [("set_menu", [STORED])]
    assert value(hass, "sensor.xiaomi_miio_cooker_favorite") == "Recipe 291"


@pytest.mark.parametrize("profile", ["xyz", "0123"])
async def test_invalid_profile(
    hass: HomeAssistant, cooker: FakeCooker, profile: str
) -> None:
    """Test malformed profiles aren't sent."""
    await setup(hass, cooker)
    with pytest.raises(CookerException):
        await set_favorite(hass, profile=profile)
    assert not cooker.sent


async def test_recipe_of_another_button(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the recipes of the other programs are rejected."""
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError, match="recipe 1 "):
        await set_favorite(hass, profile=RICE)
    assert not cooker.sent


@pytest.mark.parametrize("properties", [RUNNING, KEEP_WARM, ["set01", *IDLE[1:]]])
async def test_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, properties: list[str]
) -> None:
    """Test nothing is sent unless the cooker is idle."""
    cooker.properties = properties
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError, match="Xiaomi Miio Cooker"):
        await set_favorite(hass, profile=CUSTOM)
    assert not cooker.sent


async def test_multi_cooker(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the eh1 isn't supported."""
    await setup(hass, cooker, MODEL_MULTI)
    with pytest.raises(ServiceValidationError, match="Xiaomi Miio Cooker"):
        await set_favorite(hass, profile=MULTI)
    assert not cooker.sent


async def test_unreachable(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the error of an unreachable cooker."""
    await setup(hass, cooker)
    cooker.error = DeviceException("No response from the device")
    with pytest.raises(HomeAssistantError, match="No response"):
        await set_favorite(hass, profile=CUSTOM)


async def test_device_required(
    hass: HomeAssistant,
    two_cookers: list[tuple[str, str]],  # noqa: F811
) -> None:
    """Test the cooker must be selected if there are multiple."""
    with pytest.raises(ServiceValidationError):
        await set_favorite(hass, profile=CUSTOM)
    assert not two_cookers


@pytest.mark.parametrize(
    ("profile", "flags"),
    [
        # Replaces the favorite of the cooker unless the mark is removed
        (STORED, "66"),
        (CUSTOM, "66"),
        # Belongs to another program and never becomes the favorite
        (build_profile("0003 e2 011e 0400 0028 0080", 121), "e2"),
    ],
)
async def test_start_keeps_favorite(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, flags: str
) -> None:
    """Test a started recipe isn't stored as favorite by the cooker."""
    await setup(hass, cooker)
    await hass.services.async_call(DOMAIN, "start", {"profile": profile}, blocking=True)
    [(command, [sent])] = cooker.sent
    assert command == "set_start"
    # The checksum differs, too
    assert sent[:-4] == profile[:4] + flags + profile[6:-4]
