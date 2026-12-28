"""Constants of the Xiaomi Miio Cooker integration."""

from homeassistant.const import Platform

from .devices import COOKERS

DOMAIN = "xiaomi_miio_cooker"
DEFAULT_NAME = "Xiaomi Miio Cooker"
MANUFACTURER = "Xiaomi"
PLATFORMS = [
    Platform.BINARY_SENSOR,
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
CONF_PROFILE = "profile"

# Recipe which was added by the user
SUBENTRY_TYPE_RECIPE = "recipe"

SUPPORTED_MODELS = list(COOKERS)
