"""Test the chunmi.cooker.k1pro1."""

from datetime import datetime
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.k1pro1 import (
    K1Pro1,
    K1Pro1Profile,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    CookerException,
)

from .conftest import MODEL_K1PRO1, FakeCooker
from .test_controls import COOKING, START, STOP, press, select, setup, value
from .test_services import build_profile, start

NOW = datetime(2026, 1, 15, 23, 30)
FINE_RICE = K1Pro1.programs["fine_rice"]
# Header, recipe id, flags, duration, maximum, minimum, schedule, auto keep warm
CUSTOM = build_profile("010505 00000123 65 0100 0400 0100 0000", 132)


def sent(cooker: FakeCooker) -> tuple[str, bytes]:
    """Return the name and the profile of the only start command."""
    ((command, (parameter,)),) = cooker.sent
    assert command == "set_start"
    # The cooker reads both values at fixed positions
    assert len(parameter) == 60 + 3 + 264
    name = bytes.fromhex(parameter[:60]).rstrip(b"\0").decode("gbk")
    return name, bytes.fromhex(parameter[63:])


@pytest.mark.parametrize(
    ("properties", "mode", "remaining", "cooking"),
    [
        ({"status": 1}, "Waiting", "0", STATE_OFF),
        ({"status": 2, "t_left": 42}, "Running", "42", STATE_ON),
        ({"status": 3, "t_left": 5}, "AutoKeepWarm", "0", STATE_ON),
        ({"status": 4, "t_left": 0}, "PreCook", STATE_UNKNOWN, STATE_ON),
        ({"status": 5}, "Setting", "0", STATE_OFF),
        ({"status": 6}, "Setting", "0", STATE_OFF),
        ({"status": 8, "t_left": 0}, "Error", "0", STATE_ON),
        ({"status": 9}, "Finish", "0", STATE_OFF),
        ({"status": 7}, "7", "0", STATE_ON),
        # The elapsed time is reported while keeping warm
        (
            {"status": 2, "menu": "0300000004", "t_cook": 1440, "t_left": 40},
            "Running",
            "1400",
            STATE_ON,
        ),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    properties: dict[str, Any],
    mode: str,
    remaining: str,
    cooking: str,
) -> None:
    """Test the operation modes."""
    cooker.k1pro1_properties.update(properties)
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, "sensor.xiaomi_miio_cooker_mode") == mode
    assert value(hass, "sensor.xiaomi_miio_cooker_remaining") == remaining
    assert value(hass, "sensor.xiaomi_miio_cooker_temperature") == "29"
    assert value(hass, COOKING) == cooking


@pytest.mark.parametrize(
    ("menu", "phase", "program", "stage"),
    [
        ("0000000001", 1, "fine_rice", "Quickly preheat"),
        ("0000000001", 5, "fine_rice", "High temperature gelatinization"),
        ("0100000002", 6, "quick_rice", "Cook rice over a slow fire"),
        ("0000000001", 7, "fine_rice", "Unknown stage"),
        ("0200000003", 1, "congee", "Unknown stage"),
        ("0500000123", 1, "Recipe 291", "Unknown stage"),
    ],
)
async def test_stage(
    hass: HomeAssistant,
    cooker: FakeCooker,
    menu: str,
    phase: int,
    program: str,
    stage: str,
) -> None:
    """Test the program and the stage while cooking."""
    cooker.k1pro1_properties.update(
        status=2, menu=menu + "0" * 28, phase=phase, rice="0102", taste=2
    )
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, "sensor.xiaomi_miio_cooker_program") == program
    assert value(hass, "sensor.xiaomi_miio_cooker_program_phase") == stage
    assert value(hass, "sensor.xiaomi_miio_cooker_program_phase_id") == str(phase)
    assert value(hass, "sensor.xiaomi_miio_cooker_rice_id") == "258"
    assert value(hass, "sensor.xiaomi_miio_cooker_taste") == "2"


async def test_no_stage(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test there is no stage unless the cooker is cooking."""
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, "sensor.xiaomi_miio_cooker_program_phase") in (
        STATE_UNAVAILABLE,
        STATE_UNKNOWN,
    )


async def test_start_and_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the commands of the buttons."""
    await setup(hass, cooker, MODEL_K1PRO1)
    await press(hass, START)
    assert sent(cooker) == ("精煮饭", bytes.fromhex(FINE_RICE))

    cooker.sent.clear()
    await press(hass, STOP)
    assert cooker.sent == [("cancel_cooking", [])]


@pytest.mark.parametrize(
    ("program", "name"),
    [("brown_rice", "糙米饭"), ("extra_quick_rice", "米饭极速煮")],
)
async def test_recipe_name(
    hass: HomeAssistant, cooker: FakeCooker, program: str, name: str
) -> None:
    """Test the name of the recipe which is sent to the cooker."""
    await setup(hass, cooker, MODEL_K1PRO1)
    await select(hass, program)
    await press(hass, START)
    assert sent(cooker) == (name, bytes.fromhex(K1Pro1.programs[program]))


async def test_service(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a profile which isn't provided by the integration."""
    await setup(hass, cooker, MODEL_K1PRO1)
    await start(hass, profile=CUSTOM, duration=100, auto_keep_warm=True)
    name, profile = sent(cooker)
    assert name == "食谱"
    assert profile[:16].hex() == "01050500000123650128040001000080"


@pytest.mark.parametrize("profile", [CUSTOM[:-4] + "0000", CUSTOM[2:], "xy"])
async def test_invalid_profile(
    hass: HomeAssistant, cooker: FakeCooker, profile: str
) -> None:
    """Test nothing is sent if the profile is malformed."""
    await setup(hass, cooker, MODEL_K1PRO1)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=profile)
    assert not cooker.sent


@pytest.mark.parametrize(("hardness", "taste"), [(33, 0), (66, 1), (100, 2)])
def test_taste(hardness: int, taste: int) -> None:
    """Test the hardness is sent in three steps."""
    profile = K1Pro1Profile(FINE_RICE)
    profile.set_taste(hardness)
    assert bytes.fromhex(profile.to_hex())[19] == taste


def test_schedule() -> None:
    """Test the time at which the meal is ready is sent and auto keep warm is kept."""
    profile = K1Pro1Profile(FINE_RICE)
    profile.set_schedule(90, NOW)
    # 23:30 + 90 minutes delay + 60 minutes cooking
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0x80 | 2, 0x80 | 0])
    profile.set_schedule(0, NOW)
    assert bytes.fromhex(profile.to_hex())[14:16] == bytes([0, 0x80])


def test_rejected_options() -> None:
    """Test options which aren't supported by the profile."""
    with pytest.raises(CookerException, match="24 hours"):
        K1Pro1Profile(FINE_RICE).set_schedule(1380, NOW)
    with pytest.raises(CookerException, match="is fixed"):
        K1Pro1Profile(FINE_RICE).set_duration(70)

    keep_warm = K1Pro1Profile(K1Pro1.programs["keep_warm"])
    with pytest.raises(CookerException, match="schedule"):
        keep_warm.set_schedule(10, NOW)
    with pytest.raises(CookerException, match="keep warm"):
        keep_warm.set_auto_keep_warm(True)
    with pytest.raises(CookerException, match="Invalid duration"):
        K1Pro1Profile(CUSTOM).set_duration(30)
