"""Config and options flow for CLT word clocks."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_ble_device_from_address,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .client import CltClient, CltConnectionError
from .const import (
    CONF_BRIGHTNESS_STEPS,
    CONF_COMMAND_DELAY_MS,
    CONF_INITIAL_LDR,
    CONF_INITIAL_POWER,
    CONF_INITIAL_REGION,
    CONF_KEEP_CONNECTED,
    DEFAULT_BRIGHTNESS_STEPS,
    DEFAULT_COMMAND_DELAY_MS,
    DEFAULT_INITIAL_REGION,
    DEFAULT_KEEP_CONNECTED,
    DOMAIN,
    IDENTIFY_DELAY,
    IDENTIFY_STOP_TIMEOUT,
    IDENTIFY_TIMEOUT,
    IDENTIFY_TOGGLES,
    MAX_BRIGHTNESS_STEPS,
    MAX_COMMAND_DELAY_MS,
    MIN_BRIGHTNESS_STEPS,
    MIN_COMMAND_DELAY_MS,
)
from .protocol import REGIONS, Command, is_clock_name

_LOGGER = logging.getLogger(__name__)


async def async_identify(hass: HomeAssistant, address: str, name: str) -> None:
    """Switch the clock off and on twice so the user can see which one it is.

    Raises CltConnectionError or TimeoutError (after IDENTIFY_TIMEOUT seconds).
    """
    client = CltClient(
        name,
        lambda: async_ble_device_from_address(hass, address, connectable=True),
        command_delay=IDENTIFY_DELAY,
        keep_connected=False,
        idle_timeout=0,
    )
    await client.start()
    try:
        async with asyncio.timeout(IDENTIFY_TIMEOUT):
            await client.send([Command.POWER] * IDENTIFY_TOGGLES)
    finally:
        try:
            async with asyncio.timeout(IDENTIFY_STOP_TIMEOUT):
                await client.stop()
        except TimeoutError:
            _LOGGER.debug("%s: identify client did not stop in time", name)


def _display_name(info: BluetoothServiceInfoBleak) -> str:
    """Advertised name without the CR/LF some modules append (BT22191\r\n)."""
    return (info.name or "").strip()


class CltConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a CLT clock."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._candidates: dict[str, BluetoothServiceInfoBleak] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CltOptionsFlow()

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": _display_name(discovery_info)}
        return await self.async_step_bluetooth_confirm()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            self._discovery = self._candidates[address]
            self.context["title_placeholders"] = {"name": _display_name(self._discovery)}
            return await self.async_step_bluetooth_confirm()

        configured = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            if info.address in configured or not is_clock_name(_display_name(info)):
                continue
            self._candidates[info.address] = info
        if not self._candidates:
            return self.async_abort(reason="no_devices_found")
        choices = {
            address: f"{_display_name(info)} ({address}, {info.rssi} dBm)"
            for address, info in self._candidates.items()
        }
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(choices)})
        )

    async def async_step_bluetooth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="bluetooth_confirm",
            menu_options=["identify", "initial_state"],
            description_placeholders=self._placeholders(),
        )

    async def async_step_identify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            return await self.async_step_bluetooth_confirm()
        errors: dict[str, str] = {}
        try:
            await async_identify(self.hass, self._discovery.address, _display_name(self._discovery))
        except CltConnectionError as err:
            # Some toggles reached the clock: it may be off now.
            errors["base"] = "identify_incomplete" if err.sent > 0 else "cannot_connect"
        except TimeoutError:
            errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="identify",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders=self._placeholders(),
        )

    async def async_step_initial_state(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            data = {
                CONF_ADDRESS: self._discovery.address,
                **user_input,
                CONF_INITIAL_REGION: user_input[CONF_INITIAL_REGION].upper(),
            }
            return self.async_create_entry(title=_display_name(self._discovery), data=data)
        return self.async_show_form(
            step_id="initial_state",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_INITIAL_POWER, default=True): bool,
                    vol.Required(CONF_INITIAL_LDR, default=False): bool,
                    vol.Required(
                        CONF_INITIAL_REGION, default=DEFAULT_INITIAL_REGION.lower()
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[region.lower() for region in REGIONS],
                            translation_key="region",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            description_placeholders=self._placeholders(),
        )

    def _placeholders(self) -> dict[str, str]:
        """Placeholders for every step shown after the clock was chosen.

        Each step passes all of them, so a translation may use any of them: the
        frontend shows an error instead of a text with a missing placeholder.
        """
        assert self._discovery is not None
        return {
            "name": _display_name(self._discovery),
            "address": self._discovery.address,
            "rssi": str(self._discovery.rssi),
        }


class CltOptionsFlow(OptionsFlow):
    """Change brightness steps, command pause and connection mode."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            steps = user_input[CONF_BRIGHTNESS_STEPS]
            if steps != int(steps):
                errors[CONF_BRIGHTNESS_STEPS] = "invalid_steps"
            else:
                # NumberSelector returns floats.
                return self.async_create_entry(
                    data={
                        **user_input,
                        CONF_BRIGHTNESS_STEPS: int(steps),
                        CONF_COMMAND_DELAY_MS: int(user_input[CONF_COMMAND_DELAY_MS]),
                    }
                )
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_BRIGHTNESS_STEPS, default=options.get(CONF_BRIGHTNESS_STEPS, DEFAULT_BRIGHTNESS_STEPS)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_BRIGHTNESS_STEPS,
                        max=MAX_BRIGHTNESS_STEPS,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_COMMAND_DELAY_MS, default=options.get(CONF_COMMAND_DELAY_MS, DEFAULT_COMMAND_DELAY_MS)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_COMMAND_DELAY_MS,
                        max=MAX_COMMAND_DELAY_MS,
                        step=10,
                        unit_of_measurement="ms",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_KEEP_CONNECTED, default=options.get(CONF_KEEP_CONNECTED, DEFAULT_KEEP_CONNECTED)
                ): bool,
            }
        )
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
