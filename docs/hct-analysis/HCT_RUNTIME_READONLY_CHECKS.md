# Read-only Laufzeitprüfungen am IQP94M245P

Diese Befehle verändern keine Einstellungen. Sie schließen die wichtigsten offenen Punkte der statischen Firmwareanalyse. Ausgabe vollständig sichern; Fehlermeldungen sind ebenfalls relevant.

## 1. Geräte- und Build-Zuordnung

```sh
getprop ro.product.model
getprop ro.product.device
getprop ro.build.fingerprint
getprop ro.system.build.fingerprint
getprop ro.vendor.build.fingerprint
getprop ro.build.version.release
getprop ro.build.version.security_patch
getprop ro.vendor.build.security_patch
```

Erwartung: IQP94M245P/HCT-Gerät mit Android-13-System und älterer Android-11-Vendor-Basis.

## 2. Verified Boot und Bootloader

```sh
getprop ro.boot.verifiedbootstate
getprop ro.boot.flash.locked
getprop ro.boot.vbmeta.device_state
getprop ro.boot.veritymode
getprop ro.boot.slot_suffix
```

Interpretation:

- `green` plus `flash.locked=1`: AVB wird voraussichtlich erzwungen.
- `orange` oder `device_state=unlocked`: Bootloader entsperrt; modifizierte Images sind prinzipiell realistischer.
- `veritymode=enforcing`: dm-verity-Hashes werden aktiv geprüft.

Keine Entsperrung oder Zustandsänderung im Rahmen dieser Prüfung durchführen.

## 3. SELinux

```sh
getenforce
cat /proc/cmdline
```

Erwartung laut `boot.img`: `Permissive` und `androidboot.selinux=permissive`.

## 4. CarService nur lesend

```sh
service check carservice
service list | grep -i car
service call carservice 18 s16 'sta_mcu_version='
service call carservice 18 s16 'sta_mcu_type='
```

Transaktion 18 ist statisch als `getParameters(String)` belegt. Nicht Transaktion 17 verwenden: Sie schreibt Parameter.

## 5. Split-Screen-Pfad beobachten

Zuerst Recent Apps über die sichtbare SystemUI-Taste öffnen und einen geeigneten Task fokussieren. Dann:

```sh
am broadcast -a com.hct.split.screen
```

Erwartung: Der fokussierte Task wird als erste Split-Hälfte ausgewählt; anschließend wird die zweite App manuell gewählt. Außerhalb der Recent-Ansicht ist keine Wirkung zu erwarten.

Parallel optional:

```sh
logcat -v threadtime | grep -E 'layne|split.screen|SplitSelect|ActivityTaskManager'
```

## 6. Diagnosedaten für Rückmeldung

Benötigt werden:

- vollständige Ausgaben der Abschnitte 1 bis 4;
- Ergebnis des Split-Broadcasts: keine Wirkung, Auswahlmodus oder Fehler;
- relevante Logcat-Zeilen unmittelbar vor und nach dem Broadcast.

