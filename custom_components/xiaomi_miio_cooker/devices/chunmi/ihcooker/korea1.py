"""Support for the chunmi.ihcooker.korea1.

Provides the state and the stop command only. Heating isn't started remotely for
safety reasons.
"""

from collections import defaultdict

from ..cooker.errors import NO_ERROR
from ..cooker.interface import Cooker, Feature
from .common import ERRORS
from .exp1 import MODES, PROPERTIES, Exp1Status


class Korea1Status(Exp1Status):
    """State of the chunmi.ihcooker.korea1."""

    _encoding = "cp949"


class Korea1(Cooker):
    """The chunmi.ihcooker.korea1."""

    _supported_models = ["chunmi.ihcooker.korea1"]
    # An unattended induction cooker is dangerous: Heating can't be started
    programs = {}
    profile_class = None
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *ERRORS.values())
    features = frozenset({Feature.HEATING_DETAILS, Feature.ERROR})

    def status(self) -> Korea1Status:
        """Fetch the state."""
        values = self.send("get_prop", ["all"])
        return Korea1Status(
            defaultdict(lambda: None, zip(PROPERTIES, values, strict=False))
        )

    def _send_stop_command(self) -> None:
        """Stop heating. The last two digits identify the model."""
        self.send("set_func", ["end030305"])
