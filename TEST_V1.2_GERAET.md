# Gerätetest-Anleitung für die 1.2-Patches (Stand 2026-12-03)

Gilt für XTRONS IQP94M245P, Firmware LF2 SC138 V2_13 (20260717); die Statusleisten-Extras gibt es zusätzlich für XTRONS V1, Dasaita (V1/V2.1) und M.I.C. Android 13, dort nach Gerätetest der jeweiligen Marke (offline gebaut und signaturgeprüft). **Am XTRONS-Gerät getestet (als Magisk-Modul):** SystemUI-Größe, Navigationsleiste, Recents-Abstände, Statusleisten-Extras (`day_time_netspeed`); die Patches sind standardmäßig aus. Geflasht wird nur nach Ihrer ausdrücklichen Entscheidung, per USB-Stick im Recovery. Die Prüfbefehle unten sind reine Lesebefehle.

## Vorbereitung
1. Original-`update.zip` (Hersteller) bereithalten, die laufende `update.zip` als Rückweg sichern. Recovery-Zugang bei Bootloop: RST-Pinhole (`docs/hct-analysis/HCT_RECOVERY_ENTRY.md`).
2. WLAN-ADB: Factory-Code `126`, dann `adbon`, `adbwf`, Neustart; Port mit `adb mdns services` suchen, dann `adb connect <ip>:<port>`.
3. Mit `ahu-stockmod-v1.2-dev.pyz` genau **eine Gruppe** pro Build einschalten (Reihenfolge unten), Profil speichern, bauen, flashen (ohne Wipe, gleiches /data-Layout).
4. Vor dem ersten Test `adb shell getprop ro.build.display.id` notieren.

## Reihenfolge (aufsteigend nach Risiko)
### Gruppe A: Overlays (nur Ressourcen, wenig Risiko)
Einschalten: **Split-screen gate**, **SystemUI size**, **Recents spacing** (Varianten nach Wunsch).

Prüfen (Lesebefehle):
```
adb shell ls -l /product/overlay/
adb shell cmd overlay lookup android android:bool/config_hct_supportsMultiWindow          # erwartet: true
adb shell cmd overlay lookup android android:integer/config_supportsNonResizableMultiWindow # gate_nonresizable: 1
adb shell cmd overlay lookup com.android.systemui com.android.systemui:integer/quick_settings_num_columns   # qs_large: 3
adb shell cmd overlay lookup com.android.systemui com.android.systemui:dimen/qs_tile_height               # qs_large: 96.0dip
adb shell cmd overlay lookup com.android.systemui com.android.systemui:dimen/status_bar_clock_size        # clock: 22.0sp
adb shell cmd overlay lookup com.android.launcher3q com.android.launcher3q:dimen/overview_task_margin     # roomy: 16.0dip
```
Sichtprüfung: Quick Settings (Spalten, Kachelgröße), Statusleisten-Uhr, Recents (Abstände, Aktionsleiste, „Alle schließen“).
Falls ein `lookup` den Originalwert liefert: Overlay wurde nicht angewendet (Signatur/Berechtigung) – `adb logcat -d | grep -iE "overlay|idmap"` sichern.

### Gruppe B: Split-Screen funktional
Mit Gruppe A (Split-Gate an). Prüfen:
1. Recents-Taste lang drücken: öffnet sich die Übersicht?
2. In Recents: erscheint die Split-Schaltfläche; startet die Auswahl des zweiten Fensters?
3. Zwei resizable Apps testen (z. B. Dateimanager + Einstellungen), danach eine nicht skalierbare App (nur mit Variante `gate_nonresizable`).
4. **Schleifenrisiko beobachten:** `adb logcat -v threadtime | grep -E "splitscreen|split.screen|ActivityTaskManager"` – wiederholt sich `com.microntek.splitscreen` ohne Eingabe, sofort abbrechen und den Log sichern.
5. Beachten: `persist.product.small.window=true` ist gesetzt (nur XTRONS); ungeklärt, wie das mit Split zusammenspielt.

### Gruppe C: SystemUI-Codepatch (höchstes Risiko)
Nur nach Gruppe A/B. Einschalten: **Status-bar extras**, Variante `day_time` zuerst, danach `netspeed` bzw. die Kombinationen. Dieser Patch ersetzt das HCT-SystemUI-APK.
Prüfen:
```
adb shell pm path com.android.systemui
adb shell dumpsys package com.android.systemui | grep -E "versionName|codePath|signatures|Signatures"
adb logcat -d | grep -iE "FATAL|AndroidRuntime|systemui" | head -40
```
Sichtprüfung: Uhr zeigt Wochentag (und Datum bei `date_time`); bei `netspeed` erscheint rechts neben der Uhr „↓…K ↑…K“ und ändert sich bei Netzverkehr (z. B. Download starten); die Anzeige darf Statusleiste und Symbole nicht überlagern, SystemUI stürzt nicht. Bei Problemen mit der Breite zuerst `day_time` ohne `netspeed` testen.
Bei Absturzschleife der SystemUI/Bootloop: Recovery, Original- oder letzte funktionierende `update.zip` flashen.

## Rückmeldung (bitte pro Patch)
Funktioniert / Originalwert / Absturz; Ausgabe des jeweiligen `lookup`; bei Fehlern das `adb logcat -d`-Ausschnitt (Overlay, SystemUI, ActivityTaskManager).

## Im Emulator bereits geprüft (AVD `hct_a13`, Android 13, 1280x720, 240 dpi)
Statische Overlays aus `/product/overlay` werden angewendet (Framework-Overlay: `config_supportsNonResizableMultiWindow` 0 → 1; SystemUI-Overlay: Kachelhöhe und Textgröße). Nicht im Emulator prüfbar: die HCT-Teile (`config_hct_supportsMultiWindow`, HCT-SystemUI, Launcher3QuickStep), die Signaturprüfung und der Uhr-Patch.
