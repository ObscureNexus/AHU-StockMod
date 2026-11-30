# Vendor HAL dependency inventory

## Result

- Inspected artifacts: **22**.
- Unique direct ELF dependencies: **142**.
- Dependencies resolving to stock vendor: **66**.
- Dependencies preferring the Android-11 VNDK-30 compatibility APEX: **70**.
- Unresolved by the scanned 64-bit linker roots: **0**.

No proprietary binary was copied into the research tree. Each ELF was streamed from vendor.img to a temporary file for readelf and discarded immediately.

## Critical artifacts

| Role | Stock path | Direct dependencies |
|---|---|---:|
| audio-service | `/vendor/bin/hw/android.hardware.audio.service` | 11 |
| audio-impl | `/vendor/lib64/hw/android.hardware.audio@6.0-impl.so` | 16 |
| audio-effect-impl | `/vendor/lib64/hw/android.hardware.audio.effect@6.0-impl.so` | 17 |
| audio-primary | `/vendor/lib64/hw/audio.primary.trinket.so` | 17 |
| gatekeeper-service | `/vendor/bin/hw/android.hardware.gatekeeper@1.0-service-qti` | 9 |
| gatekeeper-impl | `/vendor/lib64/hw/android.hardware.gatekeeper@1.0-impl-qti.so` | 11 |
| composer-service | `/vendor/bin/hw/android.hardware.graphics.composer@2.4-service` | 21 |
| hwcomposer | `/vendor/lib64/hw/hwcomposer.trinket.so` | 44 |
| mapper-4-impl | `/vendor/lib64/hw/android.hardware.graphics.mapper@4.0-impl-qti-display.so` | 22 |
| power-service | `/vendor/bin/hw/android.hardware.power-service` | 11 |
| camera-service | `/vendor/bin/hw/android.hardware.camera.provider@2.4-service` | 23 |
| camera-provider-impl | `/vendor/lib64/hw/android.hardware.camera.provider@2.4-impl.so` | 32 |
| bluetooth-service | `/vendor/bin/hw/android.hardware.bluetooth@1.0-service-qti` | 15 |
| bluetooth-impl | `/vendor/lib64/hw/android.hardware.bluetooth@1.0-impl-qti.so` | 15 |
| gnss-service | `/vendor/bin/hw/android.hardware.gnss@2.1-service-qti` | 15 |
| gnss-impl | `/vendor/lib64/hw/android.hardware.gnss@2.1-impl-qti.so` | 23 |
| wifi-service | `/vendor/bin/hw/android.hardware.wifi@1.0-service` | 18 |
| sensors-service | `/vendor/bin/hw/android.hardware.sensors@2.0-service.multihal` | 14 |
| usb-service | `/vendor/bin/hw/android.hardware.usb@1.0-service` | 10 |
| mfi-service | `/vendor/bin/hw/android.hardware.mtc.mfi@1.0-service` | 13 |
| mfi-impl | `/vendor/lib64/hw/android.hardware.mtc.mfi@1.0-impl.so` | 13 |
| mfi-hardware-module | `/vendor/lib64/hw/mfi.default.so` | 11 |

## Android-14 implication

The vendor HAL layer is not self-contained: selected services link both vendor-owned libraries and framework compatibility libraries. A hybrid build must preserve the exact vendor-side closure and provide a compatible VNDK-30 runtime. The minimal AOSP-14 tree currently contains neither the VNDK-30 prebuilts nor enough build projects to prove that closure.

This inventory covers direct 64-bit dependencies only. Transitive dependencies, 32-bit services, dlopen-loaded modules, firmware, init properties, SELinux domains and device nodes remain separate work items.

### Direct VNDK-30 dependencies

- `android.hardware.audio.common@6.0.so`
- `android.hardware.audio.effect@6.0.so`
- `android.hardware.audio@6.0.so`
- `android.hardware.bluetooth@1.0.so`
- `android.hardware.camera.common@1.0.so`
- `android.hardware.camera.device@1.0.so`
- `android.hardware.camera.device@3.2.so`
- `android.hardware.camera.device@3.3.so`
- `android.hardware.camera.device@3.4.so`
- `android.hardware.camera.device@3.5.so`
- `android.hardware.camera.provider@2.4.so`
- `android.hardware.gatekeeper@1.0.so`
- `android.hardware.gnss.measurement_corrections@1.0.so`
- `android.hardware.gnss.measurement_corrections@1.1.so`
- `android.hardware.gnss.visibility_control@1.0.so`
- `android.hardware.gnss@1.0.so`
- `android.hardware.gnss@1.1.so`
- `android.hardware.gnss@2.0.so`
- `android.hardware.gnss@2.1.so`
- `android.hardware.graphics.allocator@2.0.so`
- `android.hardware.graphics.allocator@3.0.so`
- `android.hardware.graphics.composer@2.1.so`
- `android.hardware.graphics.composer@2.2.so`
- `android.hardware.graphics.composer@2.3.so`
- `android.hardware.graphics.composer@2.4.so`
- `android.hardware.graphics.mapper@2.0.so`
- `android.hardware.graphics.mapper@2.1.so`
- `android.hardware.graphics.mapper@3.0.so`
- `android.hardware.graphics.mapper@4.0.so`
- `android.hardware.health@1.0.so`
- `android.hardware.health@2.0.so`
- `android.hardware.health@2.1.so`
- `android.hardware.power-V1-ndk_platform.so`
- `android.hardware.power@1.2.so`
- `android.hardware.sensors@2.0.so`
- `android.hardware.sensors@2.1.so`
- `android.hardware.usb@1.0.so`
- `android.hardware.wifi@1.0.so`
- `android.hardware.wifi@1.1.so`
- `android.hardware.wifi@1.2.so`
- `android.hardware.wifi@1.3.so`
- `android.hardware.wifi@1.4.so`
- `android.hidl.allocator@1.0.so`
- `android.hidl.memory@1.0.so`
- `libaudioroute.so`
- `libaudioutils.so`
- `libbase.so`
- `libbinder.so`
- `libc++.so`
- `libcamera_metadata.so`
- `libcutils.so`
- `libexpat.so`
- `libfmq.so`
- `libgralloctypes.so`
- `libhardware.so`
- `libhardware_legacy.so`
- `libhidlbase.so`
- `libhidlmemory.so`
- `libmedia_helper.so`
- `libnl.so`
- `libpower.so`
- `libprocessgroup.so`
- `libsqlite.so`
- `libtinyalsa.so`
- `libtinyxml2.so`
- `libui.so`
- `libusbhost.so`
- `libutils.so`
- `libwifi-system-iface.so`
- `libxml2.so`
