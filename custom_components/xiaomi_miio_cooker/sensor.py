"""Sensors of the Xiaomi rice cookers."""

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    ENTITY_ID_FORMAT,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import XiaomiCookerConfigEntry, XiaomiCookerCoordinator
from .devices.chunmi.cooker.interface import Feature
from .devices.chunmi.cooker.stages import DESCRIBED_STAGES
from .entity import XiaomiCookerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class XiaomiCookerSensorDescription(SensorEntityDescription):
    """Describe a sensor of the cooker."""

    attribute: str
    # The attribute belongs to the current cooking stage
    is_stage: bool = False
    # Provided by all cookers if there is none
    feature: Feature | None = None
    # Used by the entity id of the YAML setup if it differs from the key
    yaml_key: str | None = None
    # Attribute of the cooker which provides the known states of an enum sensor. The
    # sensor provides a recipe id which is replaced by the program if there is none.
    states: str | None = None


SENSORS = (
    XiaomiCookerSensorDescription(
        key="mode",
        attribute="mode",
        device_class=SensorDeviceClass.ENUM,
        states="modes",
    ),
    XiaomiCookerSensorDescription(
        key="program", attribute="program_id", device_class=SensorDeviceClass.ENUM
    ),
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
    ),
    XiaomiCookerSensorDescription(
        key="duration",
        attribute="duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
    ),
    XiaomiCookerSensorDescription(
        key="favorite",
        attribute="favorite",
        feature=Feature.SHOW_FAVORITE,
        device_class=SensorDeviceClass.ENUM,
    ),
    XiaomiCookerSensorDescription(
        key="program_phase_id",
        attribute="state",
        is_stage=True,
        yaml_key="state",
        entity_registry_enabled_default=False,
    ),
    XiaomiCookerSensorDescription(
        key="rice_id",
        attribute="rice_id",
        is_stage=True,
        entity_registry_enabled_default=False,
    ),
    XiaomiCookerSensorDescription(key="taste", attribute="taste", is_stage=True),
    XiaomiCookerSensorDescription(
        key="taste_phase",
        attribute="taste_phase",
        is_stage=True,
        entity_registry_enabled_default=False,
    ),
    XiaomiCookerSensorDescription(
        key="program_phase",
        attribute="name",
        is_stage=True,
        yaml_key="stage_name",
        device_class=SensorDeviceClass.ENUM,
        states="stage_names",
    ),
    XiaomiCookerSensorDescription(
        key="program_phase_description",
        attribute="name",
        is_stage=True,
        yaml_key="stage_description",
        device_class=SensorDeviceClass.ENUM,
        states="stage_names",
    ),
    XiaomiCookerSensorDescription(
        key="recipe_name",
        attribute="recipe_name",
        feature=Feature.HEATING_DETAILS,
    ),
    XiaomiCookerSensorDescription(
        key="power_level",
        attribute="power_level",
        feature=Feature.HEATING_DETAILS,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    XiaomiCookerSensorDescription(
        key="target_temperature",
        attribute="target_temperature",
        feature=Feature.HEATING_DETAILS,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    XiaomiCookerSensorDescription(
        key="error",
        attribute="error",
        feature=Feature.ERROR,
        device_class=SensorDeviceClass.ENUM,
        states="errors",
    ),
    XiaomiCookerSensorDescription(
        key="voltage",
        attribute="voltage",
        feature=Feature.INDUCTION_COOKER,
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_registry_enabled_default=False,
    ),
    XiaomiCookerSensorDescription(
        key="electronics_temperature",
        attribute="electronics_temperature",
        feature=Feature.INDUCTION_COOKER,
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_registry_enabled_default=False,
    ),
    XiaomiCookerSensorDescription(
        key="pressure",
        attribute="pressure",
        feature=Feature.PRESSURE,
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPressure.KPA,
    ),
    XiaomiCookerSensorDescription(
        key="remaining_rice",
        attribute="remaining_rice",
        feature=Feature.RICE_BOX,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
    ),
    XiaomiCookerSensorDescription(
        key="reminder",
        attribute="reminder",
        feature=Feature.RICE_BOX,
        device_class=SensorDeviceClass.ENUM,
        states="reminders",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: XiaomiCookerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a config entry."""
    async_add_entities(
        XiaomiCookerSensor(entry.runtime_data, description)
        for description in SENSORS
        if description.feature is None
        or description.feature in entry.runtime_data.cooker.features
    )


class XiaomiCookerSensor(XiaomiCookerEntity, SensorEntity):
    """Representation of a sensor of the cooker."""

    entity_description: XiaomiCookerSensorDescription

    def __init__(
        self,
        coordinator: XiaomiCookerCoordinator,
        description: XiaomiCookerSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description)
        if coordinator.config_entry.source == SOURCE_IMPORT:
            # Keep the ids of the YAML setup, which was limited to sensors
            key = description.yaml_key or description.key
            self.entity_id = ENTITY_ID_FORMAT.format(f"{DOMAIN}_{key}")

    @property
    def native_value(self) -> Any:
        """Return the value of the sensor."""
        data = self.coordinator.data
        if self.entity_description.key == "temperature" and data.temperature_history:
            return data.temperature_history[-1]

        source = data.status.stage if self.entity_description.is_stage else data.status
        value = getattr(source, self.entity_description.attribute, None)
        if self.entity_description.key == "program_phase_description":
            # The text is provided by the translations
            return value if value in DESCRIBED_STAGES else None
        if (
            self.device_class is SensorDeviceClass.ENUM
            and self.entity_description.states is None
            and value is not None
        ):
            return self.coordinator.cooker.get_program_name(value)
        return value

    @property
    def options(self) -> list[str] | None:
        """Return the possible states including own recipes and unknown values."""
        if self.device_class is not SensorDeviceClass.ENUM:
            return None
        cooker = self.coordinator.cooker
        if self.entity_description.key == "program_phase_description":
            known = [name for name in cooker.stage_names if name in DESCRIBED_STAGES]
        elif self.entity_description.states is not None:
            known = getattr(cooker, self.entity_description.states)
        else:
            known = list(cooker.program_names.values())
        names = [*known, self.native_value]
        return [str(name) for name in dict.fromkeys(names) if name is not None]

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Return True for the sensors of the YAML setup because they were enabled."""
        is_imported = self.coordinator.config_entry.source == SOURCE_IMPORT
        return is_imported or super().entity_registry_enabled_default
