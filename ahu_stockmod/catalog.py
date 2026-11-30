# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""App catalog for firmware without a curated list: scans the app folders of the extracted stock images (read-only, debugfs) and merges them with config/debloat.json.
Known apps keep their stage and default; aliases (customer variants) copy those of the app they correspond to; everything else is stage F (not rated) and kept by default."""
import copy, subprocess
from .ctx import TMPBASE

DIRS = {"system": ["/system/app", "/system/priv-app"], "system_ext": ["/app", "/priv-app"], "product": ["/app", "/priv-app"]}


def _ls(img, dirs):
    cmd = TMPBASE / "catalog.cmds"; cmd.parent.mkdir(parents=True, exist_ok=True)
    cmd.write_text("".join(f"ls -p {d}\n" for d in dirs), encoding="utf8")
    out = subprocess.run(["debugfs", "-f", str(cmd), str(img)], capture_output=True, text=True).stdout
    res, cur = {}, None
    for l in out.splitlines():
        if l.startswith("debugfs: ls -p "): cur = l[len("debugfs: ls -p "):]; res[cur] = []
        elif cur is not None and l.startswith("/"):
            p = l.split("/")
            if len(p) > 6 and p[5] not in (".", "..") and p[2].startswith("04"): res[cur].append(p[5])
    return res


def scan(E):
    """-> {(partition, dir, name)} of the apps present in the extracted images in folder E."""
    found = set()
    for part, dirs in DIRS.items():
        img = E / f"{part}.img"
        if not img.is_file(): continue
        for d, names in _ls(img, dirs).items():
            for n in names: found.add((part, d.rsplit("/", 1)[-1], n))
    return found


def build(c, base_items):
    """-> item list for this firmware (same item format as config/debloat.json)."""
    known = {(i["partition"], i["dir"], i["name"]): i for i in base_items}; by_name = {}
    for k, i in known.items(): by_name.setdefault(i["name"], i)
    out = []
    for part, d, n in sorted(scan(c.SE)):
        it = known.get((part, d, n))
        if it: out.append(copy.deepcopy(it)); continue
        src = by_name.get(c.aliases.get(n, ""))
        item = {"id": f"{part}:{d}/{n}", "partition": part, "dir": d, "name": n, "stage": src["stage"] if src else "F", "remove": bool(src and src["remove"])}
        out.append(item)
    return out
