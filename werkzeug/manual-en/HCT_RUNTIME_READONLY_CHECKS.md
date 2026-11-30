# Read-only runtime checks on the IQP94M245P

These commands do not change any settings. They close the most important open points of the static firmware analysis. Save the output completely; error messages are relevant too.

## 1. Device and build identification

```sh
getprop ro.product.model
getprop ro.product.device
getprop ro.build.fingerprint
getprop ro.system.build.fingerprint
getprop ro.vendor.build.fingerprint
getprop ro.build.version.release
getprop ro.build.version.security_patch
getprop ro.vendor.build.security_patch
```

Expectation: IQP94M245P/HCT device with an Android 13 system and an older Android 11 vendor base.

## 2. Verified boot and bootloader

```sh
getprop ro.boot.verifiedbootstate
getprop ro.boot.flash.locked
getprop ro.boot.vbmeta.device_state
getprop ro.boot.veritymode
getprop ro.boot.slot_suffix
```

Interpretation:

- `green` plus `flash.locked=1`: AVB is probably enforced.
- `orange` or `device_state=unlocked`: bootloader unlocked; modified images are in principle more realistic.
- `veritymode=enforcing`: dm-verity hashes are actively checked.

Do not unlock or change any state as part of this check.

## 3. SELinux

```sh
getenforce
cat /proc/cmdline
```

Expectation according to `boot.img`: `Permissive` and `androidboot.selinux=permissive`.

## 4. CarService, read-only

```sh
service check carservice
service list | grep -i car
service call carservice 18 s16 'sta_mcu_version='
service call carservice 18 s16 'sta_mcu_type='
```

Transaction 18 is statically proven as `getParameters(String)`. Do not use transaction 17: it writes parameters.

## 5. Observe the split-screen path

First open Recent Apps with the visible SystemUI key and focus a suitable task. Then:

```sh
am broadcast -a com.hct.split.screen
```

Expectation: the focused task is selected as the first split half; then the second app is chosen manually. Outside the Recents view no effect is expected.

In parallel, optionally:

```sh
logcat -v threadtime | grep -E 'layne|split.screen|SplitSelect|ActivityTaskManager'
```

## 6. Diagnostic data for feedback

Needed:

- complete output of sections 1 to 4;
- result of the split broadcast: no effect, selection mode or error;
- relevant logcat lines immediately before and after the broadcast.
