"""Tests for the selects and the light sensor switch."""

from homeassistant.components.select import ATTR_OPTION, DOMAIN as SELECT_DOMAIN, SERVICE_SELECT_OPTION
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import ATTR_ASSUMED_STATE, ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for


async def test_select_transition(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "transition")
    assert hass.states.get(entity_id).state == "normal"
    assert hass.states.get(entity_id).attributes["options"] == ["normal", "fade", "matrix", "slide"]
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "matrix"}, blocking=True
    )
    assert fake_clients[0].sent == [Command.MATRIX]
    assert setup_entry.runtime_data.state.transition is Command.MATRIX
    assert hass.states.get(entity_id).state == "matrix"


async def test_select_region(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "region")
    assert hass.states.get(entity_id).state == "de"
    assert hass.states.get(entity_id).attributes["options"] == [
        "de", "de_sw", "de_ba", "de_sa", "ch", "ch_x", "en", "fr", "it", "nl", "es"
    ]
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "fr"}, blocking=True
    )
    # One press shows the current region, seven more move DE -> FR.
    assert fake_clients[0].calls == [([Command.REGION] * 8, None, True)]
    assert setup_entry.runtime_data.state.region == "FR"
    assert hass.states.get(entity_id).state == "fr"


async def test_select_same_region_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "region")
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "de"}, blocking=True
    )
    assert fake_clients[0].calls == []
    assert hass.states.get(entity_id).state == "de"


async def test_ldr_switch_presses_twice_only_on_change(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SWITCH_DOMAIN, "ldr")
    assert hass.states.get(entity_id).state == "off"
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == []
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].calls == [([Command.LDR, Command.LDR], None, True)]
    assert hass.states.get(entity_id).state == "on"
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.LDR] * 4
    assert hass.states.get(entity_id).state == "off"


@pytest.mark.parametrize(
    ("domain", "key", "service", "data"),
    [
        (SELECT_DOMAIN, "transition", SERVICE_SELECT_OPTION, {ATTR_OPTION: "fade"}),
        (SELECT_DOMAIN, "region", SERVICE_SELECT_OPTION, {ATTR_OPTION: "ch"}),
        (SWITCH_DOMAIN, "ldr", SERVICE_TURN_ON, {}),
    ],
    ids=["transition", "region", "ldr"],
)
async def test_refused_while_clock_is_off(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    domain: str,
    key: str,
    service: str,
    data: dict[str, str],
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    entity_id = entity_id_for(hass, domain, key)
    state_before = hass.states.get(entity_id).state
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True)
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].calls == []
    assert hass.states.get(entity_id).state == state_before


@pytest.mark.parametrize(
    ("domain", "key"),
    [(SELECT_DOMAIN, "transition"), (SELECT_DOMAIN, "region"), (SWITCH_DOMAIN, "ldr")],
)
async def test_assumed_state_flag(
    hass: HomeAssistant, setup_entry: MockConfigEntry, domain: str, key: str
) -> None:
    assert hass.states.get(entity_id_for(hass, domain, key)).attributes[ATTR_ASSUMED_STATE] is True
