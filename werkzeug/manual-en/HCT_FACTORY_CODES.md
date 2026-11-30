# HCT codes in the password dialog (Settings → Auto → Factory Settings)

Source: `com.android.settings.hct.DialogSettings` in `HCTSettingsMsm13.apk` (smali read, as of 2026-11-23).
**Derived from the code only, not tested on the device.** The mapping code → effect is heuristic (commands after the comparison); individual entries may differ. Case sensitivity: `adbon`/`adboff` are compared with `equalsIgnoreCase`.

Confirmed by the user: factory code **126**; **adbon** (ADB + developer menu), then **adbwf** (Wi-Fi ADB), then reboot.

## ADB / development
| Code | Effect |
|---|---|
| `adbon` | `SettingsApplication.showDev=true`, sets `sys.usb.configfs`, `sys.usb.config` → `mtp,adb` (not persistent, enter again after a reboot) |
| `adbdev` | only `showDev=true` (developer menu visible) |
| `adbwf` | `sys.hct.wifi=adb` (Wi-Fi ADB via init trigger) |
| `adboff` | `showDev=false`, `sys.rkadb.root=0` |
| `qcomlog` | calls `/system/bin/opensu.sh`, writes `force_usb_mode` (Qualcomm log / USB mode) |
| `logcat`, `logcls`, `kmsg`, `radio`, `logapn`, `logcan` | write/clear logs; `logcan` opens the CanBus log |
| `hcttouch`, `hcttouch2` | touch info (`sta_touch_info`), pointer position (`pointer_location`) |

## Menus
| Code | Effect |
|---|---|
| `126` (+ `318`, `0310`, `7104`) | factory menu (password levels) |
| `hct`, `m123456` | open `com.hct.factory.Factory_Settings` |
| `HZC39`, `CSTBOX6` | lead to `com.hct.factory` (hint to further codes `7860`, `3368`) |
| `0109`, `AOM0712` | toggle `HZC_MENU2` / `HZC_MENU3` |
| `file1111`, `XLY` | opens the file manager `com.microntek.FileBrowser` |
| `carlogo`, `carlogo1`, `carlogo2`, `top` | car logo selection/check |
| `v5555` | video while driving (`DrivingVideoEN`) |
| `sinotech` | Wi-Fi off (`customer_FT_wifi_Disable`) |

**Note – video while driving:** the HCT options contain a setting "Don't allow video while driving". While it is switched on, hardware-decoded video is not shown normally. Switch it off to play video without restriction (confirmed on the device by the user; the menu path was not recorded). The code `v5555` (`DrivingVideoEN`) is probably related; that link is from the code only and untested.

## MCU / hardware - CAUTION (MCU access is excluded in this project)
| Code | Effect |
|---|---|
| `keject`, `kpower`, `hctrotate` | MCU keys `ctl_key=eject/power/7` |
| `swkey`, `dmcutch` | write the steering-wheel key / touch configuration (`cfg_swkey`, `cfg_touch`) |
| `jreset` | `rpt_jc_operation_cmd=2,1,0` to the MCU |
| `hctreboot` | reboot via broadcast `com.microntek.hctreboot` |
| `hctbtup`, `orgbtup` | **Bluetooth firmware update** (`com.microntek.bt.update`, `…ortbt.update`) |
| `canupdate` | CAN update (not investigated) |

## Change in the mod OTA
`SettingsActivity.doUpdateTilesList` is patched: the developer options tile is always enabled (instead of depending on `showDev`). The Android developer options themselves (`development_settings_enabled`, `adb_enabled`) stay in `/data` and are not set by the patch.
