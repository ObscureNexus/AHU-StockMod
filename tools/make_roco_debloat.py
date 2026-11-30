#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Generate config/roco_debloat.json from UIS7862/analysis/BLOAT_INVENTAR.md (the reviewed inventory). Re-run only when the inventory changes."""
import json, re, sys
from pathlib import Path
here = Path(__file__).resolve().parent.parent
src = here.parent.parent / "UIS7862/analysis/BLOAT_INVENTAR.md"
# group title (start of the ### heading) -> (id, default on, protected, note)
RULES = [
    ("Bloat/Test", "aosp_extras", True, False, "AOSP leftovers without use in a car (work profile, tracing, wallpaper pickers, shims)."),
    ("Vorinstallierte Dritt-/Werksapp", "preinstalled_3rd", True, False, "Spotify, HERE WeGo, Acrobat, Torque and factory test apps."),
    ("QF-Launcher-Skin", "qf_launcher_skins", False, False, "Eleven launcher themes (416 MB). QF_Theme may expect them: needs a device test."),
    ("TXZ-Sprach", "txz_voice", False, False, "Voice assistant group (285 MB). Dependencies to QF_* unchecked."),
    ("Unisoc/Spreadtrum-Fabrikwerkzeug", "factory_tools", False, False, "EngineerMode / ValidationTools: fall-back diagnostics, keep unless space is needed."),
    ("Stufe B - Telefonie", "telephony", False, False, "Phone/SIM services: only if the SIM is not used."),
    ("Stufe B* - Google-Kerndienst", "google_core", False, True, "Google core services (gms, framework, Play Store, WebView): never removed by the builder."),
    ("360", "camera360", False, False, "Only if the car has no 360 degree camera."),
    ("Google-Consumer-App", "google_consumer", False, False, "Google consumer apps (540 MB): keep Play Store dependencies in mind."),
    ("QF-Werkzeug/Kalibrierung", "qf_tools", False, False, "Replaceable depending on your decision, not removed by default."),
    ("QF-Hardwareschicht", "qf_hardware", False, True, "Vehicle control, audio, connectivity: never removed by the builder."),
    ("NICHT ANFASSEN", "do_not_touch", False, True, "Community warning (QF_OTAUpgrade, QF_Authorize): never removed."),
    ("QF-Framework-Kern", "qf_framework", False, True, "Framework core: never removed."),
]
rows, cur = {}, None
for l in src.read_text(encoding="utf8").splitlines():
    if l.startswith("###"): cur = l[4:].strip(); rows[cur] = []; continue
    if l.startswith("## "):
        cur = "Stufe B* - Google-Kerndienst" if l.startswith("## Stufe B*") else "Stufe B - Telefonie" if l.startswith("## Stufe B") else None
        if cur: rows.setdefault(cur, [])
        continue
    m = re.match(r"\| `(\w+):(/[^`]+)` \| ([^|]*)\| `?([^`|]*)`? \| ([^|]*)\| ([\d.]+) MB \|", l)
    if m and cur is not None:
        part, path, name, pkg, ver, mb = m.groups(); d = path.rsplit("/", 1)[0]
        rows[cur].append(dict(part=part, path=d if path.endswith(".apk") else path, apk=path.rsplit("/", 1)[1], name=name.strip(), pkg=pkg.strip(), mb=float(mb)))
groups = []
for title, items in rows.items():
    if not items: continue
    r = next((x for x in RULES if title.startswith(x[0])), None)
    gid, default, prot, note = (r[1], r[2], r[3], r[4]) if r else (re.sub(r"\W+", "_", title.lower())[:24], False, False, "Not reviewed: off by default.")
    groups.append(dict(id=gid, title=title, default=default, protected=prot, note=note, mb=round(sum(i["mb"] for i in items), 1), items=items))
out = dict(source="UIS7862/analysis/BLOAT_INVENTAR.md (2026-11-24, from the stock firmware)", note="paths are inside the partition image; every group removes whole app folders", groups=groups)
(here / "config/roco_debloat.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf8")
for g in groups: print("%-20s %-4s %-9s %6.1f MB %2d  %s" % (g["id"], "on" if g["default"] else "off", "PROTECTED" if g["protected"] else "", g["mb"], len(g["items"]), g["title"][:40]))
