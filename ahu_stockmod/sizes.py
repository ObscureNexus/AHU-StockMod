# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Per-app size on disk: walks the app folders of the extracted images with debugfs (read-only). Result is cached next to the temp folder."""
import json, subprocess
from .ctx import PARTS, TMPBASE


def _ls(img, dirs):
    """-> {dir: [(name, is_dir, size)]} using one debugfs run for all dirs."""
    cmd = TMPBASE / "sizes.cmds"; cmd.parent.mkdir(parents=True, exist_ok=True)
    cmd.write_text("".join(f"ls -p {d}\n" for d in dirs), encoding="utf8")
    out = subprocess.run(["debugfs", "-f", str(cmd), str(img)], capture_output=True, text=True).stdout
    res, cur = {}, None
    for l in out.splitlines():
        if l.startswith("debugfs: ls -p "): cur = l[len("debugfs: ls -p "):]; res[cur] = []
        elif cur is not None and l.startswith("/"):
            p = l.split("/")
            if len(p) > 6 and p[5] not in (".", ".."): res[cur].append((p[5], p[2].startswith("04"), int(p[6] or 0)))
    return res


def app_sizes(deb_items, E):
    """-> {item id: bytes}. Needs the extracted images; raises OSError if they are missing."""
    key = {p: (E / f"{p}.img").stat().st_size for p in PARTS}
    cache = TMPBASE / "app_sizes.json"
    try:
        c = json.loads(cache.read_text(encoding="utf8"))
        if c.get("key") == key: return c["sizes"]
    except (OSError, ValueError): pass
    sizes = {}
    for part in PARTS:
        items = [i for i in deb_items if i["partition"] == part]
        pre = "/system" if part == "system" else ""
        total = {i["id"]: 0 for i in items}; todo = [(i["id"], f"{pre}/{i['dir']}/{i['name']}") for i in items]
        while todo:
            res = _ls(E / f"{part}.img", [d for _, d in todo]); nxt = []
            for iid, d in todo:
                for n, isdir, sz in res.get(d, []):
                    if isdir: nxt.append((iid, f"{d}/{n}"))
                    else: total[iid] += sz
            todo = nxt
        sizes.update(total)
    cache.write_text(json.dumps({"key": key, "sizes": sizes}), encoding="utf8")
    return sizes


def fmt(n):
    if n is None: return "   ...  "
    return ("%.1f MB" % (n / 2**20)) if n >= 100 * 1024 else ("%d KB" % (n // 1024))
