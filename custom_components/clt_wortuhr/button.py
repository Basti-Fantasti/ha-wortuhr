"""Buttons: one per remote key; keys covered by other entities are disabled by default."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .coordinator import CltDevice
from .entity import CltEntity
from .protocol import Command


@dataclass(frozen=True, kw_only=True)
class CltButtonDescription(ButtonEntityDescription):
    """Button bound to one remote key. CltEntity sets the translation key from key.

    manual_only buttons are unavailable while the light sensor sets the
    brightness: the clock ignores their key then. A brightness_step button
    changes the brightness by exactly one step.
    """

    command: Command
    manual_only: bool = False
    brightness_step: bool = False


def _main(
    key: str,
    command: Command,
    icon: str,
    category: EntityCategory | None = None,
    *,
    manual_only: bool = False,
    brightness_step: bool = False,
) -> CltButtonDescription:
    return CltButtonDescription(
        key=key,
        command=command,
        icon=icon,
        entity_category=category,
        manual_only=manual_only,
        brightness_step=brightness_step,
    )


def _raw(command: Command) -> CltButtonDescription:
    key = f"raw_{command.name.lower()}"
    return CltButtonDescription(
        key=key,
        command=command,
        icon="mdi:remote",
        entity_registry_enabled_default=False,
    )


BUTTONS: tuple[CltButtonDescription, ...] = (
    _main("time", Command.TIME, "mdi:clock-outline"),
    _main("mode", Command.MODE, "mdi:swap-horizontal", EntityCategory.CONFIG),
    _main("seconds", Command.SECONDS, "mdi:timer-outline"),
    _main("hour_plus", Command.HOUR_PLUS, "mdi:clock-plus-outline", EntityCategory.CONFIG),
    _main("hour_minus", Command.HOUR_MINUS, "mdi:clock-minus-outline", EntityCategory.CONFIG),
    _main("minute_plus", Command.MINUTE_PLUS, "mdi:plus", EntityCategory.CONFIG),
    _main("minute_minus", Command.MINUTE_MINUS, "mdi:minus", EntityCategory.CONFIG),
    _main("brighter", Command.BRIGHTER, "mdi:brightness-7", manual_only=True, brightness_step=True),
    _main("darker", Command.DARKER, "mdi:brightness-5", manual_only=True, brightness_step=True),
    *(
        _raw(command)
        for command in (
            Command.POWER,
            Command.RED,
            Command.GREEN,
            Command.DARK_BLUE,
            Command.PINK,
            Command.WHITE,
            Command.LIGHT_BLUE,
            Command.YELLOW,
            Command.RAINBOW,
            Command.NORMAL,
            Command.FADE,
            Command.MATRIX,
            Command.SLIDE,
            Command.LDR,
            Command.REGION,
        )
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(CltButton(entry.runtime_data, description) for description in BUTTONS)


class CltButton(CltEntity, ButtonEntity):
    """Sends one remote key."""

    entity_description: CltButtonDescription

    def __init__(self, device: CltDevice, description: CltButtonDescription) -> None:
        super().__init__(device, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        # CltEntity writes the state on every change of the assumed state, so
        # this follows the light sensor switch.
        if self.entity_description.manual_only and self._device.state.ldr:
            return False
        return super().available

    async def async_press(self) -> None:
        if self.entity_description.brightness_step:
            await self._device.async_step_brightness(self.entity_description.command)
            return
        await self._device.async_press(self.entity_description.command)
