# HCT system-component policy for the AOSP-14 hybrid

## Evidence

The vendor init inventory contains 35 real `/system/*` service references but
only 25 unique paths. Eleven paths exist in the matching LF2 system image;
fourteen are absent even there. Missing paths referenced only by disabled
services are treated as stale/optional configuration rather than required
hybrid files.

Eight existing HCT-specific paths remain:

| Component | Observed role | Runtime evidence | Hybrid policy |
|---|---|---|---|
| `fscsdkbw123` | FSC Bluetooth/phone/audio daemon over `/dev/ttyHS2` | `bt.goc.type=13`; service running in live diagnostic | **Required candidate**, isolated 32-bit compatibility work |
| `qrear` | Qualcomm/HCT rear-display helper | no running service observed | Do not import initially; reimplement only if required |
| `hct_precopy.sh` | optional 360° data preparation | disabled property-triggered service | Exclude from base bring-up |
| `hctcopy.sh` | property-controlled arbitrary copy and chmod | disabled property-triggered service | **Exclude**; unsafe generic mutation path |
| `hctinstall.sh` | property-controlled package installation/launcher clearing | disabled property-triggered service | **Exclude**; replace with normal package management |
| `hctlog.sh` | logcat/kernel/network capture to shared storage | disabled diagnostic service | Exclude by default; replace with a bounded debug tool |
| `sd-link.sh` | optional SpeedPlay/CarPlay launcher | `carplay.type=1` selects the alternative ZLink path, not this one | Exclude unless SpeedPlay is explicitly required |
| `z-link.sh` | starts proprietary ZLink/CarPlay native process | `carplay.type=1`; `init.svc.z-link=running` | Optional user feature after base hardware bring-up |

## Critical compatibility findings

`fscsdkbw123` and `qrear` are 32-bit ARM ELF files using
`/system/bin/linker`. `fscsdkbw123` directly links private framework/audio
libraries including `libmedia.so`, `libaudioclient.so`, `libbwaudio.so` and
`libbwnrec.so`; `qrear` directly links private graphics/framework libraries
including `libandroidfw.so`, `libhwui.so`, `libgui.so` and `libbinder.so`.
These are not stable NDK-only contracts. Copying either binary into AOSP 14
without symbol-level validation would be unsafe and likely fragile.

The live diagnostic proves that `fscsdkbw123` is active on this unit, so basic
Bluetooth cannot be declared complete until this path is preserved, shimmed or
reimplemented. AOSP's standard Bluetooth HAL alone does not prove compatibility
with the external FSC/GOC module and its proprietary audio routing.

ZLink is also a 32-bit proprietary stack. The diagnostic reports package
`com.zjinnova.zlink` version 5.6.1 and a running `z-link` init service. Its LF2
APK is 27,287,423 bytes with SHA-256
`07bbdf14134eddb22df79bc29143e39e42cb8e70b82aed95edc397192cf25764` and
ships a large `arm/` native-library set. It is an optional phase after the base
ROM, not part of boot-critical bring-up.

## Resulting import tiers

1. Base AOSP boot: import none of these eight components.
2. Core car hardware: implement safe MCU compatibility and validate standard
   vendor HALs first.
3. Bluetooth milestone: privately stage `fscsdkbw123` and only its proven
   dependency closure; test symbols against the built AOSP-14 32-bit runtime.
4. Rear-view milestone: use the Android/HCT camera path; import `qrear` only if
   a captured behavior cannot be reproduced safely.
5. Optional projection milestone: privately stage ZLink APK, wrapper binaries,
   native libraries and USB policy as one version-bound unit.

No component in this document authorizes a device write or weak stock chmod
rules in the hybrid policy.
