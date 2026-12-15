"""Fixtures for Home Assistant level tests."""

from __future__ import annotations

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

    def __init__(self, name, device_provider, *, on_sent: Callable[[Command], None], **_: object) -> None:
        self.sent: list[Command] = []
        self.on_sent = on_sent
        self.connected = True
        # Fail the next send once after this many commands (None: never). A value
        # equal to the number of commands fails after the last one.
        self.fail_after: int | None = None
        self.calls: list[tuple[list[Command], str | None, bool]] = []
        self.history: deque[tuple[float, str]] = deque(maxlen=20)
        self._listeners: list[Callable[[bool], None]] = []

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    def poke(self) -> None:
        return None

    def add_listener(self, listener: Callable[[bool], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def set_connected(self, connected: bool) -> None:
        self.connected = connected
        for listener in list(self._listeners):
            listener(connected)

    async def send(
        self, commands: Sequence[Command], *, key: str | None = None, sequence: bool = False
    ) -> bool:
        self.calls.append((list(commands), key, sequence))
        limit, self.fail_after = self.fail_after, None
        for index, command in enumerate(commands):
            if limit is not None and index >= limit:
                raise CltConnectionError("link lost", sent=index)
            self.sent.append(command)
            self.on_sent(command)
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
