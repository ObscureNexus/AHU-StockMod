# AVB chain verification

- Tool SHA-256: `6f5ba8590b01dfd03430ecc02f3e583de18c2a2469be5746992c8ed417aebe1d` (official Android 14 r75 avbtool input).
- `vbmeta`: `SHA256_RSA4096`, public key SHA-1 `2597c218aae470a130f61162feaae70afd97f011`, rollback index `0`.
- `vbmeta_system`: `SHA256_RSA2048`, public key SHA-1 `cdbb77177f731920bbe0a0f94f84d9038ae0617d`, rollback index `1659657600`.
- Chained partition: `vbmeta_system`, rollback location `2`.
- Read-only embedded-key verification: **PASS**.

## Verified closure

| Partition | Verification |
|---|---|
| `vbmeta` | SHA256_RSA4096 vbmeta struct in vbmeta.img |
| `vbmeta` | SHA256_RSA2048 vbmeta struct in vbmeta_system.img |
| `product` | sha256 hashtree of product.img for image of 1548197888 bytes |
| `system` | sha256 hashtree of system.img for image of 1205501952 bytes |
| `system_ext` | sha256 hashtree of system_ext.img for image of 1171787776 bytes |
| `boot` | sha256 hash of boot.img for image of 34603008 bytes |
| `dtbo` | sha256 hash of dtbo.img for image of 212456 bytes |
| `recovery` | sha256 hash of recovery.img for image of 42143744 bytes |
| `vendor` | sha1 hashtree of vendor.img for image of 484720640 bytes |

## Trust boundary

Verification uses the public keys embedded in the supplied vbmeta images. It proves internal image-set integrity, not that an external device trust anchor accepts those keys.
The chain-key warning emitted by avbtool is retained conceptually: rollback slot 2 and the embedded `vbmeta_system` key are observed, but no independently acquired bootloader trust anchor was supplied.

This closes the candidate-OTA integrity inventory. It does not authorize flashing, establish live-device identity, supply private signing keys, or prove rollback/recovery behavior.
