"""Tests for the BLE client, using a fake Bleak client."""

from __future__ import annotations

import asyncio

import pytest
from bleak.exc import BleakError

from custom_components.clt_wortuhr.client import CltClient, CltConnectionError
from custom_components.clt_wortuhr.protocol import Command, encode


class FakeBleakClient:
    """Stands in for a connected BleakClient."""

    def __init__(self, fail_writes: int = 0) -> None:
        self.writes: list[bytes] = []
        self.is_connected = True
        self.fail_writes = fail_writes

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool) -> None:
        if self.fail_writes:
            self.fail_writes -= 1
            raise BleakError("write failed")
        self.writes.append(data)

    async def start_notify(self, uuid, callback) -> None:
        return None

    async def disconnect(self) -> None:
        self.is_connected = False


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
        self.client.is_connected = True
        return self.client


def make_client(connector, device: object | None = "dev", **kwargs) -> CltClient:
    return CltClient(
        "BT150095",
        lambda: device,
        command_delay=0,
        keep_connected=False,
        connector=connector,
        **kwargs,
    )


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


async def test_retries_once_after_write_error() -> None:
    fake = FakeBleakClient(fail_writes=1)
    connector = FakeConnector(fake)
    client = make_client(connector)
    await client.start()
    assert await client.send([Command.RED]) is True
    await client.stop()
    assert fake.writes == [encode(Command.RED)]
    assert connector.connects == 2


async def test_raises_after_second_failure() -> None:
    client = make_client(FakeConnector(FakeBleakClient(fail_writes=2)))
    await client.start()
    with pytest.raises(CltConnectionError):
        await client.send([Command.RED])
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


async def test_listeners_see_connection_changes() -> None:
    seen: list[bool] = []
    client = make_client(FakeConnector(FakeBleakClient()))
    client.add_listener(seen.append)
    await client.start()
    await client.send([Command.RED])
    await client.stop()
    assert seen == [True, False]
