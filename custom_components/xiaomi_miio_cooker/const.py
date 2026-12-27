"""Constants of the Xiaomi Miio Cooker integration."""

from homeassistant.const import Platform

from .devices import COOKERS

DOMAIN = "xiaomi_miio_cooker"
DEFAULT_NAME = "Xiaomi Miio Cooker"
MANUFACTURER = "Xiaomi"
PLATFORMS = [
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

# Seconds
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 1
MAX_SCAN_INTERVAL = 24 * 60 * 60

CONF_MODEL = "model"
CONF_FIRMWARE_VERSION = "firmware_version"
CONF_MCU_FIRMWARE_VERSION = "mcu_firmware_version"

MODEL_PRESSURE1 = "chunmi.cooker.press1"
MODEL_PRESSURE2 = "chunmi.cooker.press2"
MODEL_NORMAL1 = "chunmi.cooker.normal1"
MODEL_NORMAL2 = "chunmi.cooker.normal2"
MODEL_NORMAL3 = "chunmi.cooker.normal3"
MODEL_NORMAL4 = "chunmi.cooker.normal4"
MODEL_NORMAL5 = "chunmi.cooker.normal5"
MODEL_MULTI = "chunmi.cooker.eh1"

SUPPORTED_MODELS = list(COOKERS)
