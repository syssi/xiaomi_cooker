"""Settings of the next cooking process."""

from typing import Any

from homeassistant.util import dt as dt_util

from .devices.chunmi.cooker.interface import Cooker
from .devices.chunmi.cooker.profile import POWER_LEVELS, TARGET_TEMPERATURES

# Hardness of the rice in percent
TASTES = {"soft": 33, "moderate": 66, "rigid": 100}
DEFAULT_TASTE = "moderate"


class CookingSettings:
    """Settings which are sent to the cooker as soon as cooking is started."""

    def __init__(self, cooker: Cooker) -> None:
        """Select the first program. The settings aren't used if there is none."""
        self._cooker = cooker
        self._programs = cooker.programs
        if self._programs:
            self.select_program(self.programs[0])

    @property
    def programs(self) -> list[str]:
        """Return the names of the available programs."""
        return list(self._programs)

    def select_program(self, program: str) -> None:
        """Select a program and restore its default settings."""
        self.program = program
        self.profile = self._cooker.parse_profile(self._programs[program])
        self.auto_keep_warm = self.profile.auto_keep_warm
        self.taste = DEFAULT_TASTE
        self.start_delay = 0
        # None if the duration isn't limited by default
        self.duration: int | None = self.profile.duration or None
        # None if the program doesn't support it
        self.power_level = self.profile.power_level
        self.target_temperature = self.profile.target_temperature

    def build_profile(self) -> str:
        """Return the profile including the settings."""
        profile = self._cooker.parse_profile(self._programs[self.program])
        if self.duration is not None and self.duration != profile.duration:
            profile.set_duration(self.duration)
        if self.start_delay:
            profile.set_schedule(self.start_delay, dt_util.now())
        if self.auto_keep_warm != profile.auto_keep_warm:
            profile.set_auto_keep_warm(self.auto_keep_warm)
        if profile.is_taste_supported:
            profile.set_taste(TASTES[self.taste])
        if self.power_level is not None:
            profile.set_power_level(self.power_level)
        if self.target_temperature is not None:
            profile.set_target_temperature(self.target_temperature)
        return profile.to_hex()

    def as_dict(self) -> dict[str, Any]:
        """Return the settings to be restored after a restart.

        The start delay is omitted to never delay the next start unexpectedly.
        """
        return {
            "program": self.program,
            "duration": self.duration,
            "auto_keep_warm": self.auto_keep_warm,
            "taste": self.taste,
            "power_level": self.power_level,
            "target_temperature": self.target_temperature,
        }

    def restore(self, data: dict[str, Any]) -> None:
        """Restore the settings and skip the ones which aren't supported anymore."""
        if data.get("program") not in self._programs:
            return

        self.select_program(data["program"])
        profile = self.profile
        duration = data.get("duration")
        if (
            profile.is_duration_adjustable
            and isinstance(duration, int)
            and profile.min_duration <= duration <= profile.max_duration
        ):
            self.duration = duration
        if profile.is_auto_keep_warm_supported:
            self.auto_keep_warm = bool(data.get("auto_keep_warm", self.auto_keep_warm))
        if data.get("taste") in TASTES:
            self.taste = data["taste"]
        if profile.power_level is not None and data.get("power_level") in POWER_LEVELS:
            self.power_level = data["power_level"]
        if (
            profile.target_temperature is not None
            and data.get("target_temperature") in TARGET_TEMPERATURES
        ):
            self.target_temperature = data["target_temperature"]
