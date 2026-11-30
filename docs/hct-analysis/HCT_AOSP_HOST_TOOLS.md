# AOSP Android 14 host-tool validation

- Decision: **PASS**.
- Build: **AP2A.240805.005.S4**, Android **14** / SDK **34**, codename **REL**.
- Security patch: **2024-08-05**; platform SELinux version: **202404**.
- Scope: host tools only; no Android image was built and no device was written.

| Tool | Size | SHA-256 | Smoke test |
|---|---:|---|---|
| `checkvintf` | 6866736 | `b2481a63798bef8f462900c547d495e32b558868f790d87f338d7ebc79217d87` | `/mnt/backup/AHU/out/aosp-14.0.0_r75-host-tools-ap2a/host/linux-x86/bin/checkvintf: check VINTF metadata.` |
| `assemble_vintf` | 1059104 | `8d07f9e5c1cb34dcfae9d23e66b3083800f3d192eea110b52fb7805e1e13839a` | `assemble_vintf: Checks if a given manifest / matrix file is valid and ` |
| `secilc` | 1319296 | `5e1b6b669ed0f43d45ecdb3f19dcff748c8a4aeec0e64722cb2690aa4a7c0d3c` | `Usage: /mnt/backup/AHU/out/aosp-14.0.0_r75-host-tools-ap2a/host/linux-x86/bin/secilc [OPTION]... FILE...` |
| `avbtool` | 28556699 | `8d0b0a80402e13918b21769715205bbe4f868931137c06a5d25f4364863c412d` | `avbtool 1.3.0` |
