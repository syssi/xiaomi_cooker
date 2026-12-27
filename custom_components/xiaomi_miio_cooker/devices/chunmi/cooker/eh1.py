"""Support for the Xiaomi Mi Smart Multi Cooker (chunmi.cooker.eh1).

Backported and adapted from the python-miio master because there is no release
of the library which supports the device.
"""

from collections import defaultdict
from enum import Enum
from typing import Any

from miio.cooker import TemperatureHistory
from miio.device import DeviceStatus

from .interface import Cooker
from .profile import CookingProfile
from .stages import COOKING_STAGES_MULTI, UNKNOWN_STAGE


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
        return COOKING_STAGES_MULTI.get(self.state, UNKNOWN_STAGE)[0]

    @property
    def description(self) -> str:
        """Return the description of the current stage."""
        return COOKING_STAGES_MULTI.get(self.state, UNKNOWN_STAGE)[1]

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


class Eh1Profile(CookingProfile):
    """Cooking profile of the chunmi.cooker.eh1."""

    _lengths = (176,)
    _offset = 8


class Eh1(Cooker):
    """The chunmi.cooker.eh1."""

    _supported_models = ["chunmi.cooker.eh1"]
    profile_class = Eh1Profile
    programs = {
        "fine_rice": "02010000000001e101000000000000800101050814000000002091827d7800050091822d781c0a0091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000091827d7800000091827d7800ffff91826078ff0100490366780701086c0078090301af540266780801086c00780a02023c5701667b0e010a71007a0d02ffff5701667b0f010a73007d0d032005000000000000000000000000000000cf53",
        "quick_rice": "02010100000002e100280000000000800101050614000000002091827d7800000091823c7820000091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000082827d7800000091827d7800ffff91826078ff0164490366780701086c007409030200540266780801086c00760a0202785701667b0e010a7100780a02ffff5701667b0f010a73007b0a032005000000000000000000000000000000ddba",
        "congee": "02010200000003e2011e0400002800800101050614000000002091827d7800000091827d7800000091827d78001e0091ff877820ffff91827d78001e0091ff8278ffffff91828278001e0091828278060f0091827d7804000091827d7800000091827d780001f54e0255261802062a0482030002eb4e0255261802062a04820300032d4e0252261802062c04820501ffff4e0152241802062c0482050120000000000000000000000000000000009ce2",
        "cake": "02010400000afe8801000100003700000100000000000000002091827d7800000091827d7800000091827d78001e0066787d7816000091827d7800000091826e7800000091827d7800000091826e7810ffff918266780a000091827d7800000091827d78000000000078821400108714780300000000007882140010871478030000000000788214001087147a050100000000788214001087147d05012000000000000000000000000000000000aa25",
        "keep_warm": "020103000000040c00001800000100800100000000000000002091827d7800000091827d7800000091827d78000000915a7d7820000091827d7800000091826e78ff000091827d7800000091826e7810000091826e7810000091827d7800000091827d780000a082007882140010871478030000eb820078821400108714780300012d8200788214001087147a0501ffff8200788214001087147d0501200000000000000000000000000000000090e5",
    }
    # The recipe id isn't part of the profiles
    program_names = {
        1: "fine_rice",
        2: "quick_rice",
        3: "congee",
        4: "keep_warm",
        9: "cake",
    }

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

    def start(self, profile: str) -> None:
        """Start cooking a profile."""
        self.send("set_start", [profile])

    def stop(self) -> None:
        """Stop cooking."""
        self.send("cancel_cooking", [])

    def get_temperature_history(self) -> TemperatureHistory:
        """Retrieve the temperature history. Only available while cooking."""
        return TemperatureHistory(self.send("get_temp_history")[0])
