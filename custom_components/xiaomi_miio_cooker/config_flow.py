"""Config flow of the Xiaomi Miio Cooker integration."""

from collections.abc import Mapping
import logging
import re
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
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
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from miio import DeviceException
from miio.device import DeviceInfo
import probatio as vol

from .const import (
    CONF_MODEL,
    CONF_PROFILE,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    SUBENTRY_TYPE_RECIPE,
    SUPPORTED_MODELS,
)
from .coordinator import is_token_rejected
from .devices import COOKERS
from .devices.chunmi.cooker.interface import Cooker, Feature
from .devices.chunmi.cooker.profile import CookerException, correct_checksum
from .devices.connection import ConnectedDevice

_LOGGER = logging.getLogger(__name__)

ISSUE_URL = "https://github.com/syssi/xiaomi_cooker/issues"
CONF_CORRECT_CHECKSUM = "correct_checksum"
MAX_RECIPE_NAME_LENGTH = 100
TOKEN_PATTERN = re.compile(r"[0-9a-fA-F]{32}")

STEP_REAUTH_DATA_SCHEMA = vol.Schema({vol.Required(CONF_TOKEN): str})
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
        device_info = await hass.async_add_executor_job(
            ConnectedDevice(host, token).info
        )
    except DeviceException as err:
        if is_token_rejected(err):
            return None, {CONF_TOKEN: "invalid_auth"}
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

    # Provided by the discovery
    _suggested_values: dict[str, Any] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return XiaomiCookerOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the flow of the recipes if the model supports them."""
        if Feature.OWN_RECIPES not in COOKERS[config_entry.data[CONF_MODEL]].features:
            return {}
        return {SUBENTRY_TYPE_RECIPE: RecipeSubentryFlow}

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
                # The cooker could be discovered at the same time
                await self.async_set_unique_id(
                    format_mac(device_info.mac_address), raise_on_progress=False
                )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data={**user_input, CONF_MODEL: device_info.model},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA,
                user_input or self._suggested_values,
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Handle a new IP address or a new cooker."""
        entry = await self.async_set_unique_id(format_mac(discovery_info.macaddress))
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: discovery_info.ip},
            # Reloaded by the listener if there is one
            reload_on_update=not (entry and entry.update_listeners),
        )

        # The model is followed by an id: chunmi-cooker-normal2_miio12345678
        model = next(
            (
                model
                for model in SUPPORTED_MODELS
                if discovery_info.hostname.startswith(f"{model.replace('.', '-')}_")
            ),
            None,
        )
        if model is None:
            return self.async_abort(reason="unsupported_model")

        self._suggested_values = {CONF_HOST: discovery_info.ip}
        self.context["title_placeholders"] = {"name": f"{model} ({discovery_info.ip})"}
        return await self.async_step_user()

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
                return self._async_update_entry(entry, user_input)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA,
                user_input or {CONF_HOST: entry.data[CONF_HOST]},
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a token which was rejected by the cooker."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new token."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            device_info, errors = await _async_get_device_info(
                self.hass, entry.data[CONF_HOST], user_input[CONF_TOKEN]
            )
            if device_info:
                await self.async_set_unique_id(format_mac(device_info.mac_address))
                self._abort_if_unique_id_mismatch(reason="different_device")
                return self._async_update_entry(entry, user_input)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    @callback
    def _async_update_entry(
        self, entry: ConfigEntry, data_updates: dict[str, Any]
    ) -> ConfigFlowResult:
        """Store the data and reload the entry."""
        if entry.update_listeners:
            # Reloaded by the listener
            return self.async_update_and_abort(entry, data_updates=data_updates)
        return self.async_update_reload_and_abort(entry, data_updates=data_updates)


class RecipeSubentryFlow(ConfigSubentryFlow):
    """Add or change a recipe of the user."""

    @property
    def _cooker(self) -> type[Cooker]:
        """Return the model of the cooker."""
        return COOKERS[self._get_entry().data[CONF_MODEL]]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a recipe."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name, profile, errors = self._validate(user_input)
            if not errors:
                return self.async_create_entry(title=name, data={CONF_PROFILE: profile})

        return self._async_show_recipe_form("user", user_input or {}, errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change a recipe."""
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            name, profile, errors = self._validate(user_input, subentry.subentry_id)
            if not errors:
                return self.async_update_and_abort(
                    self._get_entry(),
                    subentry,
                    title=name,
                    data={CONF_PROFILE: profile},
                )

        return self._async_show_recipe_form(
            "reconfigure",
            user_input or {CONF_NAME: subentry.title, **subentry.data},
            errors,
        )

    def _async_show_recipe_form(
        self, step_id: str, values: dict[str, Any], errors: dict[str, str]
    ) -> SubentryFlowResult:
        """Ask for the name and the profile."""
        schema: dict[vol.Marker, Any] = {
            vol.Required(CONF_NAME): TextSelector(),
            vol.Required(CONF_PROFILE): TextSelector(
                TextSelectorConfig(multiline=True)
            ),
        }
        # Offered on demand because a wrong checksum may be caused by a mistake
        if "invalid_checksum" in errors.values() or CONF_CORRECT_CHECKSUM in values:
            schema[vol.Required(CONF_CORRECT_CHECKSUM, default=False)] = (
                BooleanSelector()
            )
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), values),
            errors=errors,
        )

    def _validate(
        self, user_input: dict[str, Any], subentry_id: str | None = None
    ) -> tuple[str, str, dict[str, str]]:
        """Return the name, the profile and the errors."""
        errors: dict[str, str] = {}

        name = user_input[CONF_NAME].strip()
        names = {
            subentry.title.casefold()
            for subentry in self._get_entry().subentries.values()
            if subentry.subentry_id != subentry_id
        }
        if not 0 < len(name) <= MAX_RECIPE_NAME_LENGTH:
            errors[CONF_NAME] = "invalid_name"
        elif (
            name.casefold() in names
            or name.casefold().replace(" ", "_") in self._cooker.programs
        ):
            errors[CONF_NAME] = "name_exists"

        entered = "".join(user_input[CONF_PROFILE].split()).lower()
        profile = correct_checksum(entered)
        assert self._cooker.profile_class is not None
        try:
            parsed = self._cooker.profile_class(profile)
        except CookerException:
            errors[CONF_PROFILE] = "invalid_profile"
        else:
            # The duration isn't limited by default if it's zero
            duration = parsed.duration or parsed.min_duration
            if parsed.is_duration_adjustable and not (
                parsed.min_duration <= duration <= parsed.max_duration
            ):
                errors[CONF_PROFILE] = "invalid_duration"
            elif profile != entered and not user_input.get(CONF_CORRECT_CHECKSUM):
                errors[CONF_PROFILE] = "invalid_checksum"

        return name, profile, errors


class XiaomiCookerOptionsFlow(OptionsFlow):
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
