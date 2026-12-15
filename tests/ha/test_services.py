"""Tests for the set_assumed_state service."""

import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest
import voluptuous as vol
import yaml

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import service as service_helper
from homeassistant.helpers.translation import async_get_translations
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import DOMAIN, SERVICE_SET_ASSUMED_STATE
from custom_components.clt_wortuhr.protocol import Command
from custom_components.clt_wortuhr.services import COLOR_NAMES, REGION_NAMES, TRANSITION_NAMES

from .conftest import ADDRESS, FakeClient, wait_until_held

SERVICES_YAML = (
    Path(__file__).parents[2] / "custom_components" / DOMAIN / "services.yaml"
)


def _device_id(hass: HomeAssistant) -> str:
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, ADDRESS)})
    assert device is not None
    return device.id


async def _call(hass: HomeAssistant, data: dict) -> None:
    await hass.services.async_call(DOMAIN, SERVICE_SET_ASSUMED_STATE, data, blocking=True)


async def test_set_assumed_state_overwrites_verbatim_and_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # The user is the authority: every given field is stored exactly as given,
    # even a combination the remote could not produce (a brightness level while
    # the clock is off and the light sensor controls the brightness). The
    # service corrects the assumed state only and sends nothing.
    await _call(
        hass,
        {
            "device_id": _device_id(hass),
            "power": False,
            "color": "pink",
            "brightness_level": 3,
            "transition": "fade",
            "ldr": True,
            "region": "ch_x",
        },
    )
    state = setup_entry.runtime_data.state
    assert (state.power, state.color, state.level, state.transition) == (False, Command.PINK, 3, Command.FADE)
    assert (state.ldr, state.region) == (True, "CH_X")
    assert fake_clients[0].calls == []


async def test_partial_update_keeps_other_fields(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = setup_entry.runtime_data.state
    await _call(hass, {"device_id": _device_id(hass), "color": "rainbow"})
    state = setup_entry.runtime_data.state
    assert state.color is Command.RAINBOW
    assert (state.power, state.level, state.transition, state.ldr, state.region) == (
        before.power,
        before.level,
        before.transition,
        before.ldr,
        before.region,
    )
    assert fake_clients[0].sent == []


async def test_dark_blue_maps_to_command(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    await _call(hass, {"device_id": _device_id(hass), "color": "dark_blue"})
    assert setup_entry.runtime_data.state.color is Command.DARK_BLUE


async def test_level_above_steps_is_rejected(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    steps = setup_entry.runtime_data.steps
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps + 1})
    assert err.value.translation_key == "invalid_level"
    assert setup_entry.runtime_data.state.level is None
    await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps})
    assert setup_entry.runtime_data.state.level == steps


@pytest.mark.parametrize(
    "data",
    [
        {"color": "blue"},
        {"color": "PINK"},
        {"transition": "wipe"},
        {"region": "CH_X"},
        {"region": "at"},
        {"brightness_level": 0},
        {"brightness_level": 65},
        {"seconds": True},
    ],
)
async def test_invalid_values(
    hass: HomeAssistant, setup_entry: MockConfigEntry, data: dict
) -> None:
    before = setup_entry.runtime_data.state
    with pytest.raises(vol.Invalid):
        await _call(hass, {"device_id": _device_id(hass), **data})
    assert setup_entry.runtime_data.state == before


async def test_device_id_list_is_rejected(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    before = setup_entry.runtime_data.state
    with pytest.raises(vol.Invalid):
        await _call(hass, {"device_id": [_device_id(hass)], "power": False})
    assert setup_entry.runtime_data.state == before


async def test_unknown_device(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": "nope", "power": True})
    assert err.value.translation_key == "unknown_device"


async def test_unloaded_clock_is_not_loaded(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    device_id = _device_id(hass)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": device_id, "power": True})
    assert err.value.translation_key == "device_not_loaded"
    assert err.value.translation_placeholders == {"name": setup_entry.title}


async def _hold_region_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, client: FakeClient
) -> asyncio.Task[None]:
    """Start a REGION sequence DE -> CH and pause it after two presses."""
    client.hold_after = 2
    task = hass.async_create_task(setup_entry.runtime_data.async_set_region("CH"))
    await wait_until_held(client)
    return task


async def test_correction_waits_for_running_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    try:
        service = hass.async_create_task(
            _call(hass, {"device_id": _device_id(hass), "region": "fr"})
        )
        for _ in range(10):
            await asyncio.sleep(0)
        assert not service.done()
    finally:
        fake_clients[0].release()
        await sequence
    await service
    # The correction is applied after the sequence, so it wins.
    assert setup_entry.runtime_data.state.region == "FR"


async def test_correction_times_out_while_busy(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    try:
        with (
            patch("custom_components.clt_wortuhr.coordinator.ASSUMED_STATE_TIMEOUT", 0.01),
            pytest.raises(ServiceValidationError) as err,
        ):
            await _call(hass, {"device_id": _device_id(hass), "region": "fr"})
    finally:
        fake_clients[0].release()
        await sequence
    assert err.value.translation_key == "device_busy"
    assert err.value.translation_placeholders == {"name": setup_entry.title}
    assert setup_entry.runtime_data.state.region == "CH"


async def test_correction_stops_a_running_brightness_run(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    client = fake_clients[0]
    client.hold_after = 3
    run = hass.async_create_task(setup_entry.runtime_data.async_set_level(4))
    await wait_until_held(client)
    await _call(hass, {"device_id": _device_id(hass), "brightness_level": 7})
    client.release()
    await run
    # The run was replaced by an empty brightness job: it sends nothing more
    # and does not overwrite the corrected level when it ends.
    assert client.calls[-1] == ([], "brightness", False)
    assert client.sent == [Command.DARKER] * 3
    assert setup_entry.runtime_data.state.level == 7


async def test_invalid_level_does_not_wait_for_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    steps = setup_entry.runtime_data.steps
    try:
        async with asyncio.timeout(1):
            with pytest.raises(ServiceValidationError) as err:
                await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps + 1})
    finally:
        fake_clients[0].release()
        await sequence
    assert err.value.translation_key == "invalid_level"


def test_services_yaml_options_match_codes() -> None:
    fields = yaml.safe_load(SERVICES_YAML.read_text(encoding="utf-8"))[SERVICE_SET_ASSUMED_STATE][
        "fields"
    ]
    # The colors are listed in the order of the remote keys, not of COLOR_HS.
    assert sorted(fields["color"]["selector"]["select"]["options"]) == sorted(COLOR_NAMES)
    assert fields["transition"]["selector"]["select"]["options"] == TRANSITION_NAMES
    assert fields["region"]["selector"]["select"]["options"] == REGION_NAMES


async def test_description_and_selector_translations(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    # async_get_all_descriptions also loads the services.yaml of light and
    # select, whose supported_features checks import ai_task, conversation and
    # camera; their requirements (hassil, turbojpeg, ...) are not installed
    # here. Load and validate only ours, as it does. An invalid file is logged
    # and loads as an empty dict.
    integration = await async_get_integration(hass, DOMAIN)
    services = await hass.async_add_executor_job(service_helper._load_services_file, integration)
    assert services
    fields = services[SERVICE_SET_ASSUMED_STATE]["fields"]
    assert set(fields) == {
        "device_id",
        "power",
        "color",
        "brightness_level",
        "transition",
        "ldr",
        "region",
    }
    assert fields["device_id"]["selector"]["device"]["filter"] == [{"integration": DOMAIN}]
    selects = {
        name: field["selector"]["select"]
        for name, field in fields.items()
        if "select" in field["selector"]
    }
    assert set(selects) == {"color", "transition", "region"}
    for language in ("en", "de"):
        translations = await async_get_translations(hass, language, "selector", {DOMAIN})
        for select in selects.values():
            key = select["translation_key"]
            for option in select["options"]:
                label = f"component.{DOMAIN}.selector.{key}.options.{option}"
                assert label in translations, f"{language}: {label} missing"
