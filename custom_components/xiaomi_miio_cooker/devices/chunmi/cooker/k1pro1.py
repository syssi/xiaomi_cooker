"""Support for the chunmi.cooker.k1pro1."""

from datetime import datetime
from typing import Any

from miio.device import DeviceStatus

from .device_settings import DisplaySettings
from .errors import ERRORS, NO_ERROR, get_error
from .interface import Cooker, Feature, Mode
from .profile import MINUTES_PER_DAY, CookerException, CookingProfile
from .stages import COOKING_STAGES

# Not essential
OPTIONAL_PROPERTIES = ("errorcode", "c_enable")
LID_OPEN = 1

# Settings which are always written together: display always on, tone if the lid is open,
# tone at the end, push notification and minutes until cooking is canceled if the lid is
# open
SETTINGS = ("en_backlit", "en_coverbell", "en_endbell", "en_push", "t_covercancel")
LID_OPEN_TIMEOUTS = range(2, 11)

PROPERTIES = ("status", "menu", "phase", "temp", "t_left", "t_cook", "rice", "taste")

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    # The settings are adjusted at the device
    5: Mode.ADJUSTING,
    6: Mode.ADJUSTING,
    8: Mode.ERROR,
    9: Mode.FINISHED,
}
IDLE_MODES = (Mode.WAITING, Mode.ADJUSTING, Mode.FINISHED)

FINE_RICE_ID = 1
QUICK_RICE_ID = 2
KEEP_WARM_ID = 4

# Common cooking stages by phase
RICE_PHASES = {1: 0, 2: 1, 3: 3, 4: 7, 5: 7, 6: 10}

# Names used by the cooker
RECIPE_NAMES = {
    1: "精煮饭",
    2: "快煮饭",
    3: "煮粥",
    4: "保温",
    5: "糙米饭",
    6: "炖汤",
    7: "蛋糕",
    8: "酸奶",
    9: "米饭香甜煮",
    10: "米饭极速煮",
    11: "再加热",
}
# The name of other recipes isn't part of the profile: "Recipe"
UNKNOWN_RECIPE_NAME = "食谱"
RECIPE_NAME_LENGTH = 30


class K1Pro1Stage(DeviceStatus):
    """Cooking stage."""

    def __init__(self, data: dict[str, Any], is_rice: bool) -> None:
        """Initialize."""
        self.data = data
        # The meaning of the phases is known for the rice programs only
        stage = RICE_PHASES.get(self.state) if is_rice else None
        self._name = None if stage is None else COOKING_STAGES[stage]

    @property
    def state(self) -> int:
        """Return the number of the stage."""
        return int(self.data["phase"])

    @property
    def name(self) -> str | None:
        """Return the name of the stage or None if it's unknown."""
        return self._name

    @property
    def rice_id(self) -> int:
        """Return the id of the rice."""
        return int(self.data["rice"], 16)

    @property
    def taste(self) -> int:
        """Return the hardness of the rice in three steps."""
        return int(self.data["taste"])

    @property
    def taste_phase(self) -> int:
        """Return the hardness of the rice in three steps."""
        return self.taste


class K1Pro1Status(DeviceStatus):
    """State of the cooker."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported number if it's unknown."""
        return MODES.get(self.data["status"], str(self.data["status"]))

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.mode in IDLE_MODES

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the current temperature is always reported."""
        return False

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        # Position at the menu (1 byte), recipe id (4 bytes) and name
        return int(self.data["menu"][2:10], 16)

    @property
    def favorite(self) -> None:
        """Return None because the cooker has no favorite."""
        return None

    @property
    def temperature(self) -> int:
        """Return the current temperature."""
        return int(self.data["temp"])

    @property
    def remaining(self) -> int | None:
        """Return the remaining minutes of the cooking process."""
        if self.mode == Mode.PRE_COOK:
            # The cooker reports the time of day at which the meal is ready only
            return None
        if self.mode != Mode.RUNNING:
            return 0
        if self.program_id == KEEP_WARM_ID:
            # The elapsed time is reported
            return max(self.duration - int(self.data["t_left"]), 0)
        return int(self.data["t_left"])

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return int(self.data["t_cook"])

    @property
    def stage(self) -> K1Pro1Stage | None:
        """Return the current cooking stage."""
        if self.mode != Mode.RUNNING:
            return None
        return K1Pro1Stage(self.data, self.program_id in (FINE_RICE_ID, QUICK_RICE_ID))

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["errorcode"], ERRORS)

    @property
    def is_lid_open(self) -> bool | None:
        """Return True if the lid is open. It's unknown unless the cooker is used."""
        if self.mode == Mode.WAITING or self.data["c_enable"] is None:
            return None
        return int(self.data["c_enable"]) == LID_OPEN

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        if self.data["en_backlit"] is None:
            return None
        return DisplaySettings(display_always_on=self.data["en_backlit"] == 1)


class K1Pro1Profile(CookingProfile):
    """Cooking profile of the chunmi.cooker.k1pro1."""

    _lengths = (132,)
    _offset = 8

    @property
    def recipe_id(self) -> int:
        """Return the id of the recipe."""
        return int.from_bytes(self._data[3:7], "big")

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
        # Soft (0), moderate (1) or rigid (2)
        self._data[19] = (hardness > 33) + (hardness > 67)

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


class K1Pro1(Cooker):
    """The chunmi.cooker.k1pro1."""

    _supported_models = ["chunmi.cooker.k1pro1"]
    profile_class = K1Pro1Profile
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *ERRORS.values())
    stage_names = tuple(COOKING_STAGES[stage] for stage in RICE_PHASES.values())
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.TASTE,
            Feature.ERROR,
            Feature.LID,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "01050000000001e10100000000000c800200000100aa00000000000000006e10082b126e1412698caa555555550014280a6e0c02050506050505055a14040a0c0c0d00040505060a0f086e782000280a5a28036468686a04040405000078000018000102020204040405060707080c121218281e2d2d370000000000000000000000903f",
        "quick_rice": "01050100000002e10028000000000c800200000100aa00000000000000006e10082b056e1412698caa55555555001428145a10070707070e0e0e105a14060a0c0c0e00090909091e14046e78200028065a28036468686a03030303000078000018030203030304040405070c0c0c0e121218280f0f0f320000000000000000000000f993",
        "congee": "01050200000003e2011e040000280c800000000100aa0000000000000000145a46736e140f200000027382736e14002000001e735f736e140c200000017882736e1400200000f07d82735a3700200014000000000000000000000000000000000000000001507896040404045f624b085555555580192032046e000000000000000040d7",
        "keep_warm": "010503000000040c18000000000018801000000100aa00000000000000007891826e6e140020000000464b6e6e140a2000000000000000000000000000000000000000000000f08282446e14002008080000000000000000000000000000000000000000020000000000000000000000000000000000000000000000000000000000f639",
        "brown_rice": "01050400000005e10128000000000c800200000100aa00000000000000006e10082a326e1412698caa55555555001428145a10050505050c0e0e105a14060a0c0c0e00191919191e14066e6e200010045a28035a5a5a5a060605053000000000000002030303030404040303030300121218100f0f0f3200000000000000000000001168",
        "stewed_soup": "01050500000006650100040001000c800400000100aa0000000000000000145a46736e140f200000027382736e14002000001e6969736e140c200000017882736e1400200000f07d82735a1000200000000000000000000000000000000000000000000001507896020202025f634b08545656568000000000000000000000000000253e",
        "cake": "010506000000078800320100002818001200000100aa0000000000000000000000000000000000002891826c6e14002000140f6c82736e140a200014000000000000000000003c87826c6e14002000140000000000000000000000000000000000000000000000000000000000003c0a0000000087000000000000000000000000002993",
        "yogurt": "010507000000080908000c00060018801000000100aa00000000000000001e23736e6e1405200000000000000000000000000000000000000000000000000000000000000000f06e73246e140020000c00000000000000000000000000000000000000000200000000000000000000000000000049000000002900000000000000001720",
        "tasty_rice": "0105050000000961010f000000000c800200000100aa00000000000000006e10082b126e1412698caa55555555001428145a1005070708090909095a14060d0d0d0f001e1e1e1e0a14066e782000280a5a280350505050000404050000000000180302030303020202020607070800121218281e2d2d37000000000000000000000015e4",
        "reheat": "0105050000000b240019001e000a18800400000100aa000000000000000000000000000000000000000000000000000000000f5546736e140a200000000000000000000000001482735f5a1408201800000000000000000000000982735a6e140020100a000000000808080869694b0a000000008700000000000000000000000000f25f",
        "extra_quick_rice": "0105050000000a61001e000000000c800200000100aa00000000000000006e10082b006e141278a0be55555555001428145a1005070708090909095a140614140e0e00050505050a14076e78200028035a2803505050500004040500000000001803020303030202020212120c0c12121218281e2d2d37000000000000000000000096d8",
    }

    def status(self) -> K1Pro1Status:
        """Fetch the state."""
        # The cooker must be asked for each property separately
        data = {name: self.send("get_prop", [name])[0] for name in PROPERTIES}
        for name in OPTIONAL_PROPERTIES:
            data[name] = self._get_optional_property(name)
        data["en_backlit"] = self._get_optional_property(
            "en_backlit", "get_interaction"
        )
        return K1Pro1Status(data)

    def start(self, profile: str) -> None:
        """Start cooking a profile."""
        recipe_id = self.parse_profile(profile).recipe_id
        name = RECIPE_NAMES.get(recipe_id, UNKNOWN_RECIPE_NAME).encode("gbk")
        # The cooker expects the name and the profile at fixed positions. Two
        # parameters don't work because python-miio separates them by an additional
        # space. The name must have the maximum length, the separator is skipped.
        super().start(f"{name.ljust(RECIPE_NAME_LENGTH, bytes(1)).hex()},,,{profile}")

    def _send_stop_command(self) -> None:
        """Stop cooking or cancel the delayed start."""
        self.send("cancel_cooking", [])

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting and retain the other ones."""
        # The cooker must be asked for each setting separately
        settings = [self.send("get_interaction", [name])[0] for name in SETTINGS]
        *flags, timeout = settings
        # The cooker replaces invalid values
        if any(flag not in (0, 1) for flag in flags) or (
            timeout not in LID_OPEN_TIMEOUTS
        ):
            raise CookerException(f"Unexpected settings: {settings}")
        self.send("set_interaction", [int(value), *settings[1:]])
