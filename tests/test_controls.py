"""Test the controls of the cooker."""

import asyncio
from binascii import crc_hqx
from unittest.mock import MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import (
    CONF_HOST,
    CONF_TOKEN,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_mock_restore_state_shutdown_restart,
    mock_restore_cache_with_extra_data,
)

from custom_components.xiaomi_miio_cooker.const import (
    CONF_MODEL,
    DEFAULT_NAME,
    DOMAIN,
    SUPPORTED_MODELS,
)
from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.classic import (
    ClassicCooker,
)
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.profile import (
    ClassicProfile,
    correct_checksum,
)

from .conftest import (
    CUSTOM_MODELS,
    HOST,
    IDLE,
    KEEP_WARM,
    MODEL_C301,
    MODEL_CMC301,
    MODEL_CMK7,
    MODEL_EH3,
    MODEL_K1PRO1,
    MODEL_MINI1,
    MODEL_MULTI,
    MODEL_NAEG1,
    MODEL_NORMALCD1,
    RUNNING,
    TOKEN,
    UNIQUE_ID,
    WY_MODELS,
    FakeCooker,
)

CLASSIC_MODELS = [m for m in SUPPORTED_MODELS if issubclass(COOKERS[m], ClassicCooker)]
# These models expect the taste in three steps instead of percent
TASTE_STEPS_MODELS = [
    "chunmi.cooker.normal3",
    "chunmi.cooker.normal4",
    "chunmi.cooker.press1",
]
# The heating curve of these models depends on the taste
TASTE_CURVES = {
    model: {
        "soft": soft,
        "moderate": [8, 9, 10, 12, 15],
        "rigid": [6, 7, 8, 10, 12],
    }
    for soft, models in (
        ([12, 13, 14, 14, 18], ("normal1", "normal2", "normal5", "najpn1", "naeg1")),
        ([11, 12, 12, 12, 18], ("normal3", "normal4")),
    )
    for model in (f"chunmi.cooker.{name}" for name in models)
}
TASTE_CURVE_POSITIONS = (22, 36, 50, 64, 71)
MODELS_WITH_PROGRAMS = [m for m in SUPPORTED_MODELS if COOKERS[m].programs]

PROGRAM = "select.xiaomi_miio_cooker_program"
DURATION = "number.xiaomi_miio_cooker_cooking_duration"
START_DELAY = "number.xiaomi_miio_cooker_start_delay"
AUTO_KEEP_WARM = "switch.xiaomi_miio_cooker_auto_keep_warm"
TASTE = "select.xiaomi_miio_cooker_taste"
FAVORITE = "select.xiaomi_miio_cooker_favorite"
COOKING = "switch.xiaomi_miio_cooker_cooking"
START = "button.xiaomi_miio_cooker_start"
STOP = "button.xiaomi_miio_cooker_stop"
SILENCE_REMINDER = "button.xiaomi_miio_cooker_silence_reminder"
SYNCHRONIZE_CLOCK = "button.xiaomi_miio_cooker_synchronize_clock"
MODE = "sensor.xiaomi_miio_cooker_mode"


async def setup(
    hass: HomeAssistant, cooker: FakeCooker, model: str = "chunmi.cooker.normal2"
) -> MockConfigEntry:
    """Set up a cooker."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    cooker.model = model
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=UNIQUE_ID,
        title=DEFAULT_NAME,
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_MODEL: model},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def value(hass: HomeAssistant, entity_id: str) -> str:
    """Return the state of an entity."""
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


async def press(hass: HomeAssistant, entity_id: str) -> None:
    """Press a button."""
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )


async def select(hass: HomeAssistant, program: str) -> None:
    """Select a program."""
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": PROGRAM, "option": program},
        blocking=True,
    )


async def set_number(hass: HomeAssistant, entity_id: str, number: int) -> None:
    """Set the value of a number."""
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": number}, blocking=True
    )


async def switch(
    hass: HomeAssistant, state: str, entity_id: str = AUTO_KEEP_WARM
) -> None:
    """Turn a switch on or off."""
    await hass.services.async_call(
        "switch", f"turn_{state}", {"entity_id": entity_id}, blocking=True
    )


def sent_profile(cooker: FakeCooker) -> bytes:
    """Return the only profile sent to the cooker."""
    ((command, parameters),) = cooker.sent
    if command == "action":
        assert parameters["aiid"] == (6 if cooker.model == MODEL_CMC301 else 1)
        # The profile is the last parameter
        parameter = parameters["in"][-1]
        piids = {(2, 1): 16, (2, 6): 27, (3, 1): 10, (4, 1): 15, (5, 1): 1}
        assert parameter["piid"] == piids[parameters["siid"], parameters["aiid"]]
        parameters = [parameter["value"]]
    else:
        assert command == "set_start"
    (profile,) = parameters
    # Some models expect the name of the recipe in front of the profile
    data = bytes.fromhex(profile.rpartition(",")[2])
    assert crc_hqx(data, 0) == 0
    return data


async def test_unique_ids(
    hass: HomeAssistant, cooker: FakeCooker, entity_registry: er.EntityRegistry
) -> None:
    """Test all controls provide a unique id and a stable entity id."""
    entry = await setup(hass, cooker)
    entities = {
        entity.entity_id: entity.unique_id
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if entity.domain != "sensor"
    }
    assert entities == {
        PROGRAM: f"{UNIQUE_ID}_program",
        TASTE: f"{UNIQUE_ID}_taste",
        FAVORITE: f"{UNIQUE_ID}_favorite",
        DURATION: f"{UNIQUE_ID}_duration",
        START_DELAY: f"{UNIQUE_ID}_start_delay",
        COOKING: f"{UNIQUE_ID}_cooking",
        AUTO_KEEP_WARM: f"{UNIQUE_ID}_auto_keep_warm",
        START: f"{UNIQUE_ID}_start",
        STOP: f"{UNIQUE_ID}_stop",
        SILENCE_REMINDER: f"{UNIQUE_ID}_silence_reminder",
        SYNCHRONIZE_CLOCK: f"{UNIQUE_ID}_synchronize_clock",
        "number.xiaomi_miio_cooker_display_timeout": f"{UNIQUE_ID}_display_timeout",
        "number.xiaomi_miio_cooker_lid_open_timeout": f"{UNIQUE_ID}_lid_open_timeout",
        "number.xiaomi_miio_cooker_lid_warning_time": f"{UNIQUE_ID}_lid_warning_time",
        "switch.xiaomi_miio_cooker_display_always_on": (
            f"{UNIQUE_ID}_display_always_on"
        ),
        "switch.xiaomi_miio_cooker_delayed_lid_warning": (
            f"{UNIQUE_ID}_delayed_lid_warning"
        ),
    }


@pytest.mark.parametrize("model", MODELS_WITH_PROGRAMS)
async def test_all_programs(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test each program is sent unmodified except for the taste and the favorite."""
    await setup(hass, cooker, model)
    state = hass.states.get(PROGRAM)
    assert state is not None
    assert state.attributes["options"] == list(COOKERS[model].programs)

    for program, profile in COOKERS[model].programs.items():
        cooker.sent.clear()
        await select(hass, program)
        assert not cooker.sent
        await press(hass, START)
        expected = bytearray.fromhex(profile)[:-2]
        # The moderate taste is part of the profiles of the other models
        if program == "fine_rice" and model in CLASSIC_MODELS:
            expected[7] = 1 if model in TASTE_STEPS_MODELS else 66
        # The profiles of the vendor are set to soft
        if program == "fine_rice" and model in (
            MODEL_EH3,
            MODEL_C301,
            MODEL_CMC301,
            *CUSTOM_MODELS,
        ):
            expected[19] = 1
        if model == MODEL_CMK7:
            # The unit is percent. The food is kept warm for 4 hours.
            if program == "fine_rice":
                expected[19] = 66
            if expected[7] & 0x20:
                expected[23] = 4
        # The cooker must not replace its favorite
        if model in CLASSIC_MODELS and expected[0]:
            expected[2] &= 0x7F
        if model in (*WY_MODELS, *CUSTOM_MODELS) and expected[6] > 4:
            expected[2] = 5
            expected[7] &= 0x7F
        # Keep warm is recognized by its position
        if model == MODEL_MINI1 and program != "keep_warm":
            expected[2] = 10
        assert sent_profile(cooker)[:-2] == expected


async def select_taste(hass: HomeAssistant, taste: str) -> None:
    """Select the taste."""
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": TASTE, "option": taste},
        blocking=True,
    )


async def test_taste(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the taste is sent as soon as cooking is started."""
    await setup(hass, cooker)
    state = hass.states.get(TASTE)
    assert state is not None
    assert state.state == "moderate"
    assert state.attributes["options"] == ["soft", "moderate", "rigid"]

    for taste, hardness in (("soft", 33), ("moderate", 66), ("rigid", 100)):
        await select_taste(hass, taste)
        assert value(hass, TASTE) == taste
        assert not cooker.sent
        await press(hass, START)
        assert sent_profile(cooker)[7] == hardness
        cooker.sent.clear()

    # Not supported by the other programs
    await select(hass, "quick_rice")
    assert value(hass, TASTE) == STATE_UNAVAILABLE
    await press(hass, START)
    assert sent_profile(cooker)[7] == 0

    # The default is used after changing the program
    await select(hass, "fine_rice")
    assert value(hass, TASTE) == "moderate"


@pytest.mark.parametrize("model", TASTE_STEPS_MODELS)
@pytest.mark.parametrize(
    ("taste", "expected"), [("soft", 0), ("moderate", 1), ("rigid", 2)]
)
async def test_taste_in_steps(
    hass: HomeAssistant, cooker: FakeCooker, model: str, taste: str, expected: int
) -> None:
    """Test some models receive the taste in three steps."""
    await setup(hass, cooker, model)
    await select_taste(hass, taste)
    await press(hass, START)
    assert sent_profile(cooker)[7] == expected


@pytest.mark.parametrize("model", CLASSIC_MODELS)
@pytest.mark.parametrize("taste", ["soft", "moderate", "rigid"])
async def test_taste_curve(
    hass: HomeAssistant, cooker: FakeCooker, model: str, taste: str
) -> None:
    """Test the taste changes nothing but its values of the heating curve."""
    await setup(hass, cooker, model)
    await select_taste(hass, taste)
    await press(hass, START)
    expected = bytearray.fromhex(COOKERS[model].programs["fine_rice"])
    if model in TASTE_CURVES:
        curve = TASTE_CURVES[model][taste]
        for position, minutes in zip(TASTE_CURVE_POSITIONS, curve, strict=True):
            expected[position] = minutes
    profile = sent_profile(cooker)
    assert profile[11:-2] == expected[11:-2]
    assert correct_checksum(profile.hex()) == profile.hex()


def test_taste_of_custom_curve() -> None:
    """Test the heating curve of a custom recipe is retained."""
    profile = bytearray.fromhex(COOKERS["chunmi.cooker.normal2"].programs["fine_rice"])
    profile[71] = 20
    parsed = ClassicProfile(correct_checksum(profile.hex()))
    parsed.set_taste(100)
    sent = bytes.fromhex(parsed.to_hex())
    assert sent[7] == 100
    assert sent[11:-2] == profile[11:-2]


async def test_no_taste_of_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the taste isn't provided for the eh1."""
    await setup(hass, cooker, MODEL_MULTI)
    assert hass.states.get(TASTE) is None


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"taste": "rigid"}, "rigid"),
        ({"taste": "removed"}, "moderate"),
        ({}, "moderate"),
    ],
)
async def test_restore_taste(
    hass: HomeAssistant, cooker: FakeCooker, data: dict, expected: str
) -> None:
    """Test a valid taste is restored."""
    data = {"program": "fine_rice", **data}
    mock_restore_cache_with_extra_data(hass, [(State(PROGRAM, "fine_rice"), data)])
    await setup(hass, cooker)
    assert value(hass, TASTE) == expected


@pytest.mark.parametrize("model", [*CLASSIC_MODELS, MODEL_NORMALCD1, MODEL_K1PRO1])
async def test_adjustable_duration(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the duration of the programs of all models."""
    await setup(hass, cooker, model)
    for program, limits in {
        "congee": (40, 240),
        "cake": (40 if model in (MODEL_K1PRO1, MODEL_NAEG1) else 50, 60),
        "yogurt": (360, 720),
        "stewed_soup": (60, 240),
    }.items():
        if program not in COOKERS[model].programs:
            continue
        await select(hass, program)
        state = hass.states.get(DURATION)
        assert state is not None
        assert (state.attributes["min"], state.attributes["max"]) == limits, program


@pytest.mark.parametrize("model", [*CLASSIC_MODELS, MODEL_NORMALCD1])
async def test_steaming(hass: HomeAssistant, cooker: FakeCooker, model: str) -> None:
    """Test the start delay and that the heating curve isn't shifted."""
    await setup(hass, cooker, model)
    await select(hass, "steaming")
    # The profile of the naeg1 doesn't support a delayed start
    expected = STATE_UNAVAILABLE if model == MODEL_NAEG1 else "0"
    assert value(hass, START_DELAY) == expected
    if "normal" in model or model == MODEL_NAEG1:
        profile = bytes.fromhex(COOKERS[model].programs["steaming"])
        position = 87 if model == MODEL_NORMALCD1 else 69
        assert profile[position : position + 4].hex() == "280a003c"


@pytest.mark.parametrize(
    ("program", "duration", "start_delay", "auto_keep_warm"),
    [
        ("fine_rice", STATE_UNAVAILABLE, "0", STATE_ON),
        ("congee", "90", "0", STATE_ON),
        ("steaming", "30", "0", STATE_OFF),
        ("cake", "60", STATE_UNAVAILABLE, STATE_UNAVAILABLE),
        ("yogurt", "480", STATE_UNAVAILABLE, STATE_UNAVAILABLE),
        ("warm_up_rice", STATE_UNAVAILABLE, "0", STATE_OFF),
        ("tasty_rice", STATE_UNAVAILABLE, "0", STATE_ON),
        ("stewed_soup", "60", "0", STATE_ON),
    ],
)
async def test_supported_settings(
    hass: HomeAssistant,
    cooker: FakeCooker,
    program: str,
    duration: str,
    start_delay: str,
    auto_keep_warm: str,
) -> None:
    """Test settings are unavailable if the program doesn't support them."""
    await setup(hass, cooker)
    await select(hass, program)
    assert value(hass, DURATION) == duration
    assert value(hass, START_DELAY) == start_delay
    assert value(hass, AUTO_KEEP_WARM) == auto_keep_warm


@pytest.mark.parametrize("model", ["chunmi.cooker.press1", "chunmi.cooker.press2"])
async def test_extra_quick_rice(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the program of the pressure cookers is sent as provided."""
    await setup(hass, cooker, model)
    await select(hass, "extra_quick_rice")
    assert value(hass, DURATION) == STATE_UNAVAILABLE
    assert value(hass, START_DELAY) == "0"
    assert value(hass, AUTO_KEEP_WARM) == STATE_ON

    await press(hass, START)
    profile = sent_profile(cooker)
    assert profile == bytes.fromhex(COOKERS[model].programs["extra_quick_rice"])
    # Recipe id, supported options and the duration of 30 minutes
    assert profile[:5].hex() == "010561001e"


async def test_settings(
    hass: HomeAssistant, cooker: FakeCooker, freezer: FrozenDateTimeFactory
) -> None:
    """Test the settings are sent as soon as cooking is started."""
    freezer.move_to("2026-01-15 17:00:00+00:00")
    await setup(hass, cooker)
    await select(hass, "steaming")
    state = hass.states.get(DURATION)
    assert state is not None
    assert (state.attributes["min"], state.attributes["max"]) == (10, 60)

    await set_number(hass, DURATION, 45)
    await set_number(hass, START_DELAY, 120)
    await switch(hass, "on")
    assert value(hass, DURATION) == "45"
    assert value(hass, START_DELAY) == "120"
    assert value(hass, AUTO_KEEP_WARM) == STATE_ON
    assert not cooker.sent

    await press(hass, START)
    data = sent_profile(cooker)
    assert data[3:5] == bytes([0, 45])
    # 18:00 local time, a delay of 2 hours and a duration of 45 minutes
    assert data[9:11] == bytes([0x80 | 20, 0x80 | 45])

    # The delay is used once
    assert value(hass, START_DELAY) == "0"
    assert value(hass, DURATION) == "45"
    assert value(hass, AUTO_KEEP_WARM) == STATE_ON

    cooker.sent.clear()
    await switch(hass, "off")
    await press(hass, START)
    assert sent_profile(cooker)[9:11] == bytes([1, 5])

    # The defaults of the program are used after changing the program
    await select(hass, "congee")
    await select(hass, "steaming")
    assert value(hass, DURATION) == "30"


async def test_duration_out_of_range(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the duration is limited by the program."""
    await setup(hass, cooker)
    await select(hass, "steaming")
    with pytest.raises(ServiceValidationError):
        await set_number(hass, DURATION, 61)
    assert value(hass, DURATION) == "30"


async def test_multi_cooker(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the settings and commands of the eh1."""
    await setup(hass, cooker, MODEL_MULTI)
    await select(hass, "keep_warm")
    assert value(hass, DURATION) == STATE_UNKNOWN

    await select(hass, "congee")
    await set_number(hass, DURATION, 100)
    await set_number(hass, START_DELAY, 90)
    await press(hass, START)
    data = sent_profile(cooker)
    assert data[8:10] == bytes([1, 40])
    # The meal is ready after 190 minutes
    assert data[14:16] == bytes([0x80 | 3, 0x80 | 10])

    cooker.sent.clear()
    await press(hass, STOP)
    assert cooker.sent == [("cancel_cooking", [])]


async def test_stop(hass: HomeAssistant, cooker: FakeCooker, sleep: MagicMock) -> None:
    """Test cooking is stopped."""
    await setup(hass, cooker)
    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end02"])]
    sleep.assert_not_called()


@pytest.mark.parametrize("stop", ["button", "service"])
@pytest.mark.parametrize(
    ("elapsed", "expected"), [(0, 3), (1.75, 1.25), (3, None), (60, None)]
)
async def test_stop_after_start(
    hass: HomeAssistant,
    cooker: FakeCooker,
    sleep: MagicMock,
    stop: str,
    elapsed: float,
    expected: float | None,
) -> None:
    """Test the stop command isn't sent as long as the cooker ignores it."""
    await setup(hass, cooker)
    sleep.side_effect = lambda _: cooker.sent.append(("sleep", None))

    with patch(
        "custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface.time.monotonic",
        side_effect=[100, 100 + elapsed],
    ):
        await press(hass, START)
        if stop == "button":
            await press(hass, STOP)
        else:
            await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)

    commands = [command for command, _ in cooker.sent]
    if expected is None:
        assert commands == ["set_start", "set_func"]
    else:
        assert commands == ["set_start", "sleep", "set_func"]
        sleep.assert_called_once_with(expected)


async def test_stop_after_unconfirmed_start(
    hass: HomeAssistant, cooker: FakeCooker, sleep: MagicMock
) -> None:
    """Test a start without a response is taken into account."""
    await setup(hass, cooker)
    cooker.disconnect()
    with pytest.raises(HomeAssistantError):
        await press(hass, START)
    cooker.error = None
    await press(hass, STOP)
    sleep.assert_called_once()
    assert cooker.sent == [("set_func", ["end02"])]


@pytest.mark.parametrize("stop", ["button", "service"])
@pytest.mark.parametrize(
    ("model", "version", "command"),
    [
        ("chunmi.cooker.press1", "0038", "end"),
        ("chunmi.cooker.press1", "0039", "end02"),
        ("chunmi.cooker.press1", None, "end"),
        ("chunmi.cooker.press2", "0008", "end02"),
        ("chunmi.cooker.press2", None, "end02"),
        ("chunmi.cooker.normal1", "0020", "end02"),
        ("chunmi.cooker.normal2", "0021", "end"),
        ("chunmi.cooker.normal2", "0022", "end02"),
        ("chunmi.cooker.normal2", "0026", "end02"),
        ("chunmi.cooker.normal2", "unknown", "end"),
        ("chunmi.cooker.normal3", "0008", "end"),
        ("chunmi.cooker.normal3", "0009", "end02"),
        ("chunmi.cooker.normal4", "0017", "end02"),
        ("chunmi.cooker.normal5", "0008", "end02"),
        ("chunmi.cooker.naeg1", "0001", "end02"),
        ("chunmi.cooker.naeg1", None, "end02"),
    ],
)
async def test_stop_command(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    version: str | None,
    command: str,
    stop: str,
) -> None:
    """Test the command depends on the model and the firmware version."""
    cooker.mcu_firmware_version = version
    await setup(hass, cooker, model)
    if stop == "button":
        await press(hass, STOP)
    else:
        await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)
    assert cooker.sent == [("set_func", [command])]


async def test_stop_after_firmware_update(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the command is adapted as soon as the new firmware version is known."""
    cooker.mcu_firmware_version = "0038"
    entry = await setup(hass, cooker, "chunmi.cooker.press1")
    await press(hass, STOP)

    cooker.mcu_firmware_version = "0039"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end"]), ("set_func", ["end02"])]


@pytest.mark.parametrize("button", [START, STOP])
async def test_unreachable(
    hass: HomeAssistant, cooker: FakeCooker, button: str
) -> None:
    """Test the settings are retained if the command fails."""
    await setup(hass, cooker)
    await set_number(hass, START_DELAY, 60)
    cooker.disconnect()
    with pytest.raises(HomeAssistantError, match=DEFAULT_NAME):
        await press(hass, button)
    assert value(hass, START_DELAY) == "60"


async def test_new_delay_while_refreshing(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test a delay set while the state is refreshed isn't overwritten."""
    entry = await setup(hass, cooker)
    await set_number(hass, START_DELAY, 60)
    refreshing = asyncio.Event()
    proceed = asyncio.Event()

    async def refresh() -> None:
        refreshing.set()
        await proceed.wait()

    with patch.object(entry.runtime_data, "async_refresh", refresh):
        task = hass.async_create_task(press(hass, START))
        await refreshing.wait()
        assert value(hass, START_DELAY) == "0"
        await set_number(hass, START_DELAY, 120)
        proceed.set()
        await task

    assert len(cooker.sent) == 1
    assert value(hass, START_DELAY) == "120"


@pytest.mark.parametrize(("button", "mode"), [(START, "running"), (STOP, "waiting")])
async def test_refresh(
    hass: HomeAssistant, cooker: FakeCooker, button: str, mode: str
) -> None:
    """Test the state is updated immediately."""
    cooker.properties = IDLE if button == START else RUNNING
    await setup(hass, cooker)
    cooker.properties = RUNNING if button == START else IDLE
    assert value(hass, MODE) != mode
    await press(hass, button)
    assert value(hass, MODE) == mode


@pytest.mark.parametrize(
    ("properties", "state"),
    [
        (IDLE, STATE_OFF),
        (["set01", *IDLE[1:]], STATE_OFF),
        (["precook", *IDLE[1:]], STATE_ON),
        (RUNNING, STATE_ON),
        (KEEP_WARM, STATE_ON),
    ],
    ids=["waiting", "set01", "precook", "running", "autokeepwarm"],
)
async def test_cooking_switch_state(
    hass: HomeAssistant, cooker: FakeCooker, properties: list[str], state: str
) -> None:
    """Test the switch is off only if the cooker is idle."""
    cooker.properties = properties
    await setup(hass, cooker)
    assert value(hass, COOKING) == state


@pytest.mark.parametrize(
    ("status", "state"), [(1, STATE_OFF), (2, STATE_ON), (3, STATE_ON), (4, STATE_ON)]
)
async def test_cooking_switch_state_of_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker, status: int, state: str
) -> None:
    """Test the switch of the eh1 is off only if the cooker is idle."""
    cooker.multi_properties["status"] = status
    await setup(hass, cooker, MODEL_MULTI)
    assert value(hass, COOKING) == state


async def test_cooking_switch_starts(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the switch starts the selected program and is on afterwards."""
    await setup(hass, cooker)
    await select(hass, "quick_rice")
    cooker.properties = RUNNING
    await switch(hass, "on", COOKING)
    recipe = bytes.fromhex(COOKERS[cooker.model].programs["quick_rice"])
    assert sent_profile(cooker)[:4] == recipe[:4]
    assert value(hass, COOKING) == STATE_ON


async def test_cooking_switch_does_not_restart(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test a running cooking process isn't restarted."""
    cooker.properties = RUNNING
    await setup(hass, cooker)
    await switch(hass, "on", COOKING)
    assert not cooker.sent


async def test_cooking_switch_stops(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the switch stops cooking and is off afterwards."""
    cooker.properties = RUNNING
    await setup(hass, cooker)
    cooker.properties = IDLE
    await switch(hass, "off", COOKING)
    assert cooker.sent == [("set_func", ["end02"])]
    assert value(hass, COOKING) == STATE_OFF


@pytest.mark.parametrize(
    ("setting", "expected"), [("0000", "00"), ("0001", "00"), ("0100", "01")]
)
async def test_synchronize_clock(
    hass: HomeAssistant,
    cooker: FakeCooker,
    freezer: FrozenDateTimeFactory,
    setting: str,
    expected: str,
) -> None:
    """Test the local time is sent and the other setting is retained."""
    freezer.move_to("2026-12-31 23:05:00+00:00")
    cooker.setting = setting
    await setup(hass, cooker)
    await press(hass, SYNCHRONIZE_CLOCK)
    assert cooker.sent == [("set_setting", [f"{expected},,,01,,,2701010005"])]


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_synchronize_clock_models(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the button is provided by the models which support the command only."""
    await setup(hass, cooker, model)
    supported = model in ("chunmi.cooker.normal2", "chunmi.cooker.normal3")
    assert (hass.states.get(SYNCHRONIZE_CLOCK) is not None) == supported


@pytest.mark.parametrize("properties", [RUNNING, KEEP_WARM, ["precook", *IDLE[1:]]])
async def test_synchronize_clock_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, properties: list[str]
) -> None:
    """Test the clock can't be changed unless the cooker is idle."""
    cooker.properties = properties
    await setup(hass, cooker)
    assert value(hass, SYNCHRONIZE_CLOCK) == STATE_UNAVAILABLE


@pytest.mark.parametrize("properties", [IDLE, RUNNING, KEEP_WARM])
async def test_silence_reminder(
    hass: HomeAssistant, cooker: FakeCooker, properties: list[str]
) -> None:
    """Test the reminder tone is silenced without stopping the cooker."""
    cooker.properties = properties
    await setup(hass, cooker)
    await press(hass, SILENCE_REMINDER)
    assert cooker.sent == [("set_func", ["nowarn"])]


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_silence_reminder_models(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the button is provided by the chunmi.cooker.normal2 only."""
    await setup(hass, cooker, model)
    supported = model == "chunmi.cooker.normal2"
    assert (hass.states.get(SILENCE_REMINDER) is not None) == supported


async def test_successive_actions(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the state is up to date and no action is ignored."""
    await setup(hass, cooker)
    for state, properties in (("on", RUNNING), ("off", IDLE), ("on", RUNNING)):
        cooker.properties = properties
        await switch(hass, state, COOKING)
        assert value(hass, COOKING) == state

    commands = [command for command, _ in cooker.sent]
    assert commands == ["set_start", "set_func", "set_start"]


async def test_impossible_delay(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test cooking isn't started if the meal can't be ready within 24 hours."""
    await setup(hass, cooker)
    await set_number(hass, START_DELAY, 1440)
    with pytest.raises(HomeAssistantError, match="24 hours"):
        await press(hass, START)
    assert not cooker.sent


async def test_saved_settings(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the settings are saved except for the start delay."""
    await setup(hass, cooker)
    await select(hass, "congee")
    await set_number(hass, DURATION, 100)
    await set_number(hass, START_DELAY, 60)
    await switch(hass, "off")
    data = await async_mock_restore_state_shutdown_restart(hass)
    stored_state = data.async_get_stored_state(PROGRAM)
    assert stored_state is not None
    extra_data = stored_state.extra_data
    assert extra_data is not None
    assert extra_data.as_dict() == {
        "program": "congee",
        "duration": 100,
        "auto_keep_warm": False,
        "taste": "moderate",
        "power_level": None,
        "target_temperature": None,
    }


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (
            {"program": "congee", "duration": 100, "auto_keep_warm": False},
            ("congee", "100", "0", STATE_OFF),
        ),
        (
            {"program": "congee", "duration": 999, "auto_keep_warm": True},
            ("congee", "90", "0", STATE_ON),
        ),
        (
            {"program": "cake", "duration": 50, "auto_keep_warm": True},
            ("cake", "50", STATE_UNAVAILABLE, STATE_UNAVAILABLE),
        ),
        (
            {"program": "removed", "duration": 100, "auto_keep_warm": False},
            ("fine_rice", STATE_UNAVAILABLE, "0", STATE_ON),
        ),
        ({}, ("fine_rice", STATE_UNAVAILABLE, "0", STATE_ON)),
    ],
)
async def test_restore_settings(
    hass: HomeAssistant,
    cooker: FakeCooker,
    data: dict,
    expected: tuple[str, str, str, str],
) -> None:
    """Test valid settings are restored and can be sent to the cooker."""
    mock_restore_cache_with_extra_data(hass, [(State(PROGRAM, "congee"), data)])
    await setup(hass, cooker)
    assert (
        tuple(
            value(hass, entity_id)
            for entity_id in (PROGRAM, DURATION, START_DELAY, AUTO_KEEP_WARM)
        )
        == expected
    )
    assert not cooker.sent
    await press(hass, START)
    sent_profile(cooker)


# Provided for the normal and press models only
FAVORITES = [
    "cake",
    "yogurt",
    "steaming",
    "warm_up_rice",
    "tasty_rice",
    "extra_quick_rice",
    "stewed_soup",
    "brown_rice",
]


def with_favorite(favorite: str) -> list[str]:
    """Return the properties of an idle cooker with another favorite."""
    return [*IDLE[:10], favorite, IDLE[11]]


@pytest.mark.parametrize("model", CLASSIC_MODELS)
async def test_favorite_options(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the recipes of the other programs can't be replaced."""
    cooker.properties = with_favorite("0103")
    await setup(hass, cooker, model)
    state = hass.states.get(FAVORITE)
    assert state is not None
    programs = COOKERS[model].programs
    assert state.attributes["options"] == [p for p in FAVORITES if p in programs]


@pytest.mark.parametrize(
    ("favorite", "expected"),
    [
        ("0100", "cake"),
        ("0101", "yogurt"),
        ("0102", "warm_up_rice"),
        ("0103", "steaming"),
        ("0104", "tasty_rice"),
        ("064f", "stewed_soup"),
        # Recipe which isn't provided by the integration
        ("0123", "Recipe 291"),
    ],
)
async def test_favorite_state(
    hass: HomeAssistant, cooker: FakeCooker, favorite: str, expected: str
) -> None:
    """Test the favorite of the cooker is shown."""
    cooker.properties = with_favorite(favorite)
    await setup(hass, cooker)
    assert value(hass, FAVORITE) == expected


async def test_unknown_favorite(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test an unknown recipe is offered as long as it's stored at the cooker."""

    def options() -> list[str]:
        state = hass.states.get(FAVORITE)
        assert state is not None
        return state.attributes["options"]

    cooker.properties = with_favorite("0123")
    await setup(hass, cooker)
    programs = COOKERS["chunmi.cooker.normal2"].programs
    favorites = [p for p in FAVORITES if p in programs]
    assert options() == [*favorites, "Recipe 291"]

    # It's stored already
    await select_favorite(hass, "Recipe 291")
    assert not cooker.sent

    cooker.properties = with_favorite("0101")
    await select_favorite(hass, "yogurt")
    assert len(cooker.sent) == 1
    assert options() == favorites


async def select_favorite(hass: HomeAssistant, program: str) -> None:
    """Select a favorite."""
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": FAVORITE, "option": program},
        blocking=True,
    )


@pytest.mark.parametrize(
    ("program", "favorite", "flags"),
    [
        ("cake", "0100", 0x88),
        ("yogurt", "0101", 0x89),
        ("steaming", "0103", 0xE6),
        ("warm_up_rice", "0102", 0xE4),
        ("tasty_rice", "0104", 0xE1),
        ("stewed_soup", "064f", 0xE2),
    ],
)
async def test_select_favorite(
    hass: HomeAssistant, cooker: FakeCooker, program: str, favorite: str, flags: int
) -> None:
    """Test the program is stored as favorite without starting it."""
    cooker.properties = with_favorite("0abc")
    await setup(hass, cooker)
    selected = value(hass, PROGRAM)
    cooker.properties = with_favorite(favorite)
    await select_favorite(hass, program)

    ((command, (profile,)),) = cooker.sent
    assert command == "set_menu"
    data = bytes.fromhex(profile)
    assert crc_hqx(data, 0) == 0
    assert data[:2].hex() == favorite
    assert data[2] == flags
    original = bytes.fromhex(COOKERS["chunmi.cooker.normal2"].programs[program])
    assert data[3:-2] == original[3:-2]

    assert value(hass, FAVORITE) == program
    # Independent of the program of the next cooking process
    assert value(hass, PROGRAM) == selected


async def test_favorite_errors(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test unsupported programs and an unreachable cooker."""
    cooker.properties = with_favorite("0100")
    await setup(hass, cooker)
    with pytest.raises(ServiceValidationError):
        await select_favorite(hass, "fine_rice")
    cooker.disconnect()
    with pytest.raises(HomeAssistantError, match=DEFAULT_NAME):
        await select_favorite(hass, "yogurt")
    assert not cooker.sent


@pytest.mark.parametrize(
    "properties",
    [RUNNING, KEEP_WARM, ["precook", *IDLE[1:]]],
    ids=["running", "autokeepwarm", "precook"],
)
async def test_favorite_of_busy_cooker(
    hass: HomeAssistant, cooker: FakeCooker, properties: list[str]
) -> None:
    """Test the favorite can be changed as soon as the cooker is idle again."""
    cooker.properties = properties
    entry = await setup(hass, cooker)
    assert value(hass, FAVORITE) == STATE_UNAVAILABLE
    await select_favorite(hass, "yogurt")
    assert not cooker.sent

    cooker.properties = IDLE
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert value(hass, FAVORITE) == "cake"
    await select_favorite(hass, "yogurt")
    assert [command for command, _ in cooker.sent] == ["set_menu"]


async def test_no_favorite_of_multi_cooker(
    hass: HomeAssistant, cooker: FakeCooker
) -> None:
    """Test the favorite isn't provided for the eh1."""
    await setup(hass, cooker, MODEL_MULTI)
    assert hass.states.get(FAVORITE) is None


async def test_successive_favorites(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test each change is shown immediately."""
    await setup(hass, cooker)
    for program, favorite in (
        ("yogurt", "0101"),
        ("steaming", "0103"),
        ("cake", "0100"),
    ):
        cooker.properties = with_favorite(favorite)
        await select_favorite(hass, program)
        assert value(hass, FAVORITE) == program
