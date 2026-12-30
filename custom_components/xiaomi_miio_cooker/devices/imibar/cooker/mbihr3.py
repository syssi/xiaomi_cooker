"""Support for the cooking robot imibar.cooker.mbihr3.

It stores, measures and washes the rice before cooking. The state is provided and the
cooker can be stopped only.
"""

from typing import Any

from miio.device import DeviceStatus

from ...chunmi.cooker.errors import NO_ERROR, get_error
from ...chunmi.cooker.interface import Cooker, Feature, Mode
from ...chunmi.cooker.profile import CookerException

# The order of the values reported by the cooker
PROPERTIES = (
    "Rice_Cook",
    "State",
    "Allow",
    "Time_Ph",
    "Time_Pm",
    "Remain",
    "Remind",
    "Time_Th",
    "Time_Tm",
    "Time_Rh",
    "Time_Rm",
    "Time_Wh",
    "Time_Wm",
    "Palate",
    "Seed",
    "Size",
    "Grain",
    "Cup",
    "Cook",
    "Time_S",
    "Error",
)

# Numbers which don't match the character code
SPECIAL_NUMBERS = {"*": 44, "+": 48}
MAX_NUMBER = 59

IDLE = 0
PRE_COOK = 1
KEEP_WARM = 9

MODES: dict[int | None, str] = {
    IDLE: Mode.WAITING,
    PRE_COOK: Mode.PRE_COOK,
    **dict.fromkeys(range(2, 9), Mode.RUNNING),
    KEEP_WARM: Mode.AUTO_KEEP_WARM,
    10: Mode.CLEANING,
    11: Mode.DISINFECTING,
    12: Mode.EMPTYING_RICE_BOX,
}

STAGES = {
    PRE_COOK: "waiting_for_start",
    2: "adding_rice",
    3: "washing_rice",
    4: "cooking",
    5: "adding_water",
    6: "simmering",
    7: "boiling",
    8: "braising_rice",
    KEEP_WARM: "keeping_warm",
    10: "cleaning",
    11: "disinfecting",
    12: "emptying_rice_box",
}

# The numbers of the rice programs and of the other programs overlap
RICE = "1"
OTHER_PROGRAMS = 100
SOUP = OTHER_PROGRAMS + 1
# The duration of these programs can't be selected
PROGRAMS_WITHOUT_DURATION = (112, 113, 114)

# The remaining rice is reported in steps of 5 percent
RICE_STEP = 5

REMINDERS = {
    0: "none",
    1: "resetting",
    2: "no_pot",
    3: "lid_open",
    4: "empty_pot",
    5: "add_claypot_ingredients",
    6: "water_boils",
    7: "refill_rice",
    8: "power_failure",
    9: "check_water_supply",
    10: "check_drain",
    11: "rice_in_pot",
    12: "add_baby_porridge_ingredients",
    13: "add_porridge_ingredients",
    14: "rice_box_emptied",
    15: "best_within_two_hours",
}

# Responses to the stop command. The second one is a reminder that there is rice in
# the pot already.
STOPPED = (0, 11)


def decode(value: Any) -> int | None:
    """Return the number of a character: 0 to 9 are followed by :, ;, < and so on."""
    character = str(value)
    if character in SPECIAL_NUMBERS:
        return SPECIAL_NUMBERS[character]
    if len(character) != 1:
        return None
    number = ord(character) - ord("0")
    return number if 0 <= number <= MAX_NUMBER else None


class Mbihr3Stage(DeviceStatus):
    """Current step of the cooking robot."""

    def __init__(self, data: dict[str, Any], state: int) -> None:
        """Initialize."""
        self.data = data
        self._state = state

    @property
    def state(self) -> int:
        """Return the number of the step."""
        return self._state

    @property
    def name(self) -> str:
        """Return the name of the step."""
        return STAGES[self._state]

    @property
    def rice_id(self) -> int | None:
        """Return the variety of the rice or None if no rice is cooked."""
        if str(self.data["Rice_Cook"]) != RICE:
            return None
        return decode(self.data["Seed"])

    @property
    def taste(self) -> None:
        """Return None because the hardness of the rice isn't reported."""
        return None

    @property
    def taste_phase(self) -> None:
        """Return None because it isn't supported."""
        return None


class Mbihr3Status(DeviceStatus):
    """State of the cooking robot."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Initialize."""
        self.data = data
        self._state = decode(data["State"])

    @property
    def mode(self) -> str | None:
        """Return the operation mode or None if it's unknown."""
        return MODES.get(self._state)

    @property
    def is_idle(self) -> bool:
        """Return True if the cooker neither works nor waits for a delayed start."""
        return self._state == IDLE

    @property
    def is_temperature_history_available(self) -> bool:
        """Return False because the temperature isn't reported."""
        return False

    @property
    def program_id(self) -> int:
        """Return the number of the selected program. 0 if it's unknown."""
        if str(self.data["Rice_Cook"]) == RICE:
            return decode(self.data["Palate"]) or 0
        return OTHER_PROGRAMS + (decode(self.data["Cook"]) or 0)

    @property
    def favorite(self) -> None:
        """Return None because it isn't supported."""
        return None

    @property
    def temperature(self) -> None:
        """Return None because it isn't reported."""
        return None

    @property
    def remaining(self) -> int | None:
        """Return the minutes until the meal is ready. None if it's unknown."""
        if self._state in (IDLE, KEEP_WARM):
            return 0
        # The time isn't related to cleaning
        if self.mode not in (Mode.PRE_COOK, Mode.RUNNING):
            return None

        hours = decode(self.data["Time_Rh"])
        minutes = decode(self.data["Time_Rm"])
        if hours is None or minutes is None:
            return None
        return hours * 60 + minutes

    @property
    def duration(self) -> int | None:
        """Return the selected duration in minutes. It's unknown for rice."""
        program = self.program_id
        if program <= OTHER_PROGRAMS or program in PROGRAMS_WITHOUT_DURATION:
            return None

        duration = decode(self.data["Time_S"])
        if duration is None:
            return None
        # The duration of the soup is selected in hours
        return duration * 60 if program == SOUP else duration

    @property
    def stage(self) -> Mbihr3Stage | None:
        """Return the current step."""
        if self._state is None or self._state not in STAGES:
            return None
        return Mbihr3Stage(self.data, self._state)

    @property
    def error(self) -> str | None:
        """Return the error number. The meaning of the numbers is unknown."""
        return get_error(decode(self.data["Error"]), {})

    @property
    def remaining_rice(self) -> int | None:
        """Return the remaining rice of the box in percent."""
        steps = decode(self.data["Remain"])
        return None if steps is None else steps * RICE_STEP

    @property
    def reminder(self) -> str | None:
        """Return the reminder or its number if it's unknown."""
        number = decode(self.data["Remind"])
        return None if number is None else REMINDERS.get(number, f"Reminder {number}")

    @property
    def device_settings(self) -> None:
        """Return None because they aren't supported."""
        return None


class Mbihr3(Cooker):
    """The imibar.cooker.mbihr3."""

    _supported_models = ["imibar.cooker.mbihr3"]
    programs = {}
    modes = tuple(MODES.values())
    errors = (NO_ERROR,)
    reminders = tuple(REMINDERS.values())
    stage_names = tuple(STAGES.values())
    features = frozenset({Feature.ERROR, Feature.RICE_BOX})
    # Shown if the program was started at the cooker
    program_names = {
        1: "porridge",
        2: "thick_porridge",
        3: "baby_porridge",
        4: "cantonese_porridge",
        6: "sweet_rice",
        8: "claypot_rice",
        9: "quick_rice",
        101: "soup",
        102: "steamed_buns",
        103: "steamed_dumplings",
        104: "steamed_fish",
        105: "steamed_pork_ribs",
        106: "steamed_sweet_potatoes",
        107: "steamed_corn",
        108: "rice_dumplings",
        109: "dumplings",
        110: "noodles",
        111: "rice_noodles",
        112: "cake",
        113: "warm_up_rice",
        114: "keep_warm",
    }

    def status(self) -> Mbihr3Status:
        """Fetch the state."""
        # All properties are requested at once without their names
        values = self.send("get_prop", [])
        if len(values) < len(PROPERTIES):
            raise CookerException(f"Incomplete state: {values}")
        return Mbihr3Status(dict(zip(PROPERTIES, values, strict=False)))

    def _send_stop_command(self) -> None:
        """Stop the current process."""
        # The response consists of the state and the reason of a rejected command
        response = self.send("Set_Off", ["1"])
        if len(response) < 2 or decode(response[1]) not in STOPPED:
            raise CookerException(f"The cooker refused to stop: {response}")
