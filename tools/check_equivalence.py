# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Checks that the default profile yields the same removal list as the original pipeline (mod/build_images.py). Read-only."""
import importlib.util, pathlib, sys
B = pathlib.Path(__file__).resolve().parent.parent; R = B.parent
def imp(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
sys.path.insert(0, str(B)); from ahu_stockmod import images as new_i; from ahu_stockmod.ctx import Ctx; old = imp("old", R / "mod/build_images.py"); c = Ctx()
nr = new_i.removals(c.deb, c.prof); ok = True
for part, s in old.SPEC.items():
    pre = "/system" if part == "system" else ""
    want = set(s["rm"]) | ({"/app/Chrome"} if part == "product" else set())
    for n in old.G1:
        for d in ("app", "priv-app"):
            if any(x == n for x, _ in old.ls(R / f"_firmware/xtrons/lf2-15_SC138_V2_13_(20260717)-ota/extracted-images/{part}.img", f"{pre}/{d}")): want.add(f"{pre}/{d}/{n}")
    got = set(nr[part]); print(part, "old", len(want), "new", len(got), "only old:", sorted(want - got), "only new:", sorted(got - want)); ok &= want == got
print("EQUAL" if ok else "DIFFERENT"); sys.exit(0 if ok else 1)
