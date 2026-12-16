"""Fixtures for Home Assistant level tests."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Generator, Sequence
from unittest.mock import patch

from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
import pytest

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import (
    CONF_INITIAL_LDR,
    CONF_INITIAL_POWER,
    CONF_INITIAL_REGION,
    DOMAIN,
)
from custom_components.clt_wortuhr.client import CltConnectionError
from custom_components.clt_wortuhr.protocol import SERVICE_UUID, Command

ADDRESS = "AA:BB:CC:DD:EE:01"
NAME = "BT22191"


def make_service_info(address: str = ADDRESS, name: str = NAME) -> BluetoothServiceInfoBleak:
    """Build a discovery record as the bluetooth integration would."""
    try:
        device = BLEDevice(address=address, name=name, details=None)
    except TypeError:  # bleak < 1.0 still requires rssi
        device = BLEDevice(address, name, None, -60)
    advertisement = AdvertisementData(
        local_name=name,
        manufacturer_data={},
        service_data={},
        service_uuids=[SERVICE_UUID],
        tx_power=None,
        rssi=-60,
        platform_data=(),
    )
    return BluetoothServiceInfoBleak(
        name=name,
        address=address,
        rssi=-60,
        manufacturer_data={},
        service_data={},
        service_uuids=[SERVICE_UUID],
        source="local",
        device=device,
        advertisement=advertisement,
        connectable=True,
        time=0,
        tx_power=None,
    )


class FakeClient:
    """Replaces CltClient in HA tests and records sent commands."""

    def __init__(
        self,
        name,
        device_provider,
        *,
        command_delay: float,
        keep_connected: bool,
        on_sent: Callable[[Command], None],
        filler: Callable[[], Command] | None = None,
        **_: object,
    ) -> None:
        self.device_provider = device_provider
        # Called by CltClient for the command written where the clock would lose one.
        self.filler = filler
        self.command_delay = command_delay
        self.keep_connected = keep_connected
        self.sent: list[Command] = []
        self.on_sent = on_sent
        self.connected = True
        self.stopped = False
        self.pokes = 0
        # Fail the next send once after this many commands (None: never). A value
        # equal to the number of commands fails after the last one.
        self.fail_after: int | None = None
        # Let the next send return False (replaced by a newer job with the same
        # key) after this many commands.
        self.supersede_after: int | None = None
        # Pause the next send before the command with this index until
        # release() or stop() is called.
        self.hold_after: int | None = None
        self._held: list[tuple[asyncio.Future[None], int]] = []
        # Running sends as [key, superseded], for the key replacement of CltClient.
        self._running: list[list] = []
        self.calls: list[tuple[list[Command], str | None, bool]] = []
        self.history: deque[tuple[float, str]] = deque(maxlen=20)
        self._listeners: list[Callable[[bool], None]] = []

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        """Like CltClient.stop: pending sends fail with the number already sent."""
        self.stopped = True
        self._fail_held("client stopped")

    def poke(self) -> None:
        self.pokes += 1

    def add_listener(self, listener: Callable[[bool], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def set_connected(self, connected: bool) -> None:
        self.connected = connected
        for listener in list(self._listeners):
            listener(connected)

    def release(self, *, fail: bool = False) -> None:
        """Continue (or fail) the send that hold_after paused."""
        if fail:
            self._fail_held("link lost")
            return
        held, self._held = self._held, []
        for future, _index in held:
            future.set_result(None)

    def _fail_held(self, message: str) -> None:
        held, self._held = self._held, []
        for future, index in held:
            future.set_exception(CltConnectionError(message, sent=index))

    async def send(
        self, commands: Sequence[Command], *, key: str | None = None, sequence: bool = False
    ) -> bool:
        if self.stopped:
            raise CltConnectionError("client stopped")
        if sequence and key is not None:
            raise ValueError("a sequence job cannot have a key")
        self.calls.append((list(commands), key, sequence))
        limit, self.fail_after = self.fail_after, None
        supersede, self.supersede_after = self.supersede_after, None
        hold, self.hold_after = self.hold_after, None
        # Like CltClient: a newer send with the same key replaces a running one
        # before its next command. Unlike CltClient, the newer send does not wait.
        job = [key, False]
        if key is not None:
            for other in self._running:
                if other[0] == key:
                    other[1] = True
        self._running.append(job)
        try:
            for index, command in enumerate(commands):
                if hold is not None and index == hold:
                    future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
                    self._held.append((future, index))
                    await future
                if limit is not None and index >= limit:
                    raise CltConnectionError("link lost", sent=index)
                if job[1] or (supersede is not None and index >= supersede):
                    return False
                self.sent.append(command)
                self.on_sent(command)
        finally:
            self._running.remove(job)
        if limit is not None:
            raise CltConnectionError("link lost", sent=len(commands))
        return True


@pytest.fixture(autouse=True)
def _bluetooth(enable_bluetooth: None) -> None:
    """Run every HA test with a mocked bluetooth stack."""
    return


@pytest.fixture
def fake_clients() -> Generator[list[FakeClient]]:
    """Patch the coordinator to use FakeClient, return the created instances."""
    created: list[FakeClient] = []

    def factory(*args, **kwargs) -> FakeClient:
        client = FakeClient(*args, **kwargs)
        created.append(client)
        return client

    with patch("custom_components.clt_wortuhr.coordinator.CltClient", side_effect=factory):
        yield created


@pytest.fixture
async def setup_entry(hass: HomeAssistant, fake_clients: list[FakeClient]) -> MockConfigEntry:
    """Set up one clock that is assumed on, with manual brightness and region DE."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDRESS,
        title=NAME,
        data={
            "address": ADDRESS,
            CONF_INITIAL_POWER: True,
            CONF_INITIAL_LDR: False,
            CONF_INITIAL_REGION: "DE",
        },
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def entity_id_for(hass: HomeAssistant, platform: str, key: str) -> str:
    """Look up an entity id by its unique id suffix."""
    from homeassistant.helpers import entity_registry as er

    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{ADDRESS}_{key}")
    assert entity_id is not None, f"{platform} {key} not registered"
    return entity_id


async def wait_until_held(client: FakeClient) -> None:
    """Let the event loop run until a send paused at hold_after."""
    for _ in range(50):
        if client._held:
            return
        await asyncio.sleep(0)
    raise AssertionError("send was not held")
