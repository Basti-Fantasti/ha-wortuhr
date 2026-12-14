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
Für diesen Test `listen` und `send` verwenden, nicht `repl`: Nach einem Reconnect im REPL sind die
Notifications nicht mehr aktiv.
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
| Farbe schaltet ein | `light.py` `async_turn_on` | nein | |
| Notifications auswerten | Design | nein | |
