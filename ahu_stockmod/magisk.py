# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Magisk boot image and matching vbmeta, created from the firmware's own boot.img (replaces the prebuilt boot-fixed/vbmeta-fixed files).
Follows Magisk's boot_patch.sh (v31): unpack, ramdisk patch, dtb/kernel patch, repack; then an AVB hash footer for the boot partition and a vbmeta image
that carries the descriptors of boot/dtbo/recovery/vendor plus the chain to vbmeta_system. Linux x86_64 only (magiskboot is the static build from the Magisk APK)."""
import os, re, shutil, subprocess, zipfile
from pathlib import Path
from .ctx import R, TMPBASE

KERNEL_PATCHES = [
    ("49010054011440B93FA00F71E9000054010840B93FA00F7189000054001840B91FA00F7188010054", "A1020054011440B93FA00F7140020054010840B93FA00F71E0010054001840B91FA00F7181010054"),
    ("821B8012", "E2FF8F12"),
    ("70726F63615F636F6E66696700", "70726F63615F6D616769736B00"),
]


def _run(*a, cwd=None, env=None, ok=(0,)):
    r = subprocess.run([str(x) for x in a], cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode not in ok: raise SystemExit(f"{Path(str(a[0])).name} {' '.join(str(x) for x in a[1:3])} failed ({r.returncode}): {(r.stdout + r.stderr).strip()[-400:]}")
    return r


def tools(apk):
    """Unpack the helper binaries from the Magisk APK (cached)."""
    d = TMPBASE / "magisk-tools"; stamp = f"{apk.stat().st_size}-{apk.stat().st_mtime_ns}"
    if (d / ".stamp").is_file() and (d / ".stamp").read_text() == stamp: return d
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    with zipfile.ZipFile(apk) as z:
        for src, dst in (("lib/x86_64/libmagiskboot.so", "magiskboot"), ("lib/arm64-v8a/libmagisk.so", "magisk"),
                         ("lib/arm64-v8a/libmagiskinit.so", "magiskinit"), ("lib/arm64-v8a/libinit-ld.so", "init-ld")):
            (d / dst).write_bytes(z.read(src)); (d / dst).chmod(0o755)
    (d / ".stamp").write_text(stamp); return d


def parse_props(avb, img):
    """-> list of (key, value) from 'avbtool info_image' (order kept, duplicates kept)."""
    out = subprocess.run([avb, "info_image", "--image", str(img)], capture_output=True, text=True).stdout
    return re.findall(r"^\s*Prop: (\S+) -> '(.*)'$", out, re.M)


def patch_boot(apk, boot_in, boot_out, preinit, work, keep=False):
    """Stock boot.img -> Magisk patched image (without AVB footer). Raises SystemExit on any problem.
    keep=True sets KEEPVERITY and KEEPFORCEENCRYPT (the ramdisk fstabs keep avb= and encryption; used for the K706, whose verified-boot chain stays valid with our key)."""
    t = tools(apk); w = Path(work); shutil.rmtree(w, ignore_errors=True); w.mkdir(parents=True)
    for n in ("magiskboot", "magisk", "magiskinit", "init-ld"): shutil.copy2(t / n, w / n)
    shutil.copyfile(boot_in, w / "boot.img"); mb = w / "magiskboot"
    # The tested LF2 build ran the ramdisk "patch" step with KEEPVERITY/KEEPFORCEENCRYPT unset (= false): it removes avb=/avb_keys= and fileencryption= from the
    # ramdisk fstabs (backups in .backup/), while the Magisk config file records true/true. This reproduces exactly that state.
    env = {k: v for k, v in os.environ.items() if k not in ("KEEPVERITY", "KEEPFORCEENCRYPT", "PATCHVBMETAFLAG")}
    if keep: env["KEEPVERITY"] = "true"; env["KEEPFORCEENCRYPT"] = "true"
    r = _run(mb, "unpack", "boot.img", cwd=w, ok=(0, 3))
    if r.returncode == 3: raise SystemExit("vendor_boot style images are not supported")
    if not (w / "ramdisk.cpio").is_file(): raise SystemExit("boot image has no ramdisk.cpio - unsupported layout")
    st = _run(mb, "cpio", "ramdisk.cpio", "test", cwd=w, ok=(0, 1, 2)).returncode
    if st != 0: raise SystemExit("boot image is not stock (already patched or unsupported)")
    sha1 = _run(mb, "sha1", "boot.img", cwd=w).stdout.strip()
    shutil.copy2(w / "ramdisk.cpio", w / "ramdisk.cpio.orig")
    _run(mb, "compress=xz", "magisk", "magisk.xz", cwd=w); _run(mb, "compress=xz", "init-ld", "init-ld.xz", cwd=w)
    cfg = f"KEEPVERITY=true\nKEEPFORCEENCRYPT=true\nRECOVERYMODE=false\nVENDORBOOT=false\n" + (f"PREINITDEVICE={preinit}\n" if preinit else "") + f"SHA1={sha1}\n"
    (w / "config").write_text(cfg)
    _run(mb, "cpio", "ramdisk.cpio", "add 0750 init magiskinit", "mkdir 0750 overlay.d", "mkdir 0750 overlay.d/sbin", "add 0644 overlay.d/sbin/magisk.xz magisk.xz",
         "add 0644 overlay.d/sbin/init-ld.xz init-ld.xz", "patch", "backup ramdisk.cpio.orig", "mkdir 000 .backup", "add 000 .backup/.magisk config", cwd=w, env=env)
    for dt in ("dtb", "kernel_dtb", "extra"):
        if (w / dt).is_file():
            if _run(mb, "dtb", dt, "test", cwd=w, ok=(0, 1)).returncode != 0: raise SystemExit(f"{dt} of this boot image was patched by an unsupported Magisk")
            _run(mb, "dtb", dt, "patch", cwd=w, ok=(0, 1))
    if (w / "kernel").is_file():
        patched = False
        for a, b in KERNEL_PATCHES:
            if _run(mb, "hexpatch", "kernel", a, b, cwd=w, ok=(0, 1)).returncode == 0: patched = True
        if not patched: (w / "kernel").unlink()
    _run(mb, "repack", "boot.img", cwd=w)
    shutil.copyfile(w / "new-boot.img", boot_out); return cfg


def build_boot_and_vbmeta(c, preinit):
    """Create <work>/magisk/boot.img (with AVB footer) and vbmeta.img from the stock images of this firmware. Returns (boot_path, vbmeta_path)."""
    avb = c.avb; w = c.tmp / "magisk"; w.mkdir(parents=True, exist_ok=True)
    apk = R / c.pipe["magisk_apk"]
    if not apk.is_file(): raise SystemExit(f"Magisk APK missing: {apk}")
    stock_boot = c.E / "boot.img"; stock_vbmeta = c.E / "vbmeta.img"
    raw = w / "boot-patched.img"; print("  magisk: patching boot.img (preinit device %s)" % (preinit or "none"))
    patch_boot(apk, stock_boot, raw, preinit, w / "work")
    size = stock_boot.stat().st_size
    subprocess.run([avb, "erase_footer", "--image", str(raw)], capture_output=True)
    boot = w / "boot.img"; shutil.copyfile(raw, boot)
    args = [avb, "add_hash_footer", "--image", boot, "--partition_size", size, "--partition_name", "boot", "--hash_algorithm", "sha256", "--salt", os.urandom(32).hex()]
    for k, v in parse_props(avb, stock_boot): args += ["--prop", f"{k}:{v}"]
    _run(*args)
    vb = w / "vbmeta.img"
    args = [avb, "make_vbmeta_image", "--output", vb, "--key", c.p("vbmeta_key"), "--algorithm", "SHA256_RSA4096", "--rollback_index", 0, "--padding_size", 4096,
            "--chain_partition", f"vbmeta_system:2:{c.p('vbmeta_system_pubkey_bin')}"]
    for img in (boot, c.E / "dtbo.img", c.E / "recovery.img", c.E / "vendor.img"): args += ["--include_descriptors_from_image", img]
    _run(*args)      # the props of boot/dtbo/recovery/vendor come with the included descriptors
    return boot, vb
