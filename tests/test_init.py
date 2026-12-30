"""Test the setup of the integration."""

from datetime import timedelta
import logging

from construct import ChecksumError
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from miio import DeviceError, DeviceException
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.xiaomi_miio_cooker import (
    IMPORT_RETRY_INTERVAL,
    ISSUE_IMPORT_FAILED,
)
from custom_components.xiaomi_miio_cooker.const import (
    CONF_FIRMWARE_VERSION,
    CONF_MCU_FIRMWARE_VERSION,
    CONF_MODEL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

from .conftest import HOST, MODEL_NORMALCD1, TOKEN, UNIQUE_ID, FakeCooker
from .test_controls import setup

YAML = {DOMAIN: {CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_NAME: "Rice"}}
DEPRECATED = (HOMEASSISTANT_DOMAIN, f"deprecated_yaml_{DOMAIN}")
FAILED = (DOMAIN, ISSUE_IMPORT_FAILED)
REJECTED = DeviceException("Got checksum error")
REJECTED.__cause__ = ChecksumError()


async def test_setup_and_unload(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Test an entry can be set up and unloaded."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, UNIQUE_ID), config_entry.entry_id
    )
    assert device is not None
    assert device.connections == {(dr.CONNECTION_NETWORK_MAC, UNIQUE_ID)}
    assert device.model == "chunmi.cooker.normal2"
    assert device.sw_version == "1.2.8 (MCU 0026)"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_firmware_versions(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Test the firmware versions are persisted and updated on reload."""

    def assert_versions(firmware: str, mcu: str) -> None:
        assert config_entry.data == {
            **data,
            CONF_FIRMWARE_VERSION: firmware,
            CONF_MCU_FIRMWARE_VERSION: mcu,
        }
        device = device_registry.async_get_device_by_identifier(
            (DOMAIN, UNIQUE_ID), config_entry.entry_id
        )
        assert device is not None
        assert device.sw_version == f"{firmware} (MCU {mcu})"

    data = dict(config_entry.data)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert_versions("1.2.8", "0026")

    cooker.firmware_version = "1.3.9"
    cooker.mcu_firmware_version = "0027"
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert_versions("1.3.9", "0027")

    # The last known version is kept
    cooker.mcu_firmware_version = None
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert_versions("1.3.9", "0027")


async def test_firmware_versions_kept_if_unreachable(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test the persisted versions aren't overwritten if the cooker is unreachable."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    data = dict(config_entry.data)
    assert data[CONF_FIRMWARE_VERSION] == "1.2.8"
    assert data[CONF_MCU_FIRMWARE_VERSION] == "0026"

    cooker.disconnect()
    assert not await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.data == data


async def test_mcu_firmware_version_unknown(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Test a cooker which never reported the version of the microcontroller."""
    cooker.mcu_firmware_version = None
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert CONF_MCU_FIRMWARE_VERSION not in config_entry.data
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, UNIQUE_ID), config_entry.entry_id
    )
    assert device is not None
    assert device.sw_version == "1.2.8"


async def test_setup_retry(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test the setup is retried if the cooker isn't reachable."""
    cooker.disconnect()
    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize(
    ("model", "error", "level", "message"),
    [
        pytest.param(
            "chunmi.cooker.normal2",
            DeviceException("No response from the device"),
            logging.INFO,
            "isn't reachable: No response",
            id="unplugged",
        ),
        pytest.param(
            "chunmi.cooker.normal2",
            DeviceError({"code": -1, "message": "bug"}),
            logging.ERROR,
            "response of the cooker is invalid",
            id="error-response",
        ),
        pytest.param(
            MODEL_NORMALCD1,
            None,
            logging.ERROR,
            "Unexpected number of properties",
            id="incomplete-response",
        ),
    ],
)
async def test_failed_update_is_logged_once(
    hass: HomeAssistant,
    cooker: FakeCooker,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    model: str,
    error: Exception | None,
    level: int,
    message: str,
) -> None:
    """Test an unplugged cooker isn't an error and the recovery is logged."""

    async def update() -> None:
        freezer.tick(DEFAULT_SCAN_INTERVAL)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    def records() -> list[tuple[int, str]]:
        return [
            (record.levelno, record.getMessage())
            for record in caplog.records
            if record.name == "custom_components.xiaomi_miio_cooker.coordinator"
            and record.levelno >= logging.INFO
        ]

    await setup(hass, cooker, model)
    caplog.clear()
    properties = cooker.normalcd1_properties
    cooker.error = error
    cooker.normalcd1_properties = []
    await update()
    await update()
    ((logged_level, logged_message),) = records()
    assert logged_level == level
    assert message in logged_message

    caplog.clear()
    cooker.error = None
    cooker.normalcd1_properties = properties
    await update()
    ((logged_level, logged_message),) = records()
    assert logged_level == logging.INFO
    assert "recovered" in logged_message


async def test_yaml_import(
    hass: HomeAssistant, cooker: FakeCooker, issue_registry: ir.IssueRegistry
) -> None:
    """Test the YAML configuration is imported including all former options."""
    config = {
        DOMAIN: {
            **YAML[DOMAIN],
            CONF_MODEL: "chunmi.cooker.normal2",
            CONF_SCAN_INTERVAL: 45,
        }
    }
    assert await async_setup_component(hass, DOMAIN, config)
    await hass.async_block_till_done()

    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.title == "Rice"
    assert entry.options == {CONF_SCAN_INTERVAL: 45}
    assert entry.runtime_data.update_interval == timedelta(seconds=45)
    assert hass.states.get("sensor.xiaomi_miio_cooker_mode").state == "waiting"
    assert issue_registry.async_get_issue(*DEPRECATED)
    assert not issue_registry.async_get_issue(*FAILED)


async def test_entity_ids_of_yaml_import(
    hass: HomeAssistant, cooker: FakeCooker, entity_registry: er.EntityRegistry
) -> None:
    """Test the sensors keep their ids if the YAML configuration contains a name."""
    assert await async_setup_component(hass, DOMAIN, YAML)
    await hass.async_block_till_done(wait_background_tasks=True)

    for platform, key, entity_id in (
        ("sensor", "mode", "sensor.xiaomi_miio_cooker_mode"),
        ("sensor", "program_phase", "sensor.xiaomi_miio_cooker_stage_name"),
        ("button", "start", "button.rice_start"),
    ):
        unique_id = f"{UNIQUE_ID}_{key}"
        assert entity_registry.async_get_entity_id(platform, DOMAIN, unique_id) == (
            entity_id
        )


async def test_yaml_already_imported(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    issue_registry: ir.IssueRegistry,
) -> None:
    """Test the YAML configuration isn't imported twice."""
    assert await async_setup_component(hass, DOMAIN, YAML)
    await hass.async_block_till_done()

    assert hass.config_entries.async_entries(DOMAIN) == [config_entry]
    assert issue_registry.async_get_issue(*DEPRECATED)
    assert not issue_registry.async_get_issue(*FAILED)


async def test_yaml_import_retry(
    hass: HomeAssistant,
    cooker: FakeCooker,
    issue_registry: ir.IssueRegistry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test the import is retried until the cooker is reachable."""
    cooker.disconnect()
    assert await async_setup_component(hass, DOMAIN, YAML)
    await hass.async_block_till_done()
    assert not hass.config_entries.async_entries(DOMAIN)
    issue = issue_registry.async_get_issue(*FAILED)
    assert issue is not None
    assert issue.translation_key == f"{ISSUE_IMPORT_FAILED}_cannot_connect"

    cooker.error = None
    freezer.tick(timedelta(seconds=IMPORT_RETRY_INTERVAL + 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert not issue_registry.async_get_issue(*FAILED)
    assert issue_registry.async_get_issue(*DEPRECATED)


@pytest.mark.parametrize(
    ("state", "token", "reason"),
    [
        ({"model": "chunmi.cooker.mini1"}, TOKEN, "unsupported_model"),
        ({"error": RuntimeError("bug")}, TOKEN, "unknown"),
        ({}, "z" * 32, "invalid_token"),
        ({"error": REJECTED}, TOKEN, "invalid_auth"),
    ],
)
async def test_yaml_import_failed(
    hass: HomeAssistant,
    cooker: FakeCooker,
    issue_registry: ir.IssueRegistry,
    freezer: FrozenDateTimeFactory,
    state: dict,
    token: str,
    reason: str,
) -> None:
    """Test the user is informed and permanent errors aren't retried."""
    for key, value in state.items():
        setattr(cooker, key, value)
    config = {DOMAIN: {**YAML[DOMAIN], CONF_TOKEN: token}}
    assert await async_setup_component(hass, DOMAIN, config)
    await hass.async_block_till_done()

    issue = issue_registry.async_get_issue(*FAILED)
    assert issue is not None
    assert issue.translation_key == f"{ISSUE_IMPORT_FAILED}_{reason}"

    cooker.error = None
    cooker.model = "chunmi.cooker.normal2"
    freezer.tick(timedelta(seconds=IMPORT_RETRY_INTERVAL + 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not hass.config_entries.async_entries(DOMAIN)
