"""Connection to the devices."""

from miio import Device


class ConnectedDevice(Device):
    """Device which continues the sequence number of the previous connection.

    A cooker ignores a request if its number was used some seconds ago. The library
    starts at 1 again whenever a connection is created.
    """

    _connections: dict[str, Device] = {}

    def __init__(self, ip: str, token: str) -> None:
        """Initialize the device."""
        previous = self._connections.get(ip)
        super().__init__(ip, token, start_id=previous.raw_id if previous else 0)
        self._connections[ip] = self
