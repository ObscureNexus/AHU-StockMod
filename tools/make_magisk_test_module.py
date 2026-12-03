# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Builds a Magisk test module that magic-mounts the static v1.2 overlays into /product/overlay.
It is a TEST tool: it lets you try the static overlay form on a unit without flashing an image. It is not part of the build pipeline.
Usage: python3 -I tools/make_magisk_test_module.py [--out DIR]
Module 'ahu_stockmod_test_overlays': navigation bar size, SystemUI size (clock + Quick Settings), Recents spacing (roomy).
Rescue: remove /data/adb/modules/ahu_stockmod_test_overlays (adb shell su -c 'rm -rf ...') or switch the module off in the Magisk app."""
import argparse, hashlib, io, pathlib, zipfile
B = pathlib.Path(__file__).resolve().parent.parent
R = B if (B / "mod").is_dir() else B.parent
MID = "ahu_stockmod_test_overlays"
FILES = {"system/product/overlay/HctNavBar.apk": "mod/HctNavBar-large.apk",
         "system/product/overlay/HctSystemUI.apk": "mod/HctSystemUI-qs_large_clock.apk",
         "system/product/overlay/HctRecents.apk": "mod/HctRecents-roomy.apk"}
PROP = f"""id={MID}
name=AHU-StockMod test overlays
version=v1.2-dev
versionCode=1
author=AHU-StockMod authors
description=TEST: navigation bar size, SystemUI size and Recents spacing as static overlays in /product/overlay. Remove the module to undo.
"""
def build(out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); z = out / f"{MID}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        def add(name, data):
            i = zipfile.ZipInfo(name, (2026, 12, 3, 0, 0, 0)); i.external_attr = 0o644 << 16; i.compress_type = zipfile.ZIP_DEFLATED; f.writestr(i, data)
        add("module.prop", PROP)
        for dst, src in FILES.items():
            p = R / src
            if not p.is_file(): raise SystemExit(f"Missing: {src}")
            add(dst, p.read_bytes())
    print(z, z.stat().st_size, "bytes  sha256", hashlib.sha256(z.read_bytes()).hexdigest()); return z
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--out", default=str(B / "dist/magisk-test")); build(a.parse_args().out)
