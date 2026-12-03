# Contributing

Thanks for looking at AHU-StockMod. Bug reports, firmware profiles and fixes are welcome.

## What helps most
- **Test reports.** Say which unit, brand and firmware (`getprop ro.build.display.id`), which patch or step, and what happened. A change that works on one unit is not assumed to work on another.
- **Firmware profiles** for other units: `python3 ahu-stockmod-v1.2-dev.pyz ingest <update.zip> --brand NAME --stock-dir <extracted folder>` prints a profile you can attach.
- **Bug fixes and docs.**

## Do not attach or commit
Signing keys, firmware images or archives, partition dumps, serial numbers, IMEIs, MAC addresses, pairing data. The repository is exported with `tools/export_repo.py`, which refuses files containing such material.

## Working on the code
- Python 3.9 or newer, Linux x86_64. The bundle needs the helper files from [`HELPER_FILES.md`](HELPER_FILES.md); the checks below do not.
- Run the checks before you send a change: `python3 -I -m unittest discover -s tests -v` (syntax, JSON, Markdown links, patch configuration). The same runs in CI.
- New patches are off by default and get an entry in `docs/TEST_STATUS.md` that says how they were tested.
- Writing to a unit exists only in the K706 Install step and `roco-push`; keep it that way, with a separate confirmation for every action.
- Own code is GPL-3.0-or-later. Add third-party material with its license to `config/licenses.json` and `THIRD_PARTY.md`.
