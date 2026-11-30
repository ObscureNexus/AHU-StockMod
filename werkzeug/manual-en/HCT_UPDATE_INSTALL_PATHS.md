# HCT update, installation and copy paths

Source: `HCTManagerService.apk`, `system/bin/hctinstall.sh`, `hctcopy.sh` and `vendor/etc/init/hw/init.hct.rc`.

## Automatic check of storage media

`MicrontekServer.MediaDetectReceiver` reacts to `android.intent.action.MEDIA_MOUNTED`. The sequence is:

1. check external HCT/MCU configuration;
2. check automatic MCU update;
3. check touch update;
4. check `/hct/apk` for APKs;
5. check further HCT configuration and customer logo;
6. only then handle normal media autoplay.

### Important safety rule

On diagnostic or music media, do not place files with the following names in the expected update path:

- `dmcu.img`
- `gmcu.img`
- `hmcu.img`
- `imcu.img`
- `nmcu.img`

If matching files are detected, `HCTManagerService` explicitly starts `com.android.settings.hct.McuUpdate` with auto-update extras. This path is not tested.

## APK batch installation

For a directory `<medium>/hct/apk`, all files with the extension `.apk` are collected and installed one after another. An optional file `clear.ext` additionally causes launcher data to be deleted at the end.

The internal sequence:

```text
MEDIA_MOUNTED
-> checkAutoInstallApk(<mount path>)
-> <mount path>/hct/apk/*.apk
-> InstallUtil
-> sys.hct.install.path=<apk>
-> /system/bin/hctinstall.sh
-> pm install -t <apk>
```

`hctinstall.sh` does not use `-r`. An existing package therefore cannot be treated automatically like a normal replace update. Android also still checks package name, signature and version rules. The HCT automation does not bypass any APK signature check.

## Install broadcast

`HCTManagerService.apk` dynamically registers:

```text
Action: com.microntek.install.xrross.launcher
Extra:  value=<APK path>
```

If the path exists, the same `InstallUtil` path is started. The receiver is registered without a visible sender permission. This state-changing broadcast is only documented and is not recommended as a test command.

## Root/system copy path

`hctcopy.sh` reads:

- `sys.hct.copy.path.from`
- `sys.hct.copy.path.dest`
- `sys.hct.copy.file.name`

and then copies recursively with `cp -r`; destination files are partly set to `0777`. `MicrontekServer.copyFile()` fills these properties and sets `service.hctcopy.start=true`.

This mechanism has little path validation. It is relevant for explaining OEM import functions, but not a suitable way for first modifications.

## Further init helper services

The firmware contains property-controlled scripts for logging, pre-copy, external mounts, CarPlay and box/reverse functions. Several run as root with a shell SELinux context. Because of `androidboot.selinux=permissive` and very open device permissions, the system is accessible for diagnostics but at the same time sensitive to uncontrolled property or broadcast calls.

## Consequence for our approach

For first adjustments we continue to use:

1. read-only state queries;
2. known, low-risk broadcasts;
3. a normally installed control app;
4. only afterwards - if necessary - controlled system image changes.

MCU auto-update, generic copying and hidden installation paths stay untouched.
