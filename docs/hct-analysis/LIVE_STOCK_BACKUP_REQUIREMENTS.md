# Live stock backup requirements

This is an offline requirement set only. It performs no ADB, root, fastboot, block-device read or write.

- Required named partitions: **75**.
- Expected uncompressed payload: **9.37 GiB**.
- Unique/sensitive partitions inside that set: **14**.
- `userdata` is a separate privacy/capacity decision.
- Whole `mmcblk0` and RPMB are not treated as ordinary image files.

## Required partition set

| Partition | Expected bytes | Sensitive/unique |
|---|---:|---:|
| `abl_a` | 1048576 | no |
| `abl_b` | 1048576 | no |
| `apdp` | 262144 | no |
| `bluetooth_a` | 1048576 | no |
| `bluetooth_b` | 1048576 | no |
| `boot_a` | 67108864 | no |
| `boot_b` | 67108864 | no |
| `catecontentfv` | 1048576 | no |
| `catefv` | 524288 | no |
| `cateloader` | 2097152 | no |
| `cmnlib64_a` | 524288 | no |
| `cmnlib64_b` | 524288 | no |
| `cmnlib_a` | 524288 | no |
| `cmnlib_b` | 524288 | no |
| `ddr` | 1048576 | no |
| `devcfg_a` | 131072 | no |
| `devcfg_b` | 131072 | no |
| `devinfo` | 4096 | yes |
| `dip` | 1048576 | no |
| `dsp_a` | 33554432 | no |
| `dsp_b` | 33554432 | no |
| `dtbo_a` | 25165824 | no |
| `dtbo_b` | 25165824 | no |
| `frp` | 524288 | no |
| `fsc` | 131072 | yes |
| `fsg` | 2097152 | yes |
| `hyp_a` | 524288 | no |
| `hyp_b` | 524288 | no |
| `imagefv_a` | 2097152 | no |
| `imagefv_b` | 2097152 | no |
| `keymaster_a` | 524288 | no |
| `keymaster_b` | 524288 | no |
| `keystore` | 524288 | yes |
| `limits` | 4096 | no |
| `mdtp_a` | 33554432 | no |
| `mdtp_b` | 33554432 | no |
| `mdtpsecapp_a` | 4194304 | no |
| `mdtpsecapp_b` | 4194304 | no |
| `metadata` | 16777216 | yes |
| `misc` | 1048576 | no |
| `modem_a` | 188743680 | no |
| `modem_b` | 188743680 | no |
| `modemst1` | 2097152 | yes |
| `modemst2` | 2097152 | yes |
| `multiimgoem` | 32768 | no |
| `multiimgqti` | 32768 | no |
| `persist` | 33554432 | yes |
| `privdata1` | 209715200 | yes |
| `privdata2` | 209715200 | yes |
| `qupfw_a` | 65536 | no |
| `qupfw_b` | 65536 | no |
| `recovery_a` | 100663296 | no |
| `recovery_b` | 100663296 | no |
| `rpm_a` | 524288 | no |
| `rpm_b` | 524288 | no |
| `secdata` | 25600 | yes |
| `splash` | 34226176 | no |
| `spunvm` | 8388608 | no |
| `ssd` | 8192 | yes |
| `storsec` | 131072 | yes |
| `super` | 8589934592 | no |
| `toolsfv` | 1048576 | no |
| `tz_a` | 4194304 | no |
| `tz_b` | 4194304 | no |
| `uefisecapp_a` | 2097152 | no |
| `uefisecapp_b` | 2097152 | no |
| `uefivarstore` | 524288 | yes |
| `vbmeta_a` | 65536 | no |
| `vbmeta_b` | 65536 | no |
| `vbmeta_system_a` | 65536 | no |
| `vbmeta_system_b` | 65536 | no |
| `xbl_a` | 3670016 | no |
| `xbl_b` | 3670016 | no |
| `xbl_config_a` | 131072 | no |
| `xbl_config_b` | 131072 | no |

## Acceptance criteria

- Every required image has the exact observed byte size.
- Every image has SHA-256 recorded in a machine-readable manifest.
- Two independent reads produce identical SHA-256 values.
- The backup is stored off-device and the sensitive subset is encrypted at rest.
- A restore path is proven independently before any system write.

The backup gate remains unresolved until these criteria are met on the live IQP94M245P and a restore has been demonstrated. The LF2 OTA candidate is not a substitute for unique partitions such as `persist`, `fsg`, `modemst*`, private data, metadata or device state.
