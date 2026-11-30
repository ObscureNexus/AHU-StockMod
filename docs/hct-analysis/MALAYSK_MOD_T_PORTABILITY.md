# Übertragbarkeit der Malaysk Mod T auf das IQP94M245P

Quelle: lokal gespeicherter XDA-Thread `[ROM][QCM6125][S][12.0][13.0] Malaysk ROM QCM6125 MCU MTCH,HCTGQ Android 12 - 13`, insbesondere Post `89292315` „Mod T 13.0 Android QCM6125 Android 13 MCU - MTCH, HCTGQ“.

## Kompatibilitätsurteil

Die Mod-T-Firmware selbst ist für das IQP94M245P **NO-GO**:

- Der Autor schließt Geräte mit neuen QLED-Displays ausdrücklich aus.
- Das IQP94M245P besitzt laut offizieller Produktseite ein 9-Zoll-QLED-Display mit 1280 × 720; die Diagnose bestätigt eine 1280 × 720 orientierte UI.
- Mod T nennt ausschließlich die MCU-Familien `MTCH` und `HCTGQ`; das untersuchte Gerät meldet `HCTGS_HCT_V4.57t_1`.
- Gleicher SoC (`QCM6125`) und ähnliche Buildkennung (`S10A`) belegen keine Übereinstimmung von Displayinitialisierung, Touch, Audio/DSP, Kamera, MCU-Protokoll oder AVB-Kette.

Es werden daher weder Malaysk-`boot.img` noch dessen System-, Vendor-, DTBO-, Recovery-, MCU- oder vollständige Update-Images verwendet.

## Was auf eigener Stock-Basis wahrscheinlich umsetzbar ist

| Funktion aus Mod T | Einschätzung | Geeigneter Weg auf dem IQP94M245P | Voraussetzung/Risiko |
|---|---|---|---|
| Normale Custom-Apps | hoch | normale APK-Installation | bereits von Stock unterstützt; keine Fremd-System-APK übernehmen |
| Alternativer Launcher | hoch | als normale HOME-App mit sauberem Rückweg zum Stock-Launcher | OEM-Widgets und interne HCT-Bindings können fehlen |
| Eigener Screensaver/Clock | hoch | normale App plus bekannte HCT-Screensaver-/Key-Pfade | Sleep/Wake und Rückkehr zur Vordergrund-App testen |
| DPI-Anpassung | hoch | reversibel per `wm density`/ADB-Shell | HCT-Dialoge, Kameraoverlays und Touch-Zuordnung prüfen |
| MODE-/Tastenbelegung auf Apps | mittel bis hoch | Companion-App, Accessibility/Key Mapper und bestätigte HCT-Key-/Broadcastpfade | lange/kurze Betätigung und MCU-Doppelereignisse praktisch testen |
| App-Autostart nach Wake/Sleep | mittel bis hoch | Companion-Service auf Basis beobachteter Power-/Wake-Events | Android-Hintergrundlimits und OEM-Sleep-Verhalten testen |
| Netzwerk-/Medieninformationen und Popups | mittel bis hoch | eigene Overlay-/Companion-App | Overlay-/Benachrichtigungsrechte; Ablenkungsfreiheit beachten |
| Magisk auf Stock | technisch plausibel, derzeit nicht freigegeben | ausschließlich das exakt passende Stock-`boot.img` patchen | vollständiges Backup, identische aktive Bootversion, bewiesener Flash- und Restoreweg erforderlich |
| Init-Skripte | hoch nach Magisk | Magisk `service.d`/`post-fs-data.d` statt Änderung des ROM-Init | erst nach sicherem Root-/Rollbackpfad |
| SystemUI-Farben, Statusbar und Soundbar | mittel bis niedrig | versionsgenaues LSPosed-/Magisk-Hooking oder eigene Overlay-App | HCTSystemUI ist plattformsigniert; Änderungen können Boot/SystemUI-Ausfall erzeugen |
| Modifizierte HCT Settings/SystemUI | niedrig | nur nach eigener, versionsgenauer Frameworkanalyse | OEM-Privatschlüssel fehlen; Shared UID, Signature-Permissions und AVB blockieren einfachen APK-Tausch |
| ViperFX/Audio-Effects | mittel bis niedrig | optionales Magisk-Modul, erst sehr spät | Konflikte mit DTS, Qualcomm-Audio-HAL, DSP und Quellenrouting möglich |
| Malaysk Radio/Music/OEM-APKs | offen bis niedrig | jede APK isoliert auf Signatur, ABI und HCT-API prüfen | viele Apps erwarten Malaysk-Framework, Plattformsignatur oder andere Audiokonfiguration |
| Rückfahrkamera-Linien/CAN-/Factory-Mods | niedrig | eigene Stock-Komponenten analysieren und gezielt erweitern | stark fahrzeug-, MCU-, Kamera- und signaturabhängig |

## Warum Magisk grundsätzlich plausibel ist

Für die eigene LF2-Firmware liegt ein extrahiertes `boot.img` vor. Die Diagnose meldet `ro.boot.flash.locked=0`, `ro.boot.verifiedbootstate=orange` und `ro.boot.vbmeta.device_state=unlocked`; außerdem setzt das untersuchte Boot-Image `androidboot.selinux=permissive`. Das sind positive Indizien, aber noch kein Nachweis, dass ein gepatchtes Image sicher geschrieben und wiederhergestellt werden kann.

Vor einem Magisk-Versuch müssen mindestens erfüllt sein:

1. `boot_a` und `boot_b` des tatsächlich laufenden Geräts sichern und hashen;
2. Hash/Build des aktiven Boot-Images gegen die vorliegende LF2-Firmware abgleichen;
3. Fastboot oder ein anderer Schreibweg praktisch nachweisen;
4. Rückflash des unveränderten Stock-Boot-Images ohne Datenverlust nachweisen;
5. Slotzustand und AVB/vbmeta-Verhalten dokumentieren;
6. Startfähigkeit und Bedienbarkeit des Recovery-Modus physisch bestätigen.

Das QLED-Problem betrifft vor allem fremde Display-/Vendor-/DTBO-/Systemkombinationen. Ein Magisk-Patch des **eigenen, exakt passenden** Boot-Images ersetzt diese Komponenten nicht und ist deshalb konzeptionell wesentlich risikoärmer als das Flashen von Mod T. Ohne bewiesenen Restoreweg bleibt er dennoch gesperrt.

## Empfohlene Reihenfolge

1. App-, Launcher-, Screensaver-, Key- und Automationsfunktionen ohne Root umsetzen.
2. Stock-System und alle eindeutigen Partitionen vollständig sichern.
3. Recovery/Fastboot/Restore auf der exakten Hardware verifizieren.
4. Erst danach Magisk mit dem eigenen Boot-Image evaluieren.
5. Root-Funktionen modular ergänzen; SystemUI-, Audio- und Kameraänderungen zuletzt.

