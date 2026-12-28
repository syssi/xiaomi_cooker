"""Binary sensors of the Xiaomi rice cookers."""

from dataclasses import dataclass
from typing import cast

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import XiaomiCookerConfigEntry
from .devices.chunmi.cooker.interface import Feature
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class XiaomiCookerBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a binary sensor of the cooker."""

    attribute: str
    feature: Feature


BINARY_SENSORS = (
    XiaomiCookerBinarySensorDescription(
        key="lid",
        attribute="is_lid_open",
        feature=Feature.LID,
        device_class=BinarySensorDeviceClass.OPENING,
    ),
    XiaomiCookerBinarySensorDescription(
        key="lid_lock",
        attribute="is_lid_unlocked",
        feature=Feature.LID_LOCK,
        device_class=BinarySensorDeviceClass.LOCK,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors of a config entry."""
    async_add_entities(
        XiaomiCookerBinarySensor(entry.runtime_data, description)
        for description in BINARY_SENSORS
        if description.feature in entry.runtime_data.cooker.features
    )


class XiaomiCookerBinarySensor(XiaomiCookerEntity, BinarySensorEntity):
    """Representation of a binary sensor of the cooker."""

    entity_description: XiaomiCookerBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return the state or None if it's unknown."""
        status = self.coordinator.data.status
        return cast(bool | None, getattr(status, self.entity_description.attribute))
