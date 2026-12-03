# QCM6125 / HCTGS offline research scaffold

This project turns a private LibreHU diagnostic report into reviewable, sanitized evidence. It is **not a ROM**, contains no flash procedure and performs no device writes.

Current state: Phase A is implemented. The supplied original ZIP and consolidated report each have 56 entries and are byte-identical entry by entry. The ZIP SHA-256 is `a9daa42789f2416b394d6b32f0504e82e70b2c7cb01817b5b5d9a99fdf2a1ad1`. Its embedded manifest declares `anonymised: false`; keep both sources private. All 55 captured file payloads match their declared size and SHA-256. Ten additional manifest records were skipped at collection time, including all boot/recovery/DTBO/VBMeta images.

Hybrid milestone 1 is now implemented under `car-integration/hct-compat`: exact stock Binder/AIDL surface, a safe `CarManager` compatibility API, a hardware-disabled `carservice`, AOSP product/SELinux templates, and a private artifact-staging manifest. All seven selected modules and the integrated `system_ext` policy compile successfully in the pinned Android-14/AP2A NONFLASHABLE analysis product. Its 23 image/OTA flags are disabled, the output audit finds no flash artifact, and nothing was installed on hardware.

The official r75 `checkvintf` also passes a deliberately limited non-APEX comparison of the assembled framework metadata with the preserved LF2 vendor profile: zero missing framework providers and zero uncovered vendor instances after adding the official AOSP providers and a stock-derived review matrix. This does not cover the real APEX inventory, kernel inputs, exact vendor/device policy or runtime hardware behavior and is therefore not a flash authorization.

A separate guarded product under `bench-product/qcm6125_hctgs_gsi` builds an
Android 14 ARM64 `system.img` bench candidate only. Its build wrapper rejects
boot, recovery, vendor, super, vbmeta and OTA outputs. The candidate remains
blocked for installation until live geometry, AVB and restore gates are proven.

## Reproduce the reports

Requirements: Python 3.11 or newer; no third-party packages.

```sh
cd qcm6125-hctgs-research
python3 -m unittest discover -s tests -v
python3 tools/build_reports.py ../LibreHU_QCM6125_Gesamtdiagnose-1.txt \
  --zip '../LibreHU-diag-QCM6125-20261110-195829 (2).zip'
```

The report builder emits only allowlisted properties, partition metadata, HCT package metadata, manifest verification and a recovery decision. Review `generated/` before publishing it anyway.

If the original ZIP becomes available, inspect it without extraction:

```sh
python3 tools/inspect_librehu_zip.py /private/path/report.zip --output generated/zip-inventory.json
```

Exit code `2` means the ZIP manifest is absent or did not verify. The checker rejects absolute paths, `..`, backslashes, duplicate entries and excessive uncompressed size.

To extract the consolidated TXT for private local analysis only:

```sh
python3 tools/extract_consolidated.py ../LibreHU_QCM6125_Gesamtdiagnose-1.txt private/extracted
```

`private/` and raw firmware/diagnostic formats are excluded by `.gitignore`.

## Outputs

- `generated/hardware-profile.json`: sanitized allowlist with source lines and evidence class
- `generated/partitions.csv`: 81 observed by-name links with `/proc/partitions` sizes
- `generated/partition-summary.json`: A/B-pair and critical-partition presence summary
- `generated/hct-apps.csv`: 33 HCT/Microntek package records; no APK contents
- `generated/consolidated-verification.json`: manifest integrity and explicit collection omissions
- `generated/zip-inventory.json`: safe ZIP inventory, archive hash and manifest validation
- `generated/source-comparison.json`: byte-for-byte ZIP/TXT section comparison
- `generated/preflight-report.json`: recovery/flash gate, currently `NO-GO`
- `generated/kernel-fcm-analysis.json`: stock and official AOSP-14-r75 4.14 kernel requirements
- `generated/boot-dtb-analysis.json`: embedded DTB and DTBO hardware inventory
- `generated/vintf-analysis.json`: stock checks plus tag-bound AOSP-14 FCM source delta
- `generated/vendor-elf-dependencies.json`: critical HAL direct ELF closure
- `generated/vndk30-snapshot.json`: flattened VNDK-30 ABI inventory and dependency coverage
- `generated/avb-chain-analysis.json`: read-only embedded-key AVB verification
- `generated/aosp-checkout-readiness.json`: minimal/full-build checkout classification
- `generated/aosp-host-tools.json`: Android-14/AP2A host-tool hashes and smoke-test evidence
- `generated/hct-compat-soong-build.json`: hashes and structural checks for the seven image-free HCT Soong outputs
- `generated/analysis-product-build.json`: hashes, compiled SELinux evidence and fail-closed output audit for the NONFLASHABLE analysis product
- `generated/analysis-product-vintf-check.json`: assembled AOSP-framework versus LF2-vendor `checkvintf` gaps for the incomplete analysis product
- `generated/device-framework-matrix-candidate.json`: provenance and coverage of the review-only stock-derived device framework matrix
- `generated/hybrid-execution-status.json`: consolidated 15-package fail-closed status

For a future owner-device stock backup, `tools/verify_live_backup.py` can verify
two already captured, separate partition-image sets against
`generated/backup-requirements.json`. It performs only local file reads; it
does not contain a device-capture or restore operation. See
`docs/live-backup-verification.md`.

## Safety boundary

Do not flash, erase, wipe, switch slots, unlock, disable AVB, reboot into unfamiliar modes, write MCU/CAN serial data or disable OEM services. A reported unlocked state is not a proven recovery path. See recovery gates (not part of this repository) and [SECURITY.md](../SECURITY.md).

## License
Our own tools in `tools/` (Python and shell scripts, marked with an SPDX header) are GNU GPL v3 or later (see `LICENSE`). Everything else in this tree keeps its original license: `aosp-patches/` and `reference/` hold third-party (AOSP and other) material and are NOT covered by this notice; `private/`, device dumps and generated files are not published material.

