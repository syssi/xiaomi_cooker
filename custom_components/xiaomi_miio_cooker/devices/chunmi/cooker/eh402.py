"""Support for the chunmi.cooker.eh402."""

from datetime import datetime
from typing import Any, cast

from miio.device import DeviceStatus

from .device_settings import DisplaySettings, change_flag
from .errors import NO_ERROR, SENSOR_ERRORS, get_error
from .interface import Cooker, Feature, Mode
from .profile import MINUTES_PER_DAY, CookerException, MenuProfile

# Not essential
OPTIONAL_PROPERTIES = ("code", "setting")

# Flag of the reported settings
DISPLAY_ALWAYS_ON = 0x01

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    # The start time is adjusted at the device
    6: Mode.ADJUSTING,
    10: Mode.FINISHED,
}

PROPERTIES = (
    "status",
    "phase",
    "menu",
    "t_cook",
    "t_left",
    "t_pre",
    "taste",
    "temp",
    "rice",
    "favs",
)


# Reported if there is no favorite. The second one was observed at the
# chunmi.cooker.eh1.
NO_FAVORITE = (0, 0xFFFFFFFF)


class Eh402Stage(DeviceStatus):
    """Cooking stage. The meaning of the numbers is unknown."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def state(self) -> int:
        """Return the number of the stage."""
        return cast(int, self.data["phase"])

    @property
    def name(self) -> None:
        """Return None because the meaning of the numbers is unknown."""
        return None

    @property
    def rice_id(self) -> int:
        """Return the id of the rice."""
        return cast(int, self.data["rice"])

    @property
    def taste(self) -> int:
        """Return the id of the taste."""
        return cast(int, self.data["taste"])

    @property
    def taste_phase(self) -> None:
        """Return None because it isn't supported."""
        return None


class Eh402Status(DeviceStatus):
    """State of the cooker."""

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
        return self.mode in (Mode.WAITING, Mode.ADJUSTING, Mode.FINISHED)

    @property
    def is_temperature_history_available(self) -> bool:
        """Return True if the cooker records the temperature."""
        return self.mode in (Mode.RUNNING, Mode.AUTO_KEEP_WARM)

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        return int(self.data["menu"][-8:], 16)

    @property
    def favorite(self) -> int | None:
        """Return the recipe id of the favorite or None if there isn't any."""
        favorite = int(self.data["favs"], 16)
        return None if favorite in NO_FAVORITE else favorite

    @property
    def temperature(self) -> int:
        """Return the current temperature."""
        return cast(int, self.data["temp"])

    @property
    def remaining(self) -> int:
        """Return the remaining minutes until the meal is ready."""
        if self.mode == Mode.PRE_COOK:
            return cast(int, self.data["t_pre"])
        if self.mode == Mode.RUNNING:
            return cast(int, self.data["t_left"] // 60)
        return 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return cast(int, self.data["t_cook"])

    @property
    def stage(self) -> Eh402Stage:
        """Return the current cooking stage."""
        return Eh402Stage(self.data)

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["code"], SENSOR_ERRORS)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        return DisplaySettings.from_flags(self.data["setting"], DISPLAY_ALWAYS_ON)


class Eh402Profile(MenuProfile):
    """Cooking profile of the chunmi.cooker.eh402."""

    _lengths = (176,)

    @property
    def is_schedule_supported(self) -> bool:
        """Return True if the start can be delayed."""
        return bool(self._data[7] & 0x40)

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return True if the food can be kept warm after cooking."""
        return bool(self._data[7] & 0x20)

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            super().set_schedule(minutes, now)
            return

        if not self.is_schedule_supported:
            raise CookerException("This cooking profile doesn't support a schedule")

        # The cooker expects the minutes until the meal should be ready. It starts
        # immediately if they don't exceed the duration.
        if not 0 < minutes < MINUTES_PER_DAY - self.duration:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                "The meal must be ready within the next 24 hours"
            )

        self._write_schedule(minutes + self.duration, enabled=True)

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Enable or disable auto keep warm."""
        if enabled and not self.is_auto_keep_warm_supported:
            raise CookerException("This cooking profile doesn't support auto keep warm")

        super().set_auto_keep_warm(enabled)


class Eh402(Cooker):
    """The chunmi.cooker.eh402."""

    _supported_models = ["chunmi.cooker.eh402"]
    profile_class = Eh402Profile
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *SENSOR_ERRORS.values())
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.SHOW_FAVORITE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "01020000000001e1010000000000008001000000000000000020a0827d69000500a0822d691c0a00a0823c691c2800a0ff85691effffa0828569000500ffff8569ffffffa0828569000d00ff828769ff000091827d6900000091827d6900ffff91826269ff01114e0266820c01066d0078090301d9530166821001067100780a03023c5601668213010774007a0c03ffff5801668216010875007d0c0320200500000f000000000000121212121890e9",
        "quick_rice": "01020100000002e1002800000000008001000000000000000020a0828269000000a0823c69200000a0823c691c2800a0ff85691effffa0828569000500ffff8569ffffffa0828569000d00ff828769ff000082827d6900000091827d6900ffff91826269ff01914c0266820b01066d007807030278530166820f01067100780703032d560166821201087500780703ffff58016682160109760078070320200500000a0000000000001212121218be3a",
        "congee": "01020200000003e2011e04000028008001000000000000000020a0827d69000000a0827d69000000a0827d69001e00a0ff876920ffffa0827d69001e00a0ff8269ffffffa0828269001e0091828269ff0f0091827d6904000091827d6900000091827d690001c34902553c1802062f04820000028c4b025540180206370482000003414e02523c1802063f04820000ffff4e0152301802064104820000202000000000000000000000100f0a0a0a20d6",
        "keep_warm": "01020300000004ec18001800000100800100000000000000002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d690000a05a017873060106780678030000eb5a0178740601067806780300012d5a0278750802087a087a0501ffff5a0278760802087d087d05012020000000000000000000000f0f0f0f169bb0",
        "stew": "010205000000056601000400001e00800100000000000000002091827d6900000091827d6900000091827d69001e0091577d6920000091827d6900000091826e69ff000091827d6900000091826e6900ffff91827d6914000091827d6900000091827d690000a082007882140010871478030000eb820078821400108714780300012d8200788214001087147a0501ffff8200788214001087147d05012020077800000000000000000f0f0f0f163074",
        "cake": "010205000000090801000100003200000100000000000000002091827d6500000091827d6500000091827d65001e0062787d6514000091827d6500000091826e6c00000091827d6c0014009182636c10ffff918260690a000091827d6900000091827d69000000000078821400108714780000000000007882140010871478000000000000788214001087147a000000000000788214001087147d000020200000000000000000000018181818186987",
        "yogurt": "0102050000000a0908000c00060000000100000000000000002091827d28000f009182282803000091827d28000000913c7d2814000091827d2800000091826e2800000091827d280000009182552810ffff9182282802000091827d78000000918255781000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002020000000000000000000000f0f0f0f0f3f72",
        "reheat": "0102050000000d24001e0023001900800100000000000000002091827d6900000091827d6900000091827d69000f00914882691c000091827d6900000091826e6900000091827d690000009182826906ffff9182586912000091827d6900000091827d690000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002020000000000000000000000f0f0f0f16a0a8",
        "warm_up_rice": "0102050000000e24001e0023001900800100000000000000002091827d6900000091827d6900000091827d69000f009132826910000091827d6900000091826e6900000091827d690000009182826906ffff9182516912000091827d6900000091827d690000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002020000000000000000000000f0f0f0f1608c2",
    }

    def status(self) -> Eh402Status:
        """Fetch the state."""
        # The cooker doesn't accept the spaces python-miio adds between properties
        data = {name: self.send("get_prop", [name])[0] for name in PROPERTIES}
        for name in OPTIONAL_PROPERTIES:
            data[name] = self._get_optional_property(name)
        return Eh402Status(data)

    def start(self, profile: str) -> None:
        """Start cooking a profile. The recipes of the cooker are retained."""
        parsed = Eh402Profile(profile)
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
