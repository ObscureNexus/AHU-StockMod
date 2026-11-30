# Native libraries and hardware access

## Result for the APK set

None of the eight examined APKs contains files under `lib/<abi>/`. No dedicated `System.loadLibrary()` call was found for the central hardware path. The actual native implementation therefore lives in the system/vendor image or in separate services.

## Directly visible hardware boundaries

| Path | Use |
|---|---|
| `/dev/ttyV0` | CAN, 38400 baud via `android.hardware.SerialManager` |
| `/dev/ttyV1` | TPMS with certain customer modules |
| `127.0.0.1:8885` | alternative CAN/AVM service; length-prefixed JSON |
| `/dev/ttyV2` | `CarService` opens the port at 38400 baud |
| `/dev/mtc-car` | native main transport for `CarService.getParameters()` and `setParameters()` via `ioctl` |
| `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-*` | further HCT kernel drivers for AV, DAB, CVBS and 360° cameras; set to `0666` by init |
| `CarManager` | binder client for the framework service `carservice` |
| `MfiManager` | MFi/CarPlay-related external framework path |

The socket client registers with `con_init` and `para=CanBusData,CanBusAvm`. The server behind port 8885 is not part of the APKs.

## Framework JNI from the firmware

The server classes are in `system/framework/services.jar`. `com.android.server.microntek.CarService` and `MfiService` are registered natively in `system/lib64/libandroid_servers.so`. Among other things, `register_android_server_microntek_CarService` is visible in the library; there is also a dependency on `android.hardware.mtc.mfi@1.0.so`.

This narrows down the previously missing main path:

```text
App/SystemUI -> android.microntek.CarManager -> binder "carservice"
             -> com.android.server.microntek.CarService (system_server)
             -> libandroid_servers.so / vendor HAL -> MCU, audio and serial devices
```

`CarService` provides exactly two native parameter methods:

| Java/JNI method | Signature | native flow |
|---|---|---|
| `native_setParameters` | `(String) -> int` | opens `/dev/mtc-car`, calls `ioctl(fd, strlen(parameter), parameter)` and returns the return value |
| `native_getParameters` | `(String) -> String` | copies the parameter into a global 3072-byte buffer and calls `ioctl(fd, strlen(parameter) | 0x10000, buffer)`; the buffer is returned as the answer string |

Both methods open the device with `O_RDWR` and close it after every call. The JNI table is located directly in `libandroid_servers.so`; this is therefore not an assumed but a binary-evidenced path.

`/dev/ttyV2` @ 38400 is an additional Java/SerialManager path. It must not be equated with the parameter transport over `/dev/mtc-car`.

The Java part has no visible UID or permission check in the binder methods. The firmware boots with `androidboot.selinux=permissive`; policy denials are therefore logged but not enforced. Details are in `HCT_SECURITY_POLICY.md`.

## Next safeguard

Next, the kernel driver behind `/dev/mtc-car`, its ioctl handler and the dependent vendor HALs are relevant. The generic ioctl encoding is evidenced; semantics and reply format of the individual parameters remain partly open.
