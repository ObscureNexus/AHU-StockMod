#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Build a full CrAU-v2 A/B payload derived from the LF2 stock payload.

Selected partitions are replaced by new images (REPLACE_XZ / ZERO operations);
all other partitions, the dynamic-partition metadata and their blobs are carried
over byte-identically. The metadata and payload signatures use a supplied RSA key
(PKCS#1 v1.5 / SHA-256, as update_engine expects). Offline only; no device access.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import lzma
import struct
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

try:
    from tools.analyze_ota_payload import parse_message
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from analyze_ota_payload import parse_message

BLOCK = 4096
CHUNK = 2 * 1024 * 1024
OP_REPLACE_XZ = 8
OP_ZERO = 6


def varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def f_varint(number: int, value: int) -> bytes:
    return varint(number << 3) + varint(value)


def f_bytes(number: int, value: bytes) -> bytes:
    return varint(number << 3 | 2) + varint(len(value)) + value


def encode(fields: list[tuple[int, int, object]]) -> bytes:
    out = bytearray()
    for number, wire, value in fields:
        if wire == 0:
            out += f_varint(number, value)
        elif wire == 2:
            out += f_bytes(number, value)
        elif wire == 5:
            out += varint(number << 3 | 5) + value
        elif wire == 1:
            out += varint(number << 3 | 1) + value
        else:
            raise ValueError(f"unsupported wire type {wire}")
    return bytes(out)


def sign_digest(key_pem: Path, digest: bytes) -> bytes:
    """RSA PKCS#1 v1.5 signature over a precomputed SHA-256 digest."""
    with tempfile.TemporaryDirectory() as tmp:
        digest_file = Path(tmp) / "digest.bin"
        digest_file.write_bytes(digest)
        result = subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", str(key_pem), "-pkeyopt", "digest:sha256",
             "-in", str(digest_file)],
            check=True, capture_output=True,
        )
    return result.stdout


def signatures_blob(signature: bytes) -> bytes:
    inner = f_bytes(2, signature) + varint(3 << 3 | 5) + struct.pack("<I", len(signature))
    return f_bytes(1, inner)


def compress_chunk(args: tuple[int, bytes]) -> tuple[int, bytes | None]:
    index, data = args
    # update_engine (xz-embedded) lehnt CRC64 ab (XZ_OPTIONS_ERROR); Stock nutzt CHECK_NONE und 2-MiB-Wörterbuch.
    return index, lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE,
                                filters=[{"id": lzma.FILTER_LZMA2, "preset": 6, "dict_size": 2 * 1024 * 1024}])


def extent(start: int, count: int) -> bytes:
    return f_varint(1, start) + f_varint(2, count)


def new_partition_ops(image: Path, workers: int, blob_sink, blob_pos: list[int]) -> tuple[list[bytes], bytes, int]:
    size = image.stat().st_size
    if size % BLOCK:
        raise ValueError(f"{image} is not block aligned")
    whole = hashlib.sha256()
    data_by_index: dict[int, bytes] = {}

    def chunks():
        with image.open("rb") as handle:
            index = 0
            while True:
                data = handle.read(CHUNK)
                if not data:
                    return
                whole.update(data)
                data_by_index[index] = data
                yield index, data
                index += 1

    ops: list[bytes] = []
    with Pool(workers) as pool:
        for index, blob in pool.imap(compress_chunk, chunks(), chunksize=2):
            start = index * CHUNK // BLOCK
            count = min(CHUNK, size - index * CHUNK) // BLOCK
            # wie der Stock: nur REPLACE/REPLACE_XZ, keine ZERO-Operationen; unkomprimierbare Chunks roh (REPLACE)
            raw = data_by_index.pop(index)
            if len(blob) >= len(raw):
                blob, optype = raw, 0
            else:
                optype = OP_REPLACE_XZ
            ops.append(encode([
                (1, 0, optype), (2, 0, blob_pos[0]), (3, 0, len(blob)),
                (6, 2, extent(start, count)), (8, 2, hashlib.sha256(blob).digest()),
            ]))
            blob_sink.write(blob)
            blob_pos[0] += len(blob)
    info = f_varint(1, size) + f_bytes(2, whole.digest())
    return ops, info, size


def build(stock: Path, images: dict[str, Path], out: Path, key_pem: Path, timestamp: int, workers: int) -> dict:
    with stock.open("rb") as handle:
        header = handle.read(24)
        magic, version, manifest_size, metasig_size = struct.unpack(">4sQQI", header)
        if magic != b"CrAU" or version != 2:
            raise ValueError("stock payload is not CrAU v2")
        manifest = handle.read(manifest_size)
        handle.read(metasig_size)
        blobs_start = 24 + manifest_size + metasig_size

        top = parse_message(manifest)
        names = [dict((f, v) for f, _, v in parse_message(v)).get(1).decode() for f, _, v in top if f == 13]
        unknown = set(images) - set(names)
        if unknown:
            raise ValueError(f"partitions not in stock payload: {sorted(unknown)}")

        blobs_tmp = tempfile.NamedTemporaryFile(prefix="payload-blobs-", dir=out.parent, delete=False)
        pos = [0]
        new_top: list[tuple[int, int, object]] = []
        partition_summary: dict[str, dict] = {}
        try:
            with blobs_tmp:
                for number, wire, value in top:
                    if number == 4 or number == 5:
                        continue  # signatures_offset/size are appended below
                    if number == 14:
                        new_top.append((14, 0, timestamp))
                        continue
                    if number != 13:
                        new_top.append((number, wire, value))
                        if number == 12 and (value != 0):
                            raise ValueError("stock payload is not a minor-version-0 full payload")
                        continue
                    fields = parse_message(value)
                    name = next(v for f, _, v in fields if f == 1).decode()
                    if name in images:
                        ops, info, size = new_partition_ops(images[name], workers, blobs_tmp, pos)
                        new_fields: list[tuple[int, int, object]] = [(1, 2, name.encode()), (7, 2, info)]
                        new_fields += [(8, 2, op) for op in ops]
                        if any(f == 17 for f, _, _ in fields):
                            new_fields.append((17, 2, str(timestamp).encode()))
                        partition_summary[name] = {"mode": "replaced", "size": size, "ops": len(ops)}
                        new_top.append((13, 2, encode(new_fields)))
                        continue
                    rebuilt: list[tuple[int, int, object]] = []
                    for f, w, v in fields:
                        if f != 8:
                            rebuilt.append((f, w, v))
                            continue
                        op = parse_message(v)
                        offset = next((x for g, _, x in op if g == 2), None)
                        length = next((x for g, _, x in op if g == 3), 0)
                        if offset is None or not length:
                            rebuilt.append((8, 2, v))
                            continue
                        handle.seek(blobs_start + offset)
                        blob = handle.read(length)
                        if len(blob) != length:
                            raise ValueError("short read of stock blob")
                        op = [(g, ww, pos[0] if g == 2 else x) for g, ww, x in op]
                        blobs_tmp.write(blob)
                        pos[0] += length
                        rebuilt.append((8, 2, encode(op)))
                    partition_summary[name] = {"mode": "carried", "ops": sum(1 for f, _, _ in fields if f == 8)}
                    new_top.append((13, 2, encode(rebuilt)))
            # signatures_offset (4) / size (5) belong after block size (3); keep field order canonical.
            sig_size = len(signatures_blob(b"\0" * 256))
            insert_at = max(i for i, (f, _, _) in enumerate(new_top) if f == 3) + 1
            new_top[insert_at:insert_at] = [(4, 0, pos[0]), (5, 0, sig_size)]
            new_manifest = encode(new_top)

            new_header = struct.pack(">4sQQI", b"CrAU", 2, len(new_manifest), sig_size)
            metadata_digest = hashlib.sha256(new_header + new_manifest).digest()
            metasig = signatures_blob(sign_digest(key_pem, metadata_digest))
            if len(metasig) != sig_size:
                raise ValueError("unexpected metadata signature size")

            payload_hash = hashlib.sha256()   # FILE_HASH: ganze Datei
            sig_hash = hashlib.sha256()       # Payload-Signatur: ohne Metadaten-Signaturblock (wie AOSP/Stock)
            with out.open("wb") as sink:
                for part in (new_header, new_manifest, metasig):
                    sink.write(part)
                    payload_hash.update(part)
                    if part is not metasig:
                        sig_hash.update(part)
                with open(blobs_tmp.name, "rb") as blobs:
                    for block in iter(lambda: blobs.read(8 * 1024 * 1024), b""):
                        sink.write(block)
                        payload_hash.update(block)
                        sig_hash.update(block)
                payload_sig = signatures_blob(sign_digest(key_pem, sig_hash.digest()))
                sink.write(payload_sig)
                payload_hash.update(payload_sig)
        finally:
            Path(blobs_tmp.name).unlink(missing_ok=True)

    properties = (
        f"FILE_HASH={base64.b64encode(payload_hash.digest()).decode()}\n"
        f"FILE_SIZE={out.stat().st_size}\n"
        f"METADATA_HASH={base64.b64encode(metadata_digest).decode()}\n"
        f"METADATA_SIZE={len(new_header) + len(new_manifest)}\n"
    )
    out.with_name("payload_properties.txt").write_text(properties, encoding="utf-8")
    return {"output": str(out), "size": out.stat().st_size, "partitions": partition_summary,
            "max_timestamp": timestamp, "blob_bytes": pos[0]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", required=True, type=Path)
    parser.add_argument("--image", action="append", default=[], metavar="NAME=PATH")
    parser.add_argument("--key", required=True, type=Path, help="PEM private key")
    parser.add_argument("--timestamp", required=True, type=int)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    images = {}
    for item in args.image:
        name, _, path = item.partition("=")
        images[name] = Path(path)
    import json
    print(json.dumps(build(args.stock, images, args.out, args.key, args.timestamp, args.workers), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
