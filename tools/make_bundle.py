# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Builds dist/ahu-stockmod.pyz: a single file (code + helper files). Usage: python3 -I tools/make_bundle.py
On first start it unpacks the helper files (about 320 MB, once) to ~/.cache/ahu-stockmod/ (override: AHU_STOCKMOD_CACHE); afterwards only update.zip is needed in the same folder."""
import json, sys, zipfile, stat, lzma, struct
from pathlib import Path
B = Path(__file__).resolve().parent.parent; R = B.parent; D = B / "dist"; D.mkdir(exist_ok=True)
pipe = json.loads((B / "config/pipeline.json").read_text()); pat = json.loads((B / "config/patches.json").read_text())
assets = {  # path in archive (relative to QCM6125/)
    "host-tools/linux-x86/bin/avbtool": None, "host-tools/linux-x86/bin/fec": None, "host-tools/linux-x86/bin/aapt2": None,
    "host-tools/linux-x86/framework/signapk.jar": None,
    "baseline/testkey.pem": None, "baseline/testkey_pub.pem": None, "mod/pk2048.bin": None,
    "host-tools/keys/avb/testkey_rsa2048.pem": None, "host-tools/keys/avb/testkey_rsa4096.pem": None, "host-tools/src/unpack_bootimg.py": None,      # last two: ROCO K706 backend "host-tools/keys/platform/testkey.x509.pem": None, "host-tools/keys/platform/testkey.pk8": None, "host-tools/keys/platform/platform.x509.pem": None, "host-tools/keys/platform/platform.pk8": None,
    pipe["boot"]: None, pipe["vbmeta"]: None,
    pipe["vbmeta_key"]: None,
}
for f in sorted((R / "host-tools/linux-x86/lib64").iterdir()): assets[f"host-tools/linux-x86/lib64/{f.name}"] = None
for t in ("build_lf2_derived_payload", "verify_derived_payload", "build_ota_zip", "analyze_ota_payload"): assets[f"qcm6125-hctgs-research/tools/{t}.py"] = None
for k in ("launcher3qs", "overview_scale_overlay", "split_screen_overlay", "systemui_overlay", "recents_spacing_overlay", "navbar_overlay", "volume_overlay", "statusbar_extras"):
    for v in pat[k]["variants"].values(): assets[v] = None
    for alt in pat[k].get("by_sha", {}).values():
        for n, v in alt.items():
            if not n.startswith("_"): assets[v] = None
for k in ("settings_dev_tile", "vulcan_launcher", "hct_werkzeuge"): assets[pat[k]["apk"]] = None
# User apps: only the built-in Magisk app from patches.json; everything else is detected next to the tool at runtime.
for f, a in pat["user_apps"]["apps"].items(): assets[f"{pat['user_apps']['dir']}/{f}"] = None
# The status-bar patch variants (SystemUI dex files, 20 near-identical ZIPs, 44 MB) are shipped as ONE solid LZMA blob (about 4 MB) and rebuilt on first start.
SBV = sorted({v for v in pat["statusbar_extras"]["variants"].values()} | {v for alt in pat["statusbar_extras"].get("by_sha", {}).values() for n, v in alt.items() if not n.startswith("_")})
for p in SBV: assets.pop(p, None)
for p in list(assets) + SBV:
    if not (R / p).is_file(): sys.exit(f"Missing: {R/p}")
out = D / "ahu-stockmod.pyz"
fh = open(out, "wb"); fh.write(b"#!/usr/bin/env python3\n")
with zipfile.ZipFile(fh, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    z.writestr("__main__.py", "import sys\nfrom ahu_stockmod.cli import main\nsys.exit(main())\n")
    for f in sorted((B / "ahu_stockmod").rglob("*.py")): z.write(f, f"ahu_stockmod/{f.relative_to(B / 'ahu_stockmod').as_posix()}")          # incl. roco/
    import io as _io
    _b = _io.BytesIO()
    with zipfile.ZipFile(_b, "w", zipfile.ZIP_DEFLATED) as _z:          # corresponding source of HctWerkzeuge.apk (GPL-3.0-or-later): sources, resources, manifest, build scripts, licence
        _w = R / "werkzeug"
        for _p in sorted(list((_w / "src").rglob("*.java")) + list((_w / "res").rglob("*")) + [_w / "AndroidManifest.xml", _w / "build_app.py", _w / "build_manual.py", _w / "make_catalog.py", _w / "LICENSE", _w / "LICENSE.md"]):
            if _p.is_file(): _z.write(_p, "werkzeug/" + _p.relative_to(_w).as_posix())
    z.writestr("assets/AHU-StockMod/licenses/werkzeug-source.zip", _b.getvalue())
    for extra in ("LICENSE", "THIRD_PARTY.md", "licenses/GPL-3.0.txt", "licenses/Vulcan-MIT.txt", "RESCUE_K706.md", "TEST_K706_GERAET.md"): z.write(B / extra, f"assets/AHU-StockMod/{extra}")
    for f in ("pipeline", "debloat", "patches", "profile", "protect", "app_info", "presets", "firmware", "roco", "roco_debloat", "roco_uad", "licenses"): z.write(B / f"config/{f}.json", f"assets/AHU-StockMod/config/{f}.json")
    # The Launcher3QuickStep variants differ only in a few byte ranges: ship one base file and a small delta per variant (rebuilt and SHA-256 checked on first start).
    sys.path.insert(0, str(B)); from ahu_stockmod import delta
    l3 = sorted(v for v in pat["launcher3qs"]["variants"].values()); l3base = next((v for v in l3 if v.endswith("gridonly.apk")), l3[0]); basebytes = (R / l3base).read_bytes()
    hdr, body = [], []
    for p in SBV:
        with zipfile.ZipFile(R / p) as zv: ents = [(n, zv.read(n)) for n in zv.namelist()]
        hdr.append({"path": p, "entries": [[n, len(b)] for n, b in ents]}); body += [b for _, b in ents]
    hj = json.dumps(hdr).encode(); raw = struct.pack("<I", len(hj)) + hj + b"".join(body)
    z.writestr(zipfile.ZipInfo("assets/sbvariants.xz"), lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32, filters=[{"id": lzma.FILTER_LZMA2, "preset": 6, "dict_size": 64 * 2**20}]), compress_type=zipfile.ZIP_STORED)
    for p in assets:
        if p in l3 and p != l3base and (R / p).stat().st_size == len(basebytes): z.writestr("assets/" + p + ".delta", delta.make(l3base, basebytes, (R / p).read_bytes()))
        else: z.write(R / p, "assets/" + p)
fh.close(); out.chmod(out.stat().st_mode | stat.S_IXUSR)
print(out, round(out.stat().st_size / 2**20), "MiB;", len(assets), "helper files")
