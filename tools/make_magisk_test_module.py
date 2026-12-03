# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Builds a Magisk test module that magic-mounts the static v1.2 overlays into /product/overlay.
It is a TEST tool: it lets you try the static overlay form on a unit without flashing an image. It is not part of the build pipeline.
Usage: python3 -I tools/make_magisk_test_module.py overlays|statusbar [--stock-apk FILE --variant NAME] [--out DIR]
Module 'ahu_stockmod_test_overlays': navigation bar size, SystemUI size (clock + Quick Settings), Recents spacing (roomy).
Module 'ahu_stockmod_test_statusbar': the stock HCT SystemUI APK (pulled from the unit, SHA-256 must be the one the patch was made for) with the status-bar dex files of the variant, signed with the platform key, under system/system_ext/priv-app/HCTSystemUIMsm13/.
Rescue: remove /data/adb/modules/ahu_stockmod_test_overlays (adb shell su -c 'rm -rf ...') or switch the module off in the Magisk app."""
import argparse, hashlib, io, pathlib, zipfile
B = pathlib.Path(__file__).resolve().parent.parent
R = B if (B / "mod").is_dir() else B.parent
FILES = {"system/product/overlay/HctNavBar.apk": "mod/HctNavBar-large.apk",
         "system/product/overlay/HctSystemUI.apk": "mod/HctSystemUI-qs_large_clock.apk",
         "system/product/overlay/HctRecents.apk": "mod/HctRecents-roomy.apk"}
PROPS = {"overlays": ("ahu_stockmod_test_overlays", "AHU-StockMod test overlays", "TEST: navigation bar size, SystemUI size and Recents spacing as static overlays in /product/overlay. Remove the module to undo."),
         "statusbar": ("ahu_stockmod_test_statusbar", "AHU-StockMod test status bar", "TEST: patched HCT SystemUI (status-bar extras). Remove the module to undo.")}
APK_PATH = "system/system_ext/priv-app/HCTSystemUIMsm13/HCTSystemUIMsm13.apk"
def modprop(kind):
    mid, name, desc = PROPS[kind]
    return f"""id={mid}
name={name}
version=v1.2-dev
versionCode=1
author=AHU-StockMod authors
description={desc}
"""
def patched_apk(stock_apk, variant):
    """Same recipe as images.statusbar_apk: dex files of the variant replace/add entries, signature entries dropped, signed with the platform key."""
    import json, re, subprocess, tempfile
    pat = json.loads((B / "config/patches.json").read_text(encoding="utf8"))["statusbar_extras"]
    sha = hashlib.sha256(pathlib.Path(stock_apk).read_bytes()).hexdigest()
    if sha != pat["stock_apk"]["sha256"]: raise SystemExit(f"The stock APK is not the one the default patch was made for ({sha}).")
    zp_path = R / pat["variants"][variant]
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="sbmod_")); unsigned = tmp / "u.apk"; out = tmp / "HCTSystemUIMsm13.apk"
    with zipfile.ZipFile(zp_path) as zp: new = {n: zp.read(n) for n in zp.namelist()}
    with zipfile.ZipFile(stock_apk) as zi, zipfile.ZipFile(unsigned, "w") as zo:
        for it in zi.infolist():
            if it.filename.startswith("META-INF/") and re.search(r"\.(SF|RSA|DSA|EC)$|MANIFEST\.MF$", it.filename): continue
            zo.writestr(it, new.pop(it.filename) if it.filename in new else zi.read(it.filename), compress_type=it.compress_type)
        for n, data in new.items(): zo.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)
    k = R / "host-tools/keys/platform"
    subprocess.run(["java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", str(R / "host-tools/linux-x86/framework/signapk.jar"), "-a", "4", "--min-sdk-version", "33",
                    str(k / "platform.x509.pem"), str(k / "platform.pk8"), str(unsigned), str(out)], check=True, stderr=subprocess.DEVNULL)
    return out.read_bytes()
def build(out, kind="overlays", stock_apk=None, variant="day_time_netspeed"):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); z = out / f"{PROPS[kind][0]}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        def add(name, data):
            i = zipfile.ZipInfo(name, (2026, 12, 3, 0, 0, 0)); i.external_attr = 0o644 << 16; i.compress_type = zipfile.ZIP_DEFLATED; f.writestr(i, data)
        add("module.prop", modprop(kind))
        if kind == "statusbar":
            if not stock_apk: raise SystemExit("--stock-apk is required")
            add(APK_PATH, patched_apk(stock_apk, variant))
        for dst, src in (FILES.items() if kind == "overlays" else ()):
            p = R / src
            if not p.is_file(): raise SystemExit(f"Missing: {src}")
            add(dst, p.read_bytes())
    print(z, z.stat().st_size, "bytes  sha256", hashlib.sha256(z.read_bytes()).hexdigest()); return z
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("kind", nargs="?", default="overlays", choices=sorted(PROPS)); a.add_argument("--stock-apk"); a.add_argument("--variant", default="day_time_netspeed"); a.add_argument("--out", default=str(B / "dist/magisk-test")); r = a.parse_args(); build(r.out, r.kind, r.stock_apk, r.variant)
