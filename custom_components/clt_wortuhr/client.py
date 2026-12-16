"""BLE client for one CLT clock.

Keeps a connection (or connects on demand), serializes all writes through a
queue with a pause between commands and retries a failed write once after a
reconnect. Writes a harmless filler key where the clock would lose a command.
Has no Home Assistant dependency so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
import logging
import time

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak_retry_connector import (
    BLEAK_RETRY_EXCEPTIONS,
    BleakClientWithServiceCache,
    establish_connection,
)

from .protocol import CHAR_UUID, FILLER_PAUSE, FILLER_PERIOD, Command, encode

_LOGGER = logging.getLogger(__name__)

BACKOFF_MIN = 2.0
BACKOFF_MAX = 60.0
# The clock only advances LDR/REGION for presses within about 1.5 s of each
# other. Two sequences closer together than that would merge into one.
SEQUENCE_SETTLE = 2.0

# BleakError, TimeoutError, EOFError, BrokenPipeError and the errors bleak
# backends are known to raise for a lost connection.
_CONNECTION_ERRORS = BLEAK_RETRY_EXCEPTIONS

type DeviceProvider = Callable[[], BLEDevice | None]
type Connector = Callable[[BLEDevice, Callable[[BleakClient], None]], Awaitable[BleakClient]]
type Sleep = Callable[[float], Awaitable[None]]


class CltConnectionError(Exception):
    """Raised when commands could not be delivered to the clock.

    sent is the number of commands of the failed job that were written
    before the error. A write that raised is not counted, but it may still
    have reached the clock.
    """

    def __init__(self, message: str = "", sent: int = 0) -> None:
        super().__init__(message)
        self.sent = sent


@dataclass
class _Job:
    commands: list[Command]
    key: str | None
    sequence: bool
    future: asyncio.Future[bool]
    superseded: bool = field(default=False)
    sent: int = 0  # commands written so far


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
        sequence_settle: float = SEQUENCE_SETTLE,
        connector: Connector | None = None,
        on_sent: Callable[[Command], None] | None = None,
        sleep: Sleep = asyncio.sleep,
        filler: Callable[[], Command] = lambda: Command.NORMAL,
    ) -> None:
        self._name = name
        self._device_provider = device_provider
        self._delay = command_delay
        self._keep_connected = keep_connected
        self._idle_timeout = idle_timeout
        self._settle = sequence_settle
        self._connector = connector or self._establish
        self._on_sent = on_sent
        self._sleep = sleep
        # Returns the key written where the clock would lose a command. It must
        # change nothing on the clock, e.g. the transition already set.
        self._filler = filler
        self._client: BleakClient | None = None
        self._jobs: deque[_Job] = deque()
        self._current: _Job | None = None
        self._wakeup = asyncio.Event()
        self._conn_lock = asyncio.Lock()
        self._worker: asyncio.Task[None] | None = None
        self._reconnect_task: asyncio.Task[None] | None = None
        self._reconnect_sleeping = False
        self._idle_handle: asyncio.TimerHandle | None = None
        self._idle_task: asyncio.Task[None] | None = None
        self._listeners: list[Callable[[bool], None]] = []
        self._backoff = BACKOFF_MIN
        self._stopping = False
        # Writes on the current connection, fillers included.
        self._writes = 0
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
        """Stop all tasks and disconnect.

        Every pending job, queued or in flight, fails with CltConnectionError.
        """
        self._stopping = True
        self._cancel_idle_timer()
        tasks = [t for t in (self._worker, self._reconnect_task) if t is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if self._idle_task is not None:
            # Not cancelled: a disconnect that is already running must finish.
            await asyncio.gather(self._idle_task, return_exceptions=True)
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

    async def send(
        self, commands: Sequence[Command], *, key: str | None = None, sequence: bool = False
    ) -> bool:
        """Queue commands and wait until they are sent.

        Returns True once all commands were written. Returns False if a newer
        job with the same key replaced this one; some of its commands may
        already have been written by then. Jobs without a key are never
        replaced.

        A sequence job (LDR/REGION presses that only count when they follow
        each other quickly) is never resumed after a failure: once at least
        one of its commands was written, an error raises CltConnectionError
        with sent set to the number of written commands, so the caller can
        correct its assumed state. Failing before the first write is retried
        like any other job. After a sequence job the worker pauses for the
        settle time so that the next job does not merge with it. A sequence
        job cannot have a key.

        Any other job is resumed after an error: the connection is
        re-established once and the failed command is written again, which can
        repeat a command whose write raised but still reached the clock. The
        retry budget is one per job, not one per command.

        Raises CltConnectionError if the clock could not be reached. Cancelling
        the caller does not remove a queued job: it is still sent.
        """
        if self._stopping:
            raise CltConnectionError("client stopped")
        if sequence and key is not None:
            raise ValueError("a sequence job cannot have a key")
        if key is not None:
            for job in (*self._jobs, self._current):
                if job is not None and job.key == key:
                    job.superseded = True
        job = _Job(list(commands), key, sequence, asyncio.get_running_loop().create_future())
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
                except asyncio.CancelledError:
                    self._resolve_error(job, CltConnectionError("client stopped", sent=job.sent))
                    raise
                except Exception as err:  # noqa: BLE001 - the worker must survive
                    _LOGGER.exception("%s: unexpected error while sending", self._name)
                    self._resolve_error(job, CltConnectionError(str(err), sent=job.sent))
                finally:
                    self._current = None
                # Let the caller continue before the next job writes anything:
                # it may set the assumed state from this job's result.
                await asyncio.sleep(0)
                if job.sequence:
                    await self._sleep(self._settle)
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
                # The clock would lose this write: a filler takes its place.
                due = self._writes > 0 and self._writes % FILLER_PERIOD == 0
                filler = self._filler() if due else None
                await client.write_gatt_char(CHAR_UUID, encode(filler or command), response=False)
            except (*_CONNECTION_ERRORS, CltConnectionError) as err:
                if job.sequence and index > 0:
                    await self._drop_connection()
                    raise CltConnectionError(str(err), sent=job.sent) from err
                if retried:
                    raise CltConnectionError(str(err), sent=job.sent) from err
                retried = True
                _LOGGER.debug("%s: write failed (%s), reconnecting", self._name, err)
                await self._drop_connection()
                continue
            self._writes += 1
            if filler is not None:
                self.history.append((time.time(), f"FILLER {filler.name}"))
                await self._sleep(min(self._delay, FILLER_PAUSE))
                continue
            job.sent += 1
            self.history.append((time.time(), command.name))
            self._call_on_sent(command)
            index += 1
            await self._sleep(self._delay)
        return True

    def _call_on_sent(self, command: Command) -> None:
        if self._on_sent is None:
            return
        try:
            self._on_sent(command)
        except Exception:
            _LOGGER.exception("%s: on_sent callback failed", self._name)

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
            except _CONNECTION_ERRORS as err:
                raise CltConnectionError(str(err)) from err
            self._client = client
            self._writes = 0
            self._backoff = BACKOFF_MIN
            _LOGGER.info("%s: connected", self._name)
            self._notify_listeners(True)
            return client

    async def _drop_connection(self) -> None:
        """Close the link; a new connect waits until it is closed."""
        async with self._conn_lock:
            await self._drop_locked()

    async def _drop_locked(self) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        try:
            await client.disconnect()
        except _CONNECTION_ERRORS as err:
            _LOGGER.debug("%s: disconnect failed: %s", self._name, err)
        finally:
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
                await self._sleep(delay)
            finally:
                self._reconnect_sleeping = False
            try:
                await self._ensure_connected()
            except (CltConnectionError, *_CONNECTION_ERRORS) as err:
                self._backoff = min(self._backoff * 2, BACKOFF_MAX)
                delay = self._backoff
                _LOGGER.debug("%s: reconnect failed (%s), next try in %ss", self._name, err, delay)

    def _arm_idle_timer(self) -> None:
        if self._keep_connected or self._stopping or not self.connected:
            return
        self._cancel_idle_timer()
        loop = asyncio.get_running_loop()
        self._idle_handle = loop.call_later(self._idle_timeout, self._on_idle)

    def _on_idle(self) -> None:
        self._idle_handle = None
        self._idle_task = asyncio.create_task(self._idle_disconnect(), name=f"clt {self._name} idle")

    async def _idle_disconnect(self) -> None:
        async with self._conn_lock:
            if self._jobs or self._current is not None:
                return  # work arrived while waiting for the lock
            await self._drop_locked()

    def _cancel_idle_timer(self) -> None:
        if self._idle_handle is not None:
            self._idle_handle.cancel()
            self._idle_handle = None

    def _notify_listeners(self, connected: bool) -> None:
        for listener in list(self._listeners):
            try:
                listener(connected)
            except Exception:
                _LOGGER.exception("%s: connection listener failed", self._name)
