"""Select entities for the color, the word transition and the region (language) setting."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .entity import CltEntity
from .protocol import REGIONS, TRANSITION_COMMANDS, Command

COLOR_OPTIONS: dict[str, Command] = {
    command.name.lower(): command
    for command in (
        Command.RED,
        Command.YELLOW,
        Command.GREEN,
        Command.LIGHT_BLUE,
        Command.DARK_BLUE,
        Command.PINK,
        Command.WHITE,
        Command.RAINBOW,
    )
}
OPTIONS: dict[str, Command] = {command.name.lower(): command for command in TRANSITION_COMMANDS}
REGION_OPTIONS: list[str] = [region.lower() for region in REGIONS]


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(
        [
            CltColorSelect(entry.runtime_data, "color"),
            CltTransitionSelect(entry.runtime_data, "transition"),
            CltRegionSelect(entry.runtime_data, "region"),
        ]
    )


class CltColorSelect(CltEntity, SelectEntity):
    """The 7 clock colors and rainbow, the same color the light shows."""

    _attr_assumed_state = True
    _attr_icon = "mdi:palette"
    _attr_options = list(COLOR_OPTIONS)

    @property
    def current_option(self) -> str | None:
        color = self._device.state.color
        return next((option for option, command in COLOR_OPTIONS.items() if command is color), None)

    async def async_select_option(self, option: str) -> None:
        # Like the light: a clock that is off is switched on first, in the same job.
        await self._device.async_set_power(True, [COLOR_OPTIONS[option]])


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
