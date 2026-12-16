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

# HA brightness maps to all levels 1..steps. Level 1 is the darkest one, the
# letters stay visible there.
MIN_BRIGHTNESS_STEPS: Final = 3
MAX_BRIGHTNESS_STEPS: Final = 64
# The hardware test lost commands below about 60 ms, hence the minimum. LDR and REGION need
# several presses, each within about 1.5 s of the previous one, so the pause
# must stay well below that window.
MIN_COMMAND_DELAY_MS: Final = 60
# The first BRIGHTER/DARKER press only shows the brightness bar graph; each
# press while it is up changes the level. The bar goes about 3 s after the last
# brightness press. Seconds since that press:
BAR_TIMEOUT: Final = 3.0  # a press from here on only shows the bar again
BAR_VISIBLE: Final = 2.0  # below this the bar is surely still up
BAR_GONE: Final = 3.5  # from here on the bar is surely gone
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
