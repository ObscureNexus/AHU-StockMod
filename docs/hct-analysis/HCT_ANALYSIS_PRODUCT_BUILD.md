# HCT NONFLASHABLE analysis-product build

- Decision: **PASS — NONFLASHABLE INTEGRATION ONLY**.
- Product: `qcm6125_hctgs_analysis` on Android **14** / **AP2A.240805.005.S4**.
- Result: seven HCT modules and the `system_ext` SELinux policy compile together.
- Safety declaration: **23** image/OTA flags are `false`.
- Output audit: **0** partition images, OTA ZIPs, target-files ZIPs, `super_empty` or VBMeta binaries.
- Device access: none.

## HCT module artifacts

| Module | Kind | Size | SHA-256 |
|---|---|---:|---|
| `hct-car-framework-compat` | installed | 34914 | `2c20841dfacd0d6bcff025f5d70164761be74176d44f16d236351a8b5c4c58ca` |
| `hct-car-compat-core` | intermediate static library | 5975 | `3cd4340ccd533e39690c5f35798f920e5f7a5f81193e1cb2dcf3ed63916eb2e4` |
| `hct-car-readonly-replay` | installed | 384 | `a83bf3b4ca904865d3683c27ce470d76691422fd0eff8b74e5140b359950c7e2` |
| `HctCarCompatService` | installed | 24990 | `4ec2140a1510bb017808137a36233bae8346bda2330fe8deee190f5d4bbe6fdc` |
| `HCTControlInfo` | installed presigned stock APK | 2907448 | `3abccf7cc4ecb4243232ae377da1b124eb6487b747a0eeae1bac45f545953209` |
| `HCTControlSettings` | installed presigned stock APK | 2880697 | `7b8a9d9825301a5abd4f5eb539ad7d55f25d9af51d3f9f3f2c90c120e9fefed5` |
| `HCTWheelStudy` | installed presigned stock APK | 879812 | `062c0e40a9fc571279e9259c302a006a089b67a3b15ed1dfd912c365baf6cbb3` |

## Compiled SELinux evidence

The installed CIL contains `hct_car_service`, `hct_compat_prop`, the restricted service-manager rules and read-only property access. Compiled service/property contexts contain `carservice` and `ro.librehu.hct.backend`; AOSP's service, property and hwservice context validation targets all completed.

| Artifact | Size | SHA-256 |
|---|---:|---|
| `system_ext_sepolicy.cil` | 24508 | `d0fd0a58ea19f459cf28afef847852427c215e1127649947b4816ed8b0db075c` |
| `system_ext_service_contexts` | 41 | `e507e50d65cc1d31bea0a420cdde77156bf3fd36c94d30a830e2ddef65eecf24` |
| `system_ext_property_contexts` | 883 | `847471892865d8089441aeef95729af21ec40b7103a8dbe06264478d0922d8cd` |
| `system_ext_file_contexts` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `system_ext_sepolicy_and_mapping.sha256` | 65 | `807a1fcdfc2280697f496272395f2bb3623cab123663164a960b7157466466ff` |

## Assembled VINTF metadata

The targeted build also emits **8** XML inputs: system and system_ext manifests plus framework matrices for FCM 5/6/7/8/202404 and the reviewed device extension. Official AOSP `hwservicemanager` and allocator binaries/fragments satisfy the stock device matrix's three legacy framework requirements. Full VINTF closure remains separate because this analysis product has no real APEX inventory, kernel inputs or exact vendor/device policy set.

## Boundary

This closes the local AOSP/Soong/SELinux integration proof, not the exact-device product. It supplies no kernel, vendor partition, display/touch/GPU/audio/WLAN HAL closure, boot chain, AVB material or physical partition layout and therefore must not be flashed.
