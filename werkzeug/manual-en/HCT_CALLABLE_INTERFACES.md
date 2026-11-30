# Directly callable HCT interfaces

Static analysis, as of 2026-11-14. **Evidenced** means: receiver and processing exist in the APK code. **Runtime open** means: the effect on the IQP94M245P has not yet been confirmed in practice. Dangerous update, reset and freely passed-through parameter paths are not recommended as tests.

## Low-risk candidates

| Action | Extras | Internal path / expected effect | Status |
|---|---|---|---|
| `com.microntek.irkeyDown` | `keyCode` (int) | OEM key dispatcher; see the keycode table | evidenced; 332 confirmed on the device |
| `com.microntek.irkeyUp` | `keyCode` (int) | release of an OEM key | evidenced, runtime open |
| `com.microntek.setVolume` | none | reads the current OEM value and shows/closes the volume dialog | evidenced, runtime open |
| `com.microntek.VOLUME_SET` | `type=add|sub` or `volume` (int, percent) | volume without the physical ±1 path | evidenced; ±3 observed |
| `com.microntek.BLIGHT_SET` | `level` (int) | direct HCT brightness, limited internally to 0…255 | evidenced, runtime open; medium risk |
| `com.microntek.app` | `app=music|movie|radio|dvd|navi`; radio optionally `extra` (int frequency) | starts an OEM source/navigation app | evidenced, runtime open |
| `com.microntek.playmusic` | none | starts music if not active | evidenced, runtime open |
| `com.microntek.radio.power` | none | starts radio if not active | evidenced, runtime open |
| `com.microntek.ipod.play` | none | starts the matching iPod app, depending on equipment | evidenced, runtime open |
| `com.microntek.widget.btplay` | none | BT music branch exists; the concrete effect is not visible in the decompiled branch | partly evidenced |
| `com.hct.split.screen` | none | presses the split button in the active Recents view; the first task is selected | evidenced in `Launcher3QuickStep.apk`; only with the overview open |

Example commands:

```sh
am broadcast -a com.microntek.setVolume
am broadcast -a com.microntek.app --es app music
am broadcast -a com.microntek.app --es app radio
am broadcast -a com.microntek.irkeyDown --ei keyCode 273
am broadcast -a com.microntek.irkeyDown --ei keyCode 281
```

## Triggering split screen deliberately

The reliable OEM sequence consists of two separate steps:

```sh
# 1. Open Recent Apps and wait until a task is focused
am broadcast -a com.microntek.irkeyDown --ei keyCode 365

# 2. Trigger the split action in the opened overview
am broadcast -a com.hct.split.screen
```

Then the second app has to be chosen in the overview. The second command alone has no receiver outside the `RecentsActivity`. Whether keycode 365 opens the desired Recents path on the device should first be checked on its own; alternatively open Recents with the visible SystemUI key.

## Querying states

`com.microntek.request.event` expects `type` as a string. The code checks substrings, so several terms can be requested together. Replies arrive as `com.microntek.report.event` with `type` and `value`.

| requested type | reply type | data type |
|---|---|---|
| `handbrake` | `handbrake` | boolean |
| `headlight` | `headlight` | boolean |
| `backview` | `backview` | boolean |
| `power` | `power` | boolean |
| `volume` | volume status | int |
| `reardiaplay` (typo in the code) | no normal status reply; calls the dual-screen switch | side effect, do not test |

Safe passive test setup:

```sh
am broadcast -a com.microntek.request.event --es type handbrake
am broadcast -a com.microntek.request.event --es type headlight
am broadcast -a com.microntek.request.event --es type backview
am broadcast -a com.microntek.request.event --es type power
am broadcast -a com.microntek.request.event --es type volume
```

The reply has to be captured with a broadcast monitor or logcat; `am broadcast` does not show the asynchronous reply automatically. Runtime and export behavior are still open.

Additional spontaneous reports from `CarManager` include `key`, `ajx`, `screen_onoff` and `car_info`. `com.microntek.biglight.state` leads to reading `sta_ill=` and to the broadcast `com.microntek.carlight` with the string extra `state`.

## Package control

| Action | Extras | Effect | Risk |
|---|---|---|---|
| `com.microntek.startpackage` | `package`, optional `class` | explicit app start | medium |
| `com.microntek.closepackage` | `package` | OEM apps specifically, other packages are closed through the process manager | high; do not test blindly |
| `com.microntek.clear` | optional `mode` (0/1) | process cleanup, can close apps | high |
| `com.microntek.active` | none | internal activity/audio state | effect not isolated sufficiently |
| `com.microntek.beep` | none | `ctl_beep=1` | low, runtime open |
| `com.microntek.prompt` | `package`, `state=on|off` | voice prompt routing | medium |

## Document only, do not send as a test

- `com.microntek.hctreboot`
- `android.microntek.update.mcu`
- `com.microntek.canbus.UpdateService`
- `com.microntek.clear`
- freely passed-through `parameter` interfaces in integration/CarPlay paths
- `com.microntek.install.xrross.launcher` and the property paths `sys.hct.install.*` / `sys.hct.copy.*`
- `com.microntek.splitscreen` because of possible re-sending of the same intent
- `com.microntek.power`, `com.microntek.power.offdone`, `ctl_reset=0`

## Limitation

The dynamic receivers are registered without a visible sender permission. Whether aShell can reach them additionally depends on Android 13 receiver rules, target SDK, SELinux and the OEM framework. The tables are therefore not a claim that every call already works in practice.
