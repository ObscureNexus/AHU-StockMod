#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Generate config/roco_uad.json: the Universal Android Debloater (UAD-ng, GPL-3.0) entries for the packages of the K706 debloat groups.
Source: QCM6125/downloads/uad/uad_lists.json (uad_lists.json of github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation). Only the subset we need is kept."""
import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent.parent
src = here.parent / "downloads/uad/uad_lists.json"
if not src.is_file(): sys.exit("missing " + str(src))
uad = json.loads(src.read_text(encoding="utf8"))
groups = json.loads((here / "config/roco_debloat.json").read_text(encoding="utf8"))["groups"]
out = {}
for g in groups:
    for it in g["items"]:
        p = it["pkg"]
        if p in uad and p not in out:
            e = uad[p]; out[p] = dict(list=e["list"], removal=e["removal"], description=" ".join(e["description"].split()), dependencies=e.get("dependencies", []), neededBy=e.get("neededBy", []))
doc = dict(_source="Universal Android Debloater Next Generation, uad_lists.json (GPL-3.0, https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation). Descriptions are written for typical phones; on the K706 head unit they are a reference, not a verdict.",
           packages=out)
(here / "config/roco_uad.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf8")
n = sum(len(g["items"]) for g in groups); print("%d of %d group items have a UAD entry; %d packages written (%d KB)" % (sum(1 for g in groups for i in g["items"] if i["pkg"] in out), n, len(out), (here / "config/roco_uad.json").stat().st_size // 1024))
