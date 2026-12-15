"""BLE client for one CLT clock.

Keeps a connection (or connects on demand), serializes all writes through a
queue with a pause between commands and retries a failed write once after a
reconnect. Has no Home Assistant dependency so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
import logging
import time

from bleak import BleakClient
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .protocol import CHAR_UUID, Command, encode

_LOGGER = logging.getLogger(__name__)

BACKOFF_MIN = 2.0
BACKOFF_MAX = 60.0

type DeviceProvider = Callable[[], BLEDevice | None]
type Connector = Callable[[BLEDevice, Callable[[BleakClient], None]], Awaitable[BleakClient]]


class CltConnectionError(Exception):
    """Raised when commands could not be delivered to the clock."""


@dataclass
class _Job:
    commands: list[Command]
    key: str | None
    future: asyncio.Future[bool]
    superseded: bool = field(default=False)


class CltClient:
    """Sends commands to one clock."""

    def __init__(
        self,
        name: str,
        device_provider: DeviceProvider,
        *,
        command_delay: float,
        keep_connected: bool,
        idle_timeout: float = 30.0,
        connector: Connector | None = None,
        on_sent: Callable[[Command], None] | None = None,
    ) -> None:
        self._name = name
        self._device_provider = device_provider
        self._delay = command_delay
        self._keep_connected = keep_connected
        self._idle_timeout = idle_timeout
        self._connector = connector or self._establish
        self._on_sent = on_sent
        self._client: BleakClient | None = None
        self._jobs: deque[_Job] = deque()
        self._current: _Job | None = None
        self._wakeup = asyncio.Event()
        self._conn_lock = asyncio.Lock()
        self._worker: asyncio.Task[None] | None = None
        self._reconnect_task: asyncio.Task[None] | None = None
        self._reconnect_sleeping = False
        self._idle_handle: asyncio.TimerHandle | None = None
        self._listeners: list[Callable[[bool], None]] = []
        self._backoff = BACKOFF_MIN
        self._stopping = False
        self.history: deque[tuple[float, str]] = deque(maxlen=20)

    # ------------------------------------------------------------------ public

    @property
    def connected(self) -> bool:
        """Return True while a BLE connection is up."""
        return self._client is not None and self._client.is_connected

    def add_listener(self, listener: Callable[[bool], None]) -> Callable[[], None]:
        """Call listener(connected) on every connection change."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def start(self) -> None:
        """Start the send worker and, if configured, the connection."""
        self._worker = asyncio.create_task(self._run(), name=f"clt {self._name} worker")
        if self._keep_connected:
            self._schedule_reconnect(0)

    async def stop(self) -> None:
        """Stop all tasks and disconnect."""
        self._stopping = True
        self._cancel_idle_timer()
        tasks = [t for t in (self._worker, self._reconnect_task) if t is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        while self._jobs:
            self._resolve_error(self._jobs.popleft(), CltConnectionError("client stopped"))
        await self._drop_connection()

    def poke(self) -> None:
        """The clock was seen advertising: reconnect now instead of waiting."""
        if not self._keep_connected or self._stopping or self.connected:
            return
        if self._reconnect_task is not None and not self._reconnect_task.done():
            if not self._reconnect_sleeping:
                return
            self._reconnect_task.cancel()
        self._reconnect_task = asyncio.create_task(self._reconnect_loop(0))

    async def send(self, commands: Sequence[Command], *, key: str | None = None) -> bool:
        """Queue commands and wait until they are sent.

        Returns False if a newer job with the same key replaced this one.
        Raises CltConnectionError if the clock could not be reached.
        """
        if self._stopping:
            raise CltConnectionError("client stopped")
        if key is not None:
            for job in (*self._jobs, self._current):
                if job is not None and job.key == key:
                    job.superseded = True
        job = _Job(list(commands), key, asyncio.get_running_loop().create_future())
        self._jobs.append(job)
        self._cancel_idle_timer()
        self._wakeup.set()
        return await job.future

    # ---------------------------------------------------------------- worker

    async def _run(self) -> None:
        while True:
            await self._wakeup.wait()
            self._wakeup.clear()
            while self._jobs:
                job = self._jobs.popleft()
                if job.superseded:
                    self._resolve(job, False)
                    continue
                self._current = job
                try:
                    self._resolve(job, await self._execute(job))
                except CltConnectionError as err:
                    self._resolve_error(job, err)
                finally:
                    self._current = None
            self._arm_idle_timer()

    async def _execute(self, job: _Job) -> bool:
        index = 0
        retried = False
        while index < len(job.commands):
            if job.superseded:
                return False
            command = job.commands[index]
            try:
                client = await self._ensure_connected()
                if job.superseded:  # replaced while connecting
                    return False
                await client.write_gatt_char(CHAR_UUID, encode(command), response=False)
            except (BleakError, TimeoutError, CltConnectionError) as err:
                if retried:
                    raise CltConnectionError(str(err)) from err
                retried = True
                _LOGGER.debug("%s: write failed (%s), reconnecting", self._name, err)
                await self._drop_connection()
                continue
            self.history.append((time.time(), command.name))
            if self._on_sent is not None:
                self._on_sent(command)
            index += 1
            await asyncio.sleep(self._delay)
        return True

    @staticmethod
    def _resolve(job: _Job, result: bool) -> None:
        if not job.future.done():
            job.future.set_result(result)

    @staticmethod
    def _resolve_error(job: _Job, err: Exception) -> None:
        if not job.future.done():
            job.future.set_exception(err)

    # ------------------------------------------------------------ connection

    async def _establish(
        self, device: BLEDevice, disconnected_callback: Callable[[BleakClient], None]
    ) -> BleakClient:
        return await establish_connection(
            BleakClientWithServiceCache,
            device,
            self._name,
            disconnected_callback=disconnected_callback,
            ble_device_callback=lambda: self._device_provider() or device,
        )

    async def _ensure_connected(self) -> BleakClient:
        async with self._conn_lock:
            if self._client is not None and self._client.is_connected:
                return self._client
            device = self._device_provider()
            if device is None:
                raise CltConnectionError(f"{self._name} is not in range")
            try:
                client = await self._connector(device, self._on_disconnect)
            except (BleakError, TimeoutError) as err:
                raise CltConnectionError(str(err)) from err
            try:
                await client.start_notify(CHAR_UUID, self._on_notify)
            except (BleakError, TimeoutError) as err:
                _LOGGER.debug("%s: notifications unavailable: %s", self._name, err)
            self._client = client
            self._backoff = BACKOFF_MIN
            _LOGGER.info("%s: connected", self._name)
            self._notify_listeners(True)
            return client

    async def _drop_connection(self) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        try:
            await client.disconnect()
        except (BleakError, TimeoutError) as err:
            _LOGGER.debug("%s: disconnect failed: %s", self._name, err)
        self._notify_listeners(False)

    def _on_disconnect(self, client: BleakClient) -> None:
        if client is not self._client:
            return
        _LOGGER.info("%s: disconnected", self._name)
        self._client = None
        self._notify_listeners(False)
        if self._keep_connected and not self._stopping:
            self._schedule_reconnect(self._backoff)

    def _schedule_reconnect(self, delay: float) -> None:
        if self._reconnect_task is not None and not self._reconnect_task.done():
            return
        self._reconnect_task = asyncio.create_task(self._reconnect_loop(delay))

    async def _reconnect_loop(self, delay: float) -> None:
        while not self._stopping and not self.connected:
            self._reconnect_sleeping = True
            try:
                await asyncio.sleep(delay)
            finally:
                self._reconnect_sleeping = False
            try:
                await self._ensure_connected()
            except CltConnectionError as err:
                self._backoff = min(self._backoff * 2, BACKOFF_MAX)
                delay = self._backoff
                _LOGGER.debug("%s: reconnect failed (%s), next try in %ss", self._name, err, delay)

    def _arm_idle_timer(self) -> None:
        if self._keep_connected or self._stopping:
            return
        self._cancel_idle_timer()
        loop = asyncio.get_running_loop()
        self._idle_handle = loop.call_later(
            self._idle_timeout, lambda: asyncio.ensure_future(self._drop_connection())
        )

    def _cancel_idle_timer(self) -> None:
        if self._idle_handle is not None:
            self._idle_handle.cancel()
            self._idle_handle = None

    def _notify_listeners(self, connected: bool) -> None:
        for listener in list(self._listeners):
            listener(connected)

    def _on_notify(self, _char: BleakGATTCharacteristic, data: bytearray) -> None:
        _LOGGER.debug("%s: notification %s", self._name, bytes(data).hex(" "))
