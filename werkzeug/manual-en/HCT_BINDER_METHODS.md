# Binder and framework analysis

As of 2026-11-16, supplemented from `framework.jar` and `services.jar` of the firmware `lf2-15_SC138_V2_13_(20260717)-ota`.

## Proprietary CarService

`android.microntek.CarManager` connects to the binder service `carservice`. Interface descriptor: `android.microntek.ICarService`. The server runs as `com.android.server.microntek.CarService` in the system framework. The APK services with `onBind() == null` are additional orchestration services; the actual binder sits in the system server.

| Transaction | Method |
|---:|---|
| 1–7 | `putBoolean/Byte/Int/String/ByteArray/IntArray/StringArrayState` |
| 8–14 | corresponding `get*State` methods |
| 15 / 16 | register / remove callback |
| 17 | `setParameters(String)` |
| 18 | `getParameters(String)` |
| 19 | `putDataChanage(String, String)` |
| 20 | `dispatchMessage(String, Bundle)` |
| 21 / 22 | `setEqIdx(int)` / `getEqIdx()` |
| 23 / 24 | `setLud(boolean)` / `getLud()` |
| 25 / 26 | `setVideoOverSpeed(boolean)` / `getVideoEnable()` |

Additional proprietary transactions are `4735828` (CarBox audio and session ID) and `4735829` (CarBox mouse event).

## Permission finding

No explicit permission or UID check is visible in `setParameters()`, `getParameters()`, the state methods and `onTransact()`. For lack of its own service context, `carservice` falls back to `default_android_service`; the firmware, however, boots with SELinux permissive. Shell access is therefore realistic, but has to be confirmed in practice. `setParameters()` only validates that an `=` is present. `av_*` is additionally passed to `AudioManager`; afterwards the string is handed on to JNI.

## Exported HCTCanBus binder

`HCTCanBus.apk` exports `android.microntek.canbus.CanBusServer` with the action `com.microntek.canbusserver`, without a component permission. Descriptor: `android.microntek.canbus.aidl.CanBusServiceInf`.

| Transaction | Method/group |
|---:|---|
| 1 | `sendAirKeyDown` - writing |
| 2 / 3 | register/remove callback |
| 4 | actively send a climate query to CAN - writing |
| 5–32 | read climate and seat heating states |
| 33 | set the climate overlay state |
| 34 / 35 | read the overlay state and climate configuration |
| 36 | send raw CAN bytes - **do not test** |
| 37 | set CAN/CarManager parameters - **do not test** |
| 38 | `getCanParameters(String)` |
| 39 | `getCanbusType()` |
| 40 | `getCanbusConfig()` |

No UID/permission check is visible in the binder stub either. Unlike `carservice`, this is not a globally registered ServiceManager service but a bound Android service. For low-risk use, a small diagnostic app with an embedded AIDL definition therefore makes sense.

## ActivityTaskManager extension

| Transaction | Method |
|---:|---|
| 94 | `switchDualScreen()` |
| 95 | `hasSecondScreenActivityTask()` |

This is **not split screen on one display**. The implementation looks for a second presentation display through `MediaRouter` and moves a root task between display 0 and the second display with `moveRootTaskToDisplay()`. In doing so it sends `com.microntek.difference.display` with `state=true|false`.

Prerequisites include a selected MediaRouter output, `Settings.System.dualswitch != 0` and a suitable foreground app. The double mode/home key calls this dual-display method.

## Native boundary

`CarService` declares `native_setParameters(String)` and `native_getParameters(String)`. The registration is evidenced as `register_android_server_microntek_CarService` in the native system code. Both methods use `ioctl` on `/dev/mtc-car`. In addition, CarService opens `/dev/ttyV2` at 38400 baud for asynchronous MCU events.

The transaction numbers are now evidenced. Raw `service call` write commands should nevertheless only be used after a read-only access attempt; transaction 17 can change arbitrary MCU parameters.
