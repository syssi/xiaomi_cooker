"""Test the chunmi.ihcooker.exp1."""

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.xiaomi_miio_cooker.devices.chunmi.ihcooker.exp1 import Exp1

from .conftest import INDUCTION_SHUTDOWN, MODEL_INDUCTION, FakeCooker
from .test_controls import STOP, press, setup, value
from .test_services import RICE, start

# Response of the same device after another recipe was selected
SHUTDOWN_10_MINUTES = [
    *INDUCTION_SHUTDOWN[:3], "000a000000000000", "000d1404",
    "000000010000000200000003000000040000000500000dcd0000000000000000", "01",
    "0000e20a001a131300",
]  # fmt: skip
# The recipe is called Rice
RUNNING = [
    "running", "0852696365" + 24 * "00" + "0000001e", "033c14083c",
    "000f000400000000", "000d1404",
    "0000000100000002000000030000000400000005000000180000001a0000001e", "01",
    "0306eb0a001d3c3c00",
]  # fmt: skip


def with_state(func: str, times: str, action: str = "033c14083c") -> list[str]:
    """Return a response with another state."""
    return [func, RUNNING[1], action, times, *RUNNING[4:]]


@pytest.mark.parametrize(
    ("properties", "expected", "is_idle"),
    [
        (INDUCTION_SHUTDOWN, ("Shutdown", "Recipe 0", "19", STATE_UNKNOWN, "60"), True),
        (
            SHUTDOWN_10_MINUTES,
            ("Shutdown", "Recipe 0", "19", STATE_UNKNOWN, "10"),
            True,
        ),
        (RUNNING, ("Running", "Recipe 30", "60", "4", "15"), False),
        (
            with_state("waiting", "000f000100000000", "012b000000"),
            ("Waiting", "Recipe 30", "43", STATE_UNKNOWN, "15"),
            True,
        ),
        (
            with_state("finish", "010f000000000000"),
            ("Finish", "Recipe 30", "60", STATE_UNKNOWN, "75"),
            True,
        ),
        (
            with_state("timing", "010f010a02050000"),
            ("Timing", "Recipe 30", "60", "125", "75"),
            False,
        ),
        (
            with_state("pause", "010f010a02050009"),
            ("Pause", "Recipe 30", "60", "70", "75"),
            False,
        ),
        (
            with_state("pause_time", "010f010a02050009"),
            ("PauseTime", "Recipe 30", "60", "125", "75"),
            False,
        ),
        # The error code replaces the temperature
        (
            with_state("error", "010f010a00000000", "3"),
            ("Error", "Recipe 30", STATE_UNKNOWN, "70", "75"),
            False,
        ),
        (
            with_state("set03", "010f010a00000000"),
            ("set03", "Recipe 30", "60", "70", "75"),
            False,
        ),
    ],
)
async def test_state(
    hass: HomeAssistant,
    cooker: FakeCooker,
    properties: list[str],
    expected: tuple[str, ...],
    is_idle: bool,
) -> None:
    """Test the state in all modes. The temperature history isn't requested."""
    cooker.induction_properties = properties
    entry = await setup(hass, cooker, MODEL_INDUCTION)
    assert (
        tuple(
            value(hass, f"sensor.xiaomi_miio_cooker_{key}")
            for key in ("mode", "program", "temperature", "remaining", "duration")
        )
        == expected
    )
    assert value(hass, "sensor.xiaomi_miio_cooker_favorite_id") == STATE_UNKNOWN
    status = entry.runtime_data.data.status
    assert status.is_idle == is_idle
    assert status.device_settings is None
    assert "get_temp_history" not in [command for command, _ in cooker.requests]


async def test_stop_only(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the cooker can be stopped but not started."""
    cooker.induction_properties = RUNNING
    await setup(hass, cooker, MODEL_INDUCTION)
    assert [
        entity_id
        for entity_id in hass.states.async_entity_ids()
        if not entity_id.startswith("sensor.")
    ] == [STOP]

    assert not Exp1.programs
    with pytest.raises(ServiceValidationError, match="aren't supported"):
        await start(hass, profile=RICE)
    assert not cooker.sent

    await press(hass, STOP)
    assert cooker.sent == [("set_func", ["end02"])]
