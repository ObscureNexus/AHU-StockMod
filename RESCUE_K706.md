# ROCO K706: way back if something goes wrong (read BEFORE the first flash)

Status: the facts below come from the manual of another K706 ROM tool and from the stock firmware; **we have not tried any of these routes ourselves**. Treat them as a checklist to verify, not as a guarantee.

**Hardware notes:** the exact pinout depends on the unit and the harness (on some units the labels Key 2 and Key GND are swapped); a wrong connection can short a line. None of the routes is a guaranteed recovery. If power is lost during the flash, the software rollback may not happen. The user data is expected to survive an update, but that is not guaranteed.

## Before you write anything to the unit
1. **Partition backup** of this unit (Install step `[b]`, or `roco-backup <ip> <folder>`): the display driver (qfdata/qfdata2), the NV partitions with serial number and radio calibration, boot logo, dtbo, and `/great` with the vehicle and CAN settings. A PAC unbrick overwrites these with generic content.
2. **Key backup** (`roco-keys --backup <folder on another disk>`, optionally `--encrypt`). A unit flashed with our recovery only accepts packages signed with these keys.
3. **The manufacturer's package** (stock `update.zip`) and, for route B, the stock **PAC** file with the flash tool.
4. A FAT32 **rescue stick** with the stock package at `QF\auto\update_auto.zip` (a different stick from the one with our update).
5. Know where the KEY control wire and the antenna ground are on your harness, and verify the pinout (on some units the labels Key 2 and Key GND are swapped).

## Which route when
| Symptom | Route |
|---|---|
| Unit boots, something is wrong (app missing, no sound, wrong launcher) | Build a new package and install it (normal path, low risk) |
| Unit no longer reaches Android but shows the "Powered by Android" logo | Route A: KEY wire + stock package on the stick |
| Hangs before the boot animation, hangs on the logo after a bootstrap/recovery problem, or dead | Route B: SPD download mode + stock PAC |

## Route A - KEY wire (spares your data)
1. Stock package on a FAT32 stick at `QF\auto\update_auto.zip` (in an emergency also as `update.zip` in the stick root); plug it into the unit.
2. Unit power-free.
3. Hold one KEY control wire (vehicle side) to ground (radio negative terminal, or the bare metal of the GPS antenna connector).
4. Apply power. Keep the wire on ground for about 15 s or until the "Powered by Android" logo appears, then release; the unit reboots by itself.
5. The forced update runs about 10 minutes. Do not touch anything, do not cut power.
6. Afterwards the unit is on stock firmware with the factory recovery again: our bootstrap has to be done again before our packages install. Remove the stick once the unit is up (a stick with `QF\auto` reinstalls at every power-on).
If the unit hangs on the very first screen and never reaches the boot animation, this route does not apply (it needs a working recovery): use route B.

## Route B - SPD download mode (last resort, overwrites unit-specific partitions)
1. Install the SPD USB driver from the flash-tool package. Unit power-free.
2. Lead from F1, F2, F5, F6 of the 8-pin connector F to a USB-A plug; connect it to the PC (USB-A to USB-A). The 5 V come from the PC, so the unit must stay power-free.
3. Start `UpgradeDownload.exe`, load the stock PAC, press Play. The tool must be armed before the unit appears. There is no dry run: once armed it flashes as soon as the unit appears.
4. Force download mode: hold a wire from C1 (10-pin connector C, bottom row, the end towards the middle of the unit) to antenna ground, power the unit on; the flash starts; release the wire.
5. Wait for "Passed", stop, remove power, power on.
6. The PAC may be older than your unit: its display driver can be the wrong one (black screen after the flash, the unit runs but you see nothing). Restore `qfdata`, `qfdata2`, the NV partitions, logo and dtbo from YOUR partition backup (only your own backup of this exact unit; somebody else's gives you their driver, IMEI and addresses).
7. `/great` (vehicle settings) is not written back while it is mounted: take single files out of the backup image instead.
Two different cables: the PAC flash uses USB on connector F; a serial console on connector C is 1.8 V TTL (a 3.3 V adapter damages the pad). Do not mix them up.

## What our tool does to make this less likely to be needed
- The Install step refuses to write without: a complete backup of this unit, a verified package on the unit, a valid bootstrap, the unit's serial typed by you and the word FLASH.
- It never writes the bootloader, TEE or device tree unless you select the package scope `full`.
- If the write or its read-back fails it writes the previous recovery and vbmeta back and does not reboot.
- Never reboot the unit normally between the bootstrap and the update: the stock system puts the factory recovery back at every normal boot (see `CHANGES_V1.2.md`).
