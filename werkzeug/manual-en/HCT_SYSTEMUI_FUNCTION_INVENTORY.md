# HCTSystemUIMsm13 - function inventory (offline, read from the dex)

As of 23 November 2026. Source: `HCTSystemUIMsm13.apk` (`com.android.systemui`, Android 13, uid `android.uid.systemui`), read with `tools/find_dex_callers.py` / `inspect_dex_code.py`. Nothing checked on the device; the meaning of the MCU codes is inferred from the call context, not proven.

## Key finding
SystemUI is AOSP 13 plus HCT hooks. Almost all hooks go through **`android.microntek.CarManager`** (`getParameters` / `setParameters` with `key=value` strings) and through **broadcasts**. Navigation bar keys are not only sent as Android keys, but as `ctl_key=<n>` to the MCU.

## CarManager keys (from calls)
| Key | Direction | Where | Presumed meaning |
|---|---|---|---|
| `ctl_key=295` | set | VolTitle tile, CentralSurfacesImpl$22 | volume/audio action of the MCU |
| `ctl_key=13` | set | CentralSurfacesImpl$25 (long click), $26 | home/source key (context: home button) |
| `ctl_key=332` | set | CentralSurfacesImpl$24$1 | another MCU key (eject/extra button) |
| `cfg_backlight=<n>` | set | HCTBrightnessController.setBrightness, BrightnessTile | backlight (in addition to `setTemporaryBrightness`) |
| `sta_function=14` / `=15` | get | initHctView | function flags: visibility of buttons (volume/eject) |
| `sta_mcu_o=` | get | initHctView | MCU status (`yes`) |
| `cfg_org=` | get | initHctView, QSFactoryImpl.isOrgPanel | layout variant/original panel |
| `cfg_cansub_0=` | get | DisplayLayout.navigationBarPosition, NavigationBar.getBarLayoutParamsForRotation | position/behavior of the navigation bar (!) |
| `cfg_*`/reads in VolTitle.<init> | get | VolTitle | volume/tile state |

## Further HCT hooks
- **Broadcasts:** `com.microntek.setVolume`, `com.microntek.VOLUME_CHANGED`, `com.microntek.btbarstatechange`, `com.microntek.bt.report`, `com.microntek.splitscreen`, `com.hct.split.screen`, `com.microntek.systemui`, `com.microntek.recent`, `com.microntek.irkeyDown`, `com.microntek.hctreboot`, `com.microntek.request.event`, `com.microntek.difference.display`, `com.hct.cardockbar`.
- **Navigation bar:** `NavigationBar.getBarLayoutParamsForRotation` and `DisplayLayout.navigationBarPosition` (WM Shell) read `cfg_cansub_0=`, `Settings.System rightRudderEnable`, `persist.product.bsp`, `ro.product.project` (`BOX`), `ro.product.customer.sub` (e.g. `HZC25`). The bar switches sides depending on the variant; additional buttons: volume, eject (`getVolumeButton`, `getEjectButton`).
- **Split screen/multi-window:** `hctSupportsMultiWindow()`, `hct_desktop_mode`, `getHctwmPloy`; legacy divider and `StageCoordinator` are both in the APK.
- **Tiles:** `HctBtTitle` (Bluetooth), `VolTitle` (volume), `quick_settings_hct_brightness_dialog`.
- **Brightness:** own controller/dialog (`HCTBrightnessController`, `HCTBrightnessDialog`, `HCTSettingsBrightness`).
- **Quick-start activities:** `com.microntek.bluetooth/.MainActivity`, `com.microntek.frontview/.MainActivity`, radio, DVD, DVR, AV-In, backview, OBD, music, screen clock and others.
- **Lock screen:** `ro.product.lock.screen` → `handleLockScreen`.

## Consequences for the AOSP 14 reimplementation
1. Do not take over code from the APK; the interfaces are CarManager strings and broadcasts. `HctCarCompatService` so far only serves recorded read values.
2. **`setParameters`/`ctl_key` are write accesses to the MCU.** The reimplementation must not silently pass them on; the MCU stays untouched as instructed. For keys without a proven effect, first only log (replay mode), do not send.
3. The bar position depends on `cfg_cansub_0=` and project properties; in the reimplementation configure it explicitly (RRO), do not read it dynamically.
4. Open questions on the device: meaning of `ctl_key` 13/295/332, values of `cfg_cansub_0`, `cfg_org`, `sta_function=14/15`, `ro.product.customer.sub`.
