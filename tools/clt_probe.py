# /// script
# requires-python = ">=3.11"
# dependencies = ["bleak>=0.22"]
# ///
"""Probe tool for CLT word clocks with BLE module.

Examples:
    uv run tools/clt_probe.py scan
    uv run tools/clt_probe.py services AA:BB:CC:DD:EE:FF
    uv run tools/clt_probe.py send AA:BB:CC:DD:EE:FF power
    uv run tools/clt_probe.py send AA:BB:CC:DD:EE:FF darker --repeat 30 --delay 300
    uv run tools/clt_probe.py listen AA:BB:CC:DD:EE:FF --seconds 120
    uv run tools/clt_probe.py repl AA:BB:CC:DD:EE:FF
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
import threading
import time
from pathlib import Path
from types import ModuleType

from bleak import BleakClient, BleakScanner
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.exc import BleakError

PROTOCOL_PATH = (
    Path(__file__).resolve().parent.parent / "custom_components" / "clt_wortuhr" / "protocol.py"
)


def _load_protocol() -> ModuleType:
    spec = importlib.util.spec_from_file_location("clt_protocol", PROTOCOL_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {PROTOCOL_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


P = _load_protocol()
START = time.monotonic()


def log(message: str) -> None:
    print(f"[{time.monotonic() - START:8.2f}s] {message}", flush=True)


def on_notify(_char: BleakGATTCharacteristic, data: bytearray) -> None:
    text = bytes(data).decode("ascii", errors="replace").replace("\n", "\\n").replace("\r", "\\r")
    log(f"NOTIFY {bytes(data).hex(' ')} | {text!r}")


async def cmd_scan(args: argparse.Namespace) -> None:
    log(f"Scanning for {args.timeout}s ...")
    found = await BleakScanner.discover(timeout=args.timeout, return_adv=True)
    for device, adv in sorted(found.values(), key=lambda item: item[1].rssi, reverse=True):
        name = (adv.local_name or device.name or "").strip()
        is_clock = P.is_clock_name(name)
        if not is_clock and not args.all:
            continue
        marker = "CLT" if is_clock else "   "
        print(f"{marker} {device.address}  rssi={adv.rssi:4d}  name={name!r}")
        print(f"      service_uuids={adv.service_uuids}")
        if adv.manufacturer_data:
            print(f"      manufacturer_data={ {k: v.hex() for k, v in adv.manufacturer_data.items()} }")


BLE_ERRORS = (BleakError, OSError, TimeoutError)


class Link:
    """Connection bookkeeping shared with the disconnect callback."""

    requested_disconnect = False
    connected_at = 0.0
    last_write: float | None = None


class SendFailed(Exception):
    """A write failed after `sent` successful repetitions."""

    def __init__(self, sent: int, cause: BaseException) -> None:
        super().__init__(str(cause))
        self.sent = sent


def on_disconnect(_client: BleakClient) -> None:
    if Link.requested_disconnect:
        log("disconnected (requested)")
    else:
        log(f"DISCONNECTED (link lost after {time.monotonic() - Link.connected_at:.1f}s connected)")


async def _enable_notify(client: BleakClient) -> None:
    try:
        await client.start_notify(P.CHAR_UUID, on_notify)
        log("Notifications enabled")
    except Exception as err:  # noqa: BLE001 - probe tool, report and go on
        log(f"Notifications not available: {err}")


async def _establish(client: BleakClient) -> None:
    Link.requested_disconnect = False
    await client.connect()
    Link.connected_at = time.monotonic()


async def _disconnect(client: BleakClient) -> None:
    Link.requested_disconnect = True
    await client.disconnect()


async def _connect(address: str) -> BleakClient:
    log(f"Looking for {address} ...")
    device = await BleakScanner.find_device_by_address(address, timeout=15.0)
    if device is None:
        raise SystemExit(f"Device {address} not found")
    client = BleakClient(device, disconnected_callback=on_disconnect)
    await _establish(client)
    log(f"Connected to {device.name} ({address})")
    await _enable_notify(client)
    return client


async def _write(client: BleakClient, command: object, repeat: int, delay_ms: int) -> None:
    for index in range(repeat):
        if index:
            await asyncio.sleep(delay_ms / 1000)
        try:
            await client.write_gatt_char(P.CHAR_UUID, P.encode(command), response=False)
        except BLE_ERRORS as err:
            raise SendFailed(index, err) from err
        now = time.perf_counter()
        gap = "" if Link.last_write is None else f" +{(now - Link.last_write) * 1000:.1f}ms"
        Link.last_write = now
        log(f"SENT {command.name} ({index + 1}/{repeat}){gap}")


async def cmd_services(args: argparse.Namespace) -> None:
    client = await _connect(args.address)
    try:
        for service in client.services:
            print(f"Service {service.uuid}  {service.description}")
            for char in service.characteristics:
                print(f"  Char {char.uuid}  props={char.properties}  handle={char.handle}")
    finally:
        await _disconnect(client)


async def cmd_send(args: argparse.Namespace) -> None:
    commands = [P.parse_command(text) for text in args.commands]
    client = await _connect(args.address)
    try:
        for index, command in enumerate(commands):
            if index:
                await asyncio.sleep(args.delay / 1000)
            await _write(client, command, args.repeat, args.delay)
        if args.listen:
            log(f"Listening {args.listen}s for notifications ...")
            await asyncio.sleep(args.listen)
    finally:
        await _disconnect(client)


async def cmd_listen(args: argparse.Namespace) -> None:
    client = await _connect(args.address)
    try:
        log(f"Listening {args.seconds}s. Use the IR remote now to see if the clock reports anything.")
        await asyncio.sleep(args.seconds)
    finally:
        await _disconnect(client)


REPL_HELP = """Commands:
  <name>[*N]     send a command, optionally N times, e.g. power, darker*12
  delay <ms>     set pause between repeated commands (current: {delay} ms)
  list           show all command names
  quit           disconnect and exit"""


def _parse_int(text: str, minimum: int) -> int | None:
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value >= minimum else None


async def _read_line(prompt: str) -> str:
    """Read stdin in a daemon thread so Ctrl+C does not wait for a pending input()."""
    loop = asyncio.get_running_loop()
    future: asyncio.Future[str] = loop.create_future()

    def deliver(setter, value) -> None:
        if not future.done():
            setter(value)

    def reader() -> None:
        try:
            result = (future.set_result, input(prompt))
        except BaseException as err:  # noqa: BLE001 - forwarded to the awaiting task
            result = (future.set_exception, err)
        try:
            loop.call_soon_threadsafe(deliver, *result)
        except RuntimeError:
            pass  # event loop already closed

    threading.Thread(target=reader, daemon=True).start()
    return await future


async def cmd_repl(args: argparse.Namespace) -> None:
    delay = args.delay
    client = await _connect(args.address)
    print(REPL_HELP.format(delay=delay))
    try:
        while True:
            try:
                line = (await _read_line("> ")).strip()
            except EOFError:
                break
            if not line:
                continue
            if line in ("quit", "exit"):
                break
            if line == "list":
                print(", ".join(c.name.lower() for c in P.Command))
                continue
            if line == "delay" or line.startswith("delay "):
                parts = line.split()
                value = _parse_int(parts[1], 0) if len(parts) == 2 else None
                if value is None:
                    print("usage: delay <ms>  (integer >= 0)")
                    continue
                delay = value
                print(f"delay = {delay} ms")
                continue
            name, _, count = line.partition("*")
            try:
                command = P.parse_command(name.strip())
            except ValueError as err:
                print(err)
                continue
            repeat = _parse_int(count.strip(), 1) if count else 1
            if repeat is None:
                print(f"invalid repeat count {count!r}, use a positive integer")
                continue
            try:
                if not client.is_connected:
                    log("Reconnecting ...")
                    await _establish(client)
                    log("Reconnected")
                    await _enable_notify(client)
                await _write(client, command, repeat, delay)
            except SendFailed as err:
                log(f"SEND FAILED after {err.sent}/{repeat}: {err}")
            except BLE_ERRORS as err:
                log(f"SEND FAILED after 0/{repeat}: {err}")
    finally:
        await _disconnect(client)


def _positive_int(text: str) -> int:
    value = _parse_int(text, 1)
    if value is None:
        raise argparse.ArgumentTypeError(f"must be an integer >= 1, got {text!r}")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)

    scan = sub.add_parser("scan", help="list nearby CLT clocks")
    scan.add_argument("--timeout", type=float, default=10.0)
    scan.add_argument("--all", action="store_true", help="also list non-CLT devices")
    scan.set_defaults(func=cmd_scan)

    services = sub.add_parser("services", help="dump GATT services and characteristics")
    services.add_argument("address")
    services.set_defaults(func=cmd_services)

    send = sub.add_parser("send", help="send one or more commands")
    send.add_argument("address")
    send.add_argument("commands", nargs="+", help="command names or numeric codes")
    send.add_argument("--repeat", type=_positive_int, default=1)
    send.add_argument("--delay", type=int, default=300, help="pause between commands in ms")
    send.add_argument("--listen", type=float, default=0.0, help="seconds to wait for notifications")
    send.set_defaults(func=cmd_send)

    listen = sub.add_parser("listen", help="stay connected and print notifications")
    listen.add_argument("address")
    listen.add_argument("--seconds", type=float, default=60.0)
    listen.set_defaults(func=cmd_listen)

    repl = sub.add_parser("repl", help="interactive session")
    repl.add_argument("address")
    repl.add_argument("--delay", type=int, default=300)
    repl.set_defaults(func=cmd_repl)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        asyncio.run(args.func(args))
    except KeyboardInterrupt:
        print("\nInterrupted", file=sys.stderr)
        sys.exit(130)
    except (ValueError, *BLE_ERRORS) as err:
        print(f"error: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
