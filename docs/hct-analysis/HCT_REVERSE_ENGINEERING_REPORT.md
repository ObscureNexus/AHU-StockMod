# HCT-Systemanalyse – XTRONS IQP94M245P / QCM6125

Stand: 2026-11-14. Statische, nur lesende Analyse der im Ordner vorhandenen APKs. Es wurden keine APKs verändert, neu gebaut oder signiert. Dekompiliert wurde mit JADX 1.5.6; einzelne Methoden konnten nicht vollständig rekonstruiert werden (FactorySettings: 1, Settings: 12, SystemUI: 13 Fehler). Aussagen sind deshalb als **direkt**, **abgeleitet** oder **offen** markiert.

## Umfang und Integrität

| APK | SHA-256 |
|---|---|
| HCTCanBus.apk | `d331e6fd582e629b56f9908571fcb2b5bcc5189a48f0db7480b7860a143c0aae` |
| HCTControlInfo.apk | `3abccf7cc4ecb4243232ae377da1b124eb6487b747a0eeae1bac45f545953209` |
| HCTControlSettings.apk | `7b8a9d9825301a5abd4f5eb539ad7d55f25d9af51d3f9f3f2c90c120e9fefed5` |
| HCTFactorySettings.apk | `73647f077ddbf583f509134710c77381893a5a5f68f78a4576dec345be31f2b6` |
| HCTManagerService.apk | `ea133cf6ccba898b5bb3f6246448f9beb603322b47c9e756e8bccdcfd8adffa8` |
| HCTSettingsMsm13.apk | `1c3b353f1b4dbeb52b4fb8da8b8cfbed4d20e3d22725cefa06962ac11f6334d3` |
| HCTSystemUIMsm13.apk | `c0698dfa2cd1c646a8d9f1aaaef92a38252c633a4cb4c3576bbc58b11f28eee1` |
| HCTWheelStudy.apk | `062c0e40a9fc571279e9259c302a006a089b67a3b15ed1dfd912c365baf6cbb3` |

`HCTBackView.apk` und `HCTBlueToothManager.apk` waren nicht vorhanden. Rückfahrkamera- und Bluetooth-Aussagen bleiben daher unvollständig.

## Wichtigste Ergebnisse

### Lautstärke

**Direkt:** `com.microntek.VOLUME_SET` ist nicht der physische Tastenpfad. Bei `type=add/sub` verändert `MicrontekServer` die Lautstärke für diese Konfiguration um `KEY_VOLMAX / 10`; bei Standard-Maximum 30 sind das 3 Schritte. Der Extra-Wert `volume` ist ein Prozentwert: `KEY_VOLMAX × volume / 100`. Daher ergibt `volume=1` bei Ganzzahldivision 0 und ist kein Befehl für Lautstärkestufe 1.

**Direkt:** Die physischen/OEM-Tasten verwenden HCT-Keycodes 273 (lauter) und 281 (leiser). Beide landen über `DoPressKeyTask` bei `MTCAdjVolume`; dort wird genau um 1 erhöht bzw. verringert, anschließend gespeichert und der OEM-Lautstärkedialog angezeigt.

Sicherer Test im Stand:

```sh
am broadcast -a com.microntek.irkeyDown --ei keyCode 273
am broadcast -a com.microntek.irkeyDown --ei keyCode 281
```

Erwartung: jeweils genau ein Schritt plus OEM-Popup. Risiko: niedrig, abgesehen von der normalen Änderung der Audiolautstärke.

### Display, Helligkeit und Power

**Direkt:** Keycode 332 ruft `IRsetBrightness()` auf. Die Routine zyklisiert die OEM-Stufen 10, 51, 102, 153, 204 und 255, schreibt `cfg_backlight` und sendet `com.android.intent.action.SHOW_BRIGHTNESS_DIALOG`. Das passt zum bereits beobachteten Verhalten.

**Direkt:** Keycode 13 ruft `setBackOnoff()` auf und reicht `ctl_key=13` an `CarManager` weiter. SystemUI verwendet denselben Parameter beim langen Druck auf die Lichttaste. Das ist ein Backlight-/Display-Umschalter, nicht der nachgewiesene Fahrzeug-Sleep-Pfad.

```sh
am broadcast -a com.microntek.irkeyDown --ei keyCode 13
```

Erwartung: Backlight aus/an. Risiko: mittel, weil der Bildschirm dunkel werden kann; nur im Stand und mit bekannter physischer Rückholmöglichkeit testen.

**Direkt:** `com.microntek.BLIGHT_SET --ei level N` wird dynamisch empfangen, auf 0…255 begrenzt und an die HCT-Hintergrundbeleuchtung weitergegeben. Der früher getestete Action-Name `com.microntek.light` ist in diesem Pfad nicht belegt.

```sh
am broadcast -a com.microntek.BLIGHT_SET --ei level 102
```

Risiko: mittel; verändert unmittelbar die Helligkeit. Zuerst aktuellen Zustand notieren.

**Abgeleitet:** `PowerManager.goToSleep()` existiert im SystemUI-Lockscreen-Pfad, ist aber nicht als allgemeiner Broadcast dieser APKs exportiert. Key 519 steht für Screen-Clock/Screensaver, nicht für hartes Display-Aus. Ein sicherer Shell-Schlafbefehl lässt sich aus den APKs nicht belegen.

### Home, Recent und Split Screen

**Direkt:** Keycode 310 ist Home. `MicrontekServer` startet/injiziert Home; SystemUI sendet für seine Home-Schaltfläche ebenfalls 310. Dass aShell dabei minimiert wird, ist somit erwartetes Verhalten.

**Direkt:** Recent wird in SystemUI mit 950 ms entprellt und ruft `toggleRecentApps()` auf. Der lange Druck prüft Multiwindow-Unterstützung und `resizeMode`, öffnet Recent und sendet nach 600 ms `com.hct.split.screen`.

**Direkt:** SystemUI registriert außerdem `com.microntek.splitscreen`. Dieser Pfad prüft dieselben Voraussetzungen und öffnet Recent, sendet danach jedoch denselben eingegangenen Intent erneut. Das kann eine Broadcast-Schleife bzw. wiederholte Verarbeitung verursachen und ist eine plausible Ursache für instabiles Verhalten. Bis zur Laufzeitprüfung nicht als Testbefehl verwenden.

### Lenkradtasten

**Direkt:** WheelStudy liest und schreibt `cfg_swkey=` über `android.microntek.CarManager`. Das Format sind exakt 72 kommagetrennte Ganzzahlen, also 24 Dreiergruppen:

```text
Rohwert,Keycode-kurz,Keycode-lang, ... (24 Gruppen)
```

Im CAN-Lernmodus ist Gruppe 0 ein Header (`0,1,canbustype`); die eigentlichen Einträge beginnen danach. Während der Oberfläche wird `rpt_key_mode=swkey` oder `cankey` gesetzt, beim Verlassen wieder `normal`. Damit liegt die Persistenz hinter `CarManager`/MCU-Konfiguration, nicht in SharedPreferences der APK.

Die vollständige Symboltabelle steht in `HCT_KEYCODE_TABLE.md`. Ein Label in WheelStudy beweist allein noch nicht, dass die Funktion in jeder Gerätevariante aktiv ist; separat bestätigte Laufzeitpfade sind dort markiert.

### MCU/CAN-Grenze

**Direkt:** HCTCanBus öffnet `/dev/ttyV0` mit 38400 Baud über Androids versteckten `SerialManager`. TPMS-Varianten verwenden `/dev/ttyV1`. Alternativ verbindet sich die APK mit `127.0.0.1:8885`, meldet `CanBusData,CanBusAvm` an und überträgt längenpräfixierte JSON-Nachrichten.

**Direkt:** Keine der untersuchten APKs enthält eigene Bibliotheken unter `lib/` oder einen `System.loadLibrary`-Aufruf für den zentralen MCU-Zugriff. `CarManager`, `MfiManager`, versteckte Frameworkklassen und der lokale Port 8885 liegen außerhalb des gelieferten APK-Satzes. Der tatsächliche Binder-/Native-Gateway und dessen Berechtigungsprüfung können daher nicht vollständig rekonstruiert werden.

## Priorisierte nächste Schritte

1. Im Stand die beiden Key-Broadcasts 273/281 testen und aktuelle/anschließende Lautstärke protokollieren.
2. Key 13 nur mit physischer Rückholmöglichkeit testen; danach 332 zur Kontrolle.
3. Vor Änderungen `cfg_swkey=` auslesen und sichern, sofern ein vorhandenes Diagnosewerkzeug `CarManager.getParameters()` anbietet. Nicht blind überschreiben: ein falscher 72er-String kann alle Tastenbelegungen ersetzen.
4. Für die noch offenen Kamera-/Bluetooth-Pfade `HCTBackView.apk` und `HCTBlueToothManager.apk` ergänzen.
5. Für vollständige Binder-Transaktionen die Framework-Dateien mit `android.microntek.CarManager`/AIDL sowie den Dienst hinter TCP 8885 sichern. Ohne diese Dateien keine `service call`-Nummern raten.

## Aussagegrenzen

- Statische Erreichbarkeit bedeutet nicht automatisch, dass SELinux, Android-Version oder Laufzeitkonfiguration den Aufruf zulassen.
- Dynamische Receiver in privilegierten Apps sind in den Quellen ohne Sender-Permission registriert; die effektive Exportierbarkeit hängt zusätzlich von Framework-/Target-SDK-Verhalten ab.
- Die Dasaita-G13-V2-ROM ist nach dem realen Flashversuch inkompatibel und wird hier nicht als Grundlage verwendet.
