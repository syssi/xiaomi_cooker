"""Interface of the cookers which is used by Home Assistant."""

from datetime import datetime
from enum import Enum, StrEnum, auto
import logging
import time
from typing import Any, Protocol

from miio import DeviceError
from propcache.api import cached_property

from ...connection import Device
from .profile import CookerException, CookingProfile, correct_checksum

_LOGGER = logging.getLogger(__name__)

# A cooker which was started less than two seconds ago confirms the stop command but
# continues cooking
MIN_SECONDS_BETWEEN_START_AND_STOP = 3


class Feature(Enum):
    """Optional features of a cooker."""

    # Start recipes of the user
    OWN_RECIPES = auto()
    # Store a program as favorite
    FAVORITE = auto()
    # Report the recipe id of the favorite
    SHOW_FAVORITE = auto()
    # Select the hardness of the rice
    TASTE = auto()
    # Display timeout and lid settings which are stored at the cooker
    DEVICE_SETTINGS = auto()
    # Keep the display switched on, stored at the cooker
    DISPLAY_ALWAYS_ON = auto()
    CLOCK = auto()
    # Silence the repeated reminder tone
    SILENCE_REMINDER = auto()
    # Heating can be controlled: power level, target temperature, Wi-Fi light, pause and
    # resume. Reports the voltage and the temperature of the electronics. Neither a
    # delayed start nor auto keep warm.
    INDUCTION_COOKER = auto()
    # Report the name of the recipe, the power level and the target temperature
    HEATING_DETAILS = auto()
    # Report the reason of a failure
    ERROR = auto()
    PRESSURE = auto()
    # Report whether the lid is open
    LID = auto()
    # Report whether the lid is locked
    LID_LOCK = auto()
    # Report the remaining rice and reminders
    RICE_BOX = auto()


class Mode(StrEnum):
    """Operation modes of all cookers. The texts are part of the translations."""

    WAITING = "waiting"
    PRE_COOK = "pre_cook"
    RUNNING = "running"
    AUTO_KEEP_WARM = "auto_keep_warm"
    FINISHED = "finished"
    ERROR = "error"
    # The clock, the start time or the duration is adjusted at the device
    ADJUSTING = "adjusting"
    UPDATING = "updating"
    SHUTDOWN = "shutdown"
    # Induction cookers only. The first and the last one refer to a running timer.
    TIMING = "timing"
    PAUSE = "pause"
    PAUSE_TIME = "pause_time"
    # The recipe waits until the user has added ingredients
    ADD_INGREDIENTS = "add_ingredients"
    # Pressure cookers only
    LID_UNLOCKED = "lid_unlocked"
    PRESSURIZED = "pressurized"
    # Cooking robot only
    CLEANING = "cleaning"
    DISINFECTING = "disinfecting"
    EMPTYING_RICE_BOX = "emptying_rice_box"
    # Candidates of the classic protocol which were never observed
    COOKING = "cooking"
    FINISH_A = "finish_a"
    KEEP_WARM = "keep_warm"
    KEEP_TEMP = "keep_temp"
    NOTICE = "notice"
    OFFLINE = "offline"
    ONLINE = "online"
    RESUME = "resume"
    RESUME_P = "resume_p"
    START = "start"
    START_P = "start_p"
    CANCEL = "cancel"


ACTIVE_MODES = (Mode.RUNNING, Mode.TIMING)
PAUSED_MODES = (Mode.PAUSE, Mode.PAUSE_TIME)


class CookingStage(Protocol):
    """Current stage of the cooking process."""

    @property
    def state(self) -> int | None:
        """Return the number of the stage or None if it's unknown."""

    @property
    def name(self) -> str | None:
        """Return the name of the stage or None if it's unknown."""

    @property
    def rice_id(self) -> int | None:
        """Return the id of the rice."""

    @property
    def taste(self) -> int | None:
        """Return the taste."""

    @property
    def taste_phase(self) -> int | None:
        """Return the taste in three steps."""


class CookerStatus(Protocol):
    """State of a cooker."""

    @property
    def mode(self) -> str | None:
        """Return the operation mode, the reported value or None if it's unknown."""

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""

    @property
    def is_temperature_history_available(self) -> bool:
        """Return True if the cooker records the temperature."""

    @property
    def program_id(self) -> int | None:
        """Return the recipe id of the selected program or None if it's unknown."""

    @property
    def favorite(self) -> Any:
        """Return the recipe id of the favorite or None if there is none."""

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""

    @property
    def remaining(self) -> int | None:
        """Return the remaining minutes or None if they are unknown."""

    @property
    def duration(self) -> int | None:
        """Return the cooking duration in minutes or None if it's unknown."""

    @property
    def stage(self) -> CookingStage | None:
        """Return the current cooking stage."""

    @property
    def device_settings(self) -> Any:
        """Return the settings stored at the cooker."""


class Cooker(Device):
    """Common part of all cookers."""

    # Profiles of the provided programs by name. Cooking can't be started by Home
    # Assistant if there are none.
    programs: dict[str, str] = {}
    # None if the format of the profiles is unknown
    profile_class: type[CookingProfile] | None = None
    # True if a wrong checksum of a profile is corrected instead of rejected
    is_checksum_corrected = False
    features: frozenset[Feature] = frozenset()
    # Modes which are expected to be reported
    modes: tuple[str, ...] = ()
    # Known failures and reminders. Other numbers are reported, too.
    errors: tuple[str, ...] = ()
    reminders: tuple[str, ...] = ()
    # Names of all stages which can be reported. Empty if they are unknown.
    stage_names: tuple[str, ...] = ()

    # Must be provided by the user of the class if it's known
    mcu_firmware_version: str | None = None
    _last_start: float | None = None

    @cached_property
    def program_names(self) -> dict[int, str]:
        """Return the names of the programs by recipe id."""
        names: dict[int, str] = {}
        for program, profile in self.programs.items():
            # The provided programs come first and keep their ids
            names.setdefault(self.parse_profile(profile).recipe_id, program)
        return names

    def add_programs(self, programs: dict[str, str]) -> None:
        """Add recipes of the user. The provided programs can't be replaced."""
        self.programs = {
            **self.programs,
            **{
                name: profile
                for name, profile in programs.items()
                if name not in self.programs
            },
        }

    def get_program_name(self, recipe_id: int) -> str:
        """Return the name of the program or the recipe id if it's unknown."""
        return self.program_names.get(recipe_id, f"Recipe {recipe_id}")

    def parse_profile(self, profile: str) -> CookingProfile:
        """Return the validated profile."""
        if self.profile_class is None:
            raise CookerException("Cooking profiles aren't supported by this model")
        if self.is_checksum_corrected:
            corrected = correct_checksum(profile)
            if corrected != profile:
                _LOGGER.warning(
                    "The checksum of the cooking profile is invalid and will be "
                    "corrected. Please make sure the profile is complete and unaltered"
                )
            profile = corrected
        return self.profile_class(profile)

    def status(self) -> CookerStatus:
        """Fetch the state."""
        raise NotImplementedError

    def _get_optional_property(self, name: str, command: str = "get_prop") -> Any:
        """Fetch a single property. None if the cooker doesn't know it."""
        try:
            values = self.send(command, [name])
        except DeviceError:
            return None
        return values[0] if values else None

    def get_temperature_history(self) -> list[int]:
        """Fetch the temperatures of the current cooking process."""
        # The value 0xAA marks the beginning of the next cooking stage
        history = self.send("get_temp_history")[0]
        if len(history) % 2:
            return []
        return [value for value in bytes.fromhex(history) if value != 0xAA]

    def start(self, profile: str) -> None:
        """Start cooking a profile."""
        try:
            self._send_start_command(profile)
        finally:
            # The cooker may have been started even if the response is missing
            self._last_start = time.monotonic()

    def _send_start_command(self, profile: str) -> None:
        """Send the command which is used by the most models."""
        self.send("set_start", [profile])

    def stop(self) -> None:
        """Stop cooking as soon as possible."""
        if self._last_start is not None:
            elapsed = time.monotonic() - self._last_start
            if elapsed < MIN_SECONDS_BETWEEN_START_AND_STOP:
                time.sleep(MIN_SECONDS_BETWEEN_START_AND_STOP - elapsed)
        self._send_stop_command()

    def _send_stop_command(self) -> None:
        """Send the command of the model."""
        raise NotImplementedError

    def pause(self) -> None:
        """Pause heating."""
        raise NotImplementedError

    def resume(self) -> None:
        """Continue heating."""
        raise NotImplementedError

    def set_favorite(self, profile: CookingProfile) -> None:
        """Store a profile as favorite. Cooking isn't started."""
        raise NotImplementedError

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change a single setting which is stored at the cooker."""
        raise NotImplementedError

    def set_clock(self, now: datetime) -> None:
        """Set the clock of the cooker."""
        raise NotImplementedError

    def silence_reminder(self) -> None:
        """Silence the repeated reminder tone."""
        raise NotImplementedError
