# Boot- und SELinux-Analyse

Quelle: extrahierte Images der Firmware `lf2-15_SC138_V2_13_(20260717)-ota`.

## Boot-Konfiguration

Die Kernel-Commandline in `boot.img` enthält:

```text
androidboot.selinux=permissive buildvariant=userdebug
```

Auch `system_ext/etc/build.prop` weist `ro.system_ext.build.type=userdebug` aus. SELinux-Denials werden damit protokolliert, aber nicht erzwungen. Das ist für Diagnosezugriffe erheblich offener als eine normale `user`-/`enforcing`-Firmware.

## `carservice`

`carservice` ist weder in den Plattform-, System-Ext- noch Vendor-`service_contexts` eingetragen. Er fällt daher auf `default_android_service`. Die kompilierte Policy erlaubt der Shell diesen Service normalerweise nicht; wegen `androidboot.selinux=permissive` sollte ein Zugriff dennoch durchlaufen und nur einen AVC-Denial erzeugen.

Ein risikoarmer erster Laufzeittest ist eine reine Parameterabfrage:

```sh
service check carservice
service call carservice 18 s16 'sta_mcu_version='
```

Transaktion 18 ist `ICarService.getParameters(String)`. Die Antwort erscheint in der Parcel-Ausgabe meist als UTF-16-/Hexdarstellung. Wenn aShell einen anderen SELinux-Kontext oder eingeschränkte Android-Shell-Rechte verwendet, ist das Ergebnis trotzdem praktisch zu verifizieren.

Keine schreibenden Transaktionen oder frei geratenen `setParameters`-Werte verwenden. Transaktion 17 ist der schreibende Gegenpart.

## Serielle Geräte

Für `/dev/ttyV0`, `/dev/ttyV1` und `/dev/ttyV2` existieren keine speziellen Einträge in den untersuchten `file_contexts`. Sie fallen voraussichtlich auf den generischen Typ `device`. Die Vendor-Policy erlaubt `system_server` auf diesem Typ ausdrücklich `read`, `write`, `open`, `getattr` und `ioctl`.

Das passt zu den statischen Java-Funden:

- `/dev/ttyV0`: CAN-Pfad
- `/dev/ttyV1`: TPMS in bestimmten Konfigurationen
- `/dev/ttyV2`: `CarService`, 38400 Baud

Direkter Shell-Zugriff auf diese Ports ist für die Diagnose nicht nötig und sollte wegen möglicher Konkurrenz mit den laufenden Diensten vermieden werden.

## `/dev/mtc-car`

Die native Firmwareanalyse zeigt, dass `CarService.getParameters()` und `setParameters()` nicht über `/dev/ttyV2`, sondern über `/dev/mtc-car` laufen. Die JNI-Implementierung öffnet dieses Gerät jeweils mit `O_RDWR` und verwendet `ioctl`.

Auch für `/dev/mtc-car` existiert kein eigener Eintrag in den extrahierten `file_contexts`; der Zugriff von `system_server` wird durch die breite Freigabe auf dem generischen Gerätetyp ermöglicht. Zusätzlich setzt `vendor/etc/init/hw/init.hct.rc` den Knoten beim Booten auf Eigentümer `system:system` und Modus `0666`.

Direkte Shell-`ioctl`-Experimente sind trotz dieser offenen Rechte unnötig und riskanter als der vorhandene Binder-Leseweg über `carservice`.

## Auffällig offene HCT-Geräterechte

`init.hct.rc` setzt folgende Modi:

| Geräte | Modus |
|---|---|
| `/dev/mtc-car`, `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-0..3` | `0666`, danach Eigentümer `system:system` |
| `/dev/ttyS1..4`, `/dev/ttyHS2..3` | `0777` |
| `/dev/ttyV0..7`, `/dev/goc_serial` | `0777`; `ttyV*` danach Eigentümer `system:system` |
| `/proc/gt9xx_config` | `0777` |

Zusammen mit permissivem SELinux sind diese Hardwaregrenzen wesentlich offener als auf einem normalen Android-Produktionsgerät. Das ist nützlich für die Erklärung vorhandener OEM-Funktionen, aber kein Grund, die Geräte direkt anzusteuern: falsche serielle Daten oder ioctls können MCU-, Audio-, Kamera- oder CAN-Zustände beeinflussen.

## Property-gesteuerte OEM-Dienste

Dieselbe Init-Datei definiert mehrere deaktivierte Dienste, die über Properties gestartet werden, teilweise als Root-Prozess mit `u:r:shell:s0`:

- `service.hctcopy.start=true` -> `/system/bin/hctcopy.sh`
- `service.hctlog.enable=true` -> `/system/bin/hctlog.sh`
- `hctinstall` -> `/system/bin/hctinstall.sh`
- `hct.data.copy=1` -> `/system/bin/hct_precopy.sh`
- `sys.hct.wifi=adb` -> setzt ADB-TCP-Port 5555 und startet `adbd` neu
- weitere Hilfsdienste für CarPlay, externe Mounts und Box-/Reverse-Funktionen

Ob eine normale App diese Properties setzen darf, wird weiterhin durch Property-Kontexte und Android-Berechtigungen bestimmt. Diese Trigger werden nicht testweise gesetzt; insbesondere Install-, Copy-, Mount- und ADB-Pfade sind zustandsverändernd.

## Vendor-Dienste

`android.hardware.mtc.mfi@1.0-service` besitzt einen eigenen HAL-Domain-/Dateikontext `hal_mtc_mfi_default`. Er darf mit `system_server` über Binder kommunizieren und hat weitreichenden Zugriff auf USB- und generische Gerätedateien. `hct.drmservice` läuft separat als `np_hct_drmservice`.

