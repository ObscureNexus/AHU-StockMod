# Exact-product activation gates

- Exact-device decision: **BLOCKED FOR EXACT PRODUCT ACTIVATION**.
- Safe local decision: **PASS FOR NON-FLASHABLE ANALYSIS-PRODUCT INTEGRATION**.
- Gates: **2 pass**, **4 partial**, **3 blocked**.
- Live build: `eng.hct.20260710.120558`; LF2 candidate: `eng.hct.20260717.154837`.
- Marketed model: IQP94M245P (owner/product-page association; absent from firmware evidence).

| Gate | Status | Evidence | Required next proof |
|---|---|---|---|
| Platform and firmware family | **PASS** | Live and LF2 candidate agree on device QCM6125, board trinket and build ID S10A_123. | Keep the QCM6125/trinket/S10A family fixed. |
| Exact live-unit firmware identity | **BLOCKED** | Live incremental is eng.hct.20260710.120558; LF2 candidate is eng.hct.20260717.154837. | Hash/read the live boot, DTBO, vbmeta, super metadata and vendor identity before exact-product activation. |
| Partition and dynamic-group geometry | **PARTIAL** | Live diagnostic has 81 partitions and an 8-GiB super; candidate group qti_dynamic_partitions is 6438256640 bytes with 4 members. | Capture read-only live lpdump/super metadata and compare groups, extents and slot state. |
| Kernel, DTB, DTBO and active panel | **PARTIAL** | Candidate boot DTB has 2149 nodes and DTBO has 1 entry; these are not live hashes. | Confirm live boot/DTBO hashes and the active QLED/touch variant. |
| Static vendor/framework VINTF | **PARTIAL** | Offline stock checks pass 6/6 and 7/7; assembled limited non-APEX checkvintf passes with 0 missing framework providers and 0 uncovered device instances. | Rerun with the exact product's real APEX inventory, kernel inputs and vendor/device policy set. |
| HCT compatibility product inputs | **PASS** | Image-free AP2A Soong build passes 7/7 modules with byte-identical stock APK imports. | Keep replay-only backend and exclude MCU/CAN writers. |
| SELinux enforcing product policy | **PARTIAL** | The NONFLASHABLE analysis product compiles system_ext CIL plus service/property contexts and passes all three AOSP context validators; no exact vendor/device enforcing policy has compiled. | Integrate the exact vendor/device policy, compile the exact product and resolve runtime denials narrowly; never inherit permissive mode. |
| AVB ownership and rollback | **BLOCKED** | Candidate internal closure passes 9 records, but only embedded keys were verified. | Acquire owner-controlled keys, verify the bootloader trust anchor and prove rollback/slot recovery. |
| Backup and restore path | **BLOCKED** | Owner-device preflight decision remains NO-GO. | Complete, hash and test the full stock backup plus restore procedure before any device write. |

## Analysis-product boundary

- An analysis product must not emit or package boot, recovery, DTBO, vbmeta, super or OTA artifacts.
- It may compile framework/system_ext integration, HCT policy and assembled VINTF inputs only.
- Its product name and documentation must state NONFLASHABLE/ANALYSIS.
