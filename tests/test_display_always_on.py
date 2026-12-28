"""Test the display setting of the models which provide no other settings."""

from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from miio import DeviceError
import pytest

from custom_components.xiaomi_miio_cooker.const import SUPPORTED_MODELS
from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface import (
    Feature,
)

from .conftest import (
    MODEL_EH402,
    MODEL_K1PRO1,
    MODEL_MULTI,
    MODEL_NORMALCD1,
    MODEL_NORMALCD2,
    MODEL_PRE,
    NORMALCD1_IDLE,
    FakeCooker,
)
from .test_controls import setup, value
from .test_device_settings import DELAYED_LID_WARNING, DISPLAY_ALWAYS_ON, change

# The setting is a flag of a single byte
FLAG_MODELS = {MODEL_MULTI: 0x01, MODEL_EH402: 0x01, MODEL_PRE: 0x02}
C_LED = 13


def get_flags(cooker: FakeCooker, model: str) -> dict[str, Any]:
    """Return the properties of the model."""
    return cooker.pre_properties if model == MODEL_PRE else cooker.multi_properties


@pytest.mark.parametrize("model", SUPPORTED_MODELS)
async def test_availability(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the switch is provided if the model supports it."""
    await setup(hass, cooker, model)
    features = COOKERS[model].features
    is_provided = hass.states.get(DISPLAY_ALWAYS_ON) is not None
    assert is_provided == (Feature.DISPLAY_ALWAYS_ON in features)
    is_provided = hass.states.get(DELAYED_LID_WARNING) is not None
    assert is_provided == (Feature.DEVICE_SETTINGS in features)


@pytest.mark.parametrize(
    ("setting", "state", "changed", "parameter"),
    [
        # The other flags are retained
        ("other", STATE_OFF, STATE_ON, "all"),
        ("all", STATE_ON, STATE_OFF, "other"),
        ("none", STATE_OFF, STATE_ON, "flag"),
        ("flag", STATE_ON, STATE_OFF, "none"),
    ],
)
@pytest.mark.parametrize("model", FLAG_MODELS)
async def test_flag(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    setting: str,
    state: str,
    changed: str,
    parameter: str,
) -> None:
    """Test a single flag is read and changed."""
    flag = FLAG_MODELS[model]
    values = {"none": 0, "flag": flag, "other": 0x17 & ~flag, "all": 0x17}
    properties = get_flags(cooker, model)
    properties["setting"] = values[setting]
    await setup(hass, cooker, model)
    assert value(hass, DISPLAY_ALWAYS_ON) == state

    await change(hass, DISPLAY_ALWAYS_ON, changed)
    assert cooker.sent == [("set_info", [f"{values[parameter]:02x}"])]

    # The state is reported by the cooker
    assert value(hass, DISPLAY_ALWAYS_ON) == state
    properties["setting"] = values[parameter]
    await change(hass, DISPLAY_ALWAYS_ON, changed)
    assert value(hass, DISPLAY_ALWAYS_ON) == changed


@pytest.mark.parametrize("model", FLAG_MODELS)
async def test_flag_while_cooking(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test the command isn't sent because it would be ignored."""
    await setup(hass, cooker, model)
    get_flags(cooker, model)["status"] = 2
    with pytest.raises(HomeAssistantError, match="must be idle"):
        await change(hass, DISPLAY_ALWAYS_ON, STATE_ON)
    assert not cooker.sent


@pytest.mark.parametrize("model", FLAG_MODELS)
async def test_missing_flag(
    hass: HomeAssistant, cooker: FakeCooker, model: str
) -> None:
    """Test nothing is written if the current settings are unknown."""
    entry = await setup(hass, cooker, model)
    get_flags(cooker, model)["setting"] = None
    with pytest.raises(HomeAssistantError, match="doesn't report"):
        await change(hass, DISPLAY_ALWAYS_ON, STATE_ON)
    assert not cooker.sent

    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert value(hass, DISPLAY_ALWAYS_ON) == STATE_UNAVAILABLE
    assert value(hass, "sensor.xiaomi_miio_cooker_temperature") != STATE_UNAVAILABLE


@pytest.mark.parametrize("model", [MODEL_NORMALCD1, MODEL_NORMALCD2])
@pytest.mark.parametrize(
    ("c_led", "state", "changed", "parameter"),
    [(0, STATE_OFF, STATE_ON, "01"), (1, STATE_ON, STATE_OFF, "00")],
)
async def test_normalcd(
    hass: HomeAssistant,
    cooker: FakeCooker,
    model: str,
    c_led: int,
    state: str,
    changed: str,
    parameter: str,
) -> None:
    """Test the only setting is read and changed."""
    properties = [*NORMALCD1_IDLE[:C_LED], c_led, *NORMALCD1_IDLE[C_LED + 1 :]]
    cooker.normalcd1_properties = cooker.normalcd2_properties = properties
    await setup(hass, cooker, model)
    assert value(hass, DISPLAY_ALWAYS_ON) == state
    await change(hass, DISPLAY_ALWAYS_ON, changed)
    assert cooker.sent == [("set_interaction", [parameter])]


@pytest.mark.parametrize(
    ("backlit", "state", "changed", "parameters"),
    [
        (0, STATE_OFF, STATE_ON, [1, 1, 0, 1, 6]),
        (1, STATE_ON, STATE_OFF, [0, 1, 0, 1, 6]),
    ],
)
async def test_k1pro1(
    hass: HomeAssistant,
    cooker: FakeCooker,
    backlit: int,
    state: str,
    changed: str,
    parameters: list[int],
) -> None:
    """Test the other settings are retained."""
    cooker.k1pro1_settings["en_backlit"] = backlit
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, DISPLAY_ALWAYS_ON) == state
    await change(hass, DISPLAY_ALWAYS_ON, changed)
    assert cooker.sent == [("set_interaction", parameters)]


@pytest.mark.parametrize(
    ("name", "invalid"), [("en_coverbell", 2), ("t_covercancel", 1)]
)
async def test_k1pro1_unexpected_settings(
    hass: HomeAssistant, cooker: FakeCooker, name: str, invalid: int
) -> None:
    """Test nothing is written if the other settings can't be retained."""
    cooker.k1pro1_settings[name] = invalid
    await setup(hass, cooker, MODEL_K1PRO1)
    with pytest.raises(HomeAssistantError, match="Unexpected settings"):
        await change(hass, DISPLAY_ALWAYS_ON, STATE_ON)
    assert not cooker.sent


async def test_k1pro1_unsupported(
    hass: HomeAssistant, cooker: FakeCooker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test the other entities stay available if the command isn't known."""
    send = cooker.send

    def reject(command: str, parameters: Any = None) -> Any:
        if command == "get_interaction":
            raise DeviceError({"code": -9999, "message": "user ack timeout"})
        return send(command, parameters)

    monkeypatch.setattr(cooker, "send", reject)
    await setup(hass, cooker, MODEL_K1PRO1)
    assert value(hass, DISPLAY_ALWAYS_ON) == STATE_UNAVAILABLE
    assert value(hass, "sensor.xiaomi_miio_cooker_temperature") == "29"
