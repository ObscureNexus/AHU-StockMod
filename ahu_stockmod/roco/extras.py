# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Own APKs for the ROCO K706 (Android 10, SDK 29): they are preinstalled as system apps in /system/app/<package>/ of the system image (the system image is the one that gets space from
the debloat; product and vendor have only a few MiB free). Native libraries of arm64-v8a are also extracted to <app>/lib/arm64/ like the apps of the manufacturer, so the package manager
finds them on the read-only partition. Every file is read back from the finished image and compared (size, SHA-256, mode, owner, SELinux label). Read-only on the unit: it only edits images."""
import hashlib, re, tempfile, zipfile
from pathlib import Path
from .. import apks as apkmod
from . import rimg

ANDROID_SDK = 29                        # Android 10
APP_DIR = "/system/app"
LABEL = b"u:object_r:system_file:s0\0"  # as on the stock files (with the terminating NUL)


def problem(d):
    """K706-specific reason why an APK cannot be used ('' = fine). `d` = one entry of apks.scan()."""
    if d.get("problem"): return d["problem"]
    if d.get("split"): return "split APK (no single base.apk): not supported"
    if d.get("min_sdk") and d["min_sdk"] > ANDROID_SDK: return "needs Android SDK %d, the K706 runs Android 10 (SDK %d)" % (d["min_sdk"], ANDROID_SDK)
    return ""


def scan(folder=None):
    """APKs next to the tool with the K706 checks added (key 'problem')."""
    out = []
    for d in apkmod.scan(folder):
        d["problem"] = problem(d); out.append(d)
    return out


def native_libs(apk):
    """[(zip name, file name)] of the arm64-v8a libraries of an APK."""
    with zipfile.ZipFile(apk) as z: return [(i.filename, Path(i.filename).name) for i in z.infolist() if re.match(r"lib/arm64-v8a/[^/]+\.so$", i.filename)]


def footprint(d):
    """Bytes the app needs in the image: APK + extracted libraries + directory blocks (4 KiB each) + a margin."""
    n = d["size"]; libs = native_libs(d["path"])
    with zipfile.ZipFile(d["path"]) as z: n += sum(z.getinfo(zn).file_size for zn, _ in libs)
    return n + 4096 * (2 + (2 if libs else 0) + len(libs)) + 65536


def _label_file(tmp):
    p = Path(tmp) / "label.bin"; p.write_bytes(LABEL); return p


def install(img, apks, log=print):
    """Write the apps into the (footer-stripped, edited) system image. -> list of (dst, source Path, sha256) for the read-back."""
    need = sum(footprint(d) for d in apks); free = rimg.free_bytes(img)
    if need > free: raise SystemExit("not enough free space in the system image for your APKs: %.1f MiB needed, %.1f MiB free - remove more apps in the Debloat step (or fewer APKs)" % (need / 2**20, free / 2**20))
    placed = []
    with tempfile.TemporaryDirectory() as tmp:
        lab = _label_file(tmp); cmds = []
        def mkdir(p): cmds.extend(["mkdir " + p, "sif %s uid 0" % p, "sif %s gid 0" % p, "sif %s mode 040755" % p, "ea_set -f %s %s security.selinux" % (lab, p)])
        def put(src, dst, mode="0100644"):
            cmds.extend(["write %s %s" % (src, dst), "sif %s uid 0" % dst, "sif %s gid 0" % dst, "sif %s mode %s" % (dst, mode), "ea_set -f %s %s security.selinux" % (lab, dst)])
            placed.append((dst, Path(src), hashlib.sha256(Path(src).read_bytes()).hexdigest()))
        for d in apks:
            pkg = d["package"]; base = "%s/%s" % (APP_DIR, pkg)
            if rimg.exists(img, base): raise SystemExit("%s already exists in the system image" % base)
            link = Path(tmp) / ("%s.apk" % pkg); link.symlink_to(Path(d["path"]).resolve())          # debugfs splits its commands at spaces: use a path without them
            mkdir(base); put(link, "%s/%s.apk" % (base, pkg))
            libs = native_libs(d["path"])
            if libs:
                mkdir(base + "/lib"); mkdir(base + "/lib/arm64")
                with zipfile.ZipFile(d["path"]) as z:
                    for zn, fn in libs:
                        f = Path(tmp) / ("%s__%s" % (pkg, fn)); f.write_bytes(z.read(zn)); put(f, "%s/lib/arm64/%s" % (base, fn))
        out = rimg.debugfs(img, cmds, write=True)
        # the writes read from the temporary files: take them out of the temp dir's lifetime by hashing now, and read back inside this block
        errs = [l for l in out.splitlines() if l.strip() and not l.startswith(("debugfs", "Allocated inode")) and "ea_set" not in l]
        if errs: log("debugfs messages: " + "; ".join(errs[:4]))
        res = readback(img, placed)
    log("  %d app(s) placed in %s, read back from the image: all files equal (size, SHA-256, mode 0644, root, label system_file)" % (len(apks), APP_DIR))
    return res


def readback(img, placed):
    """Dump every written file from the image and compare with the source. Raises SystemExit on any difference. -> [(dst, size, sha256)]"""
    res = []
    with tempfile.TemporaryDirectory() as tmp:
        for dst, src, sha in placed:
            data = rimg.cat(img, dst)
            if not data: raise SystemExit("read-back: %s is not in the image" % dst)
            if hashlib.sha256(data).hexdigest() != sha: raise SystemExit("read-back: %s differs from the source file" % dst)
            st = rimg.debugfs(img, ["stat " + dst, "ea_get " + dst + " security.selinux"])
            if not re.search(r"Mode:\s+0644\b", st) or not re.search(r"User:\s+0\s+Group:\s+0", st) or "u:object_r:system_file:s0" not in st:
                raise SystemExit("read-back: owner, mode or SELinux label of %s is wrong" % dst)
            res.append((dst, len(data), sha))
    return res
