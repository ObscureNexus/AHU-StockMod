# Stock-ROM ↔ Mod: vollständiger Vergleich (XTRONS IQP94M245P, HCT LF2)

Stand: 2026-11-23 abends. Gerät: XTRONS IQP94M245P (QCM6125), HCT/Microntek-Firmware **LF2 `SC138_V2_13`** (Build `Doro/S10A/QCM6125:13/S10A_123/eng.hct.20260717.154837`), Android 13 (QSSI) auf Android-11-Vendor, Kernel 4.14.190, A/B mit Virtual A/B (ohne Kompression), Bootloader entsperrt.

**Zwei Mod-Stände – nicht verwechseln:**
- **v1** läuft zurzeit am Gerät (eingespielt über das Recovery). Datei `ota-mod/lf2-mod-ota.v1-geflasht.zip`.
- **v2** ist der nächste Build (dieses Dokument beschreibt v2 und markiert die Unterschiede zu v1). Fertige Datei: `ota-mod/lf2-mod-ota.zip`. 1.605.933.052 Byte. SHA-256 `7b0269ed8c8bf95f1752a870a0095be6ecff30b295a1d6d422eb775c400a377d`. v2 ist **nicht** am Gerät getestet.
„Läuft“ heißt hier: vom Nutzer als einwandfrei gemeldet, nicht systematisch abgenommen.

---
## 1. Überblick: welche Teile der ROM wurden angefasst?
Die OTA enthält 13 Partitionen. Verändert sind **6**, unverändert (bitgleich zum Hersteller) **7**.

| Partition | Stock | Mod | Änderung |
|---|---|---|---|
| `boot` | Stock-Kernel/Ramdisk | **Magisk 31.1** gepatcht, `PREINITDEVICE=mmcblk0p44` (neu in v2) | geändert |
| `vbmeta` | Hersteller (RSA4096-Testschlüssel) | neu signiert (Hash des neuen `boot`), gleiche Struktur | geändert |
| `vbmeta_system` | Rollback-Index 1659657600 | neu gebaut für neue Hashbäume (RSA2048-Testschlüssel, Rollback-Index unverändert) | geändert |
| `system` | 1.224.921.088 B | 1.240.326.144 B | Apps entfernt (21), Dateisystem neu |
| `system_ext` | 1.190.653.952 B | 1.496.379.392 B | Apps entfernt (19), neu: Werkzeug-App, `user-apps/` (12 APKs, 431.6 MiB); 2 APKs gepatcht |
| `product` | 1.573.109.760 B | 1.102.651.392 B | Apps entfernt (22), neu: Vulcan, Overlay |
| `vendor`, `devcfg`, `dtbo`, `recovery`, `rpm`, `tz`, `xbl` | Stock | Stock | **unverändert** |

Nicht angefasst: MCU, `modem`, `persist`, `fsg`, `modemst*`, `userdata`, alle Partitionen außerhalb der OTA. Die Partitionsgrößen (Dynamic-Partitions-Gruppe `qti_dynamic_partitions`, 6.438.256.640 B) bleiben, die vier dynamischen Partitionen belegen jetzt rund 4,3 GB.

## 2. Entfernt (Stock → Mod)
Anzahl Apps/Einträge in den App-Ordnern: `system` 94 → 73, `system_ext` 57 → 39, `product` 49 → 29.
Insgesamt entfernt: **62 Einträge**, rund 834.4 MiB (system 31.8 MiB, system_ext 324.1 MiB, product 478.5 MiB).
Auch die vorkompilierten `oat`-Dateien der entfernten und ersetzten Apps sind weg.

### 2.1 `/system`
| Pfad | Name | Paket | Version | Größe | Grund |
|---|---|---|---|---:|---|
| `/system/app/BluetoothMidiService` | Bluetooth MIDI Service | `com.android.bluetoothmidiservice` | 13 | 28 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/system/app/BookmarkProvider` | Bookmark Provider | `com.android.bookmarkprovider` | 13 | 25 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/EasterEgg` | Android S Easter Egg | `com.android.egg` | 1.0 | 4.8 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/HCTAutoTest` | Auto Test | `com.microntek.autotest` | 1.0 | 61 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/HCTExactCalculator13` | Calculator | `com.android.calculator2` | 13 | 1.0 MiB | HCT-Standardapp (Kalender/Uhr/Galerie/Rechner), nicht benötigt |
| `/system/app/HCTFileBrowser` | FileBrowser | `com.microntek.FileBrowser` | 3.0.0 | 1.4 MiB | Dateimanager – ersetzt durch Twig (Nutzer-App) |
| `/system/app/HTMLViewer` | HTML Viewer | `com.android.htmlviewer` | 13 | 25 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/PartnerBookmarksProvider` | – | `com.android.providers.partnerbookmarks` | 13 | 20 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/PrintRecommendationService` | Print Service Recommendation Service | `com.android.printservice.recommendation` | 1.3.0 | 128 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/PrintSpooler` | Print Spooler | `com.android.printspooler` | 13 | 1.0 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/Protips` | Home screen tips | `com.android.protips` | 1.0 | 163 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/Stk` | SIM Toolkit | `com.android.stk` | 13 | 3.3 MiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/system/app/Traceur` | System Tracing | `com.android.traceur` | 1.0 | 12.0 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/app/WallpaperBackup` | – | `com.android.wallpaperbackup` | 13 | 20 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/BuiltInPrintService` | Default Print Service | `com.android.bips` | 13 | 529 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/CallLogBackup` | Call Log Backup/Restore | `com.android.calllogbackup` | 13 | 24 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/system/priv-app/DynamicSystemInstallationService` | Dynamic System Updates | `com.android.dynsystem` | 13 | 160 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/FibocomLogTool` | FibocomLogTool | `com.fibo.logviewer` | 4.0 | 2.8 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/HiCarViewLite` | – | `–` | – | 0 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/LiveWallpapersPicker` | Live Wallpaper Picker | `com.android.wallpaper.livepicker` | 13 | 4.3 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/system/priv-app/SharedStorageBackup` | – | `com.android.sharedstoragebackup` | 13 | 16 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |

### 2.2 `/system_ext`
| Pfad | Name | Paket | Version | Größe | Grund |
|---|---|---|---|---:|---|
| `/app/DeviceInfo` | Device Info | `com.qti.qualcomm.deviceinfo` | 13 | 32 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/DeviceStatisticsService` | – | `com.qualcomm.qti.devicestatisticsservice` | 13 | 84 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/DynamicDDSService` | – | `com.qualcomm.qti.dynamicddsservice` | 1.0 | 244 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/embms` | – | `com.qualcomm.embms` | 1.0 | 52 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/imssettings` | – | `com.qualcomm.qti.ims` | 1.0 | 52 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/MStatsSystemService` | – | `com.qti.qualcomm.mstatssystemservice` | 13 | 40 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/QesdkSysService` | – | `vendor.qti.qesdk.sysservice` | 1.0 | 32 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/QTIDiagServices` | – | `com.qti.diagservices` | 13 | 12 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/WAPPushManager` | – | `com.android.smspush` | 13 | 20 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/bundled_persist-app/YouTube` | YouTube | `com.google.android.youtube` | 20.51.34 | 162.8 MiB | Vorinstallierte Google-App (170 MB) |
| `/priv-app/dcf` | dcf | `com.qti.dcf` | 1.0 | 12 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/EmergencyInfo` | Emergency information | `com.android.emergency` | 13 | 11.0 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/priv-app/LF2Launcher3` | Launcher3 | `com.android.launcher3` | 13 | 142.6 MiB | Launcher – ersetzt durch Vulcan |
| `/priv-app/QAS_DVC_MSP` | LTE Broadcast Manager | `com.qti.ltebc` | MSDC_LA_5.4.02.01.0 | 2.5 MiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/QualcommVoiceActivation` | Qualcomm Voice Assist | `com.quicinc.voice.activation` | 4.1.27 | 4.2 MiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/seccamservice` | SecCamService | `com.qualcomm.qti.seccamservice` | 2.2 | 67 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/WallpaperCropper` | – | `com.android.wallpapercropper` | 13 | 125 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/priv-app/xrcbservice` | XRCB | `com.qualcomm.qti.xrcb` | 13 | 45 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/xrvdservice` | XRVD | `com.qualcomm.qti.xrvd.service` | 13 | 77 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |

### 2.3 `/product`
| Pfad | Name | Paket | Version | Größe | Grund |
|---|---|---|---|---:|---|
| `/app/CallFeaturesSetting` | CallFeatureSetting | `com.qualcomm.qti.callfeaturessetting` | 13 | 73 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/Chrome` | Chrome | `com.android.chrome` | 104.0.5112.97 | 33.6 MiB | Browser – ersetzt durch Thorium (Nutzer-App) |
| `/app/ConferenceDialer` | ConfDialer | `com.qualcomm.qti.confdialer` | 13 | 3.0 MiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/app/ConfURIDialer` | Conference URI Dialer | `com.qti.confuridialer` | 13 | 37 KiB | Bloat/Test-/Druck-/Spielerei (Stufe A) |
| `/app/Gmail2` | Gmail | `com.google.android.gm` | 2022.08.07.469547715.Release | 84.3 MiB | Google-App/Dienst (Stock-Bloat) |
| `/app/GoogleLocationHistory` | Google Location History | `com.google.android.gms.location.history` | 1.2 | 49 KiB | Google-App/Dienst (Stock-Bloat) |
| `/app/HCTCalendar13` | Calendar | `com.android.calendar` | 13 | 2.4 MiB | HCT-Standardapp (Kalender/Uhr/Galerie/Rechner), nicht benötigt |
| `/app/HCTDeskClock13` | Clock | `com.android.deskclock` | 13 | 6.9 MiB | HCT-Standardapp (Kalender/Uhr/Galerie/Rechner), nicht benötigt |
| `/app/HCTGallery13` | Gallery | `com.android.gallery3d` | 1.1.5-20180920 | 6.5 MiB | HCT-Standardapp (Kalender/Uhr/Galerie/Rechner), nicht benötigt |
| `/app/Maps` | Maps | `com.google.android.apps.maps` | 11.99.0500 | 93.8 MiB | Google-App/Dienst (Stock-Bloat) |
| `/app/PhotoTable` | Photo Screensavers | `com.android.dreams.phototable` | 13 | 526 KiB | Google-App/Dienst (Stock-Bloat) |
| `/app/remoteSimLockAuthentication` | – | `com.qualcomm.qti.remoteSimlockAuth` | 13 | 8 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/remotesimlockservice` | – | `com.qualcomm.qti.uim` | 13 | 24 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/RideModeAudio` | RideMode Recording list | `com.qualcomm.qti.ridemodeaudio` | 13 | 5.6 MiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/uimgbaservice` | – | `com.qualcomm.qti.uimGbaApp` | 13 | 24 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/uimlpaservice` | – | `com.qualcomm.qti.lpa` | 13 | 173 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/uimremoteclient` | – | `com.qualcomm.uimremoteclient` | 13 | 96 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/uimremoteserver` | – | `com.qualcomm.uimremoteserver` | 13 | 92 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/app/xdivert` | Smart-Divert | `com.qti.xdivert` | 13 | 81 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/GoogleOneTimeInitializer` | Google One Time Init | `com.google.android.onetimeinitializer` | 13-8768315 | 188 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/QtiSoundRecorder` | Sound Recorder | `com.android.soundrecorder` | 13 | 648 KiB | Qualcomm/Telefonie/SIM-Dienst (UAD-NG Gruppe 1) |
| `/priv-app/Velvet` | Google | `com.google.android.googlequicksearchbox` | 13.31.14.26.arm64 | 240.5 MiB | Google-App/Dienst (Stock-Bloat) |

**Entfernte Stock-Funktionen, die man bemerken kann (Paketnamen aus den Stock-APKs gelesen):**
- Datei-Browser `HCTFileBrowser` (`com.microntek.FileBrowser`) → Ersatz: Twig (`com.twig.app`).
- YouTube (`com.google.android.youtube`, in `bundled_persist-app`).
- Browser Chrome (`com.android.chrome`) → Ersatz: Thorium (`org.chromium.thorium`).
- Google-Apps: Google (`com.google.android.googlequicksearchbox`), Maps (`com.google.android.apps.maps`), Gmail (`com.google.android.gm`), Standortverlauf (`com.google.android.gms.location.history`), Einrichtungshilfe (`com.google.android.onetimeinitializer`).
- HCT-Standardapps: Kalender (`com.android.calendar`), Uhr (`com.android.deskclock`), Galerie (`com.android.gallery3d`), Rechner (`com.android.calculator2`), Foto-Bildschirmschoner (`com.android.dreams.phototable`), Soundrecorder (`com.android.soundrecorder`).
- Telefonie/SIM: SIM Toolkit (`com.android.stk`), Konferenz-Dialer (`com.qualcomm.qti.confdialer`, `com.qti.confuridialer`), SIM/UIM-Dienste (`com.qualcomm.qti.uim`, `com.qualcomm.qti.lpa`, `com.qualcomm.uimremoteclient`, `com.qualcomm.uimremoteserver`, `com.qualcomm.qti.uimGbaApp`, `com.qualcomm.qti.remoteSimlockAuth`), IMS/eMBMS (`com.qualcomm.qti.ims`, `com.qualcomm.embms`), Anruf-Einstellungen (`com.qualcomm.qti.callfeaturessetting`), WAP-Push (`com.android.smspush`).
- Launcher: Stock-Launcher `LF2Launcher3` (`com.android.launcher3`) → Ersatz: Vulcan (`dev.vulcanlauncher`).
- Qualcomm-Dienste/Diagnose: DeviceInfo (`com.qti.qualcomm.deviceinfo`), Statistik (`com.qti.qualcomm.mstatssystemservice`, `com.qualcomm.qti.devicestatisticsservice`), Diag (`com.qti.diagservices`), `com.qti.dcf`, `com.qualcomm.qti.xrcb`, `com.qualcomm.qti.xrvd.service`, `com.qualcomm.qti.seccamservice`, `com.qti.ltebc`, `com.quicinc.voice.activation`, `com.qti.xdivert`, `vendor.qti.qesdk.sysservice`.
- Druck, Spielerei, Test: Druckdienste (`com.android.printspooler`, `com.android.bips`, `com.android.printservice.recommendation`), `com.android.egg`, `com.android.protips`, `com.android.traceur`, `com.android.htmlviewer`, `com.fibo.logviewer`, `com.microntek.autotest`, `com.android.dynsystem`, `com.android.wallpaper.livepicker`, `com.android.wallpapercropper`, `com.android.emergency`.

**Nicht entfernt (bewusst):**
- HCT-Medien: Musik `LF3Music` (`com.microntek.music`), Video `LFMovieMsm` (`com.microntek.media`), Bluetooth-Musik `LF2BtMusic` (`com.microntek.btmusic`), Radio `LF2Radio` (`com.microntek.radio`), Bluetooth `LF2BlueTooth` (`com.microntek.bluetooth`), Audio-Vorschau `HCTAudioPreview` (`com.android.music`).
- Navigation: `HCTNaviSettings` (`com.microntek.navisettings`, Navi-Taste/-Auswahl).
- Smartphone-Anbindung: zlink (`com.zjinnova.zlink`), WWEasyConnect (`net.easyconn`), OBD/Torque (`org.prowl.torque`).
- Google-Basis: Play-Dienste (`com.google.android.gms`), Play Store (`com.android.vending`), `com.google.android.gsf`, WebView (`com.google.android.webview`), Tastatur (`com.google.android.inputmethod.latin`).
- System: Dateiauswahl DocumentsUI (`com.android.documentsui`), Recents/Quickstep `Launcher3QuickStep` (`com.android.launcher3q`).

## 3. Hinzugefügt
### 3.1 System-Apps und Dateien
| Pfad | Inhalt |
|---|---|
| `/product/app/Vulcan/Vulcan.apk` | **Vulcan Launcher 0.26** (`dev.vulcanlauncher`, F-Droid-Signatur), der einzige Home-Launcher |
| `/product/overlay/L3OverviewScale.apk` | statisches Overlay für `Launcher3QuickStep`: `overview_max_scale` 0,6 → 0,45 (kleinere Hauptkachel in Recents) |
| `/system_ext/priv-app/HctWerkzeuge/HctWerkzeuge.apk` | **HCT Werkzeuge** (`com.hct.werkzeuge`, Plattformschlüssel): App-Installer mit Auswahl + Dual-Pane-Handbuch |
| `/system_ext/user-apps/` | 12 APKs + `catalog.tsv` (431.6 MiB), Quelle für den Installer |

### 3.2 Nutzer-Apps im Katalog (werden vom Installer auf Wunsch als normale Apps installiert, alle vorausgewählt)
| App | Paket | Datei | Größe | Zweck |
|---|---|---|---:|---|
| Magisk 31.1 | `com.topjohnwu.magisk` | `Magisk-31.1.apk` | 10.2 MiB | Root-Verwaltung (der Daemon steckt im Boot-Image). |
| F-Droid 2.0.3 | `org.fdroid.fdroid` | `FDroid-2.0.3.apk` | 12.2 MiB | App-Store für freie Software, hält die Apps aktuell. |
| Shizuku 13.6.0.r1086.2650830c | `moe.shizuku.privileged.api` | `Shizuku-13.6.0.apk` | 2.5 MiB | Erweiterte Rechte für andere Apps (per Root starten). |
| Twig 1.18.2 | `com.twig.app` | `Twig-1.18.2-full-arm64-v8a.apk` | 8.8 MiB | Dateimanager mit zwei Fenstern, Netzwerk-Laufwerke. |
| Waller 3.3 | `com.example.waller` | `Waller-3.3.apk` | 5.8 MiB | Hintergrundbilder. |
| Thorium 138.0.7204.303 | `org.chromium.thorium` | `Thorium-138.0.7204.303.apk` | 268.5 MiB | Browser (Chromium M138, offizieller letzter Build). |
| AdAway 6.1.4 | `org.adaway` | `AdAway-6.1.4.apk` | 15.3 MiB | Werbeblocker über die Hosts-Datei (braucht Root). |
| Key Mapper 4.7.0-foss | `io.github.sds100.keymapper` | `KeyMapper-4.7.0-foss.apk` | 14.4 MiB | Tasten und Gesten umbelegen. |
| Gramophone 1.1.2 | `org.akanework.gramophone` | `Gramophone-1.1.2.apk` | 12.0 MiB | Musik-Player für lokale Dateien. |
| NextPlayer 0.21.0 | `dev.anilbeesetti.nextplayer` | `NextPlayer-0.21.0-arm64-v8a.apk` | 19.7 MiB | Video-Player. |
| Fossify Galerie 1.14.2 | `org.fossify.gallery` | `FossifyGallery-1.14.2.apk` | 36.8 MiB | Galerie für Fotos und Videos. |
| SmartTube 32.80 | `org.smarttube.stable` | `SmartTube-32.80-arm64-v8a.apk` | 25.5 MiB | YouTube-Client ohne Werbung (inoffiziell, Stable 32.80). |

### 3.3 Handbuch
21 Seiten (Kategorien „Bedienung“ und „Technik“) aus den Dokumenten in `docs/hct-analysis/` (Faktorcodes, Keycode-Tabelle, Recovery, Update-Pfade, Audio-, Strom-, Kamera-, CAN-Pfade, Schnittstellen u. a.). Hinweis: Vieles ist aus dem Code abgeleitet und nicht am Gerät getestet.

## 4. Geändert (Patches)
| Komponente | Änderung |
|---|---|
| `Launcher3QuickStep` (`/system_ext/priv-app`, Paket `com.android.launcher3q`) | `DisplayController$Info.isTablet`: Schwelle **6000 dp → 300 dp** (Display 720×1280 @240 dpi = 360 dp), schaltet Overview-**Grid** frei. Offsetgenauer 4-Byte-Patch in `classes5.dex`, Prüfsummen neu, mit dem **Original-Testschlüssel** neu signiert (Zertifikat identisch). `oat` entfernt. |
| `HCTSettingsMsm13` (`/system_ext/priv-app`) | `SettingsActivity.doUpdateTilesList`: Entwickleroptionen-**Tile immer aktiv** (`sget-boolean showDev` → `const/4 1`). Plattformschlüssel, Zertifikat identisch. `oat` entfernt. |
| `boot` | Magisk 31.1 (`magiskinit`/`magisk` bytegleich zur App), `KEEPVERITY`, `KEEPFORCEENCRYPT`; **v2: zusätzlich `PREINITDEVICE=mmcblk0p44`** (/metadata). |
| `vbmeta` / `vbmeta_system` | Neu signiert (Hashdeskriptoren für das neue `boot`, Hashbäume für `system`, `system_ext`, `product`). |
| Overlay `L3OverviewScale` | Hauptkachel kleiner (siehe 3.1). Nicht im Patch, sondern als eigene Datei. |
| OTA-Paket | Payload neu gebaut: Signatur ohne Metadaten-Signaturblock, XZ-Blöcke ohne Prüfsumme (wie Stock), keine `ZERO`-Operationen; ZIP mit Gesamtdatei-Signatur (`signapk -w`). |

## 5. v1 (läuft) ↔ v2 (nächster Build)
| Punkt | v1 (am Gerät) | v2 |
|---|---|---|
| Magisk-App | Systemapp in `/product/app` (→ „abnormal state“) | nicht im Image; Nutzer-App über den Installer |
| Magisk-Boot | ohne `PREINITDEVICE` (→ „Requires additional setup“-Schleife) | mit `PREINITDEVICE=mmcblk0p44` |
| Thorium | Systemapp in `/product/app` (281.588.140 B) | Nutzer-App im Installer-Katalog |
| YouTube, `HCTFileBrowser` | vorhanden | entfernt |
| Werkzeug-App, Installer, Handbuch | nicht vorhanden | vorhanden |
| Recents-Hauptkachel | normal groß | Overlay (0,45) |
| App-Entfernungen (Stufe A + UAD Gruppe 1) | gleich | gleich |

## 6. Stock-Besonderheiten, die für das Verständnis wichtig sind
- Stock-Apps unter `/system_ext/bundled_persist-app/` (zlink, WWEasyConnect, YouTube) und `/system_ext/bundled_uninstall_back-app/` (OBD/Torque) werden von einem HCT-Mechanismus eingebunden; Torque erscheint als Nicht-System-App.
- Der Fingerabdruck ist unverändert (`eng.hct.20260717.154837`), `ro.debuggable=0`, `ro.secure=1`, SELinux per Kernel-Kommandozeile `Permissive`. Root nur über Magisk.
- Der Stock-Recovery-Weg (USB-Stick, `update.zip`) ist derselbe wie beim Mod.

## 7. Flash-Weg und beobachtete Fehler (Chronik)
| Fehler im Recovery | Ursache | Behebung |
|---|---|---|
| `E:footer is wrong` / `error: 21` | keine Gesamtdatei-Signatur | `signapk -w`, `ota-mod/sign_ota.py` (Zwei-Pass für Offsets) |
| `28 kDownloadOperationExecutionError` | XZ mit `CRC64` (`XZ_OPTIONS_ERROR`) | `CHECK_NONE` + 2-MiB-Wörterbuch, keine `ZERO`-Operationen |
| `7 kInstallDeviceOpenError` | hängender Virtual-A/B-Zustand `Initiated` (durch meinen Android-seitigen Versuch) | `update_engine_client --reset_status` |
| `18 kDownloadPayloadPubKeyVerificationError` | Payload-Signatur über die Daten **mit** Metadaten-Signaturblock | Signatur über Header + Manifest + Blobs **ohne** Metadaten-Signatur (am Stock nachgemessen) |
Danach lief die Installation durch. Zwischendurch gab es einen Bootloop (Ursache ungeklärt); `/data` wurde im Recovery zurückgesetzt, dabei gingen Nutzer-Apps und WLAN-ADB-Einstellungen verloren. Recovery-Einstieg bei Bootloop: `HCT_RECOVERY_ENTRY.md`.

## 8. Magisk-Befund
`magiskd` läuft, die App hat Root, aber „Requires additional setup“ kehrt nach jedem Neustart wieder. Ursache: `PREINITDEVICE` fehlt in der Boot-Config, daher existiert `/.magisk/block/preinit` nicht, und der `env_check` der App schlägt fehl. „Direct Install“ half nicht. v2 behebt das im Boot-Image (nicht am Gerät getestet).

## 9. Offene Punkte und Risiken
- **Backup nach `LIVE_STOCK_BACKUP_REQUIREMENTS.md` nicht erfüllt** (ohne Root nicht lesbar). Rückfall: Original-`update.zip`, `baseline/lf2-stock-magisk-ota.zip`, `ota-mod/lf2-mod-ota.v1-geflasht.zip`.
- Beim Update über das Recovery **nicht** „Wipe data“ wählen (sonst gehen Nutzerdaten verloren).
- Nicht geprüft: Launcher-Erkennung (`HCTManagerService` nennt `com.android.launcher3.Launcher`), Tablet-Modus (Taskbar?), Navi-Taste, Mode-Taste mit entferntem Datei-Browser, Verhalten der HCT-Apps ohne die entfernten Pakete, Werkzeug-App (nur kompiliert), Overlay-Wirkung (Wert 0,45 geschätzt).
- Thorium M138 ist alt (Sicherheitsupdates nur manuell).
- UAD-Gruppe 2 (Telefonie/SIM, Google-Apps) offen: keine Antwort zur SIM-Nutzung.
- Android 14/15/16: aus heutiger Sicht nicht realistisch (Vendor 11, Kernel 4.14, HCT-Dienste gegen Android 13).

## 10. Wichtige Dateien
- **Pakete:** `ota-mod/lf2-mod-ota.zip`. 1.605.933.052 Byte. SHA-256 `7b0269ed8c8bf95f1752a870a0095be6ecff30b295a1d6d422eb775c400a377d`; v1: `ota-mod/lf2-mod-ota.v1-geflasht.zip`; Rückfall: `baseline/lf2-stock-magisk-ota.zip`; Original: `…/lf2-15_SC138_V2_13_(20260717)-ota/update.zip`.
- **Build:** `mod/build_images.py`, `mod/patch_l3qs.py`, `mod/patch_settings.py`, `mod/make_overlay.py`, `mod/make_diff_report.py`, `mod/write_summary.py`, `qcm6125-hctgs-research/tools/build_lf2_derived_payload.py`, `ota-mod/make_zip.py`, `ota-mod/sign_ota.py`, `ota-mod/verify.sh`, `host-tools/magisk-stage/v2/` (neues Boot-Image).
- **Apps/Handbuch:** `werkzeug/` (App, Handbuch-Builder), `user-apps/` (APKs, Katalog, Hashliste, `install_apps.sh`).
- **Dokumente:** `HCT_FACTORY_CODES.md`, `HCT_RECOVERY_ENTRY.md`, `HANDOFF_NEXT_CHAT_STOCKMOD.md`, `device-dump/2026-11-23/`.
