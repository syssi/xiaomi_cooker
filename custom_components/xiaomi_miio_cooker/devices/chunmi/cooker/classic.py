"""Common protocol of the chunmi.cooker.normal* and chunmi.cooker.press*."""

from collections import defaultdict
from dataclasses import replace
import logging
from typing import Any

from miio import DeviceException
from miio.device import DeviceStatus

from .device_settings import DeviceSettings
from .errors import ERRORS, NO_ERROR, get_error
from .interface import Cooker, Feature, Mode
from .profile import (
    MINUTES_PER_DAY,
    ClassicProfile,
    CookingProfile,
    correct_checksum,
)
from .stages import COOKING_STAGES

_LOGGER = logging.getLogger(__name__)

# The order of the values reported by the cooker
PROPERTIES = (
    "func",
    "menu",
    "stage",
    "temp",
    "t_func",
    "t_precook",
    "t_cook",
    "setting",
    "delay",
    "version",
    "favorite",
    "custom",
)

MODES: dict[str, str] = {
    "waiting": Mode.WAITING,
    "precook": Mode.PRE_COOK,
    "running": Mode.RUNNING,
    "autokeepwarm": Mode.AUTO_KEEP_WARM,
    # The clock, the start time and the duration are adjusted at the device
    "set01": Mode.ADJUSTING,
    "set02": Mode.ADJUSTING,
    "set03": Mode.ADJUSTING,
    # Candidates which were never observed
    "cooking": Mode.COOKING,
    "finish": Mode.FINISHED,
    "finisha": Mode.FINISH_A,
    "keepwarm": Mode.KEEP_WARM,
    "keep_temp": Mode.KEEP_TEMP,
    "notice": Mode.NOTICE,
    "offline": Mode.OFFLINE,
    "online": Mode.ONLINE,
    "resume": Mode.RESUME,
    "resumep": Mode.RESUME_P,
    "start": Mode.START,
    "startp": Mode.START_P,
    "cancel": Mode.CANCEL,
}

# Position of the current temperature within the custom property
CUSTOM_TEMPERATURE = 14


class ClassicStage(DeviceStatus):
    """Cooking stage, 0a000064ff for example."""

    def __init__(self, stage: str) -> None:
        """Initialize."""
        self._stage = stage

    @property
    def state(self) -> int:
        """Return the number of the stage."""
        return int(self._stage[:2], 16)

    @property
    def name(self) -> str | None:
        """Return the name of the stage or None if it's unknown."""
        return COOKING_STAGES.get(self.state)

    @property
    def rice_id(self) -> int:
        """Return the id of the rice."""
        return int(self._stage[2:6], 16)

    @property
    def taste(self) -> int:
        """Return the hardness of the rice in percent or in three steps."""
        return int(self._stage[6:8], 16)

    @property
    def taste_phase(self) -> int:
        """Return soft (0), moderate (1) or rigid (2)."""
        # Some models use the steps 0 to 2 instead of percent
        if self.taste <= 2:
            return self.taste
        return (self.taste > 33) + (self.taste > 67)


class ClassicStatus(DeviceStatus):
    """State of the cooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported text if it's unknown."""
        return MODES.get(self.data["func"], str(self.data["func"]))

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.mode in (Mode.WAITING, Mode.ADJUSTING)

    @property
    def is_temperature_history_available(self) -> bool:
        """Return True if the cooker records the temperature."""
        return self.mode in (Mode.RUNNING, Mode.AUTO_KEEP_WARM)

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        return int(self.data["menu"], 16)

    @property
    def favorite(self) -> int:
        """Return the recipe id of the favorite."""
        return int(self.data["favorite"], 16)

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        temperature = self.data["temp"]
        if len(temperature) == 2 and temperature.isdigit():
            return int(temperature)

        # The property contains the start and end time while cooking and afterwards.
        # The custom property of some models is shorter.
        custom = self.data["custom"]
        if len(custom) > 2 * CUSTOM_TEMPERATURE + 3:
            return bytes.fromhex(custom)[CUSTOM_TEMPERATURE]
        return None

    @property
    def remaining(self) -> int | None:
        """Return the minutes until the meal is ready including the start delay."""
        # The times aren't valid yet right after a delayed start
        if self.data["stage"] == "precook":
            return None
        if self.mode == Mode.PRE_COOK:
            # Both are minutes since midnight
            ready, now = int(self.data["t_precook"]), int(self.data["t_func"])
            return (ready - now) % MINUTES_PER_DAY
        # The elapsed time or the duration of the program is reported otherwise
        return int(self.data["t_func"]) if self.mode == Mode.RUNNING else 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return int(self.data["t_cook"])

    @property
    def stage(self) -> ClassicStage | None:
        """Return the current cooking stage."""
        stage = self.data["stage"]
        return ClassicStage(stage) if len(stage) == 10 else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        # The number replaces the cooking stage
        code = self.data["stage"] if self.data["func"] == "error" else 0
        return get_error(code, ERRORS)

    @property
    def device_settings(self) -> DeviceSettings | None:
        """Return the settings stored at the cooker or None if they are malformed."""
        try:
            return self.decode_device_settings()
        except DeviceException:
            return None

    def decode_device_settings(self) -> DeviceSettings:
        """Return the settings stored at the cooker."""
        return DeviceSettings.from_properties(self.data["setting"], self.data["delay"])


class ClassicCooker(Cooker):
    """Base of all models which use this protocol."""

    profile_class = ClassicProfile
    errors = (NO_ERROR, *ERRORS.values())
    modes = (
        Mode.WAITING,
        Mode.PRE_COOK,
        Mode.RUNNING,
        Mode.AUTO_KEEP_WARM,
        Mode.ADJUSTING,
    )
    stage_names = tuple(COOKING_STAGES.values())
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.FAVORITE,
            Feature.SHOW_FAVORITE,
            Feature.TASTE,
            Feature.DEVICE_SETTINGS,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    # First firmware version of the microcontroller which should receive the current
    # stop command. Older versions may ignore it and need the former one. None if no
    # such version is known.
    min_mcu_firmware_of_current_stop_command: int | None = None

    def parse_profile(self, profile: str) -> CookingProfile:
        """Return the validated profile. A wrong checksum is corrected."""
        corrected = correct_checksum(profile)
        if corrected != profile:
            _LOGGER.warning(
                "The checksum of the cooking profile is invalid and will be corrected. "
                "Please make sure the profile is complete and unaltered"
            )
        return super().parse_profile(corrected)

    def status(self) -> ClassicStatus:
        """Fetch the state."""
        # Some models don't support a list of properties
        values = self.send("get_prop", ["all"])
        return ClassicStatus(
            defaultdict(lambda: None, zip(PROPERTIES, values, strict=False))
        )

    @property
    def _is_former_stop_command_required(self) -> bool:
        """Return True if the firmware may not support the current stop command."""
        if self.min_mcu_firmware_of_current_stop_command is None:
            return False
        try:
            version = int(self.mcu_firmware_version or "")
        except ValueError:
            # Unknown version: The former command is understood by more versions
            return True
        return version < self.min_mcu_firmware_of_current_stop_command

    def _send_stop_command(self) -> None:
        """Send the command which is supported by the firmware version."""
        is_former = self._is_former_stop_command_required
        self.send("set_func", ["end" if is_former else "end02"])

    def start(self, profile: str) -> None:
        """Start cooking a profile. The favorite of the cooker is retained."""
        parsed = ClassicProfile(profile)
        # The cooker replaces its favorite by a marked recipe as soon as it's started
        parsed.unmark_as_favorite()
        super().start(parsed.to_hex())

    def set_favorite(self, profile: CookingProfile) -> None:
        """Store a profile as favorite. Cooking isn't started."""
        profile.mark_as_favorite()
        self.send("set_menu", [profile.to_hex()])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change a single setting which is stored at the cooker.

        The cooker accepts all settings at once only. The current ones are fetched to
        keep changes which were made in the meantime.
        """
        changes: dict[str, Any] = {key: value}
        settings = replace(self.status().decode_device_settings(), **changes)
        self.send("set_interaction", [settings.to_parameter()])
