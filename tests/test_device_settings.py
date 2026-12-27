"""Test the settings which are stored at the cooker."""

import asyncio
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.const import SUPPORTED_MODELS
from custom_components.xiaomi_miio_cooker.cooker_multi import MODEL_MULTI

from .conftest import IDLE, FakeCooker
from .test_controls import setup, value

DISPLAY_TIMEOUT = "number.xiaomi_miio_cooker_display_timeout"
LID_OPEN_TIMEOUT = "number.xiaomi_miio_cooker_lid_open_timeout"
LID_WARNING_TIME = "number.xiaomi_miio_cooker_lid_warning_time"
DISPLAY_ALWAYS_ON = "switch.xiaomi_miio_cooker_display_always_on"
DELAYED_LID_WARNING = "switch.xiaomi_miio_cooker_delayed_lid_warning"
ENTITIES = [
    DISPLAY_TIMEOUT,
    LID_OPEN_TIMEOUT,
    LID_WARNING_TIME,
    DISPLAY_ALWAYS_ON,
    DELAYED_LID_WARNING,
]


class SettingsCooker(FakeCooker):
    """Store the device settings like a real cooker."""

    def send(self, command: str, parameters: Any = None) -> Any:
        """Return the response of a command."""
        response = super().send(command, parameters)
        if command == "set_interaction":
            (parameter,) = parameters
            flags, *times = (int(number, 16) for number in parameter.split(","))
            reported = bytes.fromhex(self.properties[7])
            first = reported[0] & ~0x1A
            first |= (flags & 1) << 1 | (flags & 2) << 2 | (flags & 4) << 2
            self.properties = with_settings(
                bytes([first, *reported[1:]]).hex(), bytes(times).hex()
            )
        return response


@pytest.fixture
def cooker(monkeypatch: pytest.MonkeyPatch) -> SettingsCooker:
    """Replace the communication with the device."""
    fake = SettingsCooker()
    monkeypatch.setattr(
        "miio.Device.send",
        lambda self, command, parameters=None, *args, **kwargs: fake.send(
            command, parameters
        ),
    )
    return fake


def with_settings(setting: str, delay: str) -> list[str]:
    """Return the properties of an idle cooker with these device settings."""
    return [*IDLE[:7], setting, delay, *IDLE[9:]]


async def change(hass: HomeAssistant, entity_id: str, setting: str | int) -> None:
    """Change a number or a switch."""
    if isinstance(setting, int):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": setting},
            blocking=True,
        )
    else:
        await hass.services.async_call(
            "switch", f"turn_{setting}", {"entity_id": entity_id}, blocking=True
        )


@pytest.mark.parametrize(
    ("setting", "delay", "states"),
    [
        ("0204", "050415", ["5", "4", "21", STATE_ON, STATE_OFF]),
        ("1407", "0a0a78", ["10", "10", "120", STATE_OFF, STATE_ON]),
    ],
)
async def test_states(
    hass: HomeAssistant,
    cooker: SettingsCooker,
    setting: str,
    delay: str,
    states: list[str],
) -> None:
    """Test the reported settings are decoded."""
    cooker.properties = with_settings(setting, delay)
    await setup(hass, cooker)
    assert [value(hass, entity_id) for entity_id in ENTITIES] == states


@pytest.mark.parametrize(
    ("entity_id", "setting", "parameter", "reported"),
    [
        (DISPLAY_TIMEOUT, 10, "3,a,4,15", ("0e05", "0a0415")),
        (LID_OPEN_TIMEOUT, 2, "3,5,2,15", ("0e05", "050215")),
        (LID_WARNING_TIME, 120, "3,5,4,78", ("0e05", "050478")),
        (DISPLAY_ALWAYS_ON, STATE_OFF, "2,5,4,15", ("0c05", "050415")),
        (DELAYED_LID_WARNING, STATE_ON, "7,5,4,15", ("1e05", "050415")),
    ],
)
async def test_change(
    hass: HomeAssistant,
    cooker: SettingsCooker,
    entity_id: str,
    setting: str | int,
    parameter: str,
    reported: tuple[str, str],
) -> None:
    """Test a single setting is changed and the others are kept."""
    cooker.properties = with_settings("0e05", "050415")
    await setup(hass, cooker)
    await change(hass, entity_id, setting)
    assert cooker.sent == [("set_interaction", [parameter])]
    assert (cooker.properties[7], cooker.properties[8]) == reported
    assert value(hass, entity_id) == str(setting)


async def test_keep_changes_made_at_another_place(
    hass: HomeAssistant, cooker: SettingsCooker
) -> None:
    """Test the current settings are used instead of the last known ones."""
    await setup(hass, cooker)
    cooker.properties = with_settings("1204", "080415")
    await change(hass, LID_OPEN_TIMEOUT, 6)
    assert cooker.sent == [("set_interaction", ["5,8,6,15"])]
    assert value(hass, DISPLAY_TIMEOUT) == "8"
    assert value(hass, DELAYED_LID_WARNING) == STATE_ON


async def test_simultaneous_changes(
    hass: HomeAssistant, cooker: SettingsCooker
) -> None:
    """Test no change is lost."""
    await setup(hass, cooker)
    await asyncio.gather(
        change(hass, DISPLAY_TIMEOUT, 7),
        change(hass, LID_OPEN_TIMEOUT, 8),
        change(hass, LID_WARNING_TIME, 30),
        change(hass, DISPLAY_ALWAYS_ON, STATE_OFF),
        change(hass, DELAYED_LID_WARNING, STATE_ON),
    )
    await hass.async_block_till_done()
    assert cooker.properties[7:9] == ["1004", "07081e"]
    assert [value(hass, entity_id) for entity_id in ENTITIES] == [
        "7",
        "8",
        "30",
        STATE_OFF,
        STATE_ON,
    ]


@pytest.mark.parametrize(
    ("entity_id", "limits"),
    [
        (DISPLAY_TIMEOUT, (4, 11)),
        (LID_OPEN_TIMEOUT, (1, 11)),
        (LID_WARNING_TIME, (14, 121)),
    ],
)
async def test_out_of_range(
    hass: HomeAssistant,
    cooker: SettingsCooker,
    entity_id: str,
    limits: tuple[int, int],
) -> None:
    """Test unsupported values aren't sent."""
    await setup(hass, cooker)
    for setting in limits:
        with pytest.raises(ServiceValidationError):
            await change(hass, entity_id, setting)
    assert not cooker.sent


@pytest.mark.parametrize(
    ("setting", "delay"), [("", "050415"), ("0204", "0504"), ("0204", "null")]
)
async def test_unknown_format(
    hass: HomeAssistant, cooker: SettingsCooker, setting: str, delay: str
) -> None:
    """Test nothing is written if the current settings are unknown."""
    entry = await setup(hass, cooker)
    cooker.properties = with_settings(setting, delay)
    with pytest.raises(HomeAssistantError, match="Unable to decode"):
        await change(hass, DISPLAY_TIMEOUT, 6)
    assert not cooker.sent

    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    for entity_id in ENTITIES:
        assert value(hass, entity_id) == STATE_UNAVAILABLE


async def test_unreachable(hass: HomeAssistant, cooker: SettingsCooker) -> None:
    """Test the error of an unreachable cooker."""
    await setup(hass, cooker)
    cooker.disconnect()
    with pytest.raises(HomeAssistantError, match="Kitchen"):
        await change(hass, DISPLAY_ALWAYS_ON, STATE_OFF)


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_models(hass: HomeAssistant, cooker: SettingsCooker, model: str) -> None:
    """Test the settings are provided for all models except the eh1."""
    await setup(hass, cooker, model)
    for entity_id in ENTITIES:
        assert (hass.states.get(entity_id) is None) == (model == MODEL_MULTI)
