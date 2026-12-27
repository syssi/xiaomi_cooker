"""Interface of the cookers which is used by Home Assistant."""

from functools import cached_property

from miio import Device

from .profile import CookingProfile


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
