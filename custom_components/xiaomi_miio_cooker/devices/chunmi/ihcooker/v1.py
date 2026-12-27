"""Support for the Xiaomi Mi Induction Cooker (chunmi.ihcooker.v1).

The device is a hob: heating starts immediately and must not be left unattended. The
provided programs are limited by time and temperature.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from miio import DeviceException
from miio.device import DeviceStatus

from ..cooker.interface import ACTIVE_MODES, PAUSED_MODES, Cooker, Feature, Mode
from ..cooker.profile import (
    POWER_LEVELS,
    TARGET_TEMPERATURES,
    CookerException,
    CookingProfile,
)

MODES: dict[str, str] = {
    "waiting": Mode.WAITING,
    "running": Mode.RUNNING,
    # A timer which was set at the device is running
    "timing": Mode.TIMING,
    "pause": Mode.PAUSE,
    "pause_time": Mode.PAUSE_TIME,
    "finish": "Finish",
    "error": "Error",
    "shutdown": "Shutdown",
}

IDLE_MODES = ("waiting", "finish", "shutdown")
TIMER_MODES = ("timing", "pause_time")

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


@dataclass(frozen=True)
class IhCookerV1Settings:
    """Settings which are stored at the device."""

    # Keep the Wi-Fi light on while the device is switched off
    wifi_light: bool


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
        self._settings = values[6] if len(values) > 6 else None
        self._play = values[7] if len(values) > 7 else ""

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
    def recipe_name(self) -> str | None:
        """Return the name which is shown at the device. It may be truncated."""
        name = bytes.fromhex(self._menu)[1:13].split(b"\0")[0]
        return name.decode("gbk", errors="ignore").replace("\n", " ") or None

    @property
    def error(self) -> str:
        """Return the reason of a failure or the reported code if it's unknown."""
        if self._func != "error":
            return "none"
        return ERRORS.get(self._action.lower(), f"Error {self._action}")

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

    @property
    def power_level(self) -> int | None:
        """Return the current power level (0-99)."""
        # The previous value may be retained afterwards
        return 0 if self.is_idle else self._get_action(2)

    @property
    def target_temperature(self) -> int | None:
        """Return the target temperature or None if the power level is fixed."""
        mode = self._get_action(3)
        if self.is_idle or mode is None or not mode & TEMPERATURE_CONTROL:
            return None
        return self._get_action(4)

    def _get_play(self, index: int) -> int | None:
        """Return a measured value, 0000e60a0017130f00 for example."""
        if len(self._play) != 18:
            return None
        return bytes.fromhex(self._play)[index]

    @property
    def voltage(self) -> int | None:
        """Return the mains voltage."""
        return self._get_play(2)

    @property
    def electronics_temperature(self) -> int | None:
        """Return the temperature of the electronics."""
        return self._get_play(5)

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
    def device_settings(self) -> IhCookerV1Settings | None:
        """Return the settings or None if they aren't reported."""
        if self._settings is None:
            return None
        return IhCookerV1Settings(wifi_light=self._settings.endswith("1"))


class IhCookerV1Profile(CookingProfile):
    """Recipe of the chunmi.ihcooker.v1.

    It consists of a header and 15 steps of 8 bytes: mode, hours, minutes, threshold,
    target temperature, power level and two unknown values.
    """

    _lengths = (179,)
    _offset = 22
    # The first step heats up if the second one keeps the temperature
    _step = 38
    _step_length = 8

    def __init__(self, profile_hex: str) -> None:
        """Initialize."""
        super().__init__(profile_hex)
        if self._data[:2] != b"":
            raise CookerException("Invalid cooking profile: Made for another model")
        if 1 <= self._data[2] <= 8:
            raise CookerException(
                "Invalid cooking profile: A recipe stored at the cooker would be used"
            )

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        return int.from_bytes(self._data[17:21], "big")

    @property
    def _main_step(self) -> int:
        """Return the position of the step which takes the selected duration."""
        second = self._step + self._step_length
        return second if self._data[second] & TEMPERATURE_CONTROL else self._step

    @property
    def _has_single_step(self) -> bool:
        """Return True unless the duration is made up of multiple steps."""
        hours, minutes = self._data[self._main_step + 1 : self._main_step + 3]
        return (hours & 0x7F) * 60 + minutes == self.duration

    @property
    def is_duration_adjustable(self) -> bool:
        """Return True if there is a range and a single step."""
        return self._has_single_step and super().is_duration_adjustable

    @property
    def _is_temperature_controlled(self) -> bool:
        """Return True if the main step controls the temperature."""
        return bool(self._data[self._main_step] & TEMPERATURE_CONTROL)

    @property
    def power_level(self) -> int | None:
        """Return the power level or None if it can't be changed."""
        if not self._has_single_step or self._is_temperature_controlled:
            return None
        return self._data[self._step + 5]

    @property
    def target_temperature(self) -> int | None:
        """Return the target temperature or None if it can't be changed."""
        if not self._has_single_step or not self._is_temperature_controlled:
            return None
        return self._data[self._main_step + 4]

    @property
    def is_schedule_supported(self) -> bool:
        """Return False because heating must not start unattended."""
        return False

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return False because there is a separate program."""
        return False

    def set_duration(self, minutes: int) -> None:
        """Set the duration of the recipe and of its main step in minutes."""
        super().set_duration(minutes)
        hours, minutes = divmod(minutes, 60)
        position = self._main_step
        self._data[position + 1 : position + 3] = bytes((0x80 | hours, minutes))

    def set_power_level(self, power_level: int) -> None:
        """Set the power level."""
        if self.power_level is None:
            raise CookerException("The power level of this recipe is fixed")
        if power_level not in POWER_LEVELS:
            raise CookerException(f"Invalid power level: {power_level}")
        self._data[self._step + 5] = power_level

    def set_target_temperature(self, temperature: int) -> None:
        """Set the target temperature of heating up and of keeping it."""
        if self.target_temperature is None:
            raise CookerException("The target temperature of this recipe is fixed")
        if temperature not in TARGET_TEMPERATURES:
            raise CookerException(f"Invalid target temperature: {temperature}")
        if self._main_step != self._step:
            # The next step begins as soon as the temperature is reached
            self._data[self._step + 3] = temperature
            self._data[self._step + 4] = temperature
        self._data[self._main_step + 4] = temperature

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Reject a delayed start."""
        if minutes:
            raise CookerException("This cooker doesn't support a schedule")

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Reject keeping warm afterwards."""
        if enabled:
            raise CookerException("This cooker doesn't support auto keep warm")


class IhCookerV1(Cooker):
    """The chunmi.ihcooker.v1."""

    _supported_models = ["chunmi.ihcooker.v1"]
    profile_class = IhCookerV1Profile
    features = frozenset({Feature.INDUCTION_COOKER})
    programs = {
        "simmer": "03010953696d6d657200000000000000000000ff0121010004000001000001000000000000001a802d5a5a2d1414088100e65a011414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b9371414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b900141400ffffd2b9001414000000000000000000000000000000000000000e6f",
        "keep_warm": "0301094b6565700a7761726d00000000000000ff0221010004000001000001000000000000001a802d3c3c2d1414088100e63c011414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b9371414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b900141400ffffd2b900141400000000000000000000000000000000000000c9d2",
        "low_heat": "0301094c6f770a686561740000000000000000ff0321001e010000010000010000000000000000801ed2c8141414008000d2b9011414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b9371414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b900141400ffffd2b900141400000000000000000000000000000000000000af87",
        "medium_heat": "0301094d656469756d0a686561740000000000ff042100140100000100000100000000000000008014d2c8321414008000d2b9011414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b9371414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b900141400ffffd2b900141400000000000000000000000000000000000000cf6a",
        "high_heat": "030109486967680a6865617400000000000000ff0521000a010000010000010000000000000000800ad2c8501414008000d2b9011414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b95a1414008000d2b9371414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b9001414008000d2b900141400ffffd2b900141400000000000000000000000000000000000000794d",
    }

    def status(self) -> IhCookerV1Status:
        """Fetch the state."""
        return IhCookerV1Status(self.send("get_prop", ["all"]))

    def start(self, profile: str) -> None:
        """Start heating if the cooker is idle."""
        # All commands are confirmed but ignored if they don't suit the state
        status = self.status()
        if not status.is_idle:
            raise CookerException(f"The cooker isn't ready: {status.mode}")
        super().start(profile)

    def pause(self) -> None:
        """Pause heating or the timer."""
        if (mode := self.status().mode) not in ACTIVE_MODES:
            raise CookerException(f"The cooker isn't heating: {mode}")
        self.send("set_func", ["pause030301"])

    def resume(self) -> None:
        """Continue heating or the timer."""
        if (mode := self.status().mode) not in PAUSED_MODES:
            raise CookerException(f"The cooker isn't paused: {mode}")
        self.send("set_func", ["run030301"])

    def _send_stop_command(self) -> None:
        """Stop cooking. The last two digits identify the model."""
        self.send("set_func", ["end030301"])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the Wi-Fi light which is the only setting."""
        self.send("set_wifi_state", [f"0301{value:02d}"])
