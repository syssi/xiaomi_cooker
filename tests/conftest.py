"""Fixtures of the Xiaomi Miio Cooker tests."""

from collections.abc import Generator
import time
from typing import Any
from unittest.mock import MagicMock, patch

from construct import ChecksumError
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant
from miio import Device, DeviceError, DeviceException
from miio.exceptions import RecoverableError
import pytest
from pytest_homeassistant.common import MockConfigEntry
from syrupy.assertion import SnapshotAssertion
from syrupy.extensions.amber import AmberSnapshotExtension

from custom_components.xiaomi_miio_cooker.const import (
    CONF_MODEL,
    DEFAULT_NAME,
    DOMAIN,
)

MODEL_NORMAL2 = "chunmi.cooker.normal2"
MODEL_NAEG1 = "chunmi.cooker.naeg1"
MODEL_MULTI = "chunmi.cooker.eh1"
MODEL_INDUCTION = "chunmi.ihcooker.exp1"
MODEL_IHCOOKER_V1 = "chunmi.ihcooker.v1"
MODEL_IHCOOKER_V2 = "chunmi.ihcooker.v2"
MODEL_CHEFNIC = "chunmi.ihcooker.chefnic"
MODEL_KOREA1 = "chunmi.ihcooker.korea1"
MODEL_EG1 = "chunmi.ihcooker.eg1"
MODEL_TW1 = "chunmi.ihcooker.tw1"
MODEL_HK1 = "chunmi.ihcooker.hk1"
MODEL_ROBOT = "imibar.cooker.mbihr3"
MODEL_EH402 = "chunmi.cooker.eh402"
# Models which report each property separately
MULTI_MODELS = (MODEL_MULTI, MODEL_EH402)
MODEL_NORMALCD1 = "chunmi.cooker.normalcd1"
MODEL_NORMALCD2 = "chunmi.cooker.normalcd2"
MODEL_K1PRO1 = "chunmi.cooker.k1pro1"
MODEL_PRE = "chunmi.pre_cooker.eh1"
MODEL_MINI1 = "chunmi.pre_cooker.mini1"
MODEL_EH3 = "chunmi.cooker.eh3"
MODEL_C301 = "chunmi.cooker.c301"
MODEL_WY3 = "chunmi.cooker.wy3"
MODEL_WY4 = "chunmi.cooker.wy4"
MODEL_CMWY3 = "chunmi.cooker.cmwy3"
MODEL_CMWY4 = "chunmi.cooker.cmwy4"
MODEL_CMK7 = "xiaomi.cooker.cmk7"
MODEL_CMC301 = "xiaomi.cooker.cmc301"
# Models which use the MIoT protocol
WY_MODELS = (
    MODEL_WY3,
    MODEL_WY4,
    MODEL_CMWY3,
    MODEL_CMWY4,
    MODEL_EH3,
    MODEL_C301,
    MODEL_CMC301,
)
MODEL_R2 = "chunmi.cooker.r2"
MODEL_R401 = "chunmi.cooker.r401"
MODEL_ZWZ02 = "chunmi.cooker.zwz02"
CUSTOM_MODELS = (MODEL_R2, MODEL_R401, MODEL_ZWZ02)

HOST = "192.168.1.15"
TOKEN = "0123456789abcdef0123456789abcdef"
MAC = "AA:BB:CC:DD:EE:FF"
UNIQUE_ID = "aa:bb:cc:dd:ee:ff"

CUSTOM = "ffffffffffff011effff01000000"
# Responses of a chunmi.cooker.normal2 with firmware version 1.2.8
IDLE = [
    "waiting", "0001", "null", "29", "60", "-1", "60",
    "0204", "050415", "0003001a", "0100", CUSTOM + "1d1e",
]  # fmt: skip
RUNNING = [
    "running", "0001", "01000042ff", "0c1a0c20", "58", "-1", "60",
    "0204", "050415", "0003001a", "0100", CUSTOM + "2f23",
]  # fmt: skip
KEEP_WARM = [
    "autokeepwarm", "0103", "1001000000", "0b1a10270b1a", "0", "1009", "10",
    "020c", "050415", "0003001a", "0100", CUSTOM + "6163",
]  # fmt: skip
FINISHED = [
    "waiting", "0100", "1101000000", "0b1a10270b1a", "60", "0", "60",
    "0204", "050415", "0003001a", "0100", CUSTOM + "5761",
]  # fmt: skip
# Response of a chunmi.ihcooker.exp1 with firmware version 1.3.6
INDUCTION_SHUTDOWN = [
    "shutdown", "01" + 32 * "00", "0013000000", "0100000000000000", "000d1404",
    "000000010000000200000003000000040000000500004e6d0000000000000000", "01",
    "0000f00a0019131300",
]  # fmt: skip

# Properties of an idle imibar.cooker.mbihr3 which weren't recorded at a device
ROBOT_IDLE = [
    "1", "0", "0", "0", "0", "?", "0", "0", "0", "0", "0",
    "0", "0", "6", "1", "3", "0", "0", "1", "1", "0",
]  # fmt: skip
# Response of a chunmi.ihcooker.v1
IHCOOKER_V1_IDLE = [
    "waiting", "02537465616d2f626f696c000000000002", "0013000000", "0100010000000000",
    "001b0a04", "00000001000000020000000300000004000000050000a4e000000dcc00000000",
    "00", "0000e60a0017130f00",
]  # fmt: skip

# Responses of a chunmi.cooker.normalcd1 with firmware version 2.0.7_0007
NORMALCD1_IDLE = [
    1, "0000000001", 0, 60, "00000e1060bee2f2", "0000000060bee2f2", "0b1e",
    1, 1, 30, 1, 2, 1, 0, 0, 1, 7, 0, 0, 0, 0, "0007570a", "00000007", 0,
]  # fmt: skip
NORMALCD1_RUNNING = [
    2, "0000000001", 7, 60, "000005ce60becbce", "0000000060becbce", "1100",
    1, 1, 102, 1, 2, 1, 0, 1, 1, 7, 1623114633, 0, 1623042485, 0, "0007570a",
    "00000009", 0,
]  # fmt: skip
NORMALCD1_STOPPED = [
    1, "0000000001", 11, 60, "00000de060bec0f1", "0000000060bec0f1", "1100",
    1, 1, 31, 1, 2, 1, 0, 1, 1, 7, 1623039285, 1, 1623042485, 0, "0007570a",
    "00000009", 0,
]  # fmt: skip


def build_device_error(code: int) -> DeviceException:
    """Return the exception of the library if the cooker reports an error."""
    error = {"code": code, "message": "user ack timeout"}
    if code not in (-30001, -9999):
        return DeviceError(error)
    # Raised after some attempts
    exception = DeviceException("Unable to recover failed command")
    exception.__cause__ = RecoverableError(error)
    return exception


class FakeCooker:
    """Answer the commands sent to the cooker."""

    def __init__(self) -> None:
        """Initialize an idle cooker."""
        self.model: str = MODEL_NORMAL2
        self.mac: str | None = MAC
        self.firmware_version: str | None = "1.2.8"
        self.mcu_firmware_version: str | None = "0026"
        self.properties: list[str] = IDLE
        self.multi_properties: dict[str, Any] = {
            "status": 1, "phase": 0, "menu": "0" * 39 + "1", "t_cook": 60,
            "t_left": 5640, "t_pre": 0, "taste": 3, "temp": 29, "rice": 7,
            "favs": "0", "akw": 1,
        }  # fmt: skip
        self.induction_properties: list[str] = INDUCTION_SHUTDOWN
        self.robot_properties: list[Any] = [*ROBOT_IDLE]
        self.stop_response: list[Any] = ["0", "0"]
        self.ihcooker_properties: list[str] = IHCOOKER_V1_IDLE
        self.normalcd1_properties: list[Any] = NORMALCD1_IDLE
        # The same protocol is used
        self.normalcd2_properties: list[Any] = NORMALCD1_STOPPED
        self.k1pro1_properties: dict[str, Any] = {
            "status": 1, "phase": 11, "menu": "0000000001" + "beabd6f3b7b9" + "0" * 16,
            "t_cook": 60, "t_left": 60, "taste": 1, "temp": 29, "rice": "0000",
            "errorcode": 0, "c_enable": 0,
        }  # fmt: skip
        self.pre_properties: dict[str, Any] = {
            "status": 1, "menu": "0109" + "0" * 35 + "5" + "050505" + "0" * 10,
            "s_cook1": 0, "t_left": 0, "t_cook": 15, "taste": 5, "temp": 24,
            "kpa": 0, "favs": "0000000100000002", "c_lock": 1, "c_status": 2,
            "e_code": 0, "setting": 0,
        }  # fmt: skip
        # Display always on, tones, push notification and lid open timeout
        self.k1pro1_settings: dict[str, Any] = {
            "en_backlit": 0, "en_coverbell": 1, "en_endbell": 0, "en_push": 1,
            "t_covercancel": 6,
        }  # fmt: skip
        # Properties of the MIoT models by service and property id, not recorded
        self.wy_properties: dict[tuple[int, int], Any] = {
            (2, 1): 1, (2, 2): 0, (3, 1): 1, (3, 2): 60, (3, 3): 0, (3, 8): 0,
            (3, 9): 1, (3, 21): 0,
        }  # fmt: skip
        # Properties of the xiaomi.cooker.cmk7, not recorded
        self.cmk7_properties: dict[tuple[int, int], Any] = {
            (2, 1): 1, (2, 2): 0, (2, 7): 0, (2, 8): 60, (2, 9): 1, (2, 12): 1,
            (2, 14): 1, (2, 17): "0000191eaa2d",
        }  # fmt: skip
        # Properties of the xiaomi.cooker.cmc301, not recorded
        self.cmc301_properties: dict[tuple[int, int], Any] = {
            (2, 1): 1, (2, 2): 0, (2, 19): 2, (2, 20): 60, (2, 21): 0, (2, 26): 1,
            (2, 28): "0000191eaa2d", (7, 1): True,
        }  # fmt: skip
        # Properties of the CUSTOM_MODELS, not recorded
        self.custom_properties: dict[tuple[int, int], Any] = {
            (4, 17): 1, (4, 19): "00000000000001", (4, 20): 60, (4, 21): 0,
            (4, 22): 0, (4, 24): 1, (4, 26): 0, (4, 29): 0, (4, 30): 24, (4, 34): 0,
        }  # fmt: skip
        # Properties of the chunmi.pre_cooker.mini1, not recorded
        self.mini1_properties: dict[tuple[int, int], Any] = {
            (2, 5): 0, (2, 7): 24.0, (5, 2): 1, (5, 4): 1, (5, 7): "00000001",
            (5, 8): 0, (5, 9): 39, (5, 11): 1, (5, 12): 0, (5, 15): 0,
        }  # fmt: skip
        # Properties of the chunmi.ihcooker.v2, not recorded
        self.ihcooker_v2_properties: dict[tuple[int, int], Any] = {
            (2, 5): 0, (3, 1): "01" + "00" * 17, (3, 2): 0, (3, 3): 1, (3, 4): 60,
            (3, 7): 24, (3, 8): 0, (3, 9): 0, (3, 13): 0, (3, 27): 0,
        }  # fmt: skip
        # Results of the actions by service, action and property id
        self.wy_results: dict[tuple[int, int], dict[int, Any]] = {
            (3, 6): {12: "000500"},
            (3, 7): {},
            (3, 9): {18: "0000191eaa2d"},
            (4, 6): {32: "191eaa2d"},
            (6, 2): {1: "00050001"},
        }
        # Error code of a changed property of the chunmi.pre_cooker.mini1
        self.mini1_set_error = 0
        # Error code by service and action id
        self.wy_errors: dict[tuple[int, int], int] = {}
        # Response of the pre_cooker to a command: 1 if it's accepted
        self.pre_result = 1
        self.history = "0"
        self.setting = "0000"
        self.error: Exception | None = None
        # Commands which change something
        self.sent: list[tuple[str, Any]] = []
        # All commands including the queries
        self.requests: list[tuple[str, Any]] = []

    def send(self, command: str, parameters: Any = None) -> Any:
        """Return the response of a command."""
        if self.error:
            raise self.error

        self.requests.append((command, parameters))
        if command == "miIO.info":
            return {
                "model": self.model,
                "mac": self.mac,
                "fw_ver": self.firmware_version,
                "mcu_fw_ver": self.mcu_firmware_version,
                "hw_ver": "ESP8266",
            }
        if command == "get_temp_history":
            if self.model == MODEL_INDUCTION:
                raise DeviceException("No response from the device")
            return [self.history]
        if command == "get_setting":
            return [self.setting]
        if command in ("get_prop", "get_interaction", "get_properties"):
            return self.get_properties(parameters)
        if command == "action":
            return self.call_miot_action(parameters)

        self.sent.append((command, parameters))
        result: list[Any] = [self.pre_result] if self.model == MODEL_PRE else ["ok"]
        if command == "set_properties" and self.model == MODEL_MINI1:
            result = [self.set_mini1_property(item) for item in parameters]
        return self.stop_response if command == "Set_Off" else result

    def get_properties(self, names: list[Any]) -> list[Any]:
        """Return the state."""
        if self.model in (
            *WY_MODELS,
            *CUSTOM_MODELS,
            MODEL_CMK7,
            MODEL_MINI1,
            MODEL_IHCOOKER_V2,
        ):
            return [self.get_miot_property(item) for item in names]
        if self.model in MULTI_MODELS:
            return [self.multi_properties.get(name, 0) for name in names]
        if self.model == MODEL_K1PRO1:
            # Further names are ignored
            return [{**self.k1pro1_properties, **self.k1pro1_settings}[names[0]]]
        if self.model == MODEL_PRE:
            return [self.pre_properties[names[0]]]
        return {
            MODEL_INDUCTION: self.induction_properties,
            MODEL_IHCOOKER_V1: self.ihcooker_properties,
            MODEL_CHEFNIC: self.ihcooker_properties,
            MODEL_KOREA1: self.induction_properties,
            MODEL_EG1: self.induction_properties,
            MODEL_TW1: self.ihcooker_properties,
            MODEL_HK1: self.ihcooker_properties,
            MODEL_NORMALCD1: self.normalcd1_properties,
            MODEL_NORMALCD2: self.normalcd2_properties,
            MODEL_ROBOT: self.robot_properties,
        }.get(self.model, self.properties)

    def get_miot_property(self, item: dict[str, Any]) -> dict[str, Any]:
        """Return a property or an error code if the cooker doesn't know it."""
        properties = {
            MODEL_CMC301: self.cmc301_properties,
            MODEL_CMK7: self.cmk7_properties,
            MODEL_IHCOOKER_V2: self.ihcooker_v2_properties,
            MODEL_MINI1: self.mini1_properties,
            **dict.fromkeys(CUSTOM_MODELS, self.custom_properties),
        }.get(self.model, self.wy_properties)
        value = properties.get((item["siid"], item["piid"]))
        return (
            {**item, "code": -4003}
            if value is None
            else {**item, "code": 0, "value": value}
        )

    def set_mini1_property(self, item: dict[str, Any]) -> dict[str, Any]:
        """Change a property unless an error is expected."""
        key = (item["siid"], item["piid"])
        code = self.mini1_set_error
        if not code:
            self.mini1_properties[key] = item["value"]
        return {name: item[name] for name in ("did", "siid", "piid")} | {"code": code}

    def call_miot_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """Return the results of an action."""
        key = (action["siid"], action["aiid"])
        # Values without the property id are rejected
        assert all(set(item) == {"piid", "value"} for item in action["in"])
        if key not in self.wy_results:
            self.sent.append(("action", action))
        response = {name: action[name] for name in ("did", "siid", "aiid")}
        if code := self.wy_errors.get(key):
            return {**response, "code": code}
        results = self.wy_results.get(key, {})
        out = [{"piid": piid, "value": value} for piid, value in results.items()]
        return {**response, "code": 0, "out": out}

    def reject_token(self) -> None:
        """Simulate a cooker which was reset."""
        self.error = DeviceException("Got checksum error")
        self.error.__cause__ = ChecksumError()

    def disconnect(self) -> None:
        """Simulate an unplugged cooker."""
        self.error = DeviceException("No response from the device")


@pytest.fixture
def snapshot(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    """Use the same format and folder regardless of the order of the plugins."""
    return snapshot.use_extension(AmberSnapshotExtension)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable the custom integration."""


@pytest.fixture(autouse=True)
def enable_all_entities() -> Generator[None]:
    """Enable the entities which are disabled by default."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default", True
    ):
        yield


@pytest.fixture(autouse=True)
def sleep() -> Generator[MagicMock]:
    """Don't wait before a cooker is stopped."""
    with patch(
        "custom_components.xiaomi_miio_cooker.devices.chunmi.cooker.interface.time",
        wraps=time,
    ) as mock:
        mock.sleep = MagicMock()
        yield mock.sleep


@pytest.fixture
def cooker() -> Generator[FakeCooker]:
    """Replace the communication with the device."""
    fake = FakeCooker()

    def send(
        self: Device, command: str, parameters: Any = None, *args: Any, **kwargs: Any
    ) -> Any:
        return fake.send(command, parameters)

    with patch.object(Device, "send", send):
        yield fake


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a config entry which isn't set up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_NAME,
        unique_id=UNIQUE_ID,
        data={CONF_HOST: HOST, CONF_TOKEN: TOKEN, CONF_MODEL: MODEL_NORMAL2},
    )
    entry.add_to_hass(hass)
    return entry
