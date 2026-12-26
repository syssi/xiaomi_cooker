"""Support for the Xiaomi Mi Smart Multi Cooker (chunmi.cooker.eh1).

Backported and adapted from the python-miio master because there is no release
of the library which supports the device.
"""

from collections import defaultdict
from enum import Enum
from typing import Any

from miio import Device
from miio.cooker import TemperatureHistory
from miio.device import DeviceStatus

from .cooking_profile import MultiCookerProfile

MODEL_MULTI = "chunmi.cooker.eh1"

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
        cooker_profile.apply_options(duration, schedule, auto_keep_warm)
        self.send("set_start", [cooker_profile.to_hex()])

    def stop(self) -> None:
        """Stop cooking."""
        self.send("cancel_cooking", [])

    def get_temperature_history(self) -> TemperatureHistory:
        """Retrieve the temperature history. Only available while cooking."""
        return TemperatureHistory(self.send("get_temp_history")[0])
