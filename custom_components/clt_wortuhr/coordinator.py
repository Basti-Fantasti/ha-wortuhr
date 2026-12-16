"""Runtime object for one CLT clock: client, assumed state, persistence."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
import logging
import time
from typing import Any

from bleak.backends.device import BLEDevice

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from .client import CltClient, CltConnectionError
from .const import (
    BAR_GONE,
    BAR_TIMEOUT,
    BAR_VISIBLE,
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
from .protocol import REGIONS, TRANSITION_COMMANDS, Command
from .state import ClockState, apply, plan_ldr, plan_level, plan_region, plan_toggle

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_DELAY = 5
# Seconds a state correction waits for a running power, LDR or REGION sequence.
ASSUMED_STATE_TIMEOUT = 30


def storage_key(entry_id: str) -> str:
    """Storage key of the assumed state of one config entry."""
    return f"{DOMAIN}.{entry_id}"


class CltDevice:
    """Everything Home Assistant knows about one clock."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.address: str = entry.data[CONF_ADDRESS]
        self.name: str = entry.title
        # The options flow stores numbers as float (NumberSelector).
        self.steps: int = int(entry.options.get(CONF_BRIGHTNESS_STEPS, DEFAULT_BRIGHTNESS_STEPS))
        self.keep_connected: bool = entry.options.get(CONF_KEEP_CONNECTED, DEFAULT_KEEP_CONNECTED)
        self.rssi: int | None = None
        self.state = ClockState(
            power=entry.data.get(CONF_INITIAL_POWER, True),
            ldr=entry.data.get(CONF_INITIAL_LDR, False),
            region=entry.data.get(CONF_INITIAL_REGION, DEFAULT_INITIAL_REGION),
        )
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, storage_key(entry.entry_id))
        # Set once the final state was saved on unload: later changes stay in memory.
        self._stopped = False
        # Whether the clock was advertising when last checked (on-demand availability).
        self._present = False
        self._listeners: list[Callable[[], None]] = []
        # Number of async_set_level calls waiting for their brightness job.
        self._brightness_runs = 0
        # Removes the Home Assistant stop listener; None once it fired.
        self._unsub_hass_stop: CALLBACK_TYPE | None = None
        # LDR and REGION sequences are planned from the assumed state, so they
        # must not overlap: a second plan would start from a stale value.
        self._sequence_lock = asyncio.Lock()
        self._monotonic = monotonic
        self._sleep = sleep
        # When the last BRIGHTER/DARKER was sent to a clock that was on.
        self._last_bar_press: float | None = None
        self.client = CltClient(
            self.name,
            self._ble_device,
            command_delay=entry.options.get(CONF_COMMAND_DELAY_MS, DEFAULT_COMMAND_DELAY_MS) / 1000,
            keep_connected=self.keep_connected,
            on_sent=self._on_sent,
            filler=lambda: self.state.transition,
        )

    # ------------------------------------------------------------- lifecycle

    async def async_start(self) -> None:
        """Restore state, start the client and watch advertisements."""
        if (stored := await self._store.async_load()) is not None:
            self.state = ClockState.from_dict(stored)
        self.client.add_listener(lambda _connected: self._notify())
        await self.client.start()
        # Stops the client if the setup fails later on. stop() is idempotent, so
        # the regular unload path may stop it first.
        self.entry.async_on_unload(self.client.stop)
        # Home Assistant does not unload config entries when it shuts down.
        self._unsub_hass_stop = self.hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STOP, self._async_on_hass_stop
        )
        self.entry.async_on_unload(self._remove_hass_stop_listener)
        self._present = bluetooth.async_address_present(self.hass, self.address, connectable=True)
        self.entry.async_on_unload(
            bluetooth.async_register_callback(
                self.hass,
                self._on_advertisement,
                bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
                bluetooth.BluetoothScanningMode.ACTIVE,
            )
        )
        self.entry.async_on_unload(
            bluetooth.async_track_unavailable(
                self.hass, self._on_unavailable, self.address, connectable=True
            )
        )

    async def async_stop(self) -> None:
        """Stop the client and flush the state to disk."""
        await self.client.stop()
        # Let the callers of failed jobs run their state corrections, so that
        # they are part of the final save.
        await asyncio.sleep(0)
        self._stopped = True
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

    async def async_set_power(self, target: bool, extra: Sequence[Command] = ()) -> None:
        """Switch the clock on or off, then send extra commands in the same job.

        POWER is a toggle, so it is planned under the sequence lock: a second
        call must see the state the first one left, or it would switch back.
        """
        async with self._sequence_lock:
            commands = plan_toggle(current=self.state.power, target=target, command=Command.POWER)
            await self.async_send([*commands, *extra])

    async def async_set_level(self, level: int) -> None:
        """Set an absolute brightness level.

        BRIGHTER and DARKER only work with manual brightness, so an automatic
        light sensor is switched to manual first. That switch runs as its own
        locked sequence job without a key: a later brightness change may replace the
        DARKER/BRIGHTER run, but must never cut the LDR double press in half.
        """
        self._ensure_on()
        # Validate the level before anything is pressed.
        commands = plan_level(level=level, steps=self.steps)
        await self.async_set_ldr(False)
        # From here to the point where client.send queues the brightness job
        # there is no await: no other LDR job can be queued in between, so the
        # clock is still on manual brightness when the job runs.
        self._set_state(replace(self.state, level=None))
        self._brightness_runs += 1
        try:
            done = await self.async_send(commands, key="brightness")
        finally:
            self._brightness_runs -= 1
        if done:
            # The clock may have been switched off, or to the light sensor, while
            # the job ran. Then the level is unknown.
            known = self.state.power and not self.state.ldr
            self._set_state(replace(self.state, level=level if known else None))

    async def async_set_ldr(self, target: bool) -> None:
        """Switch the light sensor to automatic (True) or manual (False)."""
        async with self._sequence_lock:
            self._ensure_on()

            def failed(err: CltConnectionError) -> None:
                # The second press is the one that switches. A clock switched off
                # in the meantime ignored the presses.
                if err.sent >= 2 and self.state.power:
                    self._set_state(replace(self.state, ldr=not self.state.ldr))

            if (
                await self.async_send(
                    plan_ldr(current=self.state.ldr, target=target), sequence=True, on_failure=failed
                )
                and self.state.power
            ):
                self._set_state(replace(self.state, ldr=target))

    async def async_set_region(self, target: str) -> None:
        """Move the REGION setting to target, one of protocol.REGIONS."""
        async with self._sequence_lock:
            self._ensure_on()

            def failed(err: CltConnectionError) -> None:
                # The first press only shows the region, each further one advances it.
                # A clock switched off in the meantime ignored the presses.
                if not self.state.power:
                    return
                advanced = max(0, err.sent - 1)
                index = (REGIONS.index(self.state.region) + advanced) % len(REGIONS)
                self._set_state(replace(self.state, region=REGIONS[index]))

            if (
                await self.async_send(
                    plan_region(current=self.state.region, target=target),
                    sequence=True,
                    on_failure=failed,
                )
                and self.state.power
            ):
                self._set_state(replace(self.state, region=target))

    async def async_set_transition(self, command: Command) -> None:
        """Select a word transition, one of protocol.TRANSITION_COMMANDS.

        A transition is a plain command, not a toggle. It is checked against the
        power state under the sequence lock all the same: a POWER toggle still
        in flight would make the check stale, and the clock ignores the key while
        off. The assumed state follows from the sent command (_on_sent).
        """
        if command not in TRANSITION_COMMANDS:
            raise ValueError(f"{command} is not a transition")
        async with self._sequence_lock:
            self._ensure_on()
            await self.async_send([command])

    async def async_press(self, command: Command) -> None:
        """Send one remote key as the user pressed it, without checking the state.

        The assumed state follows from the sent command (_on_sent). POWER always
        toggles, but runs under the sequence lock: a power, LDR or REGION
        sequence planned from the assumed state must not overlap with it. A
        single LDR or REGION press only shows the setting; it is sent as a
        sequence job, so the settle pause keeps a following LDR or REGION
        sequence from counting it as its first press.
        """
        # FIFO order and the settle pause come from CltClient and are tested in
        # tests/test_client.py; the FakeClient of the HA tests cannot show them.
        if command is Command.POWER:
            async with self._sequence_lock:
                await self.async_send([command])
            return
        await self.async_send([command], sequence=command in (Command.LDR, Command.REGION))

    async def async_step_brightness(self, command: Command) -> None:
        """Change the brightness by one step with BRIGHTER or DARKER.

        A press while the bar graph is hidden only shows it, so then a second
        press follows in the same job. While it is unclear whether the bar is
        still up, this waits until it is surely gone. The assumed state follows
        from the sent presses (_on_sent). While the clock is assumed off, a
        single press is sent as the user pressed it.
        """
        if command not in (Command.BRIGHTER, Command.DARKER):
            raise ValueError(f"{command} is not a brightness key")
        presses = [command]
        while self.state.power:
            elapsed = self._bar_elapsed()
            if elapsed is not None and elapsed < BAR_VISIBLE:
                break
            if elapsed is None or elapsed >= BAR_GONE:
                presses = [command, command]
                break
            await self._sleep(BAR_GONE - elapsed)
        await self.async_send(presses)

    @callback
    def set_assumed(self, **changes: Any) -> None:
        """Overwrite parts of the assumed state without sending anything."""
        self._set_state(replace(self.state, **changes))

    async def async_set_assumed(self, **changes: Any) -> None:
        """Overwrite parts of the assumed state once no sequence is running.

        A power, LDR or REGION sequence sets the state it planned when it ends.
        Waiting for the sequence lock applies the correction after that, so the
        correction wins. A brightness run would set its level when it ends as
        well, so it is stopped first; its remaining presses are not sent.
        """
        try:
            async with asyncio.timeout(ASSUMED_STATE_TIMEOUT):
                async with self._sequence_lock:
                    await self._async_stop_brightness_run()
                    self.set_assumed(**changes)
        except TimeoutError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="device_busy",
                translation_placeholders={"name": self.name},
            ) from err

    async def _async_stop_brightness_run(self) -> None:
        """Replace a queued or running brightness job and wait until it ended.

        An empty job with the same key supersedes it. The client runs jobs in
        order, so the empty job resolves after the replaced one stopped and its
        caller has seen the result.
        """
        if not self._brightness_runs:
            return
        try:
            await self.client.send([], key="brightness")
        except CltConnectionError:
            pass  # The client stopped, which failed the brightness job as well.

    # -------------------------------------------------------------- internal

    async def _async_on_hass_stop(self, _event: Event) -> None:
        """Disconnect when Home Assistant shuts down.

        The delayed state save is flushed by the store at the final write.
        """
        self._unsub_hass_stop = None
        await self.client.stop()

    @callback
    def _remove_hass_stop_listener(self) -> None:
        # Removing a one-time listener that already fired logs an error.
        if self._unsub_hass_stop is not None:
            self._unsub_hass_stop()
            self._unsub_hass_stop = None

    def _ensure_on(self) -> None:
        """Refuse settings while the clock is off: it ignores every key but POWER."""
        if not self.state.power:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="clock_off",
                translation_placeholders={"name": self.name},
            )

    def _ble_device(self) -> BLEDevice | None:
        return bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)

    @callback
    def _on_advertisement(
        self, service_info: bluetooth.BluetoothServiceInfoBleak, _change: bluetooth.BluetoothChange
    ) -> None:
        self.rssi = service_info.rssi
        if not self._present:
            self._present = True
            self._notify()
        self.client.poke()

    @callback
    def _on_unavailable(self, _service_info: bluetooth.BluetoothServiceInfoBleak) -> None:
        self._present = False
        self._notify()

    def _bar_elapsed(self) -> float | None:
        """Seconds since the last brightness press, None if there was none."""
        if self._last_bar_press is None:
            return None
        return self._monotonic() - self._last_bar_press

    @callback
    def _on_sent(self, command: Command) -> None:
        if command in (Command.BRIGHTER, Command.DARKER) and self.state.power:
            # A press while the bar graph is hidden only shows it.
            elapsed = self._bar_elapsed()
            self._last_bar_press = self._monotonic()
            if elapsed is None or elapsed >= BAR_TIMEOUT:
                return
        self._set_state(apply(self.state, command, steps=self.steps))

    @callback
    def _set_state(self, state: ClockState) -> None:
        self.state = state
        if not self._stopped:
            self._store.async_delay_save(self.state.to_dict, SAVE_DELAY)
        self._notify()

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()
