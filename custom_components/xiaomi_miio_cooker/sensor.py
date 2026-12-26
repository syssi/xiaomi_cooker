"""Sensors of the Xiaomi rice cookers."""

from dataclasses import dataclass
from enum import Enum
from typing import Any

from homeassistant.components.sensor import (
    ENTITY_ID_FORMAT,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from miio.cooker import CookerCustomizations

from .const import DOMAIN, MANUFACTURER
from .coordinator import (
    CookerData,
    XiaomiCookerConfigEntry,
    XiaomiCookerCoordinator,
)

PARALLEL_UPDATES = 0

# Marks the beginning of the next cooking stage. It isn't a temperature.
TEMPERATURE_HISTORY_MARKER = 0xAA

# Position of the current temperature within the custom property
CUSTOM_TEMPERATURE = 14


@dataclass(frozen=True, kw_only=True)
class XiaomiCookerSensorDescription(SensorEntityDescription):
    """Describe a sensor of the cooker."""

    attribute: str
    # The attribute belongs to the current cooking stage
    is_stage: bool = False


SENSORS = (
    XiaomiCookerSensorDescription(key="mode", attribute="mode", icon="mdi:bowl"),
    XiaomiCookerSensorDescription(key="menu", attribute="menu", icon="mdi:menu"),
    XiaomiCookerSensorDescription(
        key="temperature",
        attribute="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    XiaomiCookerSensorDescription(
        key="remaining",
        attribute="remaining",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timer",
    ),
    XiaomiCookerSensorDescription(
        key="duration",
        attribute="duration",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:timelapse",
    ),
    XiaomiCookerSensorDescription(
        key="favorite", attribute="favorite", icon="mdi:information-outline"
    ),
    XiaomiCookerSensorDescription(
        key="state", attribute="state", is_stage=True, icon="mdi:playlist-check"
    ),
    XiaomiCookerSensorDescription(
        key="rice_id", attribute="rice_id", is_stage=True, icon="mdi:rice"
    ),
    XiaomiCookerSensorDescription(
        key="taste", attribute="taste", is_stage=True, icon="mdi:flash-outline"
    ),
    XiaomiCookerSensorDescription(
        key="taste_phase",
        attribute="taste_phase",
        is_stage=True,
        icon="mdi:flash-outline",
    ),
    XiaomiCookerSensorDescription(
        key="stage_name", attribute="name", is_stage=True, icon="mdi:stairs"
    ),
    XiaomiCookerSensorDescription(
        key="stage_description",
        attribute="description",
        is_stage=True,
        icon="mdi:stairs",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    async_add_entities(
        XiaomiCookerSensor(entry.runtime_data, description) for description in SENSORS
    )


def _get_temperature(data: CookerData) -> int | None:
    """Return the current temperature."""
    if data.temperature_history:
        for temperature in reversed(data.temperature_history.temperatures):
            if temperature != TEMPERATURE_HISTORY_MARKER:
                return temperature

    if data.status.temperature is not None:
        return data.status.temperature

    # The temperature property contains the start and end time while cooking and
    # afterwards. The temperature history isn't provided by all cooking profiles.
    custom = getattr(data.status, "custom", None)
    if isinstance(custom, CookerCustomizations):
        return custom.custom[CUSTOM_TEMPERATURE]

    return None


class XiaomiCookerSensor(CoordinatorEntity[XiaomiCookerCoordinator], SensorEntity):
    """Representation of a sensor of the cooker."""

    entity_description: XiaomiCookerSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: XiaomiCookerCoordinator,
        description: XiaomiCookerSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = entry.unique_id
        assert mac is not None

        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{mac}_{description.key}"
        # Independent of the name of the device to keep the ids of the YAML setup
        self.entity_id = ENTITY_ID_FORMAT.format(f"{DOMAIN}_{description.key}")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=coordinator.model,
            sw_version=coordinator.device_info.firmware_version,
            hw_version=coordinator.device_info.hardware_version,
        )

    @property
    def native_value(self) -> Any:
        """Return the value of the sensor."""
        data = self.coordinator.data
        if self.entity_description.key == "temperature":
            return _get_temperature(data)

        source = data.status.stage if self.entity_description.is_stage else data.status
        value = getattr(source, self.entity_description.attribute, None)
        return value.name if isinstance(value, Enum) else value
