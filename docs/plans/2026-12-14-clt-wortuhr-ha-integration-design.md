# CLT Wortuhr – Home Assistant Integration (Design)

Stand: 2026-12-14

## Ziel

Eine HACS-Integration für Home Assistant, die CLT-Wortuhren (Colorful Light Time,
leuchtbildshop.de) mit nachgerüstetem Bluetooth-Modul steuert. Sie ersetzt die
nicht mehr gepflegte Android-App „CLTRemote“ (bracci, v1.1.2) und bringt eigene
Dashboard-Karten mit.

Rahmenbedingungen:

- Firmware der Uhren ist fest, kein Quellcode vorhanden.
- Ein bis zwei Uhren in Reichweite des Bluetooth-Adapters am HA-Host.
- Ein Repository, Integration und Karten zusammen.

## Analyse: Protokoll der Original-App

Quelle: dekompilierte APK (`com.bracci.cltremote_v1_1`, `UartService`,
`MainActivity`) und „Anleitung CLT mit Bluetooth Modul“ V1.5.

### Transport

- Bluetooth Low Energy, HM-10-kompatibles UART-Modul.
- Service `0000ffe0-0000-1000-8000-00805f9b34fb`.
- Characteristic `0000ffe1-0000-1000-8000-00805f9b34fb` für Schreiben und Notify.
- Kein Pairing, keine PIN, keine Verschlüsselung.
- Gerätename laut Anleitung `BT15xxx` (Beispiel `BT150095`). Eine echte Uhr
  meldet sich als `BT22191\r\n`: andere Ziffern, mit Zeilenumbruch am Ende.
  Erkannt wird daher `BT` + Ziffer, der Name wird vor der Anzeige getrimmt. Die
  Uhr bewirbt den Service `FFE0`. Die App filtert beim Scan nicht nach Namen.

### Befehle

Jede Taste sendet den NEC-IR-Code der Original-Fernbedienung als dezimalen
ASCII-String mit `\n`, z. B. Ein/Aus → `b"16769055\n"`. Dieselben Codes sendet
die App im IR-Modus über den Infrarotsender des Telefons (NEC, 32 Bit).

| Taste | Code | Taste | Code |
|---|---|---|---|
| Zeit | 16752735 | Normal | 16754775 |
| Region | 16720095 | Fade | 16722135 |
| Seconds | 16736415 | Matrix | 16738455 |
| Ein/Aus | 16769055 | Slide | 16771095 |
| Rot | 16748655 | Std + | 16750695 |
| Grün | 16716015 | Std − | 16746615 |
| Dunkelblau | 16732335 | Min + | 16718055 |
| Pink | 16764975 | Min − | 16713975 |
| Weiß | 16756815 | Heller | 16734375 |
| Hellblau | 16724175 | Dunkler | 16730295 |
| Gelb | 16740495 | LDR | 16767015 |
| RGB (Farbverlauf) | 16773135 | Mode | 16762935 |

### Was die App nicht kann

- Keine Statusabfrage. Notifications werden abonniert, die Daten verworfen.
- Keine weiteren Befehle, keine Einstellungen.
- Die IR-Klassen für Sony, RC5, RC6, JVC usw. sind ungenutzter Bibliothekscode.

Folge: Die Kommunikation geht nur in eine Richtung. Ein/Aus, LDR, Seconds und
Mode sind Umschalter, Helligkeit und Uhrzeit ändern sich nur schrittweise. Home
Assistant kann den Zustand nur annehmen.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Firmware änderbar? | Nein, angenommener Zustand |
| Anbindung | Lokaler Adapter, dauerhafte Verbindung |
| Abbildung | `light` mit angenommenem Zustand plus rohe Tasten |
| Helligkeit | Stufenzahl konfigurierbar, absolutes Setzen über Minimum |
| Karten | Fernbedienungskarte und kompakte Kachel |
| Erkennung | `local_name` `BT0*` … `BT9*` plus Service `FFE0` |
| Repository-Aufbau | Ein Repo, Integration registriert die Karten selbst |

Verworfen: zwei Repositories (Integration + Dashboard-Plugin), weil zwei
Installationen und auseinanderlaufende Versionen den Nutzen nicht aufwiegen.
ESPHome-BLE-Client, weil kein ESP vorgesehen ist und ein HACS-Modul gewünscht ist.

## 1. Architektur und BLE-Schicht

Domain `clt_wortuhr`, Anzeigename „CLT Wortuhr“.

```
custom_components/clt_wortuhr/
  __init__.py        Setup, Frontend-Registrierung, Plattformen laden
  manifest.json      bluetooth-Matcher BT0* … BT9* + FFE0, deps: bluetooth_adapters
  const.py           UUIDs, Befehlstabelle (Enum Command -> Code)
  protocol.py        reine Funktionen: Command -> b"16769055\n" (ohne HA, testbar)
  client.py          CltClient: Verbindung, Sende-Queue, Reconnect
  coordinator.py     angenommener Zustand, Verfügbarkeit, Restore
  config_flow.py     Discovery, manuelle Auswahl, Optionen
  diagnostics.py
  light.py  switch.py  button.py  select.py
  www/clt-wortuhr-cards.js
```

`CltClient`, eine Instanz pro Uhr:

- Verbindung über `bleak_retry_connector.establish_connection` mit dem
  `BLEDevice` aus der HA-Bluetooth-Integration. Lokaler Adapter und
  ESPHome-Proxies funktionieren damit ohne Codeänderung.
- Dauerhafte Verbindung. Nach einem Disconnect Reconnect mit Backoff
  (2 s bis 60 s). Ein Callback auf Advertisements des Geräts
  (`async_register_callback`) löst einen sofortigen Versuch aus.
- Sende-Queue (`asyncio.Queue`), Befehle seriell, konfigurierbare Pause
  zwischen zwei Befehlen (Standard 150 ms).
- Schreiben mit `write_gatt_char(FFE1, data, response=False)`.
- Notifications werden abonniert und auf DEBUG geloggt.

Entitäten sind `available`, solange die Verbindung steht. Ein fehlgeschlagener
Befehl führt zu einem Reconnect und einem zweiten Versuch, danach zu einem
`HomeAssistantError`. `async_unload_entry` leert die Queue und trennt sauber.

## 2. Entitäten und Zustandsmodell

Normal/Fade/Matrix/Slide sind Übergangsanimationen und bekommen ein eigenes
`select`. Als Lichteffekt bleibt nur der Farbverlauf.

| Entität | Typ | Befehle | Zustand |
|---|---|---|---|
| Wortuhr | `light` (HS + Helligkeit) | Ein/Aus, 7 Farben, Heller/Dunkler | angenommen |
| Effekt „Regenbogen“ | `light`-Effekt | RGB | angenommen |
| Übergang | `select` (Normal/Fade/Matrix/Slide) | je ein Code | angenommen |
| Lichtsensor (LDR) | `switch` | LDR | angenommen (Umschalter) |
| Sekunden | `switch` | Seconds | angenommen (Umschalter) |
| Zeit, Region, Mode, Std ±, Min ±, Heller, Dunkler | `button` | je ein Code | – |
| Rohe Tasten (alle 24) | `button`, standardmäßig deaktiviert | je ein Code | – |

- **Farbe:** Angeforderte HS-Werte werden auf die nächste der 7 Uhrfarben
  gerundet. Weiß ist Sättigung 0. Der Zustand zeigt die gesetzte Farbe.
- **Umschalter:** `turn_on` sendet nur, wenn der angenommene Zustand „aus“ ist,
  `turn_off` umgekehrt. `turn_on` mit Farbe aus „aus“ sendet erst Ein/Aus, dann
  die Farbe.
- **Helligkeit:** Absolut setzen mit (Stufen + 2) × Dunkler, danach k × Heller.
  Die Tasten Heller/Dunkler ändern den angenommenen Wert um eine Stufe,
  begrenzt auf den gültigen Bereich.
- **Persistenz:** `RestoreEntity`, `assumed_state = True`.
- **Korrektur:** Entity-Service `clt_wortuhr.set_assumed_state` (power, color,
  brightness, transition, ldr, seconds) überschreibt den gemerkten Zustand, ohne
  zu senden.

## 3. Einrichtung und Optionen

- **Discovery:** zehn Matcher `{"local_name": "BT<Ziffer>*", "service_uuid": FFE0,
  "connectable": true}`. HA verlangt drei feste Zeichen am Anfang, `BT*` ist
  nicht erlaubt.
  Schritt `bluetooth_confirm` zeigt Name, MAC und RSSI und bietet
  „Identifizieren“: verbinden, 4 × Ein/Aus mit je 1 s Pause, trennen.
- **Manuell:** Liste aller sichtbaren, noch nicht eingerichteten Geräte mit
  Namen `BT` + Ziffer.
  Ohne Treffer ein Hinweis und „Erneut suchen“. Keine freie MAC-Eingabe.
- `unique_id` ist die MAC-Adresse.
- **Anfangszustand:** Letzter Schritt fragt ab, ob die Uhr an ist, ob der LDR
  aktiv ist und ob Sekunden angezeigt werden.

Optionen:

| Option | Standard | Zweck |
|---|---|---|
| Helligkeitsstufen | 10 | Umrechnung 0–255 auf Stufen |
| Pause zwischen Befehlen | 150 ms | Pufferüberlauf vermeiden |
| Verbindung halten | an | aus: bei Bedarf verbinden, nach 30 s trennen |

Eine geänderte Option lädt den Eintrag neu.

Übersetzungen: `strings.json` (Englisch) und `translations/de.json`, Namen über
`translation_key`.

Diagnose: Optionen, angenommener Zustand, Verbindungsstatus, RSSI, die letzten
20 Befehle mit Zeitstempel. MAC maskiert.

## 4. Dashboard-Karten

Technik:

- TypeScript + Lit, mit Rollup gebündelt zu `clt-wortuhr-cards.js` (beide
  Karten). Die gebaute Datei wird eingecheckt.
- Die Integration registriert die Datei beim Start mit Versionsparameter.
- Visueller Editor und Eintrag in `window.customCards` für beide Karten.
- Konfiguriert wird nur das Gerät. Die Karte findet ihre Entitäten über die
  Entity-Registry (`device_id` + `translation_key`).

`clt-wortuhr-remote-card`:

- Aufbau wie die App: Zeit/Region/Sekunden/Ein-Aus, 8 Farbkreise (7 Farben +
  Regenbogen), 4 Übergänge, Std ±/Min ±, Heller/Dunkler, LDR, Mode.
- Zustandsanzeige: aktive Farbe mit Ring, aktiver Übergang hervorgehoben,
  Ein/Aus, LDR und Sekunden mit Zustandsfarbe, Helligkeitsbalken (Stufe x/n).
- Kopfzeile mit Name, Verbindungsstatus und RSSI, Menü „Zustand abgleichen“
  (Dialog für `set_assumed_state`).
- Nicht erreichbar: Karte ausgegraut, keine Eingabe.
- Responsiv, Abschnitte im Editor ausblendbar.

`clt-wortuhr-tile-card`:

- Eine Zeile: Symbol in der Uhrfarbe, Name, Übergang und Helligkeit als
  Untertitel, Ein/Aus-Knopf.
- Tippen öffnet die Fernbedienung in einem eigenen Dialog.
- `getGridOptions` für Sections-Dashboards.

Gestaltung über HA-Theme-Variablen, helle und dunkle Themes. Nur die Uhrfarben
sind fest. Umsetzung nach dem ui-taste-skill.

## 5. Fehlerbehandlung, Tests, Repository

| Situation | Verhalten |
|---|---|
| Uhr aus oder außer Reichweite | `unavailable`, Reconnect mit Backoff, sofort bei Advertisement |
| Befehl schlägt fehl | Reconnect und zweiter Versuch, dann `HomeAssistantError` |
| Helligkeitsfolge unterbrochen | Abbruch, Helligkeit „unbekannt“, Warnung im Log |
| Neuer Befehl während einer Folge | wird angestellt. Ein neues Helligkeitsziel ersetzt ungesendete Schritte |
| Kein Adapter | `ConfigEntryNotReady` |
| Andere App hält die Verbindung | wie nicht erreichbar, einmaliger Log-Hinweis |

Tests mit `pytest` und `pytest-homeassistant-custom-component`, ausgeführt mit `uv`:

- `protocol.py`: Codetabelle, Kodierung, HS auf Farbe, Helligkeit auf Befehlsfolge.
- Zustandslogik: Umschalter, Restore, `set_assumed_state`.
- Config Flow: Discovery, manuell, keine Geräte, Duplikat, Optionen.
- `CltClient` mit gemocktem `BleakClient`: Reihenfolge, Pausen, Retry, Reconnect.
- Frontend: Lint und Typecheck.

`docs/hardware-test.md` sammelt die offenen Fragen für den ersten Test an
der Uhr:

- Anzahl der Helligkeitsstufen
- Verhalten an Minimum und Maximum
- Schaltet ein Farbbefehl eine ausgeschaltete Uhr ein?
- Kleinste sichere Pause zwischen Befehlen
- Sendet die Uhr Notifications?
- Bedeutung von Region und Mode

Repository:

```
custom_components/clt_wortuhr/   Integration (+ www/ gebaute Karten)
frontend/                        TS-Quellen, Rollup, package.json
tests/
docs/
hacs.json  README.md  pyproject.toml (uv)
.github/workflows/               hassfest, HACS-Validierung, Tests, Frontend-Build
```

Releases über Git-Tags. Die Version in Manifest und Karte kommt aus dem Tag.

## Außerhalb des Umfangs

- IR-Transport (z. B. Broadlink). Die Codes sind identisch, die Befehlstabelle
  ist transportunabhängig gehalten.
- Optimierung für ESPHome-Proxies über die Option „Verbindung halten“ hinaus.
- Ziffernblatt-Vorschau.
- Uhrzeit aus Home Assistant stellen.
