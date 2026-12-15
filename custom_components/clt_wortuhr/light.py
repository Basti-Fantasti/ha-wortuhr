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
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .const import DOMAIN, EFFECT_RAINBOW
from .entity import CltEntity
from .protocol import COLOR_HS, Command, brightness_to_level, level_to_brightness, nearest_color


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
        # With the automatic light sensor the clock picks the brightness itself.
        # The last manual level stays visible as the brightness_level attribute.
        state = self._device.state
        if state.ldr or state.level is None:
            return None
        return level_to_brightness(state.level, self._device.steps)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self._device.state
        return {
            "clock_color": state.color.name.lower(),
            "brightness_level": state.level,
            "brightness_steps": self._device.steps,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        effect = kwargs.get(ATTR_EFFECT)
        if effect not in (None, EFFECT_OFF, EFFECT_RAINBOW):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_effect",
                translation_placeholders={"effect": str(effect)},
            )
        extra: list[Command] = []
        if effect == EFFECT_RAINBOW:
            extra.append(Command.RAINBOW)
        elif ATTR_HS_COLOR in kwargs:
            extra.append(nearest_color(*kwargs[ATTR_HS_COLOR]))
        elif effect == EFFECT_OFF and self._device.state.color is Command.RAINBOW:
            extra.append(Command.WHITE)
        # Colors and brightness only work once the clock is on, so the power job
        # has finished before the brightness run starts.
        await self._device.async_set_power(True, extra)
        if ATTR_BRIGHTNESS in kwargs:
            level = brightness_to_level(kwargs[ATTR_BRIGHTNESS], self._device.steps)
            await self._device.async_set_level(level)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_set_power(False)
