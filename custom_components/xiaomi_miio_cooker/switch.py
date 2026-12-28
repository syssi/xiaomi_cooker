"""Switches of the Xiaomi rice cookers."""

from typing import Any

from homeassistant.components.switch import (
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XiaomiCookerConfigEntry
from .devices.chunmi.cooker.interface import Feature
from .entity import XiaomiCookerDeviceSettingEntity, XiaomiCookerEntity

PARALLEL_UPDATES = 0

COOKING = SwitchEntityDescription(key="cooking", icon="mdi:pot-steam")
AUTO_KEEP_WARM = SwitchEntityDescription(key="auto_keep_warm", icon="mdi:heat-wave")
WIFI_LIGHT = SwitchEntityDescription(
    key="wifi_light", entity_category=EntityCategory.CONFIG, icon="mdi:wifi"
)
DISPLAY_ALWAYS_ON = SwitchEntityDescription(
    key="display_always_on",
    entity_category=EntityCategory.CONFIG,
    icon="mdi:monitor",
)
DELAYED_LID_WARNING = SwitchEntityDescription(
    key="delayed_lid_warning",
    entity_category=EntityCategory.CONFIG,
    icon="mdi:bell-sleep",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switches of a config entry."""
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = []
    if coordinator.cooker.programs:
        entities.append(XiaomiCookerCookingSwitch(coordinator, COOKING))
    if Feature.INDUCTION_COOKER in coordinator.cooker.features:
        entities.append(XiaomiCookerDeviceSettingSwitch(coordinator, WIFI_LIGHT))
    elif coordinator.cooker.programs:
        entities.append(XiaomiCookerAutoKeepWarmSwitch(coordinator, AUTO_KEEP_WARM))
    if Feature.DISPLAY_ALWAYS_ON in coordinator.cooker.features:
        entities.append(XiaomiCookerDeviceSettingSwitch(coordinator, DISPLAY_ALWAYS_ON))
    if Feature.DEVICE_SETTINGS in coordinator.cooker.features:
        entities.append(
            XiaomiCookerDeviceSettingSwitch(coordinator, DELAYED_LID_WARNING)
        )
    async_add_entities(entities)


class XiaomiCookerCookingSwitch(XiaomiCookerEntity, SwitchEntity):
    """Start and stop cooking."""

    @property
    def is_on(self) -> bool:
        """Return True unless the cooker is idle."""
        return not self.coordinator.data.status.is_idle

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start cooking the selected program. Don't restart a running one."""
        if not self.is_on:
            await self._async_start_cooking()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop cooking or keeping warm."""
        await self._async_stop_cooking()


class XiaomiCookerAutoKeepWarmSwitch(XiaomiCookerEntity, SwitchEntity):
    """Keep the food warm after the next cooking process."""

    @property
    def available(self) -> bool:
        """Return True if the program supports the setting."""
        return super().available and self.settings.profile.is_auto_keep_warm_supported

    @property
    def is_on(self) -> bool:
        """Return the setting."""
        return self.settings.auto_keep_warm

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable auto keep warm."""
        self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable auto keep warm."""
        self._set(False)

    def _set(self, enabled: bool) -> None:
        """Change the setting."""
        self.settings.auto_keep_warm = enabled
        self.async_write_ha_state()


class XiaomiCookerDeviceSettingSwitch(XiaomiCookerDeviceSettingEntity, SwitchEntity):
    """Switch which is stored at the cooker."""

    @property
    def is_on(self) -> bool | None:
        """Return the setting of the cooker."""
        value: bool | None = self._device_setting
        return value

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the setting of the cooker."""
        await self._async_change(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the setting of the cooker."""
        await self._async_change(False)
