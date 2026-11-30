# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Reads (read-only, debugfs -R) all folders under app/priv-app/... of the stock images and writes build/scan.json.
Usage: python3 -I tools/scan_images.py"""
import subprocess, json, os, pathlib
B = pathlib.Path(__file__).resolve().parent.parent; R = B.parent
os.environ["PATH"] = str(R / "host-tools/linux-x86/bin") + ":" + os.environ["PATH"]
E = next(R.glob("lf2-15*/extracted-images"))
def ls(img, path):
    out = subprocess.run(["debugfs", "-R", f"ls -p {path}", str(img)], capture_output=True, text=True).stdout
    res = []
    for l in out.splitlines():
        p = l.split("/")
        if len(p) > 6 and p[5] not in (".", "..") and p[2].startswith("04"): res.append(p[5])
    return res
rows = []
for part, pre in (("system", "/system"), ("system_ext", ""), ("product", "")):
    img = E / f"{part}.img"
    for d in ("app", "priv-app", "bundled_persist-app", "bundled-app"):
        for n in ls(img, f"{pre}/{d}"): rows.append({"partition": part, "dir": d, "name": n})
(B / "build").mkdir(exist_ok=True)
(B / "build/scan.json").write_text(json.dumps(rows, indent=1))
print(len(rows), "folders")
