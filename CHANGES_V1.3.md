# AHU-StockMod v1.3 - development journal (in work)

v1.3 is a normal release, not a development or pre-release version; v1.2 is closed (see CHANGES_V1.2.md). Chronological, newest last.

## Status-bar system readout (CPU, RAM, temperature) (2026-12-05, offline)
New `SysStats` class (mod/netspeed/SysStats.java, rechnet mit mod/netspeed/StatsMath.java), hooked like NetSpeed into `Clock.onAttachedToWindow()` by `mod/patch_statusbar.py` (variant tokens `netspeed` and `stats` combine with the date variants). CPU: first line of `/proc/stat`, load = 1 - (idle+iowait)/total between two reads, once per second; RAM: `MemTotal` against `MemAvailable` from `/proc/meminfo`; temperature: thermal zones whose type contains cpu/soc/tsens (else the highest zone), every 3 s, shown only when plausible (15..130 degrees C). Nothing readable -> `--`.
- Checked offline: unit test of the calculation (host JVM and, compiled with d8, on ART in the Android 13 emulator with that system's real `/proc/stat`), the six new variant ZIPs build with dex version 039, the hooks to `NetSpeed`/`SysStats` are present in `Clock.onAttachedToWindow`, the existing `day_time_netspeed` ZIP is byte-identical to the one built before.
- Not checked: the view on the unit, and whether the SystemUI SELinux domain of this firmware may read `/proc/stat` (AOSP restricts it for ordinary apps). Variants exist only for the XTRONS V2 20260717 SystemUI (the other families would need their stock APKs).
