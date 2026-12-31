"""Support for the chunmi.ihcooker.chefnic.

Provides the state and the stop command only. Heating isn't started remotely for
safety reasons.
"""

from ..cooker.errors import NO_ERROR
from ..cooker.interface import Cooker, Feature
from .common import ERRORS
from .v1 import MODES, IhCookerV1Status


class Chefnic(Cooker):
    """The chunmi.ihcooker.chefnic."""

    _supported_models = ["chunmi.ihcooker.chefnic"]
    # An unattended induction cooker is dangerous: Heating can't be started
    programs = {}
    profile_class = None
    modes = tuple(MODES.values())
    errors = (NO_ERROR, *ERRORS.values())
    features = frozenset({Feature.HEATING_DETAILS, Feature.ERROR})

    def status(self) -> IhCookerV1Status:
        """Fetch the state."""
        return IhCookerV1Status(self.send("get_prop", ["all"]))

    def _send_stop_command(self) -> None:
        """Stop heating. The last two digits identify the model."""
        self.send("set_func", ["end030307"])
