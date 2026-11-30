# AHU-StockMod

**Edit and repackage the stock firmware of Android head units** (AHU = Android head unit): debloat, patch, re-sign, build a flashable package and, for supported units, install it. It works on the manufacturer's own firmware package; it is not a custom ROM built from source. Offline on your PC; the only step that writes to a unit is the explicit, confirmed Install step of the ROCO K706 flow.

Supported platforms: **HCT QCM6125** (XTRONS, Dasaita, M.I.C.; A/B full OTA, Android 13) and **ROCO K706** (UNISOC UIS7862S; block OTA, Android 10, experimental). More platforms can be added as backends.

Formerly **QCM6125-BUILDER** (versions 1.0 and 1.1 were released under that name). The commands, the Python package and the cache folder were renamed to `ahu-stockmod`, `ahu_stockmod` and `~/.cache/ahu-stockmod`; the old environment variable `QCM6125_CACHE` is still read.

*Android is a trademark of Google LLC. This project is not affiliated with Google or with any head-unit manufacturer.*

---


Tool that turns a stock `update.zip` (A/B full OTA) into a modified, signed OTA ZIP, driven by config files. Fully offline; for the QCM6125 platform it never writes to the device. The old pipeline (`../mod`, `../ota-mod`) stays untouched; output goes to `out/<profile>/` (folders inside `mod/` or `ota-mod/` are refused).

## Single file + guided TUI
`dist/ahu-stockmod.pyz` (about 128 MiB, built with `python3 -I tools/make_bundle.py`) contains the code and every helper file (avbtool, fec, aapt2, signapk, AOSP test keys, patched APKs, Magisk boot/vbmeta, Magisk app).
```
mkdir ~/rom && cd ~/rom
cp .../ahu-stockmod.pyz .   &&   cp .../update.zip .
cp extra-app.apk .            # optional: any extra APKs you want preinstalled
python3 ahu-stockmod.pyz   # starts the TUI (no command given)
```
On first start it unpacks the helper files (about 370 MB, once) to `~/.cache/ahu-stockmod/` (override with `AHU_STOCKMOD_CACHE`; if that is not writable: `./.ahu-stockmod/`); the extracted stock goes to `./stock/`, results to `./out/<profile>/`.

The TUI has four steps:
1. **Inputs** - finds `update.zip` in the same folder and extracts it (SHA-256 checked against the manifest); verifies the firmware (only LF2 SC138 V2_13 is accepted, otherwise *Next* is locked); checks **system dependencies** (Linux x86_64, Python modules, e2fsprogs, java, bundled binaries, free disk space) and prints the install command for Arch/Debian/Fedora/openSUSE. It also **detects extra APKs lying in the same folder** (package name via aapt2; invalid or non-arm64 APKs are flagged).
2. **Debloat** - grouped by stage with colored group bands, a pointer, a scrollbar and a boxed detail panel. Press `l` for **package lists** (presets): topic lists such as Telephony, SIM/eSIM, NFC, Google apps, Google services, head-unit multimedia, cameras, utilities, printing, wallpapers, Qualcomm telemetry, factory tools, backup, phone projection, and risk lists modelled after the Universal Android Debloater levels (Recommended / Advanced / Expert / Unsafe). `m` marks everything in a list for removal, `k` sets it back to keep. Presets never mark unsafe (U) apps or protected critical apps. The risk ratings in `config/app_info.json` are assigned by hand, **not** taken from the UAD database. Details: choose what to remove, grouped by stage A-E. Three columns: name, location in the image, and a short description of what the app does (from `config/app_info.json`; `(?)` marks guesses). `!!` marks CRITICAL apps, `!` marks important ones; the detail lines under the list show the full description and the protection note of the selected app.
3. **Patches** - switches/variants; your extra APKs appear here and can be switched off.
4. **Review & Build** - summary, warnings, save profile, build with a live log.

### Protection rules (`config/protect.json`)
- **Critical** (launcher, Launcher3QuickStep, System UI, Settings, HCT manager, CAN bus, PackageInstaller, PermissionController, network stack, Bluetooth stack, WebView, the only keyboard, core providers): marking one is allowed with a loud warning, but the **build is refused** until you confirm: in the review step press `c` (checkbox *I provide these apps another way*, e.g. your own launcher APK next to the file). The confirmation is stored per app name in the profile (`acknowledge_critical`) and is also honoured by the CLI; a newly marked critical app needs a new confirmation. Without confirmation `images`/`build` refuse. The launcher needs no confirmation when the replacement launcher (Vulcan) is enabled.
- **Important** (file manager, browser, maps, e-mail, gallery, clock/calendar/calculator, Play services, music, radio/Bluetooth phone, phone projection): the build is allowed, but the review lists **alternatives you should install** after flashing. If an alternative APK (matched by package name, e.g. Twig, Thorium, Organic Maps) is among the selected user apps, the warning turns into an *ok*.
Edit `protect.json` if you disagree with a rule.

## CLI
```
./ahu-stockmod extract UPDATE.zip DEST      # unpack update/ and extract all partitions
./ahu-stockmod check | plan                 # dependencies/inputs; removals, patches and protection report
./ahu-stockmod build [--from STEP]          # images > payload > verify > zip > sign > chain
./ahu-stockmod images|payload|verify|zip|sign|chain
```
Global options: `--stock --out --profile --patches --debloat --pipeline`. Extra-APK detection is a TUI feature; the CLI uses the APKs stored in the profile's patches file.

## Requirements and platform
Linux x86_64 with glibc >= 2.17 (Arch/CachyOS, Ubuntu 22.04+, Debian 11+, Fedora ...). Not supported: Alpine/musl, ARM. Python >= 3.9 with curses, lzma and bz2; e2fsprogs (debugfs, e2fsck, resize2fs, dumpe2fs); Java >= 11; about 12 GiB free disk space; the folder with the `.pyz` must be writable (about 370 MB helper-file cache plus stock and output). Every command that does real work (`build`, `images`, ... and the TUI) checks these first and stops with the install command for your distribution; `extract` only needs the Python modules. The TUI refuses to start on `TERM=dumb`/without a TTY and names the missing `curses` module instead of crashing.

## Output
The output folder `out/<profile>/` contains only **`update.zip`** (flash-ready, signed; the name recovery expects), **`build.log`** (full log incl. SHA-256 of the zip) and **`verify.json`** (payload verification report). Everything else (images, payload, unsigned zip, AVB chain links) is built in a temporary folder (`./.ahu-stockmod/tmp/<profile>/`) and deleted after a successful build; after a failed build it is kept there for inspection. CLI: `build --keep-work` keeps it. Starting a new build removes only these three files from the output folder.

## Size check
After the images are built (and again before the payload step) the builder checks the sum of the dynamic-group partitions (system, system_ext, product + the carried vendor) against the group size from the stock manifest (6140 MiB here) and refuses to continue if it is exceeded; it also warns above 97% and checks 4096-byte alignment. `./ahu-stockmod sizes` runs the check on existing images. Limits: the real super partition size is not stored in the payload, so the manifest's group size is the limit being enforced; and the check runs after the images are built, not while you are choosing apps.

## Configuration (`config/`)
`app_info.json` (description, category and risk per app), `presets.json` (package lists), `debloat.json` (one entry per app folder: stage + `remove`; default = v2c state), `patches.json` (switches), `profile.json` (overrides), `protect.json` (rules), `pipeline.json` (inputs and keys). The TUI saves profiles to `config/profiles/`.

## Verified (offline)
- `extract` logic: all 13 partitions from the stock `payload.bin` are byte-identical to `extracted-images/`.
- Default removal list equals the original pipeline (`tools/check_equivalence.py`: 21/19/22).
- Bundle + TUI in an empty folder: helper files unpack, update.zip is found and extracted, firmware and dependency checks pass, extra APKs are detected (valid one accepted and used as replacement for Chrome, invalid file flagged), all four steps navigate, profile saves.
- Protection: removing Launcher3QuickStep / the keyboard, or LF2Launcher3 without Vulcan, makes `images` refuse before doing any work; in the TUI *b* is refused with a red banner. Driven through a scripted pseudo-terminal, not by hand.

## Not verified
- **No full build** (`images` ... `chain`) has been run from the bundle or the TUI; those steps are carried over from the old pipeline but never ran in this form.
- Nothing is tested on the device; whether v2c boots is still open.
- User apps are no longer a fixed catalog: the only built-in app is the Magisk app; everything else is whatever APKs you put next to the file. The old `user-apps/catalog.tsv` is not used, so the default profile is not exactly v2c (which preinstalled eleven more apps).
- The Magisk boot/vbmeta are prebuilt inputs; the tool does not create them (template: `../qcm6125-hctgs-research/tools/magisk_patch_and_resign.sh`).
- Full OTAs only; AOSP test keys like the old pipeline. No switch yet for network ADB or `--focus-off` separate from the grid.

`tools/`: `scan_images.py`, `make_debloat_config.py` (one-time), `check_equivalence.py`, `make_bundle.py`.


## v1.1: firmware profiles and analysis (stage 1)
- `config/firmware.json` lists known firmware packages (identified by the `post-build` fingerprint in the OTA metadata) and the unit brands (XTRONS, Dasaita, M.I.C., Other HCT QCM6125). Only entries with `build_supported: true` can be built.
- The Inputs step asks for your unit's manufacturer (`[m]`), shows every `update.zip` next to the tool (`[z]` switches) and judges the selected package for your brand: **supported**, **experimental** (same HCT QCM6125 family, other brand/customer/device version) or **analysis only**. Extraction and the build stay limited to supported firmware.
- CLI: `ahu-stockmod analyze <update.zip> [--unit XTRONS]` prints the build, device version, partitions, dynamic-group limit and the verdict without extracting anything.
- CLI: `ahu-stockmod ingest <update.zip> --brand NAME --stock-dir <extracted folder> [--mcu FAMILY] [--write]` derives a firmware profile from the files (build, device version, customer id, /data layout, boot-firmware fingerprints, customer app prefix) and prints it; `--write` adds it to `config/firmware.json` (refuses duplicates). The MCU family cannot be read from the files and is passed with `--mcu`. A new profile is never marked build-supported.
- TUI: all geometry (margins, paddings, footer, content rectangle) comes from one layout model; nothing draws into the padding or the frame, and low terminals reduce the spacing step by step.
- Experimental builds for other firmware, a Magisk boot created from the firmware's own boot image, and an opt-in override of the HCT device-version check are **not implemented yet**. The MCU is never touched.
- The frozen v1.0 release is in `dist/release/ahu-stockmod-v1.0.pyz` (SHA-256 in the `.sha256` file next to it).

## v1.1: experimental builds for other firmware (stage 2)
- A build is possible for the supported firmware of your brand and, **experimentally**, for another firmware package made for the **same brand** (for example a Dasaita zst27 package on a Dasaita unit). Cross-brand builds stay refused. In the TUI an experimental firmware needs an explicit confirmation (`[x]` in the Inputs step); on the CLI `--experimental --unit <brand>`.
- `ahu_stockmod/magisk.py` creates the Magisk boot image from the firmware's own `boot.img` (follows Magisk's `boot_patch.sh`, `magiskboot` from the bundled Magisk APK) plus the matching AVB hash footer and a `vbmeta.img` (AOSP test key rsa4096, descriptors of boot/dtbo/recovery/vendor, chain to vbmeta_system). Checked against the prebuilt LF2 files: ramdisk file list, both ramdisk fstabs, kernel/dtb and the vbmeta structure are identical. The Magisk preinit device (the block device of `/metadata`) cannot be known offline; the value for non-XTRONS units is copied from XTRONS and is editable in the Review step (`[i]`).
- `ahu_stockmod/catalog.py` builds the app list from the extracted images: known apps keep their curated stage/default, customer variants (`ZST27*`, `HCTCarAmpSetup`, `HCTMovieMsm`) inherit description, risk and protection of their LF2 counterpart via `aliases` in `config/firmware.json`, everything else is stage F (not rated, kept).
- Patches made from the LF2 APKs (`launcher3qs`, `settings_dev_tile`) are only applied if the stock APK is byte-identical (`stock_apk` in `config/patches.json`); otherwise they are switched off and marked "n/a on this firmware". On the Dasaita V1 package both are off.
- Timestamp and vbmeta_system rollback index are read from the firmware itself.
- **M.I.C. (2026-11-26):** six Snapdragon 665 packages are profiled (Android 13 V1, V1 without MFI chip, V2, V2.1: experimental; Android 12 and 10: analysis only, `analysis_only` in `config/firmware.json`). The M.I.C. customer apps (`SYCH1Launcher2`, `HCT4*`, `SYCHRadio`, `HCT8AmpSetup`) are mapped to their LF2 counterparts. On the V2 package `launcher3qs` and `settings_dev_tile` switch off automatically (different stock APKs). Details: `HCT-Analysis/MIC_SNAPDRAGON665_ANALYSE.md`. Never flashed.
- Verified offline (2026-11-25): a Dasaita V1 package built end to end (images, payload, signature verification, AVB chain), 13 partitions, all checks passed. **Never flashed.**
- Not implemented: the opt-in override of the HCT device-version check (stage 3, only for an identical /data layout).

## v1.1: hybrid builds and the device-version override (stage 3)
- Your unit is described by **brand + device version** (Inputs step, `[m]`, `[v]`; CLI `--unit`, `--unit-version`). `config/firmware.json` maps every device version to its `/data` layout (XTRONS V2 = f2fs+FBE; Dasaita V1 = f2fs+FBE, V2.1 = ext4; M.I.C. V1/V2 = f2fs+FBE, V2.1 = ext4).
- A package is only accepted for a unit with the **same /data layout** (the thing the HCT device-version check protects). A different layout is blocked - it would need a data wipe.
- If the layout is identical but the package comes from another brand or carries another version label, the build is a **hybrid**: the unit's own firmware is the base (boot chain, vendor, dtbo, recovery, xbl/tz/rpm/devcfg, vbmeta, device version), and only **system, system_ext and product** are taken from the package. `ro.build.device.version` in the new system is set to the unit's value, so the package identity is the unit's own and the HCT updater keeps accepting its firmware. Requires `--experimental --override-device-version` (TUI: `[x]` and `[o]`) and the unit's own stock firmware extracted next to the tool.
- Not changed: `ro.product.customer.id` and the customer apps of the package. They may not match your MCU (HCTGS/MTCHS); a "Version Unmatch" banner or non-working steering keys/DSP are possible.
- Verified offline (2026-11-25): Dasaita V1 system layer on the XTRONS LF2 base - images, payload verification, signature and AVB chain pass; vendor byte-identical to the XTRONS stock, package identity `20260717` / `post-device-version=V2`. **Never flashed.**

**Note (2026-11-25):** hybrid builds are **off by default** (`"hybrid": false` in `config/firmware.json`). Swapping the system layer between brands rarely makes sense: keep your own firmware and optimise that. A package of another brand or label is then reported as "not for your unit". The hybrid code stays for developers (set `hybrid` to `true`); it was only verified offline.

**Correction (2026-11-25):** the device version marks the firmware generation (boot firmware xbl/tz/rpm), not only the /data layout. XTRONS V1 and V2 share the same fstab but not tz/rpm/xbl; tz/rpm are shared between brands within a generation. A package of another generation is refused ("another firmware generation"), a V2 to V1 change would also downgrade tz/xbl.

## v1.2 (in development; v1.1 is closed)
Everything below is **experimental, off by default and not tested on a device**. Details, hashes and test steps: `CHANGES_V1.2.md`, `TEST_V1.2_GERAET.md`.
- **Split-screen gate overlay** (`split_screen_overlay`): static framework overlay that sets `config_hct_supportsMultiWindow` (true only for certain panel sizes in the stock firmware); optional variant for non-resizable apps.
- **SystemUI size overlay** (`systemui_overlay`): larger status-bar clock and bigger Quick Settings tiles (3 columns, 96 dp).
- **Recents spacing overlay** (`recents_spacing_overlay`): `roomy` or `tight` spacing in the Launcher3QuickStep overview.
- **Status-bar extras** (`statusbar_extras`): clock with weekday/date and a network-traffic readout (code patch of the HCT SystemUI; stock APKs of XTRONS V1/V2, Dasaita and M.I.C. Android 13; applied only when the stock APK matches by SHA-256).
- **TUI:** the key bar drops whole entries on narrow terminals, confirmations have their own key bar, no redrawing while idle, brand and device version are preset from an already extracted stock.
- **Bundle:** the status-bar variants are stored as one solid LZMA block (125 MiB instead of 165 MiB).

## ROCO K706 (UNISOC UIS7862S, Android 10) - in development, offline-verified only
The same guided interface (`tui`) handles a second platform: a K706 `update.zip` (block OTA) next to the tool turns the steps into Inputs > Debloat > Patches > Review & Build > Bootstrap > Install. CLI: `roco-analyze`, `roco-unpack`, `roco-verify [--avb]`, `roco-keys [--backup|--verify-backup|--restore]`, `roco-debloat`, `roco-build [--debloat ...] [--scope safe|minimal|full]`, `roco-bootstrap`, `roco-pull`, `roco-backup`, `roco-push`.
- Debloat with the Universal Android Debloater hints; patches and Magisk are off (Magisk: very experimental, try without root first).
- The package is signed with **our own keys** (vault `~/.config/ahu-stockmod/keys`, override `$K706_KEYS`; vaults of earlier versions are adopted by copy); back them up (`roco-keys --backup`). The first install needs our bootstrap (recovery + vbmeta), because the factory recovery only accepts the manufacturer's signature.
- Writing to the unit exists only in the Install step and `roco-push`, every action confirmed; **never run against a real unit yet**. Read `RESCUE_K706.md` first.
- Extra system tools needed on Linux x86_64: `brotli`, `openssl`, `e2fsprogs`, Java, and `adb` for the unit.
- Everything about this platform: `CHANGES_V1.2.md`. Third-party data: `THIRD_PARTY.md`.

## License
GNU General Public License v3 or later (see `LICENSE`). Third-party and bundled material with its own licenses: `THIRD_PARTY.md`, `ahu-stockmod licenses`, `[l]` on the start page.

