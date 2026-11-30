# Portierbarkeit der gesicherten HCT-Anwendungen

## Kurzantwort

Die Backups enthalten nicht nur HCT-APKs, sondern auch die zugehörigen Stock-Framework- und Native-Komponenten. Damit ist ein Port grundsätzlich möglich. Ein reines Kopieren der APKs in ein AOSP-/Lineage-System reicht jedoch nicht, weil alle acht untersuchten HCT-APKs `android.microntek.CarManager` verwenden und mehrere Pakete über Android-Shared-UIDs an die Plattformsignatur gekoppelt sind.

## APK-Gruppen

| APK | Shared UID | Portierbarkeit | Hauptproblem |
|---|---|---|---|
| `HCTControlInfo.apk` | keine | vergleichsweise gut | benötigt `android.microntek.CarManager` und HCT/CAN-Laufzeitdaten |
| `HCTControlSettings.apk` | keine | vergleichsweise gut | benötigt `CarManager`; fahrzeugabhängige CAN-Implementierungen |
| `HCTWheelStudy.apk` | keine | vergleichsweise gut | benötigt `CarManager`, MCU-Konfiguration und passende Settings-Pfade |
| `HCTManagerService.apk` | `android.uid.system` | nur als Plattformkomponente | Plattformsignatur, Privilegien, Bootreihenfolge, Framework-Service |
| `HCTCanBus.apk` | `android.uid.system` | nur als Plattformkomponente | Plattformsignatur, CAN-Services, Overlays und HCT-Framework |
| `HCTFactorySettings.apk` | `android.uid.system` | nur als Plattformkomponente | Plattformsignatur und gefährliche Hardware-/Factory-Pfade |
| `HCTSettingsMsm13.apk` | `android.uid.system` | nicht einfach neben AOSP-Settings installierbar | ist der vollständige `com.android.settings`-Fork und kollidiert mit den Settings des Zielsystems |
| `HCTSystemUIMsm13.apk` | `android.uid.systemui` | nicht einfach neben AOSP-/Lineage-SystemUI installierbar | ist `com.android.systemui`; versions- und frameworkgebunden |

Alle acht APKs referenzieren `android.microntek.CarManager`. Das ist keine normale Bibliothek in den APKs, sondern Teil des modifizierten Stock-Frameworks.

## Gesicherte Abhängigkeiten

In den LF2-Images sind vorhanden:

- `system/framework/framework.jar` mit `android.microntek.CarManager` und `ICarService`;
- `system/framework/services.jar` mit `com.android.server.microntek.CarService`;
- `system/lib64/libandroid_servers.so` mit der JNI-Brücke zu `/dev/mtc-car`;
- HCT-System- und Priv-App-Pakete;
- Init-Skripte, Geräteberechtigungen und Vendor-HALs;
- HCT-/Qualcomm-Native-Bibliotheken und Konfigurationen.

Damit lässt sich die komplette Aufrufkette rekonstruieren:

```text
HCT-App
→ android.microntek.CarManager
→ Binder-Service "carservice"
→ CarService im system_server
→ JNI in libandroid_servers.so
→ ioctl auf /dev/mtc-car
→ HCTGS-MCU
```

## Signaturproblem und mögliche Lösung

Auf Stock Android sind `HCTManagerService`, `HCTCanBus`, `HCTFactorySettings` und `HCTSettingsMsm13` mit der OEM-Plattform gekoppelt. Die privaten OEM-Schlüssel befinden sich nicht im Backup und können aus den Zertifikaten nicht rekonstruiert werden.

Bei einem vollständig selbst gebauten AOSP-/Lineage-System gibt es dennoch einen gangbaren Weg:

1. eigene Plattformschlüssel für das gesamte neue System verwenden;
2. die zu übernehmenden HCT-APKs mit demselben eigenen Plattformschlüssel neu signieren;
3. erforderliche Priv-App-Allowlist und Signature-Permissions im eigenen Build definieren;
4. alle Pakete derselben Shared UID konsistent behandeln;
5. interne Zertifikatsprüfungen und Interaktionen mit unverändert OEM-signierten Vendor-/Product-Apps testen.

Das löst UID und Berechtigungen, aber nicht die Framework-Abhängigkeiten. `CarManager`, `CarService` und die Native-Anbindung müssen zusätzlich portiert oder durch eine kompatible eigene Implementierung ersetzt werden.

## Drei realistische Strategien

### 1. Stock-basierte Custom-ROM

Stock Android 13, HCT-Framework und HCT-APKs bleiben unverändert. Ergänzt werden Magisk, Launcher, Companion-App und optionale Module. Das besitzt die höchste Chance, alle Fahrzeugfunktionen zu behalten.

### 2. AOSP 14 mit HCT-Kompatibilitätsschicht

Stock Kernel und Vendor bleiben erhalten. In das eigene AOSP-System werden ein kompatibles `CarManager`-API, ein eigener oder portierter `carservice` sowie ausgewählte neu signierte HCT-Apps integriert. HCT Settings und SystemUI werden nicht vollständig übernommen; ihre benötigten Fahrzeugfunktionen werden in AOSP/Lineage portiert.

### 3. Vollständige Neuimplementierung

Eigene MCU-/CAN-/Audio-/Power-Dienste sprechen die vorhandenen Binder-, JNI- oder Geräteschnittstellen an. Das ist am wartbarsten und beseitigt die Abhängigkeit von alten OEM-APKs, benötigt aber die meiste Analyse und Hardwaretests.

## Empfehlung pro Komponente

- `HCTManagerService` und `HCTCanBus`: zuerst unverändert in einer kontrollierten AOSP-14-Testintegration versuchen, parallel ihre verwendeten APIs dokumentieren.
- `HCTControlInfo`, `HCTControlSettings`, `HCTWheelStudy`: gute frühe Portkandidaten nach Bereitstellung der `CarManager`-Kompatibilitätsschicht.
- `HCTSettingsMsm13`: nicht als kompletter Android-13-Settings-Fork in Android 14 übernehmen; HCT-spezifische Seiten extrahieren oder neu implementieren.
- `HCTSystemUIMsm13`: nicht über Lineage/AOSP-SystemUI kopieren; HCT-Hooks für Lautstärke, Tasten, Split-Screen und Display gezielt portieren.
- BackView/Kamera, Audioquellen und Power/Sleep: zunächst mit den Stock-Komponenten erhalten; erst später ersetzen.

## Fazit

Die Backups machen den HCT-Port realistisch. Sie machen ihn aber nicht zu einer APK-Importaufgabe, sondern zu einer Framework-Kompatibilitäts- und Signaturarbeit. Für Android 13 ist das Beibehalten der HCT-Komponenten einfach. Für AOSP 14/LineageOS 21 ist eine eigene HCT-Kompatibilitätsschicht der wahrscheinlich beste Mittelweg.

