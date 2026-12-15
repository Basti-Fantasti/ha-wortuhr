"""Assumed state of a CLT clock.

The clock never reports its state. Home Assistant keeps what it believes the
clock shows and updates it after every command that was sent successfully.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any

from .protocol import COLOR_HS, REGIONS, TRANSITION_COMMANDS, Command

COLOR_COMMANDS: frozenset[Command] = frozenset({*COLOR_HS, Command.RAINBOW})
DEFAULT_REGION = REGIONS[0]


@dataclass(frozen=True)
class ClockState:
    """What Home Assistant assumes the clock currently shows.

    ldr is True when the light sensor controls the brightness (clock shows "A")
    and False for manual brightness ("M"). region is one of REGIONS.
    """

    power: bool = True
    color: Command = Command.WHITE
    level: int | None = None
    transition: Command = Command.NORMAL
    ldr: bool = False
    region: str = DEFAULT_REGION

    def to_dict(self) -> dict[str, Any]:
        """Serialize for storage."""
        data = asdict(self)
        data["color"] = self.color.name
        data["transition"] = self.transition.name
        return data

    @classmethod
    def from_dict(cls, data: Any) -> ClockState:
        """Restore from storage, falling back to defaults for invalid values."""
        default = cls()
        if not isinstance(data, Mapping):
            return default
        power = data.get("power")
        ldr = data.get("ldr")
        color = Command.__members__.get(str(data.get("color")), default.color)
        transition = Command.__members__.get(str(data.get("transition")), default.transition)
        level = data.get("level")
        region = data.get("region")
        # Older versions stored a "seconds" toggle. It is ignored.
        return cls(
            power=power if isinstance(power, bool) else default.power,
            color=color if color in COLOR_COMMANDS else default.color,
            # bool is a subclass of int and must not pass as a level.
            level=level if type(level) is int and level > 0 else None,
            transition=transition if transition in TRANSITION_COMMANDS else default.transition,
            ldr=ldr if isinstance(ldr, bool) else default.ldr,
            region=region if region in REGIONS else default.region,
        )


def plan_toggle(*, current: bool, target: bool, command: Command) -> list[Command]:
    """Commands to bring a toggle from current to target."""
    return [] if current == target else [command]


def plan_ldr(*, current: bool, target: bool) -> list[Command]:
    """Commands to switch the light sensor between automatic and manual.

    The first LDR press only shows the current setting, the second one
    within about 1.5 s switches it.
    """
    return [] if current == target else [Command.LDR, Command.LDR]


def plan_region(*, current: str, target: str) -> list[Command]:
    """Commands to move the REGION setting from current to target.

    The first press only shows the current region, each further press within
    about 1.5 s moves one entry forward. The list wraps around. Raises
    ValueError for a name that is not in REGIONS.
    """
    if current == target:
        return []
    forward = (REGIONS.index(target) - REGIONS.index(current)) % len(REGIONS)
    return [Command.REGION] * (1 + forward)


def plan_level(*, level: int, steps: int) -> list[Command]:
    """Commands to set an absolute brightness level.

    The clock only knows brighter/darker. Going down more often than there are
    levels puts it at the minimum regardless of where it was.
    """
    if not 1 <= level <= steps:
        raise ValueError(f"level {level} outside 1..{steps}")
    return [Command.DARKER] * (steps + 2) + [Command.BRIGHTER] * (level - 1)


def apply(state: ClockState, command: Command, *, steps: int) -> ClockState:
    """Return the state after the clock executed a single command.

    While the clock is off it ignores every key but POWER. BRIGHTER and DARKER
    only work with manual brightness. A single LDR or REGION press only shows
    the setting, SECONDS only shows the seconds for a moment, MODE and TIME
    open and close a menu: none of them changes the assumed state.
    """
    if command is Command.POWER:
        return replace(state, power=not state.power)
    if not state.power:
        return state
    if command in COLOR_COMMANDS:
        return replace(state, color=command)
    if command in TRANSITION_COMMANDS:
        return replace(state, transition=command)
    if state.ldr or state.level is None:
        return state
    # A stored level can exceed steps after the steps option was lowered.
    current = min(state.level, steps)
    if command is Command.BRIGHTER:
        return replace(state, level=min(steps, current + 1))
    if command is Command.DARKER:
        return replace(state, level=max(1, current - 1))
    return state
