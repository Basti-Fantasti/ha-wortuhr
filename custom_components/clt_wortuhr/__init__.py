"""CLT word clock integration."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import STORAGE_VERSION, CltDevice, storage_key
from .frontend import async_register_frontend
from .services import async_register_services

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.LIGHT, Platform.SELECT, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type CltConfigEntry = ConfigEntry[CltDevice]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up services and frontend once for all clocks."""
    async_register_services(hass)
    await async_register_frontend(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CltConfigEntry) -> bool:
    """Set up one clock."""
    if bluetooth.async_scanner_count(hass, connectable=True) == 0:
        raise ConfigEntryNotReady("No connectable Bluetooth adapter available")
    device = CltDevice(hass, entry)
    await device.async_start()
    entry.runtime_data = device
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CltConfigEntry) -> bool:
    """Unload one clock."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: CltConfigEntry) -> None:
    """Delete the stored assumed state of a removed clock."""
    await Store(hass, STORAGE_VERSION, storage_key(entry.entry_id)).async_remove()


async def _async_reload(hass: HomeAssistant, entry: CltConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
