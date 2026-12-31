"""Support for the chunmi.cooker.normalcd2."""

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

FINE_RICE_ID = 1
KEEP_WARM_ID = 4


class NormalCd2Stage(DeviceStatus):
    """Cooking stage. The names of the stages are unknown."""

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


class NormalCd2Status(DeviceStatus):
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
        # The first byte is the position at the menu of the cooker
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
        if self.mode != Mode.RUNNING:
            return 0

        # Seconds followed by the current time
        minutes = int(self.data["t_left"][:8], 16) // 60
        if self.program_id == KEEP_WARM_ID:
            # The time of this program is counted up
            return max(self.duration - minutes, 0)
        return minutes

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return cast(int, self.data["t_cook"])

    @property
    def stage(self) -> NormalCd2Stage | None:
        """Return the current cooking stage. The last one is reported afterwards."""
        return NormalCd2Stage(self.data) if self.mode == Mode.RUNNING else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["e_code"], ERRORS)

    @property
    def device_settings(self) -> DisplaySettings:
        """Return the settings stored at the cooker."""
        return DisplaySettings(display_always_on=self.data["c_led"] == 1)


class NormalCd2Profile(MenuProfile):
    """Cooking profile of the chunmi.cooker.normalcd2."""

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
        return self.recipe_id == FINE_RICE_ID

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        # The cooker expects soft (0), moderate (1) or rigid (2)
        self._data[19] = 0 if hardness <= 33 else 1 if hardness <= 67 else 2

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            # The time is the default of the next schedule at the cooker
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


class NormalCd2(Cooker):
    """The chunmi.cooker.normalcd2."""

    _supported_models = ["chunmi.cooker.normalcd2"]
    profile_class = NormalCd2Profile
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
        "fine_rice": "01100100000001e101000000000011800000010100aa000000000000000000500069030103690000085a020000af006b0401036c0000095a04000119006e0701046f00000a5a0401ffff00700801047100000c5a0401052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f0dff826eff691000ff826eff69100069ff55fff455",
        "quick_rice": "01100200000002e100280000000011800000010000aa0000000000000000008c0069030103690000075a020000f5006b0401036c0000075a02000164006e0700046f0000075a0401ffff0070080004710000075a040100280a063c0d1e91ff820e01ff05ff78826eff10ff786e02690f0cff826eff69100082826eff69100069ff55ff3d60",
        "congee": "01100300000003e2011e0400002811800000000000aa0000000000000000018255280601003c00000000000001b855280601004600000000000001e056280600004b000000000000ffff57280600005000000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0469100f75826e0469100069005a00c632",
        "keep_warm": "011004000000040c00000000000000000000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0a3c0a1e915f96100100058278826eff10ff786e02690f1eff826eff691000ff826eff69100069055a01509a",
        "cake": "011005000000070801000100003200001200000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c0a086478780600001e8278646e041000826e00690fff96656e0469100082826e0069100069005a00801b",
        "yogurt": "011005000000080908000c00060000004000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0f260300915573000000008278736e001000756e0028050075826e002810ff75266e0228100069005a003091",
        "steaming": "0110050000000566000a0100000a11004000000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c001e9155730e0000008278736e001000756e00690a0075826e006910ff756e6e0869100069005a00f6a1",
        "warm_up_rice": "0110050000000b24001e0023001911004000000000aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c000f91416e080000008278736e001000756e00690f0c755a6e0669100082826e0869100069025a04aeab",
        "stewed_soup": "0110050000000662011e0400010011800000000002aa0000000000000000018255280601002800000000000001b855280601002800000000000001e0562806000028000000000000ffff57280600002800000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0469100f75826e0469100069005a0032ee",
        "brown_rice": "0110050000000961012d0000000011800200000002aa000000000000000000730069040102780000085a020000af006b0401027a0000095a04000119006e0501027b00000a5a0401ffff00700601037d00000a5a0401002d0a2d2d0a1e91ff820e01ff0bff78826eff10ff786e02690f1eff826eff691000ff826eff69100069ff55ffaa8b",
        "tasty_rice": "0110050000000a61010a0000000011800200000002aa000000000000000000730069030102780000085a020000af006b040102780000085a04000119006e0701027d0000065a0400ffff00700801037d0000065a0400052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f1eff826eff691400ff826eff69100069ff55ff6c91",
    }

    def status(self) -> NormalCd2Status:
        """Fetch the state."""
        values = self.send("get_prop", ["all"])
        if len(values) < len(PROPERTIES):
            raise CookerException(f"Unexpected number of properties: {len(values)}")
        return NormalCd2Status(dict(zip(PROPERTIES, values, strict=False)))

    def start(self, profile: str) -> None:
        """Start cooking a profile. The recipes of the cooker are retained."""
        parsed = NormalCd2Profile(profile)
        parsed.mark_as_temporary()
        super().start(parsed.to_hex())

    def _send_stop_command(self) -> None:
        """Stop cooking."""
        self.send("set_cancel", [])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting which is the only one."""
        self.send("set_interaction", ["01" if value else "00"])
