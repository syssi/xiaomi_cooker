"""Test the chunmi.cooker.normalcd2."""

from binascii import crc_hqx
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.normalcd2 import (
    NormalCd2,
)

from .conftest import (
    MODEL_NORMALCD2,
    NORMALCD1_RUNNING,
    NORMALCD1_STOPPED,
    FakeCooker,
)
from .test_controls import (
    AUTO_KEEP_WARM,
    COOKING,
    DURATION,
    FAVORITE,
    MODE,
    START,
    START_DELAY,
    STOP,
    press,
    select,
    select_taste,
    sent_profile,
    set_number,
    setup,
    switch,
    value,
)
from .test_services import RICE, start
from .test_set_favorite import set_favorite

PREFIX = "sensor.xiaomi_miio_cooker_"
PROGRAMS = NormalCd2.programs


@pytest.fixture(autouse=True)
def time(freezer: FrozenDateTimeFactory) -> None:
    """Freeze the time because the start delay depends on it."""
    # 18:00 at the time zone of Home Assistant
    freezer.move_to("2026-01-15 17:00:00+00:00")


def with_values(properties: list[Any], **values: Any) -> list[Any]:
    """Return the properties with other values."""
    names = ("status", "menu", "phase", "t_cook", "t_left")
    return [
        values.get(name, reported)
        for name, reported in zip(
            [*names, *range(len(names), len(properties))], properties, strict=True
        )
    ]


def with_checksum(data: bytes | bytearray) -> str:
    """Return the profile including the checksum."""
    return (data + crc_hqx(data, 0).to_bytes(2, "big")).hex()


async def test_running(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the state while cooking."""
    cooker.normalcd2_properties = NORMALCD1_RUNNING
    await setup(hass, cooker, MODEL_NORMALCD2)
    assert cooker.requests[-1] == ("get_prop", ["all"])
    assert value(hass, COOKING) == STATE_ON
    for key, expected in {
        "mode": "running",
        "program": "fine_rice",
        "temperature": "102",
        "remaining": "24",
        "duration": "60",
        "favorite": "brown_rice",
        "program_phase_id": "7",
        "program_phase": STATE_UNKNOWN,
        "rice_id": "1",
        "taste": "1",
        "taste_phase": "1",
    }.items():
        assert value(hass, f"{PREFIX}{key}") == expected, key


@pytest.mark.parametrize(
    ("status", "mode", "cooking", "remaining"),
    [
        (1, "waiting", STATE_OFF, "0"),
        (3, "auto_keep_warm", STATE_ON, "0"),
        (4, "pre_cook", STATE_ON, STATE_UNKNOWN),
        (5, STATE_UNKNOWN, STATE_OFF, "0"),
        (6, STATE_UNKNOWN, STATE_OFF, "0"),
        (8, "error", STATE_ON, "0"),
        (99, STATE_UNKNOWN, STATE_ON, "0"),
    ],
)
async def test_modes(
    hass: HomeAssistant,
    cooker: FakeCooker,
    status: int,
    mode: str,
    cooking: str,
    remaining: str,
) -> None:
    """Test the other modes. The stage of the last cooking process is hidden."""
    cooker.normalcd2_properties = with_values(NORMALCD1_STOPPED, status=status)
    await setup(hass, cooker, MODEL_NORMALCD2)
    assert value(hass, MODE) == mode
    assert value(hass, COOKING) == cooking
    assert value(hass, f"{PREFIX}remaining") == remaining
    assert value(hass, f"{PREFIX}temperature") == "31"
    assert value(hass, f"{PREFIX}program_phase_id") == "unknown"


async def test_keep_warm_program(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the elapsed time of the program is converted."""
    cooker.normalcd2_properties = with_values(
        NORMALCD1_RUNNING, menu="0300000004", t_cook=1440, t_left="00000e1060becbce"
    )
    await setup(hass, cooker, MODEL_NORMALCD2)
    assert value(hass, f"{PREFIX}program") == "keep_warm"
    assert value(hass, f"{PREFIX}remaining") == "1380"


async def test_unknown_program(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the recipe id is shown."""
    cooker.normalcd2_properties = with_values(NORMALCD1_STOPPED, menu="0400000123")
    await setup(hass, cooker, MODEL_NORMALCD2)
    assert value(hass, f"{PREFIX}program") == "Recipe 291"


async def test_incomplete_response(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the entities are unavailable."""
    entry = await setup(hass, cooker, MODEL_NORMALCD2)
    cooker.normalcd2_properties = NORMALCD1_STOPPED[:-1]
    await entry.runtime_data.async_refresh()
    assert value(hass, MODE) == STATE_UNAVAILABLE


async def test_start_with_all_options(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the options are written to the profile."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    await select(hass, "congee")
    await set_number(hass, DURATION, 125)
    await set_number(hass, START_DELAY, 90)
    await switch(hass, "off")
    await press(hass, START)

    expected = bytearray.fromhex(PROGRAMS["congee"])[:-2]
    expected[8:10] = (2, 5)
    # 18:00 + 90 minutes + 125 minutes
    expected[14:16] = (0x80 | 21, 35)
    assert sent_profile(cooker)[:-2] == expected


@pytest.mark.parametrize(
    ("taste", "expected"), [("soft", 0), ("moderate", 1), ("rigid", 2)]
)
async def test_taste(
    hass: HomeAssistant, cooker: FakeCooker, taste: str, expected: int
) -> None:
    """Test the taste of the program fine rice."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    await select_taste(hass, taste)
    await press(hass, START)
    profile = bytearray.fromhex(PROGRAMS["fine_rice"])[:-2]
    profile[19] = expected
    assert sent_profile(cooker)[:-2] == profile


async def test_unsupported_options(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the options depend on the program."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    for program, limits in {
        "congee": (40, 240),
        "cake": (50, 60),
        "yogurt": (360, 720),
        "steaming": (10, 60),
        "stewed_soup": (60, 240),
        "warm_up_rice": (25, 35),
    }.items():
        await select(hass, program)
        state = hass.states.get(DURATION)
        assert state is not None
        assert (state.attributes["min"], state.attributes["max"]) == limits, program

    await select(hass, "cake")
    assert value(hass, START_DELAY) == STATE_UNAVAILABLE
    assert value(hass, AUTO_KEEP_WARM) == STATE_UNAVAILABLE
    await select(hass, "keep_warm")
    assert value(hass, DURATION) == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("program", "options", "error"),
    [
        ("cake", {"duration": 49}, "Invalid duration"),
        ("fine_rice", {"duration": 60}, "is fixed"),
        ("cake", {"schedule": 10}, "doesn't support a schedule"),
        ("cake", {"auto_keep_warm": True}, "doesn't support auto keep warm"),
        ("congee", {"schedule": 1350}, "within the next 24 hours"),
    ],
)
async def test_rejected_options(
    hass: HomeAssistant,
    cooker: FakeCooker,
    program: str,
    options: dict[str, Any],
    error: str,
) -> None:
    """Test nothing is sent if an option isn't supported."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    with pytest.raises(ServiceValidationError, match=error):
        await start(hass, profile=PROGRAMS[program], **options)
    assert not cooker.sent


@pytest.mark.parametrize(
    ("profile", "error"),
    [
        (RICE, "Unexpected length of 121 bytes"),
        (
            with_checksum(b"\x01\x3b" + bytes.fromhex(PROGRAMS["cake"])[2:-2]),
            "another model",
        ),
    ],
)
async def test_rejected_profiles(
    hass: HomeAssistant, cooker: FakeCooker, profile: str, error: str
) -> None:
    """Test invalid profiles and the ones of other models aren't sent."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    with pytest.raises(ServiceValidationError, match=error):
        await start(hass, profile=profile)
    assert not cooker.sent


async def test_checksum_is_corrected(
    hass: HomeAssistant, cooker: FakeCooker, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a wrong checksum is corrected."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    await start(hass, profile=PROGRAMS["cake"][:-4] + "6677")
    assert sent_profile(cooker).hex() == PROGRAMS["cake"]
    assert "checksum of the cooking profile is invalid" in caplog.text


async def test_disabled_schedule(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the time which is preset at the cooker is retained."""
    profile = bytearray.fromhex(PROGRAMS["fine_rice"])[:-2]
    profile[14] |= 0x80
    await setup(hass, cooker, MODEL_NORMALCD2)
    await start(hass, profile=with_checksum(profile), schedule=0)
    assert sent_profile(cooker).hex() == PROGRAMS["fine_rice"]


async def test_stop(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the command."""
    cooker.normalcd2_properties = NORMALCD1_RUNNING
    await setup(hass, cooker, MODEL_NORMALCD2)
    await press(hass, STOP)
    assert cooker.sent == [("set_cancel", [])]


async def test_favorite(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the favorite can't be changed."""
    await setup(hass, cooker, MODEL_NORMALCD2)
    assert hass.states.get(FAVORITE) is None
    with pytest.raises(ServiceValidationError, match="Xiaomi Miio Cooker"):
        await set_favorite(hass, profile=PROGRAMS["cake"])
    assert not cooker.sent
