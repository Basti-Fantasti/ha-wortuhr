"""Tests for diagnostics."""

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.diagnostics import async_get_config_entry_diagnostics
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, FakeClient


async def test_diagnostics_redacts_address(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    fake_clients[0].history.append((1.0, "POWER"))
    result = await async_get_config_entry_diagnostics(hass, setup_entry)
    assert ADDRESS not in str(result)
    assert result["state"]["power"] is True
    assert result["state"]["region"] == "DE"
    assert result["history"] == [{"time": 1.0, "command": "POWER"}]
    assert result["connected"] is True
    assert result["loaded"] is True


async def test_diagnostics_of_unloaded_entry(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    result = await async_get_config_entry_diagnostics(hass, setup_entry)
    assert ADDRESS not in str(result)
    assert result["loaded"] is False
    assert result["entry"]["data"]["initial_region"] == "DE"
    assert "state" not in result
