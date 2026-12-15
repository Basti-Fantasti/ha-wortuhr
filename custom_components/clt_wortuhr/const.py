"""Constants for the CLT word clock integration."""

from typing import Final

DOMAIN: Final = "clt_wortuhr"
MANUFACTURER: Final = "leuchtbildshop.de"
MODEL: Final = "CLT Wortuhr"

CONF_BRIGHTNESS_STEPS: Final = "brightness_steps"
CONF_COMMAND_DELAY_MS: Final = "command_delay_ms"
CONF_KEEP_CONNECTED: Final = "keep_connected"
CONF_INITIAL_POWER: Final = "initial_power"
CONF_INITIAL_LDR: Final = "initial_ldr"
CONF_INITIAL_REGION: Final = "initial_region"

DEFAULT_BRIGHTNESS_STEPS: Final = 10
DEFAULT_COMMAND_DELAY_MS: Final = 150
DEFAULT_KEEP_CONNECTED: Final = True
DEFAULT_INITIAL_REGION: Final = "DE"

# Level 1 switches the letters off, HA brightness maps to 2..steps.
MIN_BRIGHTNESS_STEPS: Final = 3
MAX_BRIGHTNESS_STEPS: Final = 64
# The hardware test lost commands below about 60 ms, hence the minimum. LDR and REGION need
# several presses, each within about 1.5 s of the previous one, so the pause
# must stay well below that window.
MIN_COMMAND_DELAY_MS: Final = 60
MAX_COMMAND_DELAY_MS: Final = 1000

IDENTIFY_TOGGLES: Final = 4
IDENTIFY_DELAY: Final = 1.0
# Seconds the identify sequence may take, including the connection, and the
# disconnect afterwards.
IDENTIFY_TIMEOUT: Final = 30
IDENTIFY_STOP_TIMEOUT: Final = 10

EFFECT_RAINBOW: Final = "rainbow"

FRONTEND_FILE: Final = "clt-wortuhr-cards.js"
FRONTEND_URL: Final = f"/{DOMAIN}/{FRONTEND_FILE}"

SERVICE_SET_ASSUMED_STATE: Final = "set_assumed_state"
