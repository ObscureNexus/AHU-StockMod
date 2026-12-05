# AHU-StockMod

**Customize your Android head unit's stock firmware — without a full Android build environment.**

Remove unwanted apps, add your own APKs and choose optional interface tweaks through a guided terminal interface. AHU-StockMod builds a signed `update.zip` from your manufacturer's stock firmware and checks the result offline. It runs locally on Linux.

[Download](https://github.com/ObscureNexus/AHU-StockMod/releases) · [Quick start](#quick-start) · [Compatibility](#compatibility) · [Documentation](#documentation)

## Highlights

- **Choose what stays in your firmware.** Review app descriptions, sizes and risk ratings, select individual apps or whole groups, and see estimated space savings before building.
- **Customise the QCM6125 interface.** Change the Recents layout, navigation buttons, Quick Settings and status-bar clock; add network-speed information or a replacement launcher.
- **Bring your own apps and root options.** QCM6125: APKs offered through HCT Tools and Magisk root. K706: APKs preinstalled as system apps and, very experimentally, a Magisk boot image.
- **Build from your own stock package.** Firmware-profile checks, partition size limits and offline verification are part of the workflow. Android helper tools are bundled.
- **Use one interface for two platforms.** QCM6125 builds run on your PC; K706 also offers an experimental backup and installation workflow.

The original firmware file and MCU firmware are left unchanged. QCM6125 builds run entirely on your PC; you install the resulting package yourself. Only the K706 workflow includes actions that write to a unit.

### Remove unwanted apps with context

Browse app descriptions, disk usage and risk ratings: **SAFE**, **FEATURE**, **RISK** and **REQUIRED**. Entries based on an educated guess are marked `(?)`. Group selections cover Google apps and services, telephony/SIM, NFC, multimedia, cameras, utilities, factory tools and optional hardware such as TPMS, TV tuners and DVD players.

Protection rules flag core components such as SystemUI, Settings, the launcher, Bluetooth, radio, CAN services, DSP/amplifier setup and the system file picker. Removing critical apps requires explicit confirmation. Per-app notes explain dependencies and potential side effects; important apps may also have suggested alternatives. Customer apps from supported brands are mapped to their LF2 counterparts for descriptions and protection rules.

### Choose interface patches on QCM6125

| Feature | What you can change |
|---|---|
| Recents grid | Use a grid instead of one large card; choose whether to keep the large main tile and show the close-all button. |
| Overview scale and card spacing | Adjust the overview scale and choose `roomy` or `tight` card spacing. |
| Navigation buttons | Increase button width from 80 to 120 dp and icon size from 32 to 44 dp. |
| Clock and Quick Settings | Enlarge the clock from 14 to 22 sp, use three Quick Settings columns and larger tiles; select clock, Quick Settings or combined presets. |
| Status-bar extras | Show the weekday or date alongside the clock, download/upload speeds, or a combination. |
| Split-screen gate | Enable the HCT split-screen flag on displays where stock firmware disables it. It makes no difference where the flag is already enabled. |
| Developer settings | Keep the Developer options tile visible in Settings. |

The Recents grid and Settings patches are applied to your own stock APKs during the build rather than supplied as modified manufacturer APKs. The tool checks the original APKs against supported versions before applying patches. Availability depends on your firmware; see the [QCM6125 guide](docs/QCM6125.md) for variants and the [test status](docs/TEST_STATUS.md) for individual test results.

### Add apps, a launcher and Magisk on QCM6125

- **Your own APKs:** place them next to the tool. It reads their package information, checks native-code compatibility with arm64 and includes the selected files in your update. HCT Tools offers them for installation after the first boot; you choose which apps to install.
- **Vulcan launcher:** include a replacement home screen as part of your build.
- **HCT Tools:** include the app installer and an English guide to the HCT firmware findings.
- **Magisk root:** build with a Magisk-patched boot image and optionally include the Magisk app. A separate patch makes root discoverable by apps such as Shizuku through `/system/xbin/su`. For experimental firmware profiles, the boot image is generated from that firmware's own stock boot image.

### Review the build and its checks

The tool identifies your firmware package and compares it with the selected brand and device version. Experimental profiles require confirmation. Before building, review your app removals, additions, patches and warnings together; a live log then shows progress.

The build enforces the dynamic-partition group limit from the stock package, verifies signatures, partition hashes and the Android Verified Boot (AVB) chain offline, and reads back files written into QCM6125 images to compare their contents. Each successful build leaves `update.zip`, `build.log` and `verify.json` in its output folder. Command-line tools are also available for analysis, planning and building.

### Build K706 packages and prepare installation

The K706 workflow supports app removal with Universal Android Debloater hints and protection rules, signing packages with your own keys, and offline verification. It can read the stock recovery and vbmeta over ADB, create a modified recovery, back up the unit's partitions, transfer the update and start installation. Device writes require separate confirmations; the signing-key vault supports backup and optional encryption.

Package building and bootstrap creation have been checked offline. Device operations have only been simulated. The QCM6125 interface patches are not available for K706. **Your own APKs** next to the tool are preinstalled in `/system/app` (Android 10 / SDK 29 required, no split APKs, free space in the system image needed), and **Magisk** can be added as a patched boot image signed with your key (very experimental, never tried on a unit: build and flash the plain ROM first). Both are read back and verified like the QCM6125 builds: every written file is compared with its source in the image and again in the finished package, and the boot image and the verified-boot chain are checked. See the [K706 guide](docs/K706.md) for the workflow and installation requirements.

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
| **HCT QCM6125** — selected XTRONS, Dasaita and M.I.C. units | Android 13 | v1.1 and v1.2 OTAs successfully flashed on the XTRONS LF2 SC138 V2_13 (20260717) reference unit. Other profiles are experimental or analysis only. |
| **ROCO K706 / QF001** — UNISOC UIS7862S | Android 10 | Reference package: QF001 Jitu2 version 16.10.2026. Builds and modified recovery verified offline; installation untested on hardware. |

**The processor or brand alone does not establish compatibility.** Check the firmware profile, generation and layout for your unit before building. See the [QCM6125 guide](docs/QCM6125.md) or [K706 guide](docs/K706.md).

AHU stands for Android head unit. The project was formerly named **QCM6125-BUILDER** (v1.0 and v1.1). It modifies existing stock firmware; it does not compile Android from source.

## Download

Get the latest release, downloadable bundle and checksums from the [GitHub download page](https://github.com/ObscureNexus/AHU-StockMod/releases).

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

The published v1.2 bundle retains `-dev` in its original filename; the test status above includes the subsequent successful OTA flash.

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

K706: the QCM6125 patches are disabled; own APKs and Magisk are optional and off until you switch them on in the Patches step (or `roco-build --apk FILE --magisk`).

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
