# Dasaita QCM6125 (zst27) gegen XTRONS LF2 – Firmware-Vergleich

Stand 2026-11-25. Rein offline aus den OTA-Dateien gelesen, nichts am Gerät geändert. Vergleichsstände:

| | Dasaita | XTRONS LF2 (unser Stock) |
|---|---|---|
| Datei | `dasaita-zst27_SC138_13_V1_(20260811)-ota/update.zip` (früher `~/Downloads/update.zip`), 1.845.295.879 B, SHA-256 `b8b27da1…` | `lf2-15_SC138_V2_13_(20260717)-ota/update.zip` |
| Build | `Doro/S10A/QCM6125:13/S10A_123/eng.hct.20260811.102251` | `…/eng.hct.20260717.154837` |
| `ro.build.device.version` / `post-device-version` | V1 | V2 |
| `ro.product.customer.id` | `zst27_360d` | `lf2` |
| `ro.product.android.cid` | `867CF19F` | `0` |
| Kernel | 4.14.190 `#411` (11.08.2026) | 4.14.190 `#770` (17.07.2026) |
| MCU (laut Foto/Gerät, nicht im OTA) | Foto-Gerät: `MTCHS_HA4Z_V4.16e_1` (19.06.2025), Build 20250311, Kernel `#179` | `HCTGS_HCT_V4.57t_1` |

## Gemeinsamkeiten
- Gleiche Plattform (Doro/S10A/QCM6125, Board S10A_123, Android 13, Patchlevel 2022-08-05, `pre-device=QCM6125`).
- Gleiche 13 Partitionen und gleiche dynamische Gruppe `qti_dynamic_partitions` (6.438.256.640 B). boot/dtbo/recovery/vbmeta-Größen identisch.
- Gleiches OTA-Zertifikat (AOSP-Testschlüssel, SHA-256 `A4:0D:A8:0A:…`).
- Properties in system, system_ext, product und vendor bis auf Build-IDs identisch; Unterschiede nur: `ro.build.device.version`, `ro.product.customer.id`, `ro.product.android.cid`, `ro.fota.version`, `ro.boot.oem.pkg`.
- Gleiches Panel (`dsi_td4330_truly_vid_display`); gleiche Kernel-Befehlszeile.
- Vendor: 2897 gegen 2896 Dateien. Nur vier Änderungen: `etc/media_codecs.xml` und `media_codecs_vendor.xml` (AVC-Encoder aktiviert, HEIC-Encoder entfernt), neu `etc/media_codecs_vendor2.xml`, `bin/init.qcom.early_boot.sh` (bessere Auflösungs- und Dichteerkennung für CAR). Am Dekoder ändert sich nichts.

## Unterschiede
- Kundenschicht: Dasaita `ZST27Launcher3/BlueTooth/BtMusic/Music/Radio/AmpSetupDTS/widget`, `HCTCarAmpSetup`, `HCTMovieMsm`, `carGyro`, `tpms`, `zlink6 6.1.07`, Google PDF Viewer, `MultiRound`, `/system/etc/3603D`. XTRONS: `LF2Launcher3/BlueTooth/BtMusic/Radio`, `LF3Music`, `LFAmpSetup`, `LFMovieMsm`, `OBD`, `zlink5 5.6.1`.
- Boot/dtbo/recovery/vbmeta verschieden; dtbo +3 KB (u. a. Eintrag „UHCT lvds video mode dsi panel“).
- Außerhalb der Kundenschicht kaum Änderungen: `framework-res.apk`, `services.jar`, `libandroid_runtime.so` (32/64 Bit), `time_in_state.o`, HCT-Apps (`HCTManagerService`, `HCTCanBus`, `HCTBlueToothManager`, `HCTApkInstall`, `HCTControlSettings`, `HCTCarTouch`, `HCTBackView`, `HCTAvin`, `HCTSettingsMsm13`, `HCTSystemUIMsm13`). Keine Codec-, Grafik- oder gralloc-Dateien betroffen.
- Nicht verglichen: Inhalt der APKs/Bibliotheken (nur Größe/Rechte), SELinux-Labels, MCU-Firmware.

## Ist die Versionsabweichung für ein echtes Update relevant?
Ja, aber nur als **Sperre des Herstellers**, nicht als technische Update-Voraussetzung:
- Die Meldung „Device version (%1$s) does not match update package version (%2$s). Cannot update.“ steckt in der **System-App `HCTUpdateService`**. Sie liest `post-device-version=` aus der OTA-Metadata, `ro.build.device.version` und `ro.product.customer` (alles in den Strings der APK gefunden; die genaue Vergleichslogik ist nicht disassembliert). Sie ist ein reiner Gleichheitstest, kein „Downgrade“-Test: bei dem Dasaita-G13-Paket V2.1 gegen V2 kam genau diese Meldung (siehe `FORUM_POST_IQP94M245P_REVIDIERT.md`, Abschnitt 9).
- Das **HCT-Recovery** („Android Recovery by HCT V13.1.0“) enthält ebenfalls `post-device-version`, `ro.build.device.version`, `pre-device`, `post-timestamp`, die Downgrade-Prüfung („… and downgrade not allowed“), die Prüfung der Gesamtdatei-Signatur und MCU-Prüfungen („MCU customer“, „MCU verify fail. MCU version unmatch!!!“). Es sucht beim Update außerdem MCU-Images (`imcu.img`, `gmcu.img`, `hmcu.img`, `nmcu.img`, `dmcu.img`) neben der `update.zip`. Welche dieser Prüfungen ein Paket wirklich abweist, ist aus den Strings allein nicht sicher.
- Aus AOSP-Sicht (update_engine) ist die Dasaita-Datei gültig: gleiche Signatur, `pre-device=QCM6125`, neuerer Zeitstempel (1786414967 > 1784274352). Customer- und Device-Version-Werte sind reine HCT-Zusätze.
- Wichtiger als die Sperre ist die Frage, was das Dasaita-System von der MCU erwartet: `HCTManagerService` meldet die Kunden-ID an die MCU (`CAR_M_RPT_CUSTOMER_ID`), `HCTSettings` zeigt „MCU customer“. Eine falsche Kundenzuordnung oder ein anderes MCU-Protokoll (MTCHS gegen HCTGS) kann Radio, Lenkradtasten, CAN, DSP und Bluetooth stören.

## Fazit
- Plattform und Vendor sind praktisch gleich, die Betriebssystem-Ebene ist derselbe HCT-Baum mit anderer Kundenschicht.
- Ein Flash der Dasaita-Datei auf das XTRONS-Hauptgerät bleibt riskant (Updater-Sperre, MCU/Kundenbindung). Nicht ohne Testgerät und Rückweg (gesichertes Stock-Image) versuchen.

## Methode (reproduzierbar)
Payload entpackt mit `QCM6125-BUILDER/qcm6125_builder/extract.py`; Dateilisten mit `debugfs -R "ls -p"`; Properties mit `debugfs -R "cat …"`; Strings mit `strings`. Temporäre Dateien lagen im Scratchpad und sind gelöscht.

## Perplexity-Recherche (2026-11-25, unverifiziert, Quellen dort nachprüfen)
- Dasaita-Qualcomm-Geräte sind laut Recherche fast alle QCM6125/SD665: **G12** (Android 12, `zst27_sc138_12_(20241126)`), **G13/G13 Plus** (Android 13, `zst27_sc138_13_V1/V2(20260811)`, MCU `MTCHS_HA4Z`), **Vivid13** (`telenav_scout_SC138-13.0_ota(20260625)-V1/V2`, anderer Kunden-/Projektname).
- Dasaita warnt, vor dem Flashen **V1 oder V2** des Android-13-Pakets zu prüfen. Unser Gerät hat `ro.build.device.version=V2`, die hier abgelegte Dasaita-Datei ist **V1** → das passende Paket wäre `zst27_sc138_13_V2(20260811)`. Was V1/V2 technisch bedeutet (Hardwarevariante, dtbo, Panel?), ist offen: V1- und V2-Paket gegeneinander vergleichen.
- XDA-MTCH-Thread: Das Android-ROM (`update.zip`) sei für alle MTCH-QCM6125-Geräte verschiedener Hersteller gemeinsam nutzbar, das MCU-Image (`dmcu.img`) dagegen herstellerspezifisch und nie mit fremden Dateien zu flashen. Belege gibt es nur für MTCH/HCTGQ-MCUs (u. a. Eonon/Dasaita auf HCTGQ, Eonon-HCTGQ-MCU auf Xtrons-HCTGQ mit gleicher Platine). Für **MTCHS_HA4Z (Dasaita) ↔ HCTGS_HCT (XTRONS)** wurde kein Fall gefunden.
- Berichtete Fehlerbilder beim Fremd-Flash: „Version Unmatch -04“, „illegal system“, „MCU customer … / MCU verify fail / MCU version unmatched“, tote oder falsch belegte Lenkradtasten, Zlink-Kanal „MISSMATCH“, evtl. CAN/Audio. Passt zu den Strings im HCT-Recovery (siehe oben).

## V1 gegen V2.1 (Dasaita, 2026-08-11) – was „device version“ technisch bedeutet
Beide Pakete extrahiert und verglichen (system, system_ext, product, vendor, boot, dtbo, recovery, vbmeta), 2026-11-25.

- **Dateibestand identisch:** system 5478, system_ext 2724, product 671, vendor 2897 Dateien, keine hinzugekommenen oder fehlenden, keine geänderten Rechte. Partitionsgrößen gleich (nur vendor 24 KiB kleiner bei V2.1).
- **Der Unterschied ist das Dateisystem von /data** (aus dem Vendor-`fstab.default`/`fstab.emmc`, ebenso im Boot-Ramdisk):
  - **V1:** `userdata` = **f2fs** mit Verschlüsselung (`fileencryption=aes-256-xts…`, `metadata_encryption`, `inlinecrypt`, `checkpoint=fs`).
  - **V2.1:** `userdata` = **ext4**, ohne Verschlüsselung (`barrier=1,noauto_da_alloc,discard`).
  - Weitere Unterschiede: Kernel-Binary (gleiche Größe, anderer Hash), `build.prop` (Build-IDs und `ro.build.device.version`), `NOTICE.xml.gz`; dtbo unterscheidet sich nur in einer Fingerprint-Zeichenkette.
- **XTRONS LF2 (`ro.build.device.version=V2`) hat denselben fstab wie Dasaita V1** (Byte für Byte gleich, f2fs + Verschlüsselung). Die Bezeichnungen V1/V2/V2.1 sind also **nicht zwischen den Herstellern vergleichbar**: das XTRONS-„V2“ entspricht dateisystemseitig dem Dasaita-„V1“, nicht dem Dasaita-„V2.1“.
- **Folgerung:** Die Geräteversion kodiert das **/data-Layout**. Die Sperre („Device version (V2) does not match update package version (V2.1)“) schützt davor, ein Paket mit anderem /data-Dateisystem zu installieren (Datenverlust/Bootloop). Das V2.1-Paket war für das XTRONS-Gerät zu Recht gesperrt; das Dasaita-V1-Paket hat dasselbe /data-Layout, nur eine andere Bezeichnung.
- **dtbo ist Hardware:** XTRONS-dtbo gegen Dasaita-dtbo unterscheiden sich in Audio/Pinctrl-Knoten (u. a. `tasha_codec`, `wsa_spkr`, `cdc_sec_i2s`, Kühlkarten). Das spricht dafür, dass das dtbo zur Audio-Hardware des jeweiligen Geräts gehört – ein Fremd-dtbo würde die Audio-Konfiguration verändern. Der Builder übernimmt das dtbo aus dem Stock des Zielgeräts, das bleibt richtig.
- Nicht ermittelt: ob das Kernel-Binary V1/V2.1 wirklich andere Dateisystem-Optionen kompiliert hat (nur Hash-Unterschied bei gleicher Größe).

## Weitere Marken und XTRONS-Modelle (Perplexity, 2026-11-25, unverifiziert – Quellen dort nachprüfen)
**Marken mit QCM6125:**
- **Eonon** (VWA12S-6G, UA13SK Plus, GMA12S-6G, M3BLA12S; Android 12/13, 6 GB + 64 GB): laut XDA-Thread ausdrücklich **HCT-MCU** auf QCM6125 – der einzige Beleg für dieselbe Plattformfamilie wie Dasaita und XTRONS.
- **Joying** (JY-UTS10N4 u. a.): QCM6125, aber MCU **STA_JY**, nicht HCT. **Choiceway/AiNavi GT6-EAU**: MCU `RLC0_GT6E`, nicht HCT. → andere Plattformen, die HCT-Annahmen des Builders (HCTManagerService, HCT-Updater, LF2-/ZST27-Apps) gelten dort nicht.
- **Seicane, Hizpo, Owtosin:** QCM6125, HCT-Basis nicht bestätigt. **Ownice A5, NaviFly, Carlinkit Tbox:** KI-Boxen, keine Head Units.

**XTRONS-Modelle (Händlerangaben, nicht geprüft):** IQ92MTVP (Android 12), IQ94MTVP, IQ84A3AP, TIQ742P (Android 14), IQP9253BP (Android 13), IQP12ACHLP (Android 12, QCM6125 nicht bestätigt), IQP92M245P (Android 13); die Händlerseiten nennen für IQP94M245P teils Android 14, unser Gerät läuft mit Android 13. Weitere genannte Android-14-Modelle: IQP94M350P, IQP94M164P, IQ8446BH, IQ7446BL, IQ1439BH, QGBS25*-Serie (12,3", 6 GB + 64 GB).
**Folgerungen:** Der Modellname beweist keine Firmware-Gleichheit; entscheidend sind Build-Fingerprint, Kunden-ID und Geräteversion. Android-12- und Android-14-Pakete sind andere Zweige (andere Fingerprints) – für sie braucht der Builder eigene Profile; der Familien-Check (`Doro/S10A/QCM6125:13/S10A_123`) erkennt sie nicht.

## XTRONS V1 (20260430) gegen V2 (20260717) und Korrektur zur „device version“ (2026-11-25)
Pakete aus `~/Downloads/lf2_15_SC138_V1_13_(20260430)-ota.7z` und `lf2-15_SC138_V2_13_(20260717)-ota.7z` (das V2-`update.zip` ist byte-identisch mit unserem Stock, SHA-256 `e799ee31…`).
- **XTRONS V1:** Build `eng.hct.20260430.180410`, `post-device-version=V1`, Zeitstempel 1777543231, Kernel `#236`. Dateibestand wie V2 (system/product/vendor 4843/665/2896 Dateien identisch). Unterschiede nur: ZLink 5.6.0 gegen 5.6.1, kleine Änderungen an `framework.jar`, `services.jar`, `HCTSettingsMsm13.apk`, `LF2Launcher3.apk`, `fscsdkbw123`, `z-link.sh`, `apns-conf.xml`, einigen Vendor-Bibliotheken (Kamera, wigig), Kernel und dtbo/recovery/vbmeta (neu gebaut).
- **`/data`-Layout identisch:** Beide fstabs (`fstab.default`, `fstab.emmc`) sind byte-gleich, `userdata` = f2fs + Verschlüsselung in V1 und V2. Beim XTRONS ändert V1 → V2 also **nichts** am Dateisystem.
- **Das Boot-Firmware-Set unterscheidet sich:** `xbl`, `tz` und `rpm` sind in V1 und V2 verschieden (`devcfg` gleich). Querbeziehung der vier Pakete (SHA-256-Präfixe): **tz und rpm sind innerhalb einer Generation gleich, markenübergreifend** – XTRONS V1 = Dasaita V1 (`tz 6312c5ec`, `rpm eaa29690`) und XTRONS V2 = Dasaita V2.1 (`tz 0f6f4228`, `rpm cbf1c4bd`). `xbl` ist je Paket verschieden (XTRONS V1 `523589d5`, V2 `c6342ed5`; Dasaita V1 `ecbda158`, V2.1 `c277bfb7`).
- **Korrektur:** Die frühere Aussage „device version kodiert das /data-Layout“ war zu eng. Die Geräteversion kennzeichnet die **Firmware-Generation (tz/rpm/xbl, also Boot-/TrustZone-Firmware)**. Das /data-Layout ist ein zusätzlicher Unterschied nur bei Dasaita V2.1 (ext4). Die HCT-Prüfung („Device version … does not match“) schützt damit vor einem Wechsel der Boot-Firmware-Generation, bei V2 → V1 auch vor einem Downgrade von tz/xbl/rpm (Rollback-Schutz von Qualcomm, nicht geprüft, aber ein realistisches Risiko).
- Folgerung für den Builder: Ein XTRONS-V1-Paket ist für XTRONS-Geräte der V2-Generation **nicht** gedacht (Meldung „another firmware generation“). Für Geräte der V1-Generation gibt es das Profil `xtrons-lf2-v1_13-20260430` (experimentell, Patches nur bei identischem Stock-APK; Launcher3QuickStep und HCTSettings sind in V1 andere Dateien als in V2, die LF2-Patches greifen dort nicht).

## Präzisierung durch die M.I.C.-Pakete (2026-11-26)
Die sechs M.I.C.-Pakete (siehe `MIC_SNAPDRAGON665_ANALYSE.md`) liefern ein drittes Markenpaar und schärfen die Aussage zur Geräteversion:
- **V2 und V2.1 teilen dieselbe Boot-Firmware:** M.I.C. V2 (20260309) und V2.1 (20260305) haben identische `tz` (`0f6f4228`) und `rpm` (`cbf1c4bd`), auch gleich wie XTRONS V2 und Dasaita V2.1. Sie unterscheiden sich im `/data`-Dateisystem: V2 = f2fs mit Verschlüsselung, **V2.1 = ext4**. Die Generation „2“ umfasst also V2 und V2.1; **V2.1 ist die ext4-Variante derselben Generation**.
- **V1 ist die Generation davor** (`tz 6312c5ec`, `rpm eaa29690`), bei XTRONS, Dasaita und M.I.C. gleich; `/data` f2fs mit Verschlüsselung.
- `xbl` unterscheidet sich weiterhin pro Paket und hat keine feste Zuordnung zur Generation.
- Folge für den Builder: V1 gegen V2/V2.1 wird als „andere Firmware-Generation“ abgewiesen, V2 gegen V2.1 als „anderes `/data`-Layout“ (Formatierung nötig).
