"""Config flow of the Xiaomi Miio Cooker integration."""

import logging
import re
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)
from miio import Device, DeviceException
from miio.device import DeviceInfo
import voluptuous as vol

from .const import (
    CONF_MODEL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    SUPPORTED_MODELS,
)

_LOGGER = logging.getLogger(__name__)

ISSUE_URL = "https://github.com/syssi/xiaomi_cooker/issues"
TOKEN_PATTERN = re.compile(r"[0-9a-fA-F]{32}")

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_TOKEN): str,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
            NumberSelector(
                NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=MAX_SCAN_INTERVAL,
                    step=1,
                    unit_of_measurement=UnitOfTime.SECONDS,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Coerce(int),
        ),
    }
)


async def _async_get_device_info(
    hass: HomeAssistant, host: str, token: str
) -> tuple[DeviceInfo | None, dict[str, str]]:
    """Connect to the device and return its information or the errors."""
    if not TOKEN_PATTERN.fullmatch(token):
        return None, {CONF_TOKEN: "invalid_token"}

    try:
        device_info = await hass.async_add_executor_job(Device(host, token).info)
    except DeviceException:
        return None, {"base": "cannot_connect"}
    except Exception:
        _LOGGER.exception("Unexpected exception")
        return None, {"base": "unknown"}

    # The MAC address identifies the device
    if not device_info.mac_address:
        return None, {"base": "cannot_connect"}

    return device_info, {}


class XiaomiCookerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        """Return the options flow."""
        return XiaomiCookerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the setup by the user."""
        errors: dict[str, str] = {}
        placeholders = {"model": "", "issue_url": ISSUE_URL}

        if user_input is not None:
            device_info, errors = await _async_get_device_info(self.hass, **user_input)
            if device_info and device_info.model not in SUPPORTED_MODELS:
                errors["base"] = "unsupported_model"
                placeholders["model"] = str(device_info.model)

            if device_info and not errors:
                await self.async_set_unique_id(format_mac(device_info.mac_address))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data={**user_input, CONF_MODEL: device_info.model},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import the YAML configuration."""
        host = import_data[CONF_HOST]
        token = import_data[CONF_TOKEN]

        # Already imported. The host or the token could be reconfigured since then.
        self._async_abort_entries_match({CONF_HOST: host})
        self._async_abort_entries_match({CONF_TOKEN: token})

        device_info, errors = await _async_get_device_info(self.hass, host, token)
        if device_info is None:
            return self.async_abort(reason=next(iter(errors.values())))

        # The model of the YAML configuration overrides the detected model
        model = import_data.get(CONF_MODEL, device_info.model)
        if model not in SUPPORTED_MODELS:
            return self.async_abort(reason="unsupported_model")

        await self.async_set_unique_id(format_mac(device_info.mac_address))
        self._abort_if_unique_id_configured()

        options = {}
        if CONF_SCAN_INTERVAL in import_data:
            seconds = int(import_data[CONF_SCAN_INTERVAL].total_seconds())
            options[CONF_SCAN_INTERVAL] = min(
                max(seconds, MIN_SCAN_INTERVAL), MAX_SCAN_INTERVAL
            )

        return self.async_create_entry(
            title=import_data[CONF_NAME],
            data={CONF_HOST: host, CONF_TOKEN: token, CONF_MODEL: model},
            options=options,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a changed host or token."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            device_info, errors = await _async_get_device_info(self.hass, **user_input)
            if device_info:
                await self.async_set_unique_id(format_mac(device_info.mac_address))
                self._abort_if_unique_id_mismatch(reason="different_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA,
                user_input or {CONF_HOST: entry.data[CONF_HOST]},
            ),
            errors=errors,
        )


class XiaomiCookerOptionsFlow(OptionsFlowWithReload):
    """Handle the options of a cooker."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
