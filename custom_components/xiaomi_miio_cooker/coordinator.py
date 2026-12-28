"""Data update coordinator of the Xiaomi Miio Cooker integration."""

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
import logging

from construct import ChecksumError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)
from miio import DeviceError, DeviceException
from miio.device import DeviceInfo

from .const import (
    CONF_FIRMWARE_VERSION,
    CONF_MCU_FIRMWARE_VERSION,
    CONF_MODEL,
    CONF_PROFILE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SUBENTRY_TYPE_RECIPE,
)
from .devices import COOKERS
from .devices.chunmi.cooker.interface import CookerStatus
from .devices.chunmi.cooker.profile import CookerException
from .settings import CookingSettings

_LOGGER = logging.getLogger(__name__)

type XiaomiCookerConfigEntry = ConfigEntry[XiaomiCookerCoordinator]


def is_token_rejected(err: DeviceException) -> bool:
    """Return True if the response of the cooker is encrypted by another token."""
    return isinstance(err.__cause__, ChecksumError)


def _update_failed(err: DeviceException) -> UpdateFailed | ConfigEntryAuthFailed:
    """Return the error. An unplugged cooker isn't logged as an error."""
    if is_token_rejected(err):
        return ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="token_rejected"
        )
    if isinstance(err, (CookerException, DeviceError)):
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="invalid_response",
            translation_placeholders={"error": str(err)},
        )
    return UpdateFailedUnreachable(
        translation_domain=DOMAIN,
        translation_key="cooker_unreachable",
        translation_placeholders={"error": str(err)},
    )


@dataclass(frozen=True)
class CookerData:
    """Data of a single update."""

    status: CookerStatus
    # Empty unless the cooker records the temperature
    temperature_history: list[int] = field(default_factory=list)


class XiaomiCookerCoordinator(DataUpdateCoordinator[CookerData]):
    """Fetch the state of a cooker."""

    config_entry: XiaomiCookerConfigEntry
    device_info: DeviceInfo

    def __init__(self, hass: HomeAssistant, entry: XiaomiCookerConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.model: str = entry.data[CONF_MODEL]
        self.cooker = COOKERS[self.model](entry.data[CONF_HOST], entry.data[CONF_TOKEN])
        self.cooker.add_programs(
            {
                subentry.title: subentry.data[CONF_PROFILE]
                for subentry in entry.subentries.values()
                if subentry.subentry_type == SUBENTRY_TYPE_RECIPE
            }
        )
        self.settings = CookingSettings(self.cooker)
        self.device_settings_lock = asyncio.Lock()

    async def _async_setup(self) -> None:
        """Fetch the static device information once."""
        try:
            self.device_info = await self.hass.async_add_executor_job(self.cooker.info)
        except DeviceException as err:
            raise _update_failed(err) from err

        self._persist_firmware_versions()
        self.cooker.mcu_firmware_version = self.mcu_firmware_version

    def _persist_firmware_versions(self) -> None:
        """Store the firmware versions at the config entry.

        Executed whenever the config entry is loaded to notice firmware updates.
        """
        versions = {
            CONF_FIRMWARE_VERSION: self.device_info.firmware_version,
            CONF_MCU_FIRMWARE_VERSION: self.device_info.raw.get("mcu_fw_ver"),
        }
        # Keep the last known version if the cooker doesn't report it
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={
                **self.config_entry.data,
                **{key: version for key, version in versions.items() if version},
            },
        )

    @property
    def firmware_version(self) -> str | None:
        """Return the firmware version of the Wi-Fi module."""
        return self.config_entry.data.get(CONF_FIRMWARE_VERSION)

    @property
    def mcu_firmware_version(self) -> str | None:
        """Return the firmware version of the microcontroller."""
        return self.config_entry.data.get(CONF_MCU_FIRMWARE_VERSION)

    async def _async_update_data(self) -> CookerData:
        """Fetch the state of the cooker."""
        try:
            return await self.hass.async_add_executor_job(self._fetch)
        except DeviceException as err:
            raise _update_failed(err) from err

    def _fetch(self) -> CookerData:
        """Fetch the status and the temperature history if there is any."""
        status = self.cooker.status()
        if not status.is_temperature_history_available:
            return CookerData(status)

        return CookerData(status, self.cooker.get_temperature_history())
