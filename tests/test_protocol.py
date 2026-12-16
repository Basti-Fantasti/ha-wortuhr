"""Tests for the wire protocol."""

import pytest

from custom_components.clt_wortuhr.protocol import (
    COLOR_HS,
    REGIONS,
    Command,
    brightness_to_level,
    encode,
    is_clock_name,
    level_to_brightness,
    nearest_color,
    parse_command,
)


def test_encode_power() -> None:
    assert encode(Command.POWER) == b"16769055\n"


def test_all_24_commands_are_unique() -> None:
    assert len(Command) == 24
    assert len({c.value for c in Command}) == 24


@pytest.mark.parametrize(
    ("text", "expected"),
    [("power", Command.POWER), ("DARKER", Command.DARKER), ("16769055", Command.POWER)],
)
def test_parse_command(text: str, expected: Command) -> None:
    assert parse_command(text) is expected


def test_parse_command_unknown() -> None:
    with pytest.raises(ValueError):
        parse_command("banana")


@pytest.mark.parametrize(
    ("hs", "expected"),
    [
        ((2.0, 95.0), Command.RED),
        ((355.0, 80.0), Command.RED),
        ((118.0, 70.0), Command.GREEN),
        ((235.0, 100.0), Command.DARK_BLUE),
        ((205.0, 60.0), Command.LIGHT_BLUE),
        ((58.0, 90.0), Command.YELLOW),
        ((315.0, 90.0), Command.PINK),
        ((100.0, 10.0), Command.WHITE),
    ],
)
def test_nearest_color(hs: tuple[float, float], expected: Command) -> None:
    assert nearest_color(*hs) is expected


def test_color_table_has_seven_colors() -> None:
    assert len(COLOR_HS) == 7


@pytest.mark.parametrize(
    ("brightness", "steps", "level"),
    [
        (255, 10, 10),
        (1, 10, 1),
        (0, 10, 1),
        (128, 10, 5),
        (142, 10, 6),
        (255, 4, 4),
        (1, 4, 1),
        (1, 3, 1),
        (128, 3, 2),
        (255, 3, 3),
        (300, 10, 10),
    ],
)
def test_brightness_to_level_uses_all_levels(brightness: int, steps: int, level: int) -> None:
    # The darkest level shows no bar on the clock, but the letters stay visible.
    assert brightness_to_level(brightness, steps) == level


def test_level_to_brightness_ends() -> None:
    assert level_to_brightness(1, 10) == 1
    assert level_to_brightness(10, 10) == 255
    assert level_to_brightness(5, 10) == 114


def test_level_to_brightness_clamps_levels_above_steps() -> None:
    # A stored level can exceed steps after the steps option was lowered.
    assert level_to_brightness(15, 10) == 255


def test_level_to_brightness_round_trip() -> None:
    for steps in (3, 4, 10, 16, 64):
        assert level_to_brightness(1, steps) == 1
        assert level_to_brightness(steps, steps) == 255
        for level in range(1, steps + 1):
            assert brightness_to_level(level_to_brightness(level, steps), steps) == level


def test_regions_in_clock_order() -> None:
    assert REGIONS == ("DE", "DE_SW", "DE_BA", "DE_SA", "CH", "CH_X", "EN", "FR", "IT", "NL", "ES")


@pytest.mark.parametrize("name", ["BT150095", "BT22191", "BT22191\r\n", "BT0"])
def test_is_clock_name_accepts_bt_with_digits(name: str) -> None:
    assert is_clock_name(name)


@pytest.mark.parametrize("name", ["", "BT", "BTspeaker", "bt22191", "XBT15", "HMSoft"])
def test_is_clock_name_rejects_others(name: str) -> None:
    assert not is_clock_name(name)
