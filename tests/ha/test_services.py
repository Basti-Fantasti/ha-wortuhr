"""Tests for the set_assumed_state service."""

import pytest
import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import service as service_helper
from homeassistant.helpers.translation import async_get_translations
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import DOMAIN, SERVICE_SET_ASSUMED_STATE
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, FakeClient


def _device_id(hass: HomeAssistant) -> str:
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, ADDRESS)})
    assert device is not None
    return device.id


async def _call(hass: HomeAssistant, data: dict) -> None:
    await hass.services.async_call(DOMAIN, SERVICE_SET_ASSUMED_STATE, data, blocking=True)


async def test_set_assumed_state_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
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
    assert fake_clients[0].sent == []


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


async def test_unknown_device(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": "nope", "power": True})
    assert err.value.translation_key == "unknown_device"


async def test_unloaded_clock_is_unknown(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    device_id = _device_id(hass)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": device_id, "power": True})
    assert err.value.translation_key == "unknown_device"


async def test_description_and_selector_translations(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    # async_get_all_descriptions would also load the services.yaml of light and
    # select, whose supported_features checks import components (conversation)
    # that are not installed here. Load and validate only ours, as it does.
    integration = await async_get_integration(hass, DOMAIN)
    services = await hass.async_add_executor_job(service_helper._load_services_file, integration)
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
