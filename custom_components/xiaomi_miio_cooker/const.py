"""Constants of the Xiaomi Miio Cooker integration."""

from homeassistant.const import Platform

from .cooker_multi import MODEL_MULTI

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
# Firmware of the Wi-Fi module and of the microcontroller which controls the cooker
CONF_FIRMWARE_VERSION = "firmware_version"
CONF_MCU_FIRMWARE_VERSION = "mcu_firmware_version"

MODEL_PRESSURE1 = "chunmi.cooker.press1"
MODEL_PRESSURE2 = "chunmi.cooker.press2"
MODEL_NORMAL1 = "chunmi.cooker.normal1"
MODEL_NORMAL2 = "chunmi.cooker.normal2"
MODEL_NORMAL3 = "chunmi.cooker.normal3"
MODEL_NORMAL4 = "chunmi.cooker.normal4"
MODEL_NORMAL5 = "chunmi.cooker.normal5"

SUPPORTED_MODELS = [
    MODEL_PRESSURE1,
    MODEL_PRESSURE2,
    MODEL_NORMAL1,
    MODEL_NORMAL2,
    MODEL_NORMAL3,
    MODEL_NORMAL4,
    MODEL_NORMAL5,
    MODEL_MULTI,
]
