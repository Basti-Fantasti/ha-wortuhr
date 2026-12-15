"""Select entities for the word transition and the region (language) setting."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .entity import CltEntity
from .protocol import REGIONS, TRANSITION_COMMANDS, Command

OPTIONS: dict[str, Command] = {command.name.lower(): command for command in TRANSITION_COMMANDS}
REGION_OPTIONS: list[str] = [region.lower() for region in REGIONS]


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(
        [
            CltTransitionSelect(entry.runtime_data, "transition"),
            CltRegionSelect(entry.runtime_data, "region"),
        ]
    )


class CltTransitionSelect(CltEntity, SelectEntity):
    """Normal / Fade / Matrix / Slide."""

    _attr_assumed_state = True
    _attr_options = list(OPTIONS)

    @property
    def current_option(self) -> str:
        return self._device.state.transition.name.lower()

    async def async_select_option(self, option: str) -> None:
        await self._device.async_set_transition(OPTIONS[option])


class CltRegionSelect(CltEntity, SelectEntity):
    """Language and spelling variant behind the REGION key (DE, DE SW, ..., ES)."""

    _attr_assumed_state = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(REGION_OPTIONS)

    @property
    def current_option(self) -> str:
        return self._device.state.region.lower()

    async def async_select_option(self, option: str) -> None:
        await self._device.async_set_region(option.upper())
