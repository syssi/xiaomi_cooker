"""Support for the chunmi.cooker.normalcd1."""

from datetime import datetime
from typing import Any, cast

from miio.device import DeviceStatus

from .device_settings import DisplaySettings
from .errors import ERRORS, NO_ERROR, get_error
from .interface import Cooker, Feature, Mode
from .profile import MINUTES_PER_DAY, CookerException, MenuProfile

# The order of the values reported by the cooker
PROPERTIES = (
    "status",
    "menu",
    "phase",
    "t_cook",
    "t_left",
    "t_kw",
    "t_pre",
    "taste",
    "ricekind",
    "temp",
    "akw",
    "coverStatus",
    "cook_mode",
    "c_led",
    "get_setting",
    "get_sync",
    "d_delay_cancel",
    "s_time",
    "finish_status",
    "f_time",
    "sysFunction",
    "version",
    "mylove",
    "e_code",
)

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    8: Mode.ERROR,
}

# The meaning of 5 and 6 is unknown but the cooker neither cooks nor waits for a
# delayed start
IDLE_STATUS = (1, 5, 6)

KEEP_WARM_ID = 4


class Normalcd1Stage(DeviceStatus):
    """Current cooking stage."""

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
        return cast(int, self.data["ricekind"])

    @property
    def taste(self) -> int:
        """Return the hardness of the rice in three steps."""
        return cast(int, self.data["taste"])

    @property
    def taste_phase(self) -> int:
        """Return the hardness of the rice in three steps."""
        return self.taste


class Normalcd1Status(DeviceStatus):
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
        return self.data["status"] in IDLE_STATUS

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the current temperature is always reported."""
        return False

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        # The first byte isn't part of the id
        return int(self.data["menu"][2:], 16)

    @property
    def favorite(self) -> int | None:
        """Return the recipe id of the favorite."""
        return int(self.data["mylove"], 16) or None

    @property
    def temperature(self) -> int:
        """Return the current temperature."""
        return cast(int, self.data["temp"])

    @property
    def remaining(self) -> int | None:
        """Return the remaining minutes of the cooking process."""
        if self.mode == Mode.PRE_COOK:
            # The delay isn't included
            return None
        # The elapsed time is reported while keeping warm
        if self.mode != Mode.RUNNING or self.program_id == KEEP_WARM_ID:
            return 0
        # Seconds followed by a timestamp
        return int(self.data["t_left"][:8], 16) // 60

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return cast(int, self.data["t_cook"])

    @property
    def stage(self) -> Normalcd1Stage | None:
        """Return the current cooking stage. The last one is reported afterwards."""
        return Normalcd1Stage(self.data) if self.mode == Mode.RUNNING else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["e_code"], ERRORS)

    @property
    def device_settings(self) -> DisplaySettings:
        """Return the settings stored at the cooker."""
        return DisplaySettings(display_always_on=self.data["c_led"] == 1)


class Normalcd1Profile(MenuProfile):
    """Cooking profile of the chunmi.cooker.normalcd1."""

    _lengths = (133,)

    def __init__(self, profile_hex: str) -> None:
        """Initialize."""
        super().__init__(profile_hex)
        if self._data[:2] != b"\x01\x10":
            raise CookerException("Invalid cooking profile: Made for another model")

    @property
    def is_schedule_supported(self) -> bool:
        """Return True if the start can be delayed."""
        return bool(self._data[7] & 0x40)

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return True if the food can be kept warm after cooking."""
        return bool(self._data[7] & 0x20)

    @property
    def is_taste_supported(self) -> bool:
        """Return True if the hardness of the rice can be changed."""
        return self.recipe_id == 1

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        # The cooker distinguishes three steps only
        self._data[19] = 0 if hardness <= 33 else 1 if hardness <= 67 else 2

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            # Keep the time because the cooker stores the recipes of its buttons
            self._data[14] &= 0x7F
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


class Normalcd1(Cooker):
    """The chunmi.cooker.normalcd1."""

    _supported_models = ["chunmi.cooker.normalcd1"]
    profile_class = Normalcd1Profile
    # The vendor provides recipes without a valid checksum
    is_checksum_corrected = True
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *ERRORS.values())
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.SHOW_FAVORITE,
            Feature.TASTE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "01100100000001e101000000000011800000010100aa000000000000000000a00069030103730000085a020000eb006b040103740000095a0400012d006e0501037400000a5a0401ffff00700601047600000c5a0401052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f0dff826eff691000ff826eff69100069ff5affc65d",
        "quick_rice": "01100200000002e100280000000011800000010000aa000000000000000000d20069030103730000075a0200012d006b040103740000075a02000182006e050003740000095a0401ffff0070060004760000095a040100280a063c0d1e91ff820e01ff05ff78826eff10ff786e02690f0dff826eff69100082826eff69100069ff5aff3d16",
        "congee": "01100300000003e2011e0400002811800000000000aa00000000000000000190552a0601003c00000000000001b8552a0601004600000000000001e0562a0600004b000000000000ffff572a0600005000000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0469100f75826e0469100069005a00d87a",
        "keep_warm": "011004000000040c00000000000000000000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0a3c0a1e915f96100100058278826eff10ff786e02690f1eff826eff691000ff826eff69100069055a01509a",
        "cake": "011005000000070801000100003200001200000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c0a089178320600001e8278656e041000826e00690fff96656e0469100082826e0069100069005a00b584",
        "yogurt": "011005000000080908000c00060000004000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0f270300915573000000008278736e001000756e0028050075826e002810ff75266e0228100069005a008871",
        "steaming": "0110050000000566000a0100000a11004000000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c001e9155730e0000008278736e001000756e00690a0075826e006910ff756e6e0869100069005a00f6a1",
        "warm_up_rice": "0110050000000b24001e0023001911004000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c000f91416e080000008278736e001000756e00690f0c75506e0669100082826e0869100069025004e7b4",
        "stewed_soup": "0110050000000662011e0400010011800000000002aa0000000000000000019055140601001400000000000001b855140601001400000000000001e0561406000019000000000000ffff57140600001c00000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0269100f75826e0269100069005a00df0c",
        "brown_rice": "0110050000000961012d012d012d11800200000002aa000000000000000000a00069030103780000085a020000eb006b0301037a0000095a0400012d006e0401037b00000a5a0401ffff00700501047d00000c5a0401052d0a2d2d0a1e91ff820e01ff05ff78826eff10ff786e02690f28ff826eff691000ff826eff69100069ff5affc257",
        "tasty_rice": "0110050000000a61010a0000000011800200000002aa000000000000000000a00069030102780000085a020000eb006b040102780000085a0400012d006e0501027d0000065a0400ffff00700601027d0000065a0400052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f1eff826eff691400ff826eff69100069ff5aff9bb0",
    }

    def status(self) -> Normalcd1Status:
        """Fetch the state."""
        # A list of properties doesn't work because python-miio separates them by an
        # additional space
        values = self.send("get_prop", ["all"])
        if len(values) != len(PROPERTIES):
            raise CookerException(f"Unexpected number of properties: {len(values)}")
        return Normalcd1Status(dict(zip(PROPERTIES, values, strict=True)))

    def start(self, profile: str) -> None:
        """Start cooking a profile. The recipes of the cooker are retained."""
        parsed = Normalcd1Profile(profile)
        parsed.mark_as_temporary()
        super().start(parsed.to_hex())

    def _send_stop_command(self) -> None:
        """Stop cooking."""
        self.send("set_cancel", [])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting which is the only one."""
        self.send("set_interaction", ["01" if value else "00"])
