# LF2 product configuration boundary

Status: **offline layout inputs pass; exact-device product activation remains blocked**.

This result converts the verified LF2 payload and AVB data into build
configuration rules. It does not register a build product, choose signing keys,
create an OTA, or authorize a device write.

## Dynamic image budget

| Partition | Payload target | AVB-protected filesystem data | ext4 free blocks | Free inodes |
|---|---:|---:|---:|---:|
| `product` | 1,573,109,760 | 1,548,197,888 | 1,137 (4,657,152 bytes) | 94 |
| `system` | 1,224,921,088 | 1,205,501,952 | 900 (3,686,400 bytes) | 142 |
| `system_ext` | 1,190,653,952 | 1,171,787,776 | 879 (3,600,384 bytes) | 7 |
| `vendor` | 492,580,864 | 484,720,640 | 361 (1,478,656 bytes) | 39 |

The four payload images total 4,481,265,664 bytes. Against the LF2
`qti_dynamic_partitions` group size of 6,438,256,640 bytes, the manifest-level
remainder is 1,956,990,976 bytes.

The AVB `Original image size` for each partition equals its ext4 block count
times 4096. Therefore the difference to the payload target is AVB
hashtree/FEC/footer space, not free filesystem capacity. In particular,
`system_ext` has only seven unused inodes. Reusing the stock filesystem sizes
as fixed Android-14 limits would be unsound.

Configuration rule: enable `PRODUCT_USE_DYNAMIC_PARTITION_SIZE`, retain the
verified group maximum, let the assembled product determine each new image
size, then fail the offline acceptance check unless the final four-image sum
fits the group after the build's actual metadata and alignment rules.

## Image ownership for the first offline target set

| Image | Planned source | Current gate |
|---|---|---|
| `system`, `system_ext`, `product` | Android 14 exact-layout candidate build | build product not yet registered |
| `vendor` | byte-identical LF2 prebuilt initially | live identity/extents still unverified |
| `vbmeta_system` | regenerate over the three framework images | owner-controlled chain key and rollback policy absent |
| `vbmeta` | preserve only if chain key and rollback contract remain identical; otherwise regenerate | bootloader trust anchor absent |
| `boot`, `dtbo`, `recovery` | preserve LF2 artifacts for first bring-up | live hashes/panel and recovery path unverified |

The stock framework property lists `product`, `system`, `system_ext`, and
`vbmeta_system` as A/B OTA partitions. The full LF2 payload additionally
contains `vendor` and the static firmware partitions. Omitting `vendor` from a
partial OTA is not equivalent to proving it safe: update_engine must preserve
its live dynamic extents and both slots must be in a compatible state.

## APEX finding

LF2 contains 25 flattened directories under `/system/apex` and no APEX entries
under the extracted `system_ext` or `product` roots. The OTA's
`update/apex_info.pb` is zero bytes. This explains why the earlier limited
VINTF pass had no packaged APEX inventory; it does **not** validate the APEX
set produced by Android 14. The exact candidate must be checked again using its
generated `META/apex_info.pb`, assembled framework manifests, stock vendor
manifests, and the captured kernel configuration.

## Product activation decision

The evidence-gated `qcm6125_hctgs` skeleton remains intentionally inert. The
following facts are now safe to carry into it: ext4 for all four logical
partitions, dynamic per-image sizing, the 6,438,256,640-byte group maximum, and
the LF2 sizes as evidence only.

An active exact-device product is still blocked by:

1. read-only live `lpdump`, slot/merge state, and hashes of boot/DTBO/VBMeta;
2. a tested backup and recovery route;
3. owner-controlled AVB/OTA keys plus the bootloader trust decision;
4. exact-product SELinux and VINTF/APEX validation.

The next safe offline implementation step is a separately named, clearly
non-flash-authorized **exact-layout build candidate** that emits only the three
framework images and target-files inputs. Its output directory must be fixed
on the external ext4 volume before the build. Stock vendor/static images and
VBMeta signing must remain a later, explicit packaging stage with closed
hashes and size checks.
