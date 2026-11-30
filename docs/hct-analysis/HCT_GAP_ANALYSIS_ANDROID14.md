# Was dem Android-14-Layout-Build gegenüber dem Stock fehlt (Lückenanalyse, offline)

Stand: 23. November 2026. Belege: `generated/hct-apps.csv` (33 HCT/Microntek-Pakete), `services.jar`-Hooks, Vendor-Init, HCT_AUDIO_DSP_VOLUME_PATHS.md. Nur Offline-Evidenz; Gerät nicht geprüft. Der bisherige Build enthält von HCT nur 3 OEM-Apps, den Kompatibilitätsdienst (nur Replay) und das CarManager-Jar.

| # | Bereich | Stock-Bestandteil | Status im Android-14-Build | Schwere |
|---|---|---|---|---|
| 1 | MCU-Anbindung | `CarService` (services.jar), `/dev/ttyV2` Empfang, `/dev/mtc-car` JNI, Tasten-Injektion, Zeit→MCU | fehlt (nur Replay; Schreibpfad nur als Code) | kritisch |
| 2 | Strom/ACC/Sleep | Hook in `PowerManagerService.sleepPowerGroupLocked`, `CarPower`-Events, `powershutdown`, `sta_sleep_enable`, `HCTManagerService` | fehlt (AOSP-14-PowerManager kennt die MCU nicht) | kritisch (Standby/Wake/Akku) |
| 3 | Audio/DSP/Lautstärke | `HCTManagerService`, `av_*`, `LFAmpSetup`, EQ/Filter/Delay | fehlt, siehe HCT_AUDIO_DSP_VOLUME_PATHS.md | kritisch |
| 4 | Kamera/Videoquellen | `backview`, `frontview`, `avin`, `dvr`, 360 (`sta_360`), HDMI-In, `ctl_backview_vol` | Apps und Trigger fehlen; Camera-HAL im Vendor vorhanden | hoch (Rückfahrkamera!) |
| 5 | Radio/Medienquellen | `LF2Radio`, DAB, TV (`com.microntek.tv`), DVD/CD, `usbipod`, MFi (`MfiService` in services.jar + Vendor-HAL `mtc.mfi`) | fehlt | hoch |
| 6 | Bluetooth-Telefonie | `HCTBlueToothManager` (`mtcser`), `LF2BlueTooth`, `LF2BtMusic`, SystemUI-BT-Kachel | fehlt; A14-Bluetooth-Stack gegen A11-Vendor-HAL unbewiesen | hoch |
| 7 | CAN/Fahrzeug | `HCTCanBus`, `controlinfo`, `controlsettings`, `tpms`, `fan`, `obd` | 2 Apps importiert, ohne MCU-Daten funktionslos | mittel–hoch |
| 8 | Tasten/Touch | `wheelstudy`, `TouchStudy`, `com.hct.screenbutton` (HCTCarTouch), `cursortoggle`, MCU-Tasten | fehlt bzw. ohne Quelle | hoch |
| 9 | Display/Layout | `DisplayPolicy.navigationBarPosition`, `switchDualScreen`, `rightRudderEnable`, Backlight `cfg_backlight`, HCT-Helligkeitsdialog, HDMI-Ausgang | Framework-Hooks fehlen; Nav-Leiste ersatzweise per Overlay | mittel |
| 10 | Systemkonfiguration | `ro.product.*` (`customer.sub`, `project`, `dspversion`, `dspconfig`, `bsp`), Framework-Overlays (`config_serialPorts`), permissions/sysconfig, Default-Apps | nicht übernommen | hoch |
| 11 | Erststart | `hct_precopy.sh`, `hctcopy.sh`, `hctinstall.sh`, `HCTApkInstall` (Vorinstallation), Boot-Logo/-Animation | fehlt | mittel |
| 12 | Einstellungen/Factory | `HCTSettingsMsm13` (Settings-Fork), `HCTFactorySettings`, `HCTAutoTest` | AOSP-Settings; Factory bewusst nicht | niedrig–mittel |
| 13 | Kernel/Plattform-Laufzeit | Android 14 auf Kernel 4.14.190 / Vendor A11: Version laut FCM kompatibel, Konfiguration/BPF/Netd-Laufzeit nicht belegt | unbewiesen | hoch (Bootrisiko) |
| 14 | Telefonie/Mobilfunk | Modem-Partition + RIL-HAL (Vendor A11) gegen A14-Radio-Framework | unbewiesen | mittel |
| 15 | Sonstiges | Widevine/DRM, GNSS, USB-Gadget, WLAN-Hotspot, Kamera-Provider (Vendor-HAL vorhanden, A14-Verträglichkeit offen) | unbewiesen | mittel |

## Querbefund
Das Stock-System ist im Kern ein HCT-modifiziertes Android 13 mit ~33 eigenen Systempaketen und mehreren Framework-Hooks (services.jar, framework.jar, SystemUI, Settings). Ein Android-14-Austausch von system/system_ext/product entfernt diese Schicht; die Kompatibilitätsschicht (Policy: zunächst nur lesen) deckt davon bisher nur einen kleinen Teil ab.
