"""Wire protocol of the CLT word clock Bluetooth module.

The clock uses an HM-10 compatible BLE UART module. Every key of the original
IR remote is sent as its NEC code, written as a decimal ASCII string with a
trailing newline. The clock never reports its state.

This module must not import anything from Home Assistant or from this package:
tools/clt_probe.py loads it directly by file path.
"""

from __future__ import annotations

import re
from enum import Enum

SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
# Modules advertise as "BT" followed by digits: BT150095 in the manual,
# BT22191 on a real clock. Home Assistant needs three fixed leading
# characters per matcher, hence one manifest matcher per digit (BT0* .. BT9*).
NAME_PATTERN = re.compile(r"BT\d")

WHITE_SATURATION_LIMIT = 25.0

# Hardware finding: the clock loses every 16th write of a BLE connection
# (#17, #33, ...), whatever the pause between writes; the vendor app sends the
# same format. The client writes FILLER in place of the lost write. It has the
# length of a command, and 0 is no remote key, so the clock ignores it should
# the count ever be off.
FILLER_PERIOD = 16
FILLER = b"00000000\n"
# Seconds between filler and command, at most: a long command delay after the
# filler would break the ~1.5 s window of an LDR or REGION sequence.
FILLER_PAUSE = 0.15

# Settings behind the REGION key, in the order the clock cycles through them.
# The first press only shows the current one; each further press within about
# 1.5 s moves on by one.
REGIONS: tuple[str, ...] = ("DE", "DE_SW", "DE_BA", "DE_SA", "CH", "CH_X", "EN", "FR", "IT", "NL", "ES")


class Command(Enum):
    """Keys of the CLT remote and their NEC codes."""

    TIME = 16752735
    REGION = 16720095
    SECONDS = 16736415
    POWER = 16769055
    RED = 16748655
    GREEN = 16716015
    DARK_BLUE = 16732335
    PINK = 16764975
    WHITE = 16756815
    LIGHT_BLUE = 16724175
    YELLOW = 16740495
    RAINBOW = 16773135
    NORMAL = 16754775
    FADE = 16722135
    MATRIX = 16738455
    SLIDE = 16771095
    HOUR_PLUS = 16750695
    HOUR_MINUS = 16746615
    MINUTE_PLUS = 16718055
    MINUTE_MINUS = 16713975
    BRIGHTER = 16734375
    DARKER = 16730295
    LDR = 16767015
    MODE = 16762935


# Hue/saturation the clock colors are shown with in Home Assistant.
COLOR_HS: dict[Command, tuple[float, float]] = {
    Command.RED: (0.0, 100.0),
    Command.YELLOW: (60.0, 100.0),
    Command.GREEN: (120.0, 100.0),
    Command.LIGHT_BLUE: (200.0, 100.0),
    Command.DARK_BLUE: (240.0, 100.0),
    Command.PINK: (320.0, 100.0),
    Command.WHITE: (0.0, 0.0),
}

TRANSITION_COMMANDS: tuple[Command, ...] = (
    Command.NORMAL,
    Command.FADE,
    Command.MATRIX,
    Command.SLIDE,
)


def encode(command: Command) -> bytes:
    """Return the bytes written to the UART characteristic."""
    return f"{command.value}\n".encode("ascii")


def parse_command(text: str) -> Command:
    """Parse a command name (any case) or its numeric code."""
    cleaned = text.strip()
    if cleaned.isdigit():
        return Command(int(cleaned))
    try:
        return Command[cleaned.upper()]
    except KeyError as err:
        raise ValueError(f"Unknown command: {text}") from err


def _hue_distance(a: float, b: float) -> float:
    diff = abs(a - b) % 360.0
    return min(diff, 360.0 - diff)


def nearest_color(hue: float, saturation: float) -> Command:
    """Map a hue/saturation pair to the closest clock color."""
    if saturation < WHITE_SATURATION_LIMIT:
        return Command.WHITE
    saturated = {cmd: hs for cmd, hs in COLOR_HS.items() if cmd is not Command.WHITE}
    return min(saturated, key=lambda cmd: _hue_distance(hue, saturated[cmd][0]))


def brightness_to_level(brightness: int, steps: int) -> int:
    """Map HA brightness (1-255) linearly to a clock level (1..steps).

    Level 1 is the darkest position: the bar graph shows no bar there, but the
    letters stay visible.
    """
    return max(1, min(steps, 1 + round((brightness - 1) * (steps - 1) / 254)))


def level_to_brightness(level: int, steps: int) -> int:
    """Map a clock level (1..steps) linearly to HA brightness (1-255)."""
    level = max(1, min(steps, level))
    return 1 + round((level - 1) * 254 / (steps - 1))


def is_clock_name(name: str) -> bool:
    """Return True if an advertised name looks like a CLT Bluetooth module."""
    return NAME_PATTERN.match(name) is not None
