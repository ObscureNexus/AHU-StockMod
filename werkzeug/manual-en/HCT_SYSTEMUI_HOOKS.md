# HCT SystemUI hooks

## OEM extensions

- OEM volume dialog and processing of `com.microntek.VOLUME_CHANGED`
- status bar/dockbar buttons for home, recents, volume, mute and light
- direct `CarManager.setParameters("ctl_key=…")` calls
- 360° button through `com.canbus.degrees360`
- app title/package tracking through `sys.ship.package`
- split-screen/small-window special logic
- screen clock and customer-specific lock screen control

## Recents

A normal Recents click calls `CommandQueue.toggleRecentApps()`. A static timestamp discards clicks less than 950 ms apart. Additional checks take small-window packages into account.

The long press:

1. checks `hctSupportsMultiWindow()`;
2. finds the current app through `sys.ship.package`;
3. checks its root task `resizeMode`;
4. excludes configured small-window/navigation packages;
5. opens Recents;
6. sends `com.hct.split.screen` after 600 ms.

`hctSupportsMultiWindow()` conspicuously uses an internal system resource named `config_dropboxmanager_persistent_logging_enabled`. This is probably an OEM reuse of an existing boolean slot and not a semantically fitting AOSP switch.

## Split-screen broadcast paths

SystemUI receives `com.microntek.splitscreen`, performs comparable checks, opens Recents and then calls `sendBroadcastAsUser(intent, …)` with the same received intent. Statically, re-delivery to the same dynamic receiver is therefore possible. Whether the Android/receiver lifecycle practically turns this into a loop has to be checked with logcat. Until then, do not actively send it.

The broadcast `com.hct.split.screen` sent after a Recents long press is now fully mapped:

1. `HCTSystemUIMsm13.apk` opens the overview and sends the broadcast after 600 ms.
2. `Launcher3QuickStep.apk` registers the receiver dynamically in `com.android.quickstep.RecentsActivity.onCreate()`.
3. The receiver calls `OverviewActionsView.onSplitScreen()`.
4. This corresponds to pressing the visible split button and leads through `TaskOverlayFactory.onSplit()` to `RecentsView.initiateSplitSelect()`.
5. The currently focused Recents task is noted as the first half; afterwards the second app has to be chosen.

The direct broadcast therefore only works as long as `RecentsActivity` exists, a task is focused, the actions callbacks are set and the OEM multiwindow switch is active. It does not start two predefined apps by itself.

The OEM multiwindow switch is the system resource `android.R.bool.config_dropboxmanager_persistent_logging_enabled`. The unusual name is evidently just a boolean slot reused by HCT.

## Dual display is not split screen

The firmware clarifies `HCTApi.switchDualScreen()` unambiguously: an HCT extension of the ActivityTaskManager looks for a second `MediaRouter` presentation display and moves the current root task there with `moveRootTaskToDisplay()`, or back to display 0.

So the double mode key 256 and - with a matching property - the double home key 310 mean **dual display**, not Android split screen. For the split view on the main display, the Recents long press and `com.hct.split.screen` remain relevant.

## Light and screen

- Light key, normal: depending on configuration `ctl_key=332`, screen clock or key 519.
- Long press: `ctl_key=13`; optional lock screen path with `ro.product.lock.screen=true`.
- Lock screen path: `PowerManager.goToSleep(..., reason 7)` plus `lockNow()`.

So backlight, screen clock and Android lock are three separate paths.

## Volume

The dockbar can send `com.microntek.setVolume` to show the OEM panel. A long press or mute uses keycode 258. `VOLUME_CHANGED` updates the panel, but is not the actual hardware write path.

## Diagnostic plan without changes

For the cause of the split-screen behavior, passive data is enough at first:

```sh
logcat -v threadtime | grep -E 'CentralSurfaces|splitscreen|split.screen|Recent|ActivityTaskManager'
dumpsys activity activities
getprop sys.ship.package
getprop persist.product.small.window
```

Compare before and after a normal and a long Recents press. Do not use `--windowingMode 3` or `com.microntek.splitscreen` injection until the repeat path is clarified. `com.hct.split.screen`, by contrast, can be tested deliberately once the overview is fully visible.
