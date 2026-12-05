# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Offline checks of a K706 block-OTA package. The checker is calibrated on the unchanged manufacturer package first (it must say 'valid'), only then does its verdict on our package mean anything.
Read-only."""
import hashlib, struct, subprocess, tempfile, zipfile
from pathlib import Path
from . import blockota as bo

REQUIRED = ("META-INF/com/android/metadata", "META-INF/com/android/otacert", "META-INF/com/google/android/update-binary", "META-INF/com/google/android/updater-script",
            "dynamic_partitions_op_list", "boot.img", "vbmeta.img", "vbmeta_system.img", "vbmeta_vendor.img")


def zip_signature(path):
    """Whole-file signature of a SignApk package: footer, comment, CMS over everything before the comment, certificate = META-INF/com/android/otacert.
    -> (ok, [lines]). Does not need the key, only the public certificate inside the package."""
    d = Path(path).read_bytes(); lines = []
    if len(d) < 22 + 6: return False, ["file too short"]
    sig_start, mark, cmt = struct.unpack("<HHH", d[-6:])
    lines.append("footer: signature_start=%d marker=0x%04x comment_size=%d" % (sig_start, mark, cmt))
    if mark != 0xFFFF: return False, lines + ["footer marker is not 0xFFFF: not a signed package"]
    comment = d[-cmt:-6] if cmt >= 6 else b""
    lines.append("comment: %r" % comment[:20])
    if not comment.startswith(b"signed by SignApk"): lines.append("warning: comment does not start with 'signed by SignApk'")
    signed_len = len(d) - cmt - 2
    sig = d[len(d) - sig_start:len(d) - 6]
    try: cert = zipfile.ZipFile(path).read("META-INF/com/android/otacert")
    except KeyError: return False, lines + ["no otacert in the package"]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "c.pem").write_bytes(cert); (t / "s.der").write_bytes(sig); (t / "d.bin").write_bytes(d[:signed_len])
        r = subprocess.run(["openssl", "cms", "-verify", "-binary", "-inform", "DER", "-in", str(t / "s.der"), "-content", str(t / "d.bin"), "-certfile", str(t / "c.pem"),
                            "-CAfile", str(t / "c.pem"), "-purpose", "any", "-no_check_time", "-out", "/dev/null"], capture_output=True, text=True)
    ok = r.returncode == 0
    lines.append("CMS verify against otacert: " + ("OK" if ok else "FAILED " + r.stderr.strip()[:200]))
    return ok, lines


def cert_fingerprint(path):
    cert = zipfile.ZipFile(path).read("META-INF/com/android/otacert")
    r = subprocess.run(["openssl", "x509", "-noout", "-subject", "-fingerprint", "-sha256"], input=cert, capture_output=True)
    return r.stdout.decode().strip().replace("\n", "  ")


def verify(path, deep=True):
    """-> (ok, [(status, text)]), status in ok / FAIL / info. deep also decompresses every new.dat.br once (slow, ~1 min)."""
    res = []; add = lambda s, t: res.append((s, t))
    try: z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e: return False, [("FAIL", "not a ZIP: %s" % e)]
    names = set(z.namelist())
    for n in REQUIRED: add("ok" if n in names else "FAIL", "entry " + n)
    meta = dict(l.split("=", 1) for l in z.read("META-INF/com/android/metadata").decode().splitlines() if "=" in l) if "META-INF/com/android/metadata" in names else {}
    add("ok" if meta.get("ota-type") == "BLOCK" else "FAIL", "ota-type=%s" % meta.get("ota-type")); add("info", "post-build " + meta.get("post-build", "?"))
    sc = z.read("META-INF/com/google/android/updater-script").decode(errors="replace") if "META-INF/com/google/android/updater-script" in names else ""
    import re
    refs = set(re.findall(r'package_extract_file\("([^"]+)"', sc)) | set(re.findall(r'"([\w.]+\.(?:new\.dat\.br|patch\.dat))"', sc)); miss = sorted(r for r in refs if r not in names)
    add("ok" if not miss else "FAIL", "every file the updater-script extracts is in the package" + ("" if not miss else ": missing " + ", ".join(miss)))
    writes = re.findall(r'package_extract_file\("([^"]+)", "[^"]*/by-name/(\w+)"\)', sc)
    boot_w = sorted({p for f, p in writes if p in ("uboot", "uboot_bak", "sml", "sml_bak", "trustos", "trustos_bak", "teecfg", "teecfg_bak")}); dt = any(p == "dtbo" for f, p in writes)
    add("info", "raw partitions written: " + (", ".join(sorted({p for f, p in writes})) or "none") + ("   (INCLUDES bootloader/TEE: " + ", ".join(boot_w) + ")" if boot_w else "") + ("   (includes the device tree dtbo)" if dt else ""))
    add("ok" if 'getprop("ro.qf.platform") == "7862"' in sc else "FAIL", "updater-script guards the platform (ro.qf.platform == 7862)")
    ops = bo.read_dynamic_ops(z.read("dynamic_partitions_op_list").decode()) if "dynamic_partitions_op_list" in names else dict(group={}, members=[], sizes={})
    tot = sum(ops["sizes"].values()); lim = ops["group"].get("limit", 0)
    add("ok" if 0 < tot <= lim else "FAIL", "dynamic partitions: %d MiB of %d MiB group limit (%s)" % (tot >> 20, lim >> 20, ", ".join("%s %d MiB" % (k, v >> 20) for k, v in ops["sizes"].items())))
    for n in ops["members"] + ["socko"]:
        if n + ".transfer.list" not in names or n + ".new.dat.br" not in names: add("FAIL", "%s: transfer list or data missing" % n); continue
        try: tl = bo.parse_transfer_list(z.read(n + ".transfer.list").decode())
        except ValueError as e: add("FAIL", "%s: %s" % (n, e)); continue
        size = ops["sizes"].get(n); end = max((b for _, rs in tl["cmds"] for a, b in rs), default=0)
        covered = bytearray(end); overlap = 0
        for op, rs in tl["cmds"]:
            for a, b in rs:
                for i in range(a, b):
                    if covered[i]: overlap += 1
                    covered[i] = 1
        wz = sum(bo.blocks(rs) for op, rs in tl["cmds"] if op in ("new", "zero")); nw = sum(bo.blocks(rs) for op, rs in tl["cmds"] if op == "new")
        add("ok" if tl["total"] == wz else "FAIL", "%s: header total %d == new+zero %d" % (n, tl["total"], wz))
        add("ok" if not overlap else "FAIL", "%s: no block written twice (%d overlaps)" % (n, overlap))
        gaps = covered.count(0)
        add("ok" if gaps == 0 else "FAIL", "%s: every block 0..%d is new, zero or erase (%d gaps)" % (n, end, gaps))
        if size: add("ok" if end * bo.BLOCK == size else "FAIL", "%s: transfer list ends at %d bytes, op list says %d" % (n, end * bo.BLOCK, size))
        if deep:
            try: got = bo.decoded_size(path, n)
            except ValueError as e: add("FAIL", str(e)); continue
            add("ok" if got == nw * bo.BLOCK else "FAIL", "%s: brotli stream %d bytes == %d new blocks" % (n, got, nw))
    ok, lines = zip_signature(path)
    add("ok" if ok else "FAIL", "whole-file signature"); res += [("info", "  " + l) for l in lines]; 
    try: add("info", "certificate: " + cert_fingerprint(path))
    except Exception as e: add("FAIL", "certificate unreadable: %s" % e)
    return all(s != "FAIL" for s, _ in res), res


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while (d := f.read(1 << 24)): h.update(d)
    return h.hexdigest()


def verify_avb(path, work, log=print, expect_files=None):
    """Verified-boot consistency of a package (heavy: unpacks system/product/vendor into `work`, ~4 GB, deleted afterwards).
    1. every vbmeta_<x> is signed by the key the root vbmeta's chain for <x> names; 2. its hashtree descriptors (digest, salt, sizes) equal the footers of the images in the package;
    3. avbtool re-computes each image's hash tree and agrees; 4. the boot image footer is signed by the key the root chain names for boot and avbtool verifies it;
    5. expect_files = [(path in the system image, size, sha256)] (own APKs): each one is read back from the system image of the FINISHED package and compared. -> (ok, [(status, text)])"""
    import re, shutil
    from . import avb, rimg
    res = []; add = lambda s, t: res.append((s, t)); work = Path(work); work.mkdir(parents=True, exist_ok=True); z = zipfile.ZipFile(path)
    ops = bo.read_dynamic_ops(z.read("dynamic_partitions_op_list").decode())
    try:
        for n in ("vbmeta", "vbmeta_system", "vbmeta_vendor"): (work / (n + ".img")).write_bytes(z.read(n + ".img"))
        root = avb.info(work / "vbmeta.img"); chains = {c["name"]: c for c in root["chains"]}
        add("ok" if root["sha1"] == "2597c218aae470a130f61162feaae70afd97f011" else "FAIL", "root vbmeta signed by the AOSP testkey the bootloader trusts")
        from . import keys
        if keys.paths()["avb_pem"].is_file() and "recovery" in chains:
            mine = avb.avb_key_blob(keys.paths()["avb_pem"])[1]
            add("ok" if chains["recovery"]["sha1"] == mine else "FAIL", "root vbmeta: recovery chain key %s %s our AVB key (the bootstrap recovery stays valid after the install)" % (chains["recovery"]["sha1"][:12], "==" if chains["recovery"]["sha1"] == mine else "!="))
        for n in ("vbmeta_system", "vbmeta_vendor"):
            v = avb.info(work / (n + ".img")); ok = v["sha1"] == chains[n]["sha1"]
            add("ok" if ok else "FAIL", "%s signed by %s, root chain expects %s" % (n, v["sha1"][:12], chains[n]["sha1"][:12]))
        if "boot" in chains:
            (work / "boot.img").write_bytes(z.read("boot.img"))
            bi = dict(sha1=next((l.split(":")[1].strip() for l in avb.run("info_image", "--image", work / "boot.img").stdout.splitlines() if l.startswith("Public key (sha1)")), None))      # a boot image is not a vbmeta file
            ours = "our AVB key" if keys.paths()["avb_pem"].is_file() and bi["sha1"] == avb.avb_key_blob(keys.paths()["avb_pem"])[1] else ("the manufacturer's key" if bi["sha1"] == chains["boot"]["sha1"] else "?")
            add("ok" if bi["sha1"] == chains["boot"]["sha1"] else "FAIL", "boot.img footer signed by %s (%s), root chain expects %s" % (bi["sha1"][:12], ours, chains["boot"]["sha1"][:12]))
            r = avb.run("verify_image", "--image", work / "boot.img", check=False); add("ok" if r.returncode == 0 else "FAIL", "boot.img: avbtool verifies the hash footer: %s" % ("ok" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-120:]))
        for n, vm in (("system", "vbmeta_system"), ("product", "vbmeta_system"), ("vendor", "vbmeta_vendor")):
            img = work / (n + ".img"); bo.unpack(path, n, img, ops["sizes"][n])
            t = avb.run("info_image", "--image", work / (vm + ".img")).stdout
            blk = t.split("Hashtree descriptor:")[1:]; mine = next((b for b in blk if re.search(r"Partition Name:\s+%s\b" % n, b)), None)
            f = avb.run("info_image", "--image", img).stdout
            pick = lambda s, k: (re.search(k + r":\s+(\S+)", s) or [None, None])[1]
            same = mine is not None and all(pick(mine, k) == pick(f, k) for k in ("Root Digest", "Salt", "Image Size", "Tree Offset", "FEC offset"))
            add("ok" if same else "FAIL", "%s: hashtree descriptor in %s == footer of the image (root digest %s)" % (n, vm, (pick(f, "Root Digest") or "?")[:12]))
            r = avb.run("verify_image", "--image", img, check=False); add("ok" if r.returncode == 0 else "FAIL", "%s: avbtool recomputes the hash tree: %s" % (n, "ok" if r.returncode == 0 else (r.stderr or r.stdout)[-120:]))
            if n == "system" and expect_files:
                for dst, size, sha in expect_files:
                    data = rimg.cat(img, dst); good = len(data) == size and hashlib.sha256(data).hexdigest() == sha
                    add("ok" if good else "FAIL", "own file in the finished system image: %s (%d bytes, SHA-256 %s)" % (dst, size, sha[:12]))
            img.unlink()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return all(s != "FAIL" for s, _ in res), res
