"""Support for the chunmi.pre_cooker.mini1."""

from datetime import datetime
from typing import Any, cast

from miio import DeviceException
from miio.miot_device import DeviceStatus

from ..cooker.errors import get_error
from ..cooker.interface import Feature, Mode
from ..cooker.miot import (
    ERROR,
    FINISH,
    MiotCooker,
    MiotProfile,
    MiotStatus,
    is_rejected,
)
from ..cooker.profile import CookerException

REQUIRED_PROPERTIES = ("cook_status", "menu_id", "left_time", "cook_time")

STATUS_WAITING = 1
STATUS_LID_UNLOCKED = 7
MODES: dict[int, str] = {
    STATUS_WAITING: Mode.WAITING,
    2: Mode.RUNNING,
    3: Mode.AUTO_KEEP_WARM,
    4: Mode.PRE_COOK,
    STATUS_LID_UNLOCKED: "LidUnlocked",
    8: ERROR,
}
# The cooker is operated by its buttons if it reports 5 (clock) or 6 (schedule)
IDLE_STATUS = (STATUS_WAITING, 5, 6, STATUS_LID_UNLOCKED)

LID_LOCKED = 1

# Zero if the cooker doesn't use pressure
STAGES = {
    1: "Heat up",
    2: "Build up pressure",
    3: "Hold pressure",
}

ERRORS = {
    3: "high_voltage",
    4: "low_voltage",
    5: "pot_too_hot",
    10: "bottom_sensor_failure",
    11: "communication_failure",
}

# Property id of the parameter of the start command
PROFILE = 1

KEEP_WARM_ID = 5
SOFT = 2

# The recipe isn't stored at the cooker
TEMPORARY_POSITION = 10
WITHOUT_PRESSURE = 0x55
# Time the pressure is held. The time of the default level is used if it isn't set.
HOLD_TIME = 64
DEFAULT_LEVEL = 131
LEVELS = 135
UNSET = b"\xff\xff"


class PreMini1Stage(DeviceStatus):
    """Cooking stage."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data

    @property
    def state(self) -> int:
        """Return the number of the stage."""
        return cast(int, self.data["press_status"])

    @property
    def name(self) -> str:
        """Return the name of the stage."""
        return STAGES.get(self.state, "Unknown stage")

    @property
    def description(self) -> str:
        """Return an empty text because the name is sufficient."""
        return ""

    @property
    def rice_id(self) -> None:
        """Return None because it isn't reported."""
        return None

    @property
    def taste(self) -> int | None:
        """Return the hardness of the rice in three steps."""
        taste = self.data["taste"]
        # The order is reversed compared to the rice cookers. 255 if there is none.
        return SOFT - taste if taste in range(SOFT + 1) else None

    @property
    def taste_phase(self) -> int | None:
        """Return the hardness of the rice in three steps."""
        return self.taste


class PreMini1Status(MiotStatus):
    """State of the chunmi.pre_cooker.mini1."""

    @property
    def mode(self) -> str:
        """Return the operation mode or the reported number if it's unknown."""
        status = self.data["cook_status"]
        if status == STATUS_WAITING and self.is_finished:
            return FINISH
        return MODES.get(status, str(status))

    @property
    def is_finished(self) -> bool:
        """Return True until the end of cooking is confirmed."""
        return bool(self.data["finish_flag"])

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither cooks nor waits for a delayed start."""
        return self.data["cook_status"] in IDLE_STATUS

    @property
    def is_lid_unlocked(self) -> bool:
        """Return True unless the lid is locked."""
        return bool(self.data["cover_state"] != LID_LOCKED)

    @property
    def program_id(self) -> int:
        """Return the recipe id of the selected program."""
        return int(self.data["menu_id"], 16)

    @property
    def temperature(self) -> int | None:
        """Return the current temperature."""
        temperature = self.data["temperature"]
        return None if temperature is None else int(temperature)

    @property
    def remaining(self) -> int:
        """Return the remaining minutes until the meal is ready."""
        if self.mode in (Mode.PRE_COOK, Mode.RUNNING) or (
            self.mode == Mode.AUTO_KEEP_WARM and self.program_id == KEEP_WARM_ID
        ):
            return int(self.data["left_time"])
        return 0

    @property
    def duration(self) -> int:
        """Return the cooking duration in minutes."""
        return int(self.data["cook_time"])

    @property
    def stage(self) -> PreMini1Stage | None:
        """Return the current cooking stage."""
        if self.mode == Mode.RUNNING and self.data["press_status"]:
            return PreMini1Stage(self.data)
        return None

    @property
    def error(self) -> str | None:
        """Return the reason of a failure or the number if it's unknown."""
        return get_error(self.data["error_code"], ERRORS)


class PreMini1Profile(MiotProfile):
    """Cooking profile of the chunmi.pre_cooker.mini1.

    The duration is the time the pressure is held.
    """

    _lengths = (150,)

    @property
    def duration(self) -> int:
        """Return the duration in minutes. Zero if the pressure isn't held."""
        hours, minutes = hold_time = self._data[HOLD_TIME : HOLD_TIME + 2]
        if hold_time == UNSET:
            return self._data[LEVELS + self._data[DEFAULT_LEVEL]]
        # The first byte contains minutes unless the flag is set
        return (hours & 0x7F) * 60 + minutes if hours & 0x80 else hours

    @property
    def is_duration_adjustable(self) -> bool:
        """Return True if the pressure is held for an adjustable time."""
        return self._data[22] != WITHOUT_PRESSURE and super().is_duration_adjustable

    @property
    def is_taste_supported(self) -> bool:
        """Return False because the hardness of the rice can't be changed."""
        return False

    def set_duration(self, minutes: int) -> None:
        """Set the time the pressure is held in minutes."""
        if not self.is_duration_adjustable:
            raise CookerException("The duration of this cooking profile is fixed")
        if not self.min_duration <= minutes <= self.max_duration:
            raise CookerException(
                f"Invalid duration: {minutes}. The cooking profile supports "
                f"{self.min_duration} to {self.max_duration} minutes"
            )
        if minutes != self.duration:
            hours, minutes = divmod(minutes, 60)
            self._data[HOLD_TIME : HOLD_TIME + 2] = bytes([0x80 | hours, minutes])

    @property
    def _delayed_duration(self) -> int:
        """Return the minutes including the time to build up and release pressure."""
        return self._get_minutes(0) + self.duration + self._data[21]

    @property
    def schedule(self) -> int:
        """Return the delay of the start in minutes. Zero if it isn't delayed."""
        if not self._data[14] & 0x80:
            return 0
        ready = (self._data[14] & 0x7F) * 60 + (self._data[15] & 0x7F)
        # An invalid delay is negative or zero
        return ready - self._delayed_duration or -1

    def mark_as_temporary(self) -> None:
        """Don't replace a recipe which is stored at the cooker."""
        # Keep warm is recognized by its position. It replaces itself.
        if self.recipe_id != KEEP_WARM_ID:
            self._data[2] = TEMPORARY_POSITION


class PreMini1(MiotCooker):
    """The chunmi.pre_cooker.mini1."""

    _supported_models = ["chunmi.pre_cooker.mini1"]
    # https://home.miot-spec.com/spec/chunmi.pre_cooker.mini1
    # Never call the action 5.3: It resets the cooker
    _mappings = {
        "chunmi.pre_cooker.mini1": {
            "left_time": {"siid": 2, "piid": 5},
            "temperature": {"siid": 2, "piid": 7},
            "taste": {"siid": 5, "piid": 2},
            "cook_status": {"siid": 5, "piid": 4},
            "menu_id": {"siid": 5, "piid": 7},
            "press_status": {"siid": 5, "piid": 8},
            "cook_time": {"siid": 5, "piid": 9},
            "cover_state": {"siid": 5, "piid": 11},
            "finish_flag": {"siid": 5, "piid": 12},
            "error_code": {"siid": 5, "piid": 15},
            "cooking_start": {"siid": 5, "aiid": 1},
            "cooking_cancel": {"siid": 5, "aiid": 4},
        }
    }
    profile_class = PreMini1Profile
    features = frozenset({Feature.ERROR, Feature.LID_LOCK})
    programs = {
        "fine_rice": "02030000000001e40013001900060000000002050a14000000000000000500913c2012011900737d2020010100917d2000010d00af7820ff010a00ff9120ff00ffffff7320ff000000917d2000000000917d2000000000917d2000000000917d20000a0020207d18a5000000000e0020208020a500000000140020208620a50000000004070604020a0c0e10121416181a000000c534",
        "congee": "02030100000002e5000e0100000a000000000205061e000000000000000005917d2000011900697d2020010003917d2000010000917d20ff011e00917d20ff00ffffa57820ff000000a5782000000000a5782000000000916e2000000000916e200008001818911891000000000e00202091209100000000140020209120910000000005080705030e1114181c1e202224000000ccc5",
        "poultry": "02030300000004e0000c0100000a00000000010508140000000000000000058c7d2000011900697d20200100038c7d20000100008c7d20ff011e008c7d20ff00ffffa57d20ff000000a5782000000000a57820000000008c7820000000008c78200008001818911891000000000e0020209120910000000014002020912091000000000407060402090c0f1215181b1e210000000054",
        "beef_and_lamb": "02030200000003e1000c0100000a00000000010506140000000000000000058c7d2000011900697d20200100038c7d20000100008c7d20ff011e008c7d20ff00ffffa57d20ff000000a5782000000000a5782000000000917820000000009178200008001818911891000000000e0020209120910000000014002020912091000000000608080604090c0f12171c21262b000000a706",
        "pork": "0203090000000ce0000c010000090000000003050c14000000000000000005917d2000011900697d2020010003917d2000010000917d20ff011e00917d20ff00ffffa57820ff000000a578200a000000a57820ff000000916e2000000000916e200008001818911891000000000e0020209120910000000014002020912091000000000409070401090c0f1215181b1e21000000bfb9",
        "beans_and_tendons": "02030700000008e3000c0100000a0000000000050619000000000000000005917d2000011900697d2020010003917d2000010000917d20ff011e00917d20ff00ffffa57820ff000000a5782000000000a5782000000000917820000000009178200008001818911891000000000e0020209120910000000014002020912091000000000609080605111315191c21262b30000000b9b6",
        "stewed_soup": "02030500000006e6000c0100000a0000000003050c14000000000000000005917d2000011900697d2020010003917d2000010000917d20ff011e00917d20ff00ffffa57820ff000000a578200a000000a57820ff000000916e2000000000916e200008001818911891000000000e0020209120910000000014002020912091000000000407060402090c0f1215181b1e21000000da91",
        "keep_warm": "02030400000005071800000000000000000055000000550000000000000005917d2000012300917d200e010100917d2004011e00917d20ff010a00917820ff00ffff917820ff0000009178200a000000917820ff001e00916e2000000000916e200008001818911891000000000e00202091209100000000140020209120910000000004070604021412100e0c0a08060400000084bc",
        "warm_up_rice": "02030a0000000b00000a000a000a0000000055050a00550000000000000005913c2012010f00737d2018010000917d200001000091732014010000ff9120ff000a0091692012000000917d2000000000917d2000000000917d2000000000917d20000a0020207d18a5000000000e0020208020a500000000140020208620a50000000004070604020a0a0a0a0a0a0a181a0000008d0e",
        "reheat": "02030b0000000de5000a000a000a000000005505061e550000000000000005917d2000010f00697d2014010100917d2000010000917d20ff010000917d20ff000a00a569200f000000a5782000000000a5782000000000916e2000000000916e200008001818911891000000000e00202091209100000000140020209120910000000005080705030e110a0a0a0a0a0a2400000023f8",
    }

    def parse_profile(self, profile: str) -> PreMini1Profile:
        """Return the validated profile.

        Only the provided programs are accepted because other profiles must not be used
        to cook under pressure.
        """
        parsed = PreMini1Profile(profile)
        for program in self.programs.values():
            expected = PreMini1Profile(program)
            if expected.recipe_id != parsed.recipe_id:
                continue
            if expected.duration != parsed.duration:
                expected.set_duration(parsed.duration)
            if parsed.schedule:
                expected.set_schedule(parsed.schedule, datetime.now())
            if expected.auto_keep_warm != parsed.auto_keep_warm:
                expected.set_auto_keep_warm(parsed.auto_keep_warm)
            if expected.to_hex() == parsed.to_hex():
                return parsed
        raise CookerException("The cooking profile isn't known to be safe")

    def status(self) -> PreMini1Status:
        """Fetch the state."""
        return PreMini1Status(self._get_properties(REQUIRED_PROPERTIES))

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is ready."""
        parsed = self.parse_profile(profile)
        parsed.mark_as_temporary()

        status = self.status()
        if status.mode not in (Mode.WAITING, FINISH):
            raise CookerException(f"The cooker isn't ready: {status.mode}")
        if status.is_lid_unlocked:
            raise CookerException("The lid must be closed and locked")
        if status.is_finished:
            self._confirm_end()
        super().start(parsed.to_hex())

    def _send_start_command(self, profile: str) -> None:
        """Start cooking a profile."""
        self._call("cooking_start", {PROFILE: profile})

    def _send_stop_command(self) -> None:
        """Stop cooking, cancel the delayed start or confirm the end."""
        rejection: DeviceException | None = None
        try:
            self._call("cooking_cancel")
        except DeviceException as err:
            if not is_rejected(err):
                raise
            rejection = err

        status = self.status()
        # The command is rejected if there is nothing to stop
        if rejection and not status.is_idle:
            raise rejection
        if status.is_finished:
            self._confirm_end()

    def _confirm_end(self) -> None:
        """Confirm the end of cooking."""
        response = self.set_property("finish_flag", 0)
        try:
            code = response[0]["code"]
        except (IndexError, KeyError, TypeError) as ex:
            raise CookerException(f"Unexpected response: {response}") from ex
        if code != 0:
            raise CookerException(f"The cooker rejected the command: Error {code}")
