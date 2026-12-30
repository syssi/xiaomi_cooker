"""Common protocol of the chunmi.cooker.wy3, chunmi.cooker.wy4 and chunmi.cooker.eh3."""

import re
import time

from .device_settings import DisplaySettings
from .interface import Feature, Mode
from .miot import FINISH, MODES, MiotCooker, MiotProfile, MiotStatus, parse_history
from .profile import CookerException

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

# Fine rice and quick rice. The order depends on the model.
RICE_IDS = (1, 2)
KEEP_WARM_ID = 4
# Other recipes don't belong to a button of the cooker
LAST_MENU_ID = 4
TEMPORARY_POSITION = 5

# Display always on, unknown, mute the notification and unknown. A byte each.
# The last byte must be written but isn't reported by all models.
SETTING_PATTERN = re.compile(r"[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
SETTING_LENGTH = 8

# Seconds between the confirmation of a finished program and the next start
CONFIRMATION_DELAY = 0.5


class WyStatus(MiotStatus):
    """State of the cooker."""

    _faults = FAULTS
    _keep_warm_id = KEEP_WARM_ID

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        # Not reported by all models
        if self.data.get("no_pan_flag"):
            return "no_pot"
        return super().error

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        if (setting := self.data["setting"]) is None:
            return None
        return DisplaySettings(display_always_on=setting.startswith("01"))


class WyProfile(MiotProfile):
    """Cooking profile. The defaults belong to the chunmi.cooker.wy3 and wy4."""

    _lengths: tuple[int, ...] = (133,)

    def mark_as_temporary(self) -> None:
        """Don't replace the recipe which is stored at the cooker."""
        if self.recipe_id > LAST_MENU_ID:
            self._data[2] = TEMPORARY_POSITION
            self._data[7] &= 0x7F


class WyCooker(MiotCooker):
    """Common part of the models."""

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
        data = self._get_properties(REQUIRED_PROPERTIES)
        data["setting"] = self._get_optional_result("get_setting", SETTING_DATA)
        data["temperature_history"] = None
        # Recorded by the rice programs only
        if MODES.get(data["status"]) == Mode.RUNNING and data["menu_id"] in RICE_IDS:
            data["temperature_history"] = parse_history(
                self._get_optional_result("get_temp_history", TEMPERATURE_HISTORY_DATA)
            )
        return self.status_class(data)

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is idle."""
        parsed = self.profile_class(profile)
        parsed.mark_as_temporary()

        mode = MODES.get(self._get_property(2, 1))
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
