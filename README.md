<p align="center">
  <img src="docs/icon/ahu-stockmod.png" alt="AHU-StockMod icon" width="240">
</p>

<h1 align="center"><a href="https://github.com/ObscureNexus/AHU-StockMod">AHU-StockMod</a></h1>

<p align="center">Customize your Android head unit's stock firmware on a Linux PC, without a full Android build environment.</p>

<p align="center">
  <img alt="release v1.2-dev" src="https://img.shields.io/badge/release-v1.2--dev-5b2678">
  <img alt="licence GPL-3.0-or-later" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-5b2678">
  <img alt="platform Linux x86_64" src="https://img.shields.io/badge/platform-Linux%20x86__64-1d7a4d">
</p>

AHU-StockMod removes apps you don't need, adds your own, applies supported interface tweaks, and builds a signed `update.zip` from your manufacturer's stock package. A guided terminal interface walks you through it and the result is checked offline.

**[Download the latest release](https://github.com/ObscureNexus/AHU-StockMod/releases)** · Linux x86_64, Python 3.9 or newer · [Platforms](#platforms) · [Quick start](#quick-start) · [Documentation](#documentation)

![Review and Build screen, QCM6125](docs/screenshots/qcm_5_review.png)

<details>
<summary>More screenshots (QCM6125 and ROCO K706)</summary>

| Inputs | Remove apps |
|---|---|
| ![QCM6125 Inputs](docs/screenshots/qcm_1_inputs.png) | ![QCM6125 Debloat](docs/screenshots/qcm_2_debloat.png) |
| Package lists | Patches |
| ![QCM6125 package lists](docs/screenshots/qcm_3_package_lists.png) | ![QCM6125 Patches](docs/screenshots/qcm_4_patches.png) |

ROCO K706 (reference firmware QF001 Jitu2 16.10.2026; the install step has only been simulated):

| Inputs | Remove apps | Patches |
|---|---|---|
| ![K706 Inputs](docs/screenshots/k706_1_inputs.png) | ![K706 Debloat](docs/screenshots/k706_2_debloat.png) | ![K706 Patches](docs/screenshots/k706_3_patches.png) |
| Review and Build | Bootstrap | Install |
| ![K706 Review and Build](docs/screenshots/k706_4_review.png) | ![K706 Bootstrap](docs/screenshots/k706_5_bootstrap.png) | ![K706 Install](docs/screenshots/k706_6_install.png) |

</details>

## What you can change

- **Which apps stay.** Browse app sizes, available descriptions and risk ratings (**SAFE**, **FEATURE**, **RISK**, **REQUIRED**; `(?)` marks an educated guess), select single apps or whole groups such as Google services, telephony, NFC or cameras, and see the estimated space saving. Protection rules cover critical components (SystemUI, Settings, launcher, Bluetooth, radio, CAN, DSP, file picker); removing them needs an explicit confirmation.
- **The interface (QCM6125).** Recents grid and card spacing, larger navigation keys, a larger clock and Quick Settings, weekday or date next to the clock and network speed (CPU, RAM and temperature: v1.3, source only), the split-screen switch for displays where stock firmware disables it, and the Developer options tile in Settings.
- **Apps.** Your own APKs, the Vulcan launcher and HCT Tools (QCM6125); your own APKs preinstalled as system apps (K706, v1.3 source only).
- **Root.** Magisk with a patched boot image and root visible to apps (QCM6125); a very experimental Magisk boot image (K706, v1.3 source only).
- **The workflow.** One interface for both platforms: pick the package, choose apps and patches, review every change together, then watch a live build log. The output folder holds `update.zip`, `build.log` and `verify.json`.

The items marked *v1.3 source only* are not in the v1.2 download; they are part of the upcoming v1.3, built and checked offline and not tried on a unit.

QCM6125 starts with several patches enabled, including Magisk; review the selected options before building (defaults are listed in the [platform guide](docs/QCM6125.md#patch-reference-and-defaults)). The manufacturer's original file and the MCU firmware are never changed.

## Platforms

| | HCT QCM6125 | ROCO K706 / QF001 |
|---|---|---|
| Firmware | Android 13: XTRONS LF2 SC138 V2_13 (20260717) is the reference; XTRONS V1, Dasaita G13 and M.I.C. Android 13 are experimental | Android 10, UNISOC UIS7862S; reference QF001 Jitu2 16.10.2026 |
| Adjustments | App removal, interface patches, HCT Tools and Vulcan launcher | App removal with Universal Android Debloater hints; interface patches are not available |
| Own APKs | Offered through HCT Tools after the first boot; you choose | Preinstalled in `/system/app` (v1.3 source only) |
| Root and install | Magisk boot image; you install the package yourself from recovery | Magisk experimental (v1.3 source only); backup, bootstrap and install steps that write to the unit |
| Tested | v1.1 and v1.2 OTAs flashed on the reference unit; other profiles built offline only | Packages and recovery verified offline; installation simulated, not run on a unit |

The processor or the brand alone does not establish compatibility: check the firmware profile and device version for your unit. The exact test results are in the [test status](docs/TEST_STATUS.md).

**Before you install:** use matching firmware, keep your original package, and have a confirmed recovery. Offline checks do not guarantee that a unit boots. Read the [QCM6125 guide](docs/QCM6125.md) or the [K706 guide](docs/K706.md) with the [rescue instructions](RESCUE_K706.md) first.

## Quick start

You need Linux x86_64, Python 3.9 or newer, about 12 GiB of free disk space (details in the guides) and the original `update.zip` of your unit.

1. Download `ahu-stockmod-v1.2-dev.pyz` and its `.sha256` file from [Releases](https://github.com/ObscureNexus/AHU-StockMod/releases). The v1.2 bundle keeps `-dev` in its name.
2. Put both files and your `update.zip` in one folder.
3. Check the download, then start the tool:

```bash
sha256sum -c ahu-stockmod-v1.2-dev.pyz.sha256 &&
python3 ahu-stockmod-v1.2-dev.pyz
```

The tool starts only if the checksum reports `OK`. It recognises the platform from your `update.zip`, checks its dependencies, and guides you through the steps. Press `?` on any page for its keys.

## Documentation

| I want to… | Read |
|---|---|
| Build for QCM6125, see patches, defaults and requirements | [QCM6125 guide](docs/QCM6125.md) |
| Build or install on the K706, use own APKs and Magisk | [K706 guide](docs/K706.md) and [rescue instructions](RESCUE_K706.md) |
| See what has actually been tested | [Test status](docs/TEST_STATUS.md) |
| See what changed | [Changelog](CHANGELOG.md) |
| Use the command line or work on the source | [Command line and development](docs/QCM6125.md#command-line-and-development) |
| Check bundled components and licences | [Third-party notices](THIRD_PARTY.md) |

## About

GPL-3.0-or-later ([LICENSE](LICENSE)); the release bundle also contains third-party parts under their own licences ([THIRD_PARTY.md](THIRD_PARTY.md)). Maintained by [ObscureNexus](https://github.com/ObscureNexus), written with the help of Claude (Anthropic) and Codex (OpenAI), see [AUTHORS.md](AUTHORS.md). The project was formerly named QCM6125-BUILDER. Questions and bug reports: GitHub issues, or info@obscurenexus.com. Security: [SECURITY.md](../SECURITY.md).

*Android is a trademark of Google LLC. This project is not affiliated with Google or with any head-unit manufacturer.*
