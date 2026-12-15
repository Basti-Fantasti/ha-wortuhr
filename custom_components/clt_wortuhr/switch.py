"""Switch for the light sensor (LDR): on = automatic, off = manual brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .entity import CltEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([CltLdrSwitch(entry.runtime_data, "ldr")])


class CltLdrSwitch(CltEntity, SwitchEntity):
    """Light sensor with assumed state. Switching presses LDR twice."""

    _attr_assumed_state = True
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return self._device.state.ldr

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._device.async_set_ldr(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_set_ldr(False)
