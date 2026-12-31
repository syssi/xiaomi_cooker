"""Support for the Xiaomi Mi Smart Multi Cooker (chunmi.cooker.eh1).

Backported and adapted from the python-miio master because there is no release
of the library which supports the device.
"""

from collections import defaultdict
from datetime import datetime
from typing import Any, cast

from miio.device import DeviceStatus

from .device_settings import DisplaySettings, change_flag
from .errors import NO_ERROR, SENSOR_ERRORS, get_error
from .interface import Cooker, Feature, Mode
from .profile import MINUTES_PER_DAY, CookerException, MenuProfile
from .stages import COOKING_STAGES_MULTI

# Flag of the reported settings
DISPLAY_ALWAYS_ON = 0x01

MODES = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    # The start time is adjusted at the device
    6: Mode.ADJUSTING,
}


# Reported if there is no favorite
NO_FAVORITE = (0, 0xFFFFFFFF)


class Eh1Stage(DeviceStatus):
    """Container for the cooking stage of the MultiCooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def state(self) -> int:
        """Return the number of the current stage."""
        return cast(int, self.data["phase"])

    @property
    def name(self) -> str | None:
        """Return the name of the current stage or None if it's unknown."""
        return COOKING_STAGES_MULTI.get(self.state)

    @property
    def rice_id(self) -> Any:
        """Return the rice id."""
        return self.data["rice"]

    @property
    def taste(self) -> Any:
        """Return the taste id."""
        return self.data["taste"]

    @property
    def taste_phase(self) -> None:
        """Return None because it isn't supported."""
        return None


class Eh1Status(DeviceStatus):
    """Container for status reports for MultiCooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> str | None:
        """Return the operation mode or None if it's unknown."""
        return MODES.get(self.data["status"])

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.mode in (Mode.WAITING, Mode.ADJUSTING)

    @property
    def is_temperature_history_available(self) -> bool:
        """Return True if the cooker records the temperature."""
        return self.mode in (Mode.RUNNING, Mode.AUTO_KEEP_WARM)

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        return int(self.data["menu"][-4:], 16)

    @property
    def stage(self) -> Eh1Stage:
        """Return the current cooking stage."""
        return Eh1Stage(self.data)

    @property
    def temperature(self) -> int:
        """Return the current temperature, if idle."""
        return cast(int, self.data["temp"])

    @property
    def remaining(self) -> int:
        """Return the remaining minutes including the optional precook phase."""
        if self.mode == Mode.PRE_COOK:
            return int(self.data["t_pre"])
        if self.mode == Mode.RUNNING:
            return int(self.data["t_left"] / 60)

        return 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes without the precook phase."""
        return int(self.data["t_cook"])

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["code"], SENSOR_ERRORS)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        return DisplaySettings.from_flags(self.data["setting"], DISPLAY_ALWAYS_ON)

    @property
    def favorite(self) -> int | None:
        """Return the recipe id of the favorite or None if it's missing or invalid."""
        try:
            favorite = int(self.data["favs"], 16)
        except (TypeError, ValueError):
            return None
        return None if favorite in NO_FAVORITE else favorite


class Eh1Profile(MenuProfile):
    """Cooking profile of the chunmi.cooker.eh1."""

    _lengths = (176,)

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            super().set_schedule(minutes, now)
            return

        # The cooker expects the minutes until the meal should be ready
        if not 0 < minutes < MINUTES_PER_DAY - self.duration:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                "The meal must be ready within the next 24 hours"
            )

        self._write_schedule(minutes + self.duration, enabled=True)


class Eh1(Cooker):
    """The chunmi.cooker.eh1."""

    _supported_models = ["chunmi.cooker.eh1"]
    profile_class = Eh1Profile
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *SENSOR_ERRORS.values())
    stage_names = tuple(COOKING_STAGES_MULTI.values())
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.SHOW_FAVORITE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "02010000000001e101000000000000800101050814000000002091827d7800050091822d781c0a0091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000091827d7800000091827d7800ffff91826078ff0100490366780701086c0078090301af540266780801086c00780a02023c5701667b0e010a71007a0d02ffff5701667b0f010a73007d0d032005000000000000000000000000000000cf53",
        "quick_rice": "02010100000002e100280000000000800101050614000000002091827d7800000091823c7820000091823c781c1e0091ff827820ffff91828278000500ffff8278ffffff91828278000d00ff828778ff000082827d7800000091827d7800ffff91826078ff0164490366780701086c007409030200540266780801086c00760a0202785701667b0e010a7100780a02ffff5701667b0f010a73007b0a032005000000000000000000000000000000ddba",
        "congee": "02010200000003e2011e0400002800800101050614000000002091827d7800000091827d7800000091827d78001e0091ff877820ffff91827d78001e0091ff8278ffffff91828278001e0091828278060f0091827d7804000091827d7800000091827d780001f54e0255261802062a0482030002eb4e0255261802062a04820300032d4e0252261802062c04820501ffff4e0152241802062c0482050120000000000000000000000000000000009ce2",
        "cake": "02010500000afe0801000100003700000100000000000000002091827d7800000091827d7800000091827d78001e0066787d7816000091827d7800000091826e7800000091827d7800000091826e7810ffff918266780a000091827d7800000091827d78000000000078821400108714780300000000007882140010871478030000000000788214001087147a050100000000788214001087147d050120000000000000000000000000000000004729",
        "keep_warm": "020103000000040c00001800000100800100000000000000002091827d7800000091827d7800000091827d78000000915a7d7820000091827d7800000091826e78ff000091827d7800000091826e7810000091826e7810000091827d7800000091827d780000a082007882140010871478030000eb820078821400108714780300012d8200788214001087147a0501ffff8200788214001087147d0501200000000000000000000000000000000090e5",
        "stew": "020105000000056701000400001e00800100000000000000002091827d7800000091827d7800000091827d78001e0091547d7820000091827d7800000091826e78ff000091827d7800000091826e7800ffff91827d7818000091827d7800000091827d780000a082007882140010871478030000eb820078821400108714780300012d8200788214001087147a0501ffff8200788214001087147d0501200e7800000000000000000000000000005793",
        "yogurt": "020105000000060908000c00060000000100000000000000002091827d78001e009182297803000091827d78000000913c7d7814000091827d7800000091826e7800000091827d780000009182557810ffff9182287802000091827d780000009182557810000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000000000000000000000000000009ad2",
        "baby_congee": "020105000000076203000400021e00800100000000000000002091827d7800000091827d7800000091827d78001e0091ff877820ffff91827d78001e0091ff8278ffffff91828278001e0091828278060f0091827d7804000091827d7800000091827d780001914e02552c1802062a04820300025a4e02552a1802062c0482030003234e0252271802062e04820501ffff4e015224180206320482050120000000000000000000000000000000006feb",
        "instant_noodles": "020105000000080d00140014001400000100000000000000002091827d7800000091827d7800000091827d78001e00915a7d7820000091827d7800000091826e7800000091827d7800000091826e7810ffff91827d7818000091827d7800000091827d7800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020183c0000000000000000000000000000464f",
        "reheat": "0201050000000b24001e0023001900800100000000000000002091827d7800000091827d7800000091827d78000f00912b7d7810000091827d7800000091826e78ff000091827d780000009182557810ffff9182507814000091827d78000000918255781000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000000000000000000000000000000d507",
        "stewed_soup": "0201050000000a6502000400011e00800100000000000000002091827d7800000091827d7800000091827d78001e0091ff877820ffff91827d78001e0091ff8278ffffff91828278001e0091828278070f0091827d7805000091827d7800000091827d780001914e0255251801062804820300025a4e025522180106280482030003234e0155211801062a04820501ffff4e0155241801062c048205012000000000000000000000000000000000a907",
        "oden": "0201050000000c6e011e011e011e00000100000000000000002091827d7800000091827d7800000091827d78001e00915882782000009182827800000091826e7800000091827d780000009182827818ffff9182827816000091827d7800000091827d78000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200f7800000000000000000000000000007d2b",
        "warm_up_rice": "0201050000000d24001e0023001900800100000000000000002091827d7800000091827d7800000091827d78000f00912b7d7810000091827d7800000091826e78ff000091827d780000009182557810ffff9182507814000091827d780000009182557810000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000000000000000000000000000008fd9",
        "tasty_rice": "0201050000000e61010a0000000000800100000000000000002091827d7800060091822d781c0a0091823c781c280091ff857820ffff91828578000700ffff8578ffffff91828578001400ff828778ff000091827d7800000091827d7800ffff91826078ff01114b02667d0801056e00780c0301f75202667d0901056f00780c04025a5402667d0e010571007a0f04ffff5701667d10010672007d0f04200502030500000000000000000000000079dc",
        "extra_quick_rice": "0201050000000f61001e000000000080010000000000000000209182827800000091823c7820000091823c781c280091ff857820ffff91828578000300ffff8578ffffff91828578000a00ff828778ff000082827d7800000091827d7800ffff91826078ff015f48015d7d0802086e00740403024650015e7d0902096f0076040302915201667d0e010d7000780503ffff5201667d10010d72007b05032000010213000000000000000000000000c3d0",
    }
    # There are two recipe ids of the cake: The second one is part of the profile
    program_names = {
        1: "fine_rice",
        2: "quick_rice",
        3: "congee",
        4: "keep_warm",
        5: "stew",
        6: "yogurt",
        7: "baby_congee",
        8: "instant_noodles",
        9: "cake",
        10: "stewed_soup",
        11: "reheat",
        12: "oden",
        13: "warm_up_rice",
        14: "tasty_rice",
        15: "extra_quick_rice",
        2814: "cake",
    }

    def status(self) -> Eh1Status:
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

        return Eh1Status(defaultdict(lambda: None, values))

    def start(self, profile: str) -> None:
        """Start cooking a profile. The recipes of the cooker are retained."""
        parsed = Eh1Profile(profile)
        parsed.mark_as_temporary()
        super().start(parsed.to_hex())

    def _send_stop_command(self) -> None:
        """Stop cooking."""
        self.send("cancel_cooking", [])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting which is the only one."""
        status = self.status()
        # The command is confirmed but ignored otherwise
        if not status.is_idle:
            raise CookerException("The cooker must be idle to change its settings")
        if (setting := status.data["setting"]) is None:
            raise CookerException("The cooker doesn't report its settings")
        parameter = change_flag(setting, DISPLAY_ALWAYS_ON, bool(value))
        self.send("set_info", [parameter])
