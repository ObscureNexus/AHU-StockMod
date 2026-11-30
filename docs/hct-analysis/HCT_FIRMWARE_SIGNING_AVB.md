# Firmware-Signaturen und Verified Boot

Quelle: `lf2-15_SC138_V2_13_(20260717)-ota`, statische Analyse der extrahierten Images und APK-Zertifikate.

## APK-Signaturgruppen

Die Zertifikatsnamen allein sind nicht ausreichend: Mehrere Schlüssel verwenden denselben Android-Standard-DN. Maßgeblich ist der SHA-256-Fingerprint.

| Kurzname | SHA-256-Fingerprint | relevante Pakete |
|---|---|---|
| Plattformgruppe | `C8:A2:E9:BC:CF:59:7C:2F:B6:DC:66:BE:E2:93:FC:13:F2:FC:47:EC:77:BC:6B:2B:0D:52:C1:1F:51:19:2A:B8` | `HCTSystemUIMsm13`, `HCTSettingsMsm13`, `HCTProvision13`, `LF2Launcher3`, `HCTManagerService`, `HCTCanBus`, `HCTControlSettings`, `HCTFactorySettings`, zahlreiche Qualcomm-Systempakete |
| Testkey-Gruppe | `A4:0D:A8:0A:59:D1:70:CA:A9:50:CF:15:C1:8C:45:4D:47:A3:9B:26:98:9D:8B:64:0E:CD:74:5B:A7:1B:F5:DC` | `Launcher3QuickStep`, `HCTWheelStudy`, HCT Calendar/Clock/Gallery, `ModuleMetadata`, `PhotoTable` |
| Google-Gruppe | `F0:FD:6C:5B:41:0F:25:CB:25:C3:B5:33:46:C8:97:2F:AE:30:F8:EE:74:11:DF:91:04:80:AD:6B:2D:60:DB:83` | `GoogleServicesFramework`, Chrome, Speech Services, ConfigUpdater, Google-Setup-Pakete |
| weitere Schlüssel | mehrere | Contacts/QtiDialer, WebView/Trichrome und andere Fremdpakete |

Einige moderne Google-APKs besitzen keinen V1-Eintrag `META-INF/CERT.RSA`; deren V2/V3-Signatur wurde in diesem Durchgang nicht ausgewertet. `NO_V1_CERT` bedeutet daher nicht „unsigniert“.

## Konsequenzen für Änderungen

- Eine modifizierte APK kann ohne den ursprünglichen privaten Schlüssel nicht als normales Update über die vorhandene System-App installiert werden.
- Gleicher Zertifikats-DN bedeutet nicht gleicher Schlüssel. Entscheidend ist der Fingerprint.
- `HCTSystemUIMsm13.apk` und `Launcher3QuickStep.apk` verwenden unterschiedliche Schlüssel.
- `HCTWheelStudy.apk` gehört nicht zur Plattformgruppe, obwohl es eine HCT-App ist.
- Ein bloßes Neu-Signieren mit einem eigenen Schlüssel verliert Signature-Permissions und kann mit Shared-UID-/Update-Prüfungen kollidieren.
- Ein Austausch direkt im System-Image erfordert zusätzlich passende Dateirechte, SELinux-Labels, APK-Pfad und eine konsistente AVB-/Image-Strategie.

Die vorhandenen privaten Signierschlüssel sind nicht Bestandteil der Firmware. Aus den Zertifikaten lässt sich nur der öffentliche Schlüssel gewinnen.

## AVB-Kette

Beide Metadaten-Images beginnen mit `AVB0` und wurden laut Release-String mit `avbtool 1.2.0` erzeugt.

Aus den Deskriptoren und eingebetteten Properties ergibt sich folgende Struktur:

```text
vbmeta
├── Hash: boot
├── Hash: dtbo
├── Hash: recovery
├── Hash: vendor
└── Chain/Referenz: vbmeta_system
    ├── Hash: product
    ├── Hash: system
    └── Hash: system_ext
```

Damit reicht es für einen dauerhaften SystemUI-/Launcher-Austausch nicht, nur `system_ext.img` zu verändern: Der Hash in `vbmeta_system` und anschließend die übergeordnete Verifikationskette müssen berücksichtigt werden. `androidboot.selinux=permissive` deaktiviert AVB nicht.

Ob der Bootloader des konkreten Geräts die Signaturen tatsächlich erzwingt, hängt vom Lock-/Verified-Boot-Zustand des Geräts ab. Das lässt sich nur am laufenden Gerät sicher feststellen, zum Beispiel read-only mit:

```sh
getprop ro.boot.verifiedbootstate
getprop ro.boot.flash.locked
getprop ro.boot.vbmeta.device_state
getprop ro.boot.veritymode
```

## Auffällige Versionsmischung

Die Haupt-`vbmeta`-Properties für Boot, Recovery und Vendor nennen:

```text
qti/S10A/DSB0230:11/S10A_123/hct07171603:userdebug/release-keys
Security Patch: 2021-09-05
```

`vbmeta_system` nennt für System, Product und System-Ext dagegen:

```text
qti/qssi/qssi:13/S10A_123/hct07171545:userdebug/release-keys
Security Patch: 2022-08-05
```

Die Firmware kombiniert somit eine Android-11-basierte Vendor-/Boot-Basis mit einem Android-13-QSSI-System. Das erklärt, warum Hardwarezugriff und HCT-JNI stark im älteren Vendor-/Framework-Unterbau verankert sind und ein Fremd-ROM trotz ähnlicher Android-Oberfläche inkompatibel sein kann.

## Sichere Schlussfolgerung

Für erste Anpassungen ist eine externe Steuerungs-App beziehungsweise Shell-/Broadcast-Automatisierung deutlich risikoärmer als das Ersetzen signierter System-APKs. System-Image-Modifikationen bleiben möglich, benötigen aber eine bewusst geplante AVB-, Signatur- und Recovery-Strategie.

