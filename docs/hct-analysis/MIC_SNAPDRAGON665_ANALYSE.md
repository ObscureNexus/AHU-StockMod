# M.I.C. Autoradio – Snapdragon 665 (QCM6125): Analyse der sechs Firmware-Pakete

Stand 2026-11-26. Quelle: `https://www.mic-autoradio.com/pages/updates` (Bereich „QCM 6125 / Snapdragon 665“, gespeicherte Seite) und die dort verlinkten Pakete. Alles wurde **offline aus den Dateien** gelesen; nichts davon wurde auf einem Gerät geflasht oder getestet. Die Pakete liegen unter `_firmware/mic/`.

Modelle laut M.I.C.: AV8V7 / Pro / Ultra, AV9V2 / Pro / Ultra, AU10, AU7, AVT7 / Pro / Ultra, AVTO7 / Pro / Ultra, AF7, AO7, AO8, AB8, AB9.

## Pakete

| Ordner in `_firmware/mic/` | Android | Build | Gerätevers. | `/data` | Kernel |
|---|---|---|---|---|---|
| `mic-665-android10_(20220518)-ota` | 10 | `eng.hct.20220518.151733` (test-keys) | – | ext4, FBE | 4.14.117 `#16` |
| `mic-665-android12_(20240411)-ota` | 12 | `eng.hct3.20240411.172507` | – | f2fs, FBE | 4.14.190 `#97` |
| `mic-665-android13-V1-no-carplay_(20260116)-ota` | 13 | `eng.hct.20260116.101921` | V1 | f2fs, FBE | 4.14.190 `#268` |
| `mic-665-android13-V1_(20260305)-ota` | 13 | `eng.hct.20260305.150517` | V1 | f2fs, FBE | 4.14.190 `#278` |
| `mic-665-android13-V2.1_(20260305)-ota` | 13 | `eng.hct.20260305.164134` | V2.1 | **ext4** | 4.14.190 `#279` |
| `mic-665-android13-V2_(20260309)-ota` | 13 | `eng.hct.20260309.091923` | V2 | f2fs, FBE | 4.14.190 `#280` |

Jeder Ordner enthält nur noch `update.zip` (das A/B-OTA); alle entpackten Images und die Herstelleranleitungen wurden nach der Analyse gelöscht, um Platz zu sparen (jederzeit mit `qcm6125-builder extract` wiederherstellbar). Die Ergebnisse stehen in dieser Datei und in `config/firmware.json`.

## Gemeinsame Basis mit XTRONS und Dasaita
- Dieselbe HCT-Plattform: `Doro/S10A/QCM6125:13/S10A_123/eng.hct.*`, dieselben 13 Partitionen, dynamische Gruppe `qti_dynamic_partitions` mit 6140 MiB, Kernel 4.14.190 (`hct@r940xa`), `ro.fota.type=carProjector`, Vendor auf Android 11.
- **App-Bestand:** 182 Ordner in system/system_ext/product, bei **allen vier Android-13-Paketen identisch** (V1, V1-ohne-CarPlay, V2, V2.1). Gegen XTRONS LF2 V2 gleich bis auf die Kundenschicht (unten).
- **Kundenschicht (M.I.C. = Kunde `sych1`, `ro.product.customer=SYCH`, `.sub=SYCH1`):**

| LF2 (XTRONS) | M.I.C. | Funktion |
|---|---|---|
| `LF2Launcher3` | `SYCH1Launcher2` | Launcher |
| `LF2BlueTooth` | `HCT4BlueTooth` | Bluetooth |
| `LF2BtMusic` | `HCT4BtMusic` | Bluetooth-Musik |
| `LF2Radio` | `SYCHRadio` | Radio |
| `LF3Music` | `HCT4Music` | Musik |
| `LFAmpSetup` | `HCT8AmpSetup` | DSP/Verstärker |
| `LFMovieMsm` | `HCTMovieMsm` | Video |
| `HCTFileBrowser` | `HCT4FileBrowser` | Dateiauswahl |
| `HCTUsbIpod` | `HCT4UsbIpod` | USB/iPod |

  Diese Zuordnung steht als `aliases` in den Profilen; der Builder behandelt die M.I.C.-Apps damit wie ihre LF2-Gegenstücke (Beschreibung, Risiko, Schutz).
- **MCU:** wird bei M.I.C. nicht betrachtet (Feld `mcu_family` = `n/a`); der Builder fasst die MCU ohnehin nie an.

## Geräteversion, Generation und Dateisystem
Die M.I.C.-Seite sagt: V1, V2, V2.1 sind „unterschiedliche Hardwareausführungen“. Die Pakete bestätigen und präzisieren das:
| Gruppe | `tz` | `rpm` | `/data` |
|---|---|---|---|
| V1 (beide Pakete) | `6312c5ec` | `eaa29690` | f2fs + Verschlüsselung |
| V2 | `0f6f4228` | `cbf1c4bd` | f2fs + Verschlüsselung |
| V2.1 | `0f6f4228` | `cbf1c4bd` | **ext4** |

- `tz` und `rpm` sind **markenübergreifend** gleich: V1 = XTRONS V1 = Dasaita V1; V2 = V2.1 = XTRONS V2 = Dasaita V2.1.
- **V2.1 ist die ext4-Variante derselben Generation wie V2.** Ein Wechsel V2 ↔ V2.1 würde `/data` neu formatieren (Daten weg); genau davor schützt die HCT-Prüfung der Geräteversion.
- `xbl` ist pro Paket verschieden (V1 `5164c4c2`, V1-ohne-CarPlay `d37567c1`, V2 `f90b2eca`, V2.1 `e6e831e9`).
- Android 12 und 10 haben keine `tz`/`rpm`-Partition im Paket; `devcfg` von Android 12 ist identisch mit Android 13 (`334b7b8a`).

## Die einzelnen Pakete
- **Android 10 (2022):** ältere Aufteilung, **keine** `system_ext`-Partition, dynamische Gruppe nur 4092 MiB (`system`, `product`, `vendor`), Kernel 4.14.117. Launcher liegt unter `/system/priv-app/SYCH1Launcher2`.
- **Android 12 (2024):** dieselbe Aufteilung wie Android 13, Gruppe 6140 MiB. M.I.C.: nur für Geräte, auf denen schon Android 12 läuft.
- **Android 13 V1 (20260305)** und **V1 ohne CarPlay (20260116):** gleiche App-Liste, gleiche Boot-Firmware (`tz`, `rpm`, `devcfg`); verschieden sind `xbl`, `boot`, `dtbo`, `vbmeta`, `vbmeta_system`, `recovery` (das ältere Paket ist ein anderer Build mit Kernel `#268` statt `#278`). Laut M.I.C. ist die Variante „ohne MFI-Chip“ für Geräte mit nachträglich freigeschalteter Android-Auto-Lizenz gedacht. **Wo im Paket genau der MFI-Unterschied liegt, konnte ich ohne Dekompilieren von dtbo/Kernel nicht feststellen.**
- **Android 13 V2 / V2.1:** Pakete vom 9. bzw. 5. März 2026; unterschiedliche `boot`/`dtbo`/`vbmeta`, `/data` wie oben.

## Was der Builder daraus macht (v1.1)
- Neue Marke **`M.I.C.`** in `config/firmware.json` mit Layouts V1/V2 = `f2fs+FBE`, V2.1 = `ext4`.
- Sechs Profile `mic-sych1-*`. Die vier Android-13-Pakete sind **experimentell** baubar für die jeweilige eigene Geräteversion (Magisk-Boot wird aus dem Paket erzeugt; Preinit-Gerät `mmcblk0p44` von XTRONS übernommen, unverifiziert). Android 10 und 12 sind **nur Analyse** (`analysis_only`: der Builder arbeitet mit Android 13).
- Geprüft am V2-Paket (`plan`, Katalog, Patch-Prüfung): Die LF2-Patches **Launcher3QuickStep** und **Settings (Dev-Kachel)** werden automatisch **abgeschaltet**, weil die Stock-APKs von M.I.C. anders sind als die LF2-Vorlage; „Overview-Skalierung“, Vulcan-Launcher, HCT Tools und „Root sichtbar“ bleiben an. **Vulcan ersetzt hier `SYCH1Launcher2`**, nicht `LF2Launcher3`.
- Ein Paket einer anderen Geräteversion wird wie bisher abgewiesen: V1 ↔ V2 als „andere Generation“ (Rollback-Risiko), V2 ↔ V2.1 als „anderes /data-Layout“.

## Offene Punkte
- Nichts davon ist auf einem M.I.C.-Gerät getestet.
- Patches für `Launcher3QuickStep` und `HCTSettings` müssten aus den M.I.C.-APKs neu erzeugt werden, wenn sie auch dort gelten sollen.
- Der MFI-Unterschied der V1-Pakete und der Preinit-Gerätename sind unverifiziert.
