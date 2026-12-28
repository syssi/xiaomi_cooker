"""Common part of the induction cookers."""

from typing import Any

from miio.device import DeviceStatus

ERRORS = {
    "2": "no_pot",
    "3": "high_voltage",
    "4": "low_voltage",
    "5": "device_too_hot",
    "6": "pot_too_hot",
    "7": "electronics_too_hot",
    "8": "electronics_sensor_failure",
    "a": "bottom_sensor_failure",
    "b": "communication_failure",
    "c": "electronics_failure",
}

# Flag of the steps which control the temperature instead of the power level
TEMPERATURE_CONTROL = 0x08


def get_error(code: str) -> str:
    """Return the reason of a failure or the reported code if it's unknown."""
    return ERRORS.get(code.lower(), f"Error {code}")


class IhCookerStage(DeviceStatus):
    """Current step of the recipe. There is a number only."""

    def __init__(self, state: int) -> None:
        """Initialize."""
        self._state = state

    @property
    def state(self) -> int:
        """Return the number of the step."""
        return self._state

    @property
    def name(self) -> Any:
        """Return None because it isn't supported."""
        return None

    @property
    def description(self) -> Any:
        """Return None because it isn't supported."""
        return None

    @property
    def rice_id(self) -> Any:
        """Return None because it isn't supported."""
        return None

    @property
    def taste(self) -> Any:
        """Return None because it isn't supported."""
        return None

    @property
    def taste_phase(self) -> None:
        """Return None because it isn't supported."""
        return None
