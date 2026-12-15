"""Runtime object for one CLT clock: client, assumed state, persistence."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import replace
import logging
from typing import Any

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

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
)
from .protocol import REGIONS, Command
from .state import ClockState, apply, plan_ldr, plan_level, plan_region

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY = 5


class CltDevice:
    """Everything Home Assistant knows about one clock."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.address: str = entry.data[CONF_ADDRESS]
        self.name: str = entry.title
        self.steps: int = entry.options.get(CONF_BRIGHTNESS_STEPS, DEFAULT_BRIGHTNESS_STEPS)
        self.keep_connected: bool = entry.options.get(CONF_KEEP_CONNECTED, DEFAULT_KEEP_CONNECTED)
        self.rssi: int | None = None
        self.state = ClockState(
            power=entry.data.get(CONF_INITIAL_POWER, True),
            ldr=entry.data.get(CONF_INITIAL_LDR, False),
            region=entry.data.get(CONF_INITIAL_REGION, DEFAULT_INITIAL_REGION),
        )
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []
        # LDR and REGION sequences are planned from the assumed state, so they
        # must not overlap: a second plan would start from a stale value.
        self._sequence_lock = asyncio.Lock()
        self.client = CltClient(
            self.name,
            self._ble_device,
            command_delay=entry.options.get(CONF_COMMAND_DELAY_MS, DEFAULT_COMMAND_DELAY_MS) / 1000,
            keep_connected=self.keep_connected,
            on_sent=self._on_sent,
        )

    # ------------------------------------------------------------- lifecycle

    async def async_start(self) -> None:
        """Restore state, start the client and watch advertisements."""
        if (stored := await self._store.async_load()) is not None:
            self.state = ClockState.from_dict(stored)
        self.client.add_listener(lambda _connected: self._notify())
        await self.client.start()
        self.entry.async_on_unload(
            bluetooth.async_register_callback(
                self.hass,
                self._on_advertisement,
                bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
                bluetooth.BluetoothScanningMode.ACTIVE,
            )
        )

    async def async_stop(self) -> None:
        """Stop the client and flush the state to disk."""
        await self.client.stop()
        await self._store.async_save(self.state.to_dict())

    # ---------------------------------------------------------------- public

    @property
    def available(self) -> bool:
        """Connected, or (on-demand mode) recently seen advertising."""
        if self.keep_connected:
            return self.client.connected
        return bluetooth.async_address_present(self.hass, self.address, connectable=True)

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener on every state or availability change."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_send(
        self,
        commands: Sequence[Command],
        *,
        key: str | None = None,
        sequence: bool = False,
        on_failure: Callable[[CltConnectionError], None] | None = None,
    ) -> bool:
        """Send commands; raise HomeAssistantError if the clock is unreachable.

        on_failure runs before the error is raised and can correct the assumed
        state for a sequence that was cut off (err.sent commands were written).
        """
        if not commands:
            return True
        try:
            return await self.client.send(commands, key=key, sequence=sequence)
        except CltConnectionError as err:
            if on_failure is not None:
                on_failure(err)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="send_failed",
                translation_placeholders={"name": self.name, "error": str(err)},
            ) from err

    async def async_set_level(self, level: int) -> None:
        """Set an absolute brightness level.

        BRIGHTER and DARKER only work with manual brightness, so an automatic
        light sensor is switched to manual first. That switch runs as its own
        locked sequence job without a key: a later brightness change may replace the
        DARKER/BRIGHTER run, but must never cut the LDR double press in half.
        """
        await self.async_set_ldr(False)
        self._set_state(replace(self.state, level=None))
        if await self.async_send(plan_level(level=level, steps=self.steps), key="brightness"):
            self._set_state(replace(self.state, level=level))

    async def async_set_ldr(self, target: bool) -> None:
        """Switch the light sensor to automatic (True) or manual (False)."""
        async with self._sequence_lock:

            def failed(err: CltConnectionError) -> None:
                # The second press is the one that switches.
                if err.sent >= 2:
                    self._set_state(replace(self.state, ldr=not self.state.ldr))

            if await self.async_send(
                plan_ldr(current=self.state.ldr, target=target), sequence=True, on_failure=failed
            ):
                self._set_state(replace(self.state, ldr=target))

    async def async_set_region(self, target: str) -> None:
        """Move the REGION setting to target, one of protocol.REGIONS."""
        async with self._sequence_lock:

            def failed(err: CltConnectionError) -> None:
                # The first press only shows the region, each further one advances it.
                advanced = max(0, err.sent - 1)
                index = (REGIONS.index(self.state.region) + advanced) % len(REGIONS)
                self._set_state(replace(self.state, region=REGIONS[index]))

            if await self.async_send(
                plan_region(current=self.state.region, target=target), sequence=True, on_failure=failed
            ):
                self._set_state(replace(self.state, region=target))

    @callback
    def set_assumed(self, **changes: Any) -> None:
        """Overwrite parts of the assumed state without sending anything."""
        self._set_state(replace(self.state, **changes))

    # -------------------------------------------------------------- internal

    def _ble_device(self):
        return bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)

    @callback
    def _on_advertisement(
        self, service_info: bluetooth.BluetoothServiceInfoBleak, _change: bluetooth.BluetoothChange
    ) -> None:
        self.rssi = service_info.rssi
        self.client.poke()

    @callback
    def _on_sent(self, command: Command) -> None:
        self._set_state(apply(self.state, command, steps=self.steps))

    @callback
    def _set_state(self, state: ClockState) -> None:
        self.state = state
        self._store.async_delay_save(self.state.to_dict, SAVE_DELAY)
        self._notify()

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()
