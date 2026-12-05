# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Android boot image v2 (recovery.img of the K706): unpack, replace one ramdisk file, repack, add the AVB hash footer. Checked by an identity round trip on the stock image.
The ramdisk (gzip'd cpio newc) is edited in place at the archive level, so every other entry keeps its header bytes (modes, owners, device numbers)."""
import gzip, io, re, struct, subprocess, sys, tempfile
from pathlib import Path
from ..ctx import R
from . import avb

UNPACK = R / "host-tools/src/unpack_bootimg.py"; MKBOOT = R / "host-tools/src/mkbootimg.py"


def unpack(img, out):
    r = subprocess.run([sys.executable, "-I", str(UNPACK), "--boot_img", str(img), "--out", str(out), "--format=info"], capture_output=True, text=True)
    if r.returncode: raise SystemExit("unpack_bootimg failed: " + r.stderr[:300])
    return r.stdout.strip()


def original_size(img):
    """Size of the image without its AVB footer (footer is in the last 64 bytes of the partition image)."""
    b = Path(img).read_bytes()[-64:]
    if b[:4] != b"AVBf": return Path(img).stat().st_size
    return struct.unpack(">QQQ", b[12:36])[0]


def cpio_read(data):
    """newc archive -> list of [header(110 bytes), name(bytes), body(bytes)]; the trailer is kept as the last entry."""
    pos, out = 0, []
    while pos < len(data):
        h = data[pos:pos + 110]
        if h[:6] != b"070701": raise ValueError("not a newc cpio at %d" % pos)
        f = [int(h[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]; fsize, nsize = f[6], f[11]
        npos = pos + 110; name = data[npos:npos + nsize]; bpos = (npos + nsize + 3) & ~3; body = data[bpos:bpos + fsize]; pos = (bpos + fsize + 3) & ~3
        out.append([h, name, body])
        if name.rstrip(b"\0") == b"TRAILER!!!": break
    return out, data[pos:]


def cpio_write(entries, tail=b""):
    o = bytearray()
    for h, name, body in entries:
        h = h[:54] + b"%08x" % len(body) + h[62:]
        o += h + name; o += bytes(-len(o) % 4); o += body; o += bytes(-len(o) % 4)
    return bytes(o) + tail


def ramdisk_get(ramdisk_gz, path):
    ents, _ = cpio_read(gzip.decompress(Path(ramdisk_gz).read_bytes()))
    return next((b for h, n, b in ents if n.rstrip(b"\0").decode() == path), None)


def ramdisk_replace(ramdisk_gz, path, newbody, out):
    raw = gzip.decompress(Path(ramdisk_gz).read_bytes()); ents, tail = cpio_read(raw)
    hit = [e for e in ents if e[1].rstrip(b"\0").decode() == path]
    if len(hit) != 1: raise SystemExit("ramdisk has %d entries named %s" % (len(hit), path))
    hit[0][2] = newbody
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as g: g.write(cpio_write(ents, tail))
    Path(out).write_bytes(buf.getvalue())


def header(img):
    """Fields of a boot image v2 header (enough to repack it identically)."""
    d = Path(img).read_bytes()[:2048]
    f = struct.unpack_from("<8s10I16s512s32s1024sIQIIQ", d, 0)
    if f[0] != b"ANDROID!" or f[9] != 2: raise ValueError("not a boot image v2")
    v = f[10]
    return dict(kernel_addr=f[2], ramdisk_addr=f[4], second_addr=f[6], tags_addr=f[7], page=f[8], os_version="%d.%d.%d" % (v >> 25, (v >> 18) & 127, (v >> 11) & 127),
                os_patch="%d-%02d" % (2000 + ((v & 0x7ff) >> 4), v & 15), cmdline=(f[12].rstrip(b"\0") + f[14].rstrip(b"\0")).decode(), dtb_addr=f[19])


def mkboot(img, parts, out, ramdisk=None):
    """Repack boot image `img` (v2) from the unpacked folder `parts` (kernel, ramdisk, dtb, recovery_dtbo); `ramdisk` overrides the ramdisk file. Header values come from `img`.
    Own writer (no mkbootimg): layout header | kernel | ramdisk | second | recovery_dtbo | dtb, each section padded to the page size."""
    import hashlib
    d = Path(img).read_bytes()[:2048]; f = list(struct.unpack_from("<8s10I16s512s32s1024sIQIIQ", d, 0)); parts = Path(parts)
    page = f[8]; pad = lambda b: b + bytes(-len(b) % page)
    kernel = (parts / "kernel").read_bytes(); rd = Path(ramdisk or parts / "ramdisk").read_bytes(); dtbo = (parts / "recovery_dtbo").read_bytes(); dtb = (parts / "dtb").read_bytes()
    if f[5]: raise SystemExit("boot image with a second stage is not handled")
    body = pad(kernel) + pad(rd) + pad(dtbo)
    f[1], f[3], f[5] = len(kernel), len(rd), 0
    f[15], f[16] = len(dtbo), page + len(pad(kernel)) + len(pad(rd)); f[18] = len(dtb)
    h = hashlib.sha1()
    for blob in (kernel, rd, b""): h.update(blob); h.update(struct.pack("<I", len(blob)))
    h.update(dtbo); h.update(struct.pack("<I", len(dtbo))); h.update(dtb); h.update(struct.pack("<I", len(dtb)))
    f[13] = h.digest().ljust(32, b"\0")
    Path(out).write_bytes(pad(struct.pack("<8s10I16s512s32s1024sIQIIQ", *f)) + body + pad(dtb))


def add_footer(img, name, size, key, props=(), salt=None):
    """AVB hash footer, signed with `key`; props = [(key, value)] copied from the stock footer."""
    args = ["add_hash_footer", "--image", img, "--partition_name", name, "--partition_size", size, "--algorithm", "SHA256_RSA4096", "--key", key]
    if salt: args += ["--salt", salt]
    for k, v in props: args += ["--prop", "%s:%s" % (k, v)]
    avb.run(*args)
