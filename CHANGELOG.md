# Changelog

## v1.3 (in work; a normal release, not a development version)

### Added
- **System readout** (`stats`, part of the status-bar extras): CPU load (from `/proc/stat`), used RAM (`/proc/meminfo`) and, when readable, the temperature (thermal zones) right of the clock, e.g. `C 23%  R 61%  48°C`; values the system does not let SystemUI read are shown as `--`. New variants `stats`, `netspeed_stats`, `day_time_stats`, `date_time_stats`, `day_time_netspeed_stats`, `date_time_netspeed_stats`, for the XTRONS V2 20260717 SystemUI only. Tried on an XTRONS V2 unit (`day_time_netspeed_stats`): CPU, RAM, temperature and traffic are shown. That unit runs SELinux permissive; SystemUI's domain is denied `/proc/stat` by policy, so on an enforcing system the readout most likely shows `--`. The other `*_stats` variants are built and checked offline only. Overlay variants `clock`, `qs_large` and `tight` and the status-bar variant `date_time` were tried on the same unit as well.

- **ROCO K706: own APKs and Magisk.** Own APKs next to the tool are preinstalled in `/system/app` (checks: Android 10 / SDK 29, no split APKs, arm64, free space in the system image); Magisk as a boot image patched from the package's own `boot.img` and signed with your AVB key (root vbmeta chain for `boot` named after your key). Both are off by default, in the Patches step and as `roco-build --apk FILE --magisk`. Checked like the QCM6125 builds: every written file read back from the image and again from the finished package, the boot image against the stock one, the verified-boot chain. Built and verified offline; never tried on a unit.
- The K706 TUI shows the usable own APKs on step 1, switches for Magisk and each APK on step 3, and the result in the review; `roco-verify --avb --own-apk FILE` checks that a file is in the system image of a finished package.
- K706 add-on catalogue (`config/k706_addons.json`): wDSP is recognised next to the tool (package and SHA-256) and described on step 3; BitPerfect Audio and QF Network Burst are listed as Magisk modules to install after the first boot (docs/K706.md). Nothing is shipped or downloaded.
- TUI: message line with a symbol per kind (✓ / ✗ / !), OK and info messages leave after 5 s, warnings and errors stay until the next key; `?` shows every key of the current page; empty lists say what to do; selected rows stay visible on monochrome terminals and with `NO_COLOR`. Colours are unchanged.

### Notes
- Everything under v1.2 below is closed; new work goes here.

## v1.2 (released as the pre-release `v1.2-dev`; closed)
Formerly QCM6125-BUILDER; the tool now handles more than one device family.

### Added: patches for QCM6125 / HCT firmware (all off by default)
- **SystemUI size** (`systemui_overlay`): status-bar clock 22 sp, Quick Settings 3 columns, 96 dp tiles, 18 sp text. Variants `clock`, `qs_large`, `qs_large_clock`.
- **Navigation bar size** (`navbar_overlay`): keys 120 dp (stock 80 dp), icons 44 dp (stock 32 dp).
- **Recents spacing** (`recents_spacing_overlay`): `roomy` (more air, bigger touch targets) or `tight` (more room for the cards).
- **Status-bar extras** (`statusbar_extras`): clock with weekday or date and a network-traffic readout (down/up per second). Variants `day_time`, `date_time`, `netspeed`, `day_time_netspeed`, `date_time_netspeed`. Applied only if the stock SystemUI APK matches (XTRONS V1/V2, Dasaita, M.I.C. Android 13).
- **Split-screen gate** (`split_screen_overlay`): sets `config_hct_supportsMultiWindow` so the Recents long-press split and the split button work on panels where stock has them off.
- Overlays carry values for every resource qualifier the stock APK uses and are signed with the key of their target.

### Added: ROCO K706 platform (UNISOC UIS7862S, Android 10, block OTA)
Reference firmware: QF001 Jitu2 version 16.10.2026.

- One interface: the `update.zip` decides the platform and the steps.
- Unpack/pack of `new.dat.br` + `transfer.list`, own signature, offline verification after every build (structure, transfer lists, signature, verified-boot chain).
- Debloat with Universal Android Debloater hints and protection rules.
- Bootstrap (own recovery + vbmeta) built from the unit's stock pair, readable over ADB (read-only).
- Install step: backup, push to `/data/QF/update.zip`, bootstrap flash, `reboot recovery`. Package scope `safe` (default), `minimal`, `full`.
- Per-user key vault (`~/.config/ahu-stockmod/keys`) with backup and optional AES-256.
- Patches and Magisk are off for this platform.

### Added: interface and project
- Key bar drops whole entries on narrow terminals; confirmations have their own key bar; no redrawing while idle.
- Brand and device version preset from an already extracted stock.
- Start page: clean config and cache; license status in the app (`licenses`, `[l]`).
- Renamed to AHU-StockMod; GPL-3.0-or-later; `THIRD_PARTY.md`; clean git repository and export tool.

### Fixed
- Status-bar patch: the patched `classes2.dex` had dex version 035 (stock 039), which crash-looped SystemUI on a unit. Now 039; all patch ZIPs corrected; the tool refuses a dex older than 039.
- K706: package scope, wipe flags, serial-number fallback and key-vault handling.

### Changed
- The Launcher3QuickStep (Recents grid) and HCT Settings (dev tile) patches are no longer shipped as prebuilt APKs: the tool applies them at build time to the stock APK of your own firmware (checked by SHA-256, same signing key as the stock app).

### Removed after testing
- Volume dialog size overlay and media volume steps: no effect on the HCT firmware.

### Known issue
- In about one of four boots SystemUI crashes once at startup (`translationZ = NaN`, stock notification code, also without these patches). It restarts by itself.

Test status per platform and feature: [`docs/TEST_STATUS.md`](docs/TEST_STATUS.md). Development journal: [`CHANGES_V1.2.md`](CHANGES_V1.2.md).
