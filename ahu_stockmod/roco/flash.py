# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Device side of the K706 flow over ADB: partition backup (read), install-path probe (read), package push (writes ONE file below /data/QF), bootstrap flash + start of the update (WRITES recovery and vbmeta).
Nothing here runs by itself: every writing function is called only from an explicit, confirmed user action (TUI step Install). Read-only functions are marked as such.
The writing sequence follows the other tool's proven order (manual, rule 1+2): package on the unit FIRST, bootstrap last, straight into the recovery without a normal boot in between.
Facts from the stock recovery (strings): /cache/recovery/command is read (AOSP), /data/QF/update.zip is the QF update path (deleted after the update), /great/save_user_data_after_update keeps car.config and /great."""
import hashlib, json, re, shlex, subprocess, time
from pathlib import Path
from . import adb, avb, bootstrap, check

BY = adb.BYNAME
PKG_PATH = "/data/QF/update.zip"                  # QF's own staging path (the stock recovery deletes it after the update)
STAGE = "/data/local/tmp/qcm-bootstrap"
KEEP_FLAG = "/great/save_user_data_after_update"
CMD_FILE = "/cache/recovery/command"
REC_SIZE = 41943040; VB_SIZE = 1048576
# partitions that exist only on this unit (what a PAC unbrick overwrites); sizes are read from the unit at backup time
BACKUP = ["qfdata", "qfdata2", "dtbo", "logo", "fbootlogo", "prodnv", "persist", "l_fixnv1", "l_fixnv2", "l_runtimenv1", "l_runtimenv2", "l_deltanv", "miscdata", "ubootdata"]


def sh(serial, cmd, timeout=60):
    return adb.shell(serial, cmd, timeout)


def sha_local(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while (d := f.read(1 << 22)): h.update(d)
    return h.hexdigest()


def have_sha(serial):
    rc, out, _ = sh(serial, "echo test | sha256sum")
    return out.startswith("f2ca1bb6c7e907d06dafe4687e579fce76b37e4e93b7605022da52e6ccc26fd2")


def dev_sha_file(serial, path, timeout=900):
    rc, out, _ = sh(serial, "sha256sum %s" % shlex.quote(path), timeout)
    m = re.match(r"([0-9a-f]{64})", out); return m.group(1) if m else None


def dev_sha_part(serial, part, size, timeout=900):
    """sha256 of the first `size` bytes of a partition, computed on the unit (read-only)."""
    mb = size // (1 << 20)
    rc, out, _ = sh(serial, "dd if=%s%s bs=1048576 count=%d 2>/dev/null | sha256sum" % (BY, part, mb), timeout)
    m = re.match(r"([0-9a-f]{64})", out); return m.group(1) if m else None


def part_size(serial, part):
    rc, out, _ = sh(serial, "blockdev --getsize64 %s%s" % (BY, part)); return int(out) if out.strip().isdigit() else None


# ---------------------------------------------------------------- stage 1 (read-only)
def backup(serial, out_dir, include_great=False, log=print):
    """READ-ONLY. Reads the unit-specific partitions into out_dir (+ partition-backup.txt, manifest.json with SHA-256). A partition counts only when the size and, where the unit can compute it, the SHA-256 match."""
    f = adb.facts(serial)
    if not f["ok"]: raise RuntimeError("not a ROCO K706 with a root shell")
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); names = BACKUP + (["great"] if include_great else []); man = {}; dsha = have_sha(serial)
    log("unit sha256sum: %s" % ("available (every image is compared against the unit's own hash)" if dsha else "missing (size check and a second read only)"))
    import subprocess as sp
    for n in names:
        size = part_size(serial, n)
        if not size: raise RuntimeError("%s: size not readable" % n)
        dst = out / (n + ".img")
        with open(dst, "wb") as fh: r = sp.run(["adb", "-s", serial, "exec-out", "dd if=%s%s bs=1048576 2>/dev/null" % (BY, n)], stdout=fh, stderr=sp.PIPE, timeout=900)
        got = dst.stat().st_size
        if r.returncode or got != size: dst.unlink(missing_ok=True); raise RuntimeError("%s: read %d of %d bytes" % (n, got, size))
        loc = sha_local(dst); dev = dev_sha_part(serial, n, size) if dsha else None
        if dsha and dev != loc: dst.unlink(missing_ok=True); raise RuntimeError("%s: SHA-256 on the unit differs from the copy read over ADB" % n)
        man[n] = {"size": size, "sha256": loc, "verified_on_unit": bool(dsha)}; log("  %-13s %10d bytes  %s" % (n, size, loc[:16]))
    serialno = adb.unit_id(serial)
    (out / "manifest.json").write_text(json.dumps({"serial": serialno, "device": "K706", "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "partitions": man}, indent=1), encoding="utf8")
    (out / "partition-backup.txt").write_text("serial   %s\ndevice   %s\nsaved    %s\npartitions:\n%s" % (serialno, f["lines"][3][1], time.strftime("%Y-%m-%d %H:%M:%S"), "".join("  %s.img  (%d bytes)\n" % (n, m["size"]) for n, m in man.items())), encoding="utf8")
    return man


def backup_ok(out_dir, serialno):
    """Is there a complete backup of THIS unit? -> (ok, text)"""
    try: m = json.loads((Path(out_dir) / "manifest.json").read_text(encoding="utf8"))
    except (OSError, ValueError): return False, "no backup yet"
    if m.get("serial") != serialno: return False, "backup belongs to another unit (%s)" % m.get("serial")
    miss = [n for n in BACKUP if n not in m["partitions"] or not (Path(out_dir) / (n + ".img")).is_file() or (Path(out_dir) / (n + ".img")).stat().st_size != m["partitions"][n]["size"]]
    return (not miss, "complete, %s" % m["saved"] if not miss else "incomplete: " + ", ".join(miss))


def probe(serial):
    """READ-ONLY. How the unit would take the update: paths, free space, flags. -> list of (label, value, status)"""
    rows = []
    for lab, cmd in (("/cache", "ls -ld /cache"), ("/cache/recovery", "ls -la /cache/recovery 2>&1 | head -8"), ("/data/QF", "ls -la /data/QF 2>&1 | head -8"), ("/great", "ls -ld /great"),
                     ("keep flag", "ls -l %s 2>&1" % KEEP_FLAG), ("free /data", "df -k /data | tail -1"), ("free /cache", "df -k /cache | tail -1"), ("boot reason", "getprop ro.boot.bootreason"),
                     ("clear_user_data", "getprop persist.sys.clear_user_data"), ("cmdline", "cat /proc/cmdline | head -c 300")):
        rows.append((lab, sh(serial, cmd)[1] or "-", "info"))
    return rows


def data_free_bytes(serial):
    rc, out, _ = sh(serial, "df -k /data | tail -1"); t = out.split()
    try: return int(t[3]) * 1024
    except (IndexError, ValueError): return None


# ---------------------------------------------------------------- stage 2 (writes one file below /data/QF)
def push_package(serial, zip_path, state_file, log=print, overwrite=False):
    """WRITES /data/QF/update.zip on the unit (nothing else). The local package must pass the quick verification; size and SHA-256 are checked on the unit afterwards."""
    ok, res = check.verify(str(zip_path), deep=False)
    if not ok: raise RuntimeError("the package does not pass the offline verification: refusing to push it")
    size = Path(zip_path).stat().st_size; free = data_free_bytes(serial)
    if free is None or free < size + (300 << 20): raise RuntimeError("not enough free space on /data (%s MiB needed, %s MiB free)" % ((size + (300 << 20)) >> 20, (free or 0) >> 20))
    if not overwrite and sh(serial, "ls %s 2>/dev/null" % PKG_PATH)[1]: raise RuntimeError("%s already exists on the unit (an earlier update?): confirm overwriting it" % PKG_PATH)
    sh(serial, "mkdir -p /data/QF"); part = PKG_PATH + ".part"; sh(serial, "rm -f %s" % part)
    r = subprocess.run(["adb", "-s", serial, "push", str(zip_path), part], capture_output=True, text=True, timeout=3600)
    if r.returncode: raise RuntimeError("adb push failed: " + (r.stderr or r.stdout)[-200:])
    n = sh(serial, "wc -c < %s" % part)[1].strip()
    if n != str(size): sh(serial, "rm -f %s" % part); raise RuntimeError("size on the unit %s != %d" % (n, size))
    loc = sha_local(zip_path); dev = dev_sha_file(serial, part) if have_sha(serial) else None
    if have_sha(serial) and dev != loc: sh(serial, "rm -f %s" % part); raise RuntimeError("SHA-256 on the unit differs from the local package")
    sh(serial, "mv %s %s && chmod 0644 %s" % (part, PKG_PATH, PKG_PATH))
    st = {"serial": adb.unit_id(serial), "sha256": loc, "size": size, "path": PKG_PATH, "verified_on_unit": bool(dev), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    Path(state_file).write_text(json.dumps(st, indent=1), encoding="utf8"); log("pushed %s (%d bytes, SHA-256 %s%s)" % (PKG_PATH, size, loc[:16], ", verified on the unit" if dev else ", size verified only"))
    return st


def package_on_unit(serial, state_file):
    """READ-ONLY. Is the pushed package still there and intact? -> (ok, text)"""
    try: st = json.loads(Path(state_file).read_text(encoding="utf8"))
    except (OSError, ValueError): return False, "not pushed yet"
    n = sh(serial, "wc -c < %s 2>/dev/null" % PKG_PATH)[1].strip()
    if n != str(st["size"]): return False, "missing or different size on the unit"
    if have_sha(serial):
        d = dev_sha_file(serial, PKG_PATH)
        if d != st["sha256"]: return False, "SHA-256 on the unit differs"
    return True, "on the unit, %d bytes, SHA-256 %s" % (st["size"], st["sha256"][:16])


def remove_package(serial):
    sh(serial, "rm -f %s %s.part" % (PKG_PATH, PKG_PATH))


# ---------------------------------------------------------------- stage 3 (WRITES recovery + vbmeta, then starts the recovery)
def checks(serial, bootstrap_dir, zip_path, template, state_file, backup_dir):
    """READ-ONLY gate list for the flash. -> (all ok, [(ok, text)]). template = dict(recovery, vbmeta) of the stock pair the bootstrap was built from (paths)."""
    res = []; add = lambda ok, t: res.append((bool(ok), t))
    f = adb.facts(serial); add(f["ok"], "unit is a ROCO K706 with a root shell, no A/B layout")
    serialno = adb.unit_id(serial)
    b = Path(bootstrap_dir); okb, resb = (False, [])
    try: okb, resb = bootstrap.verify(b / "recovery.img", b / "vbmeta.img")
    except Exception as e: resb = [("FAIL", str(e)[:80])]
    add(okb, "bootstrap built and valid (%s)" % b)
    ok_bk, t = backup_ok(backup_dir, serialno); add(ok_bk, "partition backup of this unit: " + t)
    ok_pk, t = package_on_unit(serial, state_file); add(ok_pk, "package: " + t)
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            vbp = adb.pull(serial, "vbmeta", t, lambda s: None); dv = avb.info(vbp); tv = avb.info(template["vbmeta"])
        add(dv["sha1"] == bootstrap.ROOT_KEY_SHA1, "the unit's root vbmeta is signed with the public AOSP testkey (the bootloader's anchor)")
        dc = {c["name"]: c["sha1"] for c in dv["chains"] if c["name"] != "recovery"}; tc = {c["name"]: c["sha1"] for c in tv["chains"] if c["name"] != "recovery"}
        add(dc == tc, "every chain of the unit's vbmeta except recovery equals the stock template (our root vbmeta will not break the system's verification)" + ("" if dc == tc else ": they differ - another firmware?"))
    except Exception as e: add(False, "could not read the unit's vbmeta: %s" % str(e)[:80])
    try:
        zv = zipfile_read(zip_path, "vbmeta.img"); pc = {c["name"]: c["sha1"] for c in avb.parse_chains(zv)[0]}
        bc = {c["name"]: c["sha1"] for c in avb.parse_chains((b / "vbmeta.img").read_bytes())[0]}
        add(pc.get("recovery") == bc.get("recovery") and pc.get("recovery"), "the package's vbmeta and the bootstrap's vbmeta name the same recovery key")
    except Exception as e: add(False, "chain check failed: %s" % str(e)[:60])
    for part, size in (("recovery", REC_SIZE), ("vbmeta", VB_SIZE)):
        add(part_size(serial, part) == size, "%s partition is exactly %d bytes" % (part, size))
    wipe = sh(serial, "ls /great/clear_all_flag /great/clear_great_flag 2>/dev/null")[1].strip(); cud = sh(serial, "getprop persist.sys.clear_user_data")[1].strip().lower()
    add(not wipe and cud not in ("true", "1"), "no wipe flag is set on the unit (the stock recovery deletes /great and car.config when /great/clear_*_flag exists)" + (": found " + wipe.replace("\n", " ") if wipe else (": persist.sys.clear_user_data=" + cud if cud in ("true", "1") else "")))
    try:
        import zipfile as _z, re as _re
        meta = _z.ZipFile(zip_path).read("META-INF/com/android/metadata").decode(); pb = _re.search(r"post-build=(.*)", meta).group(1).strip(); cur = sh(serial, "getprop ro.build.fingerprint")[1].strip()
        add(True, "unit runs %s; the package is %s%s" % (cur or "?", pb, "" if cur == pb else "  (DIFFERENT firmware: installing replaces the system with the package's version)"))
        risky = package_risky_writes(zip_path)
        add(not risky, "the package writes no bootloader/TEE/device-tree partitions" + (": it writes " + ", ".join(risky) + " (build with scope safe or minimal)" if risky else ""))
    except Exception as e: add(False, "could not read the package metadata: %s" % str(e)[:60])
    return all(ok for ok, _ in res), res


def package_risky_writes(zip_path):
    """Bootloader / TEE / device-tree partitions the package's updater-script writes (READ-ONLY on the package)."""
    import re, zipfile
    sc = zipfile.ZipFile(zip_path).read("META-INF/com/google/android/updater-script").decode()
    return [p for p in sorted(set(re.findall(r'by-name/(\w+)"\);', sc))) if p in ("uboot", "uboot_bak", "sml", "sml_bak", "trustos", "trustos_bak", "teecfg", "teecfg_bak", "dtbo")]


def zipfile_read(path, name):
    import zipfile
    with zipfile.ZipFile(path) as z: return z.read(name)


def _stage(serial, files, log):
    sh(serial, "rm -rf %s; mkdir -p %s" % (STAGE, STAGE))
    for local, name in files:
        r = subprocess.run(["adb", "-s", serial, "push", str(local), "%s/%s" % (STAGE, name)], capture_output=True, text=True, timeout=600)
        if r.returncode: raise RuntimeError("push %s failed: %s" % (name, (r.stderr or r.stdout)[-120:]))
        loc = sha_local(local); dev = dev_sha_file(serial, "%s/%s" % (STAGE, name))
        if dev != loc: raise RuntimeError("%s: SHA-256 on the unit differs after the push" % name)
        log("  staged %s" % name)


def _write_pair(serial, rec, vb):
    cmd = ("dd if=%s/%s of=%srecovery bs=1048576 2>&1 && dd if=%s/%s of=%svbmeta bs=1048576 2>&1 && sync && echo QCM_WRITE_OK" % (STAGE, rec, BY, STAGE, vb, BY))
    rc, out, err = sh(serial, cmd, timeout=300); return "QCM_WRITE_OK" in out, (out + err)[-300:]


def _read_back(serial, rec_sha, vb_sha):
    return dev_sha_part(serial, "recovery", REC_SIZE) == rec_sha and dev_sha_part(serial, "vbmeta", VB_SIZE) == vb_sha


def flash(serial, bootstrap_dir, preflash_dir, typed_serial, log=print, start=True):
    """WRITES recovery and vbmeta of the unit, then starts the update from the recovery. Preconditions are re-checked by the caller with checks(); the serial typed by the user must equal the unit's.
    Order: read the current pair (rollback) + stage files + verify -> write /great keep flag and /cache/recovery/command -> write recovery then vbmeta in one shell command -> read both back by SHA-256 -> reboot recovery.
    A failed read-back rolls the previous pair back and removes the command file. vbmeta_bak is NOT touched (it stays the stock copy: the bootloader's fallback)."""
    serialno = adb.unit_id(serial)
    if not typed_serial or typed_serial.strip() != serialno: raise RuntimeError("the typed serial does not match the unit (%s)" % serialno)
    b = Path(bootstrap_dir); rec, vb = b / "recovery.img", b / "vbmeta.img"
    rsha, vsha = sha_local(rec), sha_local(vb)
    log("reading the unit's CURRENT recovery + vbmeta (the rollback pair) ...")
    pre_r = adb.pull(serial, "recovery", preflash_dir, lambda s: None); pre_v = adb.pull(serial, "vbmeta", preflash_dir, lambda s: None); srsha, svsha = sha_local(pre_r), sha_local(pre_v)
    log("staging the bootstrap and the rollback pair on the unit ..."); _stage(serial, [(rec, "recovery.img"), (vb, "vbmeta.img"), (pre_r, "stock_recovery.img"), (pre_v, "stock_vbmeta.img")], log)
    sh(serial, "touch %s" % KEEP_FLAG)
    if not sh(serial, "ls %s 2>/dev/null" % KEEP_FLAG)[1]: raise RuntimeError("could not set the keep-data flag %s" % KEEP_FLAG)
    sh(serial, "mkdir -p /cache/recovery")
    sh(serial, "printf '%%s\\n' '--update_package=%s' '--locale=en_US' > %s" % (PKG_PATH, CMD_FILE))          # '%%s' format: a format string starting with '--' is read as an option
    if PKG_PATH not in sh(serial, "cat %s" % CMD_FILE)[1]: raise RuntimeError("could not write %s" % CMD_FILE)
    log("writing recovery and vbmeta (one shell command) ...")
    ok, tail = _write_pair(serial, "recovery.img", "vbmeta.img")
    good = ok and _read_back(serial, rsha, vsha)
    if not good:
        log("WRITE OR READ-BACK FAILED (%s): rolling the previous pair back ..." % tail.strip()[-120:])
        ok2, _ = _write_pair(serial, "stock_recovery.img", "stock_vbmeta.img"); back = ok2 and _read_back(serial, srsha, svsha)
        sh(serial, "rm -f %s" % CMD_FILE)
        raise RuntimeError("write failed; previous pair %s. The unit must NOT be rebooted normally until a working pair is on it." % ("restored and verified" if back else "NOT restored: use the KEY wire / SPD rescue"))
    log("read-back verified: recovery and vbmeta on the unit are the bootstrap (SHA-256).")
    if start:
        log("starting the recovery (no normal boot) ...")
        rc, out, err = sh(serial, "reboot recovery", timeout=20)
        log("reboot recovery sent (the connection ends now)")
    return {"serial": serialno, "recovery_sha256": rsha, "vbmeta_sha256": vsha, "started": start}
