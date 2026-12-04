# AHU-StockMod

**Edit and repackage the stock firmware of Android head units.** AHU = Android head unit. AHU-StockMod takes the manufacturer's own firmware package, lets you remove apps, apply patches, re-sign it and build a flashable package, and for supported units helps to install it. It is *not* a custom ROM built from source: everything is derived from the stock package you already have.

Formerly **QCM6125-BUILDER** (v1.0 and v1.1 were released under that name).

## Test status
| Area | State |
|---|---|
| QCM6125/HCT, v1.1 build (XTRONS LF2) | OTA flashed on a unit |
| v1.2 patches: SystemUI size, navigation bar size, Recents spacing, status-bar extras | tried on that unit as Magisk modules |
| Complete v1.2 OTA image | not flashed yet |
| Other QCM6125 brands and firmware | offline analysis and builds |
| ROCO K706 builder and bootstrap | verified offline |
| ROCO K706 install | run against a simulated unit only |

Details: [`docs/TEST_STATUS.md`](docs/TEST_STATUS.md).

## Screenshots
The guided interface (taken from v1.2; the layout follows the terminal size).

**HCT QCM6125** (XTRONS LF2 SC138 V2_13): Inputs, Debloat, package lists, Patches, Review & Build.

| | |
|---|---|
| ![QCM6125 Inputs](docs/screenshots/qcm_1_inputs.png) | ![QCM6125 Debloat](docs/screenshots/qcm_2_debloat.png) |
| ![QCM6125 package lists](docs/screenshots/qcm_3_package_lists.png) | ![QCM6125 Patches](docs/screenshots/qcm_4_patches.png) |
| ![QCM6125 Review and Build](docs/screenshots/qcm_5_review.png) | |

**ROCO K706** (QF001 Jitu2 version 16.10.2026): Inputs, Debloat, Patches, Review & Build, Bootstrap, Install.

| | |
|---|---|
| ![K706 Inputs](docs/screenshots/k706_1_inputs.png) | ![K706 Debloat](docs/screenshots/k706_2_debloat.png) |
| ![K706 Patches](docs/screenshots/k706_3_patches.png) | ![K706 Review and Build](docs/screenshots/k706_4_review.png) |
| ![K706 Bootstrap](docs/screenshots/k706_5_bootstrap.png) | ![K706 Install](docs/screenshots/k706_6_install.png) |

## Supported platforms

| Platform | Package type | State |
|---|---|---|
| **HCT QCM6125** (XTRONS, Dasaita, M.I.C.; Qualcomm QCM6125, Snapdragon 665 class, Android 13) | A/B full OTA (`payload.bin`) | XTRONS LF2 SC138 V2_13: supported build profile. Other brands/versions: experimental or analysis only. |
| **ROCO K706** (QF001, UNISOC UIS7862S, Android 10) | block OTA (`new.dat.br`, dynamic partitions) | Reference package: **QF001 Jitu2 version 16.10.2026** (build `ROCO/K706/K706:10/QP1A.190711.020/55446`). Packages and bootstrap are built and verified offline; the Install step has run against a simulated unit. |

More platforms can be added as backends (`ahu_stockmod/` for the common code, `ahu_stockmod/roco/` as an example).

## What it does
- **Reads** a stock `update.zip` and judges it for your unit (brand, firmware generation, layout).
- **Debloats** with protection rules (critical apps need an explicit confirmation) and risk hints; for the K706 with the Universal Android Debloater list.
- **Patches** (QCM6125): the v1.1 set is on by default (Recents grid, overview scaling, settings dev tile, Vulcan launcher, HCT tools, root visible to apps, Magisk boot); the v1.2 additions are off by default (split-screen gate, SystemUI size, navigation bar size, Recents spacing, status-bar date and network speed). Patches made from a stock APK are applied only if the stock APK is byte-identical.
- **Builds** a signed package and **verifies** it offline (structure, signature, hashes, verified-boot chain).
- **ROCO K706 only:** builds our own *bootstrap* (recovery + vbmeta that trust your signing key), reads the unit over ADB (read-only), backs up the unit's own partitions, pushes the package and starts the install. This is the only place where the tool writes to a unit; every action is confirmed separately.
- Never touches the MCU. Never changes the stock firmware file.

## Quick start
Download: [Releases](https://github.com/ObscureNexus/AHU-StockMod/releases) (`ahu-stockmod-v1.2-dev.pyz` and its `.sha256`).

Requirements: Linux x86_64 (glibc >= 2.17), Python >= 3.9 with `curses`, `lzma`, `bz2`; `e2fsprogs`; Java >= 11; about 12 GiB free disk space. For the K706 also `brotli`, `openssl`, and `adb` for the unit.

```
mkdir ~/stockmod && cd ~/stockmod
cp .../ahu-stockmod-v1.2-dev.pyz .        # from the Releases page (link below); check its SHA-256
cp .../update.zip .                       # your manufacturer's stock package
python3 ahu-stockmod-v1.2-dev.pyz         # starts the guided interface
```
The single-file bundle carries its helper files and unpacks them once (about 215 MB) to `~/.cache/ahu-stockmod/` (`AHU_STOCKMOD_CACHE` overrides it). The **package next to the tool decides the platform**: an A/B package gives the four QCM6125 steps, a K706 block OTA gives six steps.

| QCM6125 steps | ROCO K706 steps |
|---|---|
| Inputs, Debloat, Patches, Review & Build | Inputs, Debloat, Patches (off), Review & Build, Bootstrap, Install |

`[c]` on the start page cleans cache and temporary files, `[l]` shows the license status of everything shipped.

The examples below call the bundle as `python3 ahu-stockmod-v1.2-dev.pyz`. From a source checkout the wrapper `./ahu-stockmod` does the same.

## Command line
```
python3 ahu-stockmod-v1.2-dev.pyz                              # guided interface
python3 ahu-stockmod-v1.2-dev.pyz analyze UPDATE.zip           # what is this package, is it for my unit? (A/B)
python3 ahu-stockmod-v1.2-dev.pyz extract|check|plan|build ... # QCM6125 pipeline, see docs/QCM6125.md
python3 ahu-stockmod-v1.2-dev.pyz roco-analyze|roco-verify|roco-debloat|roco-build|roco-bootstrap|roco-keys ...   # ROCO K706, offline
python3 ahu-stockmod-v1.2-dev.pyz roco-pull|roco-backup|roco-push                                                  # ROCO K706, talks to a unit
python3 ahu-stockmod-v1.2-dev.pyz licenses                     # license status of the shipped material
```
`--help` and `<command> --help` list the options.

## Safety
- **Keep the original `update.zip` and a rescue route.** For the K706 read [`RESCUE_K706.md`](RESCUE_K706.md) first; for QCM6125 units keep the stock package for the USB-stick recovery (see [`docs/hct-analysis/HCT_RECOVERY_ENTRY.md`](docs/hct-analysis/HCT_RECOVERY_ENTRY.md)).
- **Back up your keys.** The K706 package is signed with keys the tool creates for you (`~/.config/ahu-stockmod/keys`). A unit flashed with our recovery trusts only these keys: `python3 ahu-stockmod-v1.2-dev.pyz roco-keys --backup <folder on another disk> --encrypt`. Never publish them.
- **The K706 package scope defaults to `safe`:** no bootloader, TEE or device-tree writes (only `--scope full` writes them). `safe` still replaces the system images, `boot` and `vbmeta`, so a failed install can leave the unit unbootable until it is rescued ([`docs/K706.md`](docs/K706.md)).
- **Do not reboot a K706 normally between the bootstrap and the update:** the stock system restores the factory recovery at every normal boot.

## Documents
| File | Content |
|---|---|
| [`CHANGELOG.md`](CHANGELOG.md) | what is new in 1.2 |
| [`docs/TEST_STATUS.md`](docs/TEST_STATUS.md) | verified test state per platform and feature |
| [`docs/QCM6125.md`](docs/QCM6125.md) | the QCM6125 platform in detail (TUI steps, protection rules, firmware profiles) |
| [`docs/K706.md`](docs/K706.md) | the ROCO K706 platform in detail |
| [`RESCUE_K706.md`](RESCUE_K706.md) | way back if a K706 flash goes wrong |
| [`CHANGES_V1.2.md`](CHANGES_V1.2.md) | chronological development journal of 1.2 (German and English) |
| [`SECURITY.md`](SECURITY.md) | reporting problems |
| [`TEST_K706_GERAET.md`](TEST_K706_GERAET.md), [`TEST_V1.2_GERAET.md`](TEST_V1.2_GERAET.md) | device test guides (German) |
| [`docs/hct-analysis/`](docs/hct-analysis) | analysis notes of the HCT firmware (German) |
| [`THIRD_PARTY.md`](THIRD_PARTY.md) | third-party material and its licenses |
| [`HELPER_FILES.md`](HELPER_FILES.md) | helper files the program needs when run from source |

## Building from source
The bundle is built with `python3 -I tools/make_bundle.py` and needs the helper files listed in [`HELPER_FILES.md`](HELPER_FILES.md) (AOSP tools, test keys; they are not in this repository). The K706 commands need only the AOSP tools in `host-tools/`. `tools/export_repo.py` creates the clean repository folder from a working tree.

## Credits
Maintainer: [ObscureNexus](https://github.com/ObscureNexus). Written with the help of the AI coding assistants Claude (Anthropic) and Codex (OpenAI); see [`AUTHORS.md`](AUTHORS.md).

## Contact
Issues and pull requests on GitHub, or info@obscurenexus.com. Project site: [obscurenexus.com](https://www.obscurenexus.com).

## License
GNU General Public License v3 or later, see [`LICENSE`](LICENSE). Bundled and third-party material (AOSP tools under Apache-2.0/MIT, the Universal Android Debloater list under GPL-3.0, Magisk under GPL-3.0, the Vulcan launcher under MIT, the status-bar patch files, derived from the HCT SystemUI, whose redistribution rights are not checked) is listed in [`THIRD_PARTY.md`](THIRD_PARTY.md) and shown by the `licenses` command.

*Android is a trademark of Google LLC. This project is not affiliated with Google or with any head-unit manufacturer.*
