# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Read update.zip: unpack the ZIP (-> <dst>/update) and extract all partitions from payload.bin (-> <dst>/extracted-images).
Full OTAs only (REPLACE/REPLACE_BZ/REPLACE_XZ/ZERO)."""
import bz2, hashlib, lzma, struct, sys, zipfile
from pathlib import Path
from .ctx import TOOLS
sys.path.insert(0, str(TOOLS))
from analyze_ota_payload import parse_message  # noqa: E402

BLOCK = 4096
DEC = {0: lambda b: b, 1: bz2.decompress, 8: lzma.decompress}


def unpack_zip(zip_path, dst):
    update = Path(dst) / "update"
    if update.exists() and any(update.iterdir()):
        raise SystemExit(f"{update} is not empty - choose another destination or remove it yourself.")
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if "payload.bin" not in names: raise SystemExit("No payload.bin in the ZIP - not an A/B OTA.")
        for n in names:
            if Path(n).is_absolute() or ".." in Path(n).parts: raise SystemExit(f"Unsafe path in ZIP: {n}")
        z.extractall(update)
    return update


def extract_payload(payload, out_dir, only=None):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    res = {}
    with open(payload, "rb") as h:
        magic, ver, msz, mdsz = struct.unpack(">4sQQI", h.read(24))
        if magic != b"CrAU" or ver != 2: raise SystemExit("payload.bin is not CrAU v2")
        manifest = h.read(msz); blobs = 24 + msz + mdsz
        for f, _, pmsg in parse_message(manifest):
            if f != 13: continue
            fields = parse_message(pmsg)
            name = next(v for g, _, v in fields if g == 1).decode()
            if only and name not in only: continue
            info = parse_message(next(v for g, _, v in fields if g == 7))
            size = next(v for g, _, v in info if g == 1); want = next(v for g, _, v in info if g == 2)
            dst = out_dir / f"{name}.img"; sha = hashlib.sha256()
            with open(dst, "wb") as o:
                o.truncate(size)
                for g, _, opb in fields:
                    if g != 8: continue
                    op = parse_message(opb); typ = next(v for k, _, v in op if k == 1)
                    if typ == 6: continue  # ZERO: file is already zero
                    if typ not in DEC: raise SystemExit(f"{name}: operation type {typ} not supported (full OTA only)")
                    off = next(v for k, _, v in op if k == 2); ln = next(v for k, _, v in op if k == 3)
                    h.seek(blobs + off); data = DEC[typ](h.read(ln)); cur = 0
                    for e in (parse_message(v) for k, _, v in op if k == 6):
                        start = next((v for k, _, v in e if k == 1), 0); num = next(v for k, _, v in e if k == 2)
                        o.seek(start * BLOCK); o.write(data[cur:cur + num * BLOCK]); cur += num * BLOCK
            with open(dst, "rb") as r:
                for c in iter(lambda: r.read(8 << 20), b""): sha.update(c)
            if sha.digest() != want: raise SystemExit(f"{name}: SHA-256 does not match the manifest")
            res[name] = size
    return res
