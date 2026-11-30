# Exportierte und dynamische HCT-Schnittstellen

Diese Liste trennt manifest-exportierte Komponenten von nur zur Laufzeit registrierten Broadcasts. `exported=true` ohne Permission bedeutet nicht, dass jede Operation praktisch funktioniert; System-UID, SELinux und interne Prüfungen können zusätzlich begrenzen.

## HCTManagerService (`android.microntek.service`, UID `android.uid.system`)

| Typ | Komponente / Action | Permission | Bewertung |
|---|---|---|---|
| Service | `ManageService` / `com.microntek.service.start` | keine | exportiert; `onBind()` liefert null |
| Service | `MicrontekServer` / `com.microntek.carserver` | keine | exportiert; `onBind()` liefert null, Kernlogik über Start + Receiver/CarManager |
| Service | `MicrontekTimeUpdateServer` / `com.microntek.timeupdateserver` | keine | exportiert |
| Receiver | `MicrontekReceiver` / `BOOT_COMPLETED` | keine | exportiert |

Wichtige dynamisch registrierte Actions ohne im Code sichtbare Sender-Permission:

| Action | Eingaben / Wirkung |
|---|---|
| `com.microntek.irkeyDown` | `keyCode` → OEM-Keypfad |
| `com.microntek.irkeyUp` | Key-release-Pfad |
| `com.microntek.VOLUME_SET` | `type=add/sub` oder Prozent-Extra `volume` |
| `com.microntek.setVolume` | OEM-Lautstärkedialog |
| `com.microntek.BLIGHT_SET` | `level` 0…255 |
| `com.microntek.screensaver` | Screensaver/Clock-bezogener Pfad |
| `com.microntek.sync` | CAN-/Synchronisationsdaten |

Ausgehende, wichtige Actions sind unter anderem `com.microntek.VOLUME_CHANGED`, `com.microntek.recent` und `com.android.intent.action.SHOW_BRIGHTNESS_DIALOG`.

## HCTCanBus (`android.microntek.canbus`, UID `android.uid.system`)

Alle folgenden manifestierten Komponenten sind ohne Komponenten-Permission exportiert:

| Typ | Komponente | Action |
|---|---|---|
| Activity | `Canbus20Activity` | `com.microntek.Canbus20Activity` |
| Activity | `log.CanBusLogActivity` | Launcher/Main |
| Activity | `air.AirControlActivity` | Launcher/Main |
| Service | `CanBusServer` | `com.microntek.canbusserver` |
| Service | `AirServer` | `com.microntek.AirServer` |
| Service | `DoorServer` | `com.microntek.DoorServer` |
| Service | `RadarServer` | `com.microntek.RadarServer` |
| Service | `Ajxserver` | `com.microntek.ajxService` |
| Service | `ParkServer` | `com.microntek.ParkServer` |
| Service | `WarningServer` | `com.microntek.WarningServer` |
| Service | `update.UpdateService` | `com.microntek.canbus.UpdateService` |
| Service | `BsdServer` | `com.microntek.canbus.BsdServer` |
| Receiver | `CanBusReceiver` | Boot, Launcher started, User initialize, Pre-boot |

Interne Hardwaregrenzen: `/dev/ttyV0` @ 38400, TPMS `/dev/ttyV1`, alternativ TCP `127.0.0.1:8885`. Der TCP-Dienst selbst gehört nicht zur APK.

## WheelStudy, Control und Factory

| APK | Exportierte Komponente | Schutz |
|---|---|---|
| HCTWheelStudy | `com.hct.wheelstudy.MainActivity` (Launcher) | keine |
| HCTControlInfo | `com.microntek.controlinfo.MainActivity` (Launcher) | keine |
| HCTControlSettings | `com.microntek.controlsettings.MainActivity` (Launcher) | keine |
| HCTFactorySettings | `com.hct.factory.Factory_Settings` | `android.permission.HCT_FACTORY` |

Bei den ersten drei ist `exported` nicht explizit gesetzt, ergibt sich aber aus dem Intent-Filter der manifestierten Launcher-Activity.

## HCTSettingsMsm13

Das Paket ist ein vollständiger, OEM-erweiterter AOSP-Settings-Fork unter `android.uid.system`. Die vielen Standard-Android-Settings-Intents (WLAN, Display, Apps, Sicherheit usw.) bleiben erwartungsgemäß exportiert. HCT-spezifische exportierte Oberflächen sind:

| Typ | Komponente / Action | Schutz |
|---|---|---|
| Activities | `GpsAppChoose`, `MusicAppChoose`, `WindowsAppChoose`, `VideoAppChoose`, `VoiceAppChoose`, `BootRunAppChoose` | keine |
| Activity | `GpsMonitor` / `com.android.settings.GPS_MONITIOR` | keine |
| Activity | `DialogSettings` | keine |
| Activity | `UpdateAndRebootActivity` | keine Komponenten-Permission |
| Activity | `AmpSetup` | keine |
| Activity | `WheelKeysStudy` | keine |
| Activity | `VolGainActivity` | keine |
| Activity | `CarSettingsDashboardActivity` | keine |
| Service | `com.android.settings.hct.McuUpdate` / `android.microntek.update.mcu` | keine Komponenten-Permission |
| Receiver | `com.android.settings.hct.NaviAppListen` | keine; Package add/remove |

`UpdateAndRebootActivity` und besonders `McuUpdate` sind sicherheitskritische Oberflächen. Ihre Exportierung ist direkt belegt; ein ungefährlicher Test wurde bewusst nicht vorgeschlagen, da Firmware-/Reboot-Nebenwirkungen möglich sind.

## HCTSystemUIMsm13

Das Paket ist ein OEM-erweiterter AOSP-SystemUI-Fork unter `android.uid.systemui`. Manifest-exportierte Standardoberflächen umfassen u. a. USB-Dialoge (meist `MANAGE_USB`), Wallpaper/Dream-Services, Tuner/Demo, MediaProjection, PeopleProvider sowie MediaOutput- und KeyboardShortcut-Receiver.

HCT-relevante dynamische Actions:

| Action | Wirkung / Status |
|---|---|
| `com.microntek.VOLUME_CHANGED` | aktualisiert OEM-Lautstärkeanzeige |
| `com.microntek.splitscreen` | öffnet Recent nach Prüfungen und sendet Action erneut; Schleifenrisiko |
| `com.hct.split.screen` | Empfänger in `Launcher3QuickStep.apk`; ruft in der aktiven `RecentsActivity` die normale Split-Auswahl auf |
| `com.canbus.degrees360` | Sichtbarkeit der 360°-Schaltfläche |

## Nach Firmware-Extraktion als Binder-API belegt

Die drei Manager-Services geben in ihren APK-`onBind()`-Pfaden keinen nutzbaren Binder zurück. Die Firmwareanalyse belegt jedoch den separaten Framework-Service `carservice`: `android.microntek.CarManager` und `ICarService` liegen in `framework.jar`, die Serverimplementierung `com.android.server.microntek.CarService` liegt in `services.jar`. Die Transaktionsnummern sind in `HCT_BINDER_METHODS.md` dokumentiert.

## Fehlende Abdeckung

`HCTBackView.apk` und `HCTBlueToothManager.apk` fehlen. Damit sind deren manifestierte Komponenten, Broadcasts und etwaige Binder-/Hardwarepfade nicht in dieser Liste enthalten.
