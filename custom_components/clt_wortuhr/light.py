"""Light entity: power, color, rainbow effect and brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    EFFECT_OFF,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .const import EFFECT_RAINBOW
from .entity import CltEntity
from .protocol import COLOR_HS, Command, brightness_to_level, level_to_brightness, nearest_color
from .state import plan_toggle


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([CltLight(entry.runtime_data, "clock")])


class CltLight(CltEntity, LightEntity):
    """The clock as a light with assumed state."""

    _attr_name = None
    _attr_assumed_state = True
    _attr_color_mode = ColorMode.HS
    _attr_supported_color_modes = {ColorMode.HS}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = [EFFECT_RAINBOW]

    @property
    def is_on(self) -> bool:
        return self._device.state.power

    @property
    def hs_color(self) -> tuple[float, float]:
        return COLOR_HS.get(self._device.state.color, (0.0, 0.0))

    @property
    def effect(self) -> str:
        return EFFECT_RAINBOW if self._device.state.color is Command.RAINBOW else EFFECT_OFF

    @property
    def brightness(self) -> int | None:
        level = self._device.state.level
        return None if level is None else level_to_brightness(level, self._device.steps)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self._device.state
        return {
            "clock_color": state.color.name.lower(),
            "brightness_level": state.level,
            "brightness_steps": self._device.steps,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        state = self._device.state
        commands = plan_toggle(current=state.power, target=True, command=Command.POWER)
        effect = kwargs.get(ATTR_EFFECT)
        if effect == EFFECT_RAINBOW:
            commands.append(Command.RAINBOW)
        elif ATTR_HS_COLOR in kwargs:
            commands.append(nearest_color(*kwargs[ATTR_HS_COLOR]))
        elif effect == EFFECT_OFF and state.color is Command.RAINBOW:
            commands.append(Command.WHITE)
        await self._device.async_send(commands)
        if ATTR_BRIGHTNESS in kwargs:
            level = brightness_to_level(kwargs[ATTR_BRIGHTNESS], self._device.steps)
            await self._device.async_set_level(level)

    async def async_turn_off(self, **kwargs: Any) -> None:
        state = self._device.state
        await self._device.async_send(plan_toggle(current=state.power, target=False, command=Command.POWER))
