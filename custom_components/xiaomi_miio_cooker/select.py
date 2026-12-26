"""Program selection of the Xiaomi rice cookers."""

from homeassistant.components.select import (
    ENTITY_ID_FORMAT,
    SelectEntity,
    SelectEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity

from .coordinator import XiaomiCookerConfigEntry
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 0

PROGRAM = SelectEntityDescription(key="program", icon="mdi:chef-hat")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the program selection of a config entry."""
    async_add_entities([XiaomiCookerProgramSelect(entry.runtime_data, PROGRAM)])


class XiaomiCookerProgramSelect(XiaomiCookerEntity, SelectEntity, RestoreEntity):
    """Select the program of the next cooking process."""

    _entity_id_format = ENTITY_ID_FORMAT

    async def async_added_to_hass(self) -> None:
        """Restore all settings because they depend on the program."""
        await super().async_added_to_hass()
        if data := await self.async_get_last_extra_data():
            self.settings.restore(data.as_dict())
            self.coordinator.async_update_listeners()

    @property
    def extra_restore_state_data(self) -> RestoredExtraData:
        """Return the settings to be restored."""
        return RestoredExtraData(self.settings.as_dict())

    @property
    def options(self) -> list[str]:
        """Return the programs of the model."""
        return self.settings.programs

    @property
    def current_option(self) -> str:
        """Return the selected program."""
        return self.settings.program

    async def async_select_option(self, option: str) -> None:
        """Select a program and reset the other settings to its defaults."""
        self.settings.select_program(option)
        self.coordinator.async_update_listeners()
