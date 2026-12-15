"""Tests for the assumed state model."""

import pytest

from custom_components.clt_wortuhr.protocol import Command
from custom_components.clt_wortuhr.state import (
    ClockState,
    apply,
    plan_ldr,
    plan_level,
    plan_region,
    plan_toggle,
)


def test_plan_toggle_only_sends_on_change() -> None:
    assert plan_toggle(current=True, target=True, command=Command.POWER) == []
    assert plan_toggle(current=False, target=True, command=Command.POWER) == [Command.POWER]


def test_plan_level_goes_to_minimum_first() -> None:
    assert plan_level(level=3, steps=10) == [Command.DARKER] * 12 + [Command.BRIGHTER] * 2


def test_plan_level_minimum() -> None:
    assert plan_level(level=1, steps=4) == [Command.DARKER] * 6


def test_plan_ldr_presses_twice_on_change() -> None:
    # The first press only shows the current setting, the second one switches.
    assert plan_ldr(current=False, target=False) == []
    assert plan_ldr(current=True, target=True) == []
    assert plan_ldr(current=True, target=False) == [Command.LDR, Command.LDR]
    assert plan_ldr(current=False, target=True) == [Command.LDR, Command.LDR]


@pytest.mark.parametrize(
    ("current", "target", "presses"),
    [("DE", "DE_SW", 2), ("ES", "DE", 2), ("DE", "ES", 11), ("DE", "FR", 8)],
)
def test_plan_region_counts_presses(current: str, target: str, presses: int) -> None:
    # One press to show the current region, then one per step forward.
    assert plan_region(current=current, target=target) == [Command.REGION] * presses


def test_plan_region_same_region_sends_nothing() -> None:
    assert plan_region(current="CH_X", target="CH_X") == []


def test_apply_power_toggles() -> None:
    state = apply(ClockState(power=True), Command.POWER, steps=10)
    assert state.power is False
    assert apply(state, Command.POWER, steps=10).power is True


def test_apply_ignores_everything_but_power_while_off() -> None:
    state = ClockState(power=False, color=Command.DARK_BLUE, level=5)
    assert apply(state, Command.RED, steps=10) == state
    assert apply(state, Command.FADE, steps=10) == state
    assert apply(state, Command.DARKER, steps=10) == state


def test_apply_ignores_show_only_keys() -> None:
    # LDR and REGION only show the setting when pressed once, SECONDS only shows the seconds.
    state = ClockState(ldr=True, region="CH")
    for command in (Command.LDR, Command.REGION, Command.SECONDS, Command.MODE, Command.TIME):
        assert apply(state, command, steps=10) == state


def test_apply_color_and_transition() -> None:
    state = apply(ClockState(), Command.RAINBOW, steps=10)
    state = apply(state, Command.MATRIX, steps=10)
    assert state.color is Command.RAINBOW
    assert state.transition is Command.MATRIX


def test_apply_brightness_is_clamped() -> None:
    state = ClockState(level=10)
    assert apply(state, Command.BRIGHTER, steps=10).level == 10
    assert apply(ClockState(level=1), Command.DARKER, steps=10).level == 1
    assert apply(ClockState(level=5), Command.DARKER, steps=10).level == 4


def test_apply_brightness_unknown_stays_unknown() -> None:
    assert apply(ClockState(level=None), Command.BRIGHTER, steps=10).level is None


def test_apply_brightness_ignored_with_automatic_ldr() -> None:
    state = ClockState(level=5, ldr=True)
    assert apply(state, Command.BRIGHTER, steps=10) == state
    assert apply(state, Command.DARKER, steps=10) == state


def test_apply_ignores_time_keys() -> None:
    state = ClockState()
    assert apply(state, Command.HOUR_PLUS, steps=10) == state


def test_round_trip_dict() -> None:
    state = ClockState(
        power=False, color=Command.PINK, level=3, transition=Command.FADE, ldr=True, region="CH_X"
    )
    assert ClockState.from_dict(state.to_dict()) == state


def test_region_is_stored_as_string() -> None:
    assert ClockState(region="NL").to_dict()["region"] == "NL"


def test_from_dict_ignores_garbage() -> None:
    state = ClockState.from_dict(
        {"color": "NOPE", "transition": None, "level": "x", "region": "XX", "seconds": True}
    )
    assert state == ClockState()


def test_from_dict_missing_region_is_de() -> None:
    assert ClockState.from_dict({"power": True}).region == "DE"
