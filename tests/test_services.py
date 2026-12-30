"""Test the services."""

from binascii import crc_hqx
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from miio import Device, DeviceException
import probatio as vol
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.xiaomi_miio_cooker.const import CONF_MODEL, DOMAIN

from .conftest import (
    HOST,
    IDLE,
    MODEL_MULTI,
    RUNNING,
    TOKEN,
    UNIQUE_ID,
    FakeCooker,
)
from .test_controls import value

MODE = "sensor.xiaomi_miio_cooker_mode"


def build_profile(header: str, length: int) -> str:
    """Return a profile consisting of a header, padding and a checksum."""
    data = bytes.fromhex(header).ljust(length - 2, b"\x00")
    return (data + crc_hqx(data, 0).to_bytes(2, "big")).hex()


# Recipe id, flags, duration, maximum, minimum, schedule, auto keep warm
COOKING = build_profile("0103 66 001e 0100 000a 0105", 121)
RICE = build_profile("0001 e1 0100 0000 0042 0080", 121)
CAKE = build_profile("0100 88 0100 0100 0028 0000", 121)
MULTI = build_profile("0201020000 0003 e2 011e 0400 0028 0080", 176)


@pytest.fixture
async def setup_cooker(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> FakeCooker:
    """Set up a cooker."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return cooker


async def start(hass: HomeAssistant, **data: object) -> None:
    """Call the start service."""
    await hass.services.async_call(DOMAIN, "start", data, blocking=True)


def sent_profile(cooker: FakeCooker) -> bytes:
    """Return the last profile sent to the cooker after checking its checksum."""
    command, (profile,) = cooker.sent[-1]
    assert command == "set_start"
    # The pre_cooker expects the name of the recipe in front of the profile
    data = bytes.fromhex(profile.rpartition(",")[2])
    assert crc_hqx(data, 0) == 0
    return data


async def test_start_and_stop(hass: HomeAssistant, setup_cooker: FakeCooker) -> None:
    """Test an unmodified profile and stop."""
    await start(hass, profile=RICE)
    await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)
    assert setup_cooker.sent == [("set_start", [RICE]), ("set_func", ["end02"])]


async def test_state_is_refreshed(
    hass: HomeAssistant, setup_cooker: FakeCooker
) -> None:
    """Test the new state is shown immediately."""
    setup_cooker.properties = RUNNING
    await start(hass, profile=RICE)
    assert value(hass, MODE) == "running"

    setup_cooker.properties = IDLE
    await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)
    assert value(hass, MODE) == "waiting"


async def test_checksum_is_corrected(
    hass: HomeAssistant, setup_cooker: FakeCooker, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a wrong checksum is corrected."""
    await start(hass, profile=RICE[:-4] + "0000")
    assert sent_profile(setup_cooker).hex() == RICE
    assert "checksum of the cooking profile is invalid" in caplog.text


@pytest.mark.freeze_time("2026-12-26 11:15:30+00:00")
@pytest.mark.parametrize(
    ("profile", "options", "expected"),
    [
        pytest.param(COOKING, {"duration": 45}, "002d 0100 000a 0105", id="duration"),
        pytest.param(RICE, {"schedule": 120}, "0100 0000 0042 8f8f", id="schedule"),
        pytest.param(RICE, {"schedule": 720}, "0100 0000 0042 818f", id="midnight"),
        pytest.param(RICE, {"schedule": 0}, "0100 0000 0042 0080", id="no-schedule"),
        pytest.param(
            RICE, {"auto_keep_warm": False}, "0100 0000 0042 0000", id="no-keep-warm"
        ),
        pytest.param(
            COOKING,
            {"duration": 10, "schedule": 5, "auto_keep_warm": True},
            "000a 0100 000a 8c9e",
            id="all",
        ),
    ],
)
async def test_options(
    hass: HomeAssistant,
    setup_cooker: FakeCooker,
    profile: str,
    options: dict,
    expected: str,
) -> None:
    """Test the options modify the header of the profile only."""
    await start(hass, profile=profile, **options)
    data = sent_profile(setup_cooker)
    original = bytes.fromhex(profile)
    assert data[3:11] == bytes.fromhex(expected)
    assert data[:3] == original[:3]
    assert data[11:-2] == original[11:-2]


@pytest.mark.parametrize(
    ("profile", "options", "key"),
    [
        pytest.param(RICE, {"duration": 50}, "invalid_option", id="fixed-duration"),
        pytest.param(COOKING, {"duration": 61}, "invalid_option", id="too-long"),
        pytest.param(COOKING, {"duration": 9}, "invalid_option", id="too-short"),
        pytest.param(
            CAKE, {"schedule": 60}, "invalid_option", id="no-schedule-support"
        ),
        pytest.param(
            CAKE, {"auto_keep_warm": True}, "invalid_option", id="no-keep-warm-support"
        ),
        pytest.param(
            RICE, {"schedule": 1380}, "invalid_option", id="more-than-24-hours"
        ),
        pytest.param("xyz", {"duration": 50}, "invalid_profile", id="no-hex-string"),
        pytest.param("0001", {}, "invalid_profile", id="wrong-length"),
        pytest.param(
            "0001", {"duration": 50}, "invalid_profile", id="wrong-length-with-option"
        ),
    ],
)
async def test_rejected(
    hass: HomeAssistant,
    setup_cooker: FakeCooker,
    profile: str,
    options: dict,
    key: str,
) -> None:
    """Test nothing is sent if the profile doesn't support an option."""
    with pytest.raises(ServiceValidationError) as error:
        await start(hass, profile=profile, **options)
    assert error.value.translation_key == key
    assert not setup_cooker.sent


@pytest.mark.parametrize(
    "options", [{"schedule": 1441}, {"schedule": -1}, {"duration": -1}]
)
async def test_schema(
    hass: HomeAssistant, setup_cooker: FakeCooker, options: dict
) -> None:
    """Test invalid values are rejected."""
    with pytest.raises(vol.Invalid):
        await start(hass, profile=RICE, **options)
    assert not setup_cooker.sent


async def test_multi_cooker(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the services of the chunmi.cooker.eh1."""
    cooker.model = MODEL_MULTI
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=UNIQUE_ID,
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_MODEL: MODEL_MULTI},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await start(hass, profile=MULTI, duration=100, schedule=90, auto_keep_warm=False)
    # The meal is ready after 190 minutes
    assert sent_profile(cooker)[8:16] == bytes.fromhex("0128 0400 0028 830a")

    await start(hass, profile=MULTI, duration=100, schedule=1339)
    assert sent_profile(cooker)[14:16] == bytes.fromhex("97bb")

    await start(hass, profile=MULTI, duration=100, schedule=0)
    assert sent_profile(cooker)[14:16] == bytes.fromhex("0080")

    cooker.sent.clear()
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=MULTI, duration=100, schedule=1340)

    with pytest.raises(ServiceValidationError):
        await start(hass, profile=MULTI[:-4] + "0000")

    await hass.services.async_call(DOMAIN, "stop", {}, blocking=True)
    assert cooker.sent == [("cancel_cooking", [])]


async def test_not_loaded(hass: HomeAssistant) -> None:
    """Test the services without a cooker."""
    assert await async_setup_component(hass, DOMAIN, {})
    with pytest.raises(ServiceValidationError):
        await start(hass, profile=RICE)


SECOND_HOST = "192.168.1.16"
SECOND_MAC = "11:22:33:44:55:66"


@pytest.fixture
async def two_cookers(
    hass: HomeAssistant, setup_cooker: FakeCooker
) -> list[tuple[str, str]]:
    """Set up a second cooker and return the host and command of sent commands."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=SECOND_MAC,
        data={
            CONF_HOST: SECOND_HOST,
            CONF_TOKEN: "f" * 32,
            CONF_MODEL: "chunmi.cooker.normal2",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    sent = []

    def send(self: Device, command: str, parameters: object = None) -> list[str]:
        if command == "get_prop":
            return setup_cooker.send(command, parameters)
        sent.append((self.ip, command))
        return ["ok"]

    with patch.object(Device, "send", send):
        yield sent


def device_id(hass: HomeAssistant, mac: str) -> str:
    """Return the device id of a cooker."""
    entry = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, mac)
    assert entry is not None
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mac), entry.entry_id
    )
    assert device is not None
    return device.id


async def call(hass: HomeAssistant, service: str, **data: object) -> None:
    """Call a service with its required fields."""
    if service == "start":
        data["profile"] = RICE
    await hass.services.async_call(DOMAIN, service, data, blocking=True)


@pytest.mark.parametrize(
    ("service", "command"), [("start", "set_start"), ("stop", "set_func")]
)
async def test_device(
    hass: HomeAssistant,
    two_cookers: list[tuple[str, str]],
    service: str,
    command: str,
) -> None:
    """Test only the selected cookers are controlled, each of them once."""
    first = device_id(hass, UNIQUE_ID)
    second = device_id(hass, SECOND_MAC)

    for selected, hosts in (
        (first, [HOST]),
        (second, [SECOND_HOST]),
        ([second], [SECOND_HOST]),
        ([first, second, first], [HOST, SECOND_HOST]),
    ):
        two_cookers.clear()
        await call(hass, service, device_id=selected)
        assert sorted(two_cookers) == [(host, command) for host in hosts]


async def test_without_device(
    hass: HomeAssistant, two_cookers: list[tuple[str, str]]
) -> None:
    """Test start requires a device but stop affects all cookers."""
    with pytest.raises(ServiceValidationError):
        await call(hass, "start")
    assert not two_cookers

    await call(hass, "stop")
    assert sorted(two_cookers) == [(HOST, "set_func"), (SECOND_HOST, "set_func")]


@pytest.mark.parametrize("service", ["start", "stop"])
async def test_invalid_device(
    hass: HomeAssistant, two_cookers: list[tuple[str, str]], service: str
) -> None:
    """Test no cooker is controlled if one of the devices is invalid."""
    first = device_id(hass, UNIQUE_ID)
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    foreign = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("other", "1")}
    )

    for invalid in ("unknown", foreign.id):
        with pytest.raises(ServiceValidationError):
            await call(hass, service, device_id=[first, invalid])

    # An empty selection must not affect all cookers
    with pytest.raises(vol.Invalid):
        await call(hass, service, device_id=[])
    assert not two_cookers


async def test_unloaded_device(
    hass: HomeAssistant,
    two_cookers: list[tuple[str, str]],
    config_entry: MockConfigEntry,
) -> None:
    """Test the other cooker isn't controlled if the selected one is unloaded."""
    first = device_id(hass, UNIQUE_ID)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await call(hass, "stop", device_id=first)
    assert not two_cookers


@pytest.mark.parametrize("service", ["start", "stop"])
@pytest.mark.parametrize("offline", [{HOST}, {SECOND_HOST}, {HOST, SECOND_HOST}])
async def test_unreachable_cooker(
    hass: HomeAssistant,
    cooker: FakeCooker,
    two_cookers: list[tuple[str, str]],
    service: str,
    offline: set[str],
) -> None:
    """Test the other cookers are controlled and the failed ones are reported."""
    reached = []

    def send(self: Device, command: str, parameters: object = None) -> list[str]:
        if self.ip in offline:
            raise DeviceException("No response from the device")
        if command == "get_prop":
            return cooker.send(command, parameters)
        reached.append(self.ip)
        return ["ok"]

    devices = [device_id(hass, UNIQUE_ID), device_id(hass, SECOND_MAC)]
    with (
        patch.object(Device, "send", send),
        pytest.raises(HomeAssistantError) as error,
    ):
        await call(hass, service, device_id=devices)

    assert set(reached) == {HOST, SECOND_HOST} - offline
    placeholders = error.value.translation_placeholders
    assert error.value.translation_key == "command_failed"
    assert placeholders is not None
    for host in (HOST, SECOND_HOST):
        assert (host in placeholders["errors"]) is (host in offline)
