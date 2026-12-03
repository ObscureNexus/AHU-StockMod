# AHU-StockMod

**Edit and repackage the stock firmware of Android head units.** AHU = Android head unit. AHU-StockMod takes the manufacturer's own firmware package, lets you remove apps, apply patches, re-sign it and build a flashable package, and for supported units helps to install it. It is *not* a custom ROM built from source: everything is derived from the stock package you already have.

Formerly **QCM6125-BUILDER** (v1.0 and v1.1 were released under that name).

> **Status: experimental.** Only the v1.1 build for one XTRONS LF2 unit has been flashed on a real device. Four v1.2 patches (SystemUI size, navigation bar size, Recents spacing, status-bar clock/traffic) were also tried on that unit as Magisk modules, see CHANGES_V1.2.md. Everything else (other brands, the other v1.2 features, the whole ROCO K706 platform) was built and checked offline only. Read [Safety](#safety) before you flash anything.

## Supported platforms

| Platform | Package type | State |
|---|---|---|
| **HCT QCM6125** (XTRONS, Dasaita, M.I.C.; Qualcomm QCM6125, Snapdragon 665 class, Android 13) | A/B full OTA (`payload.bin`) | XTRONS LF2 SC138 V2_13: supported build profile (v1.1 tried on a unit). Other brands/versions: experimental or analysis only. |
| **ROCO K706** (QF001, UNISOC UIS7862S, Android 10) | block OTA (`new.dat.br`, dynamic partitions) | In development. Packages and bootstrap are built and verified offline; the Install step has only run against a simulated unit. |

More platforms can be added as backends (`ahu_stockmod/` for the common code, `ahu_stockmod/roco/` as an example).

## What it does
- **Reads** a stock `update.zip` and judges it for your unit (brand, firmware generation, layout).
- **Debloats** with protection rules (critical apps need an explicit confirmation) and risk hints; for the K706 with the Universal Android Debloater list.
- **Patches** (QCM6125, all off by default): launcher grid, split-screen gate, SystemUI size, Recents spacing, status-bar date and network speed. Patches are applied only if the stock APK is byte-identical to the one they were made for.
- **Builds** a signed package and **verifies** it offline (structure, signature, hashes, verified-boot chain).
- **ROCO K706 only:** builds our own *bootstrap* (recovery + vbmeta that trust your signing key), reads the unit over ADB (read-only), backs up the unit's own partitions, pushes the package and starts the install. This is the only place where the tool writes to a unit; every action is confirmed separately.
- Never touches the MCU. Never changes the stock firmware file.

## Quick start
Requirements: Linux x86_64 (glibc >= 2.17), Python >= 3.9 with `curses`, `lzma`, `bz2`; `e2fsprogs`; Java >= 11; about 12 GiB free disk space. For the K706 also `brotli`, `openssl`, and `adb` for the unit.

```
mkdir ~/stockmod && cd ~/stockmod
cp .../ahu-stockmod-v1.2-dev.pyz .        # from the Releases page; check its SHA-256
cp .../update.zip .                       # your manufacturer's stock package
python3 ahu-stockmod-v1.2-dev.pyz         # starts the guided interface
```
The single-file bundle carries its helper files and unpacks them once (about 370 MB) to `~/.cache/ahu-stockmod/` (`AHU_STOCKMOD_CACHE` overrides it). The **package next to the tool decides the platform**: an A/B package gives the four QCM6125 steps, a K706 block OTA gives six steps.

| QCM6125 steps | ROCO K706 steps |
|---|---|
| Inputs, Debloat, Patches, Review & Build | Inputs, Debloat, Patches (off), Review & Build, Bootstrap, Install |

`[c]` on the start page cleans cache and temporary files, `[l]` shows the license status of everything shipped.

## Command line
```
ahu-stockmod                              # guided interface
ahu-stockmod analyze UPDATE.zip           # what is this package, is it for my unit? (A/B)
ahu-stockmod extract|check|plan|build ... # QCM6125 pipeline, see docs/QCM6125.md
ahu-stockmod roco-analyze|roco-verify|roco-debloat|roco-build|roco-bootstrap|roco-keys ...   # ROCO K706, offline
ahu-stockmod roco-pull|roco-backup|roco-push                                                  # ROCO K706, talks to a unit
ahu-stockmod licenses                     # license status of the shipped material
```
`ahu-stockmod --help` and `ahu-stockmod <command> --help` list the options.

## Safety
- **Keep the original `update.zip` and a rescue route.** For the K706 read [`RESCUE_K706.md`](RESCUE_K706.md) first; for QCM6125 units keep the stock package for the USB-stick recovery (see [`docs/hct-analysis/HCT_RECOVERY_ENTRY.md`](docs/hct-analysis/HCT_RECOVERY_ENTRY.md)).
- **Back up your keys.** The K706 package is signed with keys the tool creates for you (`~/.config/ahu-stockmod/keys`). A unit flashed with our recovery trusts only these keys: `ahu-stockmod roco-keys --backup <folder on another disk> --encrypt`. Never publish them.
- **The package scope defaults to `safe`:** no bootloader, TEE or device-tree writes (the stock package writes them; only `--scope full` does).
- **Do not reboot a K706 normally between the bootstrap and the update:** the stock system restores the factory recovery at every normal boot.
- Features marked experimental are exactly that. Nothing here is a promise that a unit boots.

## Documents
| File | Content |
|---|---|
| [`CHANGES_V1.2.md`](CHANGES_V1.2.md) | what is new in 1.2: patches, the K706 platform, install step, license and rename notes |
| [`docs/QCM6125.md`](docs/QCM6125.md) | the QCM6125 platform in detail (TUI steps, protection rules, firmware profiles) |
| [`RESCUE_K706.md`](RESCUE_K706.md) | way back if a K706 flash goes wrong |
| [`TEST_K706_GERAET.md`](TEST_K706_GERAET.md), [`TEST_V1.2_GERAET.md`](TEST_V1.2_GERAET.md) | device test guides (German) |
| [`docs/hct-analysis/`](docs/hct-analysis) | analysis notes of the HCT firmware (German) |
| [`THIRD_PARTY.md`](THIRD_PARTY.md) | third-party material and its licenses |
| [`HELPER_FILES.md`](HELPER_FILES.md) | helper files the program needs when run from source |

## Building from source
The bundle is built with `python3 -I tools/make_bundle.py` and needs the helper files listed in [`HELPER_FILES.md`](HELPER_FILES.md) (AOSP tools, test keys; they are not in this repository). The K706 commands need only the AOSP tools in `host-tools/`. `tools/export_repo.py` creates the clean repository folder from a working tree.

## License
GNU General Public License v3 or later, see [`LICENSE`](LICENSE). Bundled and third-party material (AOSP tools under Apache-2.0/MIT, the Universal Android Debloater list under GPL-3.0, Magisk under GPL-3.0, the Vulcan launcher under MIT, patched manufacturer apps whose redistribution rights are not checked) is listed in [`THIRD_PARTY.md`](THIRD_PARTY.md) and shown by `ahu-stockmod licenses`.

*Android is a trademark of Google LLC. This project is not affiliated with Google or with any head-unit manufacturer.*
