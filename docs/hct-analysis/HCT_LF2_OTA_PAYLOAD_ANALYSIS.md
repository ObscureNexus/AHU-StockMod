# LF2 OTA payload manifest analysis

- Classification: **READ-ONLY OFFLINE PAYLOAD ANALYSIS**.
- CrAU version `2`, manifest `127333` bytes, block size `4096` bytes.
- Payload kind: **FULL**; source partition data required: **no**.
- Partial-update flag: `false`; snapshot updates enabled: `true`.
- Payload-properties checks: **PASS**.
- Extracted-image size and SHA-256 checks: **PASS** (13 images).

## Partition manifest

| Partition | Target size | Group | Postinstall | Source prerequisite |
|---|---:|---|---|---|
| `boot` | 67,108,864 B | `static` | no | no |
| `devcfg` | 45,056 B | `static` | no | no |
| `dtbo` | 8,388,608 B | `static` | no | no |
| `product` | 1,573,109,760 B | `qti_dynamic_partitions` | no | no |
| `recovery` | 100,663,296 B | `static` | no | no |
| `rpm` | 225,280 B | `static` | no | no |
| `system` | 1,224,921,088 B | `qti_dynamic_partitions` | no | no |
| `system_ext` | 1,190,653,952 B | `qti_dynamic_partitions` | no | no |
| `tz` | 1,998,848 B | `static` | no | no |
| `vbmeta` | 8,192 B | `static` | no | no |
| `vbmeta_system` | 4,096 B | `static` | no | no |
| `vendor` | 492,580,864 B | `qti_dynamic_partitions` | no | no |
| `xbl` | 3,006,464 B | `static` | no | no |

## Dynamic groups

- `qti_dynamic_partitions`: 6,438,256,640 B total, 4,481,265,664 B used, 1,956,990,976 B free; members: `product`, `system`, `system_ext`, `vendor`.

## Packaging decision

The LF2 reference payload writes all 13 listed partitions and performs no postinstall step. Because its operations are source-free, the included partitions do not require matching old partition bytes. A stock-equivalent reconstruction still needs all 13 target images and consistent dynamic-partition metadata.

A custom userspace-only target changes `system`, `system_ext` and `product`. Its verified target state must also include consistent `vbmeta_system` and `vbmeta` metadata. Any omitted target-slot partitions, especially `vendor`, `boot`, `dtbo` and `recovery`, must already match the selected AVB/layout baseline. This cannot be established from the payload alone.

## Device-only gates

- Read-only live `lpdump`/super geometry, active slot and target-slot state.
- Exact live hashes/build identity for boot, DTBO, vbmeta, vbmeta_system, vendor and retained firmware partitions.
- Bootloader/update_engine trust for a newly signed payload and AVB keys, including rollback behavior.
- A tested backup/restore path before any write operation.

No device write is authorized by this report.
