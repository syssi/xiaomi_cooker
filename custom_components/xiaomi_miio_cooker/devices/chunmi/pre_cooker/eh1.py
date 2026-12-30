"""Support for the Mijia Smart Electric Pressure Cooker (chunmi.pre_cooker.eh1)."""

import time
from typing import Any, cast

from miio import DeviceException
from miio.device import DeviceStatus

from ..cooker.device_settings import DisplaySettings, change_flag
from ..cooker.errors import NO_ERROR, SENSOR_ERRORS, get_error
from ..cooker.interface import Cooker, Feature, Mode
from ..cooker.profile import CookerException, CookingProfile

PROPERTIES = (
    "status",
    "menu",
    "s_cook1",
    "t_left",
    "t_cook",
    "taste",
    "temp",
    "kpa",
    "favs",
    "c_lock",
    "c_status",
)

# Not essential
OPTIONAL_PROPERTIES = ("e_code", "setting")

# Flag of the reported settings
DISPLAY_ALWAYS_ON = 0x02

STATUS_WAITING = 1
MODES: dict[int, str] = {
    STATUS_WAITING: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    # Both must be confirmed at the cooker or by the stop command
    9: Mode.FINISHED,
    10: Mode.LID_UNLOCKED,
}
# The cooker is operated by its buttons if it reports 6 or 8
IDLE_STATUS = (STATUS_WAITING, 6, 8, 9, 10)

LID_LOCKED = 1
LID_CLOSED = 2

STAGES = {
    1: "heating_up",
    2: "waiting_for_lid_lock",
    3: "building_up_pressure",
    4: "holding_pressure",
    5: "releasing_pressure",
    6: "keeping_warm",
    7: "finished",
    8: "releasing_pressure_to_open",
    9: "waiting_for_lid_opening",
    10: "waiting_for_ingredients",
    11: "waiting_to_be_continued",
}

# Names shown by the cooker
RECIPE_NAMES = {
    1: "鲜炖鸡鸭",
    2: "焖炖牛羊",
    3: "精炖猪肉",
    4: "豆类蹄筋",
    5: "标准煮饭",
    6: "杂粮米粥",
    7: "浓香煲汤",
    8: "保温",
    10: "热米饭",
    11: "再加热",
}
RECIPE_NAME_LENGTH = 14

# Position of the time of the three phases which hold the pressure
HOLD_PHASES = (75, 85, 95)
# The time of the phase is adjustable and stored per taste
ADJUSTABLE = 0xFF
TASTE = 150
HOLD_TIMES = 156
TASTES = 3
DEFAULT_TASTE = 1


class PreEh1Stage(DeviceStatus):
    """Cooking stage."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def state(self) -> int:
        """Return the number of the stage."""
        return cast(int, self.data["s_cook1"])

    @property
    def name(self) -> str | None:
        """Return the name of the stage or None if it's unknown."""
        return STAGES.get(self.state)

    @property
    def rice_id(self) -> Any:
        """Return None because it isn't reported."""
        return None

    @property
    def taste(self) -> Any:
        """Return the taste id."""
        return self.data["taste"]

    @property
    def taste_phase(self) -> None:
        """Return None because it isn't supported."""
        return None


class PreEh1Status(DeviceStatus):
    """State of the cooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> str | None:
        """Return the operation mode or None if it's unknown."""
        if self.data["status"] == STATUS_WAITING and self.pressure:
            # The cooker is idle but the pressure isn't released completely
            return Mode.PRESSURIZED
        return MODES.get(self.data["status"])

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.data["status"] in IDLE_STATUS

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the cooker doesn't provide it."""
        return False

    @property
    def is_lid_locked(self) -> bool:
        """Return True if the lid is closed and locked."""
        return not self.is_lid_open and not self.is_lid_unlocked

    @property
    def is_lid_open(self) -> bool:
        """Return True unless the lid is closed."""
        return bool(self.data["c_status"] != LID_CLOSED)

    @property
    def is_lid_unlocked(self) -> bool:
        """Return True unless the lid is locked."""
        return bool(self.data["c_lock"] != LID_LOCKED)

    @property
    def pressure(self) -> int:
        """Return the pressure in kPa."""
        return cast(int, self.data["kpa"])

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        # Follows two bytes and the name of the recipe
        return int(self.data["menu"][32:40], 16)

    @property
    def stage(self) -> PreEh1Stage | None:
        """Return the current cooking stage."""
        return PreEh1Stage(self.data) if self.data["s_cook1"] else None

    @property
    def temperature(self) -> int:
        """Return the current temperature."""
        return cast(int, self.data["temp"])

    @property
    def remaining(self) -> int | None:
        """Return the remaining minutes."""
        if self.mode == Mode.PRE_COOK:
            # The cooker reports the time of day at which the meal is ready only
            return None
        return self.data["t_left"] // 60 if self.mode == Mode.RUNNING else 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return cast(int, self.data["t_cook"])

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["e_code"], SENSOR_ERRORS)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        return DisplaySettings.from_flags(self.data["setting"], DISPLAY_ALWAYS_ON)

    @property
    def favorite(self) -> None:
        """Return None because the cooker has got several favorites."""
        return None


class PreEh1Profile(CookingProfile):
    """Cooking profile of the chunmi.pre_cooker.eh1.

    The duration is the time the pressure is held.
    """

    _lengths = (176,)
    _offset = 8

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        return int.from_bytes(self._data[3:7], "big")

    @property
    def duration(self) -> int:
        """Return the duration in minutes. Zero if the pressure isn't held."""
        taste = self._data[TASTE] if self._data[TASTE] < TASTES else DEFAULT_TASTE
        times = HOLD_TIMES + taste * TASTES
        return sum(
            self._data[times + index]
            if self._data[phase] == ADJUSTABLE
            else self._data[phase]
            for index, phase in enumerate(HOLD_PHASES)
        )

    @property
    def is_schedule_supported(self) -> bool:
        """Return False because the clock of the cooker can't be verified."""
        return False

    @property
    def is_auto_keep_warm_supported(self) -> bool:
        """Return True if the food can be kept warm after cooking."""
        return bool(self._data[7] & 0x20)

    def set_duration(self, minutes: int) -> None:
        """Set the time the pressure is held in minutes."""
        if not self.is_duration_adjustable:
            raise CookerException("The duration of this cooking profile is fixed")
        if not self.min_duration <= minutes <= self.max_duration:
            raise CookerException(
                f"Invalid duration: {minutes}. The cooking profile supports "
                f"{self.min_duration} to {self.max_duration} minutes"
            )

        # A single phase is adjustable
        change = minutes - self.duration
        for index, phase in enumerate(HOLD_PHASES):
            if self._data[phase] == ADJUSTABLE:
                for taste in range(TASTES):
                    self._data[HOLD_TIMES + taste * TASTES + index] += change

    def set_schedule(self, minutes: int, now: Any) -> None:
        """Reject a delayed start."""
        if minutes:
            raise CookerException("This cooker doesn't support a schedule")

    def set_auto_keep_warm(self, enabled: bool) -> None:
        """Enable or disable auto keep warm."""
        if not self.is_auto_keep_warm_supported:
            raise CookerException("This cooking profile doesn't support auto keep warm")
        super().set_auto_keep_warm(enabled)


class PreEh1(Cooker):
    """The chunmi.pre_cooker.eh1."""

    _supported_models = ["chunmi.pre_cooker.eh1"]
    profile_class = PreEh1Profile
    modes = (*MODES.values(), Mode.PRESSURIZED)
    errors = (NO_ERROR, *SENSOR_ERRORS.values())
    stage_names = tuple(STAGES.values())
    features = frozenset(
        {
            Feature.ERROR,
            Feature.PRESSURE,
            Feature.LID,
            Feature.LID_LOCK,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "02010900000005e400140019000600800102050a0f00000000040091823218000000012300af507d20000000010100915a7d003205c8010d00af667dff3205ff000a00ffff91ff3205ff00ffffff8273ff3205ff00000091827d0000000000000091827d00000000020a0091827d00ffff0000000091827d000000000700180c7d0691060a001a0a8009910932001c0a86099109732001ff1e1e2d3c0f00000f00000f00000000000000000000006c04",
        "congee": "02010900000006e500210100000a0080010205061400000000000591827d00000000012400914b7d20000000010100915a7d003205c8011e00916578ff030fc8000a0091ff73ff0332c800ffff918273ff32050000000091827300050f000005009182730032050002230091826e00ffff0000000091826e0000000005000e0c910c91080a00100e910a910a0f001210910c910c732001ff1e28323c0c00000c00000c000000000000000000000036d2",
        "poultry": "02010900000001e000190100000a0080010105081400000000000591827d00000000011f00914b7d20000000010100915a7d003205c8011e00916678ff3205ff00050091ff73ff3205ff000500918273ff3205ff80ffff9182730a050fc88000009182730a3205ff021e0091827d00ffff0000000091827d000000000300120e910c910c08001810910c910c0f002012910c910c732001ff1e1e2832000a00000a00000a0000000000000000000006f6",
        "beef_and_lamb": "02010900000002e100190100000f0080010105060a00000000000591827d00000000012000914b7d20000000010100915a7d003205c8011e00916678ff3205ff00050091ff73ff3205ff000a00918273ff3205ff80ffff9182730a050fc88000009182730a3205ff021e0091827d00ffff0000000091827d000000000300120e910c910c08001810910c910c0f002012910c910c732001ff1e28323c0019000019000019000000000000000000007b01",
        "pork": "02010900000003e200190100000f0080010105060f00000000000591827d00000000012100914b7d20000000010100915a7d003205c8011e00916678ff3205ff000a0091ff73ff3205ff000a00918273ff3205ff80ffff9182730a050fc8800000918273ff3205ff021e0091827d00ffff0000000091827d000000000300120e910c910c08001810910c910c0f001812910c910c732001ff1e232832000f00000f00000f00000000000000000000e51a",
        "beans_and_tendons": "02010900000004e3001e0100000f0080010005060500000000000591827d00000000012200914b7d20000000010100915a7d003205c8011e00916678ff3205ff000a0091ff73ff3205ff00ffff918273ff32050800000091827300050f00000000918273003205ff021e0091827d00ffff0000000091827d000000000300120e910c910c08001810910c910c0f001812910c910c732001ff1e2d3c4b28000028000028000000000000000000000a76da",
        "stewed_soup": "02010900000007e600190100000a00800103050c0f00000000000591827d00000000012500914b7d20000000010100915a7d003205c8011e00916578ff3205ff000a0091ff73ff3205ff000500918273ff3205ff80ffff9182730a050fc8800000918273ff3205ff021e0091826e00ffff0000000091826e000000000300120e910c910c08001810910e910e0f00181291109110732001ff1e1e2328001900001900001900000000000000000000186c",
        "keep_warm": "02010900000008071800000000000080010000000000000000000591827d00000000002500913c7d20000000000100915a7d003205c8000a0091647dff0a05c8000a0091ff7dff3205ff00000091827dff3205ff00000091827d00050fc800000091827d003205ff00001e91826e000505c800000091826e000000000073120e780c780c00af18107d0e7d0e011918127d127d12732001ff1e141e280a0c0a0a0c0a0a0c0a000000000000000000085e",
        "warm_up_rice": "0201090000000a24001b0003000300800102050a0055000000000091823200000000000f00af467318000000000a009150730c3205c8000000af6669063205ff000000ffff91ff3205ff000000916669063205ff00000091826906000000000300916673063205ff02000091827d00ffff0000000091827d000000000700180c7d0691060a001a0a8009910932001c0a86099109732001001e0000000f00000f00000f000000000000000000000043c5",
        "reheat": "0201090000000b21000c000800080080010105060055000000000591827d00000000012000914b7d14000000010100915a7d003205c8010000916678ff3205ff00000091ff73ff3205ff000000918273ff3205ff000800918269080a05c80000009182730a3205ff021e0091827d00ffff0000000091827d000000000300120e910c910c08001810910c910c0f002012910c910c622001ff1e28323c0000000000000000000000000000000000002e6c",
    }

    def parse_profile(self, profile: str) -> CookingProfile:
        """Return the validated profile.

        Only the provided programs are accepted because the profiles of other models
        have the same length and checksum but must not be used to cook under pressure.
        """
        parsed = PreEh1Profile(profile)
        for program in self.programs.values():
            expected = PreEh1Profile(program)
            if expected.recipe_id != parsed.recipe_id:
                continue
            if expected.duration != parsed.duration:
                expected.set_duration(parsed.duration)
            if expected.auto_keep_warm != parsed.auto_keep_warm:
                expected.set_auto_keep_warm(parsed.auto_keep_warm)
            if expected.to_hex() == parsed.to_hex():
                return parsed
        raise CookerException("The cooking profile isn't known to be safe")

    def status(self) -> PreEh1Status:
        """Fetch the state."""
        # The cooker must be asked for each property separately
        data = {name: self.send("get_prop", [name])[0] for name in PROPERTIES}
        for name in OPTIONAL_PROPERTIES:
            data[name] = self._get_optional_property(name)
        return PreEh1Status(data)

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is ready."""
        recipe_id = self.parse_profile(profile).recipe_id
        status = self.status()
        # Never start again as long as there is pressure left
        if status.mode != Mode.WAITING:
            raise CookerException(f"The cooker isn't ready: {status.mode or 'unknown'}")
        if not status.is_lid_locked:
            raise CookerException("The lid must be closed and locked")

        name = RECIPE_NAMES[recipe_id].encode("gbk").ljust(RECIPE_NAME_LENGTH, b"\0")
        try:
            # The cooker expects the profile at a fixed position. Two parameters don't
            # work because python-miio separates them by an additional space.
            result = self.send("set_start", [f"{name.hex()},,,{profile}"])
        finally:
            # The cooker may have been started even if the response is missing
            self._last_start = time.monotonic()
        if result != [1]:
            raise CookerException(f"The cooker refused to start: {result}")

    def _send_stop_command(self) -> None:
        """Stop heating. The pressure drops afterwards."""
        try:
            self.send("cancel_cooking", [])
        except DeviceException:
            # The command isn't answered properly if it confirms the end of cooking
            if not self.status().is_idle:
                raise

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
