# Direkt ansprechbare HCT-Schnittstellen

Statische Analyse, Stand 2026-11-14. **Belegt** heißt: Receiver und Verarbeitung sind im APK-Code vorhanden. **Laufzeit offen** heißt: Wirkung auf dem IQP94M245P ist noch nicht praktisch bestätigt. Gefährliche Update-, Reset- und frei durchgereichte Parameterpfade werden nicht als Test empfohlen.

## Risikoarme Kandidaten

| Action | Extras | Interner Pfad / erwartete Wirkung | Status |
|---|---|---|---|
| `com.microntek.irkeyDown` | `keyCode` (int) | OEM-Keydispatcher; siehe Keycode-Tabelle | belegt; 332 auf Gerät bestätigt |
| `com.microntek.irkeyUp` | `keyCode` (int) | Loslassen einer OEM-Taste | belegt, Laufzeit offen |
| `com.microntek.setVolume` | keine | liest aktuellen OEM-Wert und zeigt/schließt Lautstärkedialog | belegt, Laufzeit offen |
| `com.microntek.VOLUME_SET` | `type=add|sub` oder `volume` (int, Prozent) | Lautstärke ohne physischen ±1-Pfad | belegt; ±3 beobachtet |
| `com.microntek.BLIGHT_SET` | `level` (int) | direkte HCT-Helligkeit, intern 0…255 begrenzt | belegt, Laufzeit offen; mittleres Risiko |
| `com.microntek.app` | `app=music|movie|radio|dvd|navi`; Radio optional `extra` (int Frequenz) | startet OEM-Quellen-/Navi-App | belegt, Laufzeit offen |
| `com.microntek.playmusic` | keine | startet Musik, falls nicht aktiv | belegt, Laufzeit offen |
| `com.microntek.radio.power` | keine | startet Radio, falls nicht aktiv | belegt, Laufzeit offen |
| `com.microntek.ipod.play` | keine | startet passende iPod-App, abhängig von Ausstattung | belegt, Laufzeit offen |
| `com.microntek.widget.btplay` | keine | BT-Music-Zweig vorhanden; konkrete Wirkung im dekompilierten Zweig nicht sichtbar | teilweise belegt |
| `com.hct.split.screen` | keine | betätigt in der aktiven Recent-Ansicht die Split-Schaltfläche; erster Task wird ausgewählt | belegt in `Launcher3QuickStep.apk`; nur bei offener Übersicht |

Beispielbefehle:

```sh
am broadcast -a com.microntek.setVolume
am broadcast -a com.microntek.app --es app music
am broadcast -a com.microntek.app --es app radio
am broadcast -a com.microntek.irkeyDown --ei keyCode 273
am broadcast -a com.microntek.irkeyDown --ei keyCode 281
```

## Split-Screen gezielt auslösen

Der belastbare OEM-Ablauf besteht aus zwei getrennten Schritten:

```sh
# 1. Recent Apps öffnen und warten, bis ein Task fokussiert ist
am broadcast -a com.microntek.irkeyDown --ei keyCode 365

# 2. In der geöffneten Übersicht die Split-Aktion auslösen
am broadcast -a com.hct.split.screen
```

Danach ist die zweite App in der Übersicht auszuwählen. Der zweite Befehl allein hat außerhalb der `RecentsActivity` keinen Empfänger. Ob Keycode 365 auf dem Gerät den gewünschten Recent-Pfad öffnet, sollte zunächst einzeln geprüft werden; alternativ Recent über die sichtbare SystemUI-Taste öffnen.

## Zustände abfragen

`com.microntek.request.event` erwartet `type` als String. Der Code prüft Teilstrings, daher können mehrere Begriffe gemeinsam angefordert werden. Antworten kommen als `com.microntek.report.event` mit `type` und `value`.

| angeforderter Typ | Antworttyp | Datentyp |
|---|---|---|
| `handbrake` | `handbrake` | boolean |
| `headlight` | `headlight` | boolean |
| `backview` | `backview` | boolean |
| `power` | `power` | boolean |
| `volume` | Lautstärkestatus | int |
| `reardiaplay` (Schreibfehler im Code) | keine normale Statusantwort; ruft Dual-Screen-Umschaltung auf | Seiteneffekt, nicht testen |

Sicherer passiver Testaufbau:

```sh
am broadcast -a com.microntek.request.event --es type handbrake
am broadcast -a com.microntek.request.event --es type headlight
am broadcast -a com.microntek.request.event --es type backview
am broadcast -a com.microntek.request.event --es type power
am broadcast -a com.microntek.request.event --es type volume
```

Die Antwort ist mit einem Broadcast-Monitor oder Logcat zu erfassen; `am broadcast` zeigt die asynchrone Antwort nicht automatisch an. Laufzeit und Exportverhalten sind noch offen.

Zusätzliche spontane Reports aus `CarManager` umfassen `key`, `ajx`, `screen_onoff` und `car_info`. `com.microntek.biglight.state` führt zum Lesen von `sta_ill=` und zum Broadcast `com.microntek.carlight` mit String-Extra `state`.

## Paketsteuerung

| Action | Extras | Wirkung | Risiko |
|---|---|---|---|
| `com.microntek.startpackage` | `package`, optional `class` | expliziter App-Start | mittel |
| `com.microntek.closepackage` | `package` | OEM-Apps speziell, andere Pakete über Prozessmanager schließen | hoch; nicht blind testen |
| `com.microntek.clear` | optional `mode` (0/1) | Prozessbereinigung, kann Apps schließen | hoch |
| `com.microntek.active` | keine | interner Aktivitäts-/Audiozustand | Wirkung nicht ausreichend isoliert |
| `com.microntek.beep` | keine | `ctl_beep=1` | niedrig, Laufzeit offen |
| `com.microntek.prompt` | `package`, `state=on|off` | Voice-Prompt-Routing | mittel |

## Nur dokumentieren, nicht testweise senden

- `com.microntek.hctreboot`
- `android.microntek.update.mcu`
- `com.microntek.canbus.UpdateService`
- `com.microntek.clear`
- frei durchgereichte `parameter`-Schnittstellen in Integrations-/CarPlay-Pfaden
- `com.microntek.install.xrross.launcher` und die Property-Pfade `sys.hct.install.*` / `sys.hct.copy.*`
- `com.microntek.splitscreen` wegen möglicher erneuter Aussendung desselben Intents
- `com.microntek.power`, `com.microntek.power.offdone`, `ctl_reset=0`

## Einschränkung

Die dynamischen Receiver werden ohne sichtbare Sender-Permission registriert. Ob aShell sie erreicht, hängt zusätzlich von Android-13-Receiverregeln, Target-SDK, SELinux und OEM-Framework ab. Deshalb sind die Tabellen keine Behauptung, dass jeder Aufruf bereits praktisch funktioniert.
