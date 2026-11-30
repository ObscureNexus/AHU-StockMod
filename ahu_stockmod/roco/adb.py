# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""ADB access to a running K706, READ-ONLY: connect, read properties, read partitions (dd to the PC). Nothing in this module writes to the unit.
The K706 factory firmware answers on network ADB (port 9876) with a root shell and no authorisation prompt (ro.secure=0), which is what makes the dd reads possible."""
import re, shutil, subprocess
from pathlib import Path

BYNAME = "/dev/block/platform/soc/soc:ap-apb/71400000.sdio/by-name/"      # from the stock updater-script
READABLE = {"recovery": 41943040, "vbmeta": 1048576, "vbmeta_system": 4096, "vbmeta_vendor": 4096, "boot": 36700160, "dtbo": 8388608}
DEFAULT_PORT = 9876


def have_adb():
    return shutil.which("adb") is not None


def run(args, serial=None, timeout=30, binary=False):
    """adb [-s serial] args... -> (returncode, stdout, stderr). Only the sub-commands connect/devices/shell/exec-out are used by this module."""
    cmd = ["adb"] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout if binary else r.stdout.decode(errors="replace")), r.stderr.decode(errors="replace")


def norm(host):
    host = host.strip()
    return host if ":" in host else "%s:%d" % (host, DEFAULT_PORT)


def connect(host):
    """-> (ok, text)"""
    host = norm(host); rc, out, err = run(["connect", host], timeout=15); t = (out + err).strip()
    return ("connected" in t or "already connected" in t) and "cannot" not in t and "failed" not in t, t


def shell(serial, cmd, timeout=30):
    rc, out, err = run(["shell", cmd], serial, timeout); return rc, out.strip(), err.strip()


def unit_id(serial):
    """Identity of the unit: ro.serialno, else ro.boot.serialno, else the eMMC CID (unique per chip, read-only). '' if nothing usable."""
    for p in ("ro.serialno", "ro.boot.serialno"):
        v = shell(serial, "getprop " + p)[1].strip()
        if v and v.lower() not in ("unknown", "0123456789abcdef", "0"): return v
    cid = shell(serial, "cat /sys/block/mmcblk0/device/cid 2>/dev/null")[1].strip()
    return "cid-" + cid if re.fullmatch(r"[0-9a-fA-F]{32}", cid) else ""


def facts(serial):
    """Read-only survey of the unit. -> dict(ok, lines[(label, value, status)])"""
    rows = []; ok = True
    def get(p): return shell(serial, "getprop " + p)[1]
    uid = shell(serial, "id")[1]; root = "uid=0" in uid
    rows.append(("shell", uid or "no answer", "ok" if root else "FAIL")); ok &= root
    plat = get("ro.qf.platform"); rows.append(("ro.qf.platform", plat, "ok" if plat == "7862" else "FAIL")); ok &= plat == "7862"
    dev = get("ro.product.device"); rows.append(("device", dev, "ok" if dev == "K706" else "FAIL")); ok &= dev == "K706"
    rows.append(("build", get("ro.build.fingerprint"), "info")); rows.append(("android", get("ro.build.version.release") + " (SDK " + get("ro.build.version.sdk") + ")", "info"))
    ab = get("ro.build.ab_update"); rows.append(("A/B layout", ab or "no", "ok" if ab != "true" else "FAIL")); ok &= ab != "true"
    uid = unit_id(serial); rows.append(("serial", uid or "none readable", "ok" if uid else "warn"))
    sup = shell(serial, "blockdev --getsize64 " + BYNAME + "super")[1]
    if sup.isdigit(): rows.append(("super", "%d bytes" % int(sup), "ok" if int(sup) == 4299161600 else "warn"))
    return dict(ok=ok, lines=rows)


def pull(serial, part, out_dir, log=print):
    """Read a partition with dd into out_dir/<part>.img (read-only on the unit). Size must match the known partition size. -> Path"""
    if part not in READABLE: raise ValueError("partition %r is not on the read list" % part)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True); dst = out / (part + ".img")
    cmd = ["adb", "-s", serial, "exec-out", "dd if=%s%s bs=1048576 2>/dev/null" % (BYNAME, part)]
    with open(dst, "wb") as f: r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, timeout=300)
    n = dst.stat().st_size
    if r.returncode or n != READABLE[part]: dst.unlink(missing_ok=True); raise RuntimeError("%s: read %d bytes, expected %d (%s)" % (part, n, READABLE[part], r.stderr.decode(errors="replace")[:120]))
    log("  %s: %d bytes" % (part, n)); return dst
