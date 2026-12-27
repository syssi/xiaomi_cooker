"""Support for the Xiaomi Mi Induction Cooker (chunmi.ihcooker.v1).

The device is a hob and must not be started unattended. For this reason the state and
the stop command are provided only.
"""

from typing import Any

from miio import DeviceException
from miio.device import DeviceStatus

from ..cooker.interface import Cooker, Mode

MODES: dict[str, str] = {
    "waiting": Mode.WAITING,
    "running": Mode.RUNNING,
    # A timer which was set at the device is running
    "timing": "Timing",
    "pause": "Pause",
    "pause_time": "PauseTime",
    "finish": "Finish",
    "error": "Error",
    "shutdown": "Shutdown",
}

IDLE_MODES = ("waiting", "finish", "shutdown")
TIMER_MODES = ("timing", "pause_time")


class IhCookerV1Stage(DeviceStatus):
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


class IhCookerV1Status(DeviceStatus):
    """State of the induction cooker."""

    def __init__(self, values: list[str]) -> None:
        """Initialize."""
        if len(values) < 4:
            raise DeviceException(f"Unexpected state: {values}")
        self._func, self._menu, self._action, self._time = values[:4]

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported text if it's unknown."""
        return MODES.get(self._func, self._func)

    @property
    def is_idle(self) -> bool:
        """Return True if neither cooking nor a timer is in progress."""
        return self._func in IDLE_MODES

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the device doesn't answer the query."""
        return False

    @property
    def program_id(self) -> int:
        """Return the recipe id. It's preceded by the location and the name."""
        return int(self._menu[26:34], 16)

    @property
    def favorite(self) -> None:
        """Return None because it isn't supported."""
        return None

    def _get_action(self, index: int) -> int | None:
        """Return a value of the current step, 033c14083c for example.

        The property contains nothing but the error code in case of an error.
        """
        if len(self._action) != 10:
            return None
        return bytes.fromhex(self._action)[index]

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        return self._get_action(1)

    def _get_minutes(self, index: int) -> int:
        """Return a time which consists of hours and minutes."""
        hours, minutes = bytes.fromhex(self._time)[index : index + 2]
        return hours * 60 + minutes

    @property
    def remaining(self) -> int:
        """Return the remaining minutes of the timer or the recipe."""
        # The previous value is retained afterwards
        if self.is_idle:
            return 0
        return self._get_minutes(4 if self._func in TIMER_MODES else 2)

    @property
    def duration(self) -> int:
        """Return the duration of the recipe in minutes."""
        return self._get_minutes(0)

    @property
    def stage(self) -> IhCookerV1Stage | None:
        """Return the current step of the recipe."""
        state = self._get_action(0)
        return None if state is None else IhCookerV1Stage(state)

    @property
    def device_settings(self) -> None:
        """Return None because it isn't supported."""
        return None


class IhCookerV1(Cooker):
    """The chunmi.ihcooker.v1."""

    _supported_models = ["chunmi.ihcooker.v1"]

    def status(self) -> IhCookerV1Status:
        """Fetch the state."""
        return IhCookerV1Status(self.send("get_prop", ["all"]))

    def _send_stop_command(self) -> None:
        """Stop cooking. The last two digits identify the model."""
        self.send("set_func", ["end030301"])
