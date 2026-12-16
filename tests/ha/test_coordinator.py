"""Tests for the assumed-state rules and availability of CltDevice."""

import asyncio
from typing import Any
from unittest.mock import patch

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import (
    CONF_BRIGHTNESS_STEPS,
    CONF_COMMAND_DELAY_MS,
    CONF_KEEP_CONNECTED,
    DOMAIN,
)
from custom_components.clt_wortuhr.coordinator import CltDevice
from custom_components.clt_wortuhr.entity import CltEntity
from custom_components.clt_wortuhr.protocol import Command, encode

from .conftest import ADDRESS, NAME, FakeClient, make_service_info, wait_until_held


async def _setup(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS}, options=options
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize(
    "call",
    [
        lambda device: device.async_set_level(3),
        lambda device: device.async_set_ldr(True),
        lambda device: device.async_set_region("CH"),
        lambda device: device.async_set_transition(Command.FADE),
    ],
    ids=["level", "ldr", "region", "transition"],
)
async def test_commands_refused_while_clock_is_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], call
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    with pytest.raises(ServiceValidationError) as err:
        await call(device)
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].calls == []


async def test_set_power_sends_power_and_extra_commands(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    await device.async_set_power(True, extra=[Command.RED])
    assert fake_clients[0].calls == [([Command.POWER, Command.RED], None, False)]
    assert device.state.power is True
    assert device.state.color is Command.RED
    await device.async_set_power(True, extra=[Command.GREEN])
    assert fake_clients[0].calls[-1] == ([Command.GREEN], None, False)
    await device.async_set_power(True)
    assert len(fake_clients[0].calls) == 2


async def test_set_power_plans_after_a_running_toggle(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    first = hass.async_create_task(device.async_set_power(False))
    await wait_until_held(fake_clients[0])
    second = hass.async_create_task(device.async_set_power(False))
    for _ in range(10):
        await asyncio.sleep(0)
    fake_clients[0].release()
    await first
    await second
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.power is False


async def test_transition_waits_for_a_running_power_toggle(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    power = hass.async_create_task(device.async_set_power(False))
    await wait_until_held(fake_clients[0])
    transition = hass.async_create_task(device.async_set_transition(Command.FADE))
    for _ in range(10):
        await asyncio.sleep(0)
    assert not transition.done()
    assert fake_clients[0].calls == [([Command.POWER], None, False)]
    fake_clients[0].release()
    await power
    with pytest.raises(ServiceValidationError) as err:
        await transition
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.transition is Command.NORMAL


async def test_set_level_validates_before_pressing_ldr(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(ldr=True)
    with pytest.raises(ValueError):
        await device.async_set_level(99)
    assert fake_clients[0].calls == []
    assert device.state.ldr is True


async def test_superseded_level_stays_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    fake_clients[0].supersede_after = 3
    await device.async_set_level(2)
    assert device.state.level is None


async def test_failed_level_stays_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    fake_clients[0].fail_after = 3
    with pytest.raises(HomeAssistantError):
        await device.async_set_level(2)
    assert device.state.level is None


async def test_level_unknown_when_ldr_went_automatic_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 3
    task = hass.async_create_task(device.async_set_level(4))
    await wait_until_held(fake_clients[0])
    device.set_assumed(ldr=True)
    fake_clients[0].release()
    await task
    assert device.state.level is None


async def test_ldr_success_ignored_when_clock_went_off_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 1
    task = hass.async_create_task(device.async_set_ldr(True))
    await wait_until_held(fake_clients[0])
    device.set_assumed(power=False)
    fake_clients[0].release()
    await task
    assert device.state.ldr is False


async def test_region_failure_ignored_when_clock_went_off_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 3
    task = hass.async_create_task(device.async_set_region("CH"))
    await wait_until_held(fake_clients[0])
    device.set_assumed(power=False)
    fake_clients[0].release(fail=True)
    with pytest.raises(HomeAssistantError):
        await task
    assert device.state.region == "DE"


async def test_failed_region_sequence_wraps_past_the_last_region(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(region="NL")
    fake_clients[0].fail_after = 3  # one showing press, two advancing presses: NL -> ES -> DE
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("DE_SW")
    assert device.state.region == "DE"


async def test_options_reach_the_client(hass: HomeAssistant, fake_clients: list[FakeClient]) -> None:
    await _setup(hass, {CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False})
    assert fake_clients[0].command_delay == 0.2
    assert fake_clients[0].keep_connected is False


async def test_options_flow_reloads_with_new_options(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    entry = await _setup(hass, {})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 300, CONF_KEEP_CONNECTED: False},
        )
        await hass.async_block_till_done()
    assert fake_clients[0].stopped
    client = fake_clients[-1]
    assert client is not fake_clients[0]
    assert client.command_delay == 0.3
    assert client.keep_connected is False
    # NumberSelector returns floats; the level planning needs an int.
    assert entry.runtime_data.steps == 16
    assert isinstance(entry.runtime_data.steps, int)


async def test_availability_follows_the_connection(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    calls: list[None] = []
    device.add_listener(lambda: calls.append(None))
    assert device.available is True
    fake_clients[0].set_connected(False)
    assert device.available is False
    assert len(calls) == 1


async def test_on_demand_availability_follows_advertisements(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    unavailable_callbacks = []
    real_track = bluetooth.async_track_unavailable

    def track(hass, callback, address, connectable=True):
        unavailable_callbacks.append(callback)
        return real_track(hass, callback, address, connectable)

    with patch("homeassistant.components.bluetooth.async_track_unavailable", side_effect=track):
        entry = await _setup(hass, {CONF_KEEP_CONNECTED: False})
    device: CltDevice = entry.runtime_data
    calls: list[None] = []
    device.add_listener(lambda: calls.append(None))
    assert device.available is False

    bluetooth.async_get_advertisement_callback(hass)(make_service_info())
    assert device.available is True
    assert device.rssi == -60
    assert fake_clients[0].pokes == 1
    assert len(calls) == 1
    bluetooth.async_get_advertisement_callback(hass)(make_service_info())
    assert len(calls) == 1  # still present, nothing changed

    assert len(unavailable_callbacks) == 1
    with patch("homeassistant.components.bluetooth.async_address_present", return_value=False):
        unavailable_callbacks[0](make_service_info())
        assert device.available is False
    assert len(calls) == 2


async def test_entities_link_the_bluetooth_connection(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    entity = CltEntity(setup_entry.runtime_data, "power")
    assert entity.device_info is not None
    assert entity.device_info["connections"] == {(CONNECTION_BLUETOOTH, ADDRESS)}
    assert entity.unique_id == f"{ADDRESS}_power"


async def test_client_fills_with_the_assumed_transition(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # Repeating the current transition changes nothing on the clock.
    device: CltDevice = setup_entry.runtime_data
    filler = fake_clients[0].filler
    assert filler is not None
    assert filler() is Command.NORMAL
    device.set_assumed(transition=Command.FADE)
    assert encode(filler()) == encode(Command.FADE)
    await device.async_set_transition(Command.MATRIX)
    assert filler() is Command.MATRIX
