# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Debloat groups of the K706 (config/roco_debloat.json, from the reviewed inventory) with the Universal Android Debloater entries (config/roco_uad.json) as reference.
Protected groups can never be selected."""
import json
from ..ctx import B

TIER = {"Recommended": "R", "Advanced": "A", "Expert": "E", "Unsafe": "U"}
TIER_TXT = {"R": "recommended: safe to remove", "A": "advanced: a feature is lost", "E": "expert: may break related functions", "U": "unsafe: never remove", "-": "not rated by UAD"}


def groups():
    return json.loads((B / "config/roco_debloat.json").read_text(encoding="utf8"))["groups"]


_UAD = None


def uad():
    global _UAD
    if _UAD is None:
        try: _UAD = json.loads((B / "config/roco_uad.json").read_text(encoding="utf8"))["packages"]
        except OSError: _UAD = {}
    return _UAD


def item_info(item):
    """-> dict(tier R/A/E/U/-, list, description, needed_by, deps) from UAD for one group item."""
    e = uad().get(item.get("pkg", ""))
    if not e: return dict(tier="-", list="", description="", needed_by=[], deps=[])
    return dict(tier=TIER.get(e["removal"], "-"), list=e["list"], description=e["description"], needed_by=e.get("neededBy", []), deps=e.get("dependencies", []))


def badge(group, keep=()):
    """Count of items per UAD tier in a group, e.g. {'E': 3, 'U': 1, '-': 2}; items in `keep` are left out."""
    b = {}
    for it in group["items"]:
        if it["path"] in keep: continue
        t = item_info(it)["tier"]; b[t] = b.get(t, 0) + 1
    return b


def default_keep(ids):
    """Item folders of the given groups that UAD rates Expert or Unsafe: the 'safe' preset leaves them in place."""
    gs = {g["id"]: g for g in groups()}
    return {it["path"] for i in ids for it in gs[i]["items"] if item_info(it)["tier"] in ("E", "U")}


def badge_text(group, keep=()):
    b = badge(group, keep)
    return " ".join("%s%d" % ("?" if t == "-" else t, b[t]) for t in ("R", "A", "E", "U", "-") if t in b)


def select(spec, keep=None):
    """spec: 'none' | 'safe' (groups with default=true) | comma separated group ids; keep = item folders to leave in place.
    keep=None with spec 'safe': the Expert/Unsafe items (UAD) of the default groups are kept. -> (removal {partition: [paths]}, [group ids], MB)"""
    gs = {g["id"]: g for g in groups()}
    ids = [] if spec in (None, "", "none") else [g["id"] for g in gs.values() if g["default"]] if spec == "safe" else [x.strip() for x in spec.split(",") if x.strip()]
    for i in ids:
        if i not in gs: raise SystemExit("unknown debloat group %r (known: %s)" % (i, ", ".join(gs)))
        if gs[i]["protected"]: raise SystemExit("debloat group %r is protected and is never removed by the builder" % i)
    if keep is None: keep = default_keep(ids) if spec == "safe" else set()
    rm = {}; mb = 0.0
    for i in ids:
        for it in gs[i]["items"]:
            if it["path"] in keep: continue
            rm.setdefault(it["part"], []).append(it["path"]); mb += it["mb"]
    return rm, ids, round(mb, 1)


def table():
    return [(g["id"], "on" if g["default"] else "off", "PROTECTED" if g["protected"] else "", g["mb"], len(g["items"]), g["note"]) for g in groups()]


# ---- per-app view (same model as the QCM6125 debloat step) ----
STAGE = {"qf_launcher_skins": "A", "txz_voice": "A", "preinstalled_3rd": "A", "factory_tools": "A", "aosp_extras": "A", "camera360": "A",
         "telephony": "B", "google_consumer": "B", "google_core": "C", "qf_hardware": "C", "qf_tools": "C", "do_not_touch": "C", "qf_framework": "C"}
STAGE_TXT = {"A": "SAFE TO REMOVE - see the UAD hint per app", "B": "FEATURES / SIM / GOOGLE APPS - check first", "C": "QF HARDWARE LAYER / CORE - do NOT remove wholesale"}


def items():
    """Flat list of every app folder of the groups: dict(id, name, pkg, part, path, mb, group, group_title, stage, protected, tier, default). Ordered by stage, then group, then name."""
    out = []
    for gi, g in enumerate(groups()):
        for it in g["items"]:
            info = item_info(it)
            out.append(dict(id=it["part"] + ":" + it["path"], name=(it["name"] if it["name"] not in ("–", "") and it["name"].isascii() else it["apk"].rsplit(".", 1)[0]), pkg=("" if it["pkg"] in ("–", "") else it["pkg"]), part=it["part"], path=it["path"], mb=it["mb"], group=g["id"],
                            group_title=g["title"], gnote=g["note"], stage=STAGE.get(g["id"], "C"), protected=g["protected"], tier=info["tier"], info=info, gi=gi,
                            default=bool(g["default"]) and not g["protected"] and info["tier"] not in ("E", "U")))
    return sorted(out, key=lambda i: (i["stage"], i["gi"], i["name"].lower()))


def select_items(ids, all_items=None):
    """ids = set of item ids ('part:path'). Protected items are refused. -> (removal {partition: [paths]}, count, MB)"""
    its = {i["id"]: i for i in (all_items or items())}; rm = {}; mb = 0.0
    for i in ids:
        it = its.get(i)
        if it is None: raise SystemExit("unknown app %r" % i)
        if it["protected"]: raise SystemExit("%s is in a protected group and is never removed by the builder" % it["name"])
        rm.setdefault(it["part"], []).append(it["path"]); mb += it["mb"]
    return rm, len(ids), round(mb, 1)
