"""Test the chunmi.ihcooker.chefnic."""

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from .conftest import MODEL_CHEFNIC, FakeCooker
from .test_controls import STOP, press, setup, value
from .test_services import RICE, start

NAME = "Rice"
MENU = "08" + NAME.encode("gbk").ljust(12, b"\0").hex() + "0000001e"


def build_response(func: str, action: str = "033c140841") -> list[str]:
    """Return the state while the recipe is selected."""
    times = "010f010a02050000"
    return [
        func,
        MENU,
        action,
        times,
        "000d1404",
        "0000001e",
        "01",
        "0306eb0a001d3c3c00",
    ]


@pytest.mark.parametrize(
    ("func", "mode", "remaining", "power_level", "is_idle"),
    [
        ("waiting", "waiting", "0", "0", True),
        ("shutdown", "shutdown", "0", "0", True),
        ("finish", "finished", "0", "0", True),
        ("running", "running", "70", "20", False),
        ("pause", "pause", "70", "20", False),
        ("timing", "timing", "125", "20", False),
        ("pause_time", "pause_time", "125", "20", False),
    ],
)
async def test_state(
    hass: HomeAssistant,
    cooker: FakeCooker,
    func: str,
    mode: str,
    remaining: str,
    power_level: str,
    is_idle: bool,
) -> None:
    """Test the state in all modes."""
    cooker.ihcooker_properties = build_response(func)
    entry = await setup(hass, cooker, MODEL_CHEFNIC)
    expected = {
        "mode": mode,
        "remaining": remaining,
        "power_level": power_level,
        "target_temperature": "unknown" if is_idle else "65",
        "temperature": "60",
        "duration": "75",
        "program": "Recipe 30",
        "recipe_name": NAME,
        "program_phase_id": "3",
        "error": "none",
    }
    assert {
        key: value(hass, f"sensor.xiaomi_miio_cooker_{key}") for key in expected
    } == expected
    assert entry.runtime_data.data.status.is_idle == is_idle


async def test_error(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the reason of a failure."""
    cooker.ihcooker_properties = build_response("error", "2")
    await setup(hass, cooker, MODEL_CHEFNIC)
    assert value(hass, "sensor.xiaomi_miio_cooker_mode") == "error"
    assert value(hass, "sensor.xiaomi_miio_cooker_error") == "no_pot"


async def test_stop_only(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the cooker can be stopped but not started."""
    cooker.ihcooker_properties = build_response("running")
    await setup(hass, cooker, MODEL_CHEFNIC)
    assert [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ] == [STOP]

    with pytest.raises(ServiceValidationError, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent

    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end030307"])]
