# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""ext4 images with AVB hashtree footer (system, product, vendor of the K706): edit with debugfs, re-foot, re-sign.
Flow for a changed partition: strip footer -> edit -> e2fsck -> add_hashtree_footer (same parameters as the stock footer) -> vbmeta_<x> over the footers, signed with OUR AVB key."""
import re, shutil, subprocess, tempfile
from pathlib import Path
from ..ctx import R
from . import avb

FEC = R / "host-tools/linux-x86/bin/fec"


def footer(img):
    """Parameters of the AVB hashtree footer of an image. -> dict(orig_size, part_size, props, hash_alg, fec_roots, block, salt)"""
    t = avb.run("info_image", "--image", img).stdout
    g = lambda k: re.search(k + r":\s+(\S+)", t)
    if not g("Original image size"): raise SystemExit("%s has no AVB footer" % img)
    return dict(orig_size=int(g("Original image size").group(1)), part_size=int(g("Image size").group(1)), hash_alg=g("Hash Algorithm").group(1), fec_roots=int(g("FEC num roots").group(1)),
                block=int(g("Data Block Size").group(1)), salt=g("Salt").group(1), props=re.findall(r"Prop: (\S+) -> '([^']*)'", t))


def strip(img, f):
    with open(img, "r+b") as h: h.truncate(f["orig_size"])


def refoot(img, name, f, log=print):
    """Add the hashtree footer again (algorithm NONE: the signature lives in vbmeta_<x>), same sizes and parameters as the stock footer. Salt is new."""
    args = ["add_hashtree_footer", "--image", img, "--partition_name", name, "--partition_size", f["part_size"], "--hash_algorithm", f["hash_alg"], "--block_size", f["block"],
            "--fec_num_roots", f["fec_roots"], "--algorithm", "NONE", "--salt", f["salt"]]
    for k, v in f["props"]: args += ["--prop", "%s:%s" % (k, v)]
    avb.run(*args)


def make_vbmeta(out, images, key, size=4096):
    """vbmeta_system / vbmeta_vendor: the descriptors of the given footed images, signed with `key` (SHA256_RSA4096), rollback index 0."""
    args = ["make_vbmeta_image", "--output", out, "--key", key, "--algorithm", "SHA256_RSA4096", "--rollback_index", 0, "--padding_size", 4096]
    for i in images: args += ["--include_descriptors_from_image", i]
    avb.run(*args); b = Path(out).read_bytes()
    if len(b) > size: raise SystemExit("vbmeta larger than %d" % size)
    Path(out).write_bytes(b + bytes(size - len(b)))


def debugfs(img, cmds, write=False):
    with tempfile.NamedTemporaryFile("w", suffix=".cmd", delete=False) as t: t.write("\n".join(cmds) + "\n"); name = t.name
    try:
        r = subprocess.run(["debugfs"] + (["-w"] if write else []) + ["-f", name, str(img)], capture_output=True, text=True)
    finally: Path(name).unlink(missing_ok=True)
    return r.stdout + r.stderr


def cat(img, path):
    """Content of a file in the image (debugfs cat). No temporary file, so no path problems: debugfs splits its commands at spaces."""
    return subprocess.run(["debugfs", "-R", "cat " + path, str(img)], capture_output=True).stdout


def exists(img, path):
    out = debugfs(img, ["stat " + path])
    return "Inode:" in out and "File not found" not in out


def size_of(img, path):
    out = debugfs(img, ["stat " + path]); m = re.search(r"Size: (\d+)", out)
    return int(m.group(1)) if m else None


_LS = re.compile(r"^\s*(\d+)\s+(\d+)\s+\((\d+)\)\s+\d+\s+\d+\s+(\d+)\s+\S+\s+\S+\s+(.+?)\s*$")


def listing(img, path):
    """[(name, is_dir, size)] of a directory (debugfs ls -l), without . and .."""
    out = []
    for l in debugfs(img, ["ls -l " + path]).splitlines():
        m = _LS.match(l)
        if m and m.group(5) not in (".", ".."): out.append((m.group(5), m.group(2).startswith("4"), int(m.group(4))))
    return out


def tree_size(img, path):
    """Bytes of all regular files below a directory."""
    return sum(tree_size(img, path.rstrip("/") + "/" + n) if d else s for n, d, s in listing(img, path))


def _rm_tree(img, path, cmds):
    for n, d, _ in listing(img, path):
        p = path.rstrip("/") + "/" + n
        if d: _rm_tree(img, p, cmds)
        else: cmds.append('rm "%s"' % p)
    cmds.append('rmdir "%s"' % path)


def remove(img, paths, log=print):
    """Delete files or directory trees. Returns the paths that were gone afterwards; remove.freed = bytes of regular files deleted."""
    done = []; remove.freed = 0
    for p in paths:
        if not exists(img, p): log("  skip (not found): " + p); continue
        if "Type: directory" in debugfs(img, ["stat " + p]):
            remove.freed += tree_size(img, p); cmds = []; _rm_tree(img, p, cmds); debugfs(img, cmds, write=True)
        else: remove.freed += size_of(img, p) or 0; debugfs(img, ["rm " + p], write=True)
        if exists(img, p): log("  could not delete: " + p)
        else: done.append(p)
    return done


def zero_free(img):
    """Overwrite every unused ext4 block with zeros (deleted files leave their data behind; zeroed blocks cost nothing in the package). Run on the stripped image, before the hash tree.
    -> number of blocks zeroed."""
    out = subprocess.run(["dumpe2fs", str(img)], capture_output=True, text=True).stdout
    bs = int(re.search(r"Block size:\s+(\d+)", out).group(1)); n = 0
    with open(img, "r+b") as h:
        for m in re.finditer(r"^\s+Free blocks: ([\d\-, ]+)$", out, re.M):
            for r in m.group(1).split(","):
                r = r.strip()
                if not r: continue
                a, _, b = r.partition("-"); a = int(a); b = int(b or a)
                h.seek(a * bs); h.write(bytes((b - a + 1) * bs)); n += b - a + 1
    return n


def fsck(img):
    """e2fsck -fn -> (ok, text). Read-only check; exit 0 = clean."""
    r = subprocess.run(["e2fsck", "-fn", str(img)], capture_output=True, text=True)
    t = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith("e2fsck ")]
    return r.returncode == 0, t[-1] if t else ""


def free_bytes(img):
    out = subprocess.run(["dumpe2fs", "-h", str(img)], capture_output=True, text=True).stdout
    g = lambda k: int(re.search(k + r":\s+(\d+)", out).group(1))
    return g("Free blocks") * g("Block size")
