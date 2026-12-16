"""Tests for button entities."""

import asyncio
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.config_entries import RELOAD_AFTER_UPDATE_DELAY
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_UNAVAILABLE,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.clt_wortuhr.button import BUTTONS
from custom_components.clt_wortuhr.coordinator import CltDevice
from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for, wait_until_held


async def test_hour_plus(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "hour_plus")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.HOUR_PLUS]
    assert fake_clients[0].calls == [([Command.HOUR_PLUS], None, False)]


async def test_seconds_button_changes_no_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = setup_entry.runtime_data.state
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "seconds")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.SECONDS]
    assert setup_entry.runtime_data.state == before


async def test_brighter_updates_known_level(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(level=3)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "brighter")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert setup_entry.runtime_data.state.level == 4


async def test_button_is_sent_while_clock_is_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False, level=3)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "darker")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.DARKER]
    assert setup_entry.runtime_data.state.level == 3


async def test_button_send_failure(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "time")
    fake_clients[0].fail_after = 0
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert err.value.translation_key == "send_failed"
    assert fake_clients[0].sent == []


async def test_raw_buttons_disabled_by_default(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    raw = [e for e in er.async_entries_for_config_entry(registry, setup_entry.entry_id) if "_raw_" in e.unique_id]
    assert len(raw) == 15
    assert all(e.disabled_by is er.RegistryEntryDisabler.INTEGRATION for e in raw)


async def test_total_button_count(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    buttons = [
        e for e in er.async_entries_for_config_entry(registry, setup_entry.entry_id) if e.domain == BUTTON_DOMAIN
    ]
    assert len(buttons) == 24
    assert len({e.unique_id for e in buttons}) == 24


@pytest.mark.parametrize(
    ("key", "category"),
    [
        ("time", None),
        ("seconds", None),
        ("brighter", None),
        ("darker", None),
        ("mode", EntityCategory.CONFIG),
        ("hour_plus", EntityCategory.CONFIG),
        ("hour_minus", EntityCategory.CONFIG),
        ("minute_plus", EntityCategory.CONFIG),
        ("minute_minus", EntityCategory.CONFIG),
    ],
)
async def test_button_entity_category(
    hass: HomeAssistant, setup_entry: MockConfigEntry, key: str, category: EntityCategory | None
) -> None:
    entry = er.async_get(hass).async_get(entity_id_for(hass, BUTTON_DOMAIN, key))
    assert entry.entity_category is category


async def test_raw_power_toggles_without_planning(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    await device.async_press(Command.POWER)
    await device.async_press(Command.POWER)
    assert fake_clients[0].sent == [Command.POWER, Command.POWER]
    assert device.state.power is True


async def test_set_power_plans_after_a_running_raw_power(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    press = hass.async_create_task(device.async_press(Command.POWER))
    await wait_until_held(fake_clients[0])
    power = hass.async_create_task(device.async_set_power(False))
    for _ in range(10):
        await asyncio.sleep(0)
    # Release before asserting: a failed assertion must not leave the press held.
    waited = not power.done()
    calls_while_held = list(fake_clients[0].calls)
    fake_clients[0].release()
    await press
    await power
    assert waited
    assert calls_while_held == [([Command.POWER], None, False)]
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.power is False


@pytest.mark.parametrize("command", [Command.LDR, Command.REGION])
async def test_raw_ldr_and_region_settle_like_a_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], command: Command
) -> None:
    device: CltDevice = setup_entry.runtime_data
    before = device.state
    await device.async_press(command)
    assert fake_clients[0].calls == [([command], None, True)]
    assert device.state == before


def test_every_key_has_exactly_one_button() -> None:
    commands = [description.command for description in BUTTONS]
    assert set(commands) == set(Command)
    assert [command for command, count in Counter(commands).items() if count > 1] == []


async def test_enabled_raw_button_presses_its_key(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    registry = er.async_get(hass)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "raw_red")
    registry.async_update_entity(entity_id, disabled_by=None)
    # Home Assistant reloads the config entry after enabling an entity.
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=RELOAD_AFTER_UPDATE_DELAY + 1))
        await hass.async_block_till_done()
    assert len(fake_clients) == 2
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[1].sent == [Command.RED]
    assert setup_entry.runtime_data.state.color is Command.RED


async def test_raw_transition_while_clock_is_off_changes_no_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    before = device.state
    await device.async_press(Command.FADE)
    assert fake_clients[0].sent == [Command.FADE]
    assert device.state == before


async def test_raw_ldr_press_before_an_ldr_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    await device.async_press(Command.LDR)
    await device.async_set_ldr(True)
    assert fake_clients[0].calls == [([Command.LDR], None, True), ([Command.LDR, Command.LDR], None, True)]
    assert device.state.ldr is True


@pytest.mark.parametrize("key", ["brighter", "darker"])
async def test_brightness_buttons_unavailable_with_automatic_light_sensor(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], key: str
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, key)
    ldr = entity_id_for(hass, SWITCH_DOMAIN, "ldr")
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: ldr}, blocking=True)
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
    # The other buttons do not depend on the light sensor.
    assert hass.states.get(entity_id_for(hass, BUTTON_DOMAIN, "time")).state != STATE_UNAVAILABLE
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: ldr}, blocking=True)
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    setup_entry.runtime_data.set_assumed(ldr=True)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.parametrize("key", ["brighter", "darker"])
async def test_brightness_buttons_follow_clock_availability(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], key: str
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, key)
    fake_clients[0].set_connected(False)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
    fake_clients[0].set_connected(True)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE


class FakeTime:
    """Monotonic clock and sleep for the brightness bar timing."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay


@pytest.fixture
def fake_time(setup_entry: MockConfigEntry) -> FakeTime:
    fake = FakeTime()
    device: CltDevice = setup_entry.runtime_data
    device._monotonic = fake.monotonic
    device._sleep = fake.sleep
    return fake


async def _press(hass: HomeAssistant, key: str) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, key)
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)


@pytest.mark.parametrize(
    ("key", "command", "level"), [("brighter", Command.BRIGHTER, 4), ("darker", Command.DARKER, 2)]
)
async def test_brightness_button_wakes_the_bar_first(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    fake_time: FakeTime,
    key: str,
    command: Command,
    level: int,
) -> None:
    # The first press only shows the bar graph, the second one changes the level.
    setup_entry.runtime_data.set_assumed(level=3)
    await _press(hass, key)
    assert fake_clients[0].calls == [([command, command], None, False)]
    assert setup_entry.runtime_data.state.level == level
    assert fake_time.sleeps == []


async def test_brightness_button_while_the_bar_is_visible_sends_one_press(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    setup_entry.runtime_data.set_assumed(level=3)
    await _press(hass, "brighter")
    fake_time.now += 1.9
    await _press(hass, "darker")
    assert fake_clients[0].calls[1] == ([Command.DARKER], None, False)
    assert setup_entry.runtime_data.state.level == 3
    assert fake_time.sleeps == []


async def test_brightness_button_waits_until_the_bar_is_surely_gone(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    # Between 2.0 and 3.5 s the bar may or may not still be up.
    setup_entry.runtime_data.set_assumed(level=3)
    await _press(hass, "brighter")
    fake_time.now += 2.5
    await _press(hass, "brighter")
    assert fake_time.sleeps == [pytest.approx(1.0)]
    assert fake_clients[0].calls[1] == ([Command.BRIGHTER, Command.BRIGHTER], None, False)
    assert setup_entry.runtime_data.state.level == 5


async def test_brightness_button_after_the_bar_is_gone_wakes_it_again(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    setup_entry.runtime_data.set_assumed(level=3)
    await _press(hass, "brighter")
    fake_time.now += 3.5
    await _press(hass, "darker")
    assert fake_clients[0].calls[1] == ([Command.DARKER, Command.DARKER], None, False)
    assert setup_entry.runtime_data.state.level == 3
    assert fake_time.sleeps == []


async def test_brightness_button_right_after_a_brightness_run_sends_one_press(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    device: CltDevice = setup_entry.runtime_data
    await device.async_set_level(5)
    fake_time.now += 0.5
    await _press(hass, "brighter")
    assert fake_clients[0].calls[-1] == ([Command.BRIGHTER], None, False)
    assert device.state.level == 6


async def test_single_brightness_press_changes_the_level_only_while_the_bar_is_up(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    await device.async_press(Command.BRIGHTER)  # only shows the bar
    assert device.state.level == 5
    fake_time.now += 2.9
    await device.async_press(Command.BRIGHTER)
    assert device.state.level == 6
    fake_time.now += 3.0  # the bar is gone again
    await device.async_press(Command.DARKER)
    assert device.state.level == 6
    fake_time.now += 0.1
    await device.async_press(Command.DARKER)
    assert device.state.level == 5
    assert fake_clients[0].calls == [
        ([Command.BRIGHTER], None, False),
        ([Command.BRIGHTER], None, False),
        ([Command.DARKER], None, False),
        ([Command.DARKER], None, False),
    ]


async def test_other_keys_do_not_keep_the_bar_up(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    await device.async_press(Command.BRIGHTER)
    fake_time.now += 2.0
    await device.async_press(Command.RED)
    fake_time.now += 1.0
    await device.async_press(Command.BRIGHTER)
    assert device.state.level == 5


async def test_brightness_press_while_off_does_not_show_the_bar(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], fake_time: FakeTime
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False, level=5)
    await device.async_press(Command.DARKER)
    device.set_assumed(power=True)
    fake_time.now += 1.0
    await device.async_press(Command.DARKER)
    assert device.state.level == 5
