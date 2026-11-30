# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Full block OTA (AOSP 'sdat' format, transfer list v4) of the QF/ROCO K706 firmware: read, unpack to raw images, pack back.
Only full packages are handled: the commands are new / zero / erase (no stash, move, diff). Brotli goes through the system `brotli` tool."""
import re, shutil, subprocess, threading, zipfile
from pathlib import Path

BLOCK = 4096
CHUNK_BLOCKS = 1024                         # one 'new' command covers at most this many blocks (the stock package does the same)


def parse_ranges(s):
    """'4,0,10,20,30' -> [(0, 10), (20, 30)]"""
    v = [int(x) for x in s.split(",")]
    if not v or v[0] != len(v) - 1 or v[0] % 2: raise ValueError("bad range set: " + s)
    return [(v[i], v[i + 1]) for i in range(1, len(v), 2)]


def fmt_ranges(rs):
    return "%d,%s" % (len(rs) * 2, ",".join("%d,%d" % r for r in rs))


def parse_transfer_list(text):
    """-> dict(version, total, stash, maxstash, cmds=[(op, [(a, b), ...])]). Raises ValueError for anything but a full-OTA list."""
    ls = [l for l in text.splitlines() if l.strip()]
    if len(ls) < 4: raise ValueError("transfer list too short")
    ver, total, stash, maxstash = (int(x) for x in ls[:4])
    if ver != 4: raise ValueError("transfer list version %d (only v4 is handled)" % ver)
    if stash or maxstash: raise ValueError("transfer list uses stash: not a full package")
    cmds = []
    for l in ls[4:]:
        op, _, rest = l.partition(" ")
        if op not in ("new", "zero", "erase"): raise ValueError("command %r is not part of a full package" % op)
        cmds.append((op, parse_ranges(rest)))
    return dict(version=ver, total=total, stash=stash, maxstash=maxstash, cmds=cmds)


def blocks(rs):
    return sum(b - a for a, b in rs)


def read_dynamic_ops(text):
    """dynamic_partitions_op_list -> dict(group={name, limit}, members=[...], sizes={name: bytes})"""
    g, members, sizes = {}, [], {}
    for l in text.splitlines():
        t = l.split()
        if not t or t[0].startswith("#"): continue
        if t[0] == "add_group": g = {"name": t[1], "limit": int(t[2])}
        elif t[0] == "add": members.append(t[1])
        elif t[0] == "resize": sizes[t[1]] = int(t[2])
    return dict(group=g, members=members, sizes=sizes)


def _feed(zf, name, stdin):
    try:
        with zf.open(name) as h: shutil.copyfileobj(h, stdin, 1 << 20)
    finally:
        try: stdin.close()
        except OSError: pass


def unpack(zip_path, name, out_img, size=None, progress=None):
    """<name>.new.dat.br + <name>.transfer.list -> raw image. Blocks that the list does not write stay zero (sparse file). Returns dict(blocks, new, zero, erase, bytes)."""
    with zipfile.ZipFile(zip_path) as zf:
        tl = parse_transfer_list(zf.read(name + ".transfer.list").decode())
        end = max((b for _, rs in tl["cmds"] for a, b in rs), default=0)
        size = size or end * BLOCK
        if size < end * BLOCK: raise ValueError("%s: image size %d smaller than the last block written (%d)" % (name, size, end * BLOCK))
        p = subprocess.Popen(["brotli", "-dc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t = threading.Thread(target=_feed, args=(zf, name + ".new.dat.br", p.stdin), daemon=True); t.start()
        n = dict(new=0, zero=0, erase=0); done = 0; total_new = sum(blocks(rs) for op, rs in tl["cmds"] if op == "new")
        with open(out_img, "wb") as o:
            o.truncate(size)
            for op, rs in tl["cmds"]:
                for a, b in rs:
                    n[op] += b - a
                    if op != "new": continue
                    o.seek(a * BLOCK); left = (b - a) * BLOCK
                    while left:
                        d = p.stdout.read(min(left, 1 << 22))
                        if not d: raise ValueError("%s: data stream ended early (brotli: %s)" % (name, p.stderr.read().decode(errors="replace")[:200]))
                        o.write(d); left -= len(d); done += len(d)
                    if progress: progress(name, done // BLOCK, total_new)
        extra = p.stdout.read(1)
        t.join(); rc = p.wait()
        if rc: raise ValueError("%s: brotli failed (%d): %s" % (name, rc, p.stderr.read().decode(errors="replace")[:200]))
        if extra: raise ValueError("%s: data stream is longer than the transfer list says" % name)
    return dict(blocks=size // BLOCK, bytes=size, **n)


def pack(img, name, out_dir, quality=6):
    """raw image -> <name>.new.dat.br, <name>.transfer.list, <name>.patch.dat (empty) in out_dir. Every block is either written (new) or zeroed (zero), none left to chance.
    Returns dict(blocks, new, zero)."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    size = Path(img).stat().st_size
    if size % BLOCK: raise ValueError("%s: image size is not a multiple of %d" % (img, BLOCK))
    nblk = size // BLOCK; zero_blk = bytes(BLOCK); new_runs, zero_runs = [], []
    p = subprocess.Popen(["brotli", "-c", "-q", str(quality)], stdin=subprocess.PIPE, stdout=open(out_dir / (name + ".new.dat.br"), "wb"), stderr=subprocess.PIPE)
    try:
        with open(img, "rb") as f:
            bn = 0
            while bn < nblk:
                buf = f.read(min(CHUNK_BLOCKS, nblk - bn) * BLOCK)
                for i in range(0, len(buf), BLOCK):
                    z = buf[i:i + BLOCK] == zero_blk; runs = zero_runs if z else new_runs; b = bn + i // BLOCK
                    if runs and runs[-1][1] == b: runs[-1] = (runs[-1][0], b + 1)
                    else: runs.append((b, b + 1))
                    if not z: p.stdin.write(buf[i:i + BLOCK])
                bn += len(buf) // BLOCK
    finally:
        p.stdin.close(); rc = p.wait()
    if rc: raise ValueError("brotli failed (%d): %s" % (rc, p.stderr.read().decode(errors="replace")[:200]))
    cmds = []; cur = []; cur_n = 0
    for a, b in new_runs:                       # split the new runs into commands of at most CHUNK_BLOCKS blocks
        while a < b:
            take = min(b - a, CHUNK_BLOCKS - cur_n); cur.append((a, a + take)); cur_n += take; a += take
            if cur_n == CHUNK_BLOCKS: cmds.append("new " + fmt_ranges(cur)); cur, cur_n = [], 0
    if cur: cmds.append("new " + fmt_ranges(cur))
    for i in range(0, len(zero_runs), 8): cmds.append("zero " + fmt_ranges(zero_runs[i:i + 8]))
    nb, zb = blocks(new_runs), blocks(zero_runs)
    (out_dir / (name + ".transfer.list")).write_text("\n".join(["4", str(nb + zb), "0", "0", *cmds]) + "\n")
    (out_dir / (name + ".patch.dat")).write_bytes(b"")
    return dict(blocks=nblk, new=nb, zero=zb)


def decoded_size(zip_path, name):
    """Total bytes of <name>.new.dat.br after decompression (full read; brotli has no size field)."""
    with zipfile.ZipFile(zip_path) as zf:
        p = subprocess.Popen(["brotli", "-dc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t = threading.Thread(target=_feed, args=(zf, name + ".new.dat.br", p.stdin), daemon=True); t.start()
        n = 0
        while True:
            d = p.stdout.read(1 << 22)
            if not d: break
            n += len(d)
        t.join(); rc = p.wait()
    if rc: raise ValueError("%s: brotli failed (%d)" % (name, rc))
    return n
