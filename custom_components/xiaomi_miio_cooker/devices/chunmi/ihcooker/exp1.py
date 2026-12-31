"""Support for the Xiaomi Mi Induction Cooker (chunmi.ihcooker.exp1).

Provides the state and the stop command only. Heating isn't started remotely for
safety reasons.
"""

from collections import defaultdict
from typing import Any

from miio.device import DeviceStatus

from ..cooker.errors import NO_ERROR
from ..cooker.interface import Cooker, Feature, Mode
from .common import ERRORS, TEMPERATURE_CONTROL, IhCookerStage, get_error

# The order of the values reported by the cooker. The remaining ones aren't used.
PROPERTIES = ("func", "menu", "action", "t_func")

MODES: dict[str, str] = {
    "waiting": Mode.WAITING,
    "running": Mode.RUNNING,
    "shutdown": Mode.SHUTDOWN,
    "finish": Mode.FINISHED,
    # The timer set by the user is running
    "timing": Mode.TIMING,
    "pause": Mode.PAUSE,
    "pause_time": Mode.PAUSE_TIME,
    "error": Mode.ERROR,
    "set02": Mode.ADJUSTING,
    "set03": Mode.ADJUSTING,
}


class Exp1Status(DeviceStatus):
    """State of the induction cooker."""

    # Encoding of the recipe names
    _encoding = "gbk"

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    def _get_minutes(self, position: int) -> int:
        """Return the minutes of an hour and minute pair."""
        hours, minutes = bytes.fromhex(self.data["t_func"])[position : position + 2]
        return hours * 60 + minutes

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported text if it's unknown."""
        return MODES.get(self.data["func"], str(self.data["func"]))

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker is switched off, waits for input or is done."""
        return self.mode in (Mode.WAITING, Mode.SHUTDOWN, Mode.FINISHED)

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the cooker doesn't answer the command."""
        return False

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        # Preceded by the position within the menu and the name of the recipe
        return int(self.data["menu"][-8:], 16)

    @property
    def favorite(self) -> None:
        """Return None because there is no favorite."""
        return None

    @property
    def recipe_name(self) -> str | None:
        """Return the name of the selected recipe."""
        name = bytes.fromhex(self.data["menu"])[1:-4].split(b"\0")[0]
        return name.decode(self._encoding, errors="ignore").replace("\n", " ") or None

    @property
    def error(self) -> str:
        """Return the reason of a failure or the reported code if it's unknown."""
        return get_error(self.data["action"]) if self.mode == Mode.ERROR else NO_ERROR

    def _get_action(self, position: int) -> int | None:
        """Return a value of the current step.

        The property contains an error code instead if there is a failure.
        """
        action = self.data["action"]
        return bytes.fromhex(action)[position] if len(action) == 10 else None

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        return self._get_action(1)

    @property
    def power_level(self) -> int | None:
        """Return the current power level."""
        # The previous value may be retained afterwards
        return 0 if self.is_idle else self._get_action(2)

    @property
    def target_temperature(self) -> int | None:
        """Return the target temperature or None if the power level is fixed."""
        mode = self._get_action(3)
        if self.is_idle or mode is None or not mode & TEMPERATURE_CONTROL:
            return None
        return self._get_action(4)

    @property
    def remaining(self) -> int:
        """Return the remaining minutes of the recipe or of the timer."""
        if self.is_idle:
            return 0
        return self._get_minutes(
            4 if self.mode in (Mode.TIMING, Mode.PAUSE_TIME) else 2
        )

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return self._get_minutes(0)

    @property
    def stage(self) -> IhCookerStage | None:
        """Return the current step of the recipe."""
        state = self._get_action(0)
        return None if state is None else IhCookerStage(state)

    @property
    def device_settings(self) -> None:
        """Return None because there are no supported settings."""
        return None


class Exp1(Cooker):
    """The chunmi.ihcooker.exp1."""

    _supported_models = ["chunmi.ihcooker.exp1"]
    # An unattended induction cooker is dangerous: Heating can't be started
    programs = {}
    profile_class = None
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *ERRORS.values())
    features = frozenset({Feature.HEATING_DETAILS, Feature.ERROR})

    def status(self) -> Exp1Status:
        """Fetch the state."""
        # A list of properties isn't supported
        values = self.send("get_prop", ["all"])
        return Exp1Status(
            defaultdict(lambda: None, zip(PROPERTIES, values, strict=False))
        )

    def _send_stop_command(self) -> None:
        """Stop heating."""
        self.send("set_func", ["end02"])
