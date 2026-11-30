# LF2 A/B OTA update path

Stand: 23. November 2026. Diese Auswertung ist ausschließlich offline und autorisiert keinen Gerätezugriff oder Schreibvorgang.

## Entscheidung

- **LF2-Manifest:** PASS. Der Stock-Payload ist ein vollständiger, quellunabhängiger CrAU-v2-Payload mit 13 Partitionen, ohne Postinstall-Schritt.
- **Lokaler Mini-Rundlauf:** PASS. Eine OTA-artige ZIP mit einem unsigned CrAU-v2-Payload wurde gepackt, wieder gelesen, angewendet und byte-/hashgenau geprüft.
- **AOSP-Produktionswerkzeuge:** NOCH NICHT NACHGEWIESEN. Der vorhandene GSI-Buildgraph würde für `delta_generator` und `brillo_update_payload` 1.762 Aktionen ausführen. Dieser unerwartet breite Host-Neuaufbau wurde nach dem Dry-Run nicht gestartet.
- **LF2-`update_engine`-Fähigkeit:** OFFLINE-HINWEIS POSITIV. Das Android-33-Binary enthält die Partial-Update-, Snapshot-, untouched-dynamic- und runtime-SOURCE_COPY-Pfade. Die konkrete Live-Konfiguration ist weiterhin offen.
- **Partielle Geräte-OTA:** BLOCKIERT BIS ZUR READ-ONLY-LIVE-PRÜFUNG von Slot-, Super-, Snapshot-, Partitionslisten- und Vertrauenszustand.

## Nachgewiesener Mini-Rundlauf

Das Testpaket enthält genau `update/payload.bin` und `update/payload_properties.txt`. Der Payload beschreibt ein deterministisches 16-KiB-Testimage mit einer `REPLACE_XZ`-Operation.

| Prüfung | Ergebnis |
|---|---|
| ZIP-Mitglieder | PASS |
| Payload nach ZIP-Rundlauf bytegleich | PASS |
| Properties nach ZIP-Rundlauf bytegleich | PASS |
| Extrahiertes Zielimage bytegleich | PASS |
| SHA-256 des Zielimages identisch | PASS |
| Unabhängige Manifest-/Properties-/Image-Prüfung | PASS |

Artefakte liegen unter `qcm6125-hctgs-research/generated/ota-packaging-smoke/`. Dieser Test prüft Format- und Prüfmechanik, aber weder `target_files`, `ota_from_target_files`, Signaturen noch Geräteannahme.

## Verhalten einer Android-14-Partial-OTA

Die lokalen Android-14-Releasetools:

1. reduzieren `META/ab_partitions.txt` auf die ausgewählten Partitionen,
2. entfernen nicht ausgewählte Images,
3. filtern `care_map.pb`, dynamische Partitionsmetadaten und Postinstall-Konfiguration,
4. setzen `partial_update=true` und verwenden mindestens Payload-Minor-Version 7,
5. verlangen passende per-partition Versionswerte, sofern das Gerät für die Partition eine Version führt.

Die lokale Android-14-`update_engine`-Implementierung ergänzt auf dem Gerät ausgelassene statische A/B-Partitionen durch `SOURCE_COPY` vom aktiven Quellslot in den Zielslot. Ausgelassene dynamische Partitionen werden nicht neu geschrieben; ihre Extents im Zielmetadaten-Slot müssen mit dem Quellslot übereinstimmen und werden nach der Anwendung geprüft. Partial Updates setzen Snapshot-Unterstützung voraus.

Damit ist eine partielle OTA **nicht** unabhängig vom aktiven Slot: Der aktuelle Quellslot liefert die Bytes für ausgelassene statische Partitionen und die Metadatenbasis für ausgelassene dynamische Partitionen.

## Zielumfang für den ersten kohärenten Kandidaten

| Partition | Behandlung | Begründung |
|---|---|---|
| `system` | neu bauen und aufnehmen | Android-14-Systemziel |
| `system_ext` | neu bauen und aufnehmen | HCT-/Systemerweiterungen |
| `product` | neu bauen und aufnehmen | Produktkonfiguration und Apps |
| `vbmeta_system` | neu erzeugen und aufnehmen | bindet die neuen system/product/system_ext-Hashtrees |
| `vbmeta` | abhängig vom Schlüsselmodell; für einen explizit geschlossenen ersten Testsatz einplanen | muss geändert werden, wenn Kettenschlüssel oder Rollback-Metadaten von `vbmeta_system` wechseln |
| `vendor` | Stock beibehalten | nur zulässig bei bestätigter Live-Kompatibilität und unveränderten Extents |
| `boot`, `dtbo`, `recovery` | zunächst Stock beibehalten | Kernel/QLED/Touch-Risiko; bei Partial-OTA runtime-SOURCE_COPY, sofern in der Live-A/B-Liste |
| `devcfg`, `rpm`, `tz`, `xbl` | Stock beibehalten | Firmware-/Bootloader-Bereich; MCU bleibt ausgeschlossen |

Wenn derselbe bekannte `vbmeta_system`-Kettenschlüssel und dieselbe Rollback-Konfiguration verwendet werden können, muss das äußere `vbmeta` technisch nicht allein wegen neuer Hashdeskriptoren in `vbmeta_system` wechseln. Bei einem neuen selbst kontrollierten Kettenschlüssel sind `vbmeta_system` und `vbmeta` gemeinsam neu zu erzeugen; die Bootloader-Vertrauensfrage bleibt davon unabhängig offen.

## LF2-Stock-Evidenz

- `update_engine`: Android-33-AArch64, 2.394.544 Byte, SHA-256 `da5e85ec1929eb58d21af87713fee4ad102827d1bc82a5d9e92052553c7e0d1c`, Build-ID `f8227e07a431b1e4d7db6588c1091259`.
- Enthaltene Diagnosezeichenketten bestätigen Ablehnung partieller Updates ohne Snapshots, Generierung von Operationen für nicht im Payload enthaltene Partitionen und Prüfung untouched dynamic extents.
- LF2-`care_map.pb` enthält `product`, `system`, `system_ext` und `vendor` mit LF2-Fingerprints.
- Der vorhandene LF2-Payload selbst ist **kein** Partial-Payload (`partial_update=false`, Minor-Version 0); er beweist daher nicht, dass das konkrete Fahrzeuggerät eine neu signierte Partial-OTA akzeptiert.

## Vor einem Produktions-Payload zwingend offline

- vollständige `target_files`-Metadaten für das Geräteprodukt erzeugen: `misc_info.txt`, `ab_partitions.txt`, `dynamic_partitions_info.txt`, `update_engine_config.txt`, Images und Build-Properties;
- APEX-Inventar, VINTF, Kernel-/Vendor-ABI und SELinux mit der gewählten Stock-Vendor-Basis prüfen;
- AVB-Deskriptoren und Rollback-Werte des erzeugten Zielsets schließen;
- den echten AOSP-Paketierungsweg mit gebautem `delta_generator`/`brillo_update_payload` nachweisen;
- fertigen Payload erneut extrahieren und alle Zielimages gegen die Buildoutputs vergleichen.

## Nur am Gerät beantwortbar, zunächst read-only

- aktive und inaktive Slotnummer sowie Merge-/Snapshot-Zustand;
- `ro.product.ab_ota_partitions` beziehungsweise OEM-äquivalente A/B-Liste;
- Live-`lpdump`: Gruppen, Größen, Extents und Metadaten beider Slots;
- Live-Hashes und Buildidentität der beibehaltenen Partitionen;
- tatsächlich aktivierte Snapshot-/Virtual-A/B-Fähigkeiten;
- Akzeptanz des Payload-Zertifikats und der AVB-Schlüsselkette;
- getesteter Rückweg mit vollständiger Sicherung.

Ohne diese Nachweise bleibt das Ergebnis ein Offline-Kandidat, nicht flashbar und nicht hardware-abgenommen.
