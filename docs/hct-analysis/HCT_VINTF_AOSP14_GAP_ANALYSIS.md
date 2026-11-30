# HCT VINTF / AOSP-14 gap analysis

## Ergebnis

- Vendor target FCM level: `5`.
- Stock FCM-5 vendor requirements: **6/6 matched**.
- Stock device-matrix framework requirements: **7/7 matched**.
- Device HAL inventory: **89 unique name/format pairs** from all main manifests and fragments.
- Non-conformant manifest fragments normalized for inventory: **2**.
- Tag-bound AOSP-14-r75 FCM-5 source comparison: **performed**.
- Exact generated-product AOSP-14 `checkvintf`: **not yet performed**; the matching host binary and assembled product matrix are absent.

The stock Android-13 framework/vendor pairing is therefore structurally coherent at FCM level 5. This is positive evidence for retaining the Android-11 vendor side, but it is not yet proof that the selected AOSP-14 framework passes `checkvintf`, boots, or preserves hardware behavior.

## Required FCM-5 vendor HALs

| HAL | Format | Required | Declared | Result |
|---|---|---|---|---|
| `android.hardware.audio` | hidl | 6.0 | 6.0 | **MATCH** |
| `android.hardware.audio.effect` | hidl | 6.0 | 6.0 | **MATCH** |
| `android.hardware.gatekeeper` | hidl | 1.0 | 1.0 | **MATCH** |
| `android.hardware.graphics.composer` | hidl | 2.1-4 | 2.4 | **MATCH** |
| `android.hardware.graphics.mapper` | hidl | 2.1, 3.0, 4.0 | 3.0, 4.0 | **MATCH** |
| `android.hardware.power` | aidl | versionless | versionless | **MATCH** |

## Hardware-relevant declarations

| HAL | Format | Declared versions |
|---|---|---|
| `android.hardware.audio` | hidl | 6.0 |
| `android.hardware.audio.effect` | hidl | 6.0 |
| `android.hardware.graphics.composer` | hidl | 2.4 |
| `android.hardware.graphics.mapper` | hidl | 3.0, 4.0 |
| `android.hardware.power` | aidl | versionless AIDL |
| `android.hardware.camera.provider` | hidl | 2.4 |
| `android.hardware.bluetooth` | hidl | 1.0 |
| `android.hardware.gnss` | hidl | 1.0, 1.1, 2.1 |
| `android.hardware.wifi` | hidl | 1.4 |
| `android.hardware.sensors` | hidl | 2.0 |
| `android.hardware.usb` | hidl | 1.0 |
| `android.hardware.mtc.mfi` | hidl | 1.0 |

## AOSP 14 r75 source delta

- HAL name/format pairs: AOSP source **63**, stock built matrix **63**; identical set: **True**.
- Stock mandatory clauses preserved in AOSP source: **6/6**.
- Clause variants only in AOSP source: **4**; only in stock: **3**.

The clause variants concern optional `media.c2`, `radio/SAP`, and `wifi.hostapd` instances. This is positive evidence that Android 14 did not add a new mandatory FCM-5 HAL namespace for this vendor baseline.

Limitation: The tag-bound AOSP file is an assemble_vintf input, not the generated product matrix. Optionality and kernel fragments therefore remain anchored to the stock built matrix.

## Offene AOSP-14-Prüfung

For a conclusive result, the production Android-14 framework matrices must be generated or supplied together with a matching `checkvintf` host tool. The check must include the framework and device matrices, all manifest fragments, kernel `4.14.190` configuration, sepolicy versions and any still-missing ODM VINTF fragments.

Until that succeeds, this result is **compatibility-positive evidence**, not a flash authorization.
