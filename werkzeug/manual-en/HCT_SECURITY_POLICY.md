# Boot and SELinux analysis

Source: extracted images of the firmware `lf2-15_SC138_V2_13_(20260717)-ota`.

## Boot configuration

The kernel command line in `boot.img` contains:

```text
androidboot.selinux=permissive buildvariant=userdebug
```

`system_ext/etc/build.prop` also states `ro.system_ext.build.type=userdebug`. SELinux denials are thus logged but not enforced. For diagnostic access this is considerably more open than a normal `user`/`enforcing` firmware.

## `carservice`

`carservice` is not entered in the platform, system_ext or vendor `service_contexts`. It therefore falls back to `default_android_service`. The compiled policy normally does not allow the shell to use this service; because of `androidboot.selinux=permissive`, access should nevertheless go through and only produce an AVC denial.

A low-risk first runtime test is a pure parameter query:

```sh
service check carservice
service call carservice 18 s16 'sta_mcu_version='
```

Transaction 18 is `ICarService.getParameters(String)`. The answer usually appears in the parcel output as a UTF-16/hex representation. If aShell uses a different SELinux context or restricted Android shell rights, the result still has to be verified in practice.

Do not use writing transactions or arbitrarily guessed `setParameters` values. Transaction 17 is the writing counterpart.

## Serial devices

There are no special entries for `/dev/ttyV0`, `/dev/ttyV1` and `/dev/ttyV2` in the examined `file_contexts`. They presumably fall back to the generic type `device`. The vendor policy explicitly allows `system_server` `read`, `write`, `open`, `getattr` and `ioctl` on this type.

This matches the static Java findings:

- `/dev/ttyV0`: CAN path
- `/dev/ttyV1`: TPMS in certain configurations
- `/dev/ttyV2`: `CarService`, 38400 baud

Direct shell access to these ports is not needed for diagnostics and should be avoided because of possible contention with the running services.

## `/dev/mtc-car`

The native firmware analysis shows that `CarService.getParameters()` and `setParameters()` do not run over `/dev/ttyV2` but over `/dev/mtc-car`. The JNI implementation opens this device with `O_RDWR` each time and uses `ioctl`.

There is also no dedicated entry for `/dev/mtc-car` in the extracted `file_contexts`; access from `system_server` is made possible by the broad permission on the generic device type. In addition, `vendor/etc/init/hw/init.hct.rc` sets the node at boot to owner `system:system` and mode `0666`.

Direct shell `ioctl` experiments are unnecessary despite these open permissions and riskier than the existing binder read path through `carservice`.

## Conspicuously open HCT device permissions

`init.hct.rc` sets the following modes:

| Devices | Mode |
|---|---|
| `/dev/mtc-car`, `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-0..3` | `0666`, then owner `system:system` |
| `/dev/ttyS1..4`, `/dev/ttyHS2..3` | `0777` |
| `/dev/ttyV0..7`, `/dev/goc_serial` | `0777`; `ttyV*` then owner `system:system` |
| `/proc/gt9xx_config` | `0777` |

Together with permissive SELinux, these hardware boundaries are much more open than on a normal Android production device. This is useful for explaining existing OEM functions, but no reason to drive the devices directly: wrong serial data or ioctls can influence MCU, audio, camera or CAN states.

## Property-controlled OEM services

The same init file defines several disabled services that are started through properties, partly as a root process with `u:r:shell:s0`:

- `service.hctcopy.start=true` -> `/system/bin/hctcopy.sh`
- `service.hctlog.enable=true` -> `/system/bin/hctlog.sh`
- `hctinstall` -> `/system/bin/hctinstall.sh`
- `hct.data.copy=1` -> `/system/bin/hct_precopy.sh`
- `sys.hct.wifi=adb` -> sets ADB TCP port 5555 and restarts `adbd`
- further helper services for CarPlay, external mounts and box/reverse functions

Whether a normal app may set these properties is still determined by property contexts and Android permissions. These triggers are not set as a test; install, copy, mount and ADB paths in particular change state.

## Vendor services

`android.hardware.mtc.mfi@1.0-service` has its own HAL domain/file context `hal_mtc_mfi_default`. It may communicate with `system_server` through binder and has far-reaching access to USB and generic device files. `hct.drmservice` runs separately as `np_hct_drmservice`.
