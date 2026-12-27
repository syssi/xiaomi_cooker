"""Settings of the next cooking process."""

from typing import Any

from .cooker_multi import MODEL_MULTI
from .cooking_profile import CookerProfile, CookingProfile, MultiCookerProfile
from .programs import PROGRAMS

# The profiles of the eh1 don't start with the recipe id
MULTI_COOKER_PROGRAMS = {
    1: "fine_rice",
    2: "quick_rice",
    3: "congee",
    4: "keep_warm",
    9: "cake",
}

# Hardness of the rice in percent
TASTES = {"soft": 33, "moderate": 66, "rigid": 100}
DEFAULT_TASTE = "moderate"


def get_program_names(model: str) -> dict[int, str]:
    """Return the names of the programs by recipe id."""
    if model == MODEL_MULTI:
        return MULTI_COOKER_PROGRAMS
    return {
        CookerProfile(profile).recipe_id: program
        for program, profile in PROGRAMS[model].items()
    }


def get_program_name(model: str, recipe_id: int) -> str:
    """Return the name of the program or the recipe id if it's unknown."""
    return get_program_names(model).get(recipe_id, f"Recipe {recipe_id}")


class CookingSettings:
    """Settings which are sent to the cooker as soon as cooking is started."""

    def __init__(self, model: str) -> None:
        """Select the first program."""
        self._profile_class: type[CookingProfile] = (
            MultiCookerProfile if model == MODEL_MULTI else CookerProfile
        )
        self._programs = PROGRAMS[model]
        self.select_program(self.programs[0])

    @property
    def programs(self) -> list[str]:
        """Return the names of the available programs."""
        return list(self._programs)

    def select_program(self, program: str) -> None:
        """Select a program and restore its default settings."""
        self.program = program
        self.profile = self._profile_class(self._programs[program])
        self.auto_keep_warm = self.profile.auto_keep_warm
        self.taste = DEFAULT_TASTE
        self.start_delay = 0
        # None if the duration isn't limited by default
        self.duration: int | None = self.profile.duration or None

    def build_profile(self) -> str:
        """Return the profile including the settings."""
        profile = self._profile_class(self._programs[self.program])
        if self.duration is not None and self.duration != profile.duration:
            profile.set_duration(self.duration)
        if self.start_delay:
            profile.set_schedule(self.start_delay)
        if self.auto_keep_warm != profile.auto_keep_warm:
            profile.set_auto_keep_warm(self.auto_keep_warm)
        if isinstance(profile, CookerProfile) and profile.is_taste_supported:
            profile.set_taste(TASTES[self.taste])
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
