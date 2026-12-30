"""Common protocol of the chunmi.cooker.wy3, chunmi.cooker.wy4 and chunmi.cooker.eh3."""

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

# https://home.miot-spec.com/spec/chunmi.cooker.wy3
# https://home.miot-spec.com/spec/chunmi.cooker.wy4
MAPPING = {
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
# Fine rice and quick rice. The order depends on the model.
RICE_IDS = (1, 2)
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
# The last byte must be written but isn't reported by all models.
SETTING_PATTERN = re.compile(r"[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
SETTING_LENGTH = 8

# Seconds between the confirmation of a finished program and the next start
CONFIRMATION_DELAY = 0.5


class WyStage(DeviceStatus):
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


class WyStatus(DeviceStatus):
    """State of the cooker."""

    # Reasons of a failure by number
    _faults: dict[int, str] = FAULTS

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
    def stage(self) -> WyStage | None:
        """Return the current cooking stage."""
        return WyStage(self.data) if self.mode == Mode.RUNNING else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        # Not reported by all models
        if self.data.get("no_pan_flag"):
            return "no_pot"
        return get_error(self.data["fault"], self._faults)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        if (setting := self.data["setting"]) is None:
            return None
        return DisplaySettings(display_always_on=setting.startswith("01"))


class WyProfile(CookingProfile):
    """Cooking profile. The defaults belong to the chunmi.cooker.wy3 and wy4."""

    _lengths: tuple[int, ...] = (133,)
    _offset = 8
    # The only program which supports the taste
    _fine_rice_id = FINE_RICE_ID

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
        return self.recipe_id == self._fine_rice_id

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        # Soft (0), moderate (1) or rigid (2)
        self._data[19] = (hardness > 33) + (hardness > 67)

    @property
    def _delayed_duration(self) -> int:
        """Return the cooking duration in minutes if the start is delayed."""
        return self.duration

    def set_schedule(self, minutes: int, now: datetime) -> None:
        """Start cooking after a delay in minutes. Zero disables the schedule."""
        if minutes == 0:
            super().set_schedule(minutes, now)
            return

        if not self.is_schedule_supported:
            raise CookerException("This cooking profile doesn't support a schedule")

        # The cooker expects the minutes until the meal should be ready
        if not 0 < minutes < MINUTES_PER_DAY - self._delayed_duration:
            raise CookerException(
                f"Invalid schedule: {minutes}. "
                "The meal must be ready within the next 24 hours"
            )

        self._write_schedule(minutes + self._delayed_duration, enabled=True)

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


class WyCooker(Cooker, MiotDevice):
    """Cooker which uses the MIoT protocol."""

    status_class: type[WyStatus] = WyStatus
    profile_class: type[WyProfile] = WyProfile
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.TASTE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )

    def status(self) -> WyStatus:
        """Fetch the state."""
        data = self._parse_properties(self.get_properties_for_mapping())
        if missing := [name for name in REQUIRED_PROPERTIES if data.get(name) is None]:
            raise CookerException(f"Missing properties: {', '.join(missing)}")

        data["setting"] = self._get_optional_result("get_setting", SETTING_DATA)
        data["temperature_history"] = None
        # Recorded by the rice programs only
        if MODES.get(data["status"]) == Mode.RUNNING and data["menu_id"] in RICE_IDS:
            data["temperature_history"] = self._get_history()
        return self.status_class(data)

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
        parsed = self.profile_class(profile)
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
