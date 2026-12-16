# CLT Wortuhr für Home Assistant

Diese Integration steuert CLT-Wortuhren von leuchtbildshop.de über ihr Bluetooth-Modul (HM-10, BLE).
Sie ersetzt die App CLTRemote. Dazu gehören eine Fernbedienungskarte und eine kompakte Kachel für das Dashboard.

## Funktionsweise

Die Verbindung geht nur in eine Richtung. Die Uhr nimmt Tastencodes wie von der Fernbedienung an, meldet aber nie ihren Zustand zurück.
Ein/Aus ist ein Umschalter. Helligkeit und Uhrzeit ändern sich nur schrittweise.
Home Assistant merkt sich deshalb, was die Uhr nach den gesendeten Befehlen zeigen müsste.
Dieser angenommene Zustand ist im Abschnitt [Angenommener Zustand](#angenommener-zustand) beschrieben.

## Voraussetzungen

- Home Assistant 2025.3 oder neuer
- Ein Bluetooth-Adapter am Home-Assistant-Host, eingerichtet in der Integration Bluetooth
- Eine CLT-Wortuhr mit Bluetooth-Modul in Funkreichweite. Das Modul meldet sich als `BT` mit Ziffern, zum Beispiel `BT22191`.

Hält ein Handy mit CLTRemote die Verbindung, kann Home Assistant die Uhr nicht erreichen.

## Installation

1. In HACS das Menü oben rechts öffnen und „Benutzerdefinierte Repositories“ wählen.
2. `https://github.com/Basti-Fantasti/ha-wortuhr` eintragen, Kategorie „Integration“.
3. „CLT Wortuhr“ herunterladen und Home Assistant neu starten.

Die Integration registriert die Dashboard-Karten selbst. Eine Ressource unter Dashboards muss man nicht anlegen.

## Einrichtung

Home Assistant erkennt eine eingeschaltete Uhr in Reichweite automatisch und zeigt sie unter Einstellungen → Geräte & Dienste an.
Alternativ „Integration hinzufügen“ → „CLT Wortuhr“ wählen. Dann erscheint eine Liste aller gefundenen, noch nicht eingerichteten Uhren.

Die Einrichtung zeigt Name, Adresse und Signalstärke der Uhr. Danach gibt es zwei Möglichkeiten:

- **Identifizieren:** Die Uhr schaltet viermal zwischen an und aus um. So lässt sich prüfen, welche Uhr gemeint ist.
- **Weiter:** Die Uhr wird eingerichtet.

Im letzten Schritt gibt man an, was die Uhr gerade zeigt. Abgefragt werden Ein/Aus, Lichtsensor (automatisch oder manuell) und Region.
Die Region zeigt die Uhr nach einem Druck auf REGION an der Fernbedienung. Nach „Identifizieren“ lohnt ein Blick, ob die Uhr wieder an ist.

## Entitäten

| Entität | Typ | Funktion |
|---|---|---|
| Wortuhr | `light` | Ein/Aus, 7 Farben, Effekt Regenbogen, Helligkeit |
| Farbe | `select` | Rot, Gelb, Grün, Hellblau, Dunkelblau, Pink, Weiß, Regenbogen |
| Übergang | `select` | Normal, Fade, Matrix, Slide |
| Region | `select`, Konfiguration | DE, DE SW, DE BA, DE SA, CH, CH X, EN, FR, IT, NL, ES |
| Lichtsensor (automatische Helligkeit) | `switch`, Konfiguration | an: Helligkeit automatisch, aus: manuell |
| Zeit, Sekunden anzeigen, Heller, Dunkler | `button` | je eine Taste der Fernbedienung |
| Mode, Stunde vor/zurück, Minute vor/zurück | `button`, Konfiguration | je eine Taste der Fernbedienung |
| Roh: Ein/Aus, Farben, Übergänge, Lichtsensor-Taste, Region-Taste | `button`, standardmäßig deaktiviert | sendet die Taste ohne weitere Logik |

Hinweise:

- **Farbe:** Eine angeforderte Farbe wird auf die nächste der 7 Uhrfarben gerundet: Rot, Grün, Dunkelblau, Pink, Weiß, Hellblau, Gelb.
- **Ausgeschaltete Uhr:** Sie ignoriert alle Tasten außer Ein/Aus. Farbe, Übergang, Region, Lichtsensor und Helligkeit lassen sich nur bei eingeschalteter Uhr setzen.
  Eine Farbe über das Licht oder die Auswahl Farbe zu setzen funktioniert trotzdem: Die Integration schaltet erst ein und sendet dann die Farbe.
- **Helligkeit:** Sie wirkt nur bei manueller Helligkeit. Steht der Lichtsensor auf automatisch, schaltet die Integration ihn vorher selbst auf manuell.
  Die Integration fährt erst auf die niedrigste Stufe und zählt dann hoch. Das dauert je nach Stufenzahl einige Sekunden.
  HA-Helligkeit 1 bis 255 verteilt sich gleichmäßig auf alle Stufen. Auf der niedrigsten Stufe zeigt die Balkenanzeige der Uhr keinen Balken, die Buchstaben leuchten aber noch schwach.
  Bei automatischer Helligkeit zeigt das Licht keinen Helligkeitswert. Das Attribut `brightness_level` behält die zuletzt eingestellte Stufe.
- **Heller und Dunkler:** Die Tasten wirken ebenfalls nur bei manueller Helligkeit.
  Jeder Druck ändert die Helligkeit um genau eine Stufe.
  Die Uhr zeigt beim ersten Druck nur die Balkenanzeige. Erst weitere Drücke ändern die Stufe, solange die Anzeige sichtbar ist.
  Sie verschwindet etwa 3 Sekunden nach dem letzten Druck.
  Ist sie nicht sichtbar, sendet die Integration deshalb zwei Drücke.
  War der letzte Druck 2 bis 3,5 Sekunden her, wartet die Integration vorher, bis die Anzeige sicher aus ist.
  Steht der Lichtsensor auf automatisch, sind beide Entitäten nicht verfügbar. Die Fernbedienungskarte sperrt dann ihre Tasten.
- **Sekunden anzeigen:** Die Uhr zeigt einige Sekunden lang die laufenden Sekunden und kehrt dann zur Uhrzeit zurück.
- **Roh-Tasten Lichtsensor und Region:** Ein einzelner Druck zeigt die Einstellung auf der Uhr nur an und schaltet sie nicht um.
  Zum Umschalten dienen der Schalter Lichtsensor und die Auswahl Region.
- **Mode:** Die Taste öffnet das Einstellungsmenü der Uhr. Es bleibt offen, bis man Zeit drückt.
  Tasten im Menü wirken dort womöglich anders, als die Integration annimmt.

Die Verfügbarkeit der Entitäten hängt von der Option „Verbindung halten“ ab:

- **An (Standard):** Die Entitäten sind nicht verfügbar, sobald die Verbindung zur Uhr abreißt, zum Beispiel ohne Strom.
- **Aus:** Die Integration verbindet sich nur zum Senden. Die Verfügbarkeit folgt der Bluetooth-Erkennung von Home Assistant.
  Ist die Uhr nicht mehr per Bluetooth sichtbar, werden die Entitäten erst nach einigen Minuten nicht verfügbar.

## Angenommener Zustand

Alle Zustände der Uhr in Home Assistant sind angenommen. Die Integration leitet sie aus den gesendeten Befehlen ab und behält sie über Neustarts.
Ein Stromausfall der Uhr ändert daran nichts. Ein/Aus, Farbe, Helligkeit, Lichtsensor und Region bleiben auf der Uhr erhalten. Nur die Uhrzeit beginnt neu, bis die Uhr das Funksignal empfängt.

Der angenommene Zustand wird falsch, wenn sich die Uhr ohne die Integration ändert:

- Die IR-Fernbedienung funktioniert weiter, auch bei bestehender Bluetooth-Verbindung. Home Assistant erfährt davon nichts.
- Ein Befehl erreicht die Uhr nicht, zum Beispiel bei schwachem Signal.
- Im Mode-Menü wirken Tasten anders als erwartet.

So korrigiert man ihn:

- In der Fernbedienungskarte das Menü ⋮ öffnen und „Zustand abgleichen“ wählen. Dort lassen sich An, Lichtsensor, Region, Farbe, Übergang und Helligkeitsstufe eintragen.
- Oder den Dienst `clt_wortuhr.set_assumed_state` aufrufen:

```yaml
action: clt_wortuhr.set_assumed_state
data:
  device_id: <Geräte-ID>
  power: true
  color: white
  brightness_level: 10
  transition: normal
  ldr: false
  region: de
```

Außer `device_id` sind alle Felder optional. Der Dienst sendet nichts an die Uhr.
Er überschreibt nur, was Home Assistant annimmt. `brightness_level` reicht von 1 bis zur eingestellten Stufenzahl.

## Optionen

Unter Einstellungen → Geräte & Dienste → CLT Wortuhr → Konfigurieren:

| Option | Standard | Bereich | Zweck |
|---|---|---|---|
| Helligkeitsstufen | 10 | 3 bis 64 | Anzahl der Stufen der Uhr, mitgezählt die niedrigste (Balkenanzeige ohne Balken) |
| Pause zwischen Befehlen | 150 ms | 60 bis 1000 ms | Abstand zwischen zwei gesendeten Befehlen |
| Verbindung halten | an | an/aus | aus: nur zum Senden verbinden und nach 30 Sekunden trennen |

Im Test gingen Befehle erst bei Pausen unter etwa 60 ms verloren. Die 150 ms lassen Reserve für den Bluetooth-Stack von Home Assistant.
Unabhängig von der Pause verliert die Uhr jeden 16. Befehl einer Bluetooth-Verbindung. Die Integration sendet an dieser Stelle den aktuell eingestellten Übergang noch einmal. Das ändert an der Uhr nichts. In der Diagnose erscheint er als `FILLER <Name>`, zum Beispiel `FILLER NORMAL`.
Mehr als 1000 ms sind nicht möglich: Lichtsensor und Region brauchen mehrere Tastendrücke im Abstand von höchstens etwa 1,5 Sekunden.

Eine geänderte Option lädt die Integration neu.

## Dashboard-Karten

Beide Karten stehen im Kartendialog zur Auswahl und haben einen visuellen Editor. Konfiguriert wird nur die Uhr.

**Fernbedienung**

```yaml
type: custom:clt-wortuhr-remote-card
device_id: <Geräte-ID>
show_time: true
```

Die Karte enthält die Tasten der Fernbedienung und zeigt den angenommenen Zustand an. `show_time` blendet die Tasten zum Stellen der Uhrzeit ein (Standard `true`).

**Kachel**

```yaml
type: custom:clt-wortuhr-tile-card
device_id: <Geräte-ID>
```

Die Kachel zeigt An oder Aus, die Helligkeitsstufe als Stufe/Stufenzahl und den Hinweis „angenommen“. Bei eingeschalteter Uhr färbt die Uhrfarbe Symbol und Knopf.
Der Ein/Aus-Knopf schaltet die Uhr. Ein Tippen auf die Kachel öffnet die Fernbedienung als Popup.

Beide Karten verstehen zusätzlich `name`. Ohne `name` zeigen sie den Gerätenamen.

Bekannte Einschränkung: In der Android-App schließt die Zurück-Taste nicht das Popup der Kachel, sondern verlässt die Ansicht.

## Fehlersuche

Die Diagnose der Integration (Geräteseite → Diagnose herunterladen) enthält die Optionen, den angenommenen Zustand, den Verbindungsstatus, die Signalstärke und die letzten gesendeten Befehle. Die Adresse der Uhr ist darin unkenntlich gemacht.

Das Skript `tools/clt_probe.py` spricht die Uhr ohne Home Assistant an, zum Beispiel von einem Windows-PC. Es braucht [uv](https://docs.astral.sh/uv/):

```
uv run tools/clt_probe.py scan
uv run tools/clt_probe.py services <MAC>
uv run tools/clt_probe.py send <MAC> power
uv run tools/clt_probe.py send <MAC> darker --repeat 30 --delay 300
uv run tools/clt_probe.py listen <MAC> --seconds 120
uv run tools/clt_probe.py repl <MAC>
```

`scan` listet Uhren in Reichweite, `services` zeigt die GATT-Dienste, `send` sendet Befehle, `listen` hält die Verbindung und gibt eingehende Daten aus, `repl` öffnet eine interaktive Sitzung.
Die Uhr nimmt nur eine Verbindung an. Vorher die Integration deaktivieren oder „Verbindung halten“ ausschalten.

## Entwicklung

- Python-Tests: `.\tools\run-tests.ps1` führt `pytest` mit `uv` in WSL aus. Weitere Argumente gehen an `pytest`.
- Karten: In `frontend/` mit `npm install` und `npm run build` bauen. Das Ergebnis landet in `custom_components/clt_wortuhr/www/clt-wortuhr-cards.js` und wird eingecheckt. `npm run lint` prüft die Typen, `npm test` die Hilfsfunktionen der Karten.
