# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""AVB helpers for the K706 (Android Verified Boot 1.0 vbmeta, libavb): read the chain descriptors of a vbmeta, rebuild the root vbmeta with some chains pointing at our keys,
re-foot hashtree images. Uses the avbtool of the bundled host tools (else the system one)."""
import hashlib, os, struct, subprocess
from pathlib import Path
from ..ctx import R

TESTKEY_ROOT = R / "host-tools/keys/avb/testkey_rsa4096.pem"        # the public AOSP key the K706 bootloader is anchored to (stock root vbmeta is signed with it)


def avbtool():
    for p in (R / "host-tools/linux-x86/bin/avbtool", Path("/usr/bin/avbtool")):
        if Path(p).is_file(): return str(p)
    raise SystemExit("avbtool not found (host-tools/linux-x86/bin/avbtool or /usr/bin/avbtool)")


def run(*a, **kw):
    env = dict(os.environ, PATH=str(R / "host-tools/linux-x86/bin") + os.pathsep + os.environ.get("PATH", ""))      # avbtool finds `fec` on the PATH
    r = subprocess.run([avbtool(), *map(str, a)], capture_output=True, text=True, env=env)
    if r.returncode and not kw.get("check") is False: raise SystemExit("avbtool %s failed: %s" % (a[0], (r.stderr or r.stdout).strip()[:400]))
    return r


def parse_chains(vbmeta):
    """-> (chains[{name, loc, key(bytes), sha1}], other_descriptor_tags). `vbmeta` = bytes of a vbmeta image."""
    if vbmeta[:4] != b"AVB0": raise ValueError("not a vbmeta image")
    auth, aux = struct.unpack(">QQ", vbmeta[12:28]); doff, dsize = struct.unpack(">QQ", vbmeta[96:112])
    base = 256 + auth + doff; chains, other, pos = [], [], 0
    while pos < dsize:
        tag, n = struct.unpack(">QQ", vbmeta[base + pos:base + pos + 16]); body = vbmeta[base + pos + 16:base + pos + 16 + n]
        if tag == 4:
            loc, nl, kl = struct.unpack(">III", body[:12]); name = body[76:76 + nl].decode(); key = body[76 + nl:76 + nl + kl]
            chains.append(dict(name=name, loc=loc, key=key, sha1=hashlib.sha1(key).hexdigest()))
        else: other.append(tag)
        pos += 16 + n
    return chains, other


def info(path):
    """-> dict(sha1 of the signing key, algorithm, chains, other)"""
    d = Path(path).read_bytes(); chains, other = parse_chains(d)
    out = run("info_image", "--image", path).stdout
    sha = next((l.split(":")[1].strip() for l in out.splitlines() if l.startswith("Public key (sha1)")), None)
    return dict(sha1=sha, chains=chains, other=other)


def avb_key_blob(pem):
    """AVB-format public key (what a chain descriptor carries) of a private key PEM; also its sha1."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        o = Path(t) / "pk.bin"; run("extract_public_key", "--key", pem, "--output", o); b = o.read_bytes()
    return b, hashlib.sha1(b).hexdigest()


def build_root(stock_vbmeta, out, replace=None, key=TESTKEY_ROOT, size=1 << 20):
    """New root vbmeta with the chains of the stock one; `replace` = {partition: key blob} swaps the chain key of that partition (rollback index locations kept).
    Signed with the public AOSP testkey the bootloader trusts. File padded to the partition size (1 MiB)."""
    import tempfile
    data = Path(stock_vbmeta).read_bytes(); chains, other = parse_chains(data)
    if other: raise SystemExit("root vbmeta has non-chain descriptors (%s): not handled" % other)
    replace = replace or {}
    unknown = set(replace) - {c["name"] for c in chains}
    if unknown: raise SystemExit("no such chain in the stock vbmeta: %s" % ", ".join(sorted(unknown)))
    with tempfile.TemporaryDirectory() as t:
        args = []
        for c in chains:
            kf = Path(t) / (c["name"] + ".bin"); kf.write_bytes(replace.get(c["name"], c["key"])); args += ["--chain_partition", "%s:%d:%s" % (c["name"], c["loc"], kf)]
        run("make_vbmeta_image", "--output", out, "--key", key, "--algorithm", "SHA256_RSA4096", "--rollback_index", 0, "--padding_size", 4096, *args)
    b = Path(out).read_bytes()
    if len(b) > size: raise SystemExit("vbmeta larger than the partition")
    Path(out).write_bytes(b + bytes(size - len(b)))
    return [(c["name"], c["loc"], hashlib.sha1(replace.get(c["name"], c["key"])).hexdigest()) for c in chains]
