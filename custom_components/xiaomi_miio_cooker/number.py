"""Numbers of the Xiaomi rice cookers."""

from homeassistant.components.number import (
    ENTITY_ID_FORMAT,
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .cooking_profile import MINUTES_PER_DAY
from .coordinator import XiaomiCookerConfigEntry
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 0

DURATION = NumberEntityDescription(
    key="duration",
    device_class=NumberDeviceClass.DURATION,
    native_unit_of_measurement=UnitOfTime.MINUTES,
    native_step=1,
    mode=NumberMode.BOX,
    icon="mdi:timelapse",
)
START_DELAY = NumberEntityDescription(
    key="start_delay",
    device_class=NumberDeviceClass.DURATION,
    native_unit_of_measurement=UnitOfTime.MINUTES,
    native_min_value=0,
    native_max_value=MINUTES_PER_DAY,
    native_step=1,
    mode=NumberMode.BOX,
    icon="mdi:timer-sand",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the numbers of a config entry."""
    async_add_entities(
        [
            XiaomiCookerDurationNumber(entry.runtime_data, DURATION),
            XiaomiCookerStartDelayNumber(entry.runtime_data, START_DELAY),
        ]
    )


class XiaomiCookerDurationNumber(XiaomiCookerEntity, NumberEntity):
    """Duration of the next cooking process."""

    _entity_id_format = ENTITY_ID_FORMAT

    @property
    def available(self) -> bool:
        """Return True if the duration of the program is adjustable."""
        return super().available and self.settings.profile.is_duration_adjustable

    @property
    def native_min_value(self) -> float:
        """Return the shortest duration of the program."""
        return self.settings.profile.min_duration

    @property
    def native_max_value(self) -> float:
        """Return the longest duration of the program."""
        return self.settings.profile.max_duration

    @property
    def native_value(self) -> int | None:
        """Return the setting."""
        return self.settings.duration

    async def async_set_native_value(self, value: float) -> None:
        """Change the setting."""
        self.settings.duration = int(value)
        self.async_write_ha_state()


class XiaomiCookerStartDelayNumber(XiaomiCookerEntity, NumberEntity):
    """Delay of the next cooking process."""

    _entity_id_format = ENTITY_ID_FORMAT

    @property
    def available(self) -> bool:
        """Return True if the start of the program can be delayed."""
        return super().available and self.settings.profile.is_schedule_supported

    @property
    def native_value(self) -> int:
        """Return the setting."""
        return self.settings.start_delay

    async def async_set_native_value(self, value: float) -> None:
        """Change the setting."""
        self.settings.start_delay = int(value)
        self.async_write_ha_state()
