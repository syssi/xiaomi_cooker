"""Common protocol of the chunmi.cooker.normal* and chunmi.cooker.press*."""

import logging

from miio.cooker import Cooker as MiioCooker

from .interface import Cooker
from .profile import ClassicProfile, CookingProfile, correct_checksum

_LOGGER = logging.getLogger(__name__)


class ClassicCooker(Cooker, MiioCooker):
    """Base of all models which use this protocol."""

    profile_class = ClassicProfile

    def parse_profile(self, profile: str) -> CookingProfile:
        """Return the validated profile. A wrong checksum is corrected."""
        corrected = correct_checksum(profile)
        if corrected != profile:
            _LOGGER.warning(
                "The checksum of the cooking profile is invalid and will be corrected. "
                "Please make sure the profile is complete and unaltered"
            )
        return super().parse_profile(corrected)
