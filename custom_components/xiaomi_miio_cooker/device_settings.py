"""Settings which are stored at the cooker."""

from dataclasses import dataclass
from typing import Self

from miio import DeviceException
from miio.cooker import CookerStatus

# Flags of the reported settings
DISPLAY_ALWAYS_ON = 0x02
LID_WARNING = 0x08
DELAYED_LID_WARNING = 0x10


@dataclass(frozen=True)
class DeviceSettings:
    """Settings which are always written together."""

    display_always_on: bool
    lid_warning: bool
    delayed_lid_warning: bool
    display_timeout: int
    lid_open_timeout: int
    lid_warning_time: int

    @classmethod
    def from_status(cls, status: CookerStatus) -> Self:
        """Decode the settings, 0204 and 050415 for example."""
        try:
            flags = bytes.fromhex(status.data["setting"])[0]
            display_timeout, lid_open_timeout, lid_warning_time = bytes.fromhex(
                status.data["delay"]
            )
        except (IndexError, TypeError, ValueError) as err:
            raise DeviceException("Unable to decode the device settings") from err

        return cls(
            display_always_on=bool(flags & DISPLAY_ALWAYS_ON),
            lid_warning=bool(flags & LID_WARNING),
            delayed_lid_warning=bool(flags & DELAYED_LID_WARNING),
            display_timeout=display_timeout,
            lid_open_timeout=lid_open_timeout,
            lid_warning_time=lid_warning_time,
        )

    def to_parameter(self) -> str:
        """Encode the settings. The flags differ from the reported ones."""
        flags = (
            self.display_always_on
            | self.lid_warning << 1
            | self.delayed_lid_warning << 2
        )
        return (
            f"{flags:x},{self.display_timeout:x},"
            f"{self.lid_open_timeout:x},{self.lid_warning_time:x}"
        )
