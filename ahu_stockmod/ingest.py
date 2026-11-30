# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Create a firmware profile (config/firmware.json) from an update.zip and its extracted images. Read-only on the images; writes config only with write=True.
Derived from the files: build, device version, customer id (system build.prop), /data layout (vendor fstab), boot-firmware fingerprints, customer app prefix.
Not derivable from the files (left as '?' unless given): MCU family. Never marks a profile as build_supported."""
import hashlib, json, re, subprocess
from collections import Counter
from pathlib import Path
from . import firmware
from .ctx import B, FWBASE

BOOTFW = ("xbl", "tz", "rpm", "devcfg")


def _cat(img, path):
    return subprocess.run(["debugfs", "-R", "cat " + path, str(img)], capture_output=True, text=True).stdout


def _prop(E, key):
    for img, path in (("system", "/system/build.prop"), ("system", "/build.prop"), ("vendor", "/build.prop"), ("product", "/etc/build.prop")):
        f = E / f"{img}.img"
        if f.is_file():
            m = re.search(r"^%s=(.*)$" % re.escape(key), _cat(f, path), re.M)
            if m: return m.group(1).strip()
    return None


def data_layout(E):
    """'f2fs+FBE' | 'f2fs' | 'ext4' | ... from the /data line of the vendor fstab."""
    v = E / "vendor.img"
    for name in ("fstab.emmc", "fstab.qcom", "fstab.default"):
        for l in _cat(v, "/etc/" + name).splitlines():
            f = l.split()
            if len(f) >= 4 and f[1] == "/data":
                fs = f[2]; enc = "fileencryption" in l or "forceencrypt" in l
                return fs + ("+FBE" if enc and fs == "f2fs" else "")
    return None


def _apps(E):
    from . import catalog
    return {n for _, _, n in catalog.scan(E)}


def customer_apps(E, ref_E):
    """Common name prefix of the apps that exist only in this firmware (e.g. 'ZST27*'), or '?'."""
    if not ref_E or not (ref_E / "system.img").is_file(): return "?"
    extra = _apps(E) - _apps(ref_E)
    pre = Counter(m.group(1) for n in extra for m in [re.match(r"^([A-Za-z]+\d+)", n)] if m)
    return (pre.most_common(1)[0][0] + "*") if pre else "?"


def _rel(stock_dir):
    """stock_dir as stored in the profile: relative to _firmware/ (brand/package) when the folder lies inside it, else just its name."""
    p = Path(stock_dir).resolve()
    try: return str(p.relative_to(FWBASE.resolve()))
    except ValueError: return p.name


def make_profile(zip_path, brand, stock_dir, mcu="?", apps=None, root=None):
    """-> (profile dict, notes list). stock_dir must hold extracted-images/."""
    info = firmware.zip_info(zip_path)
    if "error" in info: raise SystemExit("not an A/B OTA: " + info["error"])
    cfg = firmware.config()
    if not firmware.in_family(info, cfg): raise SystemExit("not a firmware of the known HCT QCM6125 family (pre-device %s, build %s)" % (info.get("pre_device"), info.get("post_build")))
    E = Path(stock_dir) / "extracted-images"
    if not (E / "system.img").is_file(): raise SystemExit("no extracted images in %s\n  run: ahu-stockmod extract <update.zip> <folder>" % stock_dir)
    notes = []
    cid = _prop(E, "ro.product.customer.id") or "?"; dv = _prop(E, "ro.build.device.version") or info["device_version"]
    if dv != info["device_version"]: notes.append("device version in build.prop (%s) differs from the OTA metadata (%s)" % (dv, info["device_version"]))
    lay = data_layout(E) or "?"
    if lay == "?": notes.append("/data layout not found in the vendor fstab - set data_layout by hand")
    fw = {}
    for n in BOOTFW:
        f = E / f"{n}.img"
        if f.is_file(): fw[n] = hashlib.sha256(f.read_bytes()).hexdigest()[:8]
    ref = firmware.reference("XTRONS", None, cfg)
    ref_E = None
    if ref:
        cand = (root or FWBASE) / ref["stock_dir"] / "extracted-images"
        ref_E = cand if cand.is_dir() else None
    ca = apps or customer_apps(E, ref_E)
    if ca == "?": notes.append("customer app prefix not detected - set customer_apps by hand")
    if mcu == "?": notes.append("MCU family cannot be read from the files - pass --mcu")
    date = (re.search(r"eng\.hct\.(\d{8})", info["post_build"]) or [None, "unknown"])[1]
    slug = re.sub(r"[^a-z0-9.]+", "-", ("%s-%s-%s-%s" % (re.sub(r"[^a-z0-9]", "", brand.lower()), cid, dv, date)).lower()).strip("-")
    prof = {"id": slug, "brand": brand, "title": "%s %s %s (%s)" % (brand, cid, dv, date), "post_build": info["post_build"], "customer_id": cid, "device_version": dv,
            "mcu_family": mcu, "customer_apps": ca, "build_supported": False, "data_layout": lay, "stock_dir": _rel(stock_dir),
            "preinit_device": (ref or {}).get("preinit_device", ""), "bootfw_sha256_prefix": fw}
    if ":13/" not in info["post_build"]:
        prof["analysis_only"] = True; prof["note"] = "Android %s package of the HCT QCM6125 family: documented and recognised, but the builder works on Android 13 packages only" % (re.search(r":(\d+)/", info["post_build"]) or [0, "?"])[1]
        notes.append("not an Android 13 package: marked analysis_only")
    if prof["preinit_device"]: notes.append("preinit_device copied from the XTRONS reference - not verified for this brand")
    same = [p["id"] for p in cfg["profiles"] if p["brand"] != brand and all(p["bootfw_sha256_prefix"].get(k) == v for k, v in fw.items() if k in ("tz", "rpm"))]
    if same: notes.append("same tz/rpm (firmware generation) as: " + ", ".join(same))
    return prof, notes


def write_profile(prof):
    """Append the profile (and its brand/layout entry) to config/firmware.json. Refuses duplicates."""
    p = B / "config/firmware.json"; cfg = json.loads(p.read_text(encoding="utf8"))
    if any(x["id"] == prof["id"] or x["post_build"] == prof["post_build"] for x in cfg["profiles"]): raise SystemExit("a profile for this build already exists in config/firmware.json")
    cfg["profiles"].append(prof)
    if prof["brand"] not in cfg["brands"]: cfg["brands"].append(prof["brand"])
    if prof["data_layout"] != "?": cfg.setdefault("layouts", {}).setdefault(prof["brand"], {}).setdefault(prof["device_version"], prof["data_layout"])
    p.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n", encoding="utf8"); return p
