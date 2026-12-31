"""Test the chunmi.cooker.eh402."""

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.eh402 import Eh402

from .conftest import MODEL_EH402, FakeCooker
from .test_controls import (
    AUTO_KEEP_WARM,
    COOKING,
    DURATION,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    sent_profile,
    set_number,
    setup,
    switch,
    value,
)
from .test_services import build_profile, start

RICE = Eh402.programs["fine_rice"]
CONGEE = Eh402.programs["congee"]
KEEP_WARM = Eh402.programs["keep_warm"]
# Neither a schedule nor auto keep warm is supported
CAKE = build_profile("010205 00000123 88 0100 0100 0028 0000", 176)


@pytest.mark.parametrize(
    ("status", "state"),
    [
        (1, STATE_OFF),
        (2, STATE_ON),
        (3, STATE_ON),
        (4, STATE_ON),
        (6, STATE_OFF),
        (8, STATE_ON),
        (10, STATE_OFF),
    ],
)
async def test_cooking_switch(
    hass: HomeAssistant, cooker: FakeCooker, status: int, state: str
) -> None:
    """Test the switch is off if a program can be started."""
    cooker.multi_properties["status"] = status
    await setup(hass, cooker, MODEL_EH402)
    assert value(hass, COOKING) == state


async def test_program_id(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the recipe id consists of four bytes."""
    cooker.multi_properties["menu"] = "0505" + "0" * 28 + "00010002"
    await setup(hass, cooker, MODEL_EH402)
    assert value(hass, "sensor.xiaomi_miio_cooker_program") == "Recipe 65538"


@pytest.mark.parametrize(
    ("reported", "favorite"),
    [
        ("00000000", STATE_UNKNOWN),
        ("ffffffff", STATE_UNKNOWN),
        ("00000123", "Recipe 291"),
    ],
)
async def test_favorite(
    hass: HomeAssistant, cooker: FakeCooker, reported: str, favorite: str
) -> None:
    """Test the favorite is unknown if there isn't any."""
    cooker.multi_properties["favs"] = reported
    await setup(hass, cooker, MODEL_EH402)
    assert value(hass, "sensor.xiaomi_miio_cooker_favorite") == favorite


async def test_controls(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the settings are sent and cooking is stopped."""
    await setup(hass, cooker, MODEL_EH402)
    assert value(hass, DURATION) == STATE_UNAVAILABLE

    await select(hass, "congee")
    await set_number(hass, DURATION, 100)
    await set_number(hass, START_DELAY, 90)
    await switch(hass, "off", AUTO_KEEP_WARM)
    await press(hass, START)
    data = sent_profile(cooker)
    original = bytes.fromhex(CONGEE)
    assert data[8:10] == bytes([1, 40])
    # The meal is ready after 190 minutes
    assert data[14:16] == bytes([0x80 | 3, 10])
    assert data[:8] == original[:8]
    assert data[10:14] == original[10:14]
    assert data[16:-2] == original[16:-2]

    cooker.sent.clear()
    await press(hass, STOP)
    assert cooker.sent == [("cancel_cooking", [])]


@pytest.mark.parametrize(
    ("profile", "options", "expected"),
    [
        (RICE, {}, "0100 0000 0000 0080"),
        (RICE, {"schedule": 1}, "0100 0000 0000 8181"),
        (RICE, {"schedule": 1379}, "0100 0000 0000 97bb"),
        (RICE, {"schedule": 0}, "0100 0000 0000 0080"),
        (CONGEE, {"duration": 240}, "0400 0400 0028 0080"),
        (KEEP_WARM, {"duration": 60, "schedule": 30}, "0100 1800 0001 819e"),
        (CAKE, {"auto_keep_warm": False}, "0100 0100 0028 0000"),
    ],
)
async def test_options(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, options: dict, expected: str
) -> None:
    """Test the options of the service."""
    await setup(hass, cooker, MODEL_EH402)
    await start(hass, profile=profile, **options)
    assert sent_profile(cooker)[8:16] == bytes.fromhex(expected)


@pytest.mark.parametrize(
    ("profile", "options"),
    [
        pytest.param(RICE[:-4] + "0000", {}, id="checksum"),
        pytest.param(RICE[:-2], {}, id="length"),
        pytest.param(RICE, {"duration": 50}, id="fixed-duration"),
        pytest.param(CONGEE, {"duration": 39}, id="too-short"),
        pytest.param(CONGEE, {"duration": 241}, id="too-long"),
        pytest.param(RICE, {"schedule": 1380}, id="more-than-24-hours"),
        pytest.param(KEEP_WARM, {"schedule": 1}, id="no-time-left"),
        pytest.param(CAKE, {"schedule": 60}, id="no-schedule-support"),
        pytest.param(CAKE, {"auto_keep_warm": True}, id="no-keep-warm-support"),
    ],
)
async def test_rejected(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, options: dict
) -> None:
    """Test nothing is sent if the profile is invalid or doesn't support an option."""
    await setup(hass, cooker, MODEL_EH402)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=profile, **options)
    assert not cooker.sent
