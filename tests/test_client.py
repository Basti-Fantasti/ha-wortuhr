"""Tests for the BLE client, using a fake Bleak client."""

from __future__ import annotations

import asyncio

import pytest
from bleak.exc import BleakError

from custom_components.clt_wortuhr.client import SEQUENCE_SETTLE, CltClient, CltConnectionError
from custom_components.clt_wortuhr import protocol
from custom_components.clt_wortuhr.protocol import FILLER_PAUSE, FILLER_PERIOD, Command, encode

real_sleep = asyncio.sleep


class FakeBleakClient:
    """Stands in for a connected BleakClient."""

    def __init__(
        self,
        fail_writes: int = 0,
        fail_on: set[int] | None = None,
        error: type[Exception] = BleakError,
        log: list[str] | None = None,
        disconnect_gate: asyncio.Event | None = None,
    ) -> None:
        self.log = log if log is not None else []
        self.disconnect_gate = disconnect_gate
        self.writes: list[bytes] = []
        self.is_connected = True
        self.fail_writes = fail_writes
        self.fail_on = fail_on or set()
        self.error = error
        self.attempts = 0

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool) -> None:
        attempt = self.attempts
        self.attempts += 1
        if self.fail_writes or attempt in self.fail_on:
            self.fail_writes = max(0, self.fail_writes - 1)
            raise self.error("write failed")
        self.writes.append(data)

    async def disconnect(self) -> None:
        self.log.append("disconnect-start")
        if self.disconnect_gate is not None:
            await self.disconnect_gate.wait()
        self.is_connected = False
        self.log.append("disconnect-end")


class FakeConnector:
    """Hands out the same fake client and counts connects."""

    def __init__(self, client: FakeBleakClient, gate: asyncio.Event | None = None) -> None:
        self.client = client
        self.connects = 0
        self.gate = gate

    async def __call__(self, device, disconnected_callback):
        if self.gate is not None:
            await self.gate.wait()
        self.connects += 1
        self.client.log.append("connect")
        self.client.is_connected = True
        return self.client


class Sleeps:
    """Replaces asyncio.sleep: records the arguments and returns at once."""

    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.calls.append(delay)


def make_client(
    connector, device: object | None = "dev", command_delay: float = 0, **kwargs
) -> CltClient:
    return CltClient(
        "BT150095",
        lambda: device,
        command_delay=command_delay,
        keep_connected=False,
        connector=connector,
        **kwargs,
    )


async def run_loop() -> None:
    """Let every ready task run for a few iterations."""
    for _ in range(5):
        await real_sleep(0)


async def test_sends_in_order() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    client = make_client(FakeConnector(fake), on_sent=sent.append)
    await client.start()
    assert await client.send([Command.POWER, Command.RED]) is True
    await client.stop()
    assert fake.writes == [encode(Command.POWER), encode(Command.RED)]
    assert sent == [Command.POWER, Command.RED]
    assert [name for _, name in client.history] == ["POWER", "RED"]


async def test_command_delay_is_applied_after_every_command() -> None:
    sleeps = Sleeps()
    client = make_client(FakeConnector(FakeBleakClient()), command_delay=0.25, sleep=sleeps)
    await client.start()
    await client.send([Command.POWER, Command.RED, Command.GREEN])
    await client.stop()
    assert sleeps.calls == [0.25, 0.25, 0.25]


async def test_retries_once_after_write_error() -> None:
    fake = FakeBleakClient(fail_writes=1)
    connector = FakeConnector(fake)
    sent: list[Command] = []
    client = make_client(connector, on_sent=sent.append)
    await client.start()
    assert await client.send([Command.RED]) is True
    await client.stop()
    assert fake.writes == [encode(Command.RED)]
    assert connector.connects == 2
    assert sent == [Command.RED]
    assert [name for _, name in client.history] == ["RED"]


async def test_resumes_non_sequence_job_without_repeating_sent_commands() -> None:
    fake = FakeBleakClient(fail_on={1})
    connector = FakeConnector(fake)
    sent: list[Command] = []
    client = make_client(connector, on_sent=sent.append)
    await client.start()
    assert await client.send([Command.POWER, Command.RED, Command.GREEN]) is True
    await client.stop()
    assert fake.writes == [encode(Command.POWER), encode(Command.RED), encode(Command.GREEN)]
    assert sent == [Command.POWER, Command.RED, Command.GREEN]
    assert connector.connects == 2


async def test_raises_after_second_failure() -> None:
    client = make_client(FakeConnector(FakeBleakClient(fail_writes=2)))
    await client.start()
    with pytest.raises(CltConnectionError) as info:
        await client.send([Command.RED])
    assert info.value.sent == 0
    await client.stop()


async def test_raises_when_device_not_in_range() -> None:
    client = make_client(FakeConnector(FakeBleakClient()), device=None)
    await client.start()
    with pytest.raises(CltConnectionError):
        await client.send([Command.RED])
    await client.stop()


async def test_newer_job_with_same_key_supersedes_older() -> None:
    gate = asyncio.Event()
    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake, gate))
    await client.start()
    first = asyncio.create_task(client.send([Command.DARKER] * 5, key="brightness"))
    await asyncio.sleep(0)
    second = asyncio.create_task(client.send([Command.BRIGHTER], key="brightness"))
    await asyncio.sleep(0)
    gate.set()
    assert await first is False
    assert await second is True
    await client.stop()
    assert fake.writes == [encode(Command.BRIGHTER)]


async def test_supersede_in_the_middle_of_a_job_stops_it() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    tasks: list[asyncio.Task[bool]] = []

    async def sleep(delay: float) -> None:
        # Runs after the first command: a newer job arrives meanwhile.
        if not tasks:
            tasks.append(asyncio.create_task(client.send([Command.BRIGHTER], key="brightness")))
            await real_sleep(0)

    client = make_client(FakeConnector(fake), command_delay=0.1, on_sent=sent.append, sleep=sleep)
    await client.start()
    assert await client.send([Command.DARKER] * 5, key="brightness") is False
    assert await tasks[0] is True
    await client.stop()
    assert sent == [Command.DARKER, Command.BRIGHTER]
    assert fake.writes == [encode(Command.DARKER), encode(Command.BRIGHTER)]


async def test_empty_job_with_key_stops_a_running_job_and_waits_for_it() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    stopper: list[asyncio.Task[bool]] = []

    async def sleep(delay: float) -> None:
        # Runs after the first command: an empty job with the same key arrives.
        if not stopper:
            stopper.append(asyncio.create_task(client.send([], key="brightness")))
            await real_sleep(0)

    client = make_client(FakeConnector(fake), command_delay=0.1, on_sent=sent.append, sleep=sleep)
    await client.start()
    run = asyncio.create_task(client.send([Command.DARKER] * 5, key="brightness"))
    await run_loop()
    assert await stopper[0] is True
    # The empty job resolves only after the replaced job has ended.
    assert run.done()
    assert await run is False
    await client.stop()
    assert sent == [Command.DARKER]


async def test_jobs_without_key_are_never_superseded() -> None:
    gate = asyncio.Event()
    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake, gate))
    await client.start()
    first = asyncio.create_task(client.send([Command.DARKER], key="brightness"))
    await run_loop()
    plain = asyncio.create_task(client.send([Command.LDR, Command.LDR]))
    plain_again = asyncio.create_task(client.send([Command.POWER]))
    second = asyncio.create_task(client.send([Command.BRIGHTER], key="brightness"))
    await run_loop()
    gate.set()
    assert await first is False
    assert await plain is True
    assert await plain_again is True
    assert await second is True
    await client.stop()
    assert fake.writes == [encode(c) for c in (Command.LDR, Command.LDR, Command.POWER, Command.BRIGHTER)]


async def test_different_keys_are_independent() -> None:
    gate = asyncio.Event()
    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake, gate))
    await client.start()
    one = asyncio.create_task(client.send([Command.DARKER], key="brightness"))
    two = asyncio.create_task(client.send([Command.RED], key="color"))
    await run_loop()
    gate.set()
    assert await one is True
    assert await two is True
    await client.stop()
    assert fake.writes == [encode(Command.DARKER), encode(Command.RED)]


async def test_listeners_see_connection_changes() -> None:
    seen: list[bool] = []
    client = make_client(FakeConnector(FakeBleakClient()))
    client.add_listener(seen.append)
    await client.start()
    await client.send([Command.RED])
    await client.stop()
    assert seen == [True, False]


async def test_eof_error_fails_the_job_but_not_the_worker() -> None:
    fake = FakeBleakClient(fail_writes=2, error=EOFError)
    client = make_client(FakeConnector(fake))
    await client.start()
    with pytest.raises(CltConnectionError):
        await client.send([Command.RED])
    assert await client.send([Command.GREEN]) is True
    await client.stop()
    assert fake.writes == [encode(Command.GREEN)]


async def test_unexpected_error_fails_the_job_but_not_the_worker() -> None:
    fake = FakeBleakClient(fail_writes=1, error=RuntimeError)
    client = make_client(FakeConnector(fake))
    await client.start()
    with pytest.raises(CltConnectionError):
        await client.send([Command.RED])
    assert await client.send([Command.GREEN]) is True
    await client.stop()
    assert fake.writes == [encode(Command.GREEN)]


async def test_failing_on_sent_callback_does_not_break_sending() -> None:
    def broken(_command: Command) -> None:
        raise ValueError("boom")

    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake), on_sent=broken)
    await client.start()
    assert await client.send([Command.RED, Command.GREEN]) is True
    assert await client.send([Command.POWER]) is True
    await client.stop()
    assert len(fake.writes) == 3


async def test_failing_listener_does_not_break_sending() -> None:
    def broken(_connected: bool) -> None:
        raise ValueError("boom")

    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake))
    client.add_listener(broken)
    await client.start()
    assert await client.send([Command.RED]) is True
    await client.stop()
    assert fake.writes == [encode(Command.RED)]


async def test_stop_fails_queued_and_in_flight_jobs() -> None:
    gate = asyncio.Event()  # never set: the first job hangs while connecting
    client = make_client(FakeConnector(FakeBleakClient(), gate))
    await client.start()
    in_flight = asyncio.create_task(client.send([Command.RED]))
    await run_loop()
    queued = asyncio.create_task(client.send([Command.GREEN]))
    await run_loop()
    await client.stop()
    with pytest.raises(CltConnectionError):
        await in_flight
    with pytest.raises(CltConnectionError):
        await queued
    with pytest.raises(CltConnectionError):
        await client.send([Command.RED])


async def test_sequence_is_not_resumed_after_a_partial_failure() -> None:
    fake = FakeBleakClient(fail_on={1})
    connector = FakeConnector(fake)
    sent: list[Command] = []
    sleeps = Sleeps()
    client = make_client(connector, on_sent=sent.append, sleep=sleeps)
    await client.start()
    with pytest.raises(CltConnectionError) as info:
        await client.send([Command.LDR, Command.LDR], sequence=True)
    assert info.value.sent == 1
    await run_loop()  # the caller resumes before the worker settles
    assert sleeps.calls[-1] == SEQUENCE_SETTLE  # settles after a failure too
    await client.stop()
    assert fake.writes == [encode(Command.LDR)]
    assert sent == [Command.LDR]
    assert connector.connects == 1


async def test_sequence_failing_at_the_first_command_is_retried_once() -> None:
    fake = FakeBleakClient(fail_on={0})
    connector = FakeConnector(fake)
    client = make_client(connector)
    await client.start()
    assert await client.send([Command.REGION] * 3, sequence=True) is True
    await client.stop()
    assert fake.writes == [encode(Command.REGION)] * 3
    assert connector.connects == 2


async def test_sequence_failing_twice_at_the_first_command_reports_nothing_sent() -> None:
    client = make_client(FakeConnector(FakeBleakClient(fail_writes=2)))
    await client.start()
    with pytest.raises(CltConnectionError) as info:
        await client.send([Command.LDR, Command.LDR], sequence=True)
    assert info.value.sent == 0
    await client.stop()


async def test_sequence_cannot_have_a_key() -> None:
    client = make_client(FakeConnector(FakeBleakClient()))
    await client.start()
    with pytest.raises(ValueError):
        await client.send([Command.LDR], key="x", sequence=True)
    await client.stop()


async def test_settle_wait_follows_a_sequence_but_not_a_normal_job() -> None:
    sleeps = Sleeps()
    client = make_client(
        FakeConnector(FakeBleakClient()), command_delay=0.5, sequence_settle=7.0, sleep=sleeps
    )
    await client.start()
    await client.send([Command.RED])
    await client.send([Command.GREEN])
    assert sleeps.calls == [0.5, 0.5]
    await client.send([Command.LDR, Command.LDR], sequence=True)
    await client.send([Command.POWER])
    await client.stop()
    assert sleeps.calls == [0.5, 0.5, 0.5, 0.5, 7.0, 0.5]


async def test_caller_continues_before_the_next_job_sends() -> None:
    log: list[str] = []
    client = make_client(
        FakeConnector(FakeBleakClient()), on_sent=lambda command: log.append(command.name), sleep=Sleeps()
    )
    await client.start()

    async def first() -> None:
        await client.send([Command.POWER])
        log.append("first resumed")

    jobs = [asyncio.create_task(first()), asyncio.create_task(client.send([Command.RED]))]
    await asyncio.gather(*jobs)
    await client.stop()
    assert log == ["POWER", "first resumed", "RED"]


async def test_idle_timeout_disconnects_in_on_demand_mode() -> None:
    fake = FakeBleakClient()
    seen: list[bool] = []
    client = make_client(FakeConnector(fake), idle_timeout=0)
    client.add_listener(seen.append)
    await client.start()
    await client.send([Command.RED])
    await run_loop()
    assert fake.is_connected is False
    assert client.connected is False
    assert seen == [True, False]
    await client.stop()


async def test_new_send_cancels_the_idle_timer() -> None:
    gate = asyncio.Event()

    async def sleep(delay: float) -> None:
        await gate.wait()

    client = make_client(FakeConnector(FakeBleakClient()), idle_timeout=1000, sleep=sleep)
    await client.start()
    gate.set()
    await client.send([Command.RED])
    await run_loop()
    assert client._idle_handle is not None  # armed once the queue is empty
    gate.clear()
    second = asyncio.create_task(client.send([Command.GREEN]))
    await run_loop()
    assert client._idle_handle is None  # cancelled while the job runs
    gate.set()
    await second
    await run_loop()
    assert client._idle_handle is not None
    await client.stop()
    assert client._idle_handle is None


async def test_stop_after_the_last_press_of_a_sequence_reports_both_sent() -> None:
    block = asyncio.Event()  # never set
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        calls.append(delay)
        if len(calls) == 2:  # the delay after the second press
            await block.wait()

    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake), command_delay=0.1, sleep=sleep)
    await client.start()
    job = asyncio.create_task(client.send([Command.LDR, Command.LDR], sequence=True))
    await run_loop()
    await client.stop()
    with pytest.raises(CltConnectionError) as info:
        await job
    assert info.value.sent == 2
    assert len(fake.writes) == 2


async def test_unexpected_error_in_a_sequence_reports_the_sent_count() -> None:
    fake = FakeBleakClient(fail_on={1}, error=RuntimeError)
    client = make_client(FakeConnector(fake))
    await client.start()
    with pytest.raises(CltConnectionError) as info:
        await client.send([Command.LDR, Command.LDR], sequence=True)
    assert info.value.sent == 1
    await client.stop()


async def test_send_during_idle_disconnect_waits_for_the_disconnect_to_end() -> None:
    log: list[str] = []
    release = asyncio.Event()
    fake = FakeBleakClient(log=log, disconnect_gate=release)
    connector = FakeConnector(fake)
    client = make_client(connector, idle_timeout=0)
    await client.start()
    await client.send([Command.RED])
    await run_loop()
    assert log == ["connect", "disconnect-start"]  # idle disconnect is running
    second = asyncio.create_task(client.send([Command.GREEN]))
    await run_loop()
    assert connector.connects == 1  # must not connect while the old link closes
    release.set()
    assert await second is True
    assert log[:4] == ["connect", "disconnect-start", "disconnect-end", "connect"]
    await client.stop()


async def test_stop_lets_a_running_idle_disconnect_finish() -> None:
    log: list[str] = []
    release = asyncio.Event()
    fake = FakeBleakClient(log=log, disconnect_gate=release)
    client = make_client(FakeConnector(fake), idle_timeout=0)
    await client.start()
    await client.send([Command.RED])
    await run_loop()
    assert log == ["connect", "disconnect-start"]
    stopping = asyncio.create_task(client.stop())
    await run_loop()
    assert not stopping.done()  # waits for the disconnect
    release.set()
    await stopping
    assert log == ["connect", "disconnect-start", "disconnect-end"]


async def test_keep_connected_connects_on_start() -> None:
    connector = FakeConnector(FakeBleakClient())
    client = CltClient("BT150095", lambda: "dev", command_delay=0, keep_connected=True, connector=connector)
    await client.start()
    for _ in range(10):
        await asyncio.sleep(0)
    assert client.connected
    await client.stop()
    assert not client.connected


async def test_disconnect_triggers_reconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("custom_components.clt_wortuhr.client.BACKOFF_MIN", 0)
    fake = FakeBleakClient()
    captured = {}

    async def connector(device, disconnected_callback):
        captured["cb"] = disconnected_callback
        fake.is_connected = True
        captured["count"] = captured.get("count", 0) + 1
        return fake

    client = CltClient("BT150095", lambda: "dev", command_delay=0, keep_connected=True, connector=connector)
    client._backoff = 0
    await client.start()
    for _ in range(10):
        await asyncio.sleep(0)
    fake.is_connected = False
    captured["cb"](fake)
    for _ in range(10):
        await asyncio.sleep(0)
    assert captured["count"] == 2
    assert client.connected
    await client.stop()


async def test_poke_skips_backoff_sleep() -> None:
    attempts = {"n": 0}
    fake = FakeBleakClient()

    async def connector(device, disconnected_callback):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise BleakError("not there")
        return fake

    client = CltClient("BT150095", lambda: "dev", command_delay=0, keep_connected=True, connector=connector)
    await client.start()
    for _ in range(10):
        await asyncio.sleep(0)
    assert not client.connected  # first attempt failed, loop sleeps BACKOFF
    client.poke()
    for _ in range(10):
        await asyncio.sleep(0)
    assert client.connected
    await client.stop()


# The clock loses every 16th write of a connection (#17, #33, ...); a filler takes its place.
ROTATION = [Command.RED, Command.GREEN, Command.DARK_BLUE, Command.PINK, Command.WHITE]


# Without a filler argument the client repeats NORMAL, the default transition.
FILLER = encode(Command.NORMAL)


def numbered(count: int) -> list[Command]:
    return [ROTATION[i % len(ROTATION)] for i in range(count)]


def test_filler_constants() -> None:
    # The clock counts valid commands only, so there is no invalid filler code.
    assert FILLER_PERIOD == 16
    assert not hasattr(protocol, "FILLER")


async def test_filler_before_every_16th_write_of_a_connection() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    sleeps = Sleeps()
    client = make_client(FakeConnector(fake), command_delay=0.15, on_sent=sent.append, sleep=sleeps)
    await client.start()
    commands = numbered(40)
    assert await client.send(commands) is True
    await client.stop()
    real = [encode(c) for c in commands]
    # Write #17 and #33 are fillers, 42 writes in all.
    assert fake.writes == real[:16] + [FILLER] + real[16:31] + [FILLER] + real[31:]
    assert sent == commands
    # The filler is followed by the command delay, capped at FILLER_PAUSE.
    assert sleeps.calls == [0.15] * 42
    names = [c.name for c in commands]
    expected_log = names[:16] + ["FILLER NORMAL"] + names[16:31] + ["FILLER NORMAL"] + names[31:]
    assert [name for _, name in client.history] == expected_log[-20:]


async def test_filler_pause_stays_short_with_a_long_command_delay() -> None:
    # LDR and REGION need each press within about 1.5 s of the previous one.
    sleeps = Sleeps()
    client = make_client(FakeConnector(FakeBleakClient()), command_delay=1.0, sleep=sleeps)
    await client.start()
    assert await client.send(numbered(17)) is True
    await client.stop()
    assert sleeps.calls == [1.0] * 16 + [FILLER_PAUSE] + [1.0]


async def test_filler_count_spans_jobs_on_one_connection() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    client = make_client(FakeConnector(fake), on_sent=sent.append)
    await client.start()
    for command in numbered(17):
        assert await client.send([command]) is True
    await client.stop()
    real = [encode(c) for c in numbered(17)]
    assert fake.writes == real[:16] + [FILLER] + real[16:]
    assert sent == numbered(17)


async def test_new_connection_resets_the_filler_count() -> None:
    fake = FakeBleakClient()
    connector = FakeConnector(fake)
    client = make_client(connector)
    await client.start()
    assert await client.send(numbered(10)) is True
    fake.is_connected = False  # link lost: the next job connects again
    assert await client.send(numbered(17)) is True
    await client.stop()
    assert connector.connects == 2
    real = [encode(c) for c in numbered(17)]
    assert fake.writes == [encode(c) for c in numbered(10)] + real[:16] + [FILLER] + real[16:]


async def test_failed_filler_is_retried_after_reconnect_without_filler() -> None:
    fake = FakeBleakClient(fail_on={16})  # the 17th write attempt is the filler
    connector = FakeConnector(fake)
    sent: list[Command] = []
    client = make_client(connector, on_sent=sent.append)
    await client.start()
    assert await client.send(numbered(16)) is True
    assert await client.send([Command.YELLOW]) is True
    await client.stop()
    # The new connection starts counting at 0, so no filler is due.
    assert fake.writes == [encode(c) for c in numbered(16)] + [encode(Command.YELLOW)]
    assert connector.connects == 2
    assert sent == [*numbered(16), Command.YELLOW]


async def test_failed_filler_inside_a_sequence_reports_only_real_commands() -> None:
    fake = FakeBleakClient(fail_on={16})  # the filler before the second LDR
    connector = FakeConnector(fake)
    sent: list[Command] = []
    client = make_client(connector, on_sent=sent.append, sleep=Sleeps())
    await client.start()
    assert await client.send(numbered(15)) is True
    with pytest.raises(CltConnectionError) as info:
        await client.send([Command.LDR, Command.LDR], sequence=True)
    assert info.value.sent == 1
    await client.stop()
    assert fake.writes == [encode(c) for c in numbered(15)] + [encode(Command.LDR)]
    assert sent == [*numbered(15), Command.LDR]
    assert connector.connects == 1


async def test_filler_counts_in_a_sequence_job_but_not_in_its_sent_count() -> None:
    block = asyncio.Event()  # never set
    calls: list[float] = []

    async def sleep(delay: float) -> None:
        calls.append(delay)
        if len(calls) == 18:  # the delay after the second LDR, after the filler
            await block.wait()

    fake = FakeBleakClient()
    client = make_client(FakeConnector(fake), command_delay=0.1, sleep=sleep)
    await client.start()
    first = asyncio.create_task(client.send(numbered(15)))
    await run_loop()
    assert await first is True
    job = asyncio.create_task(client.send([Command.LDR, Command.LDR], sequence=True))
    await run_loop()
    await client.stop()
    with pytest.raises(CltConnectionError) as info:
        await job
    assert info.value.sent == 2
    assert fake.writes[15:] == [encode(Command.LDR), FILLER, encode(Command.LDR)]


async def test_filler_is_the_command_the_filler_callback_returns() -> None:
    fake = FakeBleakClient()
    sent: list[Command] = []
    current = [Command.FADE]
    client = make_client(FakeConnector(fake), on_sent=sent.append, filler=lambda: current[0])
    await client.start()
    assert await client.send(numbered(17)) is True
    current[0] = Command.SLIDE
    assert await client.send(numbered(16)) is True
    await client.stop()
    real = [encode(c) for c in numbered(17)]
    more = [encode(c) for c in numbered(16)]
    # Write #17 and #33; the callback is asked at the time of each filler.
    assert fake.writes == real[:16] + [encode(Command.FADE)] + real[16:] + more[:14] + [
        encode(Command.SLIDE)
    ] + more[14:]
    assert sent == [*numbered(17), *numbered(16)]
    assert [name for _, name in client.history][-3:] == ["FILLER SLIDE", *(c.name for c in numbered(16)[14:])]
