# Quick Settings und Fahrzeug-Statusleiste: Vergleich der Stocks (2026-11-29)

Methode: Offline. `HCTSystemUIMsm13.apk` (Android 12: `…Msm12`) aus `system_ext` der Pakete gelesen (Dex-Strings, `aapt2 dump resources`), Properties aus `vendor`/`system`. **Kein Gerätetest.** Auswertung der Pakete XTRONS V2/V1, Dasaita V1/V2.1, M.I.C. Android 13 (V1, V1 ohne CarPlay, V2, V2.1) und M.I.C. Android 12.

## Quick-Settings-Kacheln
HCT-eigene Kacheln (Klassen in `com.android.systemui.qs.tiles`): `VolTitle` (`vol`), `AmpTitle` (`amp`, Verstärker/EQ), `SpeedTitle` (`speed`), `HctBtTitle` (`bt`), `FcamTitle` (`fcam`), `BrightnessTile` (`brightness`, eigener Helligkeitsdialog `quick_settings_hct_brightness_dialog`), `RestartTitle` (`restart`, nur Android 13). `NaviTitle` (`navi`) und `HvacTitle` (`hvac`) gibt es nur in Android 12.

| | Android 13 (alle sechs Familien) | Android 12 (M.I.C.) |
|---|---|---|
| `quick_settings_tiles_default` | `internet,bt,vol,brightness,amp,speed` | `wifi,bt,vol,brightness,amp,speed` |
| `quick_settings_tiles_stock` (alle wählbaren) | `internet,bt,airplane,screenrecord,hotspot,vol,brightness,amp,speed,restart` | viele AOSP-Kacheln plus `…,vol,brightness,amp,speed,navi,fcam,hvac` |
| Varianten `…_default_hzc25`, `…_default_zyc` | vorhanden | nicht vorhanden |

## Statusleiste und Navigationsleiste
- Layout `status_bar_hzc25` (A13) bzw. `status_bar_bmw`, `_htt`, `_hzc13`, `_hzc39`, `_hzc40`, `_xly` (A12): Varianten nach Kundencode. Die Kundencodes der Pakete (`LF2`, `zst27`, `SYCH1`) entsprechen keiner Variante; vermutlich gilt überall das Standardlayout (**Schluss aus den Namen, nicht getestet**).
- `config_navBarLayout` ist in allen Paketen gleich: `left[.5W],back[1WC];home;recent[1WC],right[.5W]`.
- Properties im SystemUI: `persist.product.shownavbar` (in allen Paketen `false`), `persist.product.navbar.bottom`, `persist.product.showdockbar.bottom`, `persist.product.small.window`, `ro.product.rotate` (`false`), `ro.product.barbacklight` (`null`), `ro.product.lock.screen`, `ro.product.allowreboot` (nur Dasaita `true`).
- `persist.product.small.window=true` setzt **nur XTRONS** (Vendor); Dasaita und M.I.C. setzen es nicht.
- Gemeinsam in allen Paketen: `ro.product.project=CAR`, `ro.product.model9=H660000`, Dichte 240.

## Dockbar (Fahrzeugleiste)
`com.hct.cardockbar.DockBarService` wird vom SystemUI gestartet (`startCarDockBarService`, Property `persist.product.showdockbar.bottom`). Er ist in XTRONS V1/V2 und Dasaita enthalten, **in M.I.C. Android 13 und Android 12 nicht**. Dort fehlt auch `hct_desktop_mode`.

## MCU-/CarManager-Schlüssel im SystemUI
Gleich in XTRONS und Dasaita (SystemUI-Strings insgesamt identisch, 1286 relevante Strings): `cfg_backlight`, `cfg_cansub_0`, `cfg_org`, `cfg_carbox_hdmi`, `cfg_dvd`, `ctl_key=13/295/332`, `sta_function=14/15/16`, `sta_mcu_o`. M.I.C. Android 13 unterscheidet sich nur um die Dockbar und `hct_desktop_mode`.

## Folgen
- Dieselben Kachel-IDs und Standardlisten gelten für alle Android-13-Pakete; Eingriffe in die Kachelliste (z. B. `restart` entfernen) lassen sich per RRO auf `quick_settings_tiles_default` formulieren, müssen aber pro SystemUI-APK geprüft werden.
- Wer die Dockbar nutzen will, hat sie nur bei XTRONS und Dasaita; M.I.C. Android 13 hat nur die Navigationsleiste.
