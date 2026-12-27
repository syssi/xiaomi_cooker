"""Buttons of the Xiaomi rice cookers."""

from homeassistant.components.button import (
    ENTITY_ID_FORMAT,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import XiaomiCookerConfigEntry
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 1

START = ButtonEntityDescription(key="start", icon="mdi:play")
STOP = ButtonEntityDescription(key="stop", icon="mdi:stop")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the buttons of a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            XiaomiCookerStartButton(coordinator, START),
            XiaomiCookerStopButton(coordinator, STOP),
        ]
    )


class XiaomiCookerStartButton(XiaomiCookerEntity, ButtonEntity):
    """Start cooking the selected program."""

    _entity_id_format = ENTITY_ID_FORMAT

    async def async_press(self) -> None:
        """Send the program and its settings to the cooker."""
        await self._async_send(
            lambda: self.coordinator.start_cooking(self.settings.build_profile())
        )
        # The delay is intended for a single start. Reset it before the refresh to
        # not overwrite a new delay.
        self.settings.start_delay = 0
        self.coordinator.async_update_listeners()
        await self.coordinator.async_request_refresh()


class XiaomiCookerStopButton(XiaomiCookerEntity, ButtonEntity):
    """Stop cooking."""

    _entity_id_format = ENTITY_ID_FORMAT

    async def async_press(self) -> None:
        """Stop cooking."""
        await self._async_send(self.coordinator.stop_cooking)
        await self.coordinator.async_request_refresh()
