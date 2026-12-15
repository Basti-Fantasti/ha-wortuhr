"""Tests for setup, unload and state persistence."""

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.clt_wortuhr.const import DOMAIN
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, NAME, FakeClient, wait_until_held


async def test_setup_and_unload(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    assert setup_entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert setup_entry.state is ConfigEntryState.NOT_LOADED


async def test_initial_state_from_entry_data(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.ldr is False
    assert state.region == "DE"


async def test_sent_commands_update_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_send([Command.POWER])
    assert device.state.power is False


async def test_set_ldr_presses_twice(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]
    assert fake_clients[0].calls == [([Command.LDR, Command.LDR], None, True)]
    assert device.state.ldr is True
    await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]


async def test_set_region_counts_presses(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_set_region("DE_SW")
    assert fake_clients[0].sent == [Command.REGION, Command.REGION]
    assert fake_clients[0].calls == [([Command.REGION, Command.REGION], None, True)]
    assert device.state.region == "DE_SW"


async def test_failed_ldr_sequence_keeps_state_when_it_did_not_switch(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 1
    with pytest.raises(HomeAssistantError):
        await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR]
    assert device.state.ldr is False


async def test_failed_ldr_sequence_toggles_state_when_both_presses_were_sent(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 2
    with pytest.raises(HomeAssistantError):
        await device.async_set_ldr(True)
    assert device.state.ldr is True


async def test_failed_region_sequence_advances_by_the_effective_presses(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 1  # only the press that shows the region
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("CH")
    assert device.state.region == "DE"
    fake_clients[0].fail_after = 3  # one showing press, two advancing presses
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("CH")
    assert device.state.region == "DE_BA"


async def test_set_level_switches_ldr_to_manual_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    device.set_assumed(ldr=True)
    await device.async_set_level(2)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER]
    assert device.state.ldr is False
    assert device.state.level == 2


async def test_not_ready_without_adapter(hass: HomeAssistant, fake_clients: list[FakeClient]) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=0):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_state_is_saved_on_unload(
    hass: HomeAssistant, setup_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    await setup_entry.runtime_data.async_send([Command.POWER])
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert hass_storage[f"{DOMAIN}.{setup_entry.entry_id}"]["data"]["power"] is False


async def test_stored_state_wins_over_entry_data(
    hass: HomeAssistant, fake_clients: list[FakeClient], hass_storage: dict[str, Any]
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"power": False, "ldr": True, "region": "CH", "level": 4},
    }
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    state = entry.runtime_data.state
    assert (state.power, state.ldr, state.region, state.level) == (False, True, "CH", 4)


async def test_client_stopped_when_setup_fails_after_start(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    with (
        patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1),
        patch.object(
            hass.config_entries, "async_forward_entry_setups", side_effect=RuntimeError("boom")
        ),
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert fake_clients[0].stopped is True


async def test_nothing_is_saved_after_unload(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    hass_storage: dict[str, Any],
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].hold_after = 2  # one showing press, one advancing press: DE -> DE_SW
    task = hass.async_create_task(device.async_set_region("CH"))
    await wait_until_held(fake_clients[0])
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    with pytest.raises(HomeAssistantError):
        await task
    key = f"{DOMAIN}.{setup_entry.entry_id}"
    # The correction of the cut-off sequence is part of the final save ...
    assert hass_storage[key]["data"]["region"] == "DE_SW"
    # ... and nothing changes the file afterwards.
    device.set_assumed(power=False)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["power"] is True


async def test_remove_entry_deletes_stored_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    key = f"{DOMAIN}.{setup_entry.entry_id}"
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert key in hass_storage
    await hass.config_entries.async_remove(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_client_stopped_on_home_assistant_stop(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert fake_clients[0].stopped is True


async def test_unload_after_home_assistant_stop_logs_no_error(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    caplog: pytest.LogCaptureFixture,
) -> None:
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert "Unable to remove unknown job listener" not in caplog.text


async def test_unload_removes_the_stop_listener(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0) == before - 1
