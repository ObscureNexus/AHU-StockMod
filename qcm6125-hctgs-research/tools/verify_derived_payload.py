#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Independently verify a derived CrAU-v2 payload: signatures, blob layout, op hashes, full reconstruction."""
from __future__ import annotations
import argparse, base64, bz2, hashlib, json, lzma, struct, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_ota_payload import parse_message

BLOCK = 4096


def verify_sig(pub: Path, data_hash_input: Path, sig: bytes) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        sf = Path(tmp) / "s"; sf.write_bytes(sig)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(sf), str(data_hash_input)],
                           capture_output=True, text=True)
    return "Verified OK" in r.stdout


def sig_from_blob(blob: bytes) -> bytes:
    outer = parse_message(blob)
    inner = parse_message(next(v for f, _, v in outer if f == 1))
    return next(v for f, _, v in inner if f == 2)


def run(payload: Path, pub: Path, images: dict[str, Path], properties: Path | None) -> dict:
    report: dict = {"checks": {}, "partitions": {}}
    ok = report["checks"]
    size = payload.stat().st_size
    with payload.open("rb") as h:
        header = h.read(24)
        magic, ver, msz, mdsz = struct.unpack(">4sQQI", header)
        manifest = h.read(msz); metasig = h.read(mdsz)
        blobs_start = 24 + msz + mdsz
        top = parse_message(manifest)
        t = {}
        for f, _, v in top:
            t.setdefault(f, []).append(v)
        ok["header"] = magic == b"CrAU" and ver == 2
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "meta"; md.write_bytes(header + manifest)
            ok["metadata_signature"] = verify_sig(pub, md, sig_from_blob(metasig))
            sig_off, sig_size = t[4][0], t[5][0]
            h.seek(blobs_start + sig_off); psig = h.read(sig_size)
            ok["signature_blob_at_end"] = blobs_start + sig_off + sig_size == size
            body = Path(tmp) / "body"
            digest = hashlib.sha256()
            # Die Payload-Signatur deckt Header+Manifest+Blobs ab, OHNE den Metadaten-Signaturblock (am Stock verifiziert).
            h.seek(0); head = h.read(24 + msz); h.seek(blobs_start); remaining = sig_off
            with body.open("wb") as bf:
                bf.write(head); digest.update(head)
                while remaining:
                    chunk = h.read(min(8 << 20, remaining)); remaining -= len(chunk)
                    bf.write(chunk); digest.update(chunk)
            ok["payload_signature"] = verify_sig(pub, body, sig_from_blob(psig))
        ok["block_size"] = t[3][0] == BLOCK
        expected_offset = 0
        layout_ok = True; hashes_ok = True
        for pmsg in t[13]:
            fields = parse_message(pmsg)
            name = next(v for f, _, v in fields if f == 1).decode()
            info = parse_message(next(v for f, _, v in fields if f == 7))
            psize = next(v for f, _, v in info if f == 1); phash = next(v for f, _, v in info if f == 2)
            out = hashlib.sha256(); image = bytearray(psize)
            for f, _, opb in fields:
                if f != 8: continue
                op = parse_message(opb)
                typ = next(v for g, _, v in op if g == 1)
                dst = [parse_message(v) for g, _, v in op if g == 6]
                ext = [(next((v for g, _, v in e if g == 1), 0), next(v for g, _, v in e if g == 2)) for e in dst]
                if typ == 6:
                    continue  # ZERO: image already zeroed
                off = next(v for g, _, v in op if g == 2); ln = next(v for g, _, v in op if g == 3)
                if off != expected_offset: layout_ok = False
                expected_offset += ln
                h.seek(blobs_start + off); blob = h.read(ln)
                shash = next((v for g, _, v in op if g == 8), None)
                if shash is not None and hashlib.sha256(blob).digest() != shash: hashes_ok = False
                data = {0: lambda b: b, 1: bz2.decompress, 8: lzma.decompress}[typ](blob)
                cursor = 0
                for start, num in ext:
                    image[start * BLOCK:(start + num) * BLOCK] = data[cursor:cursor + num * BLOCK]; cursor += num * BLOCK
                if cursor != len(data): hashes_ok = False
            actual = hashlib.sha256(image).digest()
            entry = {"size": psize, "manifest_hash_match": actual == phash}
            if name in images:
                entry["matches_target_image"] = hashlib.sha256(images[name].read_bytes()).digest() == actual
            report["partitions"][name] = entry
        ok["blob_offsets_sequential"] = layout_ok and expected_offset == sig_off
        ok["op_hashes_and_extents"] = hashes_ok
    if properties:
        props = dict(l.split("=", 1) for l in properties.read_text().split())
        ok["properties_file_hash"] = props["FILE_HASH"] == base64.b64encode(hashlib.sha256(payload.read_bytes()).digest()).decode()
        ok["properties_size"] = int(props["FILE_SIZE"]) == size
        ok["properties_metadata_size"] = int(props["METADATA_SIZE"]) == 24 + msz
        ok["properties_metadata_hash"] = props["METADATA_HASH"] == base64.b64encode(hashlib.sha256(header + manifest).digest()).decode()
    report["all_checks_pass"] = all(ok.values()) and all(
        p["manifest_hash_match"] and p.get("matches_target_image", True) for p in report["partitions"].values())
    return report


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--payload", type=Path, required=True)
    ap.add_argument("--pubkey", type=Path, required=True); ap.add_argument("--properties", type=Path)
    ap.add_argument("--image", action="append", default=[], metavar="NAME=PATH"); ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    imgs = {n: Path(p) for n, _, p in (i.partition("=") for i in a.image)}
    r = run(a.payload, a.pubkey, imgs, a.properties)
    text = json.dumps(r, indent=2, sort_keys=True); print(text)
    if a.json: a.json.write_text(text + "\n")
    return 0 if r["all_checks_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
