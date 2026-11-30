# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""One-time: generates config/debloat.json from build/scan.json + stage lists (BLOAT_INVENTAR.md) + the current state of mod/build_images.py.
Afterwards the JSON is maintained by hand. Usage: python3 -I tools/make_debloat_config.py"""
import json, importlib.util, pathlib
B = pathlib.Path(__file__).resolve().parent.parent; R = B.parent
spec = importlib.util.spec_from_file_location("old", R / "mod/build_images.py"); old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
removed = set()  # (partition, dir, name) laut altem Skript
scan = json.loads((B / "build/scan.json").read_text())
have = {(r["partition"], r["dir"], r["name"]) for r in scan}
for part, s in old.SPEC.items():
    for p in s["rm"]:
        p = p.removeprefix("/system") if part == "system" else p
        _, d, n = p.split("/", 2); removed.add((part, d, n))
removed.add(("product", "app", "Chrome"))
for n in old.G1:
    for part in old.SPEC:
        for d in ("app", "priv-app"):
            if (part, d, n) in have: removed.add((part, d, n))
A = set("Velvet Gmail2 Maps GoogleLocationHistory EasterEgg Protips PhotoTable LiveWallpapersPicker Traceur FibocomLogTool HCTAutoTest PrintRecommendationService BuiltInPrintService PrintSpooler ConferenceDialer ConfURIDialer HiCarViewLite PartnerBookmarksProvider BookmarkProvider HTMLViewer DynamicSystemInstallationService WallpaperBackup WallpaperCropper EmergencyInfo HCTExactCalculator13 HCTCalendar13 HCTDeskClock13 HCTGallery13".split())
Bpre = ("QtiDialer","QtiTelephony","ims","Ims","QualcommVoiceActivation","uim","remoteSimLock","xdivert","Stk","CarrierDefaultApp","MmsService","CellBroadcastLegacyApp","Telecom","TeleService","ONS","xtra_t_app","Nfc_st","NQNfcNci","aptx")
def stage(part, d, n):
    if n in A: return "A"
    if n == "com.qualcomm.location" or n.startswith("com.qualcomm.location"): return "C"
    if n.startswith(Bpre) or n in old.G1: return "B"
    if n.startswith(("HCT", "LF", "Launcher3")): return "C"
    if (part, d, n) in removed: return "E"
    return "D"
items = []
for r in sorted(scan, key=lambda r: (r["partition"], r["dir"], r["name"])):
    k = (r["partition"], r["dir"], r["name"]); st = stage(*k)
    items.append({"id": f"{k[0]}:{k[1]}/{k[2]}", "partition": k[0], "dir": k[1], "name": k[2], "stage": st, "remove": k in removed})
missing = removed - have
(B / "config/debloat.json").write_text(json.dumps({
  "_doc": "One entry per app folder in the stock image. See config/debloat.json.",
  "items": items, "missing": sorted(f"{a}:{b}/{c}" for a, b, c in missing)}, indent=1))
from collections import Counter
print(Counter((i["stage"], i["remove"]) for i in items)); print("fehlend:", sorted(missing))
