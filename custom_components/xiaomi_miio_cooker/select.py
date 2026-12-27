"""Program selection of the Xiaomi rice cookers."""

from homeassistant.components.select import (
    ENTITY_ID_FORMAT,
    SelectEntity,
    SelectEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity
from miio import Cooker
from miio.cooker import OperationMode

from .cooker_multi import MODEL_MULTI
from .cooking_profile import FIRST_FAVORITE_ID, CookerProfile
from .coordinator import XiaomiCookerConfigEntry, XiaomiCookerCoordinator
from .entity import XiaomiCookerEntity
from .programs import PROGRAMS
from .settings import TASTES, get_program_name, get_program_names

PARALLEL_UPDATES = 0

PROGRAM = SelectEntityDescription(key="program", icon="mdi:chef-hat")
TASTE = SelectEntityDescription(key="taste", icon="mdi:rice", options=list(TASTES))
FAVORITE = SelectEntityDescription(
    key="favorite", entity_category=EntityCategory.CONFIG, icon="mdi:star"
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the program selection of a config entry."""
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = [XiaomiCookerProgramSelect(coordinator, PROGRAM)]
    if coordinator.model != MODEL_MULTI:
        entities.append(XiaomiCookerTasteSelect(coordinator, TASTE))
        entities.append(XiaomiCookerFavoriteSelect(coordinator, FAVORITE))
    async_add_entities(entities)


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


class XiaomiCookerTasteSelect(XiaomiCookerEntity, SelectEntity):
    """Select the hardness of the rice of the next cooking process."""

    _entity_id_format = ENTITY_ID_FORMAT

    @property
    def available(self) -> bool:
        """Return True if the program supports the setting."""
        return super().available and self.settings.profile.is_taste_supported

    @property
    def current_option(self) -> str:
        """Return the setting."""
        return self.settings.taste

    async def async_select_option(self, option: str) -> None:
        """Change the setting."""
        self.settings.taste = option
        self.async_write_ha_state()


class XiaomiCookerFavoriteSelect(XiaomiCookerEntity, SelectEntity):
    """Select the program of the favorite button of the cooker."""

    _entity_id_format = ENTITY_ID_FORMAT

    def __init__(
        self, coordinator: XiaomiCookerCoordinator, description: SelectEntityDescription
    ) -> None:
        """Initialize the programs which can be used as favorite."""
        super().__init__(coordinator, description)
        self._programs = [
            program
            for recipe_id, program in get_program_names(coordinator.model).items()
            if recipe_id >= FIRST_FAVORITE_ID
        ]

    @property
    def available(self) -> bool:
        """Return if the cooker is idle. It doesn't respond to the command otherwise."""
        return super().available and self.coordinator.data.mode == OperationMode.Waiting

    @property
    def options(self) -> list[str]:
        """Return the programs and the favorite of the cooker if it's another recipe."""
        return list(dict.fromkeys([*self._programs, self.current_option]))

    @property
    def current_option(self) -> str:
        """Return the favorite of the cooker."""
        favorite = self.coordinator.data.status.favorite
        return get_program_name(self.coordinator.model, favorite)

    async def async_select_option(self, option: str) -> None:
        """Store the program at the cooker. Cooking isn't started."""
        if option not in self._programs:
            # The other recipe is stored already
            return
        profile = CookerProfile(PROGRAMS[self.coordinator.model][option])
        profile.mark_as_favorite()
        cooker = self.coordinator.cooker
        assert isinstance(cooker, Cooker)
        await self._async_send(cooker.set_menu, profile.to_hex())
        # Not debounced to show the result of successive changes immediately
        await self.coordinator.async_refresh()
