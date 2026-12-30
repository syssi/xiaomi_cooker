"""Support for the xiaomi.cooker.cmk7."""

from miio import DeviceException

from ...chunmi.cooker.errors import NO_ERROR, SENSOR_ERRORS
from ...chunmi.cooker.interface import Feature, Mode
from ...chunmi.cooker.miot import (
    MODES,
    MiotCooker,
    MiotProfile,
    MiotStatus,
    is_rejected,
    parse_history,
)
from ...chunmi.cooker.profile import CookerException

REQUIRED_PROPERTIES = ("status", "menu_id", "cook_total_time", "left_time")

# Property ids of the parameters of the start command
AUTO_KEEP_WARM = 6
DURATION = 8
RECIPE_ID = 9
READY_TIME = 10
RICE_TYPE = 12
TASTE = 14
PROFILE = 16

FINE_RICE_ID = 1
KEEP_WARM_ID = 7
DEFAULT_RICE_TYPE = 1
DEFAULT_TASTE = 1
# Hours of keeping warm after cooking
KEEP_WARM_DURATION = 4


class Cmk7Status(MiotStatus):
    """State of the xiaomi.cooker.cmk7."""

    _faults = SENSOR_ERRORS
    _keep_warm_id = KEEP_WARM_ID

    @property
    def remaining(self) -> int:
        """Return the remaining minutes until the meal is ready."""
        if self.mode == Mode.AUTO_KEEP_WARM and self.program_id == KEEP_WARM_ID:
            # The program is reported as keep warm, too. The elapsed time is provided.
            return max(self.duration - int(self.data["left_time"]) // 60, 0)
        return super().remaining


class Cmk7Profile(MiotProfile):
    """Cooking profile of the xiaomi.cooker.cmk7."""

    _lengths = (182,)

    @property
    def taste(self) -> int:
        """Return the hardness of the rice in three steps."""
        if not self.is_taste_supported:
            return DEFAULT_TASTE
        return (self._data[19] > 33) + (self._data[19] > 67)

    def set_taste(self, hardness: int) -> None:
        """Set the hardness of the rice in percent."""
        self._data[19] = hardness

    @property
    def ready_time(self) -> int:
        """Return the minutes until the meal is ready. Zero if it isn't delayed."""
        if not self._data[14] & 0x80:
            return 0
        return (self._data[14] & 0x7F) * 60 + (self._data[15] & 0x7F)

    def set_keep_warm_duration(self) -> None:
        """Set the duration of auto keep warm if the profile doesn't provide it."""
        if self.is_auto_keep_warm_supported and not any(self._data[23:25]):
            self._data[23] = KEEP_WARM_DURATION


class Cmk7(MiotCooker):
    """The xiaomi.cooker.cmk7."""

    _supported_models = ["xiaomi.cooker.cmk7"]
    # https://home.miot-spec.com/spec/xiaomi.cooker.cmk7
    # Never write the cook mode (2.4): Some of the values reset the cooker
    _mappings = {
        "xiaomi.cooker.cmk7": {
            "status": {"siid": 2, "piid": 1},
            "fault": {"siid": 2, "piid": 2},
            "left_time": {"siid": 2, "piid": 7},
            "cook_total_time": {"siid": 2, "piid": 8},
            "menu_id": {"siid": 2, "piid": 9},
            "rice_type": {"siid": 2, "piid": 12},
            "taste": {"siid": 2, "piid": 14},
            "cooking_start": {"siid": 2, "aiid": 1},
            "cooking_cancel": {"siid": 2, "aiid": 2},
        }
    }
    profile_class = Cmk7Profile
    errors = (NO_ERROR, *SENSOR_ERRORS.values())
    features = frozenset({Feature.OWN_RECIPES, Feature.TASTE, Feature.ERROR})
    programs = {
        "fine_rice": "01100000000001e101000100010000800100010002000004000000000000002091827d7800050091822d78180a0091823c781a1e00a0ff80781affff91828078000600ffff7878ffffff91828578000d00ff828778ff000091827d7800000091827d7800ffff91826078ff00f04d0166960b02066c00780c030191560166960e02077000780c0202be5801669610020874007a0c02ffff5801669612020878007d0c0320000000000000000000000000000000004564",
        "brown_rice": "01100100000002e1012d012d012d00800100020002000004000000000000002091827d78000300a0822d781c2800a0823c781c2800a0ff85781affffa0828778000500ffff7869ffffffa0827d69001e00ff827d69ff000091827d6900000091827d6900ffff91826069ff0096490278a00801067400780c0300dc520178a00c01067600780c03010a540178a00e010776007a0b03ffff540178a00f010778007d0a032000000000000000000000000000000000fb89",
        "congee": "01100200000003e2011e0400002800800100030002000000000000000000002091827d7800000091827d7800000091827d78001e00a0ff80781cffffa0828078001e00a0ff8078ffffffa0828078001e00a0828078060f0091827d7804000091827d7800000091827d780001b949025535180206320482030002e64b0255321802062e04820300034b5002552d1802062c04820501ffff5001552a1802062a048205012000000000000000000000000000000000f685",
        "stewed_soup": "01100300000004e2011e0400010000800100040002000000000000000000002091827d7800000091827d7800000091827d78001e00a0ff7d781cffffa0827d78001e00a0ff8278ffffffa0828278001e0091828278ff0f0091827d7805000091827d7800000091827d78000191500257301802063004820300025a5002572a1802072b048203000323500257281802072a04820501ffff50015724180207260482050120000000000000000000000000000000009e08",
        "steaming": "01100400000005e6001e0100000a008001000500020000000000000000000020a0827d78000000a0827d78000000a0827d78001e00a05787781c0000a0827d7800000091ff8278ff0000918282780000009182827806ffff91827d780f000091827d7800000091827d780001915700552c1802062a04820300025a5700552a1802062b048203000323570052271802062e04820501ffff5700522418020631048205012000000000000000000000000000000000559f",
        "warm_up_rice": "01100500000006e4001e0023001900800100060002000000000000000000002091827d7800000091827d7800000091827d78000f009138717811000091827d7800000091ff8278ff0000918282780000009182827806ffff918255780e000091827d7800000091827d780000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000000000000000000000000000000ff33",
        "keep_warm": "011006000000070c0c000c00000100000100070002000000000000000000002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d6900002091827d690000a05a017873060106780678030000eb5a0178740601067806780300012d5a0278750802087a087a0501ffff5a0278760802087d087d0501200000000000000000000000000000000017f6",
    }

    def status(self) -> Cmk7Status:
        """Fetch the state."""
        data = self._get_properties(REQUIRED_PROPERTIES)
        data["temperature_history"] = None
        # Recorded by the program fine rice only
        if (
            MODES.get(data["status"]) == Mode.RUNNING
            and data["menu_id"] == FINE_RICE_ID
        ):
            data["temperature_history"] = self._get_history()
        return Cmk7Status(data)

    def _get_history(self) -> list[int] | None:
        """Fetch the temperatures and the separators of the cooking stages."""
        try:
            history = self._get_property(2, 17)
        except DeviceException as err:
            if not is_rejected(err):
                raise
            return None
        return parse_history(history) if isinstance(history, str) else None

    def start(self, profile: str) -> None:
        """Start cooking a profile if the cooker is idle."""
        parsed = Cmk7Profile(profile)
        parsed.set_keep_warm_duration()

        if MODES.get(self._get_property(2, 1)) not in (Mode.WAITING, Mode.FINISHED):
            raise CookerException("The cooker must be idle to start a program")
        super().start(parsed.to_hex())

    def _send_start_command(self, profile: str) -> None:
        """Start cooking a profile."""
        parsed = Cmk7Profile(profile)
        # All parameters are required in this order. They match the profile.
        self._call(
            "cooking_start",
            {
                DURATION: parsed.duration if parsed.is_duration_adjustable else 0,
                AUTO_KEEP_WARM: (
                    parsed.is_auto_keep_warm_supported and parsed.auto_keep_warm
                ),
                RICE_TYPE: DEFAULT_RICE_TYPE,
                TASTE: parsed.taste,
                READY_TIME: parsed.ready_time,
                RECIPE_ID: parsed.recipe_id,
                PROFILE: profile,
            },
        )

    def _send_stop_command(self) -> None:
        """Stop cooking, cancel the delayed start or confirm the end."""
        self._call("cooking_cancel")
