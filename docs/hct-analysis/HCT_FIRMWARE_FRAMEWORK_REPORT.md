# Firmware-Frameworkanalyse

Quelle: `lf2-15_SC138_V2_13_(20260717)-ota`, statisch und read-only untersucht am 2026-11-16.

## Zentrale neue Funde

- HCT-Klassen liegen direkt in `system/framework/framework.jar`.
- Serverimplementierungen liegen in `system/framework/services.jar`.
- `CarManager` verwendet Binder-Service `carservice` und `ICarService`.
- `CarService` delegiert Parameter über JNI und kommuniziert zusätzlich über `/dev/ttyV2` @ 38400.
- Die JNI-Methoden verwenden `/dev/mtc-car`: Setzen entspricht `ioctl(fd, Stringlänge, String)`, Lesen `ioctl(fd, Stringlänge | 0x10000, Puffer)`.
- `vendor/etc/init/hw/init.hct.rc` setzt MTC-Geräte auf `0666` und serielle HCT-Ports überwiegend auf `0777`; mehrere Root-Hilfsdienste werden über Properties getriggert.
- `HCTManagerService.apk` scannt eingehängte Datenträger auf MCU-Images und auf `/hct/apk/*.apk`; die MCU-Prüfung findet vor der APK-/Medienbehandlung statt.
- ActivityTaskManager besitzt proprietäre Transaktionen 94 und 95 für Dual Display.
- `switchDualScreen()` verschiebt Tasks auf einen zweiten Display; es ist kein Split-Screen.
- `com.hct.split.screen` wird von `Launcher3QuickStep.apk` nur während der aktiven Recent-Ansicht empfangen und ruft dort die normale Split-Auswahl auf.
- `system_ext` enthält `HCTProvision13`, `HCTSettingsMsm13` und `HCTSystemUIMsm13`.
- `vendor/bin` enthält unter anderem `hct.drmservice` und `hct.sync.sh`.
- `boot.img` setzt `androidboot.selinux=permissive` und `buildvariant=userdebug`.
- `carservice` besitzt keinen eigenen SELinux-Servicekontext; der normalerweise abgewiesene Shell-Zugriff dürfte deshalb auf dieser permissiven Firmware trotzdem funktionieren.
- Die Firmware nutzt eine AVB-Kette aus `vbmeta` und `vbmeta_system`; `system_ext` kann daher nicht isoliert und ohne Berücksichtigung der Hashkette ersetzt werden.
- Boot/Vendor basieren laut Fingerprint auf Android 11, während System/Product/System-Ext Android 13 QSSI verwenden.
- HCT-SystemUI/Settings/Manager teilen einen Plattformschlüssel; `Launcher3QuickStep` und `HCTWheelStudy` verwenden einen anderen Schlüssel.

## CarService-Initialisierung

CarService liest beim Start native Zustände wie `sta_mcu_type`, `cfg_advchip`, `sta_driving`, `sta_ill`, `sta_orientation` und `sta_aux`. Danach initialisiert er Kommunikation, registriert Key-/Zeit-Receiver und setzt `rpt_service_ready=true`.

Die States `handbrake`, `headlight`, `orientation`, `aux`, `carpower` und Audioquelle werden in einem internen Bundle gehalten und über Binder-Callbacks verteilt.

## Native Audio-/DSP-Steuerung

Die Serverimplementierung bestätigt direkte MCU-Kommandos wie `av_eq`, `av_balance`, `av_lud`, `av_sub`, `av_dsp` und `av_car_eq_balance`. Persistente Bedienwerte liegen teilweise in `Settings.System`; Hardwarewerte werden über JNI geschrieben.

## Nächste Analyseschritte

1. Kernel-Treiber-/Geräteknoten-Konfiguration für `/dev/mtc-car` identifizieren;
2. Bootloader-/AVB-Zustand am laufenden Gerät read-only feststellen;
3. read-only `carservice`-Abfragen am Gerät praktisch verifizieren;
4. für konkrete Anpassungsziele entscheiden: externe Steuerungs-App oder modifiziertes `system_ext`.
