"""Support for the Xiaomi Mijia Induction Cooker 2 (chunmi.ihcooker.v2).

Provides the state and the stop command only. Heating isn't started remotely for
safety reasons.
"""

from typing import Any

from miio.miot_device import DeviceStatus

from ..cooker.errors import NO_ERROR, get_error
from ..cooker.interface import Feature, Mode
from ..cooker.miot import MiotCooker
from .common import IhCookerStage

REQUIRED_PROPERTIES = ("status",)

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    4: Mode.PRE_COOK,
    8: Mode.ERROR,
    # A timer is running without heating
    9: Mode.TIMING,
    # Heating is limited by a timer
    10: Mode.RUNNING,
    11: Mode.SHUTDOWN,
    12: Mode.PAUSE,
    14: Mode.ADD_INGREDIENTS,
    18: Mode.FINISHED,
    19: Mode.FINISHED,
    20: Mode.UPDATING,
}
IDLE_MODES = (Mode.WAITING, Mode.SHUTDOWN, Mode.FINISHED, Mode.UPDATING)

FAULTS = {
    2: "no_pot",
    3: "high_voltage",
    4: "low_voltage",
    5: "pot_too_hot",
    7: "electronics_too_hot",
    8: "electronics_sensor_failure",
    10: "bottom_sensor_failure",
    11: "communication_failure",
    12: "electronics_failure",
}


class IhCookerV2Status(DeviceStatus):
    """State of the induction cooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported number if it's unknown."""
        mode = MODES.get(self.data["status"], str(self.data["status"]))
        # The end is reported separately. Never hide that the cooker is heating.
        if mode == Mode.WAITING and self.data["finish"] == 1:
            return Mode.FINISHED
        return mode

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker is switched off, waits for input or is done."""
        return self.mode in IDLE_MODES

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the cooker doesn't provide it."""
        return False

    @property
    def _menu(self) -> bytes:
        """Return the position (1 byte), the recipe id (4 bytes) and the name."""
        try:
            return bytes.fromhex(self.data["menu"] or "")
        except ValueError:
            return b""

    @property
    def program_id(self) -> int | None:
        """Return the recipe id of the selected program."""
        menu = self._menu
        return int.from_bytes(menu[1:5], "big") if len(menu) >= 5 else None

    @property
    def recipe_name(self) -> str | None:
        """Return the name of the selected recipe."""
        # The purpose of the last byte is unknown
        name = self._menu[5:-1].split(b"\0")[0]
        return name.decode("gbk", errors="ignore").replace("\n", " ") or None

    @property
    def favorite(self) -> None:
        """Return None because there is no favorite."""
        return None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["error_code"], FAULTS)

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        temperature: int | None = self.data["temperature"]
        return temperature

    @property
    def power_level(self) -> int | None:
        """Return the current power level (0-99)."""
        # The previous value may be retained afterwards
        level: int | None = 0 if self.is_idle else self.data["power_level"]
        return level

    @property
    def target_temperature(self) -> int | None:
        """Return the target temperature or None if there isn't any."""
        return None if self.is_idle else self.data["target_temperature"] or None

    @property
    def remaining(self) -> int | None:
        """Return the remaining minutes of the recipe or of the timer."""
        if self.is_idle:
            return 0
        # It isn't known what is reported while waiting for a delayed start
        remaining: int | None = (
            None if self.mode == Mode.PRE_COOK else self.data["left_time"]
        )
        return remaining

    @property
    def duration(self) -> int | None:
        """Return the cooking duration in minutes."""
        duration: int | None = self.data["cook_time"]
        return duration

    @property
    def stage(self) -> IhCookerStage | None:
        """Return the current step of the recipe."""
        phase = self.data["phase"]
        return None if phase is None else IhCookerStage(phase)

    @property
    def device_settings(self) -> None:
        """Return None because there are no supported settings."""
        return None


class IhCookerV2(MiotCooker):
    """The chunmi.ihcooker.v2."""

    _supported_models = ["chunmi.ihcooker.v2"]
    # https://home.miot-spec.com/spec/chunmi.ihcooker.v2
    # Never write the property 3.40: It resets the cooker
    _mappings = {
        "chunmi.ihcooker.v2": {
            "left_time": {"siid": 2, "piid": 5},
            "menu": {"siid": 3, "piid": 1},
            "phase": {"siid": 3, "piid": 2},
            "status": {"siid": 3, "piid": 3},
            "cook_time": {"siid": 3, "piid": 4},
            "temperature": {"siid": 3, "piid": 7},
            "target_temperature": {"siid": 3, "piid": 8},
            "power_level": {"siid": 3, "piid": 9},
            "error_code": {"siid": 3, "piid": 13},
            "finish": {"siid": 3, "piid": 27},
            "cancel_cooking": {"siid": 2, "aiid": 2},
        }
    }
    # An unattended induction cooker is dangerous: Heating can't be started
    programs = {}
    profile_class = None
    modes = tuple(dict.fromkeys(MODES.values()))
    stage_names = ()
    errors = (NO_ERROR, *FAULTS.values())
    features = frozenset({Feature.HEATING_DETAILS, Feature.ERROR})

    def status(self) -> IhCookerV2Status:
        """Fetch the state."""
        return IhCookerV2Status(self._get_properties(REQUIRED_PROPERTIES))

    def _send_stop_command(self) -> None:
        """Stop heating."""
        self._call("cancel_cooking")
