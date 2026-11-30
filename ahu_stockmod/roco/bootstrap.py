# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Bootstrap = recovery + root vbmeta that make the K706 accept packages signed with OUR key. Built offline from the stock pair (the unit's own recovery/vbmeta read off the device
before any foreign bootstrap, or `_stock` of the foreign tool).
 recovery: stock recovery, otacerts.zip gets our certificate next to the manufacturer's (so the manufacturer's own packages stay installable), AVB footer re-signed with our AVB key.
 vbmeta:   stock root vbmeta, chain of `recovery` -> our AVB key (plus any other chain we must re-sign), signed with the public AOSP testkey the bootloader trusts.
Nothing here writes to a device."""
import hashlib, io, shutil, tempfile, zipfile
from pathlib import Path
from . import avb, bootimg as bi, keys

OTACERTS = "system/etc/security/otacerts.zip"
ROOT_KEY_SHA1 = "2597c218aae470a130f61162feaae70afd97f011"          # public AOSP testkey_rsa4096, the root key of the stock vbmeta
PARTITION_SIZE = 41943040           # recovery partition (stock image size)
OUR_CERT_NAME = "ahu-stockmod-k706.x509.pem"


def stock_report(recovery, vbmeta):
    """Facts that decide whether a pair is a usable stock template. -> (ok, lines)"""
    lines = []; ok = True
    with tempfile.TemporaryDirectory() as t:
        bi.unpack(recovery, t); zbytes = bi.ramdisk_get(Path(t) / "ramdisk", OTACERTS)
    if zbytes is None: return False, ["recovery has no " + OTACERTS]
    names = zipfile.ZipFile(io.BytesIO(zbytes)).namelist(); lines.append("recovery otacerts: " + ", ".join(names))
    if names != ["releasekey.x509.pem"]: ok = False; lines.append("NOT a stock recovery: otacerts holds more than the manufacturer's certificate (foreign bootstrap?)")
    vi = avb.info(vbmeta); rec = next((c for c in vi["chains"] if c["name"] == "recovery"), None)
    lines.append("vbmeta signed by %s, recovery chain key %s" % (vi["sha1"], rec["sha1"] if rec else None))
    if vi["sha1"] != ROOT_KEY_SHA1: ok = False; lines.append("the root vbmeta is NOT signed with the public AOSP testkey the K706 bootloader is known to trust (%s): a vbmeta signed by us would not boot on this unit" % ROOT_KEY_SHA1[:12])
    ri = avb.run("info_image", "--image", recovery).stdout
    rk = next((l.split(":")[1].strip() for l in ri.splitlines() if l.startswith("Public key (sha1)")), None)
    lines.append("recovery image signed by %s" % rk)
    if rec and rk != rec["sha1"]: ok = False; lines.append("recovery key does not match the vbmeta chain: the pair does not belong together")
    return ok, lines


def build(stock_recovery, stock_vbmeta, out_dir, log=print):
    """-> dict(recovery, vbmeta, lines). Writes recovery.img and vbmeta.img into out_dir."""
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); k = keys.ensure(log)
    ok, lines = stock_report(stock_recovery, stock_vbmeta)
    if not ok: raise SystemExit("the given recovery/vbmeta pair is not a clean stock pair:\n  " + "\n  ".join(lines))
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); bi.unpack(stock_recovery, t / "u")
        zin = zipfile.ZipFile(io.BytesIO(bi.ramdisk_get(t / "u/ramdisk", OTACERTS))); buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zo:
            for i in zin.infolist(): zo.writestr(zipfile.ZipInfo(i.filename, i.date_time), zin.read(i.filename))
            zo.writestr(zipfile.ZipInfo(OUR_CERT_NAME, (2026, 1, 1, 0, 0, 0)), k["ota_cert"].read_bytes())
        bi.ramdisk_replace(t / "u/ramdisk", OTACERTS, buf.getvalue(), t / "ramdisk.new")
        raw = t / "recovery.raw"; bi.mkboot(stock_recovery, t / "u", raw, ramdisk=t / "ramdisk.new")
        n = raw.stat().st_size
        if n > PARTITION_SIZE - 8192: raise SystemExit("patched recovery too large")
        shutil.copy(raw, out / "recovery.img"); bi.add_footer(out / "recovery.img", "recovery", PARTITION_SIZE, k["avb_pem"])
    blob, sha = avb.avb_key_blob(k["avb_pem"])
    chains = avb.build_root(stock_vbmeta, out / "vbmeta.img", replace={"recovery": blob})
    lines += ["recovery: stock + our certificate (%s), AVB key %s" % (keys.fingerprint(k["ota_cert"])[:23] + "...", sha[:12]), "vbmeta: chains %d, recovery -> %s" % (len(chains), sha[:12])]
    return dict(recovery=out / "recovery.img", vbmeta=out / "vbmeta.img", lines=lines)


def verify(recovery, vbmeta):
    """Checks of a built bootstrap pair. -> (ok, [(status, text)])"""
    res = []; add = lambda s, t: res.append((s, t))
    k = keys.paths(); vi = avb.info(vbmeta); rec = next((c for c in vi["chains"] if c["name"] == "recovery"), None)
    add("ok" if vi["sha1"] == "2597c218aae470a130f61162feaae70afd97f011" else "FAIL", "vbmeta root signed by the AOSP testkey (%s)" % vi["sha1"])
    ri = avb.run("info_image", "--image", recovery).stdout; rk = next((l.split(":")[1].strip() for l in ri.splitlines() if l.startswith("Public key (sha1)")), None)
    add("ok" if rec and rec["sha1"] == rk else "FAIL", "recovery signature key %s == vbmeta recovery chain key %s" % (rk, rec["sha1"] if rec else None))
    r = avb.run("verify_image", "--image", recovery, "--key", k["avb_pem"], check=False)
    add("ok" if r.returncode == 0 else "FAIL", "avbtool verify_image on recovery with our key")
    with tempfile.TemporaryDirectory() as t:
        bi.unpack(recovery, t); zb = bi.ramdisk_get(Path(t) / "ramdisk", OTACERTS)
    names = zipfile.ZipFile(io.BytesIO(zb)).namelist() if zb else []
    add("ok" if names == ["releasekey.x509.pem", OUR_CERT_NAME] else "FAIL", "otacerts: " + ", ".join(names))
    add("ok" if Path(recovery).stat().st_size == PARTITION_SIZE else "FAIL", "recovery image is %d bytes (partition %d)" % (Path(recovery).stat().st_size, PARTITION_SIZE))
    add("ok" if Path(vbmeta).stat().st_size == 1 << 20 else "FAIL", "vbmeta image is 1 MiB")
    return all(s != "FAIL" for s, _ in res), res
