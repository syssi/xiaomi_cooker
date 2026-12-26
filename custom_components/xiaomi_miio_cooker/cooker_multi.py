"""Support for the Xiaomi Mi Smart Multi Cooker (chunmi.cooker.eh1).

Backported and adapted from the python-miio master because there is no release
of the library which supports the device.
"""

from binascii import crc_hqx
from collections import defaultdict
from enum import Enum
from typing import Any

from miio import Device
from miio.cooker import CookerException, TemperatureHistory
from miio.device import DeviceStatus

MODEL_MULTI = "chunmi.cooker.eh1"

MAX_SCHEDULE_MINUTES = 24 * 60
PROFILE_LENGTH = 174
CHECKSUM_LENGTH = 2

_BOILING = (
    "Operate at full load to boil rice",
    "Keep heating at high temperature. Let rice to receive thermal energy uniformly.",
)
_SLOW_FIRE = (
    "Cook rice over a slow fire",
    "Keep rice warm uniformly to lock lateral heat inside. So the rice will get gelatinized sufficiently.",
)

COOKING_STAGES = {
    1: (
        "Quickly preheat",
        "Increase temperature in a controlled manner to soften rice",
    ),
    2: (
        "Absorb water at moderate temp.",
        "Increase temperature steadily and let rice absorb enough water to provide full grains and a taste of fragrance and sweetness.",
    ),
    3: _BOILING,
    4: _BOILING,
    5: _BOILING,
    6: _BOILING,
    7: (
        "Ultra high",
        "High-temperature steam generates crystal clear rice grains and saves its original sweet taste.",
    ),
    9: _SLOW_FIRE,
    10: _SLOW_FIRE,
}

COOKING_MENUS = {
    "0000000000000000000000000000000000000001": "Fine Rice",
    "0101000000000000000000000000000000000002": "Quick Rice",
    "0202000000000000000000000000000000000003": "Congee",
    "0303000000000000000000000000000000000004": "Keep warm",
    "0505000000000000000000000000000000000009": "Cake",
}


class OperationModeMultiCooker(Enum):
    """Operation mode enum for MultiCooker."""

    Waiting = 1
    Running = 2
    AutoKeepWarm = 3
    PreCook = 4

    Unknown = "unknown"

    @classmethod
    def _missing_(cls, value):
        """Map all undocumented values to unknown."""
        return cls.Unknown


class MultiCookerProfile:
    """Validate and modify an existing cooking profile."""

    def __init__(self, profile_hex: str) -> None:
        """Initialize."""
        try:
            data = bytearray.fromhex(profile_hex)
        except ValueError as ex:
            raise CookerException("Invalid cooking profile: Not a hex string") from ex

        if len(data) != PROFILE_LENGTH + CHECKSUM_LENGTH:
            raise CookerException(
                f"Invalid cooking profile: Unexpected length of {len(data)} bytes"
            )

        self._data = data[:-CHECKSUM_LENGTH]
        if data[-CHECKSUM_LENGTH:] != self._checksum():
            raise CookerException("Invalid cooking profile: Checksum error")

    def _checksum(self) -> bytes:
        """Return the CRC-16/XMODEM of the profile data."""
        return crc_hqx(self._data, 0).to_bytes(CHECKSUM_LENGTH, "big")

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return self._data[8] * 60 + self._data[9]

    def set_duration(self, minutes: int) -> None:
        """Set the cooking duration in minutes."""
        max_minutes = self._data[10] * 60 + self._data[11]
        min_minutes = self._data[12] * 60 + self._data[13]

        if min_minutes == max_minutes:
            raise CookerException("The duration of this cooking profile is fixed")

        if not min_minutes <= minutes <= max_minutes:
            raise CookerException(
                f"Invalid duration: {minutes}. The cooking profile supports "
                f"{min_minutes} to {max_minutes} minutes"
            )

        self._data[8], self._data[9] = divmod(minutes, 60)

    def set_schedule(self, minutes: int) -> None:
        """Set the schedule time in minutes. Zero disables the schedule."""
        if not 0 <= minutes <= MAX_SCHEDULE_MINUTES:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                f"Must be between 0 and {MAX_SCHEDULE_MINUTES} minutes"
            )

        hours, minutes = divmod(minutes, 60)
        enabled = 0x80 if hours or minutes else 0x00
        self._data[14] = enabled | hours
        # The most significant bit is the auto keep warm flag
        self._data[15] = (self._data[15] & 0x80) | minutes

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Enable or disable auto keep warm."""
        if enabled:
            self._data[15] |= 0x80
        else:
            self._data[15] &= 0x7F

    def to_hex(self) -> str:
        """Return the profile including the checksum."""
        return (self._data + self._checksum()).hex()


class MultiCookerStage(DeviceStatus):
    """Container for the cooking stage of the MultiCooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def state(self) -> int:
        """Return the number of the current stage."""
        return self.data["phase"]

    @property
    def name(self) -> str:
        """Return the name of the current stage."""
        return COOKING_STAGES.get(self.state, ("Unknown stage", ""))[0]

    @property
    def description(self) -> str:
        """Return the description of the current stage."""
        return COOKING_STAGES.get(self.state, ("Unknown stage", ""))[1]

    @property
    def rice_id(self) -> Any:
        """Return the rice id."""
        return self.data["rice"]

    @property
    def taste(self) -> Any:
        """Return the taste id."""
        return self.data["taste"]


class MultiCookerStatus(DeviceStatus):
    """Container for status reports for MultiCooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> OperationModeMultiCooker:
        """Return the current operation mode."""
        return OperationModeMultiCooker(self.data["status"])

    @property
    def menu(self) -> str:
        """Return the name of the selected menu."""
        return COOKING_MENUS.get(self.data["menu"], "Unknown menu")

    @property
    def stage(self) -> MultiCookerStage:
        """Return the current cooking stage."""
        return MultiCookerStage(self.data)

    @property
    def temperature(self) -> int:
        """Return the current temperature, if idle."""
        return self.data["temp"]

    @property
    def remaining(self) -> int:
        """Return the remaining minutes including the optional precook phase."""
        if self.mode == OperationModeMultiCooker.PreCook:
            return int(self.data["t_pre"])
        if self.mode == OperationModeMultiCooker.Running:
            return int(self.data["t_left"] / 60)

        return 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes without the precook phase."""
        return int(self.data["t_cook"])

    @property
    def keep_warm(self) -> bool:
        """Return True if keep warm after cooking is enabled."""
        return self.data["akw"] == 1

    @property
    def favorite(self) -> Any:
        """Return the favored recipe id."""
        return self.data["favs"]


class MultiCooker(Device):
    """Main class representing the multi cooker (chunmi.cooker.eh1)."""

    _supported_models = [MODEL_MULTI]

    def status(self) -> MultiCookerStatus:
        """Retrieve properties."""
        properties = [
            "status",
            "phase",
            "menu",
            "t_cook",
            "t_left",
            "t_pre",
            "t_kw",
            "taste",
            "temp",
            "rice",
            "favs",
            "akw",
            "t_start",
            "t_finish",
            "version",
            "setting",
            "code",
            "en_warm",
            "t_congee",
            "t_love",
            "boil",
        ]

        # The device must be asked for each property separately
        values = {prop: self.send("get_prop", [prop])[0] for prop in properties}

        return MultiCookerStatus(defaultdict(lambda: None, values))

    def start(
        self,
        profile: str,
        duration: int | None = None,
        schedule: int | None = None,
        auto_keep_warm: bool | None = None,
    ) -> None:
        """Start cooking a profile. Omitted options are left as defined by the profile."""
        cooker_profile = MultiCookerProfile(profile)

        if duration is not None:
            cooker_profile.set_duration(duration)
        if schedule is not None:
            cooker_profile.set_schedule(schedule)
        if auto_keep_warm is not None:
            cooker_profile.set_auto_keep_warm(auto_keep_warm)

        self.send("set_start", [cooker_profile.to_hex()])

    def stop(self) -> None:
        """Stop cooking."""
        self.send("cancel_cooking", [])

    def get_temperature_history(self) -> TemperatureHistory:
        """Retrieve the temperature history. Only available while cooking."""
        return TemperatureHistory(self.send("get_temp_history")[0])
