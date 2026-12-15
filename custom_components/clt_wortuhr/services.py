"""Integration-wide services."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import DOMAIN, MAX_BRIGHTNESS_STEPS, SERVICE_SET_ASSUMED_STATE
from .coordinator import CltDevice
from .protocol import COLOR_HS, REGIONS, TRANSITION_COMMANDS, Command

COLOR_NAMES = [c.name.lower() for c in (*COLOR_HS, Command.RAINBOW)]
TRANSITION_NAMES = [c.name.lower() for c in TRANSITION_COMMANDS]
REGION_NAMES = [region.lower() for region in REGIONS]

SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Optional("power"): cv.boolean,
        vol.Optional("color"): vol.In(COLOR_NAMES),
        # The upper bound of one clock is its steps option, checked in the handler.
        vol.Optional("brightness_level"): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=MAX_BRIGHTNESS_STEPS)
        ),
        vol.Optional("transition"): vol.In(TRANSITION_NAMES),
        vol.Optional("ldr"): cv.boolean,
        vol.Optional("region"): vol.In(REGION_NAMES),
    }
)


def _device_for(hass: HomeAssistant, device_id: str) -> CltDevice:
    if (device := dr.async_get(hass).async_get(device_id)) is not None:
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                continue
            if entry.state is not ConfigEntryState.LOADED:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="device_not_loaded",
                    translation_placeholders={"name": entry.title},
                )
            return entry.runtime_data
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="unknown_device",
        translation_placeholders={"device_id": device_id},
    )


@callback
def async_register_services(hass: HomeAssistant) -> None:
    """Register services once for the whole integration."""

    async def set_assumed_state(call: ServiceCall) -> None:
        # The user is the authority: the given fields are stored verbatim, even
        # combinations the remote could not produce. Everything is validated
        # before waiting for a running sequence.
        device = _device_for(hass, call.data["device_id"])
        changes: dict[str, Any] = {}
        for key in ("power", "ldr"):
            if key in call.data:
                changes[key] = call.data[key]
        if "region" in call.data:
            changes["region"] = call.data["region"].upper()
        if "color" in call.data:
            changes["color"] = Command[call.data["color"].upper()]
        if "transition" in call.data:
            changes["transition"] = Command[call.data["transition"].upper()]
        if "brightness_level" in call.data:
            level = call.data["brightness_level"]
            if level > device.steps:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_level",
                    translation_placeholders={
                        "name": device.name,
                        "level": str(level),
                        "steps": str(device.steps),
                    },
                )
            changes["level"] = level
        await device.async_set_assumed(**changes)

    hass.services.async_register(DOMAIN, SERVICE_SET_ASSUMED_STATE, set_assumed_state, schema=SCHEMA)
