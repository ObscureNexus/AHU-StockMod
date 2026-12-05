# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Detect additional APKs placed next to the tool (same folder as the .pyz / current directory)."""
import hashlib, re, subprocess, zipfile
from pathlib import Path
from .ctx import R, BASE

MAX_APK_MB = 400


def _aapt(apk):
    r = subprocess.run([str(R / "host-tools/linux-x86/bin/aapt2"), "dump", "badging", str(apk)], capture_output=True, text=True)
    if r.returncode != 0: return None
    t = r.stdout
    pkg = re.search(r"^package: name='([^']+)'", t, re.M)
    lab = re.search(r"^application-label:'([^']*)'", t, re.M)
    ver = re.search(r"versionName='([^']*)'", t)
    abis = re.search(r"^native-code: (.*)$", t, re.M)
    msdk = re.search(r"^minSdkVersion:'(\d+)'", t, re.M)
    return {"package": pkg.group(1) if pkg else None, "label": lab.group(1) if lab else None, "version": ver.group(1) if ver else "",
            "abis": re.findall(r"'([^']+)'", abis.group(1)) if abis else [], "min_sdk": int(msdk.group(1)) if msdk else None,
            "split": bool(re.search(r"^package: .*split='", t, re.M))}


_MEMO = {}          # (path, mtime_ns, size) -> detected data: aapt2 and the hash only run again when a file changes


def _one(p):
    st = p.stat(); key = (str(p.resolve()), st.st_mtime_ns, st.st_size)
    if key in _MEMO: return dict(_MEMO[key])
    d = {"file": p.name, "path": str(p.resolve()), "size": st.st_size, "problem": ""}
    try:
        if d["size"] > MAX_APK_MB * 2**20: d["problem"] = f"larger than {MAX_APK_MB} MB"
        elif not zipfile.is_zipfile(p): d["problem"] = "not a valid APK (not a zip file)"
        else:
            m = _aapt(p)
            if not m or not m["package"]: d["problem"] = "no package info (aapt2 could not read it)"
            else:
                d.update(m)
                if m["abis"] and "arm64-v8a" not in m["abis"]: d["problem"] = "no arm64-v8a native code (%s) - will not run on this device" % ",".join(m["abis"])
    except Exception as e: d["problem"] = str(e)
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(8 << 20), b""): h.update(c)
    d["sha256"] = h.hexdigest(); d.setdefault("package", None); d.setdefault("label", p.stem); d.setdefault("version", "")
    _MEMO[key] = d
    return dict(d)


def scan(folder=None, builtin=()):
    """-> list of dict(file, path, size, sha256, package, label, version, problem). Skips files named in `builtin`."""
    return [_one(p) for p in sorted(Path(folder or BASE).glob("*.apk")) if p.name not in builtin]


def merge_into_patches(pat, found):
    """Adds detected APKs to pat['user_apps']['apps'] (key = file name, 'path' absolute). Invalid ones are not added. Keeps existing 'on' choices."""
    apps = pat["user_apps"]["apps"]
    for k in [k for k, a in apps.items() if a.get("external")]: del apps[k]   # re-detect from scratch
    for d in found:
        if d["problem"]: continue
        apps[d["file"]] = {"name": f"{d['label']} {d['version']}".strip(), "package": d["package"], "on": True, "external": True, "path": d["path"], "sha256": d["sha256"]}
    return pat
