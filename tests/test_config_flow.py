"""Test the config flow."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import (
    SOURCE_DHCP,
    SOURCE_IMPORT,
    SOURCE_REAUTH,
    SOURCE_USER,
    ConfigEntryState,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from miio import DeviceException
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.xiaomi_miio_cooker.const import (
    CONF_FIRMWARE_VERSION,
    CONF_MCU_FIRMWARE_VERSION,
    CONF_MODEL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

from .conftest import HOST, MAC, MODEL_NORMAL2, TOKEN, UNIQUE_ID, FakeCooker

USER_INPUT = {CONF_HOST: HOST, CONF_TOKEN: TOKEN}
OTHER_MODEL = "chunmi.cooker.mini1"
ERRORS = [
    ({"error": DeviceException("offline")}, "cannot_connect"),
    ({"error": RuntimeError("bug")}, "unknown"),
    ({"mac": None}, "cannot_connect"),
]


async def test_user(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the setup by the user."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert not result["errors"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == DEFAULT_NAME
    assert result["data"] == {**USER_INPUT, CONF_MODEL: MODEL_NORMAL2}
    assert result["result"].unique_id == UNIQUE_ID


async def test_no_warning_about_the_model(
    hass: HomeAssistant, cooker: FakeCooker, caplog: pytest.LogCaptureFixture
) -> None:
    """The library must not report a supported cooker as unsupported."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "unsupported model" not in caplog.text


@pytest.mark.parametrize(
    ("state", "error"), [*ERRORS, ({"model": OTHER_MODEL}, "unsupported_model")]
)
async def test_user_error_and_recovery(
    hass: HomeAssistant, cooker: FakeCooker, state: dict, error: str
) -> None:
    """Test the user can recover from an error."""
    good = {key: getattr(cooker, key) for key in state}
    for key, value in state.items():
        setattr(cooker, key, value)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    if error == "unsupported_model":
        assert result["description_placeholders"]["model"] == OTHER_MODEL

    for key, value in good.items():
        setattr(cooker, key, value)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("token", ["0123", "z" * 32, TOKEN + "\n"])
async def test_user_invalid_token(
    hass: HomeAssistant, cooker: FakeCooker, token: str
) -> None:
    """Test an invalid token is rejected and can be corrected."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={CONF_HOST: HOST, CONF_TOKEN: token},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TOKEN: "invalid_token"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_already_configured(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test a cooker can't be added twice even if its address changed."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={**USER_INPUT, CONF_HOST: "192.168.1.99"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("source", [SOURCE_USER, SOURCE_IMPORT])
async def test_second_cooker(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    source: str,
) -> None:
    """Test multiple cookers can be added."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    cooker.mac = "11:22:33:44:55:66"
    data = {CONF_HOST: "192.168.1.16", CONF_TOKEN: "f" * 32}
    if source == SOURCE_IMPORT:
        data[CONF_NAME] = "Rice"
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": source}, data=data
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "11:22:33:44:55:66"
    assert len(hass.config_entries.async_loaded_entries(DOMAIN)) == 2
    # The first cooker keeps its entity ids
    assert hass.states.get("sensor.xiaomi_miio_cooker_mode") is not None
    assert hass.states.get("sensor.xiaomi_miio_cooker_mode_2") is not None


@pytest.mark.parametrize(
    "changed", [{CONF_HOST: "192.168.1.99"}, {CONF_TOKEN: "f" * 32}]
)
async def test_import_already_configured(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    changed: dict,
) -> None:
    """Test an imported cooker is recognized without connecting to it."""
    cooker.disconnect()
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={**USER_INPUT, CONF_NAME: "Rice", **changed},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_import(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the import of the YAML configuration."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={**USER_INPUT, CONF_NAME: "Rice"},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Rice"
    assert result["data"] == {**USER_INPUT, CONF_MODEL: MODEL_NORMAL2}
    assert result["options"] == {}
    assert result["result"].unique_id == UNIQUE_ID


async def test_import_model_override(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test the configured model is preferred over the detected one."""
    cooker.model = OTHER_MODEL
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={**USER_INPUT, CONF_NAME: "Rice", CONF_MODEL: MODEL_NORMAL2},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_MODEL] == MODEL_NORMAL2


@pytest.mark.parametrize(
    ("state", "reason"), [*ERRORS, ({"model": OTHER_MODEL}, "unsupported_model")]
)
async def test_import_error(
    hass: HomeAssistant, cooker: FakeCooker, state: dict, reason: str
) -> None:
    """Test the import is aborted on errors."""
    for key, value in state.items():
        setattr(cooker, key, value)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={**USER_INPUT, CONF_NAME: "Rice"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


async def test_rejected_token(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a rejected token is reported at its field."""
    cooker.reject_token()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TOKEN: "invalid_auth"}


@pytest.mark.parametrize("is_loaded", [False, True])
async def test_reauth(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    is_loaded: bool,
) -> None:
    """Test a new token is requested if the current one is rejected."""
    if not is_loaded:
        cooker.reject_token()
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    if is_loaded:
        assert not hass.config_entries.flow.async_progress()
        cooker.reject_token()
        freezer.tick(DEFAULT_SCAN_INTERVAL)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    else:
        assert config_entry.state is ConfigEntryState.SETUP_ERROR

    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert flow["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOKEN: "e" * 32}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TOKEN: "invalid_auth"}

    cooker.error = None
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOKEN: "f" * 32}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_TOKEN] == "f" * 32
    assert config_entry.data[CONF_HOST] == HOST
    assert config_entry.state is ConfigEntryState.LOADED


async def test_reauth_different_device(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test the token of another cooker isn't accepted."""
    result = await config_entry.start_reauth_flow(hass)
    cooker.mac = "11:22:33:44:55:66"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: "f" * 32}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "different_device"
    assert config_entry.data[CONF_TOKEN] == TOKEN


async def test_reconfigure(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test changing the host and the token."""
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    new_data = {CONF_HOST: "192.168.1.16", CONF_TOKEN: "f" * 32}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], new_data)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {
        **new_data,
        CONF_MODEL: MODEL_NORMAL2,
        CONF_FIRMWARE_VERSION: "1.2.8",
        CONF_MCU_FIRMWARE_VERSION: "0026",
    }


@pytest.mark.parametrize(("state", "error"), ERRORS)
async def test_reconfigure_error_and_recovery(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    state: dict,
    error: str,
) -> None:
    """Test the user can recover from an error."""
    for key, value in state.items():
        setattr(cooker, key, value)

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    cooker.error = None
    cooker.mac = MAC
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"


async def test_reconfigure_different_device(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test the entry can't be changed to another cooker."""
    cooker.mac = "11:22:33:44:55:66"
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.168.1.16", CONF_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "different_device"
    assert config_entry.data[CONF_HOST] == HOST


@pytest.mark.parametrize(
    ("interval", "seconds"),
    [
        (timedelta(minutes=2), 120),
        (timedelta(milliseconds=500), 1),
        (timedelta(days=2), 86400),
    ],
)
async def test_import_scan_interval(
    hass: HomeAssistant, cooker: FakeCooker, interval: timedelta, seconds: int
) -> None:
    """Test the interval is imported and limited to the supported range."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_IMPORT},
        data={**USER_INPUT, CONF_NAME: "Rice", CONF_SCAN_INTERVAL: interval},
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {CONF_SCAN_INTERVAL: seconds}


async def test_options(
    hass: HomeAssistant, cooker: FakeCooker, config_entry: MockConfigEntry
) -> None:
    """Test the interval can be changed and is applied immediately."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.runtime_data.update_interval == timedelta(seconds=30)

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    for invalid in (0, 86401):
        with pytest.raises(InvalidData):
            await hass.config_entries.options.async_configure(
                result["flow_id"], {CONF_SCAN_INTERVAL: invalid}
            )

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 10}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SCAN_INTERVAL: 10}
    assert config_entry.runtime_data.update_interval == timedelta(seconds=10)


async def discover(hass: HomeAssistant, host: str, hostname: str) -> dict:
    """Simulate a DHCP request."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(
            ip=host, hostname=hostname, macaddress=UNIQUE_ID.replace(":", "")
        ),
    )
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize("is_reachable", [True, False])
async def test_dhcp_updates_the_host(
    hass: HomeAssistant,
    cooker: FakeCooker,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    is_reachable: bool,
) -> None:
    """Test the new IP address is used immediately whatever the host name is."""
    if not is_reachable:
        cooker.disconnect()
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    cooker.error = None

    result = await discover(hass, "192.168.1.99", "rice")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert config_entry.data[CONF_HOST] == "192.168.1.99"
    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.cooker.ip == "192.168.1.99"
    assert "update listener" not in caplog.text


async def test_dhcp_new_cooker(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a discovered cooker requires the token only."""
    result = await discover(hass, HOST, "chunmi-cooker-normal2_miio12345678")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    (host,) = (key for key in result["data_schema"].schema if key == CONF_HOST)
    assert host.description == {"suggested_value": HOST}
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["title_placeholders"] == {
        "name": f"chunmi.cooker.normal2 ({HOST})"
    }

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == UNIQUE_ID


async def test_user_ignores_discovery(hass: HomeAssistant, cooker: FakeCooker) -> None:
    """Test a discovered cooker can be added by the user, too."""
    await discover(hass, HOST, "chunmi-cooker-normal2_miio12345678")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.parametrize("hostname", ["chunmi-cooker-mini1_miio12345678", "rice", ""])
async def test_dhcp_unsupported_model(
    hass: HomeAssistant, cooker: FakeCooker, hostname: str
) -> None:
    """Test other devices of the manufacturer aren't suggested."""
    result = await discover(hass, HOST, hostname)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unsupported_model"
