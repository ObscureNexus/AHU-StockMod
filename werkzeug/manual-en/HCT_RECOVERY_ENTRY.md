# Reaching recovery when the system is stuck in a bootloop (XTRONS IQP94M245P / HCT LF2)

As of 2026-11-23, tried by the user on the device (not reproduced by us).

## Procedure (worked, but tedious)
1. **Hold RST** (pinhole on the front) with a needle **pressed** until the **Android logo** appears.
   The screen stays lit meanwhile; the touch keys briefly light up in between.
2. Then **press RST once more, briefly**. Whether this step is necessary is **uncertain** (the user is not sure).
3. The recovery menu appears ("Android Recovery by HCT V13.1.0"; "Apply update from SD card or USB", "Reboot to bootloader", "Enter fastboot", "View recovery logs").

## Notes
- The front keys (Vol/Home) are probably connected to the MCU and do not help with the bootloader. This is not proven.
- Normally the update reaches recovery via the system's update dialog (USB stick with `update.zip`).
- From there: install the **original** `update.zip` (manufacturer) = known way back; do not choose "wipe data".
- Recovery error codes in our attempts: 21 (`footer is wrong`, ZIP without whole-file signature), 28 (`XZ_OPTIONS_ERROR`, XZ with CRC64), 7 (stuck VAB state `Initiated`), 18 (compute the payload signature without the metadata signature block). All four fixed in the builder; build no. 4 is untested until rebuilt.

## Additional information from Gemini (third-party source, **not verified**, contributed by the user)
Describes "method 2" (RST pinhole on touchscreen devices); the time windows are estimates.
1. Find the real RST hole (edge of the bezel, label RST/RES). **Not MIC** - that is the microphone. Use a toothpick or paper clip until a soft click.
2. Hard reset: hold RST for **15–20 s**. During the first ~5 s the screen goes black; around second 15 the touch-key lights blink 3 times or go out.
3. Critical moment: **release** in the second when the lights blink or the screen is completely off.
4. Trigger, depending on the board:
   - A (Rockchip PX5/PX6/PX30): wait 1 s, then hold RST 2–3 s until the recovery text appears.
   - B (UIS7862 / Qualcomm / newer IQ series): wait until the **first static boot logo** appears (2–3 s after release), then tap **RST once briefly (about 0.5 s)**.
5. Time window about 1 s: too early = normal restart, too late = bootloop again; up to 3–5 attempts possible.
6. If the screen stays black, shine a phone light at an angle onto the display (brightness may be 0).

Comparison with the actual behavior (user, 2026-11-23) - this matches variant B: hold RST long, logo appears, press RST once more briefly.

**Corrections / warnings about the Gemini information:**
- The HCT recovery is operated differently from what is claimed there: the screen says "Any button cycles highlight. Long-press activates." (front keys **and** touch keys can be used for the menu; whether RST itself counts is unchecked).
- **Do not select "Wipe data/factory reset".** It erases `/data` (all apps, settings, data) and only fixes a bootloop caused by data, not one caused by a faulty system. The way back is instead the original `update.zip` via "Apply update from SD card or USB".
