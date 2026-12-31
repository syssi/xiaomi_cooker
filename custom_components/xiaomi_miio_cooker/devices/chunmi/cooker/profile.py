"""Cooking profiles of the Xiaomi cookers."""

from binascii import crc_hqx
from datetime import datetime

from miio import DeviceException

MINUTES_PER_DAY = 24 * 60
# The recipes below belong to the other programs of the cooker
FIRST_FAVORITE_ID = 0x0100
CHECKSUM_LENGTH = 2
# Other recipes don't belong to a button of the cooker
LAST_MENU_ID = 4
TEMPORARY_POSITION = 5
# Supported by induction cookers only
POWER_LEVELS = range(1, 100)
TARGET_TEMPERATURES = range(40, 191)
# Values of the heating curve which depend on the hardness of the rice
TASTE_CURVE_POSITIONS = (22, 36, 50, 64, 71)
MODERATE_CURVE = (8, 9, 10, 12, 15)
RIGID_CURVE = (6, 7, 8, 10, 12)


class CookerException(DeviceException):
    """The cooking profile, an option or the response of the cooker is invalid."""


def correct_checksum(profile: str) -> str:
    """Return the profile with a valid checksum."""
    try:
        data = bytes.fromhex(profile)[:-CHECKSUM_LENGTH]
    except ValueError:
        # Malformed profiles are rejected later
        return profile

    checksum = crc_hqx(data, 0).to_bytes(CHECKSUM_LENGTH, "big")
    if bytes.fromhex(profile)[-CHECKSUM_LENGTH:] == checksum:
        return profile
    return (data + checksum).hex()


class CookingProfile:
    """Validate and modify an existing cooking profile."""

    # Supported number of bytes including the checksum
    _lengths: tuple[int, ...]
    # Position of the duration. The other options follow immediately.
    _offset: int

    def __init__(self, profile_hex: str) -> None:
        """Initialize."""
        try:
            data = bytearray.fromhex(profile_hex)
        except ValueError as ex:
            raise CookerException("Invalid cooking profile: Not a hex string") from ex

        if len(data) not in self._lengths:
            raise CookerException(
                f"Invalid cooking profile: Unexpected length of {len(data)} bytes"
            )

        self._data = data[:-CHECKSUM_LENGTH]
        if data[-CHECKSUM_LENGTH:] != self._checksum():
            raise CookerException("Invalid cooking profile: Checksum error")

    def _checksum(self) -> bytes:
        """Return the CRC-16/XMODEM of the profile data."""
        return crc_hqx(self._data, 0).to_bytes(CHECKSUM_LENGTH, "big")

    def _get_minutes(self, position: int) -> int:
        """Return the minutes of an hour and minute pair."""
        return (
            self._data[self._offset + position] * 60
            + self._data[self._offset + position + 1]
        )

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        raise NotImplementedError

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return self._get_minutes(0)

    @property
    def is_duration_adjustable(self) -> bool:
        """Return True if the profile provides a range of durations."""
        return self._get_minutes(2) != self._get_minutes(4)

    @property
    def min_duration(self) -> int:
        """Return the shortest duration in minutes."""
        return self._get_minutes(4)

    @property
    def max_duration(self) -> int:
        """Return the longest duration in minutes."""
        return self._get_minutes(2)

    @property
    def is_schedule_supported(self) -> bool:
        """Return True if the start can be delayed."""
        return True

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return True if the food can be kept warm after cooking."""
        return True

    @property
    def is_taste_supported(self) -> bool:
        """Return True if the hardness of the rice can be changed."""
        return False

    @property
    def power_level(self) -> int | None:
        """Return the power level or None if it can't be changed."""
        return None

    @property
    def target_temperature(self) -> int | None:
        """Return the target temperature or None if it can't be changed."""
        return None

    @property
    def auto_keep_warm(self) -> bool:
        """Return True if auto keep warm is enabled."""
        return bool(self._data[self._offset + 7] & 0x80)

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        raise NotImplementedError

    def set_power_level(self, power_level: int) -> None:
        """Set the power level."""
        raise NotImplementedError

    def set_target_temperature(self, temperature: int) -> None:
        """Set the target temperature."""
        raise NotImplementedError

    def mark_as_favorite(self) -> None:
        """Mark the recipe as favorite."""
        raise NotImplementedError

    def set_duration(self, minutes: int) -> None:
        """Set the cooking duration in minutes."""
        if not self.is_duration_adjustable:
            raise CookerException("The duration of this cooking profile is fixed")

        if not self.min_duration <= minutes <= self.max_duration:
            raise CookerException(
                f"Invalid duration: {minutes}. The cooking profile supports "
                f"{self.min_duration} to {self.max_duration} minutes"
            )

        self._data[self._offset], self._data[self._offset + 1] = divmod(minutes, 60)

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if not 0 <= minutes <= MINUTES_PER_DAY:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                f"Must be between 0 and {MINUTES_PER_DAY} minutes"
            )

        self._write_schedule(minutes, enabled=minutes > 0)

    def _write_schedule(self, minutes: int, enabled: bool) -> None:
        """Write the schedule and keep the auto keep warm flag."""
        hours, minutes = divmod(minutes, 60)
        self._data[self._offset + 6] = (0x80 if enabled else 0x00) | hours
        self._data[self._offset + 7] = (self._data[self._offset + 7] & 0x80) | minutes

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Enable or disable auto keep warm."""
        if enabled:
            self._data[self._offset + 7] |= 0x80
        else:
            self._data[self._offset + 7] &= 0x7F

    def apply_options(
        self,
        duration: int | None = None,
        schedule: int | None = None,
        auto_keep_warm: bool | None = None,
        *,
        now: datetime,
    ) -> None:
        """Modify the profile. Omitted options are left as defined by the profile."""
        # The schedule can depend on the duration
        if duration is not None:
            self.set_duration(duration)
        if schedule is not None:
            self.set_schedule(schedule, now)
        if auto_keep_warm is not None:
            self.set_auto_keep_warm(auto_keep_warm)

    def to_hex(self) -> str:
        """Return the profile including the checksum."""
        return (self._data + self._checksum()).hex()


class MenuProfile(CookingProfile):
    """Cooking profile which contains the position at the menu of the cooker."""

    _offset = 8

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        return int.from_bytes(self._data[3:7], "big")

    def mark_as_temporary(self) -> None:
        """Don't replace the recipe which is stored at the cooker."""
        if self.recipe_id > LAST_MENU_ID:
            self._data[2] = TEMPORARY_POSITION
            self._data[7] &= 0x7F


class ClassicProfile(CookingProfile):
    """Cooking profile of the chunmi.cooker.normal* and chunmi.cooker.press*."""

    soft_curve: tuple[int, ...] = (12, 13, 14, 14, 18)

    _lengths = (114, 121)
    _offset = 3

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        return int.from_bytes(self._data[:2], "big")

    @property
    def is_duration_adjustable(self) -> bool:
        """Return True if the profile provides a range of durations."""
        # The rice programs store the type of rice and the taste instead of the range
        return self.recipe_id not in (1, 2) and super().is_duration_adjustable

    @property
    def is_schedule_supported(self) -> bool:
        """Return True if the start can be delayed."""
        return bool(self._data[2] & 0x40)

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return True if the food can be kept warm after cooking."""
        return bool(self._data[2] & 0x20)

    @property
    def is_taste_supported(self) -> bool:
        """Return True if the hardness of the rice can be changed."""
        return self.recipe_id == 1

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        self._data[7] = hardness
        self._set_taste_curve(hardness)

    def _set_taste_curve(self, hardness: int) -> None:
        """Adjust the heating curve to the hardness of the rice."""
        curve = tuple(self._data[position] for position in TASTE_CURVE_POSITIONS)
        # Other curves, of a custom recipe for example, must be retained
        if curve != MODERATE_CURVE:
            return

        if hardness <= 33:
            curve = self.soft_curve
        elif hardness > 67:
            curve = RIGID_CURVE

        for position, value in zip(TASTE_CURVE_POSITIONS, curve, strict=True):
            self._data[position] = value

    def mark_as_favorite(self) -> None:
        """Mark the recipe as favorite."""
        self._data[2] |= 0x80

    def unmark_as_favorite(self) -> None:
        """Remove the mark unless the recipe belongs to another program."""
        if self.recipe_id >= FIRST_FAVORITE_ID:
            self._data[2] &= 0x7F

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            super().set_schedule(minutes, now)
            return

        if not self.is_schedule_supported:
            raise CookerException("This cooking profile doesn't support a schedule")

        # The cooker expects the time of day at which the meal should be ready
        if not 0 < minutes < MINUTES_PER_DAY - self.duration:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                "The meal must be ready within the next 24 hours"
            )

        ready = now.hour * 60 + now.minute + minutes + self.duration
        self._write_schedule(ready % MINUTES_PER_DAY, enabled=True)

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Enable or disable auto keep warm."""
        if enabled and not self.is_auto_keep_warm_supported:
            raise CookerException("This cooking profile doesn't support auto keep warm")

        super().set_auto_keep_warm(enabled)


class TasteStepsProfile(ClassicProfile):
    """Cooking profile of the models which expect the taste in three steps."""

    soft_curve = (11, 12, 12, 12, 18)

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        # Soft (0), moderate (1) or rigid (2)
        self._data[7] = (hardness > 33) + (hardness > 67)
        self._set_taste_curve(hardness)
