"""Switch of the Xiaomi rice cookers."""

from typing import Any

from homeassistant.components.switch import (
    ENTITY_ID_FORMAT,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import XiaomiCookerConfigEntry
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 0

AUTO_KEEP_WARM = SwitchEntityDescription(key="auto_keep_warm", icon="mdi:heat-wave")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switch of a config entry."""
    async_add_entities(
        [XiaomiCookerAutoKeepWarmSwitch(entry.runtime_data, AUTO_KEEP_WARM)]
    )


class XiaomiCookerAutoKeepWarmSwitch(XiaomiCookerEntity, SwitchEntity):
    """Keep the food warm after the next cooking process."""

    _entity_id_format = ENTITY_ID_FORMAT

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
