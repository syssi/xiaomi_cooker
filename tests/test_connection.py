"""Tests of the connection to the devices."""

from datetime import datetime
from typing import Any
from unittest.mock import MagicMock, patch

from miio.protocol import Message

from custom_components.xiaomi_miio_cooker.devices import COOKERS
from custom_components.xiaomi_miio_cooker.devices.connection import ConnectedDevice

from .conftest import HOST, TOKEN


class FakeSocket:
    """Socket of a device which doesn't answer the first request."""

    def __init__(self) -> None:
        """Initialize the socket."""
        self.ids: list[int] = []

    def settimeout(self, timeout: float) -> None:
        """Ignore the timeout."""

    def sendto(self, data: bytes, address: tuple[str, int]) -> None:
        """Store the sequence number of the request."""
        message = Message.parse(data, token=bytes.fromhex(TOKEN))
        self.ids.append(message.data.value["id"])

    def recvfrom(self, size: int) -> tuple[bytes, tuple[str, int]]:
        """Answer the last request."""
        if len(self.ids) == 1:
            raise TimeoutError
        response: dict[str, Any] = {"id": self.ids[-1], "result": ["ok"]}
        header = {
            "length": 0,
            "unknown": 0,
            "device_id": b"\0\0\0\1",
            "ts": datetime(1970, 1, 2),
        }
        message = {
            "data": {"value": response},
            "header": {"value": header},
            "checksum": 0,
        }
        return Message.build(message, token=bytes.fromhex(TOKEN)), (HOST, 54321)


def test_sequence_is_continued() -> None:
    """A new connection must not reuse the numbers of the previous one."""
    handshake = MagicMock()
    handshake.checksum = bytes(16)
    handshake.header.value.device_id = b"\0\0\0\1"
    handshake.header.value.ts = datetime(1970, 1, 2)
    socket = FakeSocket()

    with (
        patch("miio.miioprotocol.socket.socket", return_value=socket),
        patch("miio.miioprotocol.MiIOProtocol.discover", return_value=handshake),
        patch.object(ConnectedDevice, "_connections", {}),
    ):
        for device_class in (ConnectedDevice, COOKERS["chunmi.cooker.normal2"]):
            device = device_class(HOST, TOKEN)
            assert device.send("get_prop", ["all"]) == ["ok"]
            assert device.send("get_prop", ["all"]) == ["ok"]

    # The library skips 100 numbers if there is no response
    assert socket.ids == [1, 102, 103, 104, 105]
