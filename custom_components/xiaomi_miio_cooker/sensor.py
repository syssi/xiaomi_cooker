"""Xiaomi MiIO Cooker sensor platform."""

from enum import Enum
import logging

from homeassistant.components.sensor import (
    ENTITY_ID_FORMAT,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import slugify
from miio.cooker import CookerCustomizations

from . import COOKING_MODES

_LOGGER = logging.getLogger(__name__)

COOKER_DOMAIN = "xiaomi_miio_cooker"
DATA_KEY = "xiaomi_miio_cooker_data"
DATA_TEMPERATURE_HISTORY = "temperature_history"
DATA_STATE = "state"

# Marks the beginning of the next cooking stage. It isn't a temperature.
TEMPERATURE_HISTORY_MARKER = 0xAA

# Position of the current temperature within the custom property
CUSTOM_TEMPERATURE = 14

SENSOR_TYPES = {
    "mode": ["Mode", None, "mode", None, "mdi:bowl"],
    "menu": ["Menu", None, "menu", None, "mdi:menu"],
    "temperature": [
        "Temperature",
        None,
        "temperature",
        UnitOfTemperature.CELSIUS,
        None,
    ],
    "remaining": ["Remaining", None, "remaining", "min", "mdi:timer"],
    "duration": ["Duration", None, "duration", "min", "mdi:timelapse"],
    "favorite": ["Favorite", None, "favorite", None, "mdi:information-outline"],
    "state": ["State", "stage", "state", None, "mdi:playlist-check"],
    "rice_id": ["Rice Id", "stage", "rice_id", None, "mdi:rice"],
    "taste": ["Taste", "stage", "taste", None, "mdi:flash-outline"],
    "taste_phase": ["Taste Phase", "stage", "taste_phase", None, "mdi:flash-outline"],
    "stage_name": ["Stage Name", "stage", "name", None, "mdi:stairs"],
    "stage_description": [
        "Stage Description",
        "stage",
        "description",
        None,
        "mdi:stairs",
    ],
}


def setup_platform(hass, config, add_devices, discovery_info=None):
    """Set up the Xiaomi Cooker sensors."""
    if discovery_info is None:
        return

    sensors = []

    for host, cooker in hass.data[COOKER_DOMAIN].items():
        for type in SENSOR_TYPES.values():
            sensors.append(XiaomiCookerSensor(cooker, host, type))

    add_devices(sensors)


class XiaomiCookerSensor(SensorEntity):
    """Representation of a Xiaomi Cooker sensor."""

    def __init__(self, device, host, config):
        """Initialize sensor."""
        self._device = device
        self._host = host
        self._name = config[0]
        self._child = config[1]
        self._attr = config[2]
        self._unit_of_measurement = config[3]
        self._icon = config[4]
        self._state = None
        self._available = False

        self.entity_id = ENTITY_ID_FORMAT.format(
            f"{COOKER_DOMAIN}_{slugify(self._name)}"
        )

        if self._attr == "temperature":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_state_class = SensorStateClass.MEASUREMENT

    async def async_added_to_hass(self):
        """Register callbacks."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, f"{COOKER_DOMAIN}_updated", self.async_update_callback
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{COOKER_DOMAIN}_unavailable",
                self.async_unavailable_callback,
            )
        )

        # The first update happens before the sensors are added
        if DATA_STATE in self.hass.data[DATA_KEY][self._host]:
            self._update_state()

    @property
    def name(self):
        """Return the name."""
        return self._name

    @property
    def available(self) -> bool:
        """Return True if the cooker is reachable."""
        return self._available

    @callback
    def async_update_callback(self, host):
        """Update state."""
        if self._host != host:
            return

        self._update_state()
        self.async_write_ha_state()

    @callback
    def async_unavailable_callback(self, host):
        """Mark the sensor as unavailable."""
        if self._host != host:
            return

        self._available = False
        self.async_write_ha_state()

    def _update_state(self):
        """Read the value of the sensor from the latest device status."""
        self._available = True

        state = self.hass.data[DATA_KEY][self._host].get(DATA_STATE)
        temperature_history = self.hass.data[DATA_KEY][self._host].get(
            DATA_TEMPERATURE_HISTORY
        )

        if self._child is not None:
            state = getattr(state, self._child, None)
            # Unset state if child attribute isn't available anymore
            if state is None:
                self._state = None

        if state is not None:
            value = getattr(state, self._attr, None)
            if isinstance(value, Enum):
                self._state = value.name
            elif (
                self._attr == "temperature"
                and state.mode in COOKING_MODES
                and temperature_history
            ):
                # Fall back to the current value if there is no measurement yet
                self._state = next(
                    (
                        temperature
                        for temperature in reversed(temperature_history.temperatures)
                        if temperature != TEMPERATURE_HISTORY_MARKER
                    ),
                    value,
                )
            else:
                self._state = value

            if self._attr == "temperature" and self._state is None:
                self._state = self._get_current_temperature(state)

    @staticmethod
    def _get_current_temperature(state):
        """Return the measurement of the custom property.

        The temperature property contains the start and end time while cooking and
        afterwards. The temperature history isn't provided by all cooking profiles.
        """
        custom = getattr(state, "custom", None)
        if not isinstance(custom, CookerCustomizations):
            return None

        return custom.custom[CUSTOM_TEMPERATURE]

    @property
    def native_value(self):
        """Return the value of the sensor."""
        return self._state

    @property
    def native_unit_of_measurement(self):
        """Return the unit of measurement the state is expressed in."""
        return self._unit_of_measurement

    @property
    def icon(self) -> str | None:
        """Return the icon to use in the frontend, if any."""
        return self._icon

    @property
    def should_poll(self):
        """Return the polling state."""
        return False
