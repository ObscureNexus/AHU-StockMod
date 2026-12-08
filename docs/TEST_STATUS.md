# Test status

What has been verified, and how. "Device" means a real head unit; "offline" means built and checked on the PC only.

## QCM6125 / HCT
Reference unit: XTRONS LF2 SC138, firmware `S10A_123` (20260717), Android 13, Magisk root, bootloader unlocked. Panel 720x1280 native, used rotated as 1280x720, 240 dpi (user override 204 dpi), 60 Hz.

| Feature | Method | Result |
|---|---|---|
| v1.1 build (debloat, Recents grid, Vulcan launcher, HCT tools, Magisk boot) | OTA flashed | works |
| SystemUI size (`qs_large_clock`) | static overlay as Magisk module | works: clock 22 sp, 3 columns |
| Navigation bar size (`navbar_large`) | static overlay as Magisk module | works: keys 120 dp, icons 44 dp |
| Recents spacing (`roomy`) | static overlay as Magisk module | works: page spacing 16 -> 32 dp |
| Status-bar extras (`day_time_netspeed`) | patched HCT SystemUI as Magisk module | works: weekday and traffic readout |
| Split-screen gate | overlay installed | no effect on this unit: the flag is already true |
| System readout in the status bar (`stats`: CPU, RAM, temperature) | built offline; the calculation was run on ART (Android 13 emulator) against that system's `/proc/stat` and `/proc/meminfo` | XTRONS V2 20260717, variant `day_time_netspeed_stats`, 2026-12-08: SystemUI starts cleanly and shows CPU and RAM (`C 99%  R 30%`), a later check of the same variant showed the temperature and the traffic readout too (`C 8%  R 29%  37°C  ↓0.2K ↑0.2K`). The unit runs SELinux **permissive**; the kernel log lists `avc: denied` for `platform_app` on `/proc/stat` (read, open, getattr), so on an enforcing system the readout most likely shows `--` |
| Overlay variants `clock`, `qs_large`, `tight` | non-static overlays installed with `pm install` + `cmd overlay enable` (XTRONS V2, 2026-12-08) | work: bigger clock only / 3 columns and big tiles only / denser Recents cards (`roomy` re-checked: more spacing) |
| Status-bar variant `date_time` | patched HCT SystemUI as Magisk module | boots, status bar shown; the known `translationZ` crash occurred in these boots |
| Other status-bar variants (`netspeed`, `date_time_netspeed`, `*_stats` apart from `day_time_netspeed_stats`) | offline | built and checked, not tried |
| Status-bar extras for XTRONS V1, Dasaita, M.I.C. | offline | built and signature-checked, not tried |
| Complete v1.2 OTA image | OTA flashed on the XTRONS LF2 reference unit | successful flash, confirmed by the maintainer; individual variant coverage remains as listed above |
| Other brands and firmware (Dasaita, M.I.C.) | offline | built and verified, not flashed |
| Volume dialog overlay, media volume steps | tried on the unit | no effect, removed (HCT volume UI and MCU use their own 0-30 scale) |

Known issue: in roughly one of four boots SystemUI crashes once at startup (`translationZ = NaN` in the notification code, stock code, also seen without any of the modules). SystemUI restarts by itself.

Found by the device test: the first status-bar patch carried dex version 035 and crash-looped SystemUI; fixed (version 039), see `CHANGES_V1.2.md`.

## ROCO K706
Reference package: QF001 Jitu2 version 16.10.2026 (build 55446, OTA timestamp 2026-10-16).

| Feature | Method | Result |
|---|---|---|
| Package unpack/pack, verifier, AVB layer, bootstrap build, build with 48 checks | offline | verified against the stock package (byte-identical round trips) |
| Read the unit over ADB | simulated unit | works in simulation |
| Own APKs preinstalled in `/system/app` (F-Droid, Magisk app, Shizuku in the test build) | offline: read back from the image and from the finished package, hash trees and chain verified | not on a unit |
| Magisk boot image (boot footer signed with our AVB key, root chain for `boot` on our key) | offline: 15 checks against the stock boot image, chain verified | not on a unit; Magisk with `androidboot.selinux=disabled` is unknown |
| Install step (backup, push, bootstrap flash, `reboot recovery`) | simulated unit | works in simulation; not run on a real unit |
| Open points on hardware | - | `reboot recovery` boots our recovery; the stock recovery takes `/data/QF/update.zip`; `/data` readable in recovery; u-boot accepts a vbmeta with our recovery key |
