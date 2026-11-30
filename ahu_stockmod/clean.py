# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Clean-up of what the builder keeps on disk besides your own files: the helper-file cache (bundle only), temporary work files, saved profiles.
Never touched: stock folders, build output (out/), the K706 key vault, the firmware zips. Every target is checked by name and marker before anything is deleted."""
import os, shutil
from pathlib import Path
from .ctx import FROZEN, B, R, BASE, TMPBASE


def _size(p):
    t = 0
    for r, ds, fs in os.walk(p, onerror=lambda e: None):
        for f in fs:
            try: t += os.lstat(os.path.join(r, f)).st_size
            except OSError: pass
    return t


def _cache_dirs():
    """Helper-file cache dirs of the bundle: every <id> folder with a .stamp below the cache base (same rule as ctx._cache_root), plus the fallback next to the .pyz."""
    if not FROZEN: return []
    from .ctx import ARCHIVE
    base = Path(os.environ.get("AHU_STOCKMOD_CACHE") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ahu-stockmod")
    out = [d for d in (sorted(base.iterdir()) if base.is_dir() else []) if d.is_dir() and (d / ".stamp").is_file()]
    fb = ARCHIVE.parent / ".ahu-stockmod"
    if fb.is_dir() and (fb / ".stamp").is_file(): out.append(fb)
    return out


def targets():
    """-> list of dict(id, title, paths, size, note, exits). exits: the running program needs these files, so it must quit afterwards."""
    t = []
    cd = _cache_dirs()
    if cd: t.append(dict(id="cache", title="helper-file cache (rebuilt from the .pyz at the next start)", paths=cd, size=sum(_size(p) for p in cd), exits=True,
                         note="also removes saved profiles kept in it; the program quits afterwards"))
    tmp = [p for p in ((TMPBASE,) if TMPBASE.is_dir() else ()) if p.name in (".ahu-stockmod-tmp", ".tmp")]
    if tmp: t.append(dict(id="tmp", title="temporary work files of aborted builds", paths=tmp, size=sum(_size(p) for p in tmp), exits=False, note=""))
    prof = B / "config" / "profiles"
    if not FROZEN and prof.is_dir() and any(prof.iterdir()):
        t.append(dict(id="profiles", title="saved profiles (config/profiles)", paths=[prof], size=_size(prof), exits=False, note="your selections; the shipped config is not touched"))
    return t


def remove(target):
    """Delete one target. -> number of paths removed. Refuses anything that does not look like what targets() produced."""
    n = 0
    for p in target["paths"]:
        p = Path(p).resolve()
        ok = {"cache": (p / ".stamp").is_file(), "tmp": p.name in (".ahu-stockmod-tmp", ".tmp"), "profiles": p.name == "profiles" and p.parent.name == "config"}[target["id"]]
        if not ok or p in (Path("/"), Path.home()) or len(p.parts) < 3: raise SystemExit("refusing to delete %s" % p)
        if target["id"] == "profiles":
            for f in p.iterdir(): shutil.rmtree(f) if f.is_dir() else f.unlink()
        else: shutil.rmtree(p, ignore_errors=True)
        n += 1
    return n


def fmt(n):
    return "%.0f MB" % (n / 2**20) if n >= 2**20 else "%d KB" % max(1, n // 1024)
