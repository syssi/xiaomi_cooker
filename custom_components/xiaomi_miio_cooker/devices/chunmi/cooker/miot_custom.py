"""Common protocol of the chunmi.cooker.r2, chunmi.cooker.r401 and chunmi.cooker.zwz02.

Everything is provided by the service "custom".
"""

from typing import Any

from .device_settings import DisplaySettings
from .errors import NO_ERROR, SENSOR_ERRORS
from .interface import Feature, Mode
from .miot import MiotCooker, MiotProfile, MiotStatus, parse_history
from .profile import CookerException

MAPPING = {
    "status": {"siid": 4, "piid": 17},
    "menu": {"siid": 4, "piid": 19},
    "cook_total_time": {"siid": 4, "piid": 20},
    "left_time": {"siid": 4, "piid": 21},
    "pre_time": {"siid": 4, "piid": 22},
    "taste": {"siid": 4, "piid": 24},
    "rice_type": {"siid": 4, "piid": 26},
    "fault": {"siid": 4, "piid": 29},
    "temperature": {"siid": 4, "piid": 30},
    "show_led": {"siid": 4, "piid": 34},
    "cooking_start": {"siid": 4, "aiid": 1},
    "cooking_cancel": {"siid": 4, "aiid": 2},
    "get_temp_history": {"siid": 4, "aiid": 6},
    "set_show_led": {"siid": 4, "aiid": 7},
}
REQUIRED_PROPERTIES = ("status", "menu", "cook_total_time", "left_time", "pre_time")

# Property ids of the parameters and the results
COOK_DATA = 15
TEMPERATURE_HISTORY_DATA = 32
SHOW_LED = 34

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    # Somebody uses the buttons of the cooker
    6: Mode.ADJUSTING,
}

# Fine rice and quick rice
RICE_IDS = (1, 2)
KEEP_WARM_ID = 4
# Keep warm, instant noodles and oden report the elapsed time
ELAPSED_TIME_IDS = (KEEP_WARM_ID, 8, 12)
# The recipe id is located at the end of the menu
RECIPE_ID_LENGTH = 8


def parse_recipe_id(menu: Any) -> int:
    """Return the recipe id of the selected program."""
    try:
        return int(menu.strip('"')[-RECIPE_ID_LENGTH:], 16)
    except (AttributeError, ValueError) as ex:
        raise CookerException(f"Unexpected menu: {menu}") from ex


class CustomStatus(MiotStatus):
    """State of the cooker."""

    _faults = SENSOR_ERRORS
    _keep_warm_id = KEEP_WARM_ID
    # Number of units per minute
    _pre_time_unit = 60

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported number if it's unknown."""
        return MODES.get(self.data["status"], str(self.data["status"]))

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.mode in (Mode.WAITING, Mode.ADJUSTING)

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        value = self.data["temperature"]
        return None if value is None else int(value)

    @property
    def remaining(self) -> int:
        """Return the remaining minutes until the meal is ready."""
        if self.mode == Mode.PRE_COOK:
            return int(self.data["pre_time"]) // self._pre_time_unit

        # The program keep warm is reported as keep warm, too
        if self.mode != Mode.RUNNING and not (
            self.mode == Mode.AUTO_KEEP_WARM and self.program_id == KEEP_WARM_ID
        ):
            return 0

        minutes = int(self.data["left_time"]) // 60
        if self.program_id in ELAPSED_TIME_IDS:
            return max(self.duration - minutes, 0)
        return minutes

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return the settings or None if they aren't reported."""
        if (value := self.data["show_led"]) is None:
            return None
        return DisplaySettings(display_always_on=bool(value))


class CustomProfile(MiotProfile):
    """Cooking profile."""

    _lengths = (176,)


class CustomCooker(MiotCooker):
    """Common part of the models."""

    modes = tuple(MODES.values())
    errors = (NO_ERROR, *SENSOR_ERRORS.values())
    status_class: type[CustomStatus] = CustomStatus
    profile_class = CustomProfile
    features = frozenset(
        {
            Feature.OWN_RECIPES,
            Feature.TASTE,
            Feature.ERROR,
            Feature.DISPLAY_ALWAYS_ON,
        }
    )

    def status(self) -> CustomStatus:
        """Fetch the state."""
        data = self._get_properties(REQUIRED_PROPERTIES)
        data["menu_id"] = parse_recipe_id(data["menu"])
        data["temperature_history"] = None
        # Recorded by the rice programs only
        if MODES.get(data["status"]) == Mode.RUNNING and data["menu_id"] in RICE_IDS:
            data["temperature_history"] = self._get_history()
        return self.status_class(data)

    def _get_history(self) -> list[int] | None:
        """Fetch the temperatures and the separators of the cooking stages."""
        history = self._get_optional_result(
            "get_temp_history", TEMPERATURE_HISTORY_DATA
        )
        # The text may be enclosed in quotation marks
        return parse_history(history.strip('"'), offset=0) if history else None

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is idle."""
        parsed = CustomProfile(profile)
        parsed.mark_as_temporary()

        # A running program must not be replaced
        status = self._get_property(4, 17)
        if MODES.get(status) != Mode.WAITING:
            raise CookerException("The cooker must be idle to start a program")
        super().start(parsed.to_hex())

    def _send_start_command(self, profile: str) -> None:
        """Start cooking a profile."""
        self._call("cooking_start", {COOK_DATA: profile})

    def _send_stop_command(self) -> None:
        """Stop cooking or cancel the delayed start."""
        self._call("cooking_cancel")

    def set_device_setting(self, key: str, value: bool | int) -> None:
        """Change the display setting."""
        self._call("set_show_led", {SHOW_LED: int(value)})
