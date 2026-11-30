# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Protection rules for removing apps: critical items block the build, important ones warn and recommend alternatives."""
import json
from .ctx import B


def load(aliases=None):
    """Protection rules. aliases = {customer app name: equivalent known app}: the alias inherits every rule of the known app."""
    d = json.loads((B / "config/protect.json").read_text(encoding="utf8"))
    for new, old in (aliases or {}).items():
        if old in d["critical"]: d["critical"][new] = d["critical"][old]
        if old in d["launcher_names"] and new not in d["launcher_names"]: d["launcher_names"].append(new)
        for g in [*d["important"], *d.get("hardware", [])]:
            if old in g["names"] and new not in g["names"]: g["names"].append(new)
        if old in d.get("depends", {}): d["depends"][new] = d["depends"][old]
    return d


def evaluate(deb_items, sel, pat, prot=None, ack=()):
    """-> dict(blocked, acknowledged, warnings, covered) for the selected removal set.
    Critical items whose name is in `ack` (confirmed by the user, e.g. because they add their own launcher APK) move from blocked to acknowledged."""
    prot = prot or load()
    names = {}
    for it in deb_items:
        if it["id"] in sel: names.setdefault(it["name"], []).append(it)
    blocked, warnings, covered, groups = [], [], [], []; ack = set(ack)
    apps = pat["user_apps"]["apps"] if pat["user_apps"]["enabled"] else {}
    for n, why in prot["critical"].items():
        if n in names: blocked.append((n, f"{n}: {why}"))
    for n in prot["launcher_names"]:
        if n in names and not pat[prot["launcher_replacement_patch"]]["enabled"]:
            blocked.append((n, f"{n} (the launcher) is removed but the replacement launcher (Vulcan) is disabled - the device would have no home screen unless you provide your own launcher (confirm that in the review step)"))
    for g in prot["important"]:
        hit = [n for n in g["names"] if n in names]
        if not hit: continue
        alts = [a for a in g["alternatives"]]
        on_pk = {a.get("package") for a in apps.values() if a.get("on")}
        have = [a["name"] for a in alts if bool(set(a.get("packages", [])) & on_pk)]
        groups.append({"role": g["role"], "apps": hit, "covered": bool(have), "have": have, "rec": [a["name"] for a in alts], "note": g.get("note", "")})
        label = f"{g['role']} ({', '.join(hit)})"
        if have: covered.append(f"{label}: replacement selected - {', '.join(have)}")
        else:
            rec = ", ".join(a["name"] for a in alts)
            t = f"{label} removed without a bundled replacement. " + (f"Install an alternative after flashing (e.g. {rec}) or keep the app." if rec else "No alternative is available - keep the app if you need this function.")
            if g.get("note"): t += " " + g["note"]
            for n in hit: warnings.append((n, t))
    acknowledged = [b for b in blocked if b[0] in ack]; blocked = [b for b in blocked if b[0] not in ack]
    seen = set(); w2 = []
    for n, t in warnings:
        if t not in seen: seen.add(t); w2.append((n, t))
    hw = [(h["label"], h["question"], [n for n in h["names"] if n in names]) for h in prot.get("hardware", []) if any(n in names for n in h["names"])]
    deps = [(n, t) for n, t in prot.get("depends", {}).items() if n in names]
    return {"blocked": blocked, "acknowledged": acknowledged, "warnings": w2, "covered": covered, "hardware": hw, "deps": deps, "groups": groups}


def level(name, prot=None):
    prot = prot or load()
    if name in prot["critical"] or name in prot["launcher_names"]: return "critical"
    if any(name in g["names"] for g in prot["important"]): return "important"
    return ""


def note(name, prot=None):
    prot = prot or load()
    if name in prot["critical"]: return "CRITICAL: " + prot["critical"][name]
    if name in prot["launcher_names"]: return "LAUNCHER: needs a replacement launcher (Vulcan) or the device has no home screen"
    for g in prot["important"]:
        if name in g["names"]:
            return f"{g['role']}: recommended alternatives - " + (", ".join(a["name"] for a in g["alternatives"]) or "none") + (". " + g["note"] if g.get("note") else "")
    return ""


def hardware(name, prot=None):
    """-> 'label: question' if the app only matters with optional hardware, else ''."""
    prot = prot or load()
    for h in prot.get("hardware", []):
        if name in h["names"]: return f"Optional hardware - {h['label']}: remove only if not fitted. {h['question']}"
    return ""


def dependency(name, prot=None):
    prot = prot or load()
    return prot.get("depends", {}).get(name, "")


def hardware_names(prot=None):
    prot = prot or load()
    return {n for h in prot.get("hardware", []) for n in h["names"]}
