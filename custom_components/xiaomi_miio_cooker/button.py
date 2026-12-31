"""Buttons of the Xiaomi rice cookers."""

from homeassistant.components.button import (
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import XiaomiCookerConfigEntry
from .devices.chunmi.cooker.interface import (
    ACTIVE_MODES,
    PAUSED_MODES,
    Feature,
    Mode,
)
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 1

# The switch cooking provides the same
START = ButtonEntityDescription(key="start", entity_registry_enabled_default=False)
STOP = ButtonEntityDescription(key="stop", entity_registry_enabled_default=False)
PAUSE = ButtonEntityDescription(key="pause")
RESUME = ButtonEntityDescription(key="resume")
SILENCE_REMINDER = ButtonEntityDescription(key="silence_reminder")
SYNCHRONIZE_CLOCK = ButtonEntityDescription(
    key="synchronize_clock",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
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
    if Feature.SILENCE_REMINDER in coordinator.cooker.features:
        entities.append(
            XiaomiCookerSilenceReminderButton(coordinator, SILENCE_REMINDER)
        )
    if Feature.INDUCTION_COOKER in coordinator.cooker.features:
        entities.append(XiaomiCookerPauseButton(coordinator, PAUSE))
        entities.append(XiaomiCookerResumeButton(coordinator, RESUME))
    async_add_entities(entities)


class XiaomiCookerStartButton(XiaomiCookerEntity, ButtonEntity):
    """Start cooking the selected program."""

    async def async_press(self) -> None:
        """Send the program and its settings to the cooker."""
        await self._async_start_cooking()


class XiaomiCookerStopButton(XiaomiCookerEntity, ButtonEntity):
    """Stop cooking."""

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Return True if the switch cooking can't replace the button."""
        cooker = self.coordinator.cooker
        # The switch is missing if the cooker can't be started. It's off already if
        # an unlocked lid of a pressure cooker must be confirmed.
        is_required = not cooker.programs or Feature.LID_LOCK in cooker.features
        return is_required or super().entity_registry_enabled_default

    async def async_press(self) -> None:
        """Stop cooking."""
        await self._async_stop_cooking()


class XiaomiCookerPauseButton(XiaomiCookerEntity, ButtonEntity):
    """Pause heating."""

    @property
    def available(self) -> bool:
        """Return True if the cooker is heating or a timer is running."""
        return super().available and self.coordinator.data.status.mode in ACTIVE_MODES

    async def async_press(self) -> None:
        """Pause heating."""
        await self._async_send(self.coordinator.cooker.pause)
        await self.coordinator.async_refresh()


class XiaomiCookerResumeButton(XiaomiCookerEntity, ButtonEntity):
    """Continue heating after a pause."""

    @property
    def available(self) -> bool:
        """Return True if the cooker is paused."""
        return super().available and self.coordinator.data.status.mode in PAUSED_MODES

    async def async_press(self) -> None:
        """Continue heating."""
        await self._async_send(self.coordinator.cooker.resume)
        await self.coordinator.async_refresh()


class XiaomiCookerSilenceReminderButton(XiaomiCookerEntity, ButtonEntity):
    """Silence the repeated reminder tone."""

    async def async_press(self) -> None:
        """Silence the reminder tone."""
        await self._async_send(self.coordinator.cooker.silence_reminder)


class XiaomiCookerSynchronizeClockButton(XiaomiCookerEntity, ButtonEntity):
    """Set the clock of the cooker to the time of Home Assistant."""

    @property
    def available(self) -> bool:
        """Return if the cooker is idle to not affect a delayed start."""
        return super().available and self.coordinator.data.status.mode == Mode.WAITING

    async def async_press(self) -> None:
        """Set the clock."""
        await self._async_send(self.coordinator.cooker.set_clock, dt_util.now())
