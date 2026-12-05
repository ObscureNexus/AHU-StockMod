# AHU-StockMod

**Customize your Android head unit's stock firmware — without a full Android build environment.**

Remove unwanted apps, add your own APKs and choose optional interface tweaks through a guided terminal interface. AHU-StockMod builds a signed `update.zip` from your manufacturer's stock firmware and checks the result offline. It runs locally on Linux.

**Development release:** a v1.1 build has been flashed successfully on one XTRONS LF2 unit. Selected v1.2 patches have been tested as Magisk modules, but the complete v1.2 OTA has not been flashed. Other firmware profiles are experimental; K706 installation has only been simulated. See the [test status](docs/TEST_STATUS.md) for details.

[Download](https://github.com/ObscureNexus/AHU-StockMod/releases) · [Quick start](#quick-start) · [Compatibility](#compatibility) · [Documentation](#documentation)

## What you can do

- **Remove unwanted preinstalled apps.** Protection rules and risk notes help you identify important components; removing critical apps requires explicit confirmation.
- **Add your own apps** to QCM6125 firmware so they are included in your update.
- **Choose interface tweaks on QCM6125:** a Recents grid, larger navigation buttons, Quick Settings and clock adjustments, status-bar date and network speed, and more.
- **Build and check your update.** The tool checks the partition size budget, signatures, partition hashes and Android Verified Boot (AVB) chain offline.
- **Prepare K706 updates and installation.** An experimental workflow creates a modified recovery, backs up the unit and starts installation, with separate confirmations for device writes.

The original firmware file and MCU firmware are left unchanged. QCM6125 builds run entirely on your PC; you install the resulting package yourself. Only the K706 workflow includes actions that write to a unit.

## A guided interface

Select your firmware, choose apps and patches, then review the changes before building. The interface adapts to your terminal size.

![QCM6125 Review and Build screen](docs/screenshots/qcm_5_review.png)

<details>
<summary>More QCM6125 screenshots</summary>

Reference firmware: XTRONS LF2 SC138 V2_13.

| Inputs | Remove apps |
|---|---|
| ![QCM6125 Inputs](docs/screenshots/qcm_1_inputs.png) | ![QCM6125 Debloat](docs/screenshots/qcm_2_debloat.png) |
| Package lists | Patches |
| ![QCM6125 package lists](docs/screenshots/qcm_3_package_lists.png) | ![QCM6125 Patches](docs/screenshots/qcm_4_patches.png) |

</details>

<details>
<summary>ROCO K706 screenshots</summary>

Reference firmware: QF001 Jitu2 version 16.10.2026. Device installation has only been simulated.

| Inputs | Remove apps |
|---|---|
| ![K706 Inputs](docs/screenshots/k706_1_inputs.png) | ![K706 Debloat](docs/screenshots/k706_2_debloat.png) |
| Patches | Review and Build |
| ![K706 Patches](docs/screenshots/k706_3_patches.png) | ![K706 Review and Build](docs/screenshots/k706_4_review.png) |
| Bootstrap | Install |
| ![K706 Bootstrap](docs/screenshots/k706_5_bootstrap.png) | ![K706 Install](docs/screenshots/k706_6_install.png) |

</details>

## Compatibility

| Platform | Firmware | Support level |
|---|---|---|
| **HCT QCM6125** — selected XTRONS, Dasaita and M.I.C. units | Android 13 | XTRONS LF2 SC138 V2_13 (20260717): reference build tested on one unit. Other profiles are experimental or analysis only. |
| **ROCO K706 / QF001** — UNISOC UIS7862S | Android 10 | Reference package: QF001 Jitu2 version 16.10.2026. Builds and modified recovery verified offline; installation untested on hardware. |

**The processor or brand alone does not establish compatibility.** Check the firmware profile, generation and layout for your unit before building. See the [QCM6125 guide](docs/QCM6125.md) or [K706 guide](docs/K706.md).

AHU stands for Android head unit. The project was formerly named **QCM6125-BUILDER** (v1.0 and v1.1). It modifies existing stock firmware; it does not compile Android from source.

## Quick start

You need a **Linux x86_64 PC**, **Python 3.9 or newer** and about **12 GiB of free disk space**, plus the original firmware package for your unit.

1. Download `ahu-stockmod-v1.2-dev.pyz` and its `.sha256` file from [Releases](https://github.com/ObscureNexus/AHU-StockMod/releases).
2. Put both files and your manufacturer's original `update.zip` in the same folder.
3. Open a terminal in that folder, check the download and start the tool:

```bash
sha256sum -c ahu-stockmod-v1.2-dev.pyz.sha256
python3 ahu-stockmod-v1.2-dev.pyz
```

Continue only if the checksum reports `OK`. The guided interface checks dependencies and shows missing tools with installation hints. It detects the platform from your `update.zip`, then guides you through selecting apps, choosing patches and reviewing your build.

**Building creates a package on your PC.** Before installing it on a unit, read [Before flashing](#before-flashing) and the guide for your platform.

<details>
<summary>System requirements and bundled tools</summary>

- Linux x86_64 with glibc 2.17 or newer. ARM and Alpine/musl are not supported.
- Python 3.9 or newer with `curses`, `lzma` and `bz2` support.
- `e2fsprogs` and Java 11 or newer.
- For K706: `brotli`, `openssl`, and `adb` for device operations.
- About 12 GiB of free disk space for firmware extraction and building.

The bundle includes the Android helper tools; a full Android source checkout or build environment is not required. On first use, it extracts about 215 MB of helper files to `~/.cache/ahu-stockmod/`. Set `AHU_STOCKMOD_CACHE` to use another cache location.

On the start page, `[c]` cleans cache and temporary files, and `[l]` shows the licenses of bundled components.

</details>

<details>
<summary>Patch defaults</summary>

For QCM6125, the existing v1.1 features are enabled by default: Recents grid, overview scaling, a developer-settings tile, Vulcan launcher, HCT tools, root visibility for apps and Magisk boot.

The v1.2 additions are disabled by default, including the split-screen gate, SystemUI size, navigation bar size, Recents spacing and status-bar extras. Review the selected patches before building. APK patches are applied only when the original APK matches the version they were prepared for.

K706 patches are disabled; adding your own apps to K706 firmware is not implemented.

</details>

## Before flashing

**Keep your original firmware and a confirmed recovery method.** Offline verification checks package integrity; it does not guarantee that your bootloader accepts the package or that the unit boots successfully.

For QCM6125, read the [platform guide](docs/QCM6125.md) and [USB-stick recovery notes](docs/hct-analysis/HCT_RECOVERY_ENTRY.md). The successful reference test covers one unlocked XTRONS LF2 unit.

For K706, read the [platform guide](docs/K706.md) and [rescue instructions](RESCUE_K706.md) before any device writes:

- **Back up the unit and your signing keys.** Keep the keys for future custom updates accepted by your modified recovery. The recovery also retains the manufacturer's certificate. Key backup instructions are in the [K706 guide](docs/K706.md).
- **The default `safe` scope still writes system images, `boot` and `vbmeta`.** A failed installation can leave the unit unable to boot. Bootloader, TEE and device-tree writes are excluded from this scope.
- **Do not reboot normally between installing the bootstrap and the update.** The stock system restores the factory recovery during a normal boot.

## Documentation

| I want to… | Read |
|---|---|
| Check supported QCM6125 firmware, patches and build options | [QCM6125 guide](docs/QCM6125.md) |
| Build or install a K706 update | [K706 guide](docs/K706.md) |
| See what has actually been tested | [Test status](docs/TEST_STATUS.md) |
| See what changed in v1.2 | [Changelog](CHANGELOG.md) |
| Prepare for K706 recovery | [Rescue instructions](RESCUE_K706.md) |
| Report a security issue | [Security policy](SECURITY.md) |
| Check bundled components and redistribution limitations | [Third-party notices](THIRD_PARTY.md) |

<details>
<summary>Command line and developer resources</summary>

The same bundle also provides command-line tools. Start with:

```bash
python3 ahu-stockmod-v1.2-dev.pyz --help
python3 ahu-stockmod-v1.2-dev.pyz analyze update.zip
python3 ahu-stockmod-v1.2-dev.pyz build --help
python3 ahu-stockmod-v1.2-dev.pyz roco-build --help
python3 ahu-stockmod-v1.2-dev.pyz licenses
```

`analyze` is for QCM6125 A/B packages; use `roco-analyze` for K706. Each command accepts `--help`. Full workflows are covered in the platform guides.

From a source checkout, use `./ahu-stockmod` instead of `python3 ahu-stockmod-v1.2-dev.pyz`. Source use requires the external assets listed in [HELPER_FILES.md](HELPER_FILES.md); they are not included in this repository. Build the bundle with `python3 -I tools/make_bundle.py`. The working-tree export script, `tools/export_repo.py`, creates a clean repository folder.

Additional resources:

- Development journals: [CHANGES_V1.2.md](CHANGES_V1.2.md) (v1.2, closed) and [CHANGES_V1.3.md](CHANGES_V1.3.md) (v1.3, in work) — chronological notes in German and English.
- [QCM6125 device test guide](TEST_V1.2_GERAET.md) and [K706 device test guide](TEST_K706_GERAET.md) — German.
- [HCT firmware analysis](docs/hct-analysis/) — German.
- Additional platforms can be implemented as backends; see `ahu_stockmod/roco/` for an example.

</details>

## Credits and contact

Maintained by [ObscureNexus](https://github.com/ObscureNexus). Written with the help of Claude (Anthropic) and Codex (OpenAI); see [AUTHORS.md](AUTHORS.md).

Questions, bug reports and contributions are welcome through GitHub issues and pull requests. Contact: info@obscurenexus.com · [Project website](https://www.obscurenexus.com).

## License

The project's own code is licensed under the [GNU General Public License v3 or later](LICENSE).

The release bundle also contains third-party tools, apps and firmware-derived material with separate licenses and redistribution limitations. Redistribution rights for the patched manufacturer apps have not been verified. See [THIRD_PARTY.md](THIRD_PARTY.md) or run the `licenses` command for details.

*Android is a trademark of Google LLC. This project is not affiliated with Google or with any head-unit manufacturer.*
