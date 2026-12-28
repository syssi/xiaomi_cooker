"""Error numbers of the cookers."""

from typing import Any

NO_ERROR = "none"

# Known at all models which report an error number
SENSOR_ERRORS = {
    9: "top_sensor_failure",
    10: "bottom_sensor_failure",
    11: "communication_failure",
}
ERRORS = {
    1: "lid_open",
    2: "no_pot",
    3: "high_voltage",
    4: "low_voltage",
    5: "lid_too_hot",
    6: "pot_too_hot",
    7: "electronics_too_hot",
    8: "electronics_sensor_failure",
    **SENSOR_ERRORS,
}


def get_error(code: Any, errors: dict[int, str]) -> str | None:
    """Return the reason of a failure or the reported number if it's unknown.

    None is returned if the cooker doesn't report an error number.
    """
    if code is None:
        return None
    try:
        number = int(code)
    except ValueError:
        return f"Error {code}"
    if number == 0:
        return NO_ERROR
    return errors.get(number, f"Error {number}")
