"""Buttons of the Xiaomi rice cookers."""

from homeassistant.components.button import (
    ENTITY_ID_FORMAT,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import XiaomiCookerConfigEntry
from .devices.chunmi.cooker.interface import Feature, Mode
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 1

START = ButtonEntityDescription(key="start", icon="mdi:play")
STOP = ButtonEntityDescription(key="stop", icon="mdi:stop")
SYNCHRONIZE_CLOCK = ButtonEntityDescription(
    key="synchronize_clock",
    entity_category=EntityCategory.CONFIG,
    icon="mdi:clock-check",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the buttons of a config entry."""
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [XiaomiCookerStopButton(coordinator, STOP)]
    if coordinator.cooker.programs:
        entities.append(XiaomiCookerStartButton(coordinator, START))
    if Feature.CLOCK in coordinator.cooker.features:
        entities.append(
            XiaomiCookerSynchronizeClockButton(coordinator, SYNCHRONIZE_CLOCK)
        )
    async_add_entities(entities)


class XiaomiCookerStartButton(XiaomiCookerEntity, ButtonEntity):
    """Start cooking the selected program."""

    _entity_id_format = ENTITY_ID_FORMAT

    async def async_press(self) -> None:
        """Send the program and its settings to the cooker."""
        await self._async_start_cooking()


class XiaomiCookerStopButton(XiaomiCookerEntity, ButtonEntity):
    """Stop cooking."""

    _entity_id_format = ENTITY_ID_FORMAT

    async def async_press(self) -> None:
        """Stop cooking."""
        await self._async_stop_cooking()


class XiaomiCookerSynchronizeClockButton(XiaomiCookerEntity, ButtonEntity):
    """Set the clock of the cooker to the time of Home Assistant."""

    _entity_id_format = ENTITY_ID_FORMAT

    @property
    def available(self) -> bool:
        """Return if the cooker is idle to not affect a delayed start."""
        return super().available and self.coordinator.data.status.mode == Mode.WAITING

    async def async_press(self) -> None:
        """Set the clock."""
        await self._async_send(self.coordinator.cooker.set_clock, dt_util.now())
