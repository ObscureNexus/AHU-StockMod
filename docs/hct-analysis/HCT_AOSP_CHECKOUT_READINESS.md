# AOSP checkout readiness

- Projects in the complete tag manifest: **1357**.
- Projects selected by the Linux/PDK group filter: **1221**.
- Materialized selected projects: **1221**.
- Materialized but unselected manifest projects: **0**.
- Selected source checkout: **COMPLETE**.
- Critical project families present: **17/17**.
- Required Clang/JDK/VNDK prebuilts: **READY**.
- Filesystem available at analysis time: **755.6 GiB**.
- Official AOSP checkout/build recommendation: **400 GiB free**; capacity gate: **PASS**.
- Source-level compatibility work: **READY**.
- Full product build: **NOT READY**.

## Critical projects

| Project | Present |
|---|---:|
| `build/make` | yes |
| `build/soong` | yes |
| `bionic` | yes |
| `art` | yes |
| `frameworks/base` | yes |
| `frameworks/native` | yes |
| `system/core` | yes |
| `system/sepolicy` | yes |
| `system/libvintf` | yes |
| `system/libhidl` | yes |
| `hardware/interfaces` | yes |
| `external/avb` | yes |
| `kernel/configs` | yes |
| `prebuilts/vndk/v30` | yes |
| `prebuilts/clang/host/linux-x86` | yes |
| `prebuilts/build-tools` | yes |
| `prebuilts/jdk/jdk17` | yes |

## Full-build blockers

- No active Android product/device definition exists in this checkout.
- Proprietary vendor integration and an assembled VINTF product check are not configured.

## Acquisition policy

Keep the checkout pinned to android-14.0.0_r75 and the Linux/PDK group selection. Fetch only missing selected projects; do not add CTS, Pixel device trees, kernels or Darwin prebuilts unless a later, explicit validation requires them.
The current shortfall against the official recommendation is **0.0 GiB**. See [https://source.android.com/docs/setup/start/requirements](https://source.android.com/docs/setup/start/requirements).
The checkout may reside on a separately capacity-planned build volume. Completing the selected source checkout does not by itself make a device-specific product safe or flashable.
