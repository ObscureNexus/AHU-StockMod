# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Tiny binary delta for files of equal length that differ in a few places (the Launcher3QuickStep variants differ only in classes5.dex and the v1 signature):
the bundle stores one base file and, per variant, only the changed byte ranges. apply() rebuilds the exact file and checks its SHA-256."""
import hashlib, struct, zlib

MAGIC = b"QDL1"


def make(base_rel, base, target):
    """-> delta bytes: target = base with ranges replaced. base_rel: path of the base file below the cache root."""
    assert len(base) == len(target), "delta needs files of equal length"
    ranges, i, n, step = [], 0, len(base), 4096
    while i < n:
        j = min(i + step, n)
        if base[i:j] != target[i:j]:
            lo = i
            while lo < j and base[lo] == target[lo]: lo += 1
            hi = j
            while hi > lo and base[hi - 1] == target[hi - 1]: hi -= 1
            if ranges and lo - (ranges[-1][0] + len(ranges[-1][1])) < 64: o, d = ranges[-1]; ranges[-1] = (o, d + target[o + len(d):hi])        # merge nearby ranges
            else: ranges.append((lo, target[lo:hi]))
        i = j
    rb = base_rel.encode(); out = bytearray(MAGIC + hashlib.sha256(target).digest() + struct.pack("<HI", len(rb), len(ranges)) + rb)
    for o, d in ranges: out += struct.pack("<QI", o, len(d)) + d
    return zlib.compress(bytes(out), 9)


def parse(blob):
    raw = zlib.decompress(blob)
    if raw[:4] != MAGIC: raise ValueError("not a delta file")
    sha = raw[4:36]; lb, cnt = struct.unpack_from("<HI", raw, 36); p = 42; base_rel = raw[p:p + lb].decode(); p += lb
    ranges = []
    for _ in range(cnt):
        o, ln = struct.unpack_from("<QI", raw, p); p += 12; ranges.append((o, raw[p:p + ln])); p += ln
    return base_rel, sha, ranges


def apply(base, blob):
    """-> rebuilt bytes (SHA-256 verified)."""
    _, sha, ranges = parse(blob); out = bytearray(base)
    for o, d in ranges: out[o:o + len(d)] = d
    if hashlib.sha256(out).digest() != sha: raise ValueError("delta result does not match its checksum")
    return bytes(out)
