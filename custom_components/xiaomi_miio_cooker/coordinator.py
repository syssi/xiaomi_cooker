"""Data update coordinator of the Xiaomi Miio Cooker integration."""

import asyncio
from dataclasses import dataclass, replace
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_SCAN_INTERVAL, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from miio import Cooker, DeviceException
from miio.cooker import CookerStatus, OperationMode, TemperatureHistory
from miio.device import DeviceInfo

from .const import (
    CONF_FIRMWARE_VERSION,
    CONF_MCU_FIRMWARE_VERSION,
    CONF_MODEL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MODEL_NORMAL2,
    MODEL_NORMAL3,
    MODEL_PRESSURE1,
)
from .cooker_multi import (
    MODEL_MULTI,
    MultiCooker,
    MultiCookerStatus,
    OperationModeMultiCooker,
)
from .device_settings import DeviceSettings
from .settings import CookingSettings

_LOGGER = logging.getLogger(__name__)

# The temperature history is available in these modes only
COOKING_MODES = [
    OperationMode.Running,
    OperationMode.AutoKeepWarm,
    OperationModeMultiCooker.Running,
    OperationModeMultiCooker.AutoKeepWarm,
]

# The cooker isn't cooking while it's adjusted at the device (set01, set02 and set03)
IDLE_MODES = [
    OperationMode.Waiting,
    OperationModeMultiCooker.Waiting,
    "set01",
    "set02",
    "set03",
]

# A cooker which was started less than two seconds ago confirms the stop command but
# continues cooking
MIN_SECONDS_BETWEEN_START_AND_STOP = 3

# First firmware version of the microcontroller which should receive the current stop
# command. Older versions may ignore it and need the former one. No such
# version of the other models is known.
MIN_MCU_FIRMWARE_OF_CURRENT_STOP_COMMAND = {
    MODEL_PRESSURE1: 39,
    MODEL_NORMAL2: 22,
    MODEL_NORMAL3: 9,
}

# Models which provide a command to set the clock
CLOCK_MODELS = [MODEL_NORMAL2, MODEL_NORMAL3]

type XiaomiCookerConfigEntry = ConfigEntry[XiaomiCookerCoordinator]


@dataclass(frozen=True)
class CookerData:
    """Data of a single update."""

    status: CookerStatus | MultiCookerStatus
    temperature_history: TemperatureHistory | None = None

    @property
    def mode(self) -> OperationMode | OperationModeMultiCooker | str:
        """Return the operation mode or the raw value if python-miio doesn't know it.

        The cooker reports set01, set02 or set03 while it's adjusted at the device.
        """
        if isinstance(self.status, MultiCookerStatus):
            return self.status.mode
        try:
            return self.status.mode
        except ValueError:
            return str(self.status.data["func"])

    @property
    def program_id(self) -> int:
        """Return the recipe id. It's the end of the menu property of all models."""
        return int(self.status.data["menu"][-4:], 16)

    @property
    def device_settings(self) -> DeviceSettings | None:
        """Return the settings stored at the cooker. Not supported by the eh1."""
        assert isinstance(self.status, CookerStatus)
        try:
            return DeviceSettings.from_status(self.status)
        except DeviceException:
            return None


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
        cooker_class = MultiCooker if self.model == MODEL_MULTI else Cooker
        self.settings = CookingSettings(self.model)
        self.cooker = cooker_class(entry.data[CONF_HOST], entry.data[CONF_TOKEN])
        self._last_start: float | None = None
        self.device_settings_lock = asyncio.Lock()

    async def _async_setup(self) -> None:
        """Fetch the static device information once."""
        try:
            self.device_info = await self.hass.async_add_executor_job(self.cooker.info)
        except DeviceException as err:
            raise UpdateFailed(f"Unable to connect to the cooker: {err}") from err

        self._persist_firmware_versions()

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

    @property
    def _is_former_stop_command_required(self) -> bool:
        """Return True if the firmware may not support the current stop command."""
        min_version = MIN_MCU_FIRMWARE_OF_CURRENT_STOP_COMMAND.get(self.model)
        if min_version is None:
            return False
        try:
            return int(self.mcu_firmware_version or "") < min_version
        except ValueError:
            # Unknown version: The former command is understood by more versions
            return True

    def start_cooking(self, *args: Any) -> None:
        """Start cooking. Must be executed in the executor."""
        try:
            self.cooker.start(*args)
        finally:
            # The cooker may have been started even if the response is missing
            self._last_start = time.monotonic()

    def stop_cooking(self) -> None:
        """Stop cooking as soon as possible. Must be executed in the executor."""
        if self._last_start is not None:
            elapsed = time.monotonic() - self._last_start
            if elapsed < MIN_SECONDS_BETWEEN_START_AND_STOP:
                time.sleep(MIN_SECONDS_BETWEEN_START_AND_STOP - elapsed)
        if isinstance(self.cooker, Cooker) and self._is_former_stop_command_required:
            self.cooker.stop_outdated_firmware()
        else:
            self.cooker.stop()

    def change_device_setting(self, key: str, value: bool | int) -> None:
        """Change a setting of the cooker. Must be executed in the executor.

        The cooker accepts all settings at once only. The current ones are fetched to
        keep changes which were made in the meantime.
        """
        assert isinstance(self.cooker, Cooker)
        changes: dict[str, Any] = {key: value}
        settings = replace(DeviceSettings.from_status(self.cooker.status()), **changes)
        self.cooker.send("set_interaction", [settings.to_parameter()])

    def synchronize_clock(self) -> None:
        """Set the clock to the local time. Must be executed in the executor."""
        # The first byte is another setting which must be retained
        setting = self.cooker.send("get_setting")[0]
        now = dt_util.now().strftime("%y%m%d%H%M")
        # The cooker expects the values at fixed positions. Three parameters don't work
        # because python-miio separates them by an additional space.
        self.cooker.send("set_setting", [f"{setting[:2]},,,01,,,{now}"])

    async def _async_update_data(self) -> CookerData:
        """Fetch the state of the cooker."""
        try:
            return await self.hass.async_add_executor_job(self._fetch)
        except DeviceException as err:
            raise UpdateFailed(f"Unable to fetch the state: {err}") from err

    def _fetch(self) -> CookerData:
        """Fetch the status and the temperature history if there is any."""
        data = CookerData(self.cooker.status())
        if data.mode not in COOKING_MODES:
            return data

        return CookerData(data.status, self.cooker.get_temperature_history())
