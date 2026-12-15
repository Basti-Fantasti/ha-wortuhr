"""Tests for the config and options flow."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.client import CltConnectionError
from custom_components.clt_wortuhr.config_flow import async_identify
from custom_components.clt_wortuhr.const import (
    CONF_BRIGHTNESS_STEPS,
    CONF_COMMAND_DELAY_MS,
    CONF_INITIAL_LDR,
    CONF_INITIAL_POWER,
    CONF_INITIAL_REGION,
    CONF_KEEP_CONNECTED,
    DOMAIN,
    IDENTIFY_DELAY,
    IDENTIFY_TOGGLES,
)
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, NAME, make_service_info

FLOW = "custom_components.clt_wortuhr.config_flow"
OTHER = "AA:BB:CC:DD:EE:02"


@pytest.fixture(autouse=True)
def _no_setup():
    with patch("custom_components.clt_wortuhr.async_setup_entry", return_value=True):
        yield


async def _finish(hass: HomeAssistant, flow_id: str) -> dict:
    result = await hass.config_entries.flow.async_configure(flow_id, {"next_step_id": "initial_state"})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        flow_id, {CONF_INITIAL_POWER: False, CONF_INITIAL_LDR: True, CONF_INITIAL_REGION: "ch_x"}
    )


async def test_bluetooth_discovery_strips_line_break(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(name=NAME + "\r\n")
    )
    assert result["description_placeholders"]["name"] == NAME
    (progress,) = hass.config_entries.flow.async_progress()
    assert progress["context"]["title_placeholders"] == {"name": NAME}
    result = await _finish(hass, result["flow_id"])
    assert result["title"] == NAME


async def test_bluetooth_discovery(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "bluetooth_confirm"
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == NAME
    assert result["data"] == {
        "address": ADDRESS,
        CONF_INITIAL_POWER: False,
        CONF_INITIAL_LDR: True,
        CONF_INITIAL_REGION: "CH_X",
    }
    assert result["result"].unique_id == ADDRESS


async def test_initial_state_defaults(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "initial_state"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["data"] == {
        "address": ADDRESS,
        CONF_INITIAL_POWER: True,
        CONF_INITIAL_LDR: False,
        CONF_INITIAL_REGION: "DE",
    }


async def test_identify_returns_to_menu(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(name=NAME + "\r\n")
    )
    with patch(f"{FLOW}.async_identify", AsyncMock()) as identify:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    identify.assert_awaited_once_with(hass, ADDRESS, NAME)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.MENU


async def test_identify_failure_shows_error(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.async_identify", AsyncMock(side_effect=CltConnectionError("x"))):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.MENU
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_interrupted_identify_shows_incomplete(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.async_identify", AsyncMock(side_effect=CltConnectionError("x", sent=1))):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "identify_incomplete"}


async def test_identify_timeout_stops_client(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.send.side_effect = _hang
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.CltClient", return_value=client), patch(f"{FLOW}.IDENTIFY_TIMEOUT", 0.01):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "cannot_connect"}
    client.stop.assert_awaited_once()


async def _hang(*_args: object, **_kwargs: object) -> None:
    await asyncio.Event().wait()


def _mock_client() -> MagicMock:
    client = MagicMock()
    client.start = AsyncMock()
    client.send = AsyncMock(return_value=True)
    client.stop = AsyncMock()
    return client


async def test_async_identify_toggles_power(hass: HomeAssistant) -> None:
    client = _mock_client()
    with patch(f"{FLOW}.CltClient", return_value=client) as factory:
        await async_identify(hass, ADDRESS, NAME)
    args, kwargs = factory.call_args
    assert args[0] == NAME
    with patch(f"{FLOW}.async_ble_device_from_address", return_value="device") as lookup:
        assert args[1]() == "device"
    lookup.assert_called_once_with(hass, ADDRESS, connectable=True)
    assert kwargs["command_delay"] == IDENTIFY_DELAY
    assert kwargs["keep_connected"] is False
    client.start.assert_awaited_once()
    client.send.assert_awaited_once_with([Command.POWER] * IDENTIFY_TOGGLES)
    client.stop.assert_awaited_once()


async def test_async_identify_stops_client_on_error(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.send.side_effect = CltConnectionError("not in range")
    with patch(f"{FLOW}.CltClient", return_value=client), pytest.raises(CltConnectionError):
        await async_identify(hass, ADDRESS, NAME)
    client.stop.assert_awaited_once()


async def test_async_identify_does_not_wait_forever_for_stop(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.stop.side_effect = _hang
    with patch(f"{FLOW}.CltClient", return_value=client), patch(f"{FLOW}.IDENTIFY_STOP_TIMEOUT", 0.01):
        await async_identify(hass, ADDRESS, NAME)
    client.stop.assert_awaited_once()


async def test_user_flow_lists_clocks(hass: HomeAssistant) -> None:
    other = make_service_info(address="AA:BB:CC:DD:EE:99", name="SomeLamp")
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[make_service_info(), other]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": ADDRESS})
    assert result["type"] is FlowResultType.MENU
    (progress,) = hass.config_entries.flow.async_progress()
    assert progress["context"]["title_placeholders"] == {"name": NAME}
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_aborts_when_clock_was_set_up_meanwhile(hass: HomeAssistant) -> None:
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[make_service_info()]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": ADDRESS})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_user_flow_skips_configured_and_foreign_devices(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    infos = [
        make_service_info(),
        make_service_info(address=OTHER, name="BT22192\r\n"),
        make_service_info(address="AA:BB:CC:DD:EE:99", name="SomeLamp"),
    ]
    with patch(f"{FLOW}.async_discovered_service_info", return_value=infos):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    choices = result["data_schema"].schema["address"].container
    assert choices == {OTHER: f"BT22192 ({OTHER}, -60 dBm)"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": OTHER})
    result = await _finish(hass, result["flow_id"])
    assert result["title"] == "BT22192"
    assert result["result"].unique_id == OTHER


async def test_user_flow_no_devices(hass: HomeAssistant) -> None:
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"


async def test_already_configured(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_second_discovery_aborts_in_progress(hass: HomeAssistant) -> None:
    await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_in_progress"


@pytest.mark.parametrize("language", ["en", "de"])
async def test_flow_translations(hass: HomeAssistant, language: str) -> None:
    config = await async_get_translations(hass, language, "config", {DOMAIN})
    options = await async_get_translations(hass, language, "options", {DOMAIN})
    prefix = f"component.{DOMAIN}"
    for key in (
        "config.abort.already_configured",
        "config.abort.already_in_progress",
        "config.abort.no_devices_found",
        "config.error.cannot_connect",
        "config.error.identify_incomplete",
        "config.step.identify.title",
    ):
        assert f"{prefix}.{key}" in config, f"{language}: {key} missing"
    for key in ("options.step.init.title", "options.error.invalid_steps"):
        assert f"{prefix}.{key}" in options, f"{language}: {key} missing"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False}


async def test_options_flow_stores_whole_numbers(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 16.0, CONF_COMMAND_DELAY_MS: 200.0, CONF_KEEP_CONNECTED: True},
    )
    assert entry.options[CONF_BRIGHTNESS_STEPS] == 16
    assert isinstance(entry.options[CONF_BRIGHTNESS_STEPS], int)
    assert entry.options[CONF_COMMAND_DELAY_MS] == 200
    assert isinstance(entry.options[CONF_COMMAND_DELAY_MS], int)


async def test_options_flow_rejects_fractional_steps(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 3.5, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_BRIGHTNESS_STEPS: "invalid_steps"}
    assert entry.options == {}


@pytest.mark.parametrize(
    "options",
    [
        {CONF_BRIGHTNESS_STEPS: 2, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 65, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 10, CONF_COMMAND_DELAY_MS: 50, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 10, CONF_COMMAND_DELAY_MS: 1500, CONF_KEEP_CONNECTED: True},
    ],
)
async def test_options_flow_rejects_out_of_range(hass: HomeAssistant, options: dict) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(result["flow_id"], options)
