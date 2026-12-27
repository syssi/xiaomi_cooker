"""Base entity of the Xiaomi Miio Cooker integration."""

from collections.abc import Callable
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from miio import DeviceException

from .const import DOMAIN, MANUFACTURER
from .coordinator import XiaomiCookerCoordinator
from .settings import CookingSettings


class XiaomiCookerEntity(CoordinatorEntity[XiaomiCookerCoordinator]):
    """Representation of an entity of the cooker."""

    _attr_has_entity_name = True
    _entity_id_format: str

    def __init__(
        self, coordinator: XiaomiCookerCoordinator, description: EntityDescription
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = entry.unique_id
        assert mac is not None

        sw_version = coordinator.firmware_version
        if coordinator.mcu_firmware_version:
            sw_version = f"{sw_version} (MCU {coordinator.mcu_firmware_version})"

        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{mac}_{description.key}"
        # Independent of the name of the device to keep the ids of the YAML setup
        self.entity_id = self._entity_id_format.format(f"{DOMAIN}_{description.key}")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=coordinator.model,
            sw_version=sw_version,
            hw_version=coordinator.device_info.hardware_version,
        )

    @property
    def settings(self) -> CookingSettings:
        """Return the settings of the next cooking process."""
        return self.coordinator.settings

    async def _async_send(self, command: Callable[..., None], *args: Any) -> None:
        """Send a command to the cooker."""
        try:
            await self.hass.async_add_executor_job(command, *args)
        except DeviceException as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={
                    "errors": f"{self.coordinator.config_entry.title}: {err}"
                },
            ) from err

    async def _async_start_cooking(self) -> None:
        """Send the program and its settings to the cooker."""
        await self._async_send(
            lambda: self.coordinator.start_cooking(self.settings.build_profile())
        )
        # The delay is intended for a single start. Reset it before the refresh to
        # not overwrite a new delay.
        self.settings.start_delay = 0
        self.coordinator.async_update_listeners()
        # Not debounced to show the result of successive actions immediately
        await self.coordinator.async_refresh()

    async def _async_stop_cooking(self) -> None:
        """Stop cooking."""
        await self._async_send(self.coordinator.stop_cooking)
        # Not debounced to show the result of successive actions immediately
        await self.coordinator.async_refresh()


class XiaomiCookerDeviceSettingEntity(XiaomiCookerEntity):
    """Representation of a setting which is stored at the cooker."""

    @property
    def available(self) -> bool:
        """Return True if the cooker reports its settings."""
        return (
            super().available
            and self.coordinator.data.status.device_settings is not None
        )

    @property
    def _device_setting(self) -> Any:
        """Return the value reported by the cooker."""
        settings = self.coordinator.data.status.device_settings
        return getattr(settings, self.entity_description.key, None)

    async def _async_change(self, value: bool | int) -> None:
        """Store the value at the cooker."""
        # All settings are written at once: Don't lose simultaneous changes
        async with self.coordinator.device_settings_lock:
            await self._async_send(
                self.coordinator.cooker.set_device_setting,
                self.entity_description.key,
                value,
            )
        # Not debounced to show the result of successive changes immediately
        await self.coordinator.async_refresh()
