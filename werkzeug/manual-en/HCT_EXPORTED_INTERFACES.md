# Exported and dynamic HCT interfaces

This list separates manifest-exported components from broadcasts registered only at runtime. `exported=true` without a permission does not mean that every operation works in practice; system UID, SELinux and internal checks can additionally limit it.

## HCTManagerService (`android.microntek.service`, UID `android.uid.system`)

| Type | Component / action | Permission | Assessment |
|---|---|---|---|
| Service | `ManageService` / `com.microntek.service.start` | none | exported; `onBind()` returns null |
| Service | `MicrontekServer` / `com.microntek.carserver` | none | exported; `onBind()` returns null, core logic via start + receiver/CarManager |
| Service | `MicrontekTimeUpdateServer` / `com.microntek.timeupdateserver` | none | exported |
| Receiver | `MicrontekReceiver` / `BOOT_COMPLETED` | none | exported |

Important dynamically registered actions without a sender permission visible in the code:

| Action | Inputs / effect |
|---|---|
| `com.microntek.irkeyDown` | `keyCode` → OEM key path |
| `com.microntek.irkeyUp` | key-release path |
| `com.microntek.VOLUME_SET` | `type=add/sub` or percent extra `volume` |
| `com.microntek.setVolume` | OEM volume dialog |
| `com.microntek.BLIGHT_SET` | `level` 0…255 |
| `com.microntek.screensaver` | screensaver/clock-related path |
| `com.microntek.sync` | CAN/synchronization data |

Important outgoing actions include `com.microntek.VOLUME_CHANGED`, `com.microntek.recent` and `com.android.intent.action.SHOW_BRIGHTNESS_DIALOG`.

## HCTCanBus (`android.microntek.canbus`, UID `android.uid.system`)

All of the following manifest components are exported without a component permission:

| Type | Component | Action |
|---|---|---|
| Activity | `Canbus20Activity` | `com.microntek.Canbus20Activity` |
| Activity | `log.CanBusLogActivity` | launcher/main |
| Activity | `air.AirControlActivity` | launcher/main |
| Service | `CanBusServer` | `com.microntek.canbusserver` |
| Service | `AirServer` | `com.microntek.AirServer` |
| Service | `DoorServer` | `com.microntek.DoorServer` |
| Service | `RadarServer` | `com.microntek.RadarServer` |
| Service | `Ajxserver` | `com.microntek.ajxService` |
| Service | `ParkServer` | `com.microntek.ParkServer` |
| Service | `WarningServer` | `com.microntek.WarningServer` |
| Service | `update.UpdateService` | `com.microntek.canbus.UpdateService` |
| Service | `BsdServer` | `com.microntek.canbus.BsdServer` |
| Receiver | `CanBusReceiver` | boot, launcher started, user initialize, pre-boot |

Internal hardware boundaries: `/dev/ttyV0` @ 38400, TPMS `/dev/ttyV1`, alternatively TCP `127.0.0.1:8885`. The TCP service itself does not belong to the APK.

## WheelStudy, Control and Factory

| APK | Exported component | Protection |
|---|---|---|
| HCTWheelStudy | `com.hct.wheelstudy.MainActivity` (launcher) | none |
| HCTControlInfo | `com.microntek.controlinfo.MainActivity` (launcher) | none |
| HCTControlSettings | `com.microntek.controlsettings.MainActivity` (launcher) | none |
| HCTFactorySettings | `com.hct.factory.Factory_Settings` | `android.permission.HCT_FACTORY` |

For the first three, `exported` is not set explicitly, but follows from the intent filter of the manifest launcher activity.

## HCTSettingsMsm13

The package is a complete, OEM-extended AOSP Settings fork under `android.uid.system`. The many standard Android settings intents (Wi-Fi, display, apps, security etc.) remain exported as expected. HCT-specific exported surfaces are:

| Type | Component / action | Protection |
|---|---|---|
| Activities | `GpsAppChoose`, `MusicAppChoose`, `WindowsAppChoose`, `VideoAppChoose`, `VoiceAppChoose`, `BootRunAppChoose` | none |
| Activity | `GpsMonitor` / `com.android.settings.GPS_MONITIOR` | none |
| Activity | `DialogSettings` | none |
| Activity | `UpdateAndRebootActivity` | no component permission |
| Activity | `AmpSetup` | none |
| Activity | `WheelKeysStudy` | none |
| Activity | `VolGainActivity` | none |
| Activity | `CarSettingsDashboardActivity` | none |
| Service | `com.android.settings.hct.McuUpdate` / `android.microntek.update.mcu` | no component permission |
| Receiver | `com.android.settings.hct.NaviAppListen` | none; package add/remove |

`UpdateAndRebootActivity` and especially `McuUpdate` are security-critical surfaces. Their export is directly evidenced; a harmless test was deliberately not suggested because firmware/reboot side effects are possible.

## HCTSystemUIMsm13

The package is an OEM-extended AOSP SystemUI fork under `android.uid.systemui`. Manifest-exported standard surfaces include USB dialogs (mostly `MANAGE_USB`), wallpaper/dream services, tuner/demo, MediaProjection, PeopleProvider as well as MediaOutput and KeyboardShortcut receivers.

HCT-relevant dynamic actions:

| Action | Effect / status |
|---|---|
| `com.microntek.VOLUME_CHANGED` | updates the OEM volume display |
| `com.microntek.splitscreen` | opens Recents after checks and sends the action again; loop risk |
| `com.hct.split.screen` | receiver in `Launcher3QuickStep.apk`; calls the normal split selection in the active `RecentsActivity` |
| `com.canbus.degrees360` | visibility of the 360° button |

## Evidenced as a binder API after firmware extraction

The three manager services do not return a usable binder in their APK `onBind()` paths. The firmware analysis, however, proves the separate framework service `carservice`: `android.microntek.CarManager` and `ICarService` are in `framework.jar`, the server implementation `com.android.server.microntek.CarService` is in `services.jar`. The transaction numbers are documented in `HCT_BINDER_METHODS.md`.

## Missing coverage

`HCTBackView.apk` and `HCTBlueToothManager.apk` are missing. Their manifest components, broadcasts and any binder/hardware paths are therefore not included in this list.
