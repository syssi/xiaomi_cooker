"""Support for the chunmi.cooker.wy3."""

from datetime import datetime
import re
import time
from typing import Any, cast

from miio import DeviceError
from miio.miot_device import DeviceStatus, MiotDevice

from .device_settings import DisplaySettings
from .errors import get_error
from .interface import Cooker, Feature, Mode
from .profile import MINUTES_PER_DAY, CookerException, CookingProfile
from .stages import COOKING_STAGES, UNKNOWN_STAGE

ERROR = "Error"
FINISH = "Finish"
UPDATING = "Updating"

_MAPPINGS = {
    "chunmi.cooker.wy3": {
        # https://home.miot-spec.com/spec/chunmi.cooker.wy3
        "status": {"siid": 2, "piid": 1},
        "fault": {"siid": 2, "piid": 2},
        "menu_id": {"siid": 3, "piid": 1},
        "cook_total_time": {"siid": 3, "piid": 2},
        "left_time": {"siid": 3, "piid": 3},
        "rice_type": {"siid": 3, "piid": 8},
        "taste": {"siid": 3, "piid": 9},
        "no_pan_flag": {"siid": 3, "piid": 21},
        "cooking_start": {"siid": 3, "aiid": 1},
        "cooking_cancel": {"siid": 3, "aiid": 2},
        "set_setting": {"siid": 3, "aiid": 5},
        "get_setting": {"siid": 3, "aiid": 6},
        "get_temp_history": {"siid": 3, "aiid": 9},
    }
}
REQUIRED_PROPERTIES = ("status", "menu_id", "cook_total_time", "left_time")

# Property ids of the parameters and the results
COOK_DATA = 10
SETTING_DATA = 12
TEMPERATURE_HISTORY_DATA = 18

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.PRE_COOK,
    4: Mode.AUTO_KEEP_WARM,
    5: ERROR,
    6: UPDATING,
    7: FINISH,
}

FAULTS = {
    1: "no_pot",
    2: "high_voltage",
    3: "low_voltage",
    4: "pot_too_hot",
    5: "lid_too_hot",
    6: "electronics_too_hot",
    7: "electronics_sensor_failure",
    8: "top_sensor_failure",
    9: "bottom_sensor_failure",
    10: "communication_failure",
    11: "electronics_failure",
}

FINE_RICE_ID = 1
QUICK_RICE_ID = 2
KEEP_WARM_ID = 4
# Other recipes don't belong to a button of the cooker
LAST_MENU_ID = 4
TEMPORARY_POSITION = 5

# Common cooking stages by the number of completed stages
RICE_STAGES = (0, 1, 3, 7, 10)
STAGE_SEPARATOR = 0xAA
# Two bytes in front of the temperatures
HISTORY_OFFSET = 2

# Display always on, unknown, mute the notification and unknown. A byte each.
# The last byte must be written but isn't reported.
SETTING_PATTERN = re.compile(r"[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
SETTING_LENGTH = 8

# Seconds between the confirmation of a finished program and the next start
CONFIRMATION_DELAY = 0.5


class Wy3Stage(DeviceStatus):
    """Cooking stage."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data
        state = self.state
        self._texts = (
            COOKING_STAGES[RICE_STAGES[state]]
            if state is not None and state < len(RICE_STAGES)
            else UNKNOWN_STAGE
        )

    @property
    def state(self) -> int | None:
        """Return the number of completed stages. Known for the rice programs only."""
        history = self.data["temperature_history"]
        return history.count(STAGE_SEPARATOR) if history else None

    @property
    def name(self) -> str:
        """Return the name of the stage."""
        return self._texts[0]

    @property
    def description(self) -> str:
        """Return the description of the stage."""
        return self._texts[1]

    @property
    def rice_id(self) -> int | None:
        """Return the id of the rice."""
        return cast(int | None, self.data["rice_type"])

    @property
    def taste(self) -> int | None:
        """Return the hardness of the rice in three steps."""
        return cast(int | None, self.data["taste"])

    @property
    def taste_phase(self) -> int | None:
        """Return the hardness of the rice in three steps."""
        return self.taste


class Wy3Status(DeviceStatus):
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
        return self.mode in (Mode.WAITING, UPDATING, FINISH)

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the history is already part of the state."""
        return False

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        return int(self.data["menu_id"])

    @property
    def favorite(self) -> None:
        """Return None because the cooker doesn't report its favorite."""
        return None

    @property
    def temperature(self) -> int | None:
        """Return the current temperature. Known while cooking rice only."""
        temperatures = [
            value
            for value in self.data["temperature_history"] or []
            if value != STAGE_SEPARATOR
        ]
        return temperatures[-1] if temperatures else None

    @property
    def remaining(self) -> int:
        """Return the remaining minutes until the meal is ready."""
        if self.mode not in (Mode.PRE_COOK, Mode.RUNNING):
            return 0
        minutes = int(self.data["left_time"]) // 60
        if self.program_id == KEEP_WARM_ID:
            # The elapsed time is reported
            return max(self.duration - minutes, 0)
        return minutes

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return int(self.data["cook_total_time"])

    @property
    def stage(self) -> Wy3Stage | None:
        """Return the current cooking stage."""
        return Wy3Stage(self.data) if self.mode == Mode.RUNNING else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        if self.data["no_pan_flag"]:
            return FAULTS[1]
        return get_error(self.data["fault"], FAULTS)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        if (setting := self.data["setting"]) is None:
            return None
        return DisplaySettings(display_always_on=setting.startswith("01"))


class Wy3Profile(CookingProfile):
    """Cooking profile of the chunmi.cooker.wy3."""

    _lengths = (133,)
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

        # The cooker expects the minutes until the meal should be ready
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

    def mark_as_temporary(self) -> None:
        """Don't replace the recipe which is stored at the cooker."""
        if self.recipe_id > LAST_MENU_ID:
            self._data[2] = TEMPORARY_POSITION
            self._data[7] &= 0x7F


class Wy3(Cooker, MiotDevice):
    """The chunmi.cooker.wy3, which uses the MIoT protocol."""

    _mappings = _MAPPINGS
    _supported_models = list(_MAPPINGS)
    profile_class: type[Wy3Profile] = Wy3Profile
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.TASTE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )
    programs = {
        "fine_rice": "01060100000001e101000000000000800000010102aa000000000000000000a00069030103730000085a020000eb006b040103740000095a0400012d006e0501037400000a5a0401ffff00700601047600000c5a0401052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f0cff826eff691000ff826eff69100069ff5affe085",
        "quick_rice": "01060200000002e1001e0028001e00800000010002aa000000000000000000d20069030103730000075a0200012d006b040103740000075a02000182006e050003740000095a0401ffff0070060004760000095a040100280a063c0d1e91ff820e01ff05ff78826eff10ff786e02690f0cff826eff69100082826eff69100069ff5affc3bf",
        "congee": "01100300000003e2011e0400002800800000000002aa00000000000000000190552d0601004100000000000001b8552d0601004b00000000000001e0562d06000050000000000000ffff572d0600005300000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0469100f75826e0469100069005a0076f5",
        "keep_warm": "011004000000040c18001800000100000000000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0a3c0a1e915f96100100058278826eff10ff786e02690f1eff826eff691000ff826eff69100069055a0161a1",
        "brown_rice": "01060100000005e1012d0000000000800000010102aa000000000000000000a00069030103730000085a020000eb006b030103740000095a0400012d006e0401037400000a5a0401ffff00700501047600000c5a0401052d0a2d2d0a1e91ff820e01ff05ff78826eff10ff786e02690f28ff826eff691000ff826eff69100069ff5aff457e",
        "stewed_soup": "01060300000006e202000400010000800000000002aa0000000000000000019055280601003e00000000000001b855280601004600000000000001e056280600004b000000000000ffff57280600005000000000000000280a0082001e914e730e01001e82ff736e0610ff756e02690a1e75826e0469100f75826e0469100069005a00f519",
        "cake": "010605000000070801000000000000001200000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c0a089178320600001e8278636e041000826e00690fff96636e0469100082826e0069100069005a00ce2d",
        "yogurt": "010605000000080908000c00060000001200000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a0f260300915573000000008278736e001000756e0028050075826e002810ff75266e0228100069005a00047a",
        "tasty_rice": "01060100000009e1010a0000000000800000010102aa000000000000000000a00069030102730000085a020000eb006b040102740000085a0400012d006e050102740000065a0400ffff0070060102760000065a0400052d0a0f3c0a1e91ff820e01ff05ff78826eff10ff786e02690f1eff826eff691400ff826eff69100069ff5aff31a4",
        "steaming": "0106050000000ae6001e0100000a00801200000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c001e9155730e0000008278736e001000756e00690a0075826e006910ff756e6e0869100069005a005e35",
        "warm_up_rice": "0106050000000b24001e0023001900801200000002aa0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000280a003c000f91416e080000008278736e001000756e00690f0c75506e0669100082826e0869100069025004b79a",
    }

    def status(self) -> Wy3Status:
        """Fetch the state."""
        data = self._parse_properties(self.get_properties_for_mapping())
        if missing := [name for name in REQUIRED_PROPERTIES if data.get(name) is None]:
            raise CookerException(f"Missing properties: {', '.join(missing)}")

        data["setting"] = self._get_optional_result("get_setting", SETTING_DATA)
        data["temperature_history"] = None
        # Recorded by the rice programs only
        if MODES.get(data["status"]) == Mode.RUNNING and data["menu_id"] in (
            FINE_RICE_ID,
            QUICK_RICE_ID,
        ):
            data["temperature_history"] = self._get_history()
        return Wy3Status(data)

    @staticmethod
    def _parse_properties(response: Any) -> dict[str, Any]:
        """Return the properties by name. None if the cooker doesn't provide it."""
        try:
            return {
                prop["did"]: prop["value"] if prop["code"] == 0 else None
                for prop in response
            }
        except (KeyError, TypeError) as ex:
            raise CookerException(f"Unexpected response: {response}") from ex

    def _call(self, name: str, parameters: dict[int, Any] | None = None) -> Any:
        """Call an action and return its results by property id."""
        # The cooker rejects values without the property id
        response = self.call_action(
            name,
            [
                {"piid": piid, "value": value}
                for piid, value in (parameters or {}).items()
            ],
        )
        try:
            code = response["code"]
            results = {item["piid"]: item["value"] for item in response.get("out", [])}
        except (AttributeError, KeyError, TypeError) as ex:
            raise CookerException(f"Unexpected response: {response}") from ex
        if code != 0:
            raise CookerException(f"The cooker rejected the command: Error {code}")
        return results

    def _get_optional_result(self, action: str, piid: int) -> str | None:
        """Return the text provided by an action. None if there isn't any."""
        try:
            result = self._call(action).get(piid)
        except (CookerException, DeviceError):
            return None
        return result if isinstance(result, str) else None

    def _get_history(self) -> list[int] | None:
        """Fetch the temperatures and the separators of the cooking stages."""
        history = self._get_optional_result(
            "get_temp_history", TEMPERATURE_HISTORY_DATA
        )
        try:
            return list(bytes.fromhex(history or "")[HISTORY_OFFSET:])
        except ValueError:
            return None

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is idle."""
        parsed = Wy3Profile(profile)
        parsed.mark_as_temporary()

        # The status is the only requested value. The response may be empty.
        status = self._parse_properties(self.get_property_by(2, 1))
        mode = MODES.get(next(iter(status.values()), 0))
        if mode == FINISH:
            # Must be confirmed before another program can be started
            self._send_stop_command()
            time.sleep(CONFIRMATION_DELAY)
        elif mode != Mode.WAITING:
            raise CookerException("The cooker must be idle to start a program")
        super().start(parsed.to_hex())

    def _send_start_command(self, profile: str) -> None:
        """Start cooking a profile."""
        self._call("cooking_start", {COOK_DATA: profile})

    def _send_stop_command(self) -> None:
        """Stop cooking, cancel the delayed start or confirm the end."""
        self._call("cooking_cancel")

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting and retain the other ones."""
        setting = self._call("get_setting").get(SETTING_DATA)
        if not isinstance(setting, str) or not SETTING_PATTERN.fullmatch(setting):
            raise CookerException(f"Unexpected settings: {setting}")
        setting = f"{int(value):02x}{setting[2:]}".ljust(SETTING_LENGTH, "0")
        self._call("set_setting", {SETTING_DATA: setting})
