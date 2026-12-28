"""Connection to the devices."""

import miio


class Device(miio.Device):
    """Device which continues the sequence number of the previous connection.

    A cooker ignores a request if its number was used some seconds ago. The library
    starts at 1 again whenever a connection is created.

    The library warns about unsupported models unless the class is named Device.
    """

    _connections: dict[str, miio.Device] = {}

    def __init__(self, ip: str, token: str) -> None:
        """Initialize the device."""
        previous = self._connections.get(ip)
        super().__init__(ip, token, start_id=previous.raw_id if previous else 0)
        self._connections[ip] = self
