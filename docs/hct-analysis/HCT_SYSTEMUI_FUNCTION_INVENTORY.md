# HCTSystemUIMsm13 – Funktionsinventar (offline, aus dem Dex gelesen)

Stand: 23. November 2026. Quelle: `HCTSystemUIMsm13.apk` (`com.android.systemui`, Android 13, uid `android.uid.systemui`), gelesen mit `tools/find_dex_callers.py` / `inspect_dex_code.py`. Nichts am Gerät geprüft; Bedeutung der MCU-Codes ist aus dem Aufrufkontext erschlossen, nicht belegt.

## Zentrale Erkenntnis
Das SystemUI ist AOSP-13 plus HCT-Hooks. Fast alle Hooks laufen über **`android.microntek.CarManager`** (`getParameters` / `setParameters` mit `key=value`-Strings) und über **Broadcasts**. Tasten der Navigationsleiste werden nicht nur als Android-Keys gesendet, sondern als `ctl_key=<n>` an die MCU.

## CarManager-Schlüssel (aus Aufrufen)
| Schlüssel | Richtung | Wo | Vermutete Bedeutung |
|---|---|---|---|
| `ctl_key=295` | set | VolTitle-Kachel, CentralSurfacesImpl$22 | Lautstärke-/Audio-Aktion der MCU |
| `ctl_key=13` | set | CentralSurfacesImpl$25 (Longclick), $26 | Home-/Quellen-Taste (Kontext: Home-Button) |
| `ctl_key=332` | set | CentralSurfacesImpl$24$1 | weitere MCU-Taste (Eject-/Zusatzbutton) |
| `cfg_backlight=<n>` | set | HCTBrightnessController.setBrightness, BrightnessTile | Hintergrundbeleuchtung (zusätzlich zu `setTemporaryBrightness`) |
| `sta_function=14` / `=15` | get | initHctView | Funktionsflags: Sichtbarkeit von Buttons (Volume/Eject) |
| `sta_mcu_o=` | get | initHctView | MCU-Status (`yes`) |
| `cfg_org=` | get | initHctView, QSFactoryImpl.isOrgPanel | Layoutvariante/Original-Panel |
| `cfg_cansub_0=` | get | DisplayLayout.navigationBarPosition, NavigationBar.getBarLayoutParamsForRotation | Position/Verhalten der Navigationsleiste (!) |
| `cfg_*`/Lesen in VolTitle.<init> | get | VolTitle | Lautstärke-/Kachelzustand |

## Weitere HCT-Hooks
- **Broadcasts:** `com.microntek.setVolume`, `com.microntek.VOLUME_CHANGED`, `com.microntek.btbarstatechange`, `com.microntek.bt.report`, `com.microntek.splitscreen`, `com.hct.split.screen`, `com.microntek.systemui`, `com.microntek.recent`, `com.microntek.irkeyDown`, `com.microntek.hctreboot`, `com.microntek.request.event`, `com.microntek.difference.display`, `com.hct.cardockbar`.
- **Navigationsleiste:** `NavigationBar.getBarLayoutParamsForRotation` und `DisplayLayout.navigationBarPosition` (WM-Shell) lesen `cfg_cansub_0=`, `Settings.System rightRudderEnable`, `persist.product.bsp`, `ro.product.project` (`BOX`), `ro.product.customer.sub` (z. B. `HZC25`). Die Leiste wechselt je nach Variante die Seite; zusätzliche Buttons: Volume, Eject (`getVolumeButton`, `getEjectButton`).
- **Split-Screen/Multi-Window:** `hctSupportsMultiWindow()`, `hct_desktop_mode`, `getHctwmPloy`; Legacy-Divider und `StageCoordinator` beide im APK.
- **Kacheln:** `HctBtTitle` (Bluetooth), `VolTitle` (Lautstärke), `quick_settings_hct_brightness_dialog`.
- **Helligkeit:** eigener Controller/Dialog (`HCTBrightnessController`, `HCTBrightnessDialog`, `HCTSettingsBrightness`).
- **Schnellstart-Aktivitäten:** `com.microntek.bluetooth/.MainActivity`, `com.microntek.frontview/.MainActivity`, Radio, DVD, DVR, AV-In, Backview, OBD, Musik, Screenclock u. a.
- **Lockscreen:** `ro.product.lock.screen` → `handleLockScreen`.

## Folgen für den AOSP-14-Nachbau
1. Kein Code aus dem APK übernehmen; die Schnittstellen sind CarManager-Strings und Broadcasts. `HctCarCompatService` bedient bisher nur aufgezeichnete Lesewerte.
2. **`setParameters`/`ctl_key` sind Schreibzugriffe auf die MCU.** Der Nachbau darf sie nicht still weiterreichen; MCU bleibt laut Auftrag unangetastet. Bei Tasten ohne belegten Effekt zuerst nur loggen (Replay-Modus), nicht senden.
3. Die Leistenposition hängt an `cfg_cansub_0=` und Projektproperties; im Nachbau explizit konfigurieren (RRO), nicht dynamisch lesen.
4. Offene Fragen am Gerät: Bedeutung von `ctl_key` 13/295/332, Werte von `cfg_cansub_0`, `cfg_org`, `sta_function=14/15`, `ro.product.customer.sub`.
