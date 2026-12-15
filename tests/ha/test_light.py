"""Tests for the light entity."""

import asyncio

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    DOMAIN as LIGHT_DOMAIN,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for, wait_until_held


async def _call(hass: HomeAssistant, service: str, **data) -> None:
    entity_id = entity_id_for(hass, LIGHT_DOMAIN, "clock")
    await hass.services.async_call(LIGHT_DOMAIN, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True)


async def test_turn_on_when_assumed_on_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON)
    assert fake_clients[0].sent == []


async def test_turn_off_sends_power(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_OFF)
    assert fake_clients[0].sent == [Command.POWER]
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == STATE_OFF


async def test_turn_on_with_color_from_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_OFF)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (3, 90)})
    assert fake_clients[0].sent == [Command.POWER, Command.POWER, Command.RED]
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.state == STATE_ON
    assert state.attributes[ATTR_HS_COLOR] == (0.0, 100.0)
    assert state.attributes["clock_color"] == "red"


async def test_rainbow_effect(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "rainbow"})
    assert fake_clients[0].sent == [Command.RAINBOW]
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).attributes[ATTR_EFFECT] == "rainbow"


async def test_brightness_goes_through_minimum(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == [Command.DARKER] * 12 + [Command.BRIGHTER] * 5
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] == 128
    assert state.attributes["brightness_level"] == 6
    assert state.attributes["brightness_steps"] == 10


async def test_lowest_brightness_keeps_letters_visible(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # Level 1 switches the letters off, so HA brightness 1 maps to level 2.
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 1})
    assert fake_clients[0].sent == [Command.DARKER] * 12 + [Command.BRIGHTER]
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["brightness_level"] == 2
    assert state.attributes[ATTR_BRIGHTNESS] == 1


async def test_brightness_switches_ldr_to_manual_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(ldr=True)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 255})
    assert fake_clients[0].sent == [Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 9
    assert setup_entry.runtime_data.state.ldr is False
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["brightness_level"] == 10
    assert state.attributes[ATTR_BRIGHTNESS] == 255


async def test_assumed_state_flag(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["assumed_state"] is True


async def test_unavailable_when_disconnected(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    fake_clients[0].set_connected(False)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == "unavailable"


async def test_brightness_from_off_powers_on_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # The clock ignores every key but POWER while off, so POWER goes out and
    # completes before the light sensor switch and the brightness run.
    setup_entry.runtime_data.set_assumed(power=False, ldr=True)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 255})
    assert fake_clients[0].sent == (
        [Command.POWER, Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 9
    )
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.state == STATE_ON
    assert state.attributes["brightness_level"] == 10
    assert setup_entry.runtime_data.state.ldr is False


async def test_color_and_brightness_from_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (120, 100), ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == (
        [Command.POWER, Command.GREEN] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 5
    )
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["clock_color"] == "green"
    assert state.attributes["brightness_level"] == 6


async def _let_run(hass: HomeAssistant) -> None:
    """Give a second service call time to reach the device."""
    for _ in range(50):
        await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("power", "service"), [(False, SERVICE_TURN_ON), (True, SERVICE_TURN_OFF)], ids=["on", "off"]
)
async def test_overlapping_calls_toggle_power_once(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    power: bool,
    service: str,
) -> None:
    # POWER is a toggle: a second call planned from the stale state would undo the first.
    setup_entry.runtime_data.set_assumed(power=power)
    fake_clients[0].hold_after = 0
    first = hass.async_create_task(_call(hass, service))
    await wait_until_held(fake_clients[0])
    second = hass.async_create_task(_call(hass, service))
    await _let_run(hass)
    fake_clients[0].release()
    await first
    await second
    assert fake_clients[0].sent == [Command.POWER]
    assert setup_entry.runtime_data.state.power is not power


async def test_unknown_effect_is_refused(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "disco"})
    assert err.value.translation_key == "unknown_effect"
    assert err.value.translation_placeholders == {"effect": "disco"}
    assert fake_clients[0].calls == []


async def test_effect_off_ends_rainbow_with_white(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(color=Command.RAINBOW)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "off"})
    assert fake_clients[0].sent == [Command.WHITE]


async def test_pale_color_maps_to_white(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (200, 10)})
    assert fake_clients[0].sent == [Command.WHITE]


async def test_rainbow_reporting(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, LIGHT_DOMAIN, "clock")
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "rainbow"})
    state = hass.states.get(entity_id)
    assert state.attributes[ATTR_HS_COLOR] == (0.0, 0.0)
    assert state.attributes[ATTR_EFFECT] == "rainbow"
    assert state.attributes["clock_color"] == "rainbow"
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (240, 100)})
    state = hass.states.get(entity_id)
    assert state.attributes[ATTR_EFFECT] == "off"
    assert state.attributes[ATTR_HS_COLOR] == (240.0, 100.0)


async def test_turn_off_while_off_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    await _call(hass, SERVICE_TURN_OFF)
    assert fake_clients[0].sent == []


async def test_brightness_unknown_when_level_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    setup_entry.runtime_data.set_assumed(level=None)
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] is None
    assert state.attributes["brightness_level"] is None


async def test_brightness_unknown_while_light_sensor_is_automatic(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    # The light sensor sets the brightness; the last manual level is kept as attribute.
    setup_entry.runtime_data.set_assumed(level=6, ldr=True)
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] is None
    assert state.attributes["brightness_level"] == 6


async def test_failed_power_job_sends_no_brightness(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False, color=Command.WHITE)
    fake_clients[0].fail_after = 1
    with pytest.raises(HomeAssistantError):
        await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (0, 100), ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == [Command.POWER]
    assert len(fake_clients[0].calls) == 1
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.color is Command.WHITE


async def test_failed_brightness_after_power_on(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    client = fake_clients[0]
    setup_entry.runtime_data.set_assumed(power=False, level=4)
    original = client.send

    async def send(commands, **kwargs):
        if commands[0] is Command.DARKER:
            client.fail_after = 3
        return await original(commands, **kwargs)

    client.send = send
    with pytest.raises(HomeAssistantError):
        await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 128})
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.level is None
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == STATE_ON
