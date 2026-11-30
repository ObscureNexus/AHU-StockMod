# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Firmware identification: read an OTA update.zip (metadata + payload manifest, no extraction), match it against config/firmware.json
and judge it for the user's unit brand. Read-only."""
import json, struct, zipfile
from pathlib import Path
from .ctx import B
from .extract import parse_message

TIERS = {"supported": "supported", "experimental": "experimental", "hybrid": "hybrid (experimental)", "blocked": "blocked", "analysis": "analysis only", "invalid": "not an A/B OTA"}


def config():
    return json.loads((B / "config/firmware.json").read_text(encoding="utf8"))


_ZIP = {}          # (path, mtime_ns, size) -> zip_info result


def zip_info(path):
    """Cached by file signature; see _zip_info."""
    try: st = Path(path).stat(); key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError: return _zip_info(path)
    if key not in _ZIP: _ZIP[key] = _zip_info(path)
    return _ZIP[key]


def _zip_info(path):
    """-> dict(file, size, post_build, device_version, timestamp, pre_device, ota_type, partitions{name: bytes}, group{name, limit, members}) or {'error': ...}."""
    info = {"file": str(path)}
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "payload.bin" not in names or "META-INF/com/android/metadata" not in names: return {"error": "no payload.bin / metadata - not an A/B OTA"}
            meta = dict(l.split("=", 1) for l in z.read("META-INF/com/android/metadata").decode("utf8", "replace").splitlines() if "=" in l)
            info.update(size=z.getinfo("payload.bin").file_size, post_build=meta.get("post-build", "?"), device_version=meta.get("post-device-version", "?"),
                        timestamp=meta.get("post-timestamp", "?"), pre_device=meta.get("pre-device", "?"), ota_type=meta.get("ota-type", "?"))
            with z.open("payload.bin") as h:
                magic, ver, msz, _ = struct.unpack(">4sQQI", h.read(24))
                if magic != b"CrAU" or ver != 2: return {"error": "payload.bin is not CrAU v2"}
                top = parse_message(h.read(msz))
    except (zipfile.BadZipFile, OSError, KeyError) as e:
        return {"error": str(e) or type(e).__name__}
    parts, group = {}, None
    for f, _, v in top:
        if f == 13:
            pf = parse_message(v); n = next(x for k, _, x in pf if k == 1).decode()
            parts[n] = next(x for k, _, x in parse_message(next(x for k, _, x in pf if k == 7)) if k == 1)
        elif f == 15:
            for g, _, gv in parse_message(v):
                if g == 1:
                    d = {1: [], 2: [], 3: []}
                    for k, _, x in parse_message(gv): d[k].append(x)
                    group = {"name": d[1][0].decode(), "limit": d[2][0], "members": [x.decode() for x in d[3]]}
    info["partitions"] = parts; info["group"] = group
    return info


def match_profile(info, cfg=None):
    cfg = cfg or config()
    return next((p for p in cfg["profiles"] if p["post_build"] == info.get("post_build")), None)


def in_family(info, cfg=None):
    """HCT QCM6125 (S10A_123) package: pre-device and build prefix (Android 13 = the builder's family; `analysis_prefixes` = older Android versions that are only analysed)."""
    cfg = cfg or config(); fam = cfg["family"]; pb = info.get("post_build", "")
    return info.get("pre_device") == fam["pre_device"] and (pb.startswith(fam["post_build_prefix"]) or any(pb.startswith(p) for p in fam.get("analysis_prefixes", [])))


def unit_versions(brand, cfg=None):
    cfg = cfg or config(); return list(cfg.get("layouts", {}).get(brand, {}))


def default_version(brand, cfg=None):
    cfg = cfg or config(); ref = next((p for p in cfg["profiles"] if p["brand"] == brand and p["build_supported"]), None)
    return ref["device_version"] if ref else (unit_versions(brand, cfg) or [""])[0]


def stock_unit(stock, cfg=None):
    """(brand, device version) of an extracted stock folder, from its OTA metadata and the known profiles; None if unknown or not a version of that brand."""
    cfg = cfg or config()
    try: meta = (Path(stock) / "update/META-INF/com/android/metadata").read_text()
    except OSError: return None
    pb = next((l.split("=", 1)[1] for l in meta.splitlines() if l.startswith("post-build=")), None)
    p = match_profile({"post_build": pb}, cfg) if pb else None
    if p and p.get("device_version") in unit_versions(p["brand"], cfg): return p["brand"], p["device_version"]
    return None


def reference(brand, dv=None, cfg=None):
    """The firmware a unit of this brand and device version runs: the supported one if it fits, else any profile of that brand and version. None if unknown."""
    cfg = cfg or config()
    cands = [p for p in cfg["profiles"] if p["brand"] == brand and (dv is None or p["device_version"] == dv)]
    return next((p for p in cands if p["build_supported"]), cands[0] if cands else None)


def plan(info, brand, dv, cfg=None):
    """Judge a package for a unit (brand + device version). -> dict(tier, ok, hybrid, ref, head, lines).
    tier: supported | experimental | hybrid | blocked | invalid | analysis. hybrid = the package comes from another brand/label with the same /data layout: the build keeps the
    unit's own boot chain, vendor and hardware partitions and takes only system/system_ext/product from the package."""
    cfg = cfg or config()
    if "error" in info: return dict(tier="invalid", ok=False, hybrid=False, ref=None, head=info["error"], lines=[])
    prof = match_profile(info, cfg)
    if not in_family(info, cfg):
        return dict(tier="analysis", ok=False, hybrid=False, ref=None, head="Not a known HCT QCM6125 (S10A_123) firmware - analysis only", lines=["pre-device %s, build %s" % (info.get("pre_device"), info.get("post_build"))])
    if not prof: return dict(tier="analysis", ok=False, hybrid=False, ref=None, head="Unknown build of the HCT QCM6125 family - analysis only", lines=["add it to config/firmware.json to build from it"])
    if prof.get("analysis_only"): return dict(tier="analysis", ok=False, hybrid=False, ref=None, head=prof["title"] + " - analysis only", lines=[prof.get("note", "this firmware generation is known but not supported by the builder (Android 13 packages only)")])
    ulay = cfg.get("layouts", {}).get(brand, {}).get(dv)
    lines = []
    if prof["brand"] != brand: lines.append("made for %s units (customer %s, MCU family %s, apps %s); your unit is %s" % (prof["brand"], prof["customer_id"], prof["mcu_family"], prof["customer_apps"], brand))
    if prof["device_version"] != dv: lines.append("device version %s differs from your unit's %s (the HCT updater refuses a mismatch)" % (prof["device_version"], dv or "?"))
    if not ulay:
        return dict(tier="blocked", ok=False, hybrid=False, ref=None, head=prof["title"] + " - blocked: your unit's /data layout is unknown", lines=lines + ["choose your device version with [v] (config/firmware.json: layouts)"])
    if prof["data_layout"] != ulay:
        return dict(tier="blocked", ok=False, hybrid=False, ref=None, head=prof["title"] + " - blocked: different /data layout",
                    lines=lines + ["userdata layout %s instead of %s: installing it would need a data wipe/reformat, this is what the device-version check protects" % (prof["data_layout"], ulay)])
    same = prof["brand"] == brand and prof["device_version"] == dv
    if same:
        if prof["build_supported"]: return dict(tier="supported", ok=True, hybrid=False, ref=prof, head="%s - supported build profile for %s units" % (prof["title"], brand), lines=[])
        lines.append("an experimental build is possible: the Magisk boot is generated from this firmware; patches made for XTRONS APKs only apply where the stock APK is identical; untested on a device")
        return dict(tier="experimental", ok=True, hybrid=False, ref=prof, head="%s - experimental for %s units" % (prof["title"], brand), lines=lines)
    if prof["brand"] == brand and prof["device_version"] != dv:
        older = prof["device_version"] < dv
        return dict(tier="blocked", ok=False, hybrid=False, ref=None, head=prof["title"] + " - another firmware generation than your unit",
                    lines=lines + ["the device version marks the firmware generation: the boot firmware (tz, rpm, xbl) of %s and %s differs, so this package is not meant for your unit%s" %
                                   (prof["device_version"], dv, " and would downgrade it (rollback risk)" if older else ""), "keep your own generation and optimise that firmware"])
    if not cfg.get("hybrid", False):
        return dict(tier="blocked", ok=False, hybrid=False, ref=None, head=prof["title"] + " - not for your unit", lines=lines + ["a package of another brand/label is not put on your unit: keep your own firmware and optimise that (hybrid builds are off, config/firmware.json: hybrid)"])
    ref = reference(brand, dv, cfg)
    if not ref: return dict(tier="blocked", ok=False, hybrid=False, ref=None, head=prof["title"] + " - blocked: no firmware of your own unit known", lines=lines + ["a hybrid build needs the stock firmware of your unit as the base"])
    lines.append("/data layout is identical (%s): a hybrid build is possible - boot chain, vendor and hardware partitions stay those of your own firmware (%s); only system, system_ext and product come from this package" % (ulay, ref["title"]))
    lines.append("the package then carries your unit's device version %s; customer apps/MCU coupling of %s stay unverified" % (dv, prof["brand"]))
    return dict(tier="hybrid", ok=True, hybrid=True, ref=ref, head="%s - hybrid build for %s units (experimental)" % (prof["title"], brand), lines=lines)


def judge(info, unit_brand, dv=None, cfg=None):
    """-> (tier, headline, lines) for the TUI/CLI. tier: supported | experimental | hybrid | blocked | analysis | invalid."""
    cfg = cfg or config(); pl = plan(info, unit_brand, dv if dv is not None else default_version(unit_brand, cfg), cfg)
    return pl["tier"], pl["head"], pl["lines"]


def build_allowed(info, unit_brand, dv=None, cfg=None):
    """-> (allowed, experimental, reason)."""
    cfg = cfg or config(); pl = plan(info, unit_brand, dv if dv is not None else default_version(unit_brand, cfg), cfg)
    return pl["ok"], pl["tier"] != "supported", ("" if pl["ok"] else pl["head"])

def alias_info(aliases, info, meta):
    """Give alias apps the description and risk rating of the app they correspond to (in place)."""
    for new, old in (aliases or {}).items():
        if old in info and new not in info: info[new] = info[old] + " (variant of %s on this firmware)" % old
        if old in meta and new not in meta: meta[new] = meta[old]
