# Native Bibliotheken und Hardwarezugriffe

## Ergebnis des APK-Satzes

Keine der acht untersuchten APKs enthält Dateien unter `lib/<abi>/`. Für den zentralen Hardwarepfad wurde kein eigener `System.loadLibrary()`-Aufruf gefunden. Die eigentliche native Implementierung liegt deshalb im System-/Vendor-Image oder in separaten Diensten.

## Direkt sichtbare Hardwaregrenzen

| Pfad | Verwendung |
|---|---|
| `/dev/ttyV0` | CAN, 38400 Baud über `android.hardware.SerialManager` |
| `/dev/ttyV1` | TPMS bei bestimmten Customer-Modulen |
| `127.0.0.1:8885` | alternativer CAN/AVM-Dienst; längenpräfixiertes JSON |
| `/dev/ttyV2` | `CarService` öffnet den Port mit 38400 Baud |
| `/dev/mtc-car` | nativer Haupttransport für `CarService.getParameters()` und `setParameters()` über `ioctl` |
| `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-*` | weitere HCT-Kerneltreiber für AV, DAB, CVBS und 360°-Kameras; durch Init auf `0666` gesetzt |
| `CarManager` | Binder-Client für den Framework-Service `carservice` |
| `MfiManager` | MFi/CarPlay-bezogener externer Frameworkpfad |

Der Socket-Client meldet sich mit `con_init` und `para=CanBusData,CanBusAvm` an. Der Server hinter Port 8885 ist nicht Bestandteil der APKs.

## Framework-JNI aus der Firmware

Die Serverklassen liegen in `system/framework/services.jar`. `com.android.server.microntek.CarService` und `MfiService` werden nativ in `system/lib64/libandroid_servers.so` registriert. In der Bibliothek ist unter anderem `register_android_server_microntek_CarService` sichtbar; außerdem besteht eine Abhängigkeit zu `android.hardware.mtc.mfi@1.0.so`.

Damit ist der bisher fehlende Hauptpfad eingegrenzt:

```text
App/SystemUI -> android.microntek.CarManager -> Binder "carservice"
             -> com.android.server.microntek.CarService (system_server)
             -> libandroid_servers.so / Vendor-HAL -> MCU, Audio und serielle Geräte
```

`CarService` stellt genau zwei native Parametermethoden bereit:

| Java/JNI-Methode | Signatur | nativer Ablauf |
|---|---|---|
| `native_setParameters` | `(String) -> int` | öffnet `/dev/mtc-car`, ruft `ioctl(fd, strlen(parameter), parameter)` auf und liefert den Rückgabewert |
| `native_getParameters` | `(String) -> String` | kopiert den Parameter in einen globalen 3072-Byte-Puffer und ruft `ioctl(fd, strlen(parameter) | 0x10000, buffer)` auf; der Puffer wird als Antwortstring zurückgegeben |

Beide Methoden öffnen das Gerät mit `O_RDWR` und schließen es nach jedem Aufruf. Die JNI-Tabelle liegt direkt in `libandroid_servers.so`; dies ist damit kein vermuteter, sondern binär belegter Pfad.

`/dev/ttyV2` @ 38400 ist ein zusätzlicher Java-/SerialManager-Pfad. Er darf nicht mit dem Parametertransport über `/dev/mtc-car` gleichgesetzt werden.

Der Java-Teil besitzt bei den Binder-Methoden keine sichtbare UID- oder Permission-Prüfung. Die Firmware bootet mit `androidboot.selinux=permissive`; Policy-Denials werden daher geloggt, aber nicht erzwungen. Details stehen in `HCT_SECURITY_POLICY.md`.

## Nächste Sicherung

Als Nächstes sind der Kernel-Treiber hinter `/dev/mtc-car`, dessen ioctl-Handler sowie die abhängigen Vendor-HALs relevant. Die generische ioctl-Kodierung ist belegt; Semantik und Antwortformat der einzelnen Parameter bleiben teilweise offen.
