"""Support for the Xiaomi Mi Induction Cooker (chunmi.ihcooker.exp1).

Provides the state and the stop command only. Heating isn't started remotely for
safety reasons.
"""

from collections import defaultdict
from typing import Any

from miio.device import DeviceStatus

from ..cooker.interface import Cooker, Mode

# The order of the values reported by the cooker. The remaining ones aren't used.
PROPERTIES = ("func", "menu", "action", "t_func")

SHUTDOWN = "Shutdown"
FINISH = "Finish"
TIMING = "Timing"
PAUSE_TIME = "PauseTime"

MODES: dict[str, str] = {
    "waiting": Mode.WAITING,
    "running": Mode.RUNNING,
    "shutdown": SHUTDOWN,
    "finish": FINISH,
    # The timer set by the user is running
    "timing": TIMING,
    "pause": "Pause",
    "pause_time": PAUSE_TIME,
    "error": "Error",
}


class Exp1Status(DeviceStatus):
    """State of the induction cooker."""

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
        return self.mode in (Mode.WAITING, SHUTDOWN, FINISH)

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
    def temperature(self) -> int | None:
        """Return the current temperature."""
        # The property contains an error code instead if there is a failure
        action = self.data["action"]
        return int(action[2:4], 16) if len(action) == 10 else None

    @property
    def remaining(self) -> int:
        """Return the remaining minutes of the recipe or of the timer."""
        if self.is_idle:
            return 0
        return self._get_minutes(4 if self.mode in (TIMING, PAUSE_TIME) else 2)

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return self._get_minutes(0)

    @property
    def stage(self) -> None:
        """Return None because the stages of the rice cookers don't apply."""
        return None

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
