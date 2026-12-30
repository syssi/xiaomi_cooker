"""Common parts of the cookers which use the MIoT protocol."""

from datetime import datetime
from typing import Any, cast

from miio import DeviceError, DeviceException
from miio.miot_device import DeviceStatus, MiotDevice

from .device_settings import DisplaySettings
from .errors import get_error
from .interface import Cooker, CookingStage, Mode
from .profile import MINUTES_PER_DAY, CookerException, CookingProfile
from .stages import COOKING_STAGES, UNKNOWN_STAGE

ERROR = "Error"
FINISH = "Finish"
UPDATING = "Updating"

MODES: dict[int, str] = {
    1: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.PRE_COOK,
    4: Mode.AUTO_KEEP_WARM,
    5: ERROR,
    6: UPDATING,
    7: FINISH,
}

# Common cooking stages by the number of completed stages
RICE_STAGES = (0, 1, 3, 7, 10)
STAGE_SEPARATOR = 0xAA
# Two bytes in front of the temperatures
HISTORY_OFFSET = 2

# Other recipes don't belong to a button of the cooker
LAST_MENU_ID = 4
TEMPORARY_POSITION = 5


def parse_history(
    history: str | None, offset: int = HISTORY_OFFSET
) -> list[int] | None:
    """Return the temperatures and the separators of the cooking stages."""
    try:
        return list(bytes.fromhex(history or "")[offset:])
    except ValueError:
        return None


def is_rejected(err: DeviceException) -> bool:
    """Return True if the cooker responded but didn't provide the expected data.

    The library repeats a request if the cooker reports a temporary error. The number
    of the error is known as the cause only if all attempts fail.
    """
    return isinstance(err, (CookerException, DeviceError)) or isinstance(
        err.__cause__, DeviceError
    )


class MiotStage(DeviceStatus):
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


class MiotStatus(DeviceStatus):
    """State of the cooker."""

    # Reasons of a failure by number
    _faults: dict[int, str]
    _keep_warm_id: int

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
    def program_id(self) -> int | None:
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
        if self.program_id == self._keep_warm_id:
            # The elapsed time is reported
            return max(self.duration - minutes, 0)
        return minutes

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return int(self.data["cook_total_time"])

    @property
    def stage(self) -> CookingStage | None:
        """Return the current cooking stage."""
        return MiotStage(self.data) if self.mode == Mode.RUNNING else None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["fault"], self._faults)

    @property
    def device_settings(self) -> DisplaySettings | None:
        """Return None because the cooker doesn't report any settings."""
        return None


class MiotProfile(CookingProfile):
    """Cooking profile."""

    _offset = 8
    # The only program which supports the taste
    _fine_rice_id = 1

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

    def mark_as_temporary(self) -> None:
        """Don't replace the recipe which is stored at the cooker."""
        if self.recipe_id > LAST_MENU_ID:
            self._data[2] = TEMPORARY_POSITION
            self._data[7] &= 0x7F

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


class MiotCooker(Cooker, MiotDevice):
    """Cooker which uses the MIoT protocol."""

    def _get_properties(self, required: tuple[str, ...]) -> dict[str, Any]:
        """Fetch the properties of the mapping by name."""
        data = self._parse_properties(self.get_properties_for_mapping())
        if missing := [name for name in required if data.get(name) is None]:
            raise CookerException(f"Missing properties: {', '.join(missing)}")
        return data

    def _get_property(self, siid: int, piid: int) -> Any:
        """Fetch a single property. None if the cooker doesn't provide it."""
        response = self._parse_properties(self.get_property_by(siid, piid))
        return next(iter(response.values()), None)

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
        except DeviceException as err:
            if not is_rejected(err):
                raise
            return None
        return result if isinstance(result, str) else None
