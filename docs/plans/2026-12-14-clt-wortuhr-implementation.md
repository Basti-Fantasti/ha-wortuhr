# CLT Wortuhr Integration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** HACS-Integration `clt_wortuhr`, die CLT-Wortuhren über ihr BLE-Modul (`BT` + Ziffern, z. B. `BT22191`) steuert, mit
Fernbedienungs- und Kachelkarte. Zuerst entsteht ein Testskript, mit dem die offenen Hardwarefragen an
einer echten Uhr geklärt werden.

**Architecture:** Reine Python-Module ohne HA-Abhängigkeit (`protocol.py`, `state.py`, `client.py`)
enthalten Protokoll, Zustandslogik und BLE-Client. Darüber liegt eine dünne HA-Schicht (`coordinator.py`,
Plattformen, Config Flow). Die Karten sind Lit-Komponenten in TypeScript, gebündelt in eine JS-Datei,
die die Integration selbst registriert. Design: `docs/plans/2026-12-14-clt-wortuhr-ha-integration-design.md`.

**Tech Stack:** Python 3.13, Home Assistant ≥ 2025.1, bleak, bleak-retry-connector, pytest +
pytest-homeassistant-custom-component (über uv, in WSL), TypeScript, Lit 3, Rollup.

---

## Arbeitsumgebung und Konventionen

- **Python-Tests laufen in WSL.** Home Assistant lässt sich unter Windows nicht als Testumgebung
  installieren. Alle `pytest`-Aufrufe gehen über `tools/run-tests.ps1` (Task 1), das in WSL mit einer
  eigenen venv `.venv-linux` arbeitet.
- **Das Testskript `tools/clt_probe.py` läuft unter Windows**, denn dort ist der Bluetooth-Adapter.
  WSL hat keinen Zugriff auf Bluetooth.
- **Immer `uv`**, nie `pip` oder nacktes `python`.
- **Commits:** Vor dem ersten Commit einer Sitzung den git-config-Skill anwenden. Commit-Messages im
  Imperativ, auf Englisch, ohne KI-Hinweis.
- **Frontend-Tasks:** Beim Umsetzen der Karten den ui-taste-skill anwenden. Der Code im Plan ist die
  funktionale Grundlage, Feinschliff am Aussehen ist erlaubt, solange Struktur und Verhalten gleich bleiben.
- **README und Hilfetexte:** stop-slop-Skill anwenden.

## Phasen

| Phase | Tasks | Ergebnis |
|---|---|---|
| 0 | 1–4 | Projektgerüst, Protokollmodul, Testskript, Hardwaretest-Protokoll |
| **Checkpoint** | 5 | Hardwaretest an der Uhr, Ergebnisse fließen in Defaults ein |
| 1 | 6–8 | Zustandslogik und BLE-Client, ohne HA |
| 2 | 9–17 | HA-Integration |
| 3 | 18–22 | Dashboard-Karten |
| 4 | 23–25 | HACS, CI, README, Abnahme in HA |

---

# Phase 0: Protokoll und Testskript

### Task 1: Projektgerüst

**Files:**
- Create: `pyproject.toml`
- Create: `tools/run-tests.ps1`
- Create: `custom_components/clt_wortuhr/__init__.py` (vorerst leer bis auf Docstring)
- Create: `tests/__init__.py`, `tests/conftest.py`
- Modify: `.gitignore`

**Step 1: `pyproject.toml` anlegen**

```toml
[project]
name = "ha-wortuhr"
version = "0.1.0"
description = "Home Assistant integration for CLT word clocks with BLE module"
requires-python = ">=3.13"
dependencies = []

[dependency-groups]
dev = [
    "pytest-homeassistant-custom-component",
]

[tool.uv]
package = false

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]
pythonpath = ["."]
```

**Step 2: `.gitignore` erweitern**

```gitignore
resource/
.venv/
.venv-linux/
__pycache__/
.pytest_cache/
node_modules/
```

**Step 3: `tools/run-tests.ps1` anlegen**

```powershell
# Runs the Python test suite inside WSL, where Home Assistant can be installed.
# Usage: .\tools\run-tests.ps1 [pytest args]
$ErrorActionPreference = "Stop"
$pytestArgs = $args -join " "
wsl -e bash -lc "cd /mnt/d/git_local/ha-wortuhr && export UV_PROJECT_ENVIRONMENT=.venv-linux && uv run pytest $pytestArgs"
exit $LASTEXITCODE
```

**Step 4: Paket und Test-Conftest anlegen**

`custom_components/clt_wortuhr/__init__.py`:

```python
"""CLT word clock integration."""
```

`tests/__init__.py`: leer.

`tests/conftest.py`:

```python
"""Shared pytest configuration."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load integrations from custom_components in every test."""
    return
```

**Step 5: Abhängigkeiten in WSL installieren und leeren Testlauf prüfen**

Run: `.\tools\run-tests.ps1 -q`
Expected: uv legt `.venv-linux` an, installiert Home Assistant. pytest meldet `no tests ran` (Exit-Code 5).
Das ist hier in Ordnung.

**Step 6: Commit**

```bash
git add pyproject.toml uv.lock .gitignore tools/run-tests.ps1 custom_components tests
git commit -m "Add project skeleton with uv and WSL test runner"
```

---

### Task 2: Protokollmodul

`protocol.py` darf **nichts** aus dem Paket importieren. Das Testskript lädt die Datei direkt über ihren Pfad.

**Files:**
- Create: `custom_components/clt_wortuhr/protocol.py`
- Test: `tests/test_protocol.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for the wire protocol."""

import pytest

from custom_components.clt_wortuhr.protocol import (
    COLOR_HS,
    REGIONS,
    Command,
    brightness_to_level,
    encode,
    is_clock_name,
    level_to_brightness,
    nearest_color,
    parse_command,
)


def test_encode_power() -> None:
    assert encode(Command.POWER) == b"16769055\n"


def test_all_24_commands_are_unique() -> None:
    assert len(Command) == 24
    assert len({c.value for c in Command}) == 24


@pytest.mark.parametrize(
    ("text", "expected"),
    [("power", Command.POWER), ("DARKER", Command.DARKER), ("16769055", Command.POWER)],
)
def test_parse_command(text: str, expected: Command) -> None:
    assert parse_command(text) is expected


def test_parse_command_unknown() -> None:
    with pytest.raises(ValueError):
        parse_command("banana")


@pytest.mark.parametrize(
    ("hs", "expected"),
    [
        ((2.0, 95.0), Command.RED),
        ((355.0, 80.0), Command.RED),
        ((118.0, 70.0), Command.GREEN),
        ((235.0, 100.0), Command.DARK_BLUE),
        ((205.0, 60.0), Command.LIGHT_BLUE),
        ((58.0, 90.0), Command.YELLOW),
        ((315.0, 90.0), Command.PINK),
        ((100.0, 10.0), Command.WHITE),
    ],
)
def test_nearest_color(hs: tuple[float, float], expected: Command) -> None:
    assert nearest_color(*hs) is expected


def test_color_table_has_seven_colors() -> None:
    assert len(COLOR_HS) == 7


@pytest.mark.parametrize(
    ("brightness", "steps", "level"),
    [(255, 10, 10), (1, 10, 2), (0, 10, 2), (128, 10, 6), (255, 4, 4), (1, 4, 2), (1, 3, 2), (255, 3, 3)],
)
def test_brightness_to_level_skips_dark_minimum(brightness: int, steps: int, level: int) -> None:
    # Level 1 is the darkest position, where the letters are off.
    assert brightness_to_level(brightness, steps) == level


def test_level_to_brightness_of_dark_minimum() -> None:
    assert level_to_brightness(1, 10) == 1


def test_level_to_brightness_round_trip() -> None:
    for steps in (3, 4, 10, 16):
        assert level_to_brightness(2, steps) == 1
        assert level_to_brightness(steps, steps) == 255
        for level in range(2, steps + 1):
            assert brightness_to_level(level_to_brightness(level, steps), steps) == level


def test_regions_in_clock_order() -> None:
    assert REGIONS == ("DE", "DE_SW", "DE_BA", "DE_SA", "CH", "CH_X", "EN", "FR", "IT", "NL", "ES")


@pytest.mark.parametrize("name", ["BT150095", "BT22191", "BT22191\r\n", "BT0"])
def test_is_clock_name_accepts_bt_with_digits(name: str) -> None:
    assert is_clock_name(name)


@pytest.mark.parametrize("name", ["", "BT", "BTspeaker", "bt22191", "XBT15", "HMSoft"])
def test_is_clock_name_rejects_others(name: str) -> None:
    assert not is_clock_name(name)
```

**Step 2: Test laufen lassen, er muss fehlschlagen**

Run: `.\tools\run-tests.ps1 tests/test_protocol.py -q`
Expected: FAIL mit `ModuleNotFoundError: No module named 'custom_components.clt_wortuhr.protocol'`

**Step 3: Implementierung**

```python
"""Wire protocol of the CLT word clock Bluetooth module.

The clock uses an HM-10 compatible BLE UART module. Every key of the original
IR remote is sent as its NEC code, written as a decimal ASCII string with a
trailing newline. The clock never reports its state.

This module must not import anything from Home Assistant or from this package:
tools/clt_probe.py loads it directly by file path.
"""

from __future__ import annotations

import re
from enum import Enum

SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
# Modules advertise as "BT" followed by digits: BT150095 in the manual,
# BT22191 on a real clock. Home Assistant needs three fixed leading
# characters per matcher, hence one manifest matcher per digit (BT0* .. BT9*).
NAME_PATTERN = re.compile(r"BT\d")

WHITE_SATURATION_LIMIT = 25.0

# Settings behind the REGION key, in the order the clock cycles through them.
# The first press only shows the current one; each further press within about
# 1.5 s moves on by one.
REGIONS: tuple[str, ...] = ("DE", "DE_SW", "DE_BA", "DE_SA", "CH", "CH_X", "EN", "FR", "IT", "NL", "ES")


class Command(Enum):
    """Keys of the CLT remote and their NEC codes."""

    TIME = 16752735
    REGION = 16720095
    SECONDS = 16736415
    POWER = 16769055
    RED = 16748655
    GREEN = 16716015
    DARK_BLUE = 16732335
    PINK = 16764975
    WHITE = 16756815
    LIGHT_BLUE = 16724175
    YELLOW = 16740495
    RAINBOW = 16773135
    NORMAL = 16754775
    FADE = 16722135
    MATRIX = 16738455
    SLIDE = 16771095
    HOUR_PLUS = 16750695
    HOUR_MINUS = 16746615
    MINUTE_PLUS = 16718055
    MINUTE_MINUS = 16713975
    BRIGHTER = 16734375
    DARKER = 16730295
    LDR = 16767015
    MODE = 16762935


# Hue/saturation the clock colors are shown with in Home Assistant.
COLOR_HS: dict[Command, tuple[float, float]] = {
    Command.RED: (0.0, 100.0),
    Command.YELLOW: (60.0, 100.0),
    Command.GREEN: (120.0, 100.0),
    Command.LIGHT_BLUE: (200.0, 100.0),
    Command.DARK_BLUE: (240.0, 100.0),
    Command.PINK: (320.0, 100.0),
    Command.WHITE: (0.0, 0.0),
}

TRANSITION_COMMANDS: tuple[Command, ...] = (
    Command.NORMAL,
    Command.FADE,
    Command.MATRIX,
    Command.SLIDE,
)


def encode(command: Command) -> bytes:
    """Return the bytes written to the UART characteristic."""
    return f"{command.value}\n".encode("ascii")


def parse_command(text: str) -> Command:
    """Parse a command name (any case) or its numeric code."""
    cleaned = text.strip()
    if cleaned.isdigit():
        return Command(int(cleaned))
    try:
        return Command[cleaned.upper()]
    except KeyError as err:
        raise ValueError(f"Unknown command: {text}") from err


def _hue_distance(a: float, b: float) -> float:
    diff = abs(a - b) % 360.0
    return min(diff, 360.0 - diff)


def nearest_color(hue: float, saturation: float) -> Command:
    """Map a hue/saturation pair to the closest clock color."""
    if saturation < WHITE_SATURATION_LIMIT:
        return Command.WHITE
    saturated = {cmd: hs for cmd, hs in COLOR_HS.items() if cmd is not Command.WHITE}
    return min(saturated, key=lambda cmd: _hue_distance(hue, saturated[cmd][0]))


def brightness_to_level(brightness: int, steps: int) -> int:
    """Map HA brightness (0-255) to a visible clock level (2..steps).

    Level 1 is the darkest position, where the letters are off. A light that
    is on must stay readable, so HA brightness never maps to it. Needs steps >= 3.
    """
    visible = steps - 2
    return max(2, min(steps, 2 + round((brightness - 1) * visible / 254)))


def level_to_brightness(level: int, steps: int) -> int:
    """Map a clock level (1..steps) to HA brightness (1-255)."""
    if level <= 2:
        return 1
    return 1 + round((level - 2) * 254 / (steps - 2))


def is_clock_name(name: str) -> bool:
    """Return True if an advertised name looks like a CLT Bluetooth module."""
    return NAME_PATTERN.match(name) is not None
```

**Step 4: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_protocol.py -q`
Expected: alle Tests PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/protocol.py tests/test_protocol.py
git commit -m "Add CLT wire protocol with command table and color mapping"
```

---

### Task 3: Testskript `tools/clt_probe.py`

Ein eigenständiges Werkzeug für Windows mit eingebetteten Abhängigkeiten (PEP 723). Es nutzt dieselbe
Befehlstabelle wie die Integration.

**Files:**
- Create: `tools/clt_probe.py`

**Step 1: Skript schreiben**

```python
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
import time
from pathlib import Path
from types import ModuleType

from bleak import BleakClient, BleakScanner
from bleak.backends.characteristic import BleakGATTCharacteristic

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


async def _connect(address: str) -> BleakClient:
    log(f"Looking for {address} ...")
    device = await BleakScanner.find_device_by_address(address, timeout=15.0)
    if device is None:
        raise SystemExit(f"Device {address} not found")
    client = BleakClient(device, disconnected_callback=lambda _c: log("DISCONNECTED"))
    await client.connect()
    log(f"Connected to {device.name} ({address})")
    try:
        await client.start_notify(P.CHAR_UUID, on_notify)
        log("Notifications enabled")
    except Exception as err:  # noqa: BLE001 - probe tool, report and go on
        log(f"Notifications not available: {err}")
    return client


async def _write(client: BleakClient, command: object, repeat: int, delay_ms: int) -> None:
    for index in range(repeat):
        await client.write_gatt_char(P.CHAR_UUID, P.encode(command), response=False)
        log(f"SENT {command.name} ({index + 1}/{repeat})")
        await asyncio.sleep(delay_ms / 1000)


async def cmd_services(args: argparse.Namespace) -> None:
    client = await _connect(args.address)
    try:
        for service in client.services:
            print(f"Service {service.uuid}  {service.description}")
            for char in service.characteristics:
                print(f"  Char {char.uuid}  props={char.properties}  handle={char.handle}")
    finally:
        await client.disconnect()


async def cmd_send(args: argparse.Namespace) -> None:
    commands = [P.parse_command(text) for text in args.commands]
    client = await _connect(args.address)
    try:
        for command in commands:
            await _write(client, command, args.repeat, args.delay)
        if args.listen:
            log(f"Listening {args.listen}s for notifications ...")
            await asyncio.sleep(args.listen)
    finally:
        await client.disconnect()


async def cmd_listen(args: argparse.Namespace) -> None:
    client = await _connect(args.address)
    try:
        log(f"Listening {args.seconds}s. Use the IR remote now to see if the clock reports anything.")
        await asyncio.sleep(args.seconds)
    finally:
        await client.disconnect()


REPL_HELP = """Commands:
  <name>[*N]     send a command, optionally N times, e.g. power, darker*12
  delay <ms>     set pause between repeated commands (current: {delay} ms)
  list           show all command names
  quit           disconnect and exit"""


async def cmd_repl(args: argparse.Namespace) -> None:
    delay = args.delay
    client = await _connect(args.address)
    print(REPL_HELP.format(delay=delay))
    try:
        while True:
            line = (await asyncio.to_thread(input, "> ")).strip()
            if not line:
                continue
            if line in ("quit", "exit"):
                break
            if line == "list":
                print(", ".join(c.name.lower() for c in P.Command))
                continue
            if line.startswith("delay "):
                delay = int(line.split()[1])
                print(f"delay = {delay} ms")
                continue
            name, _, count = line.partition("*")
            try:
                command = P.parse_command(name)
            except ValueError as err:
                print(err)
                continue
            if not client.is_connected:
                log("Reconnecting ...")
                await client.connect()
            await _write(client, command, int(count or 1), delay)
    finally:
        await client.disconnect()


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
    send.add_argument("--repeat", type=int, default=1)
    send.add_argument("--delay", type=int, default=300, help="pause after each command in ms")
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
    asyncio.run(args.func(args))


if __name__ == "__main__":
    main()
```

**Step 2: Startfähigkeit ohne Uhr prüfen (Windows, Projektverzeichnis)**

Run: `uv run tools/clt_probe.py --help`
Expected: Hilfetext mit den Unterbefehlen `scan, services, send, listen, repl`

Run: `uv run tools/clt_probe.py scan --timeout 5 --all`
Expected: Liste der BLE-Geräte in der Nähe (oder leer), kein Traceback.

**Step 3: Commit**

```bash
git add tools/clt_probe.py
git commit -m "Add BLE probe tool for CLT clocks"
```

---

### Task 4: Hardwaretest-Protokoll

**Files:**
- Create: `docs/hardware-test.md`

**Step 1: Dokument anlegen**

````markdown
# Hardwaretest CLT-Wortuhr

Werkzeug: `uv run tools/clt_probe.py` unter Windows, im Projektverzeichnis.
`<MAC>` durch die Adresse aus T1 ersetzen. Die Uhr steht in Sichtweite.
Die IR-Fernbedienung bereitlegen.

## T1 Scan
`uv run tools/clt_probe.py scan`
- Name: ________  MAC: ________  RSSI: ____
- service_uuids im Advertisement (enthält `0000ffe0-…`?): ________

## T2 GATT-Dienste
`uv run tools/clt_probe.py services <MAC>`
- Eigenschaften von `0000ffe1-…` (erwartet: `write-without-response`, `notify`): ________

## T3 Grundfunktion
`uv run tools/clt_probe.py send <MAC> power --delay 2000` zweimal ausführen.
- Uhr geht aus und wieder an? ________

## T4 Rückmeldungen
`uv run tools/clt_probe.py listen <MAC> --seconds 120`, währenddessen Tasten auf der IR-Fernbedienung drücken.
Danach `send <MAC> red green --listen 10`.
- Kommen NOTIFY-Zeilen? Inhalt: ________

## T5 Helligkeitsstufen
`uv run tools/clt_probe.py repl <MAC>`, dann:
1. `darker*30` → Uhr steht sicher am Minimum
2. `brighter` einzeln senden und mitzählen, bis sich nichts mehr ändert
- Anzahl sichtbarer Stufen (inkl. Minimum): ________
- Verhalten beim weiteren `darker` am Minimum (bleibt / springt): ________
- Verhalten beim weiteren `brighter` am Maximum (bleibt / springt): ________

## T6 Farbe bei ausgeschalteter Uhr
`repl`: `power` (Uhr aus), dann `red`.
- Geht die Uhr dabei an? ________

## T7 Minimale Befehlspause
`repl`: `darker*30`, `delay <d>`, `brighter*3`. Zählen, ob genau 3 Stufen heller.
Für d = 300, 150, 100, 50, 20 wiederholen.
- Kleinste Pause ohne verlorene Befehle: ____ ms → Default = doppelter Wert, mind. 100 ms

## T8 Bedeutung von Region, Mode, Time, Seconds
Jede Taste einmal per `repl` senden und beobachten.
- region: ________
- mode: ________
- time: ________
- seconds: ________

## T9 Dauerverbindung
`uv run tools/clt_probe.py listen <MAC> --seconds 900`
- Trennt das Modul von sich aus? Nach wie vielen Sekunden? ________
- Funktioniert die IR-Fernbedienung, solange BLE verbunden ist? ________

## T10 Zustand nach Stromausfall
Uhr kurz vom Strom trennen.
- Zustand danach (an/aus, Farbe, Helligkeit, LDR, Sekunden): ________

## Ergebnis → Defaults

| Konstante | Datei | Wert vorher | Wert nachher |
|---|---|---|---|
| `DEFAULT_BRIGHTNESS_STEPS` | `const.py` | 10 | |
| `DEFAULT_COMMAND_DELAY_MS` | `const.py` | 150 | |
| Farbe schaltet ein | `state.py` `plan_color` | nein | |
| Notifications auswerten | Design | nein | |
````

**Step 2: Commit**

```bash
git add docs/hardware-test.md
git commit -m "Add hardware test protocol for CLT clocks"
```

---

### Task 5: CHECKPOINT Hardwaretest (erledigt)

Durchgeführt am 2026-12-15 an `BT22191`. Die Ergebnisse stehen in `docs/hardware-test.md`, eine
Zusammenfassung im Design unter „Ergebnisse Hardwaretest“. Die Defaults bleiben: 10 Helligkeitsstufen,
150 ms Befehlspause.

Folgende Punkte dieses Plans wurden deshalb angepasst:
- Task 2: Helligkeit aus HA landet immer auf Stufe 2..steps, denn die unterste Stufe schaltet die
  Buchstaben aus. Neu ist das Tupel `REGIONS` mit den 11 Einträgen der Region-Taste.
- Task 6: `seconds` ist kein Zustand mehr. Bei ausgeschalteter Uhr ändert nur `POWER` etwas,
  heller/dunkler nur bei LDR = manuell. Ein einzelner Druck auf LDR oder REGION zeigt nur an.
  Neu sind `region`, `plan_ldr` (2 × LDR) und `plan_region`.
- Task 9: `CONF_INITIAL_SECONDS` entfällt, `CONF_INITIAL_REGION` kommt dazu. Befehlspause höchstens
  1000 ms, damit LDR- und REGION-Folgen im Fenster von ~1,5 s bleiben.
- Task 11–14: Helligkeit setzen schaltet LDR vorher auf manuell. LDR ist ein Schalter mit
  Doppeldruck, die Region eine Auswahlliste, `seconds` eine Taste.
- Task 15–16, 18–21: Region statt Sekunden in Service, Config Flow und Karten.
- Task 25: Abnahmeliste erweitert.

---

# Phase 1: Zustandslogik und BLE-Client

### Task 6: Zustandsmodell `state.py`

Reine Funktionen. Sie legen fest, welche Befehle einen Zielzustand erreichen und wie ein gesendeter Befehl
den angenommenen Zustand verändert.

**Files:**
- Create: `custom_components/clt_wortuhr/state.py`
- Test: `tests/test_state.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for the assumed state model."""

import json

import pytest

from custom_components.clt_wortuhr.protocol import Command
from custom_components.clt_wortuhr.state import (
    ClockState,
    apply,
    plan_ldr,
    plan_level,
    plan_region,
    plan_toggle,
)


def test_plan_toggle_only_sends_on_change() -> None:
    assert plan_toggle(current=True, target=True, command=Command.POWER) == []
    assert plan_toggle(current=False, target=True, command=Command.POWER) == [Command.POWER]


def test_plan_level_goes_to_minimum_first() -> None:
    assert plan_level(level=3, steps=10) == [Command.DARKER] * 12 + [Command.BRIGHTER] * 2


def test_plan_level_minimum() -> None:
    assert plan_level(level=1, steps=4) == [Command.DARKER] * 6


def test_plan_ldr_presses_twice_on_change() -> None:
    # The first press only shows the current setting, the second one switches.
    assert plan_ldr(current=False, target=False) == []
    assert plan_ldr(current=True, target=True) == []
    assert plan_ldr(current=True, target=False) == [Command.LDR, Command.LDR]
    assert plan_ldr(current=False, target=True) == [Command.LDR, Command.LDR]


@pytest.mark.parametrize(
    ("current", "target", "presses"),
    [("DE", "DE_SW", 2), ("ES", "DE", 2), ("DE", "ES", 11), ("DE", "FR", 8)],
)
def test_plan_region_counts_presses(current: str, target: str, presses: int) -> None:
    # One press to show the current region, then one per step forward.
    assert plan_region(current=current, target=target) == [Command.REGION] * presses


def test_plan_region_same_region_sends_nothing() -> None:
    assert plan_region(current="CH_X", target="CH_X") == []


def test_apply_power_toggles() -> None:
    state = apply(ClockState(power=True), Command.POWER, steps=10)
    assert state.power is False
    assert apply(state, Command.POWER, steps=10).power is True


def test_apply_ignores_everything_but_power_while_off() -> None:
    state = ClockState(power=False, color=Command.DARK_BLUE, level=5)
    assert apply(state, Command.RED, steps=10) == state
    assert apply(state, Command.FADE, steps=10) == state
    assert apply(state, Command.DARKER, steps=10) == state


def test_apply_ignores_show_only_keys() -> None:
    # LDR and REGION only show the setting when pressed once, SECONDS only shows the seconds.
    state = ClockState(ldr=True, region="CH")
    for command in (Command.LDR, Command.REGION, Command.SECONDS, Command.MODE, Command.TIME):
        assert apply(state, command, steps=10) == state


def test_apply_color_and_transition() -> None:
    state = apply(ClockState(), Command.RAINBOW, steps=10)
    state = apply(state, Command.MATRIX, steps=10)
    assert state.color is Command.RAINBOW
    assert state.transition is Command.MATRIX


def test_apply_brightness_is_clamped() -> None:
    state = ClockState(level=10)
    assert apply(state, Command.BRIGHTER, steps=10).level == 10
    assert apply(ClockState(level=1), Command.DARKER, steps=10).level == 1
    assert apply(ClockState(level=5), Command.DARKER, steps=10).level == 4


def test_apply_brightness_unknown_stays_unknown() -> None:
    assert apply(ClockState(level=None), Command.BRIGHTER, steps=10).level is None


def test_apply_brightness_ignored_with_automatic_ldr() -> None:
    state = ClockState(level=5, ldr=True)
    assert apply(state, Command.BRIGHTER, steps=10) == state
    assert apply(state, Command.DARKER, steps=10) == state


def test_apply_ignores_time_keys() -> None:
    state = ClockState()
    assert apply(state, Command.HOUR_PLUS, steps=10) == state


def test_round_trip_dict() -> None:
    state = ClockState(
        power=False, color=Command.PINK, level=3, transition=Command.FADE, ldr=True, region="CH_X"
    )
    assert ClockState.from_dict(state.to_dict()) == state


def test_region_is_stored_as_string() -> None:
    assert ClockState(region="NL").to_dict()["region"] == "NL"


def test_from_dict_ignores_garbage() -> None:
    state = ClockState.from_dict(
        {"color": "NOPE", "transition": None, "level": "x", "region": "XX", "seconds": True}
    )
    assert state == ClockState()


def test_from_dict_missing_region_is_de() -> None:
    assert ClockState.from_dict({"power": True}).region == "DE"


def test_apply_brighter_one_step() -> None:
    assert apply(ClockState(level=5), Command.BRIGHTER, steps=10).level == 6


def test_apply_clamps_level_above_steps() -> None:
    # A stored level can exceed steps after the steps option was lowered.
    assert apply(ClockState(level=15), Command.DARKER, steps=10).level == 9
    assert apply(ClockState(level=15), Command.BRIGHTER, steps=10).level == 10


def test_apply_color_works_again_after_power_on() -> None:
    state = apply(ClockState(power=False), Command.POWER, steps=10)
    assert apply(state, Command.RED, steps=10).color is Command.RED


@pytest.mark.parametrize("level", [True, False, 0, -3, 2.5, "4"])
def test_from_dict_rejects_invalid_level(level: object) -> None:
    assert ClockState.from_dict({"level": level}).level is None


def test_from_dict_rejects_non_bool_toggles() -> None:
    state = ClockState.from_dict({"power": "false", "ldr": "true"})
    assert (state.power, state.ldr) == (ClockState().power, ClockState().ldr)


@pytest.mark.parametrize("data", [None, [], "x"])
def test_from_dict_non_mapping_gives_defaults(data: object) -> None:
    assert ClockState.from_dict(data) == ClockState()


def test_to_dict_is_json_serializable() -> None:
    state = ClockState(color=Command.RAINBOW, level=4, region="CH")
    assert ClockState.from_dict(json.loads(json.dumps(state.to_dict()))) == state


@pytest.mark.parametrize("level", [0, 11])
def test_plan_level_rejects_out_of_range(level: int) -> None:
    with pytest.raises(ValueError):
        plan_level(level=level, steps=10)


def test_plan_region_unknown_raises() -> None:
    with pytest.raises(ValueError):
        plan_region(current="DE", target="XX")
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_state.py -q`
Expected: FAIL mit `ModuleNotFoundError ... state`

**Step 3: Implementierung**

```python
"""Assumed state of a CLT clock.

The clock never reports its state. Home Assistant keeps what it believes the
clock shows and updates it after every command that was sent successfully.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Any

from .protocol import COLOR_HS, REGIONS, TRANSITION_COMMANDS, Command

COLOR_COMMANDS: frozenset[Command] = frozenset({*COLOR_HS, Command.RAINBOW})
DEFAULT_REGION = REGIONS[0]


@dataclass(frozen=True)
class ClockState:
    """What Home Assistant assumes the clock currently shows.

    ldr is True when the light sensor controls the brightness (clock shows "A")
    and False for manual brightness ("M"). region is one of REGIONS.
    """

    power: bool = True
    color: Command = Command.WHITE
    level: int | None = None
    transition: Command = Command.NORMAL
    ldr: bool = False
    region: str = DEFAULT_REGION

    def to_dict(self) -> dict[str, Any]:
        """Serialize for storage."""
        data = asdict(self)
        data["color"] = self.color.name
        data["transition"] = self.transition.name
        return data

    @classmethod
    def from_dict(cls, data: Any) -> ClockState:
        """Restore from storage, falling back to defaults for invalid values."""
        default = cls()
        if not isinstance(data, Mapping):
            return default
        power = data.get("power")
        ldr = data.get("ldr")
        color = Command.__members__.get(str(data.get("color")), default.color)
        transition = Command.__members__.get(str(data.get("transition")), default.transition)
        level = data.get("level")
        region = data.get("region")
        # Older versions stored a "seconds" toggle. It is ignored.
        return cls(
            power=power if isinstance(power, bool) else default.power,
            color=color if color in COLOR_COMMANDS else default.color,
            # bool is a subclass of int and must not pass as a level.
            level=level if type(level) is int and level > 0 else None,
            transition=transition if transition in TRANSITION_COMMANDS else default.transition,
            ldr=ldr if isinstance(ldr, bool) else default.ldr,
            region=region if region in REGIONS else default.region,
        )


def plan_toggle(*, current: bool, target: bool, command: Command) -> list[Command]:
    """Commands to bring a toggle from current to target."""
    return [] if current == target else [command]


def plan_ldr(*, current: bool, target: bool) -> list[Command]:
    """Commands to switch the light sensor between automatic and manual.

    The first LDR press only shows the current setting, the second one
    within about 1.5 s switches it.
    """
    return [] if current == target else [Command.LDR, Command.LDR]


def plan_region(*, current: str, target: str) -> list[Command]:
    """Commands to move the REGION setting from current to target.

    The first press only shows the current region, each further press within
    about 1.5 s moves one entry forward. The list wraps around. Raises
    ValueError for a name that is not in REGIONS.
    """
    if current == target:
        return []
    forward = (REGIONS.index(target) - REGIONS.index(current)) % len(REGIONS)
    return [Command.REGION] * (1 + forward)


def plan_level(*, level: int, steps: int) -> list[Command]:
    """Commands to set an absolute brightness level.

    The clock only knows brighter/darker. Going down more often than there are
    levels puts it at the minimum regardless of where it was.
    """
    if not 1 <= level <= steps:
        raise ValueError(f"level {level} outside 1..{steps}")
    return [Command.DARKER] * (steps + 2) + [Command.BRIGHTER] * (level - 1)


def apply(state: ClockState, command: Command, *, steps: int) -> ClockState:
    """Return the state after the clock executed a single command.

    While the clock is off it ignores every key but POWER. BRIGHTER and DARKER
    only work with manual brightness. A single LDR or REGION press only shows
    the setting, SECONDS only shows the seconds for a moment, MODE and TIME
    open and close a menu: none of them changes the assumed state.
    """
    if command is Command.POWER:
        return replace(state, power=not state.power)
    if not state.power:
        return state
    if command in COLOR_COMMANDS:
        return replace(state, color=command)
    if command in TRANSITION_COMMANDS:
        return replace(state, transition=command)
    if state.ldr or state.level is None:
        return state
    # A stored level can exceed steps after the steps option was lowered.
    current = min(state.level, steps)
    if command is Command.BRIGHTER:
        return replace(state, level=min(steps, current + 1))
    if command is Command.DARKER:
        return replace(state, level=max(1, current - 1))
    return state
```

**Step 4: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_state.py -q`
Expected: alle PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/state.py tests/test_state.py
git commit -m "Add assumed state model and command planning"
```

---

### Task 7: BLE-Client – Senden, Queue, Retry

**Files:**
- Create: `custom_components/clt_wortuhr/client.py`
- Test: `tests/test_client.py`

**Step 1: Failing Tests schreiben**

```python
"""Tests for the BLE client, using a fake Bleak client."""

from __future__ import annotations

import asyncio

import pytest
from bleak.exc import BleakError

from custom_components.clt_wortuhr.client import SEQUENCE_SETTLE, CltClient, CltConnectionError
from custom_components.clt_wortuhr.protocol import Command, encode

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
```

**Step 2: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_client.py -q`
Expected: FAIL mit `ModuleNotFoundError ... client`

**Step 3: Implementierung**

```python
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
from bleak.backends.device import BLEDevice
from bleak_retry_connector import (
    BLEAK_RETRY_EXCEPTIONS,
    BleakClientWithServiceCache,
    establish_connection,
)

from .protocol import CHAR_UUID, Command, encode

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
                await client.write_gatt_char(CHAR_UUID, encode(command), response=False)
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
```

Hinweise zum Verhalten:

- `test_listeners_see_connection_changes`: `stop()` ruft `_drop_connection()`, das `False` meldet. Der
  Idle-Timer ist bei `idle_timeout=30` noch nicht abgelaufen, `stop()` räumt ihn ab.
- Jobs mit gleichem `key` verdrängen sich; Jobs ohne `key` werden nie verdrängt oder abgeschnitten.
- `sequence=True` (LDR/REGION-Doppeldruck) wird nach einem Fehler bei Index > 0 nicht fortgesetzt:
  `CltConnectionError.sent` nennt die geschriebenen Befehle, der Coordinator korrigiert damit den
  angenommenen Zustand. Danach wartet der Worker `SEQUENCE_SETTLE` (2 s), damit zwei Sequenzen nicht
  zu einer verschmelzen (die Uhr wertet nur Tastendrücke innerhalb von ca. 1,5 s als zusammengehörig).
- `sent` zählt pro Job jeden erfolgreich geschriebenen Befehl und bleibt auch bei Abbruch (`stop()`) oder
  unerwartetem Fehler erhalten. Ein Disconnect (Idle-Timeout) läuft unter `_conn_lock`: ein neuer Job
  verbindet erst, wenn die alte Verbindung geschlossen ist, und `stop()` wartet darauf.
- `sleep` ist injizierbar, damit Tests Verzögerungen aufzeichnen statt zu warten. Die Uhr sendet nie
  Notifications, deshalb gibt es kein `start_notify`.

**Step 4: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_client.py -q`
Expected: alle PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/client.py tests/test_client.py
git commit -m "Add BLE client with send queue, retry and supersede"
```

---

### Task 8: BLE-Client – Dauerverbindung und Reconnect

**Files:**
- Modify: `tests/test_client.py` (Tests anhängen)

**Step 1: Tests ergänzen**

```python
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
```

**Step 2: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/test_client.py -q`
Expected: alle PASS. Schlägt einer fehl, liegt der Fehler in `client.py` (Reconnect-Logik), nicht im Test:
mit `superpowers:systematic-debugging` vorgehen.

**Step 3: Commit**

```bash
git add tests/test_client.py custom_components/clt_wortuhr/client.py
git commit -m "Cover reconnect and advertisement poke in client tests"
```

---

# Phase 2: Home-Assistant-Integration

### Task 9: Manifest, Konstanten, Übersetzungen

**Files:**
- Create: `custom_components/clt_wortuhr/manifest.json`
- Create: `custom_components/clt_wortuhr/const.py`
- Create: `custom_components/clt_wortuhr/translations/en.json`
- Create: `custom_components/clt_wortuhr/translations/de.json`

**Step 1: `manifest.json`**

```json
{
  "domain": "clt_wortuhr",
  "name": "CLT Wortuhr",
  "after_dependencies": ["frontend", "http"],
  "bluetooth": [
    { "local_name": "BT0*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT1*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT2*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT3*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT4*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT5*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT6*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT7*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT8*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true },
    { "local_name": "BT9*", "service_uuid": "0000ffe0-0000-1000-8000-00805f9b34fb", "connectable": true }
  ],
  "codeowners": ["@Basti-Fantasti"],
  "config_flow": true,
  "dependencies": ["bluetooth_adapters"],
  "documentation": "https://github.com/Basti-Fantasti/ha-wortuhr",
  "integration_type": "device",
  "iot_class": "assumed_state",
  "issue_tracker": "https://github.com/Basti-Fantasti/ha-wortuhr/issues",
  "requirements": [],
  "version": "0.1.0"
}
```

`bleak` und `bleak-retry-connector` liefert Home Assistant selbst mit, deshalb bleibt `requirements` leer.

**Step 2: `const.py`** (Werte aus dem Hardwaretest übernehmen)

```python
"""Constants for the CLT word clock integration."""

from typing import Final

DOMAIN: Final = "clt_wortuhr"
MANUFACTURER: Final = "leuchtbildshop.de"
MODEL: Final = "CLT Wortuhr"

CONF_BRIGHTNESS_STEPS: Final = "brightness_steps"
CONF_COMMAND_DELAY_MS: Final = "command_delay_ms"
CONF_KEEP_CONNECTED: Final = "keep_connected"
CONF_INITIAL_POWER: Final = "initial_power"
CONF_INITIAL_LDR: Final = "initial_ldr"
CONF_INITIAL_REGION: Final = "initial_region"

DEFAULT_BRIGHTNESS_STEPS: Final = 10
DEFAULT_COMMAND_DELAY_MS: Final = 150
DEFAULT_KEEP_CONNECTED: Final = True
DEFAULT_INITIAL_REGION: Final = "DE"

# Level 1 switches the letters off, HA brightness maps to 2..steps.
MIN_BRIGHTNESS_STEPS: Final = 3
MAX_BRIGHTNESS_STEPS: Final = 64
# The hardware test lost commands below about 60 ms, hence the minimum. LDR and REGION need
# several presses, each within about 1.5 s of the previous one, so the pause
# must stay well below that window.
MIN_COMMAND_DELAY_MS: Final = 60
MAX_COMMAND_DELAY_MS: Final = 1000

IDENTIFY_TOGGLES: Final = 4
IDENTIFY_DELAY: Final = 1.0

EFFECT_RAINBOW: Final = "rainbow"

FRONTEND_FILE: Final = "clt-wortuhr-cards.js"
FRONTEND_URL: Final = f"/{DOMAIN}/{FRONTEND_FILE}"

SERVICE_SET_ASSUMED_STATE: Final = "set_assumed_state"
```

**Step 3: `translations/en.json`**

```json
{
  "config": {
    "flow_title": "{name}",
    "step": {
      "user": {
        "title": "Select clock",
        "data": { "address": "Clock" }
      },
      "bluetooth_confirm": {
        "title": "CLT word clock found",
        "description": "Found: {name}\nAddress: {address}\nSignal: {rssi} dBm",
        "menu_options": {
          "identify": "Identify (clock switches off and on twice)",
          "initial_state": "Continue"
        }
      },
      "identify": {
        "title": "Identify",
        "description": "The clock should have switched off and on twice. Submit to return."
      },
      "initial_state": {
        "title": "Current state",
        "description": "The clock cannot report its state. Tell Home Assistant what it shows right now.",
        "data": {
          "initial_power": "Clock is on",
          "initial_ldr": "Light sensor is active (brightness automatic)",
          "initial_region": "Region"
        },
        "data_description": {
          "initial_ldr": "Press LDR on the remote to check. The clock shows A = automatic (light sensor on) or M = manual (light sensor off).",
          "initial_region": "Language setting of the clock. Press the REGION key on the remote once to see it."
        }
      }
    },
    "error": { "cannot_connect": "Could not connect to the clock." },
    "abort": {
      "already_configured": "This clock is already set up.",
      "no_devices_found": "No CLT clock found. Check that it is powered and within Bluetooth range, then try again."
    }
  },
  "options": {
    "step": {
      "init": {
        "data": {
          "brightness_steps": "Brightness steps",
          "command_delay_ms": "Pause between commands (ms)",
          "keep_connected": "Keep connection open"
        },
        "data_description": {
          "brightness_steps": "Number of brightness levels of the clock, including the lowest, which switches the letters off.",
          "command_delay_ms": "Commands got lost below about 60 ms. At most 1000 ms, because light sensor and region changes need several key presses in quick succession.",
          "keep_connected": "Off: connect only when sending, disconnect after 30 seconds."
        }
      }
    }
  },
  "entity": {
    "light": {
      "clock": {
        "state_attributes": { "effect": { "state": { "rainbow": "Rainbow", "off": "Off" } } }
      }
    },
    "select": {
      "color": {
        "name": "Color",
        "state": {
          "red": "Red", "yellow": "Yellow", "green": "Green", "light_blue": "Light blue", "dark_blue": "Dark blue",
          "pink": "Pink", "white": "White", "rainbow": "Rainbow"
        }
      },
      "transition": {
        "name": "Transition",
        "state": { "normal": "Normal", "fade": "Fade", "matrix": "Matrix", "slide": "Slide" }
      },
      "region": {
        "name": "Region",
        "state": {
          "de": "DE", "de_sw": "DE SW", "de_ba": "DE BA", "de_sa": "DE SA", "ch": "CH", "ch_x": "CH X",
          "en": "EN", "fr": "FR", "it": "IT", "nl": "NL", "es": "ES"
        }
      }
    },
    "switch": {
      "ldr": { "name": "Light sensor (automatic brightness)" }
    },
    "button": {
      "time": { "name": "Time" },
      "mode": { "name": "Mode" },
      "seconds": { "name": "Show seconds" },
      "hour_plus": { "name": "Hour up" },
      "hour_minus": { "name": "Hour down" },
      "minute_plus": { "name": "Minute up" },
      "minute_minus": { "name": "Minute down" },
      "brighter": { "name": "Brighter" },
      "darker": { "name": "Darker" },
      "raw_power": { "name": "Raw power toggle" },
      "raw_red": { "name": "Raw red" },
      "raw_green": { "name": "Raw green" },
      "raw_dark_blue": { "name": "Raw dark blue" },
      "raw_pink": { "name": "Raw pink" },
      "raw_white": { "name": "Raw white" },
      "raw_light_blue": { "name": "Raw light blue" },
      "raw_yellow": { "name": "Raw yellow" },
      "raw_rainbow": { "name": "Raw rainbow" },
      "raw_normal": { "name": "Raw normal" },
      "raw_fade": { "name": "Raw fade" },
      "raw_matrix": { "name": "Raw matrix" },
      "raw_slide": { "name": "Raw slide" },
      "raw_ldr": { "name": "Raw light sensor key" },
      "raw_region": { "name": "Raw region key" }
    }
  },
  "exceptions": {
    "clock_off": { "message": "{name} is off. Switch it on first." },
    "device_busy": { "message": "{name} is busy sending commands. Try again." },
    "device_not_loaded": { "message": "{name} is not loaded." },
    "invalid_level": { "message": "Brightness level {level} is outside 1..{steps} of {name}." },
    "send_failed": { "message": "Could not send to {name}: {error}" },
    "unknown_device": { "message": "Device {device_id} is not a set-up CLT clock." },
    "unknown_effect": { "message": "Unknown effect: {effect}" }
  },
  "selector": {
    "color": {
      "options": {
        "red": "Red", "green": "Green", "dark_blue": "Dark blue", "pink": "Pink",
        "white": "White", "light_blue": "Light blue", "yellow": "Yellow", "rainbow": "Rainbow"
      }
    },
    "transition": {
      "options": { "normal": "Normal", "fade": "Fade", "matrix": "Matrix", "slide": "Slide" }
    },
    "region": {
      "options": {
        "de": "DE", "de_sw": "DE SW", "de_ba": "DE BA", "de_sa": "DE SA", "ch": "CH", "ch_x": "CH X",
        "en": "EN", "fr": "FR", "it": "IT", "nl": "NL", "es": "ES"
      }
    }
  },
  "services": {
    "set_assumed_state": {
      "name": "Set assumed state",
      "description": "Correct what Home Assistant believes the clock shows. The given values are taken as they are. Sends nothing to the clock.",
      "fields": {
        "device_id": { "name": "Clock", "description": "The clock to correct." },
        "power": { "name": "On", "description": "Clock is on." },
        "color": { "name": "Color", "description": "Current color." },
        "brightness_level": { "name": "Brightness level", "description": "Current level, 1 is the lowest." },
        "transition": { "name": "Transition", "description": "Current transition." },
        "ldr": { "name": "Light sensor", "description": "Light sensor controls the brightness (automatic)." },
        "region": { "name": "Region", "description": "Current region (language setting)." }
      }
    }
  }
}
```

**Step 4: `translations/de.json`**

```json
{
  "config": {
    "flow_title": "{name}",
    "step": {
      "user": {
        "title": "Uhr auswählen",
        "data": { "address": "Uhr" }
      },
      "bluetooth_confirm": {
        "title": "CLT-Wortuhr gefunden",
        "description": "Gefunden: {name}\nAdresse: {address}\nSignal: {rssi} dBm",
        "menu_options": {
          "identify": "Identifizieren (Uhr schaltet zweimal aus und ein)",
          "initial_state": "Weiter"
        }
      },
      "identify": {
        "title": "Identifizieren",
        "description": "Die Uhr sollte zweimal aus- und wieder eingeschaltet haben. Absenden, um zurückzukehren."
      },
      "initial_state": {
        "title": "Aktueller Zustand",
        "description": "Die Uhr kann ihren Zustand nicht melden. Gib an, was sie gerade zeigt.",
        "data": {
          "initial_power": "Uhr ist an",
          "initial_ldr": "Lichtsensor ist aktiv (Helligkeit automatisch)",
          "initial_region": "Region"
        },
        "data_description": {
          "initial_ldr": "Zum Nachsehen die LDR-Taste auf der Fernbedienung drücken. Die Uhr zeigt A = Automatik (Lichtsensor an) oder M = Manuell (Lichtsensor aus).",
          "initial_region": "Spracheinstellung der Uhr. Ein Druck auf REGION an der Fernbedienung zeigt sie an."
        }
      }
    },
    "error": { "cannot_connect": "Keine Verbindung zur Uhr." },
    "abort": {
      "already_configured": "Diese Uhr ist bereits eingerichtet.",
      "no_devices_found": "Keine CLT-Uhr gefunden. Ist sie eingeschaltet und in Bluetooth-Reichweite? Dann erneut versuchen."
    }
  },
  "options": {
    "step": {
      "init": {
        "data": {
          "brightness_steps": "Helligkeitsstufen",
          "command_delay_ms": "Pause zwischen Befehlen (ms)",
          "keep_connected": "Verbindung halten"
        },
        "data_description": {
          "brightness_steps": "Anzahl der Helligkeitsstufen der Uhr, mitgezählt die niedrigste, bei der die Buchstaben aus sind.",
          "command_delay_ms": "Unter etwa 60 ms gingen Befehle verloren. Höchstens 1000 ms, weil Lichtsensor und Region mehrere schnelle Tastendrücke brauchen.",
          "keep_connected": "Aus: nur zum Senden verbinden, nach 30 Sekunden trennen."
        }
      }
    }
  },
  "entity": {
    "light": {
      "clock": {
        "state_attributes": { "effect": { "state": { "rainbow": "Regenbogen", "off": "Aus" } } }
      }
    },
    "select": {
      "color": {
        "name": "Farbe",
        "state": {
          "red": "Rot", "yellow": "Gelb", "green": "Grün", "light_blue": "Hellblau", "dark_blue": "Dunkelblau",
          "pink": "Pink", "white": "Weiß", "rainbow": "Regenbogen"
        }
      },
      "transition": {
        "name": "Übergang",
        "state": { "normal": "Normal", "fade": "Fade", "matrix": "Matrix", "slide": "Slide" }
      },
      "region": {
        "name": "Region",
        "state": {
          "de": "DE", "de_sw": "DE SW", "de_ba": "DE BA", "de_sa": "DE SA", "ch": "CH", "ch_x": "CH X",
          "en": "EN", "fr": "FR", "it": "IT", "nl": "NL", "es": "ES"
        }
      }
    },
    "switch": {
      "ldr": { "name": "Lichtsensor (automatische Helligkeit)" }
    },
    "button": {
      "time": { "name": "Zeit" },
      "mode": { "name": "Mode" },
      "seconds": { "name": "Sekunden anzeigen" },
      "hour_plus": { "name": "Stunde vor" },
      "hour_minus": { "name": "Stunde zurück" },
      "minute_plus": { "name": "Minute vor" },
      "minute_minus": { "name": "Minute zurück" },
      "brighter": { "name": "Heller" },
      "darker": { "name": "Dunkler" },
      "raw_power": { "name": "Roh: Ein/Aus" },
      "raw_red": { "name": "Roh: Rot" },
      "raw_green": { "name": "Roh: Grün" },
      "raw_dark_blue": { "name": "Roh: Dunkelblau" },
      "raw_pink": { "name": "Roh: Pink" },
      "raw_white": { "name": "Roh: Weiß" },
      "raw_light_blue": { "name": "Roh: Hellblau" },
      "raw_yellow": { "name": "Roh: Gelb" },
      "raw_rainbow": { "name": "Roh: Regenbogen" },
      "raw_normal": { "name": "Roh: Normal" },
      "raw_fade": { "name": "Roh: Fade" },
      "raw_matrix": { "name": "Roh: Matrix" },
      "raw_slide": { "name": "Roh: Slide" },
      "raw_ldr": { "name": "Roh: Lichtsensor-Taste" },
      "raw_region": { "name": "Roh: Region-Taste" }
    }
  },
  "exceptions": {
    "clock_off": { "message": "{name} ist ausgeschaltet. Bitte zuerst einschalten." },
    "device_busy": { "message": "{name} sendet gerade Befehle. Bitte erneut versuchen." },
    "device_not_loaded": { "message": "{name} ist nicht geladen." },
    "invalid_level": { "message": "Helligkeitsstufe {level} liegt außerhalb von 1..{steps} für {name}." },
    "send_failed": { "message": "Senden an {name} fehlgeschlagen: {error}" },
    "unknown_device": { "message": "Gerät {device_id} ist keine eingerichtete CLT-Uhr." },
    "unknown_effect": { "message": "Unbekannter Effekt: {effect}" }
  },
  "selector": {
    "color": {
      "options": {
        "red": "Rot", "green": "Grün", "dark_blue": "Dunkelblau", "pink": "Pink",
        "white": "Weiß", "light_blue": "Hellblau", "yellow": "Gelb", "rainbow": "Regenbogen"
      }
    },
    "transition": {
      "options": { "normal": "Normal", "fade": "Fade", "matrix": "Matrix", "slide": "Slide" }
    },
    "region": {
      "options": {
        "de": "DE", "de_sw": "DE SW", "de_ba": "DE BA", "de_sa": "DE SA", "ch": "CH", "ch_x": "CH X",
        "en": "EN", "fr": "FR", "it": "IT", "nl": "NL", "es": "ES"
      }
    }
  },
  "services": {
    "set_assumed_state": {
      "name": "Angenommenen Zustand setzen",
      "description": "Korrigiert, was Home Assistant über die Uhr annimmt. Die angegebenen Werte werden unverändert übernommen. Sendet nichts an die Uhr.",
      "fields": {
        "device_id": { "name": "Uhr", "description": "Die zu korrigierende Uhr." },
        "power": { "name": "An", "description": "Uhr ist an." },
        "color": { "name": "Farbe", "description": "Aktuelle Farbe." },
        "brightness_level": { "name": "Helligkeitsstufe", "description": "Aktuelle Stufe, 1 ist die niedrigste." },
        "transition": { "name": "Übergang", "description": "Aktueller Übergang." },
        "ldr": { "name": "Lichtsensor", "description": "Lichtsensor regelt die Helligkeit (automatisch)." },
        "region": { "name": "Region", "description": "Aktuelle Region (Spracheinstellung)." }
      }
    }
  }
}
```

**Step 5: JSON prüfen**

Run: `wsl -e bash -lc "cd /mnt/d/git_local/ha-wortuhr && for f in custom_components/clt_wortuhr/manifest.json custom_components/clt_wortuhr/translations/*.json; do python3 -m json.tool \$f > /dev/null && echo ok \$f; done"`
Expected: dreimal `ok`

**Step 6: Commit**

```bash
git add custom_components/clt_wortuhr/manifest.json custom_components/clt_wortuhr/const.py custom_components/clt_wortuhr/translations
git commit -m "Add manifest, constants and translations"
```

---

### Task 10: HA-Testfixtures

**Files:**
- Create: `tests/ha/__init__.py` (leer)
- Create: `tests/ha/conftest.py`

**Step 1: Prüfen, welche Bluetooth-Fixtures verfügbar sind**

Run: `.\tools\run-tests.ps1 --fixtures -q 2>&1 | Select-String "bluetooth"`
Expected: `enable_bluetooth` und `mock_bluetooth_adapters` erscheinen. Heißen sie anders, die Namen in
`tests/ha/conftest.py` unten anpassen.

**Step 2: `tests/ha/conftest.py`**

Vorab: Der Bluetooth-Test-Stack braucht `aiousbwatcher` und `pyserial` (nicht in
pytest-homeassistant-custom-component enthalten): `uv add --dev aiousbwatcher pyserial`.

```python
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
        **_: object,
    ) -> None:
        self.device_provider = device_provider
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
```

**Step 3: Commit** (zusammen mit Task 11, da die Fixtures ohne Coordinator nicht laufen)

---

### Task 11: Coordinator und Integrations-Setup

**Files:**
- Create: `custom_components/clt_wortuhr/coordinator.py`
- Create: `custom_components/clt_wortuhr/entity.py`
- Modify: `custom_components/clt_wortuhr/__init__.py`
- Create (Platzhalter): `button.py`, `light.py`, `select.py`, `switch.py`, `config_flow.py`
- Test: `tests/ha/test_init.py`, `tests/ha/test_coordinator.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for setup, unload and state persistence."""

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.clt_wortuhr.const import DOMAIN
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, NAME, FakeClient, wait_until_held


async def test_setup_and_unload(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    assert setup_entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert setup_entry.state is ConfigEntryState.NOT_LOADED


async def test_initial_state_from_entry_data(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.ldr is False
    assert state.region == "DE"


async def test_sent_commands_update_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_send([Command.POWER])
    assert device.state.power is False


async def test_set_ldr_presses_twice(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]
    assert fake_clients[0].calls == [([Command.LDR, Command.LDR], None, True)]
    assert device.state.ldr is True
    await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]


async def test_set_region_counts_presses(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    await device.async_set_region("DE_SW")
    assert fake_clients[0].sent == [Command.REGION, Command.REGION]
    assert fake_clients[0].calls == [([Command.REGION, Command.REGION], None, True)]
    assert device.state.region == "DE_SW"


async def test_failed_ldr_sequence_keeps_state_when_it_did_not_switch(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 1
    with pytest.raises(HomeAssistantError):
        await device.async_set_ldr(True)
    assert fake_clients[0].sent == [Command.LDR]
    assert device.state.ldr is False


async def test_failed_ldr_sequence_toggles_state_when_both_presses_were_sent(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 2
    with pytest.raises(HomeAssistantError):
        await device.async_set_ldr(True)
    assert device.state.ldr is True


async def test_failed_region_sequence_advances_by_the_effective_presses(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].fail_after = 1  # only the press that shows the region
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("CH")
    assert device.state.region == "DE"
    fake_clients[0].fail_after = 3  # one showing press, two advancing presses
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("CH")
    assert device.state.region == "DE_BA"


async def test_set_level_switches_ldr_to_manual_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device = setup_entry.runtime_data
    device.set_assumed(ldr=True)
    await device.async_set_level(2)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER]
    assert device.state.ldr is False
    assert device.state.level == 2


async def test_not_ready_without_adapter(hass: HomeAssistant, fake_clients: list[FakeClient]) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=0):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_state_is_saved_on_unload(
    hass: HomeAssistant, setup_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    await setup_entry.runtime_data.async_send([Command.POWER])
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert hass_storage[f"{DOMAIN}.{setup_entry.entry_id}"]["data"]["power"] is False


async def test_stored_state_wins_over_entry_data(
    hass: HomeAssistant, fake_clients: list[FakeClient], hass_storage: dict[str, Any]
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"power": False, "ldr": True, "region": "CH", "level": 4},
    }
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    state = entry.runtime_data.state
    assert (state.power, state.ldr, state.region, state.level) == (False, True, "CH", 4)


async def test_client_stopped_when_setup_fails_after_start(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    with (
        patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1),
        patch.object(
            hass.config_entries, "async_forward_entry_setups", side_effect=RuntimeError("boom")
        ),
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert fake_clients[0].stopped is True


async def test_nothing_is_saved_after_unload(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    hass_storage: dict[str, Any],
) -> None:
    device = setup_entry.runtime_data
    fake_clients[0].hold_after = 2  # one showing press, one advancing press: DE -> DE_SW
    task = hass.async_create_task(device.async_set_region("CH"))
    await wait_until_held(fake_clients[0])
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    with pytest.raises(HomeAssistantError):
        await task
    key = f"{DOMAIN}.{setup_entry.entry_id}"
    # The correction of the cut-off sequence is part of the final save ...
    assert hass_storage[key]["data"]["region"] == "DE_SW"
    # ... and nothing changes the file afterwards.
    device.set_assumed(power=False)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["power"] is True


async def test_remove_entry_deletes_stored_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, hass_storage: dict[str, Any]
) -> None:
    key = f"{DOMAIN}.{setup_entry.entry_id}"
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert key in hass_storage
    await hass.config_entries.async_remove(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_client_stopped_on_home_assistant_stop(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert fake_clients[0].stopped is True


async def test_unload_after_home_assistant_stop_logs_no_error(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    caplog: pytest.LogCaptureFixture,
) -> None:
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert "Unable to remove unknown job listener" not in caplog.text


async def test_unload_removes_the_stop_listener(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert hass.bus.async_listeners().get(EVENT_HOMEASSISTANT_STOP, 0) == before - 1
```

`tests/ha/test_coordinator.py`:

```python
"""Tests for the assumed-state rules and availability of CltDevice."""

import asyncio
from typing import Any
from unittest.mock import patch

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import CONF_COMMAND_DELAY_MS, CONF_KEEP_CONNECTED, DOMAIN
from custom_components.clt_wortuhr.coordinator import CltDevice
from custom_components.clt_wortuhr.entity import CltEntity
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, NAME, FakeClient, make_service_info, wait_until_held


async def _setup(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={"address": ADDRESS}, options=options
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize(
    "call",
    [
        lambda device: device.async_set_level(3),
        lambda device: device.async_set_ldr(True),
        lambda device: device.async_set_region("CH"),
        lambda device: device.async_set_transition(Command.FADE),
    ],
    ids=["level", "ldr", "region", "transition"],
)
async def test_commands_refused_while_clock_is_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], call
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    with pytest.raises(ServiceValidationError) as err:
        await call(device)
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].calls == []


async def test_set_power_sends_power_and_extra_commands(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    await device.async_set_power(True, extra=[Command.RED])
    assert fake_clients[0].calls == [([Command.POWER, Command.RED], None, False)]
    assert device.state.power is True
    assert device.state.color is Command.RED
    await device.async_set_power(True, extra=[Command.GREEN])
    assert fake_clients[0].calls[-1] == ([Command.GREEN], None, False)
    await device.async_set_power(True)
    assert len(fake_clients[0].calls) == 2


async def test_set_power_plans_after_a_running_toggle(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    first = hass.async_create_task(device.async_set_power(False))
    await wait_until_held(fake_clients[0])
    second = hass.async_create_task(device.async_set_power(False))
    for _ in range(10):
        await asyncio.sleep(0)
    fake_clients[0].release()
    await first
    await second
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.power is False


async def test_transition_waits_for_a_running_power_toggle(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    power = hass.async_create_task(device.async_set_power(False))
    await wait_until_held(fake_clients[0])
    transition = hass.async_create_task(device.async_set_transition(Command.FADE))
    for _ in range(10):
        await asyncio.sleep(0)
    assert not transition.done()
    assert fake_clients[0].calls == [([Command.POWER], None, False)]
    fake_clients[0].release()
    await power
    with pytest.raises(ServiceValidationError) as err:
        await transition
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.transition is Command.NORMAL


async def test_set_level_validates_before_pressing_ldr(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(ldr=True)
    with pytest.raises(ValueError):
        await device.async_set_level(99)
    assert fake_clients[0].calls == []
    assert device.state.ldr is True


async def test_superseded_level_stays_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    fake_clients[0].supersede_after = 3
    await device.async_set_level(2)
    assert device.state.level is None


async def test_failed_level_stays_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(level=5)
    fake_clients[0].fail_after = 3
    with pytest.raises(HomeAssistantError):
        await device.async_set_level(2)
    assert device.state.level is None


async def test_level_unknown_when_ldr_went_automatic_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 3
    task = hass.async_create_task(device.async_set_level(4))
    await wait_until_held(fake_clients[0])
    device.set_assumed(ldr=True)
    fake_clients[0].release()
    await task
    assert device.state.level is None


async def test_ldr_success_ignored_when_clock_went_off_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 1
    task = hass.async_create_task(device.async_set_ldr(True))
    await wait_until_held(fake_clients[0])
    device.set_assumed(power=False)
    fake_clients[0].release()
    await task
    assert device.state.ldr is False


async def test_region_failure_ignored_when_clock_went_off_meanwhile(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 3
    task = hass.async_create_task(device.async_set_region("CH"))
    await wait_until_held(fake_clients[0])
    device.set_assumed(power=False)
    fake_clients[0].release(fail=True)
    with pytest.raises(HomeAssistantError):
        await task
    assert device.state.region == "DE"


async def test_failed_region_sequence_wraps_past_the_last_region(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(region="NL")
    fake_clients[0].fail_after = 3  # one showing press, two advancing presses: NL -> ES -> DE
    with pytest.raises(HomeAssistantError):
        await device.async_set_region("DE_SW")
    assert device.state.region == "DE"


async def test_options_reach_the_client(hass: HomeAssistant, fake_clients: list[FakeClient]) -> None:
    await _setup(hass, {CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False})
    assert fake_clients[0].command_delay == 0.2
    assert fake_clients[0].keep_connected is False


async def test_availability_follows_the_connection(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    calls: list[None] = []
    device.add_listener(lambda: calls.append(None))
    assert device.available is True
    fake_clients[0].set_connected(False)
    assert device.available is False
    assert len(calls) == 1


async def test_on_demand_availability_follows_advertisements(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    unavailable_callbacks = []
    real_track = bluetooth.async_track_unavailable

    def track(hass, callback, address, connectable=True):
        unavailable_callbacks.append(callback)
        return real_track(hass, callback, address, connectable)

    with patch("homeassistant.components.bluetooth.async_track_unavailable", side_effect=track):
        entry = await _setup(hass, {CONF_KEEP_CONNECTED: False})
    device: CltDevice = entry.runtime_data
    calls: list[None] = []
    device.add_listener(lambda: calls.append(None))
    assert device.available is False

    bluetooth.async_get_advertisement_callback(hass)(make_service_info())
    assert device.available is True
    assert device.rssi == -60
    assert fake_clients[0].pokes == 1
    assert len(calls) == 1
    bluetooth.async_get_advertisement_callback(hass)(make_service_info())
    assert len(calls) == 1  # still present, nothing changed

    assert len(unavailable_callbacks) == 1
    with patch("homeassistant.components.bluetooth.async_address_present", return_value=False):
        unavailable_callbacks[0](make_service_info())
        assert device.available is False
    assert len(calls) == 2


async def test_entities_link_the_bluetooth_connection(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    entity = CltEntity(setup_entry.runtime_data, "power")
    assert entity.device_info is not None
    assert entity.device_info["connections"] == {(CONNECTION_BLUETOOTH, ADDRESS)}
    assert entity.unique_id == f"{ADDRESS}_power"
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_init.py tests/ha/test_coordinator.py -q`
Expected: FAIL (`coordinator` fehlt bzw. `async_setup_entry` nicht definiert)

**Step 3: `coordinator.py`**

```python
"""Runtime object for one CLT clock: client, assumed state, persistence."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import replace
import logging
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


def storage_key(entry_id: str) -> str:
    """Storage key of the assumed state of one config entry."""
    return f"{DOMAIN}.{entry_id}"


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

    @callback
    def set_assumed(self, **changes: Any) -> None:
        """Overwrite parts of the assumed state without sending anything."""
        self._set_state(replace(self.state, **changes))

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

    @callback
    def _on_sent(self, command: Command) -> None:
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
```

**Step 4: `entity.py`**

```python
"""Base entity for CLT clock entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import CltDevice


class CltEntity(Entity):
    """Common wiring: device info, availability, state updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, device: CltDevice, key: str) -> None:
        self._device = device
        self._attr_unique_id = f"{device.address}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, device.address)},
            identifiers={(DOMAIN, device.address)},
            name=device.name,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def available(self) -> bool:
        return self._device.available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._device.add_listener(self.async_write_ha_state))
```

**Step 5: `__init__.py`**

```python
"""CLT word clock integration."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import STORAGE_VERSION, CltDevice, storage_key

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.LIGHT, Platform.SELECT, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type CltConfigEntry = ConfigEntry[CltDevice]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration once, before any clock."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CltConfigEntry) -> bool:
    """Set up one clock."""
    if bluetooth.async_scanner_count(hass, connectable=True) == 0:
        raise ConfigEntryNotReady("No connectable Bluetooth adapter available")
    device = CltDevice(hass, entry)
    await device.async_start()
    entry.runtime_data = device
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CltConfigEntry) -> bool:
    """Unload one clock."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: CltConfigEntry) -> None:
    """Delete the stored assumed state of a removed clock."""
    await Store(hass, STORAGE_VERSION, storage_key(entry.entry_id)).async_remove()


async def _async_reload(hass: HomeAssistant, entry: CltConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
```

Damit der Setup-Test durchläuft, braucht es leere Plattformmodule. Lege `button.py`, `light.py`,
`select.py`, `switch.py` jeweils mit diesem Inhalt an (die Tasks 12–14 füllen sie):

```python
"""Placeholder, filled in a later task."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    return None
```

Hinweis: `AddConfigEntryEntitiesCallback` gibt es seit HA 2025.3 (in 2025.2.0 fehlt es in
`homeassistant/helpers/entity_platform.py`). Diese Version bestimmt das Minimum in `hacs.json`.
Alle übrigen genutzten HA-APIs gibt es in 2025.3.0 ebenfalls.

Das Manifest hat `"config_flow": true`. Home Assistant importiert beim Einrichten jedes Eintrags
die Plattform `config_flow` und bricht sonst mit `SETUP_ERROR` ("Import error") ab. Bis Task 16
steht deshalb ein Platzhalter in `config_flow.py`:

```python
"""Placeholder, filled in a later task."""

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class CltConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for CLT clocks."""

    VERSION = 1
```

**Step 6: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_init.py tests/ha/test_coordinator.py -q`
Expected: alle PASS

**Step 7: Commit**

```bash
git add custom_components/clt_wortuhr tests/ha
git commit -m "Add coordinator, base entity and integration setup"
```

---

### Task 12: Light-Entität

**Files:**
- Modify: `custom_components/clt_wortuhr/light.py`
- Test: `tests/ha/test_light.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for the light entity."""

import asyncio

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    DOMAIN as LIGHT_DOMAIN,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for, wait_until_held


async def _call(hass: HomeAssistant, service: str, **data) -> None:
    entity_id = entity_id_for(hass, LIGHT_DOMAIN, "clock")
    await hass.services.async_call(LIGHT_DOMAIN, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True)


async def test_turn_on_when_assumed_on_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON)
    assert fake_clients[0].sent == []


async def test_turn_off_sends_power(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_OFF)
    assert fake_clients[0].sent == [Command.POWER]
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == STATE_OFF


async def test_turn_on_with_color_from_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_OFF)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (3, 90)})
    assert fake_clients[0].sent == [Command.POWER, Command.POWER, Command.RED]
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.state == STATE_ON
    assert state.attributes[ATTR_HS_COLOR] == (0.0, 100.0)
    assert state.attributes["clock_color"] == "red"


async def test_rainbow_effect(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "rainbow"})
    assert fake_clients[0].sent == [Command.RAINBOW]
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).attributes[ATTR_EFFECT] == "rainbow"


async def test_brightness_goes_through_minimum(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == [Command.DARKER] * 12 + [Command.BRIGHTER] * 5
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] == 128
    assert state.attributes["brightness_level"] == 6
    assert state.attributes["brightness_steps"] == 10


async def test_lowest_brightness_keeps_letters_visible(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # Level 1 switches the letters off, so HA brightness 1 maps to level 2.
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 1})
    assert fake_clients[0].sent == [Command.DARKER] * 12 + [Command.BRIGHTER]
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["brightness_level"] == 2
    assert state.attributes[ATTR_BRIGHTNESS] == 1


async def test_brightness_switches_ldr_to_manual_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(ldr=True)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 255})
    assert fake_clients[0].sent == [Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 9
    assert setup_entry.runtime_data.state.ldr is False
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["brightness_level"] == 10
    assert state.attributes[ATTR_BRIGHTNESS] == 255


async def test_assumed_state_flag(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["assumed_state"] is True


async def test_unavailable_when_disconnected(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    fake_clients[0].set_connected(False)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == "unavailable"


async def test_brightness_from_off_powers_on_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # The clock ignores every key but POWER while off, so POWER goes out and
    # completes before the light sensor switch and the brightness run.
    setup_entry.runtime_data.set_assumed(power=False, ldr=True)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 255})
    assert fake_clients[0].sent == (
        [Command.POWER, Command.LDR, Command.LDR] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 9
    )
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.state == STATE_ON
    assert state.attributes["brightness_level"] == 10
    assert setup_entry.runtime_data.state.ldr is False


async def test_color_and_brightness_from_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (120, 100), ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == (
        [Command.POWER, Command.GREEN] + [Command.DARKER] * 12 + [Command.BRIGHTER] * 5
    )
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes["clock_color"] == "green"
    assert state.attributes["brightness_level"] == 6


async def _let_run(hass: HomeAssistant) -> None:
    """Give a second service call time to reach the device."""
    for _ in range(50):
        await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("power", "service"), [(False, SERVICE_TURN_ON), (True, SERVICE_TURN_OFF)], ids=["on", "off"]
)
async def test_overlapping_calls_toggle_power_once(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    power: bool,
    service: str,
) -> None:
    # POWER is a toggle: a second call planned from the stale state would undo the first.
    setup_entry.runtime_data.set_assumed(power=power)
    fake_clients[0].hold_after = 0
    first = hass.async_create_task(_call(hass, service))
    await wait_until_held(fake_clients[0])
    second = hass.async_create_task(_call(hass, service))
    await _let_run(hass)
    fake_clients[0].release()
    await first
    await second
    assert fake_clients[0].sent == [Command.POWER]
    assert setup_entry.runtime_data.state.power is not power


async def test_unknown_effect_is_refused(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "disco"})
    assert err.value.translation_key == "unknown_effect"
    assert err.value.translation_placeholders == {"effect": "disco"}
    assert fake_clients[0].calls == []


async def test_effect_off_ends_rainbow_with_white(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(color=Command.RAINBOW)
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "off"})
    assert fake_clients[0].sent == [Command.WHITE]


async def test_pale_color_maps_to_white(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (200, 10)})
    assert fake_clients[0].sent == [Command.WHITE]


async def test_rainbow_reporting(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, LIGHT_DOMAIN, "clock")
    await _call(hass, SERVICE_TURN_ON, **{ATTR_EFFECT: "rainbow"})
    state = hass.states.get(entity_id)
    assert state.attributes[ATTR_HS_COLOR] == (0.0, 0.0)
    assert state.attributes[ATTR_EFFECT] == "rainbow"
    assert state.attributes["clock_color"] == "rainbow"
    await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (240, 100)})
    state = hass.states.get(entity_id)
    assert state.attributes[ATTR_EFFECT] == "off"
    assert state.attributes[ATTR_HS_COLOR] == (240.0, 100.0)


async def test_turn_off_while_off_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    await _call(hass, SERVICE_TURN_OFF)
    assert fake_clients[0].sent == []


async def test_brightness_unknown_when_level_unknown(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    setup_entry.runtime_data.set_assumed(level=None)
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] is None
    assert state.attributes["brightness_level"] is None


async def test_brightness_unknown_while_light_sensor_is_automatic(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    # The light sensor sets the brightness; the last manual level is kept as attribute.
    setup_entry.runtime_data.set_assumed(level=6, ldr=True)
    state = hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock"))
    assert state.attributes[ATTR_BRIGHTNESS] is None
    assert state.attributes["brightness_level"] == 6


async def test_failed_power_job_sends_no_brightness(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False, color=Command.WHITE)
    fake_clients[0].fail_after = 1
    with pytest.raises(HomeAssistantError):
        await _call(hass, SERVICE_TURN_ON, **{ATTR_HS_COLOR: (0, 100), ATTR_BRIGHTNESS: 128})
    assert fake_clients[0].sent == [Command.POWER]
    assert len(fake_clients[0].calls) == 1
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.color is Command.WHITE


async def test_failed_brightness_after_power_on(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    client = fake_clients[0]
    setup_entry.runtime_data.set_assumed(power=False, level=4)
    original = client.send

    async def send(commands, **kwargs):
        if commands[0] is Command.DARKER:
            client.fail_after = 3
        return await original(commands, **kwargs)

    client.send = send
    with pytest.raises(HomeAssistantError):
        await _call(hass, SERVICE_TURN_ON, **{ATTR_BRIGHTNESS: 128})
    state = setup_entry.runtime_data.state
    assert state.power is True
    assert state.level is None
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == STATE_ON
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_light.py -q`
Expected: FAIL mit `AssertionError: light clock not registered`

**Step 3: Implementierung `light.py`**

```python
"""Light entity: power, color, rainbow effect and brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    EFFECT_OFF,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .const import DOMAIN, EFFECT_RAINBOW
from .entity import CltEntity
from .protocol import COLOR_HS, Command, brightness_to_level, level_to_brightness, nearest_color


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([CltLight(entry.runtime_data, "clock")])


class CltLight(CltEntity, LightEntity):
    """The clock as a light with assumed state."""

    _attr_name = None
    _attr_assumed_state = True
    _attr_color_mode = ColorMode.HS
    _attr_supported_color_modes = {ColorMode.HS}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = [EFFECT_RAINBOW]

    @property
    def is_on(self) -> bool:
        return self._device.state.power

    @property
    def hs_color(self) -> tuple[float, float]:
        return COLOR_HS.get(self._device.state.color, (0.0, 0.0))

    @property
    def effect(self) -> str:
        return EFFECT_RAINBOW if self._device.state.color is Command.RAINBOW else EFFECT_OFF

    @property
    def brightness(self) -> int | None:
        # With the automatic light sensor the clock picks the brightness itself.
        # The last manual level stays visible as the brightness_level attribute.
        state = self._device.state
        if state.ldr or state.level is None:
            return None
        return level_to_brightness(state.level, self._device.steps)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self._device.state
        return {
            "clock_color": state.color.name.lower(),
            "brightness_level": state.level,
            "brightness_steps": self._device.steps,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        effect = kwargs.get(ATTR_EFFECT)
        if effect not in (None, EFFECT_OFF, EFFECT_RAINBOW):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_effect",
                translation_placeholders={"effect": str(effect)},
            )
        extra: list[Command] = []
        if effect == EFFECT_RAINBOW:
            extra.append(Command.RAINBOW)
        elif ATTR_HS_COLOR in kwargs:
            extra.append(nearest_color(*kwargs[ATTR_HS_COLOR]))
        elif effect == EFFECT_OFF and self._device.state.color is Command.RAINBOW:
            extra.append(Command.WHITE)
        # Colors and brightness only work once the clock is on, so the power job
        # has finished before the brightness run starts.
        await self._device.async_set_power(True, extra)
        if ATTR_BRIGHTNESS in kwargs:
            level = brightness_to_level(kwargs[ATTR_BRIGHTNESS], self._device.steps)
            await self._device.async_set_level(level)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_set_power(False)
```

`hs_color` gibt bei Regenbogen Weiß zurück. Die Karte erkennt den Regenbogen am Attribut `effect`.

Laut Hardwaretest ignoriert die ausgeschaltete Uhr Farbbefehle, und eine Farbe schaltet sie nicht ein.
Deshalb steht `POWER` vor der Farbe. Der Job mit `POWER` und Farbe ist abgeschlossen, bevor
`async_set_level` läuft: Bei ausgeschalteter Uhr lehnt es mit `clock_off` ab. `POWER` schaltet um,
deshalb plant `async_set_power` den Befehl unter der Sequenzsperre. Zwei gleichzeitige Aufrufe
schalten so nur einmal. Ein unbekannter Effekt endet mit `unknown_effect`, bevor etwas gesendet
wird. Helligkeit aus HA landet auf Stufe 2..steps. Die unterste Stufe
schaltet die Buchstaben aus, nur die `darker`-Taste erreicht sie. `async_set_level` schaltet einen
automatischen Lichtsensor vorher auf manuell, sonst wirken heller/dunkler nicht.

**Step 4: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_light.py -q`
Expected: alle PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/light.py tests/ha/test_light.py
git commit -m "Add light entity with assumed state, colors and brightness"
```

---

### Task 13: Selects und Switch

**Files:**
- Modify: `custom_components/clt_wortuhr/select.py`
- Modify: `custom_components/clt_wortuhr/switch.py`
- Modify: `custom_components/clt_wortuhr/coordinator.py` (`async_set_transition`, siehe Task 11)
- Modify: `custom_components/clt_wortuhr/translations/en.json`, `translations/de.json` (`entity.select.color`, Task 9 zeigt die vollständigen Dateien)
- Test: `tests/ha/test_select_switch.py`
- Modify: `tests/ha/test_coordinator.py` (Fall `transition` in `test_commands_refused_while_clock_is_off`)

**Step 1: Failing Test schreiben**

```python
"""Tests for the selects and the light sensor switch."""

from homeassistant.components.light import ATTR_EFFECT, ATTR_HS_COLOR, DOMAIN as LIGHT_DOMAIN
from homeassistant.components.select import ATTR_OPTION, DOMAIN as SELECT_DOMAIN, SERVICE_SELECT_OPTION
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ASSUMED_STATE,
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for


async def test_select_transition(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "transition")
    assert hass.states.get(entity_id).state == "normal"
    assert hass.states.get(entity_id).attributes["options"] == ["normal", "fade", "matrix", "slide"]
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "matrix"}, blocking=True
    )
    assert fake_clients[0].sent == [Command.MATRIX]
    assert setup_entry.runtime_data.state.transition is Command.MATRIX
    assert hass.states.get(entity_id).state == "matrix"


async def test_select_transition_send_failure(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "transition")
    fake_clients[0].fail_after = 0
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "slide"}, blocking=True
        )
    assert err.value.translation_key == "send_failed"
    assert fake_clients[0].sent == []
    assert setup_entry.runtime_data.state.transition is Command.NORMAL
    assert hass.states.get(entity_id).state == "normal"


async def test_select_region(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "region")
    assert hass.states.get(entity_id).state == "de"
    assert hass.states.get(entity_id).attributes["options"] == [
        "de", "de_sw", "de_ba", "de_sa", "ch", "ch_x", "en", "fr", "it", "nl", "es"
    ]
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "fr"}, blocking=True
    )
    # One press shows the current region, seven more move DE -> FR.
    assert fake_clients[0].calls == [([Command.REGION] * 8, None, True)]
    assert setup_entry.runtime_data.state.region == "FR"
    assert hass.states.get(entity_id).state == "fr"


async def test_select_same_region_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "region")
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "de"}, blocking=True
    )
    assert fake_clients[0].calls == []
    assert hass.states.get(entity_id).state == "de"


async def test_select_color_options(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    state = hass.states.get(entity_id_for(hass, SELECT_DOMAIN, "color"))
    assert state.state == "white"
    assert state.attributes["options"] == [
        "red", "yellow", "green", "light_blue", "dark_blue", "pink", "white", "rainbow"
    ]
    assert state.attributes["icon"] == "mdi:palette"


@pytest.mark.parametrize(
    ("option", "command"), [("green", Command.GREEN), ("rainbow", Command.RAINBOW)]
)
async def test_select_color_while_on(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    option: str,
    command: Command,
) -> None:
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "color")
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: option}, blocking=True
    )
    assert fake_clients[0].calls == [([command], None, False)]
    assert setup_entry.runtime_data.state.color is command
    assert hass.states.get(entity_id).state == option


async def test_select_color_switches_the_clock_on_first(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    entity_id = entity_id_for(hass, SELECT_DOMAIN, "color")
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: entity_id, ATTR_OPTION: "pink"}, blocking=True
    )
    # Like the light: POWER and the color go out as one job.
    assert fake_clients[0].calls == [([Command.POWER, Command.PINK], None, False)]
    assert setup_entry.runtime_data.state.power is True
    assert hass.states.get(entity_id_for(hass, LIGHT_DOMAIN, "clock")).state == "on"
    assert hass.states.get(entity_id).state == "pink"


async def test_select_color_and_light_share_the_color(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    select = entity_id_for(hass, SELECT_DOMAIN, "color")
    light = entity_id_for(hass, LIGHT_DOMAIN, "clock")
    await hass.services.async_call(
        LIGHT_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: light, ATTR_HS_COLOR: (200, 100)}, blocking=True
    )
    assert hass.states.get(select).state == "light_blue"
    await hass.services.async_call(
        LIGHT_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: light, ATTR_EFFECT: "rainbow"}, blocking=True
    )
    assert hass.states.get(select).state == "rainbow"
    await hass.services.async_call(
        SELECT_DOMAIN, SERVICE_SELECT_OPTION, {ATTR_ENTITY_ID: select, ATTR_OPTION: "yellow"}, blocking=True
    )
    assert hass.states.get(light).attributes["clock_color"] == "yellow"
    assert hass.states.get(light).attributes[ATTR_EFFECT] == "off"


async def test_ldr_switch_presses_twice_only_on_change(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, SWITCH_DOMAIN, "ldr")
    assert hass.states.get(entity_id).state == "off"
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == []
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].calls == [([Command.LDR, Command.LDR], None, True)]
    assert hass.states.get(entity_id).state == "on"
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.LDR, Command.LDR]
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.LDR] * 4
    assert hass.states.get(entity_id).state == "off"


@pytest.mark.parametrize(
    ("domain", "key", "service", "data"),
    [
        (SELECT_DOMAIN, "transition", SERVICE_SELECT_OPTION, {ATTR_OPTION: "fade"}),
        (SELECT_DOMAIN, "region", SERVICE_SELECT_OPTION, {ATTR_OPTION: "ch"}),
        (SWITCH_DOMAIN, "ldr", SERVICE_TURN_ON, {}),
    ],
    ids=["transition", "region", "ldr"],
)
async def test_refused_while_clock_is_off(
    hass: HomeAssistant,
    setup_entry: MockConfigEntry,
    fake_clients: list[FakeClient],
    domain: str,
    key: str,
    service: str,
    data: dict[str, str],
) -> None:
    setup_entry.runtime_data.set_assumed(power=False)
    entity_id = entity_id_for(hass, domain, key)
    state_before = hass.states.get(entity_id).state
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True)
    assert err.value.translation_key == "clock_off"
    assert fake_clients[0].calls == []
    assert hass.states.get(entity_id).state == state_before


@pytest.mark.parametrize(
    ("domain", "key"),
    [
        (SELECT_DOMAIN, "color"),
        (SELECT_DOMAIN, "transition"),
        (SELECT_DOMAIN, "region"),
        (SWITCH_DOMAIN, "ldr"),
    ],
)
async def test_assumed_state_flag(
    hass: HomeAssistant, setup_entry: MockConfigEntry, domain: str, key: str
) -> None:
    assert hass.states.get(entity_id_for(hass, domain, key)).attributes[ATTR_ASSUMED_STATE] is True


@pytest.mark.parametrize(
    ("domain", "key", "category"),
    [
        (SELECT_DOMAIN, "color", None),
        (SELECT_DOMAIN, "transition", None),
        (SELECT_DOMAIN, "region", EntityCategory.CONFIG),
        (SWITCH_DOMAIN, "ldr", EntityCategory.CONFIG),
    ],
)
async def test_entity_category(
    hass: HomeAssistant, setup_entry: MockConfigEntry, domain: str, key: str, category: EntityCategory | None
) -> None:
    entry = er.async_get(hass).async_get(entity_id_for(hass, domain, key))
    assert entry.entity_category is category
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_select_switch.py tests/ha/test_coordinator.py -q`
Expected: FAIL (`select transition not registered`, `switch ldr not registered` und
`'CltDevice' object has no attribute 'async_set_transition'`)

**Step 3: `select.py`**

```python
"""Select entities for the color, the word transition and the region (language) setting."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .entity import CltEntity
from .protocol import REGIONS, TRANSITION_COMMANDS, Command

COLOR_OPTIONS: dict[str, Command] = {
    command.name.lower(): command
    for command in (
        Command.RED,
        Command.YELLOW,
        Command.GREEN,
        Command.LIGHT_BLUE,
        Command.DARK_BLUE,
        Command.PINK,
        Command.WHITE,
        Command.RAINBOW,
    )
}
OPTIONS: dict[str, Command] = {command.name.lower(): command for command in TRANSITION_COMMANDS}
REGION_OPTIONS: list[str] = [region.lower() for region in REGIONS]


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(
        [
            CltColorSelect(entry.runtime_data, "color"),
            CltTransitionSelect(entry.runtime_data, "transition"),
            CltRegionSelect(entry.runtime_data, "region"),
        ]
    )


class CltColorSelect(CltEntity, SelectEntity):
    """The 7 clock colors and rainbow, the same color the light shows."""

    _attr_assumed_state = True
    _attr_icon = "mdi:palette"
    _attr_options = list(COLOR_OPTIONS)

    @property
    def current_option(self) -> str | None:
        color = self._device.state.color
        return next((option for option, command in COLOR_OPTIONS.items() if command is color), None)

    async def async_select_option(self, option: str) -> None:
        # Like the light: a clock that is off is switched on first, in the same job.
        await self._device.async_set_power(True, [COLOR_OPTIONS[option]])


class CltTransitionSelect(CltEntity, SelectEntity):
    """Normal / Fade / Matrix / Slide."""

    _attr_assumed_state = True
    _attr_options = list(OPTIONS)

    @property
    def current_option(self) -> str:
        return self._device.state.transition.name.lower()

    async def async_select_option(self, option: str) -> None:
        await self._device.async_set_transition(OPTIONS[option])


class CltRegionSelect(CltEntity, SelectEntity):
    """Language and spelling variant behind the REGION key (DE, DE SW, ..., ES)."""

    _attr_assumed_state = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(REGION_OPTIONS)

    @property
    def current_option(self) -> str:
        return self._device.state.region.lower()

    async def async_select_option(self, option: str) -> None:
        await self._device.async_set_region(option.upper())
```

Die Uhr hat keinen Befehl für eine bestimmte Region. `async_set_region` drückt REGION einmal zum
Anzeigen. Danach drückt es so oft, bis die Zielregion erreicht ist (DE → ES: 11 Drücke).

Übergänge sind einfache Befehle, keine Umschalter. Die ausgeschaltete Uhr ignoriert sie aber. Deshalb
geht die Auswahl über `CltDevice.async_set_transition` (Task 11). Die Methode prüft unter dem
Sequenz-Lock, ob die Uhr an ist, und meldet sonst `clock_off` wie LDR und REGION.

**Step 4: `switch.py`**

```python
"""Switch for the light sensor (LDR): on = automatic, off = manual brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .entity import CltEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([CltLdrSwitch(entry.runtime_data, "ldr")])


class CltLdrSwitch(CltEntity, SwitchEntity):
    """Light sensor with assumed state. Switching presses LDR twice."""

    _attr_assumed_state = True
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return self._device.state.ldr

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._device.async_set_ldr(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_set_ldr(False)
```

Der erste LDR-Druck zeigt nur „A“ oder „M“ an, erst der zweite schaltet um. Die Sekundenanzeige ist
kein Schalter mehr, sondern eine Taste (Task 14).

Region und Lichtsensor sind Geräteeinstellungen und tragen `EntityCategory.CONFIG`. Der Übergang
bleibt ohne Kategorie, weil er wie die Farbe zur Anzeige gehört.

**Step 5: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_select_switch.py -q`
Expected: alle PASS

**Step 6: Commit**

```bash
git add custom_components/clt_wortuhr/select.py custom_components/clt_wortuhr/switch.py custom_components/clt_wortuhr/coordinator.py \
  tests/ha/test_select_switch.py tests/ha/test_coordinator.py
git commit -m "Add transition and region selects and light sensor switch"
```

---

### Task 14: Buttons

**Files:**
- Modify: `custom_components/clt_wortuhr/button.py`, `custom_components/clt_wortuhr/coordinator.py`
- Test: `tests/ha/test_button.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for button entities."""

import asyncio
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.config_entries import RELOAD_AFTER_UPDATE_DELAY
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_UNAVAILABLE,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.clt_wortuhr.button import BUTTONS
from custom_components.clt_wortuhr.coordinator import CltDevice
from custom_components.clt_wortuhr.protocol import Command

from .conftest import FakeClient, entity_id_for, wait_until_held


async def test_hour_plus(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "hour_plus")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.HOUR_PLUS]
    assert fake_clients[0].calls == [([Command.HOUR_PLUS], None, False)]


async def test_seconds_button_changes_no_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = setup_entry.runtime_data.state
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "seconds")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.SECONDS]
    assert setup_entry.runtime_data.state == before


async def test_brighter_updates_known_level(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(level=3)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "brighter")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert setup_entry.runtime_data.state.level == 4


async def test_button_is_sent_while_clock_is_off(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    setup_entry.runtime_data.set_assumed(power=False, level=3)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "darker")
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[0].sent == [Command.DARKER]
    assert setup_entry.runtime_data.state.level == 3


async def test_button_send_failure(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "time")
    fake_clients[0].fail_after = 0
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert err.value.translation_key == "send_failed"
    assert fake_clients[0].sent == []


async def test_raw_buttons_disabled_by_default(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    raw = [e for e in er.async_entries_for_config_entry(registry, setup_entry.entry_id) if "_raw_" in e.unique_id]
    assert len(raw) == 15
    assert all(e.disabled_by is er.RegistryEntryDisabler.INTEGRATION for e in raw)


async def test_total_button_count(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    buttons = [
        e for e in er.async_entries_for_config_entry(registry, setup_entry.entry_id) if e.domain == BUTTON_DOMAIN
    ]
    assert len(buttons) == 24
    assert len({e.unique_id for e in buttons}) == 24


@pytest.mark.parametrize(
    ("key", "category"),
    [
        ("time", None),
        ("seconds", None),
        ("brighter", None),
        ("darker", None),
        ("mode", EntityCategory.CONFIG),
        ("hour_plus", EntityCategory.CONFIG),
        ("hour_minus", EntityCategory.CONFIG),
        ("minute_plus", EntityCategory.CONFIG),
        ("minute_minus", EntityCategory.CONFIG),
    ],
)
async def test_button_entity_category(
    hass: HomeAssistant, setup_entry: MockConfigEntry, key: str, category: EntityCategory | None
) -> None:
    entry = er.async_get(hass).async_get(entity_id_for(hass, BUTTON_DOMAIN, key))
    assert entry.entity_category is category


async def test_raw_power_toggles_without_planning(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    await device.async_press(Command.POWER)
    await device.async_press(Command.POWER)
    assert fake_clients[0].sent == [Command.POWER, Command.POWER]
    assert device.state.power is True


async def test_set_power_plans_after_a_running_raw_power(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    fake_clients[0].hold_after = 0
    press = hass.async_create_task(device.async_press(Command.POWER))
    await wait_until_held(fake_clients[0])
    power = hass.async_create_task(device.async_set_power(False))
    for _ in range(10):
        await asyncio.sleep(0)
    # Release before asserting: a failed assertion must not leave the press held.
    waited = not power.done()
    calls_while_held = list(fake_clients[0].calls)
    fake_clients[0].release()
    await press
    await power
    assert waited
    assert calls_while_held == [([Command.POWER], None, False)]
    assert fake_clients[0].sent == [Command.POWER]
    assert device.state.power is False


@pytest.mark.parametrize("command", [Command.LDR, Command.REGION])
async def test_raw_ldr_and_region_settle_like_a_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], command: Command
) -> None:
    device: CltDevice = setup_entry.runtime_data
    before = device.state
    await device.async_press(command)
    assert fake_clients[0].calls == [([command], None, True)]
    assert device.state == before


def test_every_key_has_exactly_one_button() -> None:
    commands = [description.command for description in BUTTONS]
    assert set(commands) == set(Command)
    assert [command for command, count in Counter(commands).items() if count > 1] == []


async def test_enabled_raw_button_presses_its_key(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    registry = er.async_get(hass)
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, "raw_red")
    registry.async_update_entity(entity_id, disabled_by=None)
    # Home Assistant reloads the config entry after enabling an entity.
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=RELOAD_AFTER_UPDATE_DELAY + 1))
        await hass.async_block_till_done()
    assert len(fake_clients) == 2
    await hass.services.async_call(BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert fake_clients[1].sent == [Command.RED]
    assert setup_entry.runtime_data.state.color is Command.RED


async def test_raw_transition_while_clock_is_off_changes_no_state(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    device.set_assumed(power=False)
    before = device.state
    await device.async_press(Command.FADE)
    assert fake_clients[0].sent == [Command.FADE]
    assert device.state == before


async def test_raw_ldr_press_before_an_ldr_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    device: CltDevice = setup_entry.runtime_data
    await device.async_press(Command.LDR)
    await device.async_set_ldr(True)
    assert fake_clients[0].calls == [([Command.LDR], None, True), ([Command.LDR, Command.LDR], None, True)]
    assert device.state.ldr is True


@pytest.mark.parametrize("key", ["brighter", "darker"])
async def test_brightness_buttons_unavailable_with_automatic_light_sensor(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], key: str
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, key)
    ldr = entity_id_for(hass, SWITCH_DOMAIN, "ldr")
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: ldr}, blocking=True)
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
    # The other buttons do not depend on the light sensor.
    assert hass.states.get(entity_id_for(hass, BUTTON_DOMAIN, "time")).state != STATE_UNAVAILABLE
    await hass.services.async_call(SWITCH_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: ldr}, blocking=True)
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
    setup_entry.runtime_data.set_assumed(ldr=True)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


@pytest.mark.parametrize("key", ["brighter", "darker"])
async def test_brightness_buttons_follow_clock_availability(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient], key: str
) -> None:
    entity_id = entity_id_for(hass, BUTTON_DOMAIN, key)
    fake_clients[0].set_connected(False)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
    fake_clients[0].set_connected(True)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state != STATE_UNAVAILABLE
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_button.py -q`
Expected: FAIL

**Step 3: `CltDevice.async_press` und `button.py`**

In `coordinator.py` vor `set_assumed`:

```python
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
```

`button.py`:

```python
"""Buttons: one per remote key; keys covered by other entities are disabled by default."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import CltConfigEntry
from .coordinator import CltDevice
from .entity import CltEntity
from .protocol import Command


@dataclass(frozen=True, kw_only=True)
class CltButtonDescription(ButtonEntityDescription):
    """Button bound to one remote key. CltEntity sets the translation key from key.

    manual_only buttons are unavailable while the light sensor sets the
    brightness: the clock ignores their key then.
    """

    command: Command
    manual_only: bool = False


def _main(
    key: str,
    command: Command,
    icon: str,
    category: EntityCategory | None = None,
    *,
    manual_only: bool = False,
) -> CltButtonDescription:
    return CltButtonDescription(
        key=key, command=command, icon=icon, entity_category=category, manual_only=manual_only
    )


def _raw(command: Command) -> CltButtonDescription:
    key = f"raw_{command.name.lower()}"
    return CltButtonDescription(
        key=key,
        command=command,
        icon="mdi:remote",
        entity_registry_enabled_default=False,
    )


BUTTONS: tuple[CltButtonDescription, ...] = (
    _main("time", Command.TIME, "mdi:clock-outline"),
    _main("mode", Command.MODE, "mdi:swap-horizontal", EntityCategory.CONFIG),
    _main("seconds", Command.SECONDS, "mdi:timer-outline"),
    _main("hour_plus", Command.HOUR_PLUS, "mdi:clock-plus-outline", EntityCategory.CONFIG),
    _main("hour_minus", Command.HOUR_MINUS, "mdi:clock-minus-outline", EntityCategory.CONFIG),
    _main("minute_plus", Command.MINUTE_PLUS, "mdi:plus", EntityCategory.CONFIG),
    _main("minute_minus", Command.MINUTE_MINUS, "mdi:minus", EntityCategory.CONFIG),
    _main("brighter", Command.BRIGHTER, "mdi:brightness-7", manual_only=True),
    _main("darker", Command.DARKER, "mdi:brightness-5", manual_only=True),
    *(
        _raw(command)
        for command in (
            Command.POWER,
            Command.RED,
            Command.GREEN,
            Command.DARK_BLUE,
            Command.PINK,
            Command.WHITE,
            Command.LIGHT_BLUE,
            Command.YELLOW,
            Command.RAINBOW,
            Command.NORMAL,
            Command.FADE,
            Command.MATRIX,
            Command.SLIDE,
            Command.LDR,
            Command.REGION,
        )
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CltConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(CltButton(entry.runtime_data, description) for description in BUTTONS)


class CltButton(CltEntity, ButtonEntity):
    """Sends one remote key."""

    entity_description: CltButtonDescription

    def __init__(self, device: CltDevice, description: CltButtonDescription) -> None:
        super().__init__(device, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        # CltEntity writes the state on every change of the assumed state, so
        # this follows the light sensor switch.
        if self.entity_description.manual_only and self._device.state.ldr:
            return False
        return super().available

    async def async_press(self) -> None:
        await self._device.async_press(self.entity_description.command)
```

Die Übersetzungsschlüssel `raw_power`, `raw_ldr`, `raw_region` aus Task 9 passen zu `_raw()`:
`Command.POWER` → `raw_power`, `Command.LDR` → `raw_ldr`, `Command.REGION` → `raw_region`.
Nur POWER, Farben, Übergänge und heller/dunkler ändern als Roh-Taste den angenommenen Zustand.
Ein einzelner LDR- oder REGION-Druck zeigt nur die Einstellung an.

Tasten sind reine Tastendrücke: Sie senden genau einen Befehl ohne Prüfung auf eine ausgeschaltete Uhr.
Bei ausgeschalteter Uhr ändert `apply()` den Zustand nur für POWER. Die Roh-Taste POWER schaltet immer um, läuft aber unter der
Sequenzsperre. Ohne Sperre würde ein `async_set_power`, das während eines noch laufenden Roh-POWER plant,
vom veralteten Zustand ausgehen und die Uhr zurückschalten. Roh-LDR und Roh-REGION gehen als
Sequenz-Job raus: Die Settle-Pause danach verhindert, dass eine direkt folgende LDR- oder
REGION-Sequenz den Einzeldruck als ihren ersten Druck mitzählt und so einen Schritt zu weit schaltet.

Stunde/Minute ± und `mode` stellen die Uhr ein und tragen `EntityCategory.CONFIG`, wie Region und
Lichtsensor. `time`, `seconds`, heller und dunkler bleiben ohne Kategorie.

Die Taste `mode` öffnet ein Einstellungsmenü der Uhr, das nicht von selbst schließt. Die Taste `time`
schließt es wieder. Die Taste `seconds` zeigt kurz die laufenden Sekunden, danach wieder die Uhrzeit.

**Step 4: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_button.py -q`
Expected: alle PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/button.py custom_components/clt_wortuhr/coordinator.py \
  tests/ha/test_button.py
git commit -m "Add button entities for all remote keys"
```

---

### Task 15: Service `set_assumed_state`

**Files:**
- Create: `custom_components/clt_wortuhr/services.py`
- Create: `custom_components/clt_wortuhr/services.yaml`
- Modify: `custom_components/clt_wortuhr/coordinator.py` (`async_set_assumed`)
- Modify: `custom_components/clt_wortuhr/__init__.py` (`async_setup`)
- Test: `tests/ha/test_services.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for the set_assumed_state service."""

import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest
import voluptuous as vol
import yaml

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import service as service_helper
from homeassistant.helpers.translation import async_get_translations
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.const import DOMAIN, SERVICE_SET_ASSUMED_STATE
from custom_components.clt_wortuhr.protocol import Command
from custom_components.clt_wortuhr.services import COLOR_NAMES, REGION_NAMES, TRANSITION_NAMES

from .conftest import ADDRESS, FakeClient, wait_until_held

SERVICES_YAML = (
    Path(__file__).parents[2] / "custom_components" / DOMAIN / "services.yaml"
)


def _device_id(hass: HomeAssistant) -> str:
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, ADDRESS)})
    assert device is not None
    return device.id


async def _call(hass: HomeAssistant, data: dict) -> None:
    await hass.services.async_call(DOMAIN, SERVICE_SET_ASSUMED_STATE, data, blocking=True)


async def test_set_assumed_state_overwrites_verbatim_and_sends_nothing(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    # The user is the authority: every given field is stored exactly as given,
    # even a combination the remote could not produce (a brightness level while
    # the clock is off and the light sensor controls the brightness). The
    # service corrects the assumed state only and sends nothing.
    await _call(
        hass,
        {
            "device_id": _device_id(hass),
            "power": False,
            "color": "pink",
            "brightness_level": 3,
            "transition": "fade",
            "ldr": True,
            "region": "ch_x",
        },
    )
    state = setup_entry.runtime_data.state
    assert (state.power, state.color, state.level, state.transition) == (False, Command.PINK, 3, Command.FADE)
    assert (state.ldr, state.region) == (True, "CH_X")
    assert fake_clients[0].calls == []


async def test_partial_update_keeps_other_fields(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    before = setup_entry.runtime_data.state
    await _call(hass, {"device_id": _device_id(hass), "color": "rainbow"})
    state = setup_entry.runtime_data.state
    assert state.color is Command.RAINBOW
    assert (state.power, state.level, state.transition, state.ldr, state.region) == (
        before.power,
        before.level,
        before.transition,
        before.ldr,
        before.region,
    )
    assert fake_clients[0].sent == []


async def test_dark_blue_maps_to_command(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    await _call(hass, {"device_id": _device_id(hass), "color": "dark_blue"})
    assert setup_entry.runtime_data.state.color is Command.DARK_BLUE


async def test_level_above_steps_is_rejected(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    steps = setup_entry.runtime_data.steps
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps + 1})
    assert err.value.translation_key == "invalid_level"
    assert setup_entry.runtime_data.state.level is None
    await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps})
    assert setup_entry.runtime_data.state.level == steps


@pytest.mark.parametrize(
    "data",
    [
        {"color": "blue"},
        {"color": "PINK"},
        {"transition": "wipe"},
        {"region": "CH_X"},
        {"region": "at"},
        {"brightness_level": 0},
        {"brightness_level": 65},
        {"seconds": True},
    ],
)
async def test_invalid_values(
    hass: HomeAssistant, setup_entry: MockConfigEntry, data: dict
) -> None:
    before = setup_entry.runtime_data.state
    with pytest.raises(vol.Invalid):
        await _call(hass, {"device_id": _device_id(hass), **data})
    assert setup_entry.runtime_data.state == before


async def test_device_id_list_is_rejected(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    before = setup_entry.runtime_data.state
    with pytest.raises(vol.Invalid):
        await _call(hass, {"device_id": [_device_id(hass)], "power": False})
    assert setup_entry.runtime_data.state == before


async def test_unknown_device(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": "nope", "power": True})
    assert err.value.translation_key == "unknown_device"


async def test_unloaded_clock_is_not_loaded(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    device_id = _device_id(hass)
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _call(hass, {"device_id": device_id, "power": True})
    assert err.value.translation_key == "device_not_loaded"
    assert err.value.translation_placeholders == {"name": setup_entry.title}


async def _hold_region_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, client: FakeClient
) -> asyncio.Task[None]:
    """Start a REGION sequence DE -> CH and pause it after two presses."""
    client.hold_after = 2
    task = hass.async_create_task(setup_entry.runtime_data.async_set_region("CH"))
    await wait_until_held(client)
    return task


async def test_correction_waits_for_running_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    try:
        service = hass.async_create_task(
            _call(hass, {"device_id": _device_id(hass), "region": "fr"})
        )
        for _ in range(10):
            await asyncio.sleep(0)
        assert not service.done()
    finally:
        fake_clients[0].release()
        await sequence
    await service
    # The correction is applied after the sequence, so it wins.
    assert setup_entry.runtime_data.state.region == "FR"


async def test_correction_times_out_while_busy(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    try:
        with (
            patch("custom_components.clt_wortuhr.coordinator.ASSUMED_STATE_TIMEOUT", 0.01),
            pytest.raises(ServiceValidationError) as err,
        ):
            await _call(hass, {"device_id": _device_id(hass), "region": "fr"})
    finally:
        fake_clients[0].release()
        await sequence
    assert err.value.translation_key == "device_busy"
    assert err.value.translation_placeholders == {"name": setup_entry.title}
    assert setup_entry.runtime_data.state.region == "CH"


async def test_correction_stops_a_running_brightness_run(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    client = fake_clients[0]
    client.hold_after = 3
    run = hass.async_create_task(setup_entry.runtime_data.async_set_level(4))
    await wait_until_held(client)
    await _call(hass, {"device_id": _device_id(hass), "brightness_level": 7})
    client.release()
    await run
    # The run was replaced by an empty brightness job: it sends nothing more
    # and does not overwrite the corrected level when it ends.
    assert client.calls[-1] == ([], "brightness", False)
    assert client.sent == [Command.DARKER] * 3
    assert setup_entry.runtime_data.state.level == 7


async def test_invalid_level_does_not_wait_for_sequence(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    sequence = await _hold_region_sequence(hass, setup_entry, fake_clients[0])
    steps = setup_entry.runtime_data.steps
    try:
        async with asyncio.timeout(1):
            with pytest.raises(ServiceValidationError) as err:
                await _call(hass, {"device_id": _device_id(hass), "brightness_level": steps + 1})
    finally:
        fake_clients[0].release()
        await sequence
    assert err.value.translation_key == "invalid_level"


def test_services_yaml_options_match_codes() -> None:
    fields = yaml.safe_load(SERVICES_YAML.read_text(encoding="utf-8"))[SERVICE_SET_ASSUMED_STATE][
        "fields"
    ]
    # The colors are listed in the order of the remote keys, not of COLOR_HS.
    assert sorted(fields["color"]["selector"]["select"]["options"]) == sorted(COLOR_NAMES)
    assert fields["transition"]["selector"]["select"]["options"] == TRANSITION_NAMES
    assert fields["region"]["selector"]["select"]["options"] == REGION_NAMES


async def test_description_and_selector_translations(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    # async_get_all_descriptions also loads the services.yaml of light and
    # select, whose supported_features checks import ai_task, conversation and
    # camera; their requirements (hassil, turbojpeg, ...) are not installed
    # here. Load and validate only ours, as it does. An invalid file is logged
    # and loads as an empty dict.
    integration = await async_get_integration(hass, DOMAIN)
    services = await hass.async_add_executor_job(service_helper._load_services_file, integration)
    assert services
    fields = services[SERVICE_SET_ASSUMED_STATE]["fields"]
    assert set(fields) == {
        "device_id",
        "power",
        "color",
        "brightness_level",
        "transition",
        "ldr",
        "region",
    }
    assert fields["device_id"]["selector"]["device"]["filter"] == [{"integration": DOMAIN}]
    selects = {
        name: field["selector"]["select"]
        for name, field in fields.items()
        if "select" in field["selector"]
    }
    assert set(selects) == {"color", "transition", "region"}
    for language in ("en", "de"):
        translations = await async_get_translations(hass, language, "selector", {DOMAIN})
        for select in selects.values():
            key = select["translation_key"]
            for option in select["options"]:
                label = f"component.{DOMAIN}.selector.{key}.options.{option}"
                assert label in translations, f"{language}: {label} missing"
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_services.py -q`
Expected: FAIL mit `ServiceNotFound`

**Step 3: `services.py`**

```python
"""Integration-wide services."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import DOMAIN, MAX_BRIGHTNESS_STEPS, SERVICE_SET_ASSUMED_STATE
from .coordinator import CltDevice
from .protocol import COLOR_HS, REGIONS, TRANSITION_COMMANDS, Command

COLOR_NAMES = [c.name.lower() for c in (*COLOR_HS, Command.RAINBOW)]
TRANSITION_NAMES = [c.name.lower() for c in TRANSITION_COMMANDS]
REGION_NAMES = [region.lower() for region in REGIONS]

SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Optional("power"): cv.boolean,
        vol.Optional("color"): vol.In(COLOR_NAMES),
        # The upper bound of one clock is its steps option, checked in the handler.
        vol.Optional("brightness_level"): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=MAX_BRIGHTNESS_STEPS)
        ),
        vol.Optional("transition"): vol.In(TRANSITION_NAMES),
        vol.Optional("ldr"): cv.boolean,
        vol.Optional("region"): vol.In(REGION_NAMES),
    }
)


def _device_for(hass: HomeAssistant, device_id: str) -> CltDevice:
    if (device := dr.async_get(hass).async_get(device_id)) is not None:
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                continue
            if entry.state is not ConfigEntryState.LOADED:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="device_not_loaded",
                    translation_placeholders={"name": entry.title},
                )
            return entry.runtime_data
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="unknown_device",
        translation_placeholders={"device_id": device_id},
    )


@callback
def async_register_services(hass: HomeAssistant) -> None:
    """Register services once for the whole integration."""

    async def set_assumed_state(call: ServiceCall) -> None:
        # The user is the authority: the given fields are stored verbatim, even
        # combinations the remote could not produce. Everything is validated
        # before waiting for a running sequence.
        device = _device_for(hass, call.data["device_id"])
        changes: dict[str, Any] = {}
        for key in ("power", "ldr"):
            if key in call.data:
                changes[key] = call.data[key]
        if "region" in call.data:
            changes["region"] = call.data["region"].upper()
        if "color" in call.data:
            changes["color"] = Command[call.data["color"].upper()]
        if "transition" in call.data:
            changes["transition"] = Command[call.data["transition"].upper()]
        if "brightness_level" in call.data:
            level = call.data["brightness_level"]
            if level > device.steps:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_level",
                    translation_placeholders={
                        "name": device.name,
                        "level": str(level),
                        "steps": str(device.steps),
                    },
                )
            changes["level"] = level
        await device.async_set_assumed(**changes)

    hass.services.async_register(DOMAIN, SERVICE_SET_ASSUMED_STATE, set_assumed_state, schema=SCHEMA)
```

In `coordinator.py` unter `SAVE_DELAY` die Konstante und nach `set_assumed` die Methoden ergänzen:

```python
# Seconds a state correction waits for a running power, LDR or REGION sequence.
ASSUMED_STATE_TIMEOUT = 30
```

```python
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
```

**Step 4: `services.yaml`**

```yaml
set_assumed_state:
  fields:
    device_id:
      required: true
      selector:
        device:
          filter:
            - integration: clt_wortuhr
    power:
      selector:
        boolean:
    color:
      selector:
        select:
          translation_key: color
          options: [red, green, dark_blue, pink, white, light_blue, yellow, rainbow]
    brightness_level:
      # 64 is the highest steps option; the handler checks the steps of the clock.
      selector:
        number:
          min: 1
          max: 64
          mode: box
    transition:
      selector:
        select:
          translation_key: transition
          options: [normal, fade, matrix, slide]
    ldr:
      selector:
        boolean:
    region:
      selector:
        select:
          translation_key: region
          options: [de, de_sw, de_ba, de_sa, ch, ch_x, en, fr, it, nl, es]
```

Für die `translation_key`s `color`, `transition` und `region` in beiden Übersetzungsdateien unter der
obersten Ebene ergänzen (Task 9 zeigt die vollständigen Dateien), dazu unter `exceptions` die Meldungen
für eine beschäftigte Uhr, eine nicht geladene Uhr und eine Helligkeitsstufe über den Stufen der Uhr. Die
Beschreibung des Service sagt, dass die Werte unverändert übernommen werden:

```json
"selector": {
  "color": {
    "options": {
      "red": "Red", "green": "Green", "dark_blue": "Dark blue", "pink": "Pink",
      "white": "White", "light_blue": "Light blue", "yellow": "Yellow", "rainbow": "Rainbow"
    }
  },
  "transition": {
    "options": { "normal": "Normal", "fade": "Fade", "matrix": "Matrix", "slide": "Slide" }
  },
  "region": {
    "options": {
      "de": "DE", "de_sw": "DE SW", "de_ba": "DE BA", "de_sa": "DE SA", "ch": "CH", "ch_x": "CH X",
      "en": "EN", "fr": "FR", "it": "IT", "nl": "NL", "es": "ES"
    }
  }
},
```

```json
"device_busy": { "message": "{name} is busy sending commands. Try again." },
"device_not_loaded": { "message": "{name} is not loaded." },
"invalid_level": { "message": "Brightness level {level} is outside 1..{steps} of {name}." },
```

```json
"description": "Correct what Home Assistant believes the clock shows. The given values are taken as they are. Sends nothing to the clock.",
```

(Deutsch: Rot, Grün, Dunkelblau, Pink, Weiß, Hellblau, Gelb, Regenbogen; Meldungen „{name} sendet
gerade Befehle. Bitte erneut versuchen.“, „{name} ist nicht geladen.“ und „Helligkeitsstufe {level} liegt
außerhalb von 1..{steps} für {name}.“; Beschreibung „Korrigiert, was Home Assistant über die Uhr annimmt.
Die angegebenen Werte werden unverändert übernommen. Sendet nichts an die Uhr.“ Die Regionen heißen in beiden Sprachen wie auf der
Uhr, ihre genaue Bedeutung ist nicht bestätigt. Der Config Flow (Task 16) nutzt den Selector `region`
ebenfalls.)

**Step 5: In `__init__.py` registrieren**

```python
from .services import async_register_services


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up services once for all clocks."""
    async_register_services(hass)
    return True
```

**Step 6: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha -q`
Expected: alle PASS

**Step 7: Commit**

```bash
git add custom_components/clt_wortuhr tests/ha/test_services.py
git commit -m "Add set_assumed_state service"
```

---

### Task 16: Config Flow und Options Flow

**Files:**
- Create: `custom_components/clt_wortuhr/config_flow.py`
- Modify: `custom_components/clt_wortuhr/const.py` (`IDENTIFY_TIMEOUT`, `IDENTIFY_STOP_TIMEOUT`)
- Modify: `custom_components/clt_wortuhr/coordinator.py` (`steps` als `int`)
- Modify: `custom_components/clt_wortuhr/translations/en.json`, `de.json`
- Test: `tests/ha/test_config_flow.py`
- Modify: `tests/ha/test_coordinator.py` (Options wirken nach dem Reload)

**Step 1: Failing Test schreiben**

`tests/ha/test_config_flow.py`:

```python
"""Tests for the config and options flow."""

import asyncio
import json
from pathlib import Path
import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.client import CltConnectionError
from custom_components.clt_wortuhr.config_flow import async_identify
from custom_components.clt_wortuhr.const import (
    CONF_BRIGHTNESS_STEPS,
    CONF_COMMAND_DELAY_MS,
    CONF_INITIAL_LDR,
    CONF_INITIAL_POWER,
    CONF_INITIAL_REGION,
    CONF_KEEP_CONNECTED,
    DOMAIN,
    IDENTIFY_DELAY,
    IDENTIFY_TOGGLES,
)
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, NAME, make_service_info

FLOW = "custom_components.clt_wortuhr.config_flow"
OTHER = "AA:BB:CC:DD:EE:02"
TRANSLATIONS = Path(__file__).parents[2] / "custom_components" / DOMAIN / "translations"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


@pytest.fixture(autouse=True)
def _no_setup():
    with patch("custom_components.clt_wortuhr.async_setup_entry", return_value=True):
        yield


async def _finish(hass: HomeAssistant, flow_id: str) -> dict:
    result = await hass.config_entries.flow.async_configure(flow_id, {"next_step_id": "initial_state"})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        flow_id, {CONF_INITIAL_POWER: False, CONF_INITIAL_LDR: True, CONF_INITIAL_REGION: "ch_x"}
    )


async def test_bluetooth_discovery_strips_line_break(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(name=NAME + "\r\n")
    )
    assert result["description_placeholders"]["name"] == NAME
    (progress,) = hass.config_entries.flow.async_progress()
    assert progress["context"]["title_placeholders"] == {"name": NAME}
    result = await _finish(hass, result["flow_id"])
    assert result["title"] == NAME


async def test_bluetooth_discovery(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "bluetooth_confirm"
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == NAME
    assert result["data"] == {
        "address": ADDRESS,
        CONF_INITIAL_POWER: False,
        CONF_INITIAL_LDR: True,
        CONF_INITIAL_REGION: "CH_X",
    }
    assert result["result"].unique_id == ADDRESS


async def test_initial_state_defaults(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "initial_state"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["data"] == {
        "address": ADDRESS,
        CONF_INITIAL_POWER: True,
        CONF_INITIAL_LDR: False,
        CONF_INITIAL_REGION: "DE",
    }


async def test_identify_returns_to_menu(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(name=NAME + "\r\n")
    )
    with patch(f"{FLOW}.async_identify", AsyncMock()) as identify:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    identify.assert_awaited_once_with(hass, ADDRESS, NAME)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.MENU


async def test_identify_failure_shows_error(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.async_identify", AsyncMock(side_effect=CltConnectionError("x"))):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.MENU
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_interrupted_identify_shows_incomplete(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.async_identify", AsyncMock(side_effect=CltConnectionError("x", sent=1))):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "identify_incomplete"}


async def test_identify_timeout_stops_client(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.send.side_effect = _hang
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    with patch(f"{FLOW}.CltClient", return_value=client), patch(f"{FLOW}.IDENTIFY_TIMEOUT", 0.01):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify"})
    assert result["errors"] == {"base": "cannot_connect"}
    client.stop.assert_awaited_once()


async def _hang(*_args: object, **_kwargs: object) -> None:
    await asyncio.Event().wait()


def _mock_client() -> MagicMock:
    client = MagicMock()
    client.start = AsyncMock()
    client.send = AsyncMock(return_value=True)
    client.stop = AsyncMock()
    return client


async def test_async_identify_toggles_power(hass: HomeAssistant) -> None:
    client = _mock_client()
    with patch(f"{FLOW}.CltClient", return_value=client) as factory:
        await async_identify(hass, ADDRESS, NAME)
    args, kwargs = factory.call_args
    assert args[0] == NAME
    with patch(f"{FLOW}.async_ble_device_from_address", return_value="device") as lookup:
        assert args[1]() == "device"
    lookup.assert_called_once_with(hass, ADDRESS, connectable=True)
    assert kwargs["command_delay"] == IDENTIFY_DELAY
    assert kwargs["keep_connected"] is False
    client.start.assert_awaited_once()
    client.send.assert_awaited_once_with([Command.POWER] * IDENTIFY_TOGGLES)
    client.stop.assert_awaited_once()


async def test_async_identify_stops_client_on_error(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.send.side_effect = CltConnectionError("not in range")
    with patch(f"{FLOW}.CltClient", return_value=client), pytest.raises(CltConnectionError):
        await async_identify(hass, ADDRESS, NAME)
    client.stop.assert_awaited_once()


async def test_async_identify_does_not_wait_forever_for_stop(hass: HomeAssistant) -> None:
    client = _mock_client()
    client.stop.side_effect = _hang
    with patch(f"{FLOW}.CltClient", return_value=client), patch(f"{FLOW}.IDENTIFY_STOP_TIMEOUT", 0.01):
        await async_identify(hass, ADDRESS, NAME)
    client.stop.assert_awaited_once()


async def test_user_flow_lists_clocks(hass: HomeAssistant) -> None:
    other = make_service_info(address="AA:BB:CC:DD:EE:99", name="SomeLamp")
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[make_service_info(), other]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": ADDRESS})
    assert result["type"] is FlowResultType.MENU
    (progress,) = hass.config_entries.flow.async_progress()
    assert progress["context"]["title_placeholders"] == {"name": NAME}
    result = await _finish(hass, result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_aborts_when_clock_was_set_up_meanwhile(hass: HomeAssistant) -> None:
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[make_service_info()]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": ADDRESS})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_user_flow_skips_configured_and_foreign_devices(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    infos = [
        make_service_info(),
        make_service_info(address=OTHER, name="BT22192\r\n"),
        make_service_info(address="AA:BB:CC:DD:EE:99", name="SomeLamp"),
    ]
    with patch(f"{FLOW}.async_discovered_service_info", return_value=infos):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    choices = result["data_schema"].schema["address"].container
    assert choices == {OTHER: f"BT22192 ({OTHER}, -60 dBm)"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"address": OTHER})
    result = await _finish(hass, result["flow_id"])
    assert result["title"] == "BT22192"
    assert result["result"].unique_id == OTHER


async def test_user_flow_no_devices(hass: HomeAssistant) -> None:
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[]):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"


async def test_already_configured(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_second_discovery_aborts_in_progress(hass: HomeAssistant) -> None:
    await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_in_progress"


@pytest.mark.parametrize("language", ["en", "de"])
async def test_flow_translations(hass: HomeAssistant, language: str) -> None:
    config = await async_get_translations(hass, language, "config", {DOMAIN})
    options = await async_get_translations(hass, language, "options", {DOMAIN})
    prefix = f"component.{DOMAIN}"
    for key in (
        "config.abort.already_configured",
        "config.abort.already_in_progress",
        "config.abort.no_devices_found",
        "config.error.cannot_connect",
        "config.error.identify_incomplete",
        "config.step.identify.title",
        "config.step.initial_state.data_description.initial_ldr",
    ):
        assert f"{prefix}.{key}" in config, f"{language}: {key} missing"
    for key in ("options.step.init.title", "options.error.invalid_steps"):
        assert f"{prefix}.{key}" in options, f"{language}: {key} missing"


def _strings(value: object) -> list[str]:
    """All strings of a translation subtree."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    return []


def _placeholders(*texts: str) -> set[str]:
    return {name for text in texts for name in PLACEHOLDER.findall(text)}


def _config_strings(language: str) -> dict:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))["config"]


def _assert_placeholders_passed(result: dict) -> None:
    """The frontend fails on a placeholder the result does not pass (MISSING_VALUE)."""
    passed = set(result.get("description_placeholders") or {})
    for language in ("en", "de"):
        config = _config_strings(language)
        if result["type"] is FlowResultType.ABORT:
            name = result["reason"]
            texts = [config["abort"][name]]
        else:
            name = result["step_id"]
            step = config["step"][name]
            assert not _placeholders(step.get("title", "")), f"{language}: title of {name} has placeholders"
            texts = [*_strings(step), *(config["error"][error] for error in (result.get("errors") or {}).values())]
        missing = _placeholders(*texts) - passed
        assert not missing, f"{language}: {name} does not pass {missing}"


async def test_every_shown_step_passes_its_placeholders(hass: HomeAssistant) -> None:
    configure = hass.config_entries.flow.async_configure
    results = []
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[make_service_info()]):
        results.append(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))
    flow_id = results[-1]["flow_id"]
    results.append(await configure(flow_id, {"address": ADDRESS}))
    for error in (CltConnectionError("x", sent=1), CltConnectionError("x")):
        with patch(f"{FLOW}.async_identify", AsyncMock(side_effect=error)):
            results.append(await configure(flow_id, {"next_step_id": "identify"}))
        results.append(await configure(flow_id, {}))
    with patch(f"{FLOW}.async_identify", AsyncMock()):
        results.append(await configure(flow_id, {"next_step_id": "identify"}))
    results.append(await configure(flow_id, {}))
    results.append(await configure(flow_id, {"next_step_id": "initial_state"}))
    results.append(
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(address=OTHER)
        )
    )
    results.append(
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(address=OTHER)
        )
    )
    configured = "AA:BB:CC:DD:EE:03"
    MockConfigEntry(domain=DOMAIN, unique_id=configured, data={"address": configured}).add_to_hass(hass)
    results.append(
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=make_service_info(address=configured)
        )
    )
    with patch(f"{FLOW}.async_discovered_service_info", return_value=[]):
        results.append(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))

    for result in results:
        _assert_placeholders_passed(result)
    config = _config_strings("en")
    assert {r["step_id"] for r in results if r["type"] is not FlowResultType.ABORT} == set(config["step"])
    assert {r["reason"] for r in results if r["type"] is FlowResultType.ABORT} == set(config["abort"])
    assert {e for r in results for e in (r.get("errors") or {}).values()} == set(config["error"])
    for progress in hass.config_entries.flow.async_progress():
        assert _placeholders(config["flow_title"]) <= set(progress["context"]["title_placeholders"])


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 200, CONF_KEEP_CONNECTED: False}


async def test_options_flow_stores_whole_numbers(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 16.0, CONF_COMMAND_DELAY_MS: 200.0, CONF_KEEP_CONNECTED: True},
    )
    assert entry.options[CONF_BRIGHTNESS_STEPS] == 16
    assert isinstance(entry.options[CONF_BRIGHTNESS_STEPS], int)
    assert entry.options[CONF_COMMAND_DELAY_MS] == 200
    assert isinstance(entry.options[CONF_COMMAND_DELAY_MS], int)


async def test_options_flow_rejects_fractional_steps(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_BRIGHTNESS_STEPS: 3.5, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_BRIGHTNESS_STEPS: "invalid_steps"}
    assert entry.options == {}


@pytest.mark.parametrize(
    "options",
    [
        {CONF_BRIGHTNESS_STEPS: 2, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 65, CONF_COMMAND_DELAY_MS: 150, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 10, CONF_COMMAND_DELAY_MS: 50, CONF_KEEP_CONNECTED: True},
        {CONF_BRIGHTNESS_STEPS: 10, CONF_COMMAND_DELAY_MS: 1500, CONF_KEEP_CONNECTED: True},
    ],
)
async def test_options_flow_rejects_out_of_range(hass: HomeAssistant, options: dict) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, data={"address": ADDRESS})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(result["flow_id"], options)
```

In `tests/ha/test_coordinator.py` `CONF_BRIGHTNESS_STEPS` mit importieren und nach
`test_options_reach_the_client` ergänzen:

```python
async def test_options_flow_reloads_with_new_options(
    hass: HomeAssistant, fake_clients: list[FakeClient]
) -> None:
    entry = await _setup(hass, {})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_BRIGHTNESS_STEPS: 16, CONF_COMMAND_DELAY_MS: 300, CONF_KEEP_CONNECTED: False},
        )
        await hass.async_block_till_done()
    assert fake_clients[0].stopped
    client = fake_clients[-1]
    assert client is not fake_clients[0]
    assert client.command_delay == 0.3
    assert client.keep_connected is False
    # NumberSelector returns floats; the level planning needs an int.
    assert entry.runtime_data.steps == 16
    assert isinstance(entry.runtime_data.steps, int)
```

Der Reload kommt vom Update-Listener in `__init__.py` (Task 11). `OptionsFlowWithReload` gibt es erst
seit HA 2025.8 und darf nicht zusammen mit einem Update-Listener laufen; die Integration unterstützt
HA ab 2025.3, deshalb bleibt es beim Listener.

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_config_flow.py tests/ha/test_coordinator.py -q`
Expected: FAIL (`ImportError: cannot import name 'async_identify'` beim Sammeln von
`test_config_flow.py`; `test_options_flow_reloads_with_new_options` mit `UnknownHandler`)

Die Tests mit hängendem `send` bzw. `stop` setzen die Zeitgrenzen herunter. Fehlt die Begrenzung,
hängen sie; `--timeout=10` macht daraus einen Fehlschlag.

**Step 3: `config_flow.py`**

```python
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
```

Der beworbene Name trägt beim echten Modul ein angehängtes CR/LF (`BT22191\r\n`). `_display_name`
entfernt es für Titel, Platzhalter, Namensprüfung und den Namen des Identify-Clients.

Die Befehlspause ist auf 1000 ms begrenzt: LDR- und REGION-Folgen brauchen mehrere Drücke, jeder
innerhalb von ~1,5 s nach dem vorigen. Mindestens 3 Helligkeitsstufen, weil Stufe 1 die Buchstaben
ausschaltet und HA-Helligkeit auf 2..steps abgebildet wird.

Die Region steht in der Auswahl kleingeschrieben (`ch_x`, passend zu `selector.region` aus Task 15) und
wird großgeschrieben gespeichert (`CH_X`), so wie `ClockState.region` sie erwartet.

Identify ist begrenzt: Verbindung und Senden dürfen zusammen `IDENTIFY_TIMEOUT` Sekunden dauern,
das Trennen danach `IDENTIFY_STOP_TIMEOUT`. Eine Zeitüberschreitung beim Senden meldet
`cannot_connect`, ein hängendes `stop()` wird nur protokolliert. Bricht die Folge ab, nachdem schon
Drücke gesendet waren (`err.sent > 0`), meldet der Flow `identify_incomplete`: Die Uhr kann dann aus
sein, und der Schritt `initial_state` erinnert daran.

`NumberSelector` liefert `float`. Der Options Flow speichert deshalb ganze Zahlen und lehnt eine
gebrochene Stufenzahl (`3.5`) mit `invalid_steps` ab. Den Bereich prüft schon der Selector.

**Step 4: Konstanten in `const.py`**

Unter `IDENTIFY_DELAY` ergänzen:

```python
# Seconds the identify sequence may take, including the connection, and the
# disconnect afterwards.
IDENTIFY_TIMEOUT: Final = 30
IDENTIFY_STOP_TIMEOUT: Final = 10
```

**Step 5: Übersetzungen**

In beiden Dateien unter `config` bzw. `options` ändern und ergänzen (Task 9 zeigt die vollständigen
Dateien). Englisch:

```json
"identify": "Identify (the clock toggles on and off four times)",
```

```json
"identify": {
  "title": "Identify",
  "description": "The clock toggles on and off four times. Submit to return."
},
```

```json
"description": "The clock cannot report its state. Tell Home Assistant what it shows right now. If you used Identify, check whether the clock is on.",
```

```json
"error": {
  "cannot_connect": "Could not connect to the clock.",
  "identify_incomplete": "Identify was interrupted. The clock may have been switched; check whether it is on."
},
"abort": {
  "already_configured": "This clock is already set up.",
  "already_in_progress": "Setup of this clock is already in progress.",
  "no_devices_found": "No CLT clock found. Check that it is powered and within Bluetooth range, then try again."
}
```

Unter `options.step.init` `"title": "Settings"` und unter `options`:

```json
"error": { "invalid_steps": "Enter a whole number." }
```

(Deutsch: Menüpunkt „Identifizieren (die Uhr schaltet viermal zwischen an und aus um)“, Beschreibung „Die Uhr
schaltet viermal zwischen an und aus um. Absenden, um zurückzukehren.“; an die Beschreibung von `initial_state` „Wenn du Identifizieren benutzt
hast, prüfe, ob die Uhr an ist.“ anhängen; „Identifizieren wurde unterbrochen. Die Uhr wurde
möglicherweise umgeschaltet; prüfe, ob sie an ist.“, „Die Einrichtung dieser Uhr läuft bereits.“,
Titel „Einstellungen“, „Bitte eine ganze Zahl eingeben.“) `test_flow_translations` prüft die Schlüssel in
beiden Sprachen.

**Step 6: `coordinator.py` – Stufenzahl als `int`**

Optionen, die nicht aus dem Options Flow stammen, können `float` enthalten. In `CltDevice.__init__`
die Zeile für `self.steps` ersetzen:

```python
        # The options flow stores numbers as float (NumberSelector).
        self.steps: int = int(entry.options.get(CONF_BRIGHTNESS_STEPS, DEFAULT_BRIGHTNESS_STEPS))
```

Die Befehlspause wird ohnehin durch 1000 geteilt.

**Step 7: Tests laufen lassen**

Run: `.\tools\run-tests.ps1 tests/ha/test_config_flow.py tests/ha/test_coordinator.py -q`
Expected: alle PASS

**Step 8: Gesamtlauf**

Run: `.\tools\run-tests.ps1 -q`
Expected: alle PASS

**Step 9: Commit**

```bash
git add custom_components/clt_wortuhr tests/ha/test_config_flow.py tests/ha/test_coordinator.py
git commit -m "Add config flow with discovery, identify and options"
```

---

### Task 17: Diagnose

**Files:**
- Create: `custom_components/clt_wortuhr/diagnostics.py`
- Test: `tests/ha/test_diagnostics.py`

**Step 1: Failing Test schreiben**

```python
"""Tests for diagnostics."""

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr.diagnostics import async_get_config_entry_diagnostics
from custom_components.clt_wortuhr.protocol import Command

from .conftest import ADDRESS, FakeClient


async def test_diagnostics_redacts_address(
    hass: HomeAssistant, setup_entry: MockConfigEntry, fake_clients: list[FakeClient]
) -> None:
    fake_clients[0].history.append((1.0, "POWER"))
    result = await async_get_config_entry_diagnostics(hass, setup_entry)
    assert ADDRESS not in str(result)
    assert result["state"]["power"] is True
    assert result["state"]["region"] == "DE"
    assert result["history"] == [{"time": 1.0, "command": "POWER"}]
    assert result["connected"] is True
    assert result["loaded"] is True


async def test_diagnostics_of_unloaded_entry(
    hass: HomeAssistant, setup_entry: MockConfigEntry
) -> None:
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    result = await async_get_config_entry_diagnostics(hass, setup_entry)
    assert ADDRESS not in str(result)
    assert result["loaded"] is False
    assert result["entry"]["data"]["initial_region"] == "DE"
    assert "state" not in result
```

**Step 2: Test laufen lassen** → FAIL (`ModuleNotFoundError`)

Run: `.\tools\run-tests.ps1 tests/ha/test_diagnostics.py -q`

**Step 3: `diagnostics.py`**

```python
"""Diagnostics for CLT clocks."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import CltConfigEntry

TO_REDACT = {"address", "unique_id"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: CltConfigEntry) -> dict[str, Any]:
    """Return diagnostics for one clock."""
    redacted = async_redact_data(
        {"unique_id": entry.unique_id, "data": dict(entry.data), "options": dict(entry.options)},
        TO_REDACT,
    )
    # An unloaded entry (setup failed or not yet retried) has no runtime data.
    device = getattr(entry, "runtime_data", None)
    if device is None:
        return {"entry": redacted, "loaded": False}
    return {
        "entry": redacted,
        "loaded": True,
        "state": device.state.to_dict(),
        "steps": device.steps,
        "keep_connected": device.keep_connected,
        "connected": device.client.connected,
        "rssi": device.rssi,
        "history": [{"time": t, "command": c} for t, c in device.client.history],
    }
```

**Step 4: Tests laufen lassen** → PASS

**Step 5: Commit**

```bash
git add custom_components/clt_wortuhr/diagnostics.py tests/ha/test_diagnostics.py
git commit -m "Add diagnostics"
```

---

# Phase 3: Dashboard-Karten

Für alle Tasks dieser Phase gilt: ui-taste-skill anwenden. Arbeitsverzeichnis `frontend/` (Windows, npm).

### Task 18: Frontend-Gerüst

**Files:**
- Create: `frontend/package.json`, `frontend/tsconfig.json`, `frontend/rollup.config.mjs`
- Create: `frontend/src/types.ts`, `frontend/src/model.ts`

**Step 1: Projekt anlegen**

```powershell
New-Item -ItemType Directory -Force frontend/src | Out-Null
Set-Location frontend
npm init -y
npm install lit
npm install -D typescript@^6 rollup @rollup/plugin-typescript @rollup/plugin-node-resolve @rollup/plugin-terser tslib
```

TypeScript bleibt auf 6.x: TypeScript 7 (nativer Compiler) hat keine JS-API mehr,
`@rollup/plugin-typescript` bricht damit beim Laden ab.

In `package.json` setzen: `"private": true`, `"type": "module"`, `"version": "0.1.0"` (wie im Manifest;
die Karten lesen ihre Version beim Bauen aus `manifest.json`) und

```json
"scripts": {
  "build": "rollup -c",
  "watch": "rollup -c -w",
  "lint": "tsc --noEmit",
  "test": "node --test \"test/*.test.mjs\""
}
```

**Step 2: `tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2021",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "lib": ["ES2021", "DOM", "DOM.Iterable"],
    "strict": true,
    "useDefineForClassFields": false,
    "skipLibCheck": true,
    "noEmit": true
  },
  "include": ["src"]
}
```

**Step 3: `rollup.config.mjs`**

```js
import resolve from "@rollup/plugin-node-resolve";
import typescript from "@rollup/plugin-typescript";
import terser from "@rollup/plugin-terser";
import { readFileSync } from "node:fs";

// The card version comes from the integration manifest, so the two cannot drift apart.
const manifest = JSON.parse(
  readFileSync(new URL("../custom_components/clt_wortuhr/manifest.json", import.meta.url), "utf8"),
);

/** Replaces __CARD_VERSION__ in the sources with the manifest version. */
function cardVersion() {
  return {
    name: "card-version",
    transform(code) {
      if (!code.includes("__CARD_VERSION__")) return null;
      return { code: code.replaceAll("__CARD_VERSION__", JSON.stringify(manifest.version)), map: null };
    },
  };
}

export default {
  input: "src/index.ts",
  output: {
    file: "../custom_components/clt_wortuhr/www/clt-wortuhr-cards.js",
    format: "es",
  },
  plugins: [resolve(), typescript({ noEmit: false, outDir: undefined }), cardVersion(), terser()],
};
```

**Step 4: `src/types.ts`**

```ts
export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, any>;
}

export interface HassEntityRegistryEntry {
  entity_id: string;
  device_id?: string | null;
  platform?: string;
  translation_key?: string | null;
}

export interface HassDevice {
  id: string;
  name?: string | null;
  name_by_user?: string | null;
}

export type LocalizeFunc = (key: string, values?: Record<string, unknown>) => string;

export interface HomeAssistant {
  states: Record<string, HassEntity>;
  entities: Record<string, HassEntityRegistryEntry>;
  devices: Record<string, HassDevice>;
  language: string;
  themes?: unknown;
  localize: LocalizeFunc;
  /** Loads backend translations of a category; resolves to a localize function that knows them. */
  loadBackendTranslation?(category: string, integration?: string | string[], configFlow?: boolean): Promise<LocalizeFunc>;
  callService(
    domain: string,
    service: string,
    data?: Record<string, unknown>,
    target?: Record<string, unknown>,
    notifyOnError?: boolean,
    returnResponse?: boolean,
  ): Promise<unknown>;
}

export interface CardConfig {
  type: string;
  device_id?: string;
  name?: string;
  show_time?: boolean;
}
```

**Step 5: `src/model.ts`**

```ts
import type { HassEntity, HomeAssistant, LocalizeFunc } from "./types";

/** Replaced by the version from manifest.json when rollup builds the bundle. */
declare const __CARD_VERSION__: string;

export const DOMAIN = "clt_wortuhr";
export const CARD_VERSION = __CARD_VERSION__;

export interface ClockColor {
  key: string;
  css: string;
  hs?: [number, number];
}

export const COLORS: ClockColor[] = [
  { key: "red", css: "#e53935", hs: [0, 100] },
  { key: "green", css: "#43a047", hs: [120, 100] },
  { key: "dark_blue", css: "#3949ab", hs: [240, 100] },
  { key: "pink", css: "#d81b60", hs: [320, 100] },
  { key: "white", css: "#f5f5f5", hs: [0, 0] },
  { key: "light_blue", css: "#29b6f6", hs: [200, 100] },
  { key: "yellow", css: "#fdd835", hs: [60, 100] },
  {
    key: "rainbow",
    css: "conic-gradient(#e53935, #fdd835, #43a047, #29b6f6, #3949ab, #d81b60, #e53935)",
  },
];

export const TRANSITIONS = ["normal", "fade", "matrix", "slide"] as const;

/** Label of a transition option: "fade" -> "Fade". */
export function transitionLabel(option: string): string {
  return option[0].toUpperCase() + option.slice(1);
}

/** Options of the region select, in the order the clock cycles through them. */
export const REGIONS = ["de", "de_sw", "de_ba", "de_sa", "ch", "ch_x", "en", "fr", "it", "nl", "es"] as const;

/** Label as the clock shows it: "de_sw" -> "DE SW". */
export function regionLabel(option: string): string {
  return option.toUpperCase().replace("_", " ");
}

export interface ClockEntities {
  light?: string;
  transition?: string;
  region?: string;
  ldr?: string;
  /** Button entities by translation key, e.g. seconds, time, hour_plus. */
  buttons: Record<string, string>;
}

/** Find the entities of one clock through the entity registry. */
export function findEntities(hass: HomeAssistant, deviceId: string | undefined): ClockEntities {
  const result: ClockEntities = { buttons: {} };
  if (!deviceId) return result;
  for (const entry of Object.values(hass.entities)) {
    if (entry.platform !== DOMAIN || entry.device_id !== deviceId) continue;
    const domain = entry.entity_id.split(".")[0];
    const key = entry.translation_key ?? "";
    if (domain === "light") result.light = entry.entity_id;
    else if (domain === "select" && key === "transition") result.transition = entry.entity_id;
    else if (domain === "select" && key === "region") result.region = entry.entity_id;
    else if (domain === "switch" && key === "ldr") result.ldr = entry.entity_id;
    else if (domain === "button" && key) result.buttons[key] = entry.entity_id;
  }
  return result;
}

/** Caches findEntities per entity registry object and device. */
export class EntityCache {
  private _entities?: HomeAssistant["entities"];
  private _deviceId?: string;
  private _result: ClockEntities = { buttons: {} };

  get(hass: HomeAssistant, deviceId: string | undefined): ClockEntities {
    if (hass.entities !== this._entities || deviceId !== this._deviceId) {
      this._entities = hass.entities;
      this._deviceId = deviceId;
      this._result = findEntities(hass, deviceId);
    }
    return this._result;
  }
}

/** Buttons the integration makes unavailable while the light sensor sets the brightness. */
export const MANUAL_ONLY_BUTTONS = ["brighter", "darker"] as const;

/** Entities whose state the remote card shows, for hassChanged. */
export function remoteEntities(ents: ClockEntities): Array<string | undefined> {
  return [ents.light, ents.transition, ents.region, ents.ldr, ...MANUAL_ONLY_BUTTONS.map((key) => ents.buttons[key])];
}

/** True when the key of a button entity cannot be pressed: the entity is missing or unavailable. */
export function buttonDisabled(hass: HomeAssistant, entityId: string | undefined): boolean {
  return !entityId || hass.states[entityId]?.state === "unavailable";
}

/** True when a hass update matters to a card that shows the given entities. */
export function hassChanged(
  old: HomeAssistant | undefined,
  hass: HomeAssistant | undefined,
  entityIds: Array<string | undefined>,
): boolean {
  if (!old || !hass) return true;
  if (
    old.entities !== hass.entities ||
    old.devices !== hass.devices ||
    old.language !== hass.language ||
    old.themes !== hass.themes
  ) {
    return true;
  }
  return entityIds.some((id) => id !== undefined && old.states[id] !== hass.states[id]);
}

export function firstClockDevice(hass: HomeAssistant): string | undefined {
  return Object.values(hass.entities ?? {}).find((e) => e.platform === DOMAIN && e.device_id)?.device_id ?? undefined;
}

export function deviceName(hass: HomeAssistant, deviceId?: string): string {
  const device = deviceId ? hass.devices[deviceId] : undefined;
  return device?.name_by_user || device?.name || "CLT Wortuhr";
}

export function colorOf(light?: HassEntity): ClockColor | undefined {
  const key = light?.attributes.clock_color;
  return COLORS.find((c) => c.key === key);
}

/** UI accent from the clock color, slightly desaturated. None for white and rainbow. */
export function accentOf(color?: ClockColor): string | undefined {
  if (!color?.hs || color.hs[1] === 0) return undefined;
  return `hsl(${color.hs[0]} ${Math.round(color.hs[1] * 0.7)}% 55%)`;
}

export function isAvailable(entity?: HassEntity): boolean {
  return !!entity && entity.state !== "unavailable";
}

interface ServiceError {
  message?: string;
  translation_domain?: string;
  translation_key?: string;
  translation_placeholders?: Record<string, unknown>;
}

/**
 * Message for a failed service call: translated exception, raw message, generic text.
 * loaded is the localize function from loadBackendTranslation; it is asked when hass.localize
 * does not know the exception yet.
 */
export function errorText(hass: HomeAssistant | undefined, err: unknown, loaded?: LocalizeFunc): string {
  const e = (err ?? {}) as ServiceError;
  if (e.translation_key) {
    const key = `component.${e.translation_domain ?? DOMAIN}.exceptions.${e.translation_key}.message`;
    for (const localize of [hass?.localize, loaded]) {
      const text = localize?.(key, e.translation_placeholders);
      if (text) return text;
    }
  }
  return e.message || t(hass, "error_unknown");
}

/**
 * Error texts of one card. The frontend loads exception translations only on request,
 * so the first error loads those of the integration; later errors reuse the result.
 */
export class ErrorTexts {
  private _loaded?: Promise<LocalizeFunc | undefined>;

  async text(hass: HomeAssistant | undefined, err: unknown): Promise<string> {
    if (hass?.loadBackendTranslation && !this._loaded) {
      this._loaded = hass.loadBackendTranslation("exceptions", DOMAIN).catch(() => undefined);
    }
    return errorText(hass, err, await this._loaded);
  }
}

const TEXT: Record<string, Record<string, string>> = {
  de: {
    choose_device: "Im Karteneditor eine Uhr wählen.",
    no_entities: "Keine Entitäten zu dieser Uhr gefunden. Im Karteneditor eine andere Uhr wählen.",
    unavailable: "Nicht erreichbar",
    assumed: "angenommen",
    assumed_state: "angenommener Zustand",
    assumed_hint: "Die Uhr meldet keinen Zustand. Abweichungen über das Menü abgleichen.",
    sync: "Zustand abgleichen",
    sync_hint: "Korrigiert nur, was Home Assistant annimmt. Es wird nichts gesendet.",
    save: "Übernehmen",
    on: "An",
    power: "Ein/Aus",
    brighter: "Heller",
    darker: "Dunkler",
    ldr: "Lichtsensor (automatisch)",
    seconds: "Sekunden",
    seconds_hint: "Zeigt kurz die Sekunden",
    color: "Farbe",
    transition: "Übergang",
    level: "Helligkeitsstufe",
    region: "Region",
    mode: "Mode",
    mode_hint: "Öffnet das Einstellungsmenü der Uhr, Zeit schließt es",
    time: "Zeit",
    hour: "Std",
    minute: "Min",
    device: "Uhr",
    name: "Name (optional)",
    name_helper: "Leer lassen, um den Gerätenamen zu zeigen.",
    show_time: "Tasten zum Stellen der Uhrzeit zeigen",
    unchanged: "unverändert",
    off: "Aus",
    open_remote: "Fernbedienung öffnen",
    close: "Schließen",
    error_unknown: "Befehl fehlgeschlagen.",
    color_red: "Rot",
    color_green: "Grün",
    color_dark_blue: "Dunkelblau",
    color_pink: "Pink",
    color_white: "Weiß",
    color_light_blue: "Hellblau",
    color_yellow: "Gelb",
    color_rainbow: "Regenbogen",
  },
  en: {
    choose_device: "Choose a clock in the card editor.",
    no_entities: "No entities found for this clock. Choose another clock in the card editor.",
    unavailable: "Unavailable",
    assumed: "assumed",
    assumed_state: "assumed state",
    assumed_hint: "The clock reports no state. Correct differences from the menu.",
    sync: "Correct state",
    sync_hint: "Only corrects what Home Assistant assumes. Nothing is sent.",
    save: "Apply",
    on: "On",
    power: "Power",
    brighter: "Brighter",
    darker: "Darker",
    ldr: "Light sensor (automatic)",
    seconds: "Seconds",
    seconds_hint: "Shows the seconds briefly",
    color: "Color",
    transition: "Transition",
    level: "Brightness level",
    region: "Region",
    mode: "Mode",
    mode_hint: "Opens the clock's settings menu, Time closes it",
    time: "Time",
    hour: "Hr",
    minute: "Min",
    device: "Clock",
    name: "Name (optional)",
    name_helper: "Leave empty to show the device name.",
    show_time: "Show time setting keys",
    unchanged: "unchanged",
    off: "Off",
    open_remote: "Open remote",
    close: "Close",
    error_unknown: "Command failed.",
    color_red: "Red",
    color_green: "Green",
    color_dark_blue: "Dark blue",
    color_pink: "Pink",
    color_white: "White",
    color_light_blue: "Light blue",
    color_yellow: "Yellow",
    color_rainbow: "Rainbow",
  },
};

export function t(hass: HomeAssistant | undefined, key: string): string {
  const lang = hass?.language?.startsWith("de") ? "de" : "en";
  return TEXT[lang][key] ?? key;
}
```

**Step 6: Commit** (nach Task 19, sobald der Build durchläuft)

---

### Task 19: Fernbedienungskarte

**Files:**
- Create: `frontend/src/remote-card.ts`
- Create: `frontend/src/index.ts`
- Create: `frontend/test/model.test.mjs`

**Step 1: `src/remote-card.ts`**

```ts
import { LitElement, css, html, noChange, nothing, type PropertyValues } from "lit";
import { live } from "lit/directives/live.js";
import type { CardConfig, HomeAssistant } from "./types";
import {
  COLORS,
  DOMAIN,
  EntityCache,
  ErrorTexts,
  REGIONS,
  TRANSITIONS,
  type ClockEntities,
  accentOf,
  buttonDisabled,
  colorOf,
  deviceName,
  firstClockDevice,
  hassChanged,
  isAvailable,
  regionLabel,
  remoteEntities,
  t,
  transitionLabel,
} from "./model";

const ERROR_TIMEOUT_MS = 6000;

interface KeyOptions {
  /** Visible text; icon keys use label instead. */
  text?: string;
  icon?: string;
  /** Accessible name for icon keys, tooltip for all keys. */
  label?: string;
  /** Toggle state: sets the active look and aria-pressed. */
  pressed?: boolean;
  /** The entity behind the key does not exist or is unavailable. */
  disabled?: boolean;
  extraClass?: string;
  run: () => void;
}

export class CltWortuhrRemoteCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _syncOpen: { state: true },
    _busy: { state: true },
    _error: { state: true },
  };

  hass?: HomeAssistant;
  private _config?: CardConfig;
  private _syncOpen = false;
  /** Keys whose service call is still running. */
  private _busy: ReadonlySet<string> = new Set();
  private _error?: string;
  private _errorTimer?: number;
  private _errorTexts = new ErrorTexts();
  private _lookup = new EntityCache();

  static getConfigElement(): HTMLElement {
    return document.createElement("clt-wortuhr-card-editor");
  }

  static getStubConfig(hass: HomeAssistant): Partial<CardConfig> {
    const deviceId = firstClockDevice(hass);
    return deviceId ? { device_id: deviceId, show_time: true } : { show_time: true };
  }

  setConfig(config: CardConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    if (config.device_id !== undefined && typeof config.device_id !== "string") {
      throw new Error("device_id must be a string");
    }
    if (config.name !== undefined && typeof config.name !== "string") throw new Error("name must be a string");
    if (config.show_time !== undefined && typeof config.show_time !== "boolean") {
      throw new Error("show_time must be true or false");
    }
    this._config = { show_time: true, ...config };
  }

  getCardSize(): number {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  disconnectedCallback(): void {
    window.clearTimeout(this._errorTimer);
    this._error = undefined;
    super.disconnectedCallback();
  }

  /** Entities of the configured clock, cached per entity registry and device. */
  private _entities(): ClockEntities {
    return this._lookup.get(this.hass!, this._config?.device_id);
  }

  /** Render only when the config, the card's own state or one of the clock's entities changed. */
  protected shouldUpdate(changed: PropertyValues): boolean {
    if (!changed.has("hass") || changed.size > 1) return true;
    if (!this.hass) return true;
    return hassChanged(changed.get("hass") as HomeAssistant | undefined, this.hass, remoteEntities(this._entities()));
  }

  /** The value binding runs before the options exist on first render; set it again afterwards. */
  protected updated(): void {
    const select = this.renderRoot.querySelector<HTMLSelectElement>("select.region");
    const region = this.hass ? this._entities().region : undefined;
    if (!select || !region || this._busy.has("region")) return;
    const value = this.hass?.states[region]?.state ?? "";
    if (select.value !== value && (value === "" || [...select.options].some((o) => o.value === value))) {
      select.value = value;
    }
  }

  /** Call a service for one key: the key is busy until HA answers, errors show inline. */
  private async _run(key: string, domain: string, service: string, data: Record<string, unknown>): Promise<boolean> {
    if (!this.hass || this._busy.has(key)) return false;
    this._busy = new Set(this._busy).add(key);
    try {
      await this.hass.callService(domain, service, data, undefined, false);
      return true;
    } catch (err) {
      await this._showError(err);
      return false;
    } finally {
      const next = new Set(this._busy);
      next.delete(key);
      this._busy = next;
    }
  }

  private async _showError(err: unknown): Promise<void> {
    this._error = await this._errorTexts.text(this.hass, err);
    window.clearTimeout(this._errorTimer);
    this._errorTimer = window.setTimeout(() => (this._error = undefined), ERROR_TIMEOUT_MS);
  }

  private _press(key: string): void {
    const entityId = this._entities().buttons[key];
    if (entityId) this._run(key, "button", "press", { entity_id: entityId });
  }

  /** One key. Busy keys stay focusable (aria-disabled), missing or unavailable entities disable the key. */
  private _key(id: string, o: KeyOptions) {
    const busy = this._busy.has(id);
    const classes = [
      "key",
      o.text !== undefined ? "text" : "",
      o.pressed ? "active" : "",
      busy ? "busy" : "",
      o.extraClass ?? "",
    ].join(" ");
    return html`<button
      class=${classes}
      ?disabled=${!!o.disabled}
      aria-disabled=${busy ? "true" : "false"}
      aria-label=${o.text === undefined && o.label ? o.label : nothing}
      aria-pressed=${o.pressed === undefined ? nothing : o.pressed ? "true" : "false"}
      title=${o.label ?? nothing}
      @click=${o.run}
    >
      ${o.icon ? html`<ha-icon icon=${o.icon}></ha-icon>` : o.text}
    </button>`;
  }

  /** Key that presses one button entity of the clock, disabled while the entity is unavailable. */
  private _button(ents: ClockEntities, key: string, o: Omit<KeyOptions, "run" | "disabled">) {
    return this._key(key, {
      ...o,
      disabled: buttonDisabled(this.hass!, ents.buttons[key]),
      run: () => this._press(key),
    });
  }

  private _empty(text: string) {
    return html`<ha-card>
      <div class="empty">
        <span class="empty-icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span>${text}</span>
      </div>
    </ha-card>`;
  }

  protected render() {
    if (!this.hass || !this._config) return nothing;
    if (!this._config.device_id) return this._empty(t(this.hass, "choose_device"));
    const ents = this._entities();
    const lightId = ents.light;
    if (!lightId) return this._empty(t(this.hass, "no_entities"));
    const hass = this.hass;
    const light = hass.states[lightId];
    const available = isAvailable(light);
    const on = light?.state === "on";
    const assumed = !!light?.attributes.assumed_state;
    const active = colorOf(light);
    const accent = accentOf(active);
    const transition = ents.transition ? hass.states[ents.transition]?.state : undefined;
    const ldrOn = ents.ldr ? hass.states[ents.ldr]?.state === "on" : false;
    const region = ents.region ? hass.states[ents.region]?.state : undefined;
    const level: number | null = light?.attributes.brightness_level ?? null;
    const steps: number = light?.attributes.brightness_steps ?? 10;
    const name = this._config.name || deviceName(hass, this._config.device_id);
    const regionBusy = this._busy.has("region");

    return html`
      <ha-card>
        <div class="card" style=${accent ? `--clt-accent:${accent}` : ""}>
          <div class="header">
            <span class="dot ${available ? "ok" : ""}"></span>
            <span class="name">${name}</span>
            ${available && assumed
              ? html`<span class="assumed" title=${t(hass, "assumed_hint")} aria-describedby="assumed-hint"
                    >${t(hass, "assumed")}</span
                  ><span id="assumed-hint" class="sr-only">${t(hass, "assumed_hint")}</span>`
              : nothing}
            <button
              class="icon-btn"
              title=${t(hass, "sync")}
              aria-label=${t(hass, "sync")}
              aria-expanded=${this._syncOpen ? "true" : "false"}
              @click=${() => (this._syncOpen = !this._syncOpen)}
            >
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          ${available
            ? nothing
            : html`<p class="line status"><ha-icon icon="mdi:bluetooth-off"></ha-icon>${t(hass, "unavailable")}</p>`}
          ${this._syncOpen ? this._renderSync(on, active?.key, level, transition, ldrOn, region, steps) : nothing}
          <div class="body ${available ? "" : "disabled"}" ?inert=${!available}>
            <div class="row four">
              ${this._config.show_time
                ? this._button(ents, "time", { icon: "mdi:clock-outline", label: t(hass, "time") })
                : html`<span></span>`}
              <select
                class="key text region ${regionBusy ? "busy" : ""}"
                ?disabled=${!ents.region}
                aria-disabled=${regionBusy ? "true" : "false"}
                title=${t(hass, "region")}
                aria-label=${t(hass, "region")}
                .value=${regionBusy ? noChange : live(region ?? "")}
                @change=${(ev: Event) =>
                  ents.region &&
                  this._run("region", "select", "select_option", {
                    entity_id: ents.region,
                    option: (ev.target as HTMLSelectElement).value,
                  })}
              >
                <option value="" hidden ?selected=${!region}></option>
                ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
              </select>
              ${this._button(ents, "seconds", { text: t(hass, "seconds"), label: t(hass, "seconds_hint") })}
              ${this._key("power", {
                icon: "mdi:power",
                label: t(hass, "power"),
                pressed: on,
                extraClass: "power",
                run: () => this._run("power", "light", on ? "turn_off" : "turn_on", { entity_id: lightId }),
              })}
            </div>

            <div class="panel colors">
              ${COLORS.map((c) => {
                const id = `color_${c.key}`;
                const busy = this._busy.has(id);
                const selected = active?.key === c.key;
                return html`<button
                  class="swatch ${selected ? "selected" : ""} ${busy ? "busy" : ""}"
                  style="background:${c.css}"
                  aria-disabled=${busy ? "true" : "false"}
                  aria-label=${t(hass, id)}
                  aria-pressed=${selected ? "true" : "false"}
                  title=${t(hass, id)}
                  @click=${() =>
                    this._run(
                      id,
                      "light",
                      "turn_on",
                      c.hs ? { entity_id: lightId, hs_color: c.hs } : { entity_id: lightId, effect: "rainbow" },
                    )}
                ></button>`;
              })}
            </div>

            <div class="panel row four">
              ${TRANSITIONS.map((option) =>
                this._key(`transition_${option}`, {
                  text: transitionLabel(option),
                  pressed: transition === option,
                  disabled: !ents.transition,
                  run: () =>
                    ents.transition &&
                    this._run(`transition_${option}`, "select", "select_option", {
                      entity_id: ents.transition,
                      option,
                    }),
                }),
              )}
            </div>

            <div class="row bottom ${this._config.show_time ? "" : "no-time"}">
              ${this._config.show_time
                ? html`<div class="panel grid2">
                    ${this._button(ents, "hour_plus", { text: `${t(hass, "hour")} +` })}
                    ${this._button(ents, "minute_plus", { text: `${t(hass, "minute")} +` })}
                    ${this._button(ents, "hour_minus", { text: `${t(hass, "hour")} −` })}
                    ${this._button(ents, "minute_minus", { text: `${t(hass, "minute")} −` })}
                  </div>`
                : nothing}
              <div class="panel stack">
                ${this._button(ents, "brighter", { icon: "mdi:brightness-7", label: t(hass, "brighter") })}
                ${this._button(ents, "darker", { icon: "mdi:brightness-5", label: t(hass, "darker") })}
              </div>
              <div class="panel stack">
                ${this._key("ldr", {
                  text: "LDR",
                  label: t(hass, "ldr"),
                  pressed: ldrOn,
                  disabled: !ents.ldr,
                  run: () => ents.ldr && this._run("ldr", "switch", "toggle", { entity_id: ents.ldr }),
                })}
                ${this._button(ents, "mode", { text: t(hass, "mode"), label: t(hass, "mode_hint") })}
              </div>
            </div>

            <div
              class="level"
              role="meter"
              aria-label=${t(hass, "level")}
              aria-valuemin="0"
              aria-valuemax=${steps}
              aria-valuenow=${level ?? 0}
              title="${level ?? "?"}/${steps}"
            >
              <div class="level-fill" style="transform:scaleX(${level ? level / steps : 0})"></div>
            </div>
          </div>
          <p class="line error ${this._error ? "shown" : ""}" role="status" aria-live="polite">${this._error
              ? html`<ha-icon icon="mdi:alert-circle-outline"></ha-icon>${this._error}`
              : nothing}</p>
        </div>
      </ha-card>
    `;
  }

  private _renderSync(
    on: boolean,
    color: string | undefined,
    level: number | null,
    transition: string | undefined,
    ldr: boolean,
    region: string | undefined,
    steps: number,
  ) {
    const submit = async (ev: Event) => {
      ev.preventDefault();
      const data = new FormData(ev.target as HTMLFormElement);
      const payload: Record<string, unknown> = {
        device_id: this._config!.device_id,
        power: data.get("power") === "on",
        ldr: data.get("ldr") === "on",
      };
      for (const key of ["region", "color", "transition"]) {
        const value = data.get(key);
        if (value) payload[key] = value;
      }
      const lvl = Number(data.get("level"));
      if (lvl >= 1) payload.brightness_level = lvl;
      if (await this._run("sync", DOMAIN, "set_assumed_state", payload)) this._syncOpen = false;
    };
    const unchanged = html`<option value="">${t(this.hass, "unchanged")}</option>`;
    return html`
      <form class="sync" @submit=${submit}>
        <p class="muted">${t(this.hass, "sync_hint")}</p>
        <label class="check"><input type="checkbox" name="power" ?checked=${on} /> ${t(this.hass, "on")}</label>
        <label class="check"><input type="checkbox" name="ldr" ?checked=${ldr} /> ${t(this.hass, "ldr")}</label>
        <label class="field"
          >${t(this.hass, "region")}
          <select name="region">
            ${unchanged}
            ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "color")}
          <select name="color">
            ${unchanged}
            ${COLORS.map(
              (c) => html`<option value=${c.key} ?selected=${c.key === color}>${t(this.hass, `color_${c.key}`)}</option>`,
            )}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "transition")}
          <select name="transition">
            ${unchanged}
            ${TRANSITIONS.map(
              (o) => html`<option value=${o} ?selected=${o === transition}>${transitionLabel(o)}</option>`,
            )}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "level")}
          <input type="number" name="level" min="1" max=${steps} .value=${level ? String(level) : ""} />
        </label>
        <button
          type="submit"
          class="key text ${this._busy.has("sync") ? "busy" : ""}"
          aria-disabled=${this._busy.has("sync") ? "true" : "false"}
        >
          ${t(this.hass, "save")}
        </button>
      </form>
    `;
  }

  static styles = css`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-gap: 12px;
      --clt-key: 56px;
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      padding: 16px 16px calc(16px + var(--clt-safe-bottom, 0px));
    }
    .card {
      container-type: inline-size;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    .empty {
      display: grid;
      grid-template-columns: auto 1fr;
      align-items: center;
      gap: 12px;
      color: var(--secondary-text-color);
    }
    .empty-icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background: var(--secondary-background-color);
      color: var(--state-icon-color);
    }
    .header {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      grid-auto-flow: column;
      grid-auto-columns: auto;
      align-items: center;
      gap: 8px;
      margin-bottom: var(--clt-gap);
    }
    .name {
      font-weight: 500;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .muted {
      margin: 0;
      color: var(--secondary-text-color);
      font-size: 0.85em;
    }
    .assumed {
      padding: 0 8px;
      border-radius: 999px;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      color: var(--secondary-text-color);
      font-size: 0.75em;
      line-height: 20px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--error-color);
    }
    .dot.ok {
      background: var(--success-color, var(--state-icon-color));
    }
    .line {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 0 0 var(--clt-gap);
      font-size: 0.85em;
      --mdc-icon-size: 18px;
    }
    .status {
      color: var(--secondary-text-color);
    }
    .error {
      margin: 0;
      color: var(--error-color);
    }
    .error.shown {
      margin-top: var(--clt-gap);
    }
    .body.disabled {
      opacity: 0.4;
    }
    .row {
      display: grid;
      gap: var(--clt-gap);
      margin-bottom: var(--clt-gap);
    }
    .four {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .panel {
      background: var(--secondary-background-color);
      border-radius: 16px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
    }
    .colors {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: var(--clt-gap);
      justify-items: center;
    }
    .bottom {
      grid-template-columns: 2fr 1fr 1fr;
      align-items: stretch;
    }
    .bottom.no-time {
      grid-template-columns: 1fr 1fr;
    }
    .grid2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin: 0;
    }
    .stack {
      display: grid;
      gap: 8px;
      margin: 0;
    }
    button {
      font: inherit;
      color: inherit;
      cursor: pointer;
      border: none;
    }
    .key {
      min-height: 44px;
      min-width: 0;
      border-radius: 999px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      display: flex;
      align-items: center;
      justify-content: center;
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .key.text {
      font-weight: 500;
      font-size: 0.9em;
    }
    select.key {
      appearance: none;
      font: inherit;
      border: none;
      text-align: center;
      text-align-last: center;
      padding: 0 8px;
      cursor: pointer;
    }
    .key.active {
      background-color: color-mix(in srgb, var(--clt-accent) 24%, var(--card-background-color));
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .key:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    @media (hover: hover) {
      .key:not(.active):not(:disabled):not([aria-disabled="true"]):hover,
      .icon-btn:hover {
        background-color: var(--clt-hover);
      }
      .key.active:not([aria-disabled="true"]):hover,
      .swatch:not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .key:not(:disabled):active,
    .swatch:active,
    .icon-btn:active {
      transform: scale(0.97);
    }
    [aria-disabled="true"] {
      cursor: progress;
    }
    .key:focus-visible,
    .swatch:focus-visible,
    .icon-btn:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
      outline-offset: 2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    .icon-btn {
      display: grid;
      place-items: center;
      min-width: 44px;
      min-height: 44px;
      margin: -8px -8px -8px 0;
      background-color: transparent;
      border-radius: 50%;
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .swatch {
      width: min(var(--clt-key), 100%);
      aspect-ratio: 1;
      border-radius: 50%;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease);
    }
    .swatch.selected {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 3px;
    }
    .level {
      height: 4px;
      border-radius: 2px;
      background: var(--divider-color);
      overflow: hidden;
    }
    .level-fill {
      height: 100%;
      background-color: var(--clt-accent);
      transform-origin: left;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .sync {
      display: grid;
      gap: 8px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
      border-radius: 16px;
      background: var(--secondary-background-color);
    }
    .sync .check {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .sync .field {
      display: grid;
      gap: 4px;
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .sync select,
    .sync input[type="number"] {
      font: inherit;
      font-size: 1rem;
      min-height: 36px;
      padding: 0 8px;
      border: none;
      border-radius: 8px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
    }
    @container (max-width: 320px) {
      .row,
      .colors {
        gap: 8px;
      }
      .panel {
        padding: 8px;
      }
      .four,
      .bottom,
      .bottom.no-time {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .bottom .grid2 {
        grid-column: 1 / -1;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .key,
      .swatch,
      .icon-btn,
      .level-fill {
        transition: none;
      }
      .key:not(:disabled):active,
      .swatch:active,
      .icon-btn:active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;
}
```

**Step 2: `src/index.ts`** (vorläufig nur die Fernbedienung, Task 20/21 ergänzen)

```ts
import { CltWortuhrRemoteCard } from "./remote-card";
import { CARD_VERSION } from "./model";

declare global {
  interface Window {
    customCards?: Array<Record<string, unknown>>;
  }
}

function define(name: string, ctor: CustomElementConstructor): void {
  if (!customElements.get(name)) customElements.define(name, ctor);
}

/** Announce a card in the card picker once, even if the bundle loads twice. */
function registerCard(card: Record<string, unknown>): void {
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === card.type)) window.customCards.push(card);
}

define("clt-wortuhr-remote-card", CltWortuhrRemoteCard);

registerCard({
  type: "clt-wortuhr-remote-card",
  name: "CLT Wortuhr Remote",
  description: "All keys of the CLT remote with state display.",
  preview: true,
});

console.info(`%c CLT-WORTUHR-CARDS %c ${CARD_VERSION} `, "background:#3949ab;color:#fff", "");
```

**Step 3: `test/model.test.mjs`**

Prüft die Hilfsfunktionen aus `model.ts`, die die Karte für Heller/Dunkler nutzt. Node entfernt die Typen
beim Import selbst, `npm test` braucht deshalb keinen Build:

```js
// Unit tests for the pure helpers in src/model.ts. Run with `npm test` (Node strips the types).
import assert from "node:assert/strict";
import { test } from "node:test";

// Rollup replaces this constant when it builds the bundle.
globalThis.__CARD_VERSION__ = "test";
const { buttonDisabled, hassChanged, remoteEntities } = await import("../src/model.ts");

const ents = {
  light: "light.clock",
  ldr: "switch.ldr",
  buttons: { brighter: "button.brighter", darker: "button.darker", time: "button.time" },
};

function hass(states) {
  return { states, entities: {}, devices: {}, language: "en" };
}

test("a button key is disabled without an entity or while the entity is unavailable", () => {
  const h = hass({
    "button.brighter": { entity_id: "button.brighter", state: "unavailable", attributes: {} },
    "button.darker": { entity_id: "button.darker", state: "unknown", attributes: {} },
  });
  assert.equal(buttonDisabled(h, undefined), true);
  assert.equal(buttonDisabled(h, "button.brighter"), true);
  assert.equal(buttonDisabled(h, "button.darker"), false);
});

test("the remote card watches the brighter and darker buttons", () => {
  const ids = remoteEntities(ents);
  assert.ok(ids.includes("button.brighter"));
  assert.ok(ids.includes("button.darker"));
  assert.ok(ids.includes("light.clock"));
  assert.ok(ids.includes("switch.ldr"));
  const before = hass({ "button.darker": { entity_id: "button.darker", state: "unknown", attributes: {} } });
  const after = hass({ "button.darker": { entity_id: "button.darker", state: "unavailable", attributes: {} } });
  assert.equal(hassChanged(before, after, ids), true);
  assert.equal(hassChanged(before, { ...before }, ids), false);
});
```

**Step 4: Bauen und prüfen**

Run (in `frontend/`): `npm run lint; npm test; npm run build`
Expected: keine TS-Fehler, Datei `custom_components/clt_wortuhr/www/clt-wortuhr-cards.js` entsteht.

**Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/tsconfig.json frontend/rollup.config.mjs frontend/src frontend/test custom_components/clt_wortuhr/www
git commit -m "Add remote control card"
```

---

### Task 20: Kachelkarte mit Popup

**Files:**
- Create: `frontend/src/tile-card.ts`
- Modify: `frontend/src/index.ts`
- Modify: `frontend/src/model.ts`, `frontend/src/remote-card.ts` (`EntityCache`, `hassChanged`, `errorText` und die Texte `off`, `open_remote`, `close` liegen in `model.ts`; die Blöcke in Task 18/19 zeigen den Endstand)

**Step 1: `src/tile-card.ts`**

```ts
import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import {
  EntityCache,
  ErrorTexts,
  accentOf,
  colorOf,
  deviceName,
  firstClockDevice,
  hassChanged,
  isAvailable,
  t,
} from "./model";
import type { CltWortuhrRemoteCard } from "./remote-card";

const ERROR_TIMEOUT_MS = 6000;

/** Theme variables copied onto the dialog, which lives outside the dashboard (view themes). */
const THEME_VARS = [
  "--primary-color",
  "--accent-color",
  "--primary-text-color",
  "--secondary-text-color",
  "--text-primary-color",
  "--disabled-text-color",
  "--primary-background-color",
  "--secondary-background-color",
  "--card-background-color",
  "--ha-card-background",
  "--ha-card-border-radius",
  "--ha-card-box-shadow",
  "--ha-card-border-color",
  "--ha-card-border-width",
  "--divider-color",
  "--error-color",
  "--success-color",
  "--state-icon-color",
  "--mdc-dialog-scrim-color",
  "--ha-font-family-body",
];

/** Copy the theme variables in effect at the tile onto the dialog. */
function syncTheme(source: Element, dialog: HTMLElement): void {
  const computed = getComputedStyle(source);
  for (const name of THEME_VARS) {
    const value = computed.getPropertyValue(name);
    if (value) dialog.style.setProperty(name, value);
    else dialog.style.removeProperty(name);
  }
}

/** Modal dialog with a remote card. Appended to document.body, removes itself on close. */
export class CltWortuhrDialog extends LitElement {
  static properties = { hass: { attribute: false }, config: { attribute: false } };
  hass?: HomeAssistant;
  config?: CardConfig;
  private _downOnBackdrop = false;

  /** Close the dialog and remove it from the page. */
  close(): void {
    const dialog = this._dialog;
    if (dialog?.open) dialog.close();
    this._finish();
  }

  private get _dialog(): HTMLDialogElement | null {
    return this.renderRoot.querySelector("dialog");
  }

  /** Runs once: on close() and again, as a no-op, on the native close event. */
  private _finish = () => {
    if (!this.isConnected) return;
    this.remove();
    this.dispatchEvent(new Event("closed"));
  };

  private _onCancel = (ev: Event) => {
    ev.preventDefault();
    this.close();
  };

  /** The backdrop, plus the transparent parts of the sheet around the card and the close key. */
  private _isBackdrop(target: EventTarget | null): boolean {
    if (target === this._dialog) return true;
    return target instanceof HTMLElement && (target.classList.contains("sheet") || target.classList.contains("bar"));
  }

  private _onPointerDown = (ev: PointerEvent) => {
    this._downOnBackdrop = this._isBackdrop(ev.target);
  };

  /** Close only when the press started and ended on the backdrop (no close after a drag out of the card). */
  private _onClick = (ev: MouseEvent) => {
    const down = this._downOnBackdrop;
    this._downOnBackdrop = false;
    if (down && this._isBackdrop(ev.target)) this.close();
  };

  protected firstUpdated(): void {
    const dialog = this._dialog!;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  protected updated(changed: PropertyValues): void {
    if (changed.has("config") && this.config) {
      const card = this.renderRoot.querySelector("clt-wortuhr-remote-card") as CltWortuhrRemoteCard | null;
      card?.setConfig({ ...this.config, type: "custom:clt-wortuhr-remote-card" });
    }
  }

  protected render() {
    const name = this.config?.name || (this.hass ? deviceName(this.hass, this.config?.device_id) : "");
    return html`
      <dialog
        aria-label=${name}
        @cancel=${this._onCancel}
        @close=${this._finish}
        @pointerdown=${this._onPointerDown}
        @click=${this._onClick}
      >
        <div class="sheet">
          <div class="bar">
            <button class="close" autofocus aria-label=${t(this.hass, "close")} @click=${() => this.close()}>
              <ha-icon icon="mdi:close"></ha-icon>
            </button>
          </div>
          <clt-wortuhr-remote-card .hass=${this.hass}></clt-wortuhr-remote-card>
        </div>
      </dialog>
    `;
  }

  static styles = css`
    :host {
      display: contents;
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
    }
    dialog {
      width: min(440px, calc(100vw - 32px));
      max-width: none;
      max-height: calc(100dvh - 32px);
      padding: 0;
      border: none;
      background: transparent;
      color: var(--primary-text-color);
      font-family: var(--ha-font-family-body, inherit);
      overflow: auto;
      overscroll-behavior: contain;
    }
    dialog::backdrop {
      background: var(--mdc-dialog-scrim-color, rgb(16 16 20 / 0.5));
    }
    .sheet {
      display: grid;
      gap: 8px;
      animation: clt-rise 200ms var(--clt-ease);
    }
    .bar {
      display: grid;
      justify-content: end;
    }
    .close {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border: none;
      border-radius: 50%;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      cursor: pointer;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    @media (hover: hover) {
      .close:hover {
        background-color: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
      }
    }
    .close:active {
      transform: scale(0.97);
    }
    .close:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    @keyframes clt-rise {
      from {
        transform: translateY(16px);
        opacity: 0;
      }
    }
    @media (max-width: 600px) {
      dialog {
        width: 100vw;
        max-height: 90dvh;
        margin: auto 0 0;
      }
      .bar {
        padding: 0 8px;
      }
      clt-wortuhr-remote-card {
        --ha-card-border-radius: 16px 16px 0 0;
        --clt-safe-bottom: env(safe-area-inset-bottom, 0px);
      }
      @keyframes clt-rise {
        from {
          transform: translateY(32px);
          opacity: 0;
        }
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .sheet {
        animation: none;
      }
      .close {
        transition: none;
      }
      .close:active {
        transform: none;
      }
    }
  `;
}

/** Compact tile: name, state and a power key. Tapping the tile opens the remote in a dialog. */
export class CltWortuhrTileCard extends LitElement {
  static properties = {
    hass: { attribute: false, noAccessor: true },
    preview: { type: Boolean },
    _config: { state: true },
    _busy: { state: true },
    _error: { state: true },
  };

  /** Set by HA in the card picker and editor: the tile must not open a dialog there. */
  preview = false;
  private _hass?: HomeAssistant;
  private _config?: CardConfig;
  private _busy = false;
  private _error?: string;
  private _errorTimer?: number;
  private _errorTexts = new ErrorTexts();
  private _dialog?: CltWortuhrDialog;
  private _lookup = new EntityCache();

  /** Forwarded to an open dialog even when the tile itself skips the render. */
  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  set hass(hass: HomeAssistant | undefined) {
    const old = this._hass;
    this._hass = hass;
    if (this._dialog) this._dialog.hass = hass;
    this.requestUpdate("hass", old);
  }

  static getConfigElement(): HTMLElement {
    return document.createElement("clt-wortuhr-card-editor");
  }

  static getStubConfig(hass: HomeAssistant): Partial<CardConfig> {
    const deviceId = firstClockDevice(hass);
    return deviceId ? { device_id: deviceId } : {};
  }

  setConfig(config: CardConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    if (config.device_id !== undefined && typeof config.device_id !== "string") {
      throw new Error("device_id must be a string");
    }
    if (config.name !== undefined && typeof config.name !== "string") throw new Error("name must be a string");
    if (config.show_time !== undefined && typeof config.show_time !== "boolean") {
      throw new Error("show_time must be true or false");
    }
    this._config = { show_time: true, ...config };
    if (this._dialog) this._dialog.config = this._config;
  }

  getCardSize(): number {
    return 1;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 6, rows: 1, min_rows: 1 };
  }

  /** A tile that is only moved (masonry re-layout, rotation) reconnects at once and keeps its dialog. */
  disconnectedCallback(): void {
    window.clearTimeout(this._errorTimer);
    this._error = undefined;
    super.disconnectedCallback();
    queueMicrotask(() => {
      if (this.isConnected) return;
      this._dialog?.close();
      this._dialog = undefined;
    });
  }

  protected shouldUpdate(changed: PropertyValues): boolean {
    if (!changed.has("hass") || changed.size > 1) return true;
    if (!this._hass) return true;
    const light = this._lookup.get(this._hass, this._config?.device_id).light;
    return hassChanged(changed.get("hass") as HomeAssistant | undefined, this._hass, [light]);
  }

  protected updated(changed: PropertyValues): void {
    const old = changed.get("hass") as HomeAssistant | undefined;
    if (this._dialog && changed.has("hass") && old?.themes !== this._hass?.themes) syncTheme(this, this._dialog);
  }

  private _open(): void {
    if (this._dialog || !this._config || this.preview) return;
    const dialog = document.createElement("clt-wortuhr-dialog") as CltWortuhrDialog;
    syncTheme(this, dialog);
    dialog.hass = this._hass;
    dialog.config = this._config;
    dialog.addEventListener("closed", () => {
      this._dialog = undefined;
      if (this.isConnected) this.renderRoot.querySelector<HTMLElement>("button.open")?.focus();
    });
    this._dialog = dialog;
    document.body.appendChild(dialog);
  }

  private async _toggle(lightId: string, on: boolean): Promise<void> {
    if (!this._hass || this._busy) return;
    this._busy = true;
    try {
      await this._hass.callService("light", on ? "turn_off" : "turn_on", { entity_id: lightId }, undefined, false);
    } catch (err) {
      this._error = await this._errorTexts.text(this._hass, err);
      window.clearTimeout(this._errorTimer);
      this._errorTimer = window.setTimeout(() => (this._error = undefined), ERROR_TIMEOUT_MS);
    } finally {
      this._busy = false;
    }
  }

  private _empty(text: string) {
    return html`<ha-card>
      <div class="tile empty">
        <span class="icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span class="secondary">${text}</span>
      </div>
    </ha-card>`;
  }

  protected render() {
    const hass = this._hass;
    if (!hass || !this._config) return nothing;
    if (!this._config.device_id) return this._empty(t(hass, "choose_device"));
    const lightId = this._lookup.get(hass, this._config.device_id).light;
    if (!lightId) return this._empty(t(hass, "no_entities"));
    const light = hass.states[lightId];
    const available = isAvailable(light);
    const on = light?.state === "on";
    const accent = accentOf(colorOf(light));
    const level = light?.attributes.brightness_level;
    const steps = light?.attributes.brightness_steps ?? 10;
    const assumed = available && !!light?.attributes.assumed_state;
    const name = this._config.name || deviceName(hass, this._config.device_id);
    const powerLabel = assumed ? `${t(hass, "power")} (${t(hass, "assumed_state")})` : t(hass, "power");
    const secondary = available
      ? [t(hass, on ? "on" : "off"), level ? `${level}/${steps}` : "", assumed ? t(hass, "assumed") : ""]
          .filter(Boolean)
          .join(" · ")
      : t(hass, "unavailable");

    return html`
      <ha-card>
        <div class="tile" style=${accent ? `--clt-accent:${accent}` : ""}>
          <button
            class="open"
            aria-haspopup="dialog"
            aria-label="${name}: ${t(hass, "open_remote")}"
            @click=${this._open}
          >
            <span class="icon ${on && available ? "on" : ""}"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
            <span class="text">
              <span class="primary">${name}</span>
              <span class="secondary ${this._error ? "error" : ""}">${this._error ?? secondary}</span>
            </span>
          </button>
          <button
            class="power ${on ? "on" : ""} ${this._busy ? "busy" : ""}"
            ?disabled=${!available}
            aria-disabled=${this._busy ? "true" : "false"}
            aria-label=${powerLabel}
            title=${powerLabel}
            aria-pressed=${on ? "true" : "false"}
            @click=${() => this._toggle(lightId, on)}
          >
            <ha-icon icon="mdi:power"></ha-icon>
          </button>
          <span class="sr-only" role="status" aria-live="polite">${this._error ?? ""}</span>
        </div>
      </ha-card>
    `;
  }

  static styles = css`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      height: 100%;
      overflow: hidden;
    }
    .tile {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: center;
      gap: 8px;
      height: 100%;
      padding: 0 8px 0 0;
      box-sizing: border-box;
    }
    .tile.empty {
      grid-template-columns: auto minmax(0, 1fr);
      gap: 12px;
      padding: 8px 12px;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    button {
      font: inherit;
      color: inherit;
      border: none;
      cursor: pointer;
    }
    .open {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      align-items: center;
      gap: 12px;
      height: 100%;
      padding: 8px 0 8px 12px;
      background-color: transparent;
      text-align: start;
      border-radius: var(--ha-card-border-radius, 12px);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--state-icon-color);
      transition: background-color 200ms var(--clt-ease);
    }
    .icon.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .text {
      display: grid;
      min-width: 0;
    }
    .primary,
    .secondary {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .primary {
      font-weight: 500;
      color: var(--primary-text-color);
    }
    .secondary {
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .secondary.error {
      color: var(--error-color);
    }
    .power {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .power.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .power:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    .power[aria-disabled="true"] {
      cursor: progress;
    }
    @media (hover: hover) {
      .open:hover {
        background-color: var(--clt-hover);
      }
      .power:not(:disabled):not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .open:active,
    .power:not(:disabled):active {
      transform: scale(0.97);
    }
    .open:focus-visible,
    .power:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
      outline-offset: -2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .open,
      .icon,
      .power {
        transition: none;
      }
      .open:active,
      .power:not(:disabled):active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;
}
```

Bekannte Einschränkung: Die Zurück-Taste unter Android schließt den Dialog nicht, sie verlässt die Ansicht. Der Dialog verschwindet dabei mit der Kachel.

**Step 2: `src/index.ts` erweitern**

```ts
import { CltWortuhrDialog, CltWortuhrTileCard } from "./tile-card";

define("clt-wortuhr-dialog", CltWortuhrDialog);
define("clt-wortuhr-tile-card", CltWortuhrTileCard);

registerCard({
  type: "clt-wortuhr-tile-card",
  name: "CLT Wortuhr Tile",
  description: "Compact tile with power key. Tap to open the remote.",
  preview: true,
});
```

**Step 3: Bauen**

Run (in `frontend/`): `npm run lint; npm run build`
Expected: keine Fehler

**Step 4: Commit**

```bash
git add frontend/src custom_components/clt_wortuhr/www
git commit -m "Add tile card with remote popup"
```

---

### Task 21: Karteneditor

**Files:**
- Create: `frontend/src/editor.ts`
- Modify: `frontend/src/index.ts`
- Modify: `frontend/src/model.ts`, `frontend/src/remote-card.ts`, `frontend/src/tile-card.ts` (Text `name_helper`, `getStubConfig` ohne `device_id`, wenn es keine Uhr gibt)

**Step 1: `src/editor.ts`**

```ts
import { LitElement, html, nothing } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import { DOMAIN, t } from "./model";

/** Optional keys that are left out of the stored config when empty. */
const OPTIONAL_TEXT_KEYS = ["device_id", "name"] as const;

type Schema = ReadonlyArray<Record<string, unknown>>;

const TILE_SCHEMA: Schema = [
  { name: "device_id", required: true, selector: { device: { filter: { integration: DOMAIN } } } },
  { name: "name", selector: { text: {} } },
];

const REMOTE_SCHEMA: Schema = [...TILE_SCHEMA, { name: "show_time", selector: { boolean: {} } }];

/** Shared visual editor for both cards, built on HA's ha-form. */
export class CltWortuhrCardEditor extends LitElement {
  static properties = { hass: { attribute: false }, _config: { state: true } };
  hass?: HomeAssistant;
  private _config?: CardConfig;

  setConfig(config: CardConfig): void {
    this._config = { ...config };
  }

  private get _isRemote(): boolean {
    return !!this._config?.type?.includes("remote");
  }

  private _label = (schema: { name: string }) => t(this.hass, schema.name === "device_id" ? "device" : schema.name);

  private _helper = (schema: { name: string }) => (schema.name === "name" ? t(this.hass, "name_helper") : undefined);

  private _changed(ev: CustomEvent): void {
    ev.stopPropagation();
    const value = ev.detail?.value as Partial<CardConfig> | undefined;
    if (!value || typeof value !== "object") return;
    // ha-form sends the complete data; a key it removed must stay removed.
    const config: Record<string, unknown> = { ...value };
    for (const key of OPTIONAL_TEXT_KEYS) {
      const value = config[key];
      if (value === undefined || value === null || (typeof value === "string" && value.trim() === "")) {
        delete config[key];
      }
    }
    if (this._config?.type) config.type = this._config.type;
    this._config = config as unknown as CardConfig;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }

  protected render() {
    if (!this.hass || !this._config) return nothing;
    // The remote card defaults show_time to true; the toggle must show that default.
    const data = this._isRemote ? { show_time: true, ...this._config } : this._config;
    return html`<ha-form
      .hass=${this.hass}
      .data=${data}
      .schema=${this._isRemote ? REMOTE_SCHEMA : TILE_SCHEMA}
      .computeLabel=${this._label}
      .computeHelper=${this._helper}
      @value-changed=${this._changed}
    ></ha-form>`;
  }
}
```

**Step 2: `src/index.ts` erweitern**

```ts
import { CltWortuhrCardEditor } from "./editor";

define("clt-wortuhr-card-editor", CltWortuhrCardEditor);
```

**Step 3: Bauen** → `npm run lint; npm run build`, keine Fehler

**Step 4: Commit**

```bash
git add frontend/src custom_components/clt_wortuhr/www
git commit -m "Add visual card editor"
```

---

### Task 22: Karten aus der Integration ausliefern

**Files:**
- Create: `custom_components/clt_wortuhr/frontend.py`
- Modify: `custom_components/clt_wortuhr/__init__.py`
- Test: `tests/ha/test_frontend.py`

**Step 1: Failing Test schreiben**

```python
"""The card bundle must ship with the integration and be served once."""

import hashlib
import logging
from pathlib import Path
import re
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr import frontend
from custom_components.clt_wortuhr.const import FRONTEND_FILE, FRONTEND_URL

WWW = Path(__file__).parents[2] / "custom_components" / "clt_wortuhr" / "www"


def test_bundle_exists_and_defines_cards() -> None:
    bundle = (WWW / FRONTEND_FILE).read_text(encoding="utf-8")
    assert "clt-wortuhr-remote-card" in bundle
    assert "clt-wortuhr-tile-card" in bundle
    assert "clt-wortuhr-card-editor" in bundle


async def test_setup_without_frontend_does_not_fail(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    assert setup_entry.state.name == "LOADED"
    assert frontend.DATA_FRONTEND_REGISTERED not in hass.data


async def test_setup_registers_frontend(hass: HomeAssistant, fake_clients) -> None:
    with patch("custom_components.clt_wortuhr.async_register_frontend", AsyncMock()) as register:
        from custom_components.clt_wortuhr import async_setup

        assert await async_setup(hass, {})
    register.assert_awaited_once_with(hass)


@pytest.fixture
def http(hass: HomeAssistant) -> MagicMock:
    """Stand-in for the http component, with the frontend marked as loaded."""
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")
    return hass.http


async def test_registers_bundle_once_with_content_hash(hass: HomeAssistant, http: MagicMock) -> None:
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_url:
        await frontend.async_register_frontend(hass)
        await frontend.async_register_frontend(hass)

    http.async_register_static_paths.assert_awaited_once()
    (config,) = http.async_register_static_paths.await_args.args[0]
    assert config.url_path == FRONTEND_URL
    assert Path(config.path) == WWW / FRONTEND_FILE
    assert config.cache_headers is True

    add_url.assert_called_once()
    url = add_url.call_args.args[1]
    assert re.fullmatch(r"/clt_wortuhr/clt-wortuhr-cards\.js\?v=[0-9a-f]{8}", url)
    digest = hashlib.sha256((WWW / FRONTEND_FILE).read_bytes()).hexdigest()[:8]
    assert url.endswith(f"?v={digest}")


async def test_missing_bundle_logs_warning(
    hass: HomeAssistant, http: MagicMock, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with (
        patch.object(frontend, "BUNDLE_PATH", tmp_path / FRONTEND_FILE),
        patch("homeassistant.components.frontend.add_extra_js_url") as add_url,
        caplog.at_level(logging.WARNING),
    ):
        await frontend.async_register_frontend(hass)

    assert "bundle" in caplog.text
    http.async_register_static_paths.assert_not_awaited()
    add_url.assert_not_called()
    assert frontend.DATA_FRONTEND_REGISTERED not in hass.data
```

**Step 2: Test laufen lassen**

Run: `.\tools\run-tests.ps1 -q tests/ha/test_frontend.py`
Expected: FAIL beim Sammeln, `ImportError: cannot import name 'frontend'`.

Die Tests sichern ab: Das Bundle bleibt eingecheckt, `async_setup` scheitert ohne `frontend` nicht, der statische Pfad
und die URL mit Inhalts-Hash (`?v=` + 8 Hex-Zeichen aus SHA-256) werden genau einmal registriert, ein fehlendes Bundle
führt nur zu einer Warnung. Der Hash statt der Integrationsversion sorgt dafür, dass Browser trotz Cache-Headern ein
geändertes Bundle laden.

**Step 3: `frontend.py`**

```python
"""Serve and register the dashboard card bundle."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN, FRONTEND_FILE, FRONTEND_URL

_LOGGER = logging.getLogger(__name__)

BUNDLE_PATH = Path(__file__).parent / "www" / FRONTEND_FILE
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"


def _bundle_hash(path: Path) -> str | None:
    """Return a short content hash of the bundle, None if it cannot be read."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:8]
    except OSError:
        return None


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve www/ and add the bundle to every dashboard, once per HA run.

    The content hash in the URL makes browsers load a changed bundle despite
    the long cache headers. Without http or frontend, or without the bundle,
    the integration still works; only the cards are missing.
    """
    if hass.data.get(DATA_FRONTEND_REGISTERED):
        return
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        _LOGGER.debug("Frontend not loaded, dashboard cards are not registered")
        return
    version = await hass.async_add_executor_job(_bundle_hash, BUNDLE_PATH)
    if version is None:
        _LOGGER.warning("Card bundle %s is missing, dashboard cards are not available", BUNDLE_PATH)
        return
    hass.data[DATA_FRONTEND_REGISTERED] = True

    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    await hass.http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(BUNDLE_PATH), True)])
    add_extra_js_url(hass, f"{FRONTEND_URL}?v={version}")
```

**Step 4: `__init__.py` – `async_setup` ergänzen**

```python
from .frontend import async_register_frontend


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up services and frontend once for all clocks."""
    async_register_services(hass)
    await async_register_frontend(hass)
    return True
```

**Step 5: Gesamtlauf**

Run: `.\tools\run-tests.ps1 -q`
Expected: alle PASS (249)

**Step 6: Commit**

```bash
git add custom_components/clt_wortuhr tests/ha/test_frontend.py
git commit -m "Serve card bundle from the integration"
```

---

# Phase 4: HACS, CI, Abnahme

### Task 23: HACS-Metadaten und README

**Files:**
- Create: `hacs.json`
- Create: `README.md`

**Step 1: `hacs.json`**

```json
{
  "name": "CLT Wortuhr",
  "homeassistant": "2025.3.0",
  "render_readme": true
}
```

**Step 2: README schreiben** (stop-slop-Skill anwenden, Deutsch). Inhalt:
1. Wozu: Steuerung von CLT-Wortuhren mit Bluetooth-Modul, ersetzt die CLTRemote-App.
2. Voraussetzungen: Bluetooth-Adapter am HA-Host, HA ≥ 2025.3.
3. Installation über HACS als benutzerdefiniertes Repository (Kategorie Integration).
4. Einrichtung: automatische Erkennung, Identifizieren, Anfangszustand.
5. Entitäten (Tabelle aus dem Design). Hinweise: Helligkeit wirkt nur mit manuellem Lichtsensor, die
   Integration schaltet ihn dafür selbst um. Farben wirken nur bei eingeschalteter Uhr.
   - Die Roh-Tasten Lichtsensor und Region zeigen die Einstellung auf der Uhr nur an und schalten sie
     nie um. Zum Umschalten dienen der Schalter Lichtsensor und die Auswahl Region.
   - Die Taste Mode öffnet das Einstellungsmenü der Uhr. Es bleibt offen, bis man Zeit drückt. Tasten,
     die man im Menü drückt, wirken dort womöglich anders, als die Integration annimmt.
6. **Angenommener Zustand**: was das bedeutet, wann er falsch wird (IR-Fernbedienung, Stromausfall),
   wie man ihn korrigiert (Karte → ⋯ oder Service `clt_wortuhr.set_assumed_state`).
7. Optionen (Helligkeitsstufen, Pause, Verbindung halten).
8. Karten: YAML-Beispiele

```yaml
type: custom:clt-wortuhr-remote-card
device_id: <Geräte-ID>
show_time: true
```

```yaml
type: custom:clt-wortuhr-tile-card
device_id: <Geräte-ID>
```

9. Testskript `tools/clt_probe.py` für Fehlersuche.
10. Entwicklung: `.\tools\run-tests.ps1`, `npm run build` in `frontend/`.

**Step 3: Commit**

```bash
git add hacs.json README.md
git commit -m "Add HACS metadata and README"
```

---

### Task 24: GitHub Actions

**Files:**
- Create: `.github/workflows/validate.yml`
- Create: `.github/workflows/tests.yml`
- Create: `.github/workflows/frontend.yml`

**Step 1: `validate.yml`**

```yaml
name: Validate

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  hassfest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: home-assistant/actions/hassfest@master

  hacs:
    runs-on: ubuntu-latest
    steps:
      - uses: hacs/action@22.5.0
        with:
          category: integration
```

**Step 2: `tests.yml`**

```yaml
name: Tests

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  pytest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
        with:
          python-version: "3.13"
          enable-cache: true
      - run: uv sync --locked --group dev
      - run: uv run pytest -q
```

**Step 3: `frontend.yml`**

```yaml
name: Frontend

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-node@v7
        with:
          node-version: 24
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npm run lint
      - run: npm test
      - run: npm run build
      - name: Bundle is up to date
        run: git diff --exit-code -- ../custom_components/clt_wortuhr/www/
```

**Step 4: Commit und Push, Ergebnis prüfen**

```bash
git add .github
git commit -m "Add CI for hassfest, HACS, tests and frontend build"
git push
```

Run: `gh run list --limit 5`
Expected: alle drei Workflows grün. Meldet hassfest Fehler (z. B. Schlüsselreihenfolge im Manifest,
fehlende Übersetzungen), beheben und erneut pushen. Die HACS-Action prüft auch Repository-Einstellungen
und Dateien außerhalb des Codes (Beschreibung, Topics, Lizenz, Brand-Assets). Diese Prüfungen bleiben
rot, bis der Repository-Inhaber sie setzt; sie werden in der Abschlussmeldung aufgeführt.

Hinweise zu den Workflows: `setup-uv` hat keinen gleitenden Major-Tag, daher die volle Version.
Das Bundle ist unter Node 22 und 24 (Linux) byte-identisch zum unter Windows mit Node 26 gebauten.

---

### Task 25: Abnahme in Home Assistant

Keine Codeänderung, sondern ein manueller Test an der echten Uhr. Ergebnis in `docs/hardware-test.md`
unter einem neuen Abschnitt „Abnahme Integration“ festhalten.

**Step 1:** In HACS das Repository als benutzerdefiniertes Repository (Integration) hinzufügen, installieren,
HA neu starten.

**Step 2:** Prüfen:
- [ ] Die Uhr wird automatisch erkannt („Neues Gerät gefunden: BT22191“)
- [ ] Identifizieren lässt die richtige Uhr blinken
- [ ] Entitäten erscheinen, Rohtasten sind deaktiviert
- [ ] Ein/Aus funktioniert
- [ ] Alle 7 Farben und Regenbogen funktionieren. Bei ausgeschalteter Uhr schaltet eine Farbe die Uhr
      erst ein und setzt dann die Farbe
- [ ] Alle 4 Übergänge (Normal, Fade, Matrix, Slide) funktionieren
- [ ] Schalter „Lichtsensor“: ein → Uhr zeigt kurz „A“, aus → „M“; Zustand stimmt danach mit der Uhr
      überein (Gegenprobe: einmal LDR auf der IR-Fernbedienung zeigt die Einstellung an)
- [ ] Auswahl „Region“: DE → FR, FR → DE (Umlauf über ES) und DE → ES landen auf der gewählten Region
- [ ] Taste „Sekunden anzeigen“: Uhr zeigt kurz die Sekunden, dann wieder die Uhrzeit
- [ ] Mode öffnet das Einstellungsmenü, Zeit schließt es
- [ ] Helligkeit bei LDR = M: 10 %, 50 %, 100 % landen auf Stufe 3, 6, 10; 1 % auf Stufe 2
      (Buchstaben noch sichtbar)
- [ ] Helligkeit bei LDR = A: Helligkeit 50 % schaltet erst auf M und landet dann auf Stufe 6,
      der Lichtsensor-Schalter steht danach auf aus
- [ ] Mit „Verbindung halten“ an: Uhr vom Strom trennen → Entitäten werden innerhalb ~1 min `unavailable`; wieder einstecken → verfügbar
- [ ] HA-Neustart: Zustand bleibt erhalten
- [ ] Beide Karten im Kartenauswahl-Dialog sichtbar, visueller Editor funktioniert
- [ ] Kachel öffnet die Fernbedienung, Escape und Klick daneben schließen sie
- [ ] „Zustand abgleichen“ korrigiert den Zustand, ohne dass die Uhr reagiert
- [ ] Diagnose-Download enthält keine MAC-Adresse

**Step 3:** Gefundene Fehler mit `superpowers:systematic-debugging` beheben, jeweils mit Regressionstest.

**Step 4:** Version taggen

```bash
git tag v0.1.0
git push origin v0.1.0
```
