"""Interface of the cookers which is used by Home Assistant."""

from enum import StrEnum
from functools import cached_property
from typing import Any, Protocol

from miio import Device

from .device_settings import DeviceSettings
from .profile import CookingProfile


class Mode(StrEnum):
    """Operation modes of all cookers. Some models report additional ones."""

    WAITING = "Waiting"
    PRE_COOK = "PreCook"
    RUNNING = "Running"
    AUTO_KEEP_WARM = "AutoKeepWarm"


class CookingStage(Protocol):
    """Current stage of the cooking process."""

    @property
    def state(self) -> int:
        """Return the number of the stage."""

    @property
    def name(self) -> str:
        """Return the name of the stage."""

    @property
    def description(self) -> str:
        """Return the description of the stage."""

    @property
    def rice_id(self) -> int:
        """Return the id of the rice."""

    @property
    def taste(self) -> int:
        """Return the taste."""

    @property
    def taste_phase(self) -> int | None:
        """Return the taste in three steps."""


class CookerStatus(Protocol):
    """State of a cooker."""

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported text if it's unknown."""

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""

    @property
    def is_temperature_history_available(self) -> bool:
        """Return True if the cooker records the temperature."""

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""

    @property
    def favorite(self) -> Any:
        """Return the recipe id of the favorite."""

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""

    @property
    def remaining(self) -> int:
        """Return the remaining minutes."""

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""

    @property
    def stage(self) -> CookingStage | None:
        """Return the current cooking stage."""

    @property
    def device_settings(self) -> DeviceSettings | None:
        """Return the settings stored at the cooker."""


class Cooker(Device):
    """Common part of all cookers."""

    # Profiles of the provided programs by name
    programs: dict[str, str]
    profile_class: type[CookingProfile]

    @cached_property
    def program_names(self) -> dict[int, str]:
        """Return the names of the programs by recipe id."""
        return {
            self.profile_class(profile).recipe_id: program
            for program, profile in self.programs.items()
        }

    def get_program_name(self, recipe_id: int) -> str:
        """Return the name of the program or the recipe id if it's unknown."""
        return self.program_names.get(recipe_id, f"Recipe {recipe_id}")

    def parse_profile(self, profile: str) -> CookingProfile:
        """Return the validated profile."""
        return self.profile_class(profile)

    def status(self) -> CookerStatus:
        """Fetch the state."""
        raise NotImplementedError

    def get_temperature_history(self) -> list[int]:
        """Fetch the temperatures of the current cooking process."""
        # The value 0xAA marks the beginning of the next cooking stage
        history = self.send("get_temp_history")[0]
        if len(history) % 2:
            return []
        return [value for value in bytes.fromhex(history) if value != 0xAA]

    def start(self, profile: str) -> None:
        """Start cooking a profile."""
        self.send("set_start", [profile])

    def stop(self) -> None:
        """Stop cooking."""
        raise NotImplementedError

    def set_favorite(self, profile: CookingProfile) -> None:
        """Assign a profile to the favorite button. Cooking isn't started."""
        raise NotImplementedError

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change a single setting which is stored at the cooker."""
        raise NotImplementedError
