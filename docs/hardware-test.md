# Hardwaretest CLT-Wortuhr

Werkzeug: `uv run tools/clt_probe.py` unter Windows, im Projektverzeichnis.
`<MAC>` durch die Adresse aus T1 ersetzen. Die Uhr steht in Sichtweite.
Die IR-Fernbedienung bereitlegen.

## T1 Scan
`uv run tools/clt_probe.py scan`
- Name: `BT22191` (beworben als `BT22191\r\n`)  MAC: `20:91:48:2C:85:F8`  RSSI: −57 … −58
- service_uuids im Advertisement (enthält `0000ffe0-…`?): ja, nur `0000ffe0-…`

## T2 GATT-Dienste
`uv run tools/clt_probe.py services <MAC>`
- Eigenschaften von `0000ffe1-…` (erwartet: `write-without-response`, `notify`): `read`, `write-without-response`, `notify`.
  Verbindungsaufbau unter Windows 1,3 – 3 s.

## T3 Grundfunktion
`uv run tools/clt_probe.py send <MAC> power --delay 2000` zweimal ausführen.
- Uhr geht aus und wieder an? ja

## T4 Rückmeldungen
`uv run tools/clt_probe.py listen <MAC> --seconds 120`, währenddessen Tasten auf der IR-Fernbedienung drücken.
Danach `send <MAC> red green --listen 10`.
Für diesen Test `listen` und `send` verwenden, nicht `repl`: Nach einem Reconnect im REPL sind die
Notifications nicht mehr aktiv.
- Kommen NOTIFY-Zeilen? Inhalt: nein. Weder bei IR-Tasten (Farbe, Stunde ±, Helligkeit) noch nach
  eigenen Befehlen. Die IR-Fernbedienung funktioniert bei bestehender BLE-Verbindung.

## T5 Helligkeitsstufen
`uv run tools/clt_probe.py repl <MAC>`, dann:
1. `darker*30` → Uhr steht sicher am Minimum
2. `brighter` einzeln senden und mitzählen, bis sich nichts mehr ändert
- Wirkt nur bei manueller Helligkeit (`ldr` auf M). Bei LDR = A ändert sich nichts sichtbar.
  Die Uhr zeigt die Stufe kurz als Balkengrafik an.
- Anzahl sichtbarer Stufen (inkl. Minimum): 10 (Minimum + 9 Stufen; vom Minimum aus
  ist nach 9 × `brighter` das Maximum erreicht)
- Korrektur aus der Abnahme am 2026-12-16: Die dunkelste Stufe ist nicht „aus“. Die Balkenanzeige
  zeigt dort 0 Balken, die Buchstaben leuchten schwach weiter. Mit der Fernbedienung geht die
  Anzeige linear von 0 bis 9 Balken. Der 1. Druck auf Heller/Dunkler zeigt nur die Balkenanzeige,
  erst jeder weitere Druck ändert die Stufe. Die Anzeige bleibt etwa 3 s nach dem letzten Druck stehen.
- Verhalten beim weiteren `darker` am Minimum (bleibt / springt): bleibt
- Verhalten beim weiteren `brighter` am Maximum (bleibt / springt): bleibt

## T6 Farbe bei ausgeschalteter Uhr
`repl`: `power` (Uhr aus), dann `red`.
- Geht die Uhr dabei an? nein. Die Farbe wird im ausgeschalteten Zustand auch nicht übernommen:
  nach `power` leuchtete die Uhr in der vorherigen Farbe (blau), nicht rot.

## T7 Minimale Befehlspause
`repl`: `delay 300`, `darker*30`, `delay <d>`, `brighter*3`. Zählen, ob genau 3 Stufen heller.
Für d = 300, 150, 100, 50, 20 wiederholen.
Die SENT-Zeilen zeigen den tatsächlich gemessenen Abstand (`+…ms`). Den Wert der 2. und 3. Zeile
eintragen, nicht `d`. Die 1. Zeile misst den Abstand zur vorherigen Eingabe.
Windows rundet kurze Pausen auf etwa 16 ms auf. Home Assistant nutzt einen anderen Bluetooth-Stack,
der Wert ist deshalb nur ein Richtwert.
Gemessen mit `hour_plus`/`hour_minus` × 3 statt Helligkeit (Uhrzeit ablesbar):
~110 ms: 3/3, ~60 ms: 3/3, ~25 – 31 ms: 2/3.
- Kleinste gemessene Pause ohne verlorene Befehle: 60 ms → Default = doppelter Wert, mind. 100 ms
  → 150 ms bleibt (Reserve für den BLE-Stack von HA)

## T8 Bedeutung von Region, Mode, Time, Seconds
Jede Taste einmal per `repl` senden und beobachten.
Gemeinsames Muster bei `region`, `ldr`: Der 1. Druck zeigt nur die aktuelle Einstellung, jeder
weitere Druck innerhalb von ~1,5 s schaltet weiter. Danach kehrt die Anzeige von selbst zur Uhrzeit zurück.
- region: Sprache/Schreibweise, 11 Einträge im Kreis:
  DE → DE SW → DE BA → DE SA → CH → CH X → EN → FR → IT → NL → ES → DE
- mode: öffnet ein Einstellungsmenü (Anzeige „A“, weiter u. a. „C/O∃“, „RSNO“), das nicht von
  selbst schließt. `time` verlässt es. Bedeutung der Menüpunkte unbekannt.
- time: zurück zur Uhrzeitanzeige, beendet auch das `mode`-Menü
- seconds: zeigt einige Sekunden lang die laufenden Sekunden, dann zurück zur Uhrzeit. Kein
  dauerhafter Schalter.
- ldr: 1. Druck zeigt „A“ (automatisch) bzw. „M“ (manuell), 2. Druck schaltet um.

## T9 Dauerverbindung
`uv run tools/clt_probe.py listen <MAC> --seconds 900`
Ein Verbindungsabbruch durch das Modul erscheint als `DISCONNECTED (link lost …)`.
`disconnected (requested)` am Ende ist das normale Beenden.
- Trennt das Modul von sich aus? Nach wie vielen Sekunden? nein, 900 s ohne Abbruch
- Funktioniert die IR-Fernbedienung, solange BLE verbunden ist? ja (in T4 geprüft)

## T10 Zustand nach Stromausfall
Uhr kurz vom Strom trennen.
- Zustand danach (an/aus, Farbe, Helligkeit, LDR, Sekunden): alles erhalten (an, blau, maximale
  Helligkeit, LDR = M, Region DE). Nur die Uhrzeit startet mit einem Standardwert, bis das
  Funksignal empfangen wird.

## Ergebnis → Defaults

| Konstante | Datei | Wert vorher | Wert nachher |
|---|---|---|---|
| `DEFAULT_BRIGHTNESS_STEPS` | `const.py` | 10 | 10 (Minimum: 0 Balken, Buchstaben sichtbar) |
| `DEFAULT_COMMAND_DELAY_MS` | `const.py` | 150 | 150 (Ausfälle erst unter ~60 ms) |
| Farbe schaltet ein | `light.py` `async_turn_on` | nein | nein, Farbe wird bei „aus“ ignoriert |
| Notifications auswerten | Design | nein | nein, das Modul sendet nichts |
| `seconds` | Design | Schalter | Taste (nur kurze Anzeige) |
| `ldr` umschalten | Design | 1 × `ldr` | 2 × `ldr` (1. Druck zeigt nur an) |
| Helligkeit setzen | Design | direkt | nur bei LDR = M wirksam |
| Region | Design | rohe Taste | Auswahlliste, 11 Einträge |

Getestet am 2026-12-15 mit `BT22191`, Windows 11, bleak 3.1.0.

## Abnahme Integration – verlorene Befehle

Bei der Abnahme der Integration am 2026-12-16 fehlte bei längeren Folgen von Helligkeitsbefehlen
eine Stufe. Gemessen mit `BT22191` über Home Assistant:

- Folgen mit 13 und 14 Befehlen kamen vollständig an.
- Folgen mit 17 und 21 Befehlen verloren genau einen Befehl, bei 150, 300 und 1000 ms Pause.
- Bei 1000 ms Pause war zu sehen, dass der 17. Befehl keine Wirkung hatte.
- 18 Befehle in zwei Aufträgen verloren ebenfalls einen Befehl.
- 19 Befehle mit 5 s Pause dazwischen verloren ebenfalls einen. Die Pause und die Rückkehr der
  Anzeige zur Uhrzeit setzen die Zählung nicht zurück.
- Nach dem Neuladen der Integration (neue BLE-Verbindung) verloren zwei 21er-Folgen nacheinander
  je einen Befehl: Schreibvorgang Nr. 17 und Nr. 33 der Verbindung.

Ergebnis: Die Uhr verliert jeden 16. Schreibvorgang seit dem Verbindungsaufbau (Nr. 17, 33, 49 …),
unabhängig von der Pause. Ein neuer Verbindungsaufbau startet die Zählung neu. Die Hersteller-App
sendet dasselbe Format, geprüft wurde sie darauf nicht. Alle Befehle haben 8 Ziffern. Ob die Uhr Befehle
oder Bytes zählt (16 × 9 = 144), lässt sich daher nicht unterscheiden.

Erster Versuch (Commit 03f9e82): Vor dem 17. Schreibvorgang ging ein Füllbefehl `00000000\n`
hinaus, 9 Byte wie ein echter Befehl. Der Nachtest lief nach einem Neustart von Home Assistant
auf einer neuen Verbindung ohne vorherige Befehle. Eine Fahrt auf 100 % (12 × Dunkler, 9 × Heller)
endete trotzdem eine Stufe zu niedrig. Der Füllbefehl war dabei Schreibvorgang Nr. 17.

Ergebnis daraus: Die Uhr zählt nur gültige Befehle. Einen ungültigen Code verwirft sie, ohne ihn zu
zählen. Verloren geht also der 17., 33., 49. … gültige Befehl der Verbindung.

Abhilfe: `CltClient` zählt die Schreibvorgänge der aktuellen Verbindung, Füllbefehle mitgezählt.
Vor jedem Befehl, der verloren ginge, sendet er den aktuell angenommenen Übergang (Normal, Fade,
Matrix oder Slide) noch einmal. Diese Taste ist gültig und ändert an der Uhr nichts, wenn sie
wiederholt wird. Nach dem Füllbefehl wartet er die Befehlspause ab, höchstens aber 150 ms.
So behalten Lichtsensor und Region ihr 1,5-s-Fenster. Dann folgt der eigentliche Befehl. Der Füllbefehl
ändert den angenommenen Zustand nicht und steht in der Diagnose als `FILLER <Name>`, zum Beispiel
`FILLER NORMAL`.
