"""Test the chunmi.cooker.normalcd1."""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from miio import DeviceException
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.normalcd1 import (
    Normalcd1,
)

from .conftest import (
    MODEL_NORMALCD1,
    NORMALCD1_IDLE,
    NORMALCD1_RUNNING,
    FakeCooker,
)
from .test_controls import (
    COOKING,
    FAVORITE,
    START,
    STOP,
    press,
    select_taste,
    sent_profile,
    setup,
    switch,
    value,
)
from .test_services import RICE as NORMAL2_RICE
from .test_services import start

PROGRAMS = Normalcd1.programs
RICE = PROGRAMS["fine_rice"]
STEAMING = PROGRAMS["steaming"]
CAKE = PROGRAMS["cake"]


def test_recipe_ids() -> None:
    """Test the ids of the recipes."""
    assert Normalcd1("127.0.0.1", "0" * 32).program_names == {
        1: "fine_rice",
        2: "quick_rice",
        3: "congee",
        4: "keep_warm",
        5: "steaming",
        6: "stewed_soup",
        7: "cake",
        8: "yogurt",
        9: "brown_rice",
        10: "tasty_rice",
        11: "warm_up_rice",
    }


def test_menu_positions() -> None:
    """Test the programs without a button don't use the position of another one."""
    for profile in PROGRAMS.values():
        data = bytes.fromhex(profile)
        assert data[2] == min(int.from_bytes(data[3:7], "big"), 5)


# The local time is 12:15
@pytest.mark.freeze_time("2026-12-26 11:15:30+00:00")
@pytest.mark.parametrize(
    ("profile", "options", "expected"),
    [
        pytest.param(RICE, {}, "0100 0000 0000 1180", id="unmodified"),
        pytest.param(STEAMING, {"duration": 45}, "002d 0100 000a 1100", id="duration"),
        pytest.param(RICE, {"schedule": 120}, "0100 0000 0000 8f8f", id="schedule"),
        pytest.param(RICE, {"schedule": 720}, "0100 0000 0000 818f", id="midnight"),
        pytest.param(RICE, {"schedule": 0}, "0100 0000 0000 1180", id="no-schedule"),
        pytest.param(
            RICE, {"auto_keep_warm": False}, "0100 0000 0000 1100", id="no-keep-warm"
        ),
        pytest.param(
            STEAMING,
            {"duration": 10, "schedule": 5, "auto_keep_warm": True},
            "000a 0100 000a 8c9e",
            id="all",
        ),
    ],
)
async def test_options(
    hass: HomeAssistant,
    cooker: FakeCooker,
    profile: str,
    options: dict[str, Any],
    expected: str,
) -> None:
    """Test the options modify the header of the profile only."""
    await setup(hass, cooker, MODEL_NORMALCD1)
    await start(hass, profile=profile, **options)
    data = sent_profile(cooker)
    original = bytes.fromhex(profile)
    assert len(data) == 133
    assert data[8:16] == bytes.fromhex(expected)
    assert data[:8] == original[:8]
    assert data[16:-2] == original[16:-2]


@pytest.mark.parametrize(
    ("taste", "expected"), [("soft", 0), ("moderate", 1), ("rigid", 2)]
)
async def test_taste(
    hass: HomeAssistant, cooker: FakeCooker, taste: str, expected: int
) -> None:
    """Test the taste is sent in three steps."""
    await setup(hass, cooker, MODEL_NORMALCD1)
    await select_taste(hass, taste)
    await press(hass, START)
    assert sent_profile(cooker)[19] == expected


@pytest.mark.parametrize(
    ("profile", "options"),
    [
        pytest.param(RICE, {"duration": 50}, id="fixed-duration"),
        pytest.param(STEAMING, {"duration": 61}, id="too-long"),
        pytest.param(STEAMING, {"duration": 9}, id="too-short"),
        pytest.param(CAKE, {"schedule": 60}, id="no-schedule-support"),
        pytest.param(CAKE, {"auto_keep_warm": True}, id="no-keep-warm-support"),
        pytest.param(RICE, {"schedule": 1380}, id="more-than-24-hours"),
        pytest.param("013b" + RICE[4:], {}, id="wrong-type"),
        pytest.param(RICE[:-2], {}, id="incomplete"),
        pytest.param(NORMAL2_RICE, {}, id="other-model"),
    ],
)
async def test_rejected(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, options: dict[str, Any]
) -> None:
    """Test nothing is sent if the profile or an option is invalid."""
    await setup(hass, cooker, MODEL_NORMALCD1)
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=profile, **options)
    assert not cooker.sent


async def test_checksum_is_corrected(
    hass: HomeAssistant, cooker: FakeCooker, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a wrong checksum is corrected."""
    await setup(hass, cooker, MODEL_NORMALCD1)
    await start(hass, profile=RICE[:-4] + "6677")
    assert sent_profile(cooker).hex() == RICE
    assert "checksum of the cooking profile is invalid" in caplog.text


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the stop command."""
    cooker.normalcd1_properties = NORMALCD1_RUNNING
    await setup(hass, cooker, MODEL_NORMALCD1)
    assert value(hass, COOKING) == "on"
    await press(hass, STOP)
    await switch(hass, "off", COOKING)
    assert cooker.sent == [("set_cancel", [])] * 2


async def test_favorite(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the favorite is shown but can't be changed."""
    await setup(hass, cooker, MODEL_NORMALCD1)
    assert hass.states.get(FAVORITE) is None
    assert value(hass, "sensor.xiaomi_miio_cooker_favorite") == "cake"


def test_unexpected_response(cooker: FakeCooker) -> None:
    """Test a response is rejected if the order of the values is unknown."""
    cooker.model = MODEL_NORMALCD1
    cooker.normalcd1_properties = NORMALCD1_IDLE[:-1]
    with pytest.raises(DeviceException, match="Unexpected number of properties: 23"):
        Normalcd1("127.0.0.1", "0" * 32).status()


async def test_additional_values(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test further values are ignored."""
    cooker.normalcd1_properties = [*NORMALCD1_RUNNING, 0, "00"]
    await setup(hass, cooker, MODEL_NORMALCD1)
    assert value(hass, "sensor.xiaomi_miio_cooker_mode") == "running"
    assert value(hass, "sensor.xiaomi_miio_cooker_error") == "none"
