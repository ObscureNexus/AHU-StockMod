# Patchflächen: Launcher3QuickStep, Quick Settings, Statusleiste (Prüfung 2026-11-29)

Offline, XTRONS LF2 V2 (20260717) aus `Launcher3QuickStep.apk` (`com.android.launcher3q`) und `HCTSystemUIMsm13.apk`. Nichts am Gerät geprüft; RRO-Eignung ist aus den Ressourcennamen geschlossen (Muster: vorhandener Overlay `L3OverviewScale`).

## 1. Launcher3QuickStep
- **Nicht der Home-Launcher.** Das Manifest enthält `QuickstepLauncher`, `device_profiles.xml` und Einstellungen, aber keine `HOME`-Kategorie, nur `SECONDARY_HOME` und `LAUNCHER_APP`. Das Paket dient als Recents-Anbieter (`TouchInteractionService`, `RecentsActivity`). Home ist `LF2Launcher3` bzw. Vulcan.
- Folge: **Raster, Icongröße, Dock, Doppeltippen-Sperre, Dockgröße** wirken auf einen Workspace, der nicht benutzt wird. Dafür ist der Home-Launcher zuständig (Vulcan hat eigene Einstellungen).
- **Per RRO machbar (Dimens):** `overview_max_scale` (schon in Verwendung), `overview_grid_row_spacing`, `overview_grid_side_margin`, `overview_task_margin`, `overview_page_spacing`, `overview_actions_height`, `overview_actions_top_margin`, `close_all_icon_size`.
- **Code nötig:** feste Position von „Alle schließen“ (Layout/Smali; Teil existiert über `grid_clearall`), Blur in Recents (`supportsBlur`, `mMaxBlurRadius` im Code), App-Paare (in AOSP 13 nicht vorhanden, keine „AppPair“-Strings).
- **Split-Schaltfläche pro Task:** vorhanden, aber vom Gate `config_hct_supportsMultiWindow` abhängig (siehe `SPLITSCREEN_VERGLEICH_STOCKS.md`, Overlay in 1.2-dev).

## 2. Quick Settings
- Das SystemUI ist AOSP 13 mit HCT-Kacheln. `QSFactoryImpl` kennt neben den HCT-Kacheln (`vol`, `amp`, `speed`, `brightness`, `restart`, `fcam`, `bt`) zahlreiche Standard-Kacheln: `airplane`, `alarm`, `battery`, `cameratoggle`, `cast`, `cell`, `color_correction`, `controls`, `dark`, `dnd`, `flashlight`, `hotspot`, `internet`, `inversion`, `location`, `mictoggle`, `nfc`, `night`, `onehanded`, `qr_code_scanner`, `reduce_brightness`, `rotation`, `saver`, `wallet`, `wifi`, `work`.
- **Per RRO (Ressourcen) machbar:** Kachelliste (`quick_settings_tiles_default`: `internet,bt,vol,brightness,amp,speed`), Spaltenzahl (`quick_settings_num_columns` = 4), Zeilen (`quick_settings_max_rows` = 3), Kachelhöhe (`qs_tile_height` = 67 dp, ab sw600 80 dp), Textgröße (`qs_tile_text_size`), Abstände (`qs_tile_margin_*`, `qs_panel_padding*`), Helligkeitsbereich (`qs_brightness_margin_*`, `brightness_mirror_height`).
- **Ohne ROM-Änderung:** `qs_show_brightness` (Secure-Setting des SystemUI) steuert den Helligkeitsregler im Panel; HCT hat zusätzlich eine eigene Helligkeitskachel mit Dialog.
- **Code nötig:** Kacheln „Bildschirm aus“, „Split-Screen“, „Stummschalten“ und „USB-Modus“ (keine Klassen/Spezifikationen vorhanden), Auto-Helligkeit am Regler.
- Voraussetzung für RRO auf `com.android.systemui`: Signatur wie beim Launcher-Overlay (Plattformschlüssel); nicht getestet.

## 3. Statusleiste
- Layouts `status_bar` und `status_bar_hzc25` enthalten `Clock`, Systemicons, Benachrichtigungsbereich und die HCT-Tasten (`KeyButtonView`).
- **Per RRO machbar:** Uhrgröße `status_bar_clock_size` (14 sp; HCT setzt 22 sp nur bei 1920x1080), `status_bar_height`, `status_bar_icon_size`, `status_bar_clock_*_padding`, Symbole ausblenden über `config_collapsed_statusbar_icon_blocklist`.
- **Vorhanden ohne Patch:** Batterieprozent (`status_bar_show_battery_percent`, `battery_percentage_view`), Sekundenanzeige (`clock_seconds`), `icon_blacklist` (Secure-Setting).
- **Code nötig:** Datum neben der Uhr, Netzwerkverkehr (keine Strings im SystemUI), WLAN-Standard in der Statusleiste (`wifi_standard` nur in Settings-Strings), Tag-/Nachtfarben.

## Einordnung
Für Version 1.2 kommen Overlays in Frage: Recents-Abstände, QS-Spalten/-Zeilen/-Kachelgröße/-Liste, Uhrgröße. Alles Weitere sind SystemUI-/Launcher-Codepatches mit eigenem Testaufwand.

## Nachtrag 2026-11-29: Signaturen und Statusleiste
- `framework-res.apk` und `HCTSystemUIMsm13.apk` sind mit dem **Plattformschlüssel** (`host-tools/keys/platform/platform.*`, SHA-256 `c8a2e9bc…`) signiert; `Launcher3QuickStep.apk` mit dem **Testschlüssel** (`a40da80a…`). Patches am SystemUI müssen mit dem Plattformschlüssel signiert werden.
- **Datum in der Statusleiste** ist ein kleiner Codepatch: `Clock.getSmallTime()` wählt Muster-Skelette (`Hm`, `Hms`, `hm a`, `hms a`); sie werden um `E` bzw. `MMMEd` erweitert. Umgesetzt als Builder-Patch `statusbar_clock_date` (1.2-dev).
- **Netzwerkverkehr** (Update): umgesetzt als Variante `netspeed` des Patches `statusbar_extras`. Statt das Layout-XML neu zu bauen, fügt eine neue Klasse (`com.hct.mod.NetSpeed`) die Anzeige zur Laufzeit rechts neben der Statusleisten-Uhr ein (Zähler über `TrafficStats`, 1-Sekunden-Takt, Texte „↓123K ↑4.0K“). Das vermeidet einen Umbau von `resources.arsc` und der binären Layouts. Im Emulator mit einer Testaktivität bestätigt (Einfügen, Aktualisierung, andere Uhren bleiben unverändert); im echten HCT-SystemUI ungetestet.
