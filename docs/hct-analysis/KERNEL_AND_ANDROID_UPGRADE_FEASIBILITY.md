# Kernel-Optimierung und neuere Android-Versionen

Grundlage: Laufzeitdiagnose des IQP94M245P sowie die extrahierten Images aus `lf2-15_SC138_V2_13_(20260717)-ota`.

## Aktueller technischer Stand

| Ebene | Befund |
|---|---|
| Kernel | Linux `4.14.190`, ARM64, Qualcomm/HCT-spezifisch |
| Android Framework | Android 13 / API 33 |
| Vendor | Android 11 / API 30, VNDK 30 |
| VINTF | Device Manifest `target-level="5"`, Kernel target level 5 |
| Partitionierung | Treble, dynamische Partitionen, A/B und Virtual A/B |
| HALs | unter anderem Audio HIDL 6.0, Kamera Provider 2.4, Keymaster 4.0 sowie zahlreiche Qualcomm-HIDL-Dienste |
| CPU-Regelung | zur Laufzeit `schedutil`; 4 Kerne bis 1,8048 GHz, 4 Kerne bis 2,016 GHz |
| Kernel-Funktionen | PREEMPT, WALT, PSI, zRAM, F2FS, CPUIdle, mehrere CPU-/Devfreq-Governor vorhanden |
| Kernelmodule | zahlreiche Qualcomm-Audio-/WLAN-Module; erzwungene Modulsignatur (`MODULE_SIG_FORCE`) |

## Sinnvolle Optimierungen ohne neuen Kernel

Der vorhandene Kernel enthält bereits die wichtigsten Mechanismen. Die größten realistischen Verbesserungen kommen deshalb zunächst aus messbaren Laufzeit- und Userspace-Anpassungen:

1. `schedutil` nur anhand von Bootzeit, UI-Latenz, Temperatur und Lastprofil feinabstimmen; nicht pauschal auf `performance` wechseln.
2. zRAM-Größe, Swappiness und LMKD-Verhalten messen und auf 8 GB RAM abstimmen.
3. I/O-Scheduler und Read-ahead für den tatsächlichen `mmcblk0`-Speicher benchmarken.
4. CPU-Sets/SchedTune für Launcher, Navigation, Audio und Hintergrunddienste prüfen.
5. unnötige Autostarts, Logging- und Telemetriedienste reduzieren; das ist meist wirksamer und risikoärmer als Kernel-Patches.
6. Wake-/Sleep-Verbrauch sowie thermisches Verhalten über längere Standzeiten erfassen.

Nicht empfohlen sind blindes Overclocking, Undervolting, Deaktivieren der Thermalregelung oder dauerhaft hohe Mindestfrequenzen. Im Fahrzeug verschlechtern diese Änderungen Hitze, Stabilität und Standby-Verbrauch und können Audio-/Kamera-Timing beeinträchtigen.

## Eigener Kernel-Build

Ein neu gebauter Kernel 4.14 wäre theoretisch möglich, ist derzeit aber nicht reproduzierbar abgesichert:

- der vollständige, exakt passende HCT-/XTRONS-Kernelquellstand und die Defconfig fehlen;
- proprietäre HCT-Treiber hinter `/dev/mtc-car`, `/dev/mtc-av`, CVBS und 360° müssen erhalten bleiben;
- DTB/DTBO, Touch und QLED-Display sind hardwarevariantenspezifisch;
- externe Qualcomm-Audio-/WLAN-Module müssen exakt zur Kernel-ABI passen;
- das System erzwingt signierte Kernelmodule, der OEM-Modulsignierschlüssel fehlt;
- Boot-Image und AVB-Kette müssten passend aktualisiert werden.

Ein Sprung auf Kernel 4.19, 5.4 oder neuer ist deshalb derzeit **sehr unwahrscheinlich sinnvoll**. Er wäre ein vollständiger Board-Support-Port und keine normale Optimierung. Für Android 14 ist ein Kernel-Upgrade nicht zwingend erforderlich, wenn ein kompatibles GSI über dem unveränderten Android-11-Vendor/Kernel betrieben wird.

## Machbarkeit neuer Android-Systeme

| Ziel | Boot-Chance | Chance auf vollständige Head-Unit-Funktion | Einschätzung |
|---|---|---|---|
| optimiertes Stock Android 13 | hoch | hoch | sinnvollstes Primärziel |
| exakte offizielle XTRONS-Android-14-Firmware für IQP94M245P/HCTGS/QLED | offen bis mittel | potenziell hoch | nur nach Inhalts-, Signatur- und Hardwareabgleich; Shopangabe allein genügt nicht |
| AOSP-14-GSI mit Stock Kernel/Vendor | plausibel, aber unbewiesen | zunächst niedrig | bester experimenteller Bring-up-Kandidat nach Backup/Restore |
| gerätespezifisches AOSP 14 | langfristig möglich | mittel bis hoch nach erheblicher Portierung | benötigt Device Tree, Blobs, HCT-Integration und eigene Tests |
| LineageOS 21 (Android 14) | langfristig möglich | wie AOSP 14, anfangs niedrig | erst nach erfolgreichem AOSP-/GSI-Bring-up sinnvoll |
| Android 15 / entsprechendes LineageOS | niedriger als Android 14 | niedrig | alte Vendor-HALs und Kernel 4.14 erhöhen Kompatibilitätsaufwand |
| Kernel- und Vendor-Neubau für moderne Android-Basis | sehr niedrig | offen | ohne vollständige Quellen und Hardwaredokumentation kein realistisches erstes Ziel |

## Warum ein GSI nicht automatisch alle Funktionen erhält

Das Vendor-Manifest ist sauber als Android-11-Device-Level 5 beschrieben. Ein geeignetes neueres Framework kann ältere Treble-HALs grundsätzlich weiterhin berücksichtigen. Trotzdem liegen zentrale Head-Unit-Komponenten nicht vollständig im Vendor:

- `HCTManagerService` und `HCTCanBus` befinden sich als privilegierte Apps im Stock-System;
- HCT SystemUI, Settings, Launcher und Berechtigungsdateien sind über System/System-Ext verteilt;
- die Apps benötigen OEM-Signaturen, private Framework-APIs, JNI-Bibliotheken und Bootreihenfolgen;
- BackView, Audioquellenumschaltung, ACC/Sleep, Lenkradtasten und CAN müssen separat erhalten oder neu angebunden werden.

Ein AOSP-GSI kann daher möglicherweise Display, Touch, GPU, WLAN und normales Android starten, während Radio, DSP, MCU-Audio, Rückfahrkamera, CAN und Standby zunächst fehlen oder fehlerhaft sind. Die gesicherten HCT-APKs und Framework-Dateien ermöglichen anschließend einen Port, aber nicht durch bloßes Kopieren: Shared UIDs, Plattformsignaturen, `CarManager`, `CarService` und die JNI-Brücke müssen konsistent in das Zielsystem integriert werden. Details stehen in `HCT_APP_PORTABILITY.md`.

## Empfohlener Entwicklungsweg

1. Stock Android 13 optimieren und die gewünschten Funktionen als normale Companion-/Launcher-Komponenten umsetzen.
2. Vollbackup, Fastboot/Fastbootd und belastbaren Restoreweg herstellen.
3. Exakte VINTF-/Partitionsprüfung gegen einen konkreten ARM64-AOSP-14-GSI-Kandidaten durchführen.
4. GSI nur als reversiblen Bench-Test für Boot, Display, Touch, GPU und Basisfunktionen verwenden.
5. HCT-/MCU-Funktionen einzeln inventarisieren und portieren.
6. Erst auf dieser Grundlage einen gerätespezifischen AOSP-14-Tree und anschließend LineageOS 21 aufbauen.

## Kurzurteil

Kernel-Tuning ist möglich, aber ein Kernel-Versionssprung ist derzeit kein sinnvoller Hebel. Android 14/AOSP 14 ist technisch plausibel und der richtige Forschungsstand. LineageOS 21 ist kein separater einfacher Flashweg, sondern die nächste Stufe nach einem funktionierenden AOSP-14-Bring-up. Android 15 oder neuer sollte erst verfolgt werden, wenn Android 14 mit allen Fahrzeugfunktionen stabil läuft.

