# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Magisk boot image for the ROCO K706, made from the boot.img of the package (offline).
The boot partition is chained in the root vbmeta (stock key ea410c1b...). The patched image therefore gets an AVB hash footer signed with OUR AVB key, and the root vbmeta of the
package names our key for the 'boot' chain (assemble.build does that). The ramdisk keeps verity and encryption (KEEPVERITY/KEEPFORCEENCRYPT), because the chain stays valid.
Very experimental on this platform: never tried on a unit."""
import hashlib, re, shutil, subprocess, zipfile
from pathlib import Path
from .. import magisk
from ..ctx import R
from . import avb, bootimg as bi

def apk_path():
    """The bundled Magisk APK (the file the QCM6125 side uses, config/pipeline.json: magisk_apk)."""
    import json
    from ..ctx import B
    rel = json.loads((B / "config/pipeline.json").read_text(encoding="utf8"))["magisk_apk"]; p = R / rel
    if not p.is_file(): raise SystemExit("Magisk APK not found: %s" % p)
    return p


def footer_info(img):
    """Hash footer of a boot image -> dict(part_size, orig_size, props, name, algorithm, key_sha1)."""
    t = avb.run("info_image", "--image", img).stdout
    g = lambda k: (re.search(k + r":\s+(\S+)", t) or [None, None])[1]
    if not g("Original image size"): raise SystemExit("%s has no AVB footer" % img)
    return dict(part_size=int(g("Image size")), orig_size=int(g("Original image size")), name=g("Partition Name"), algorithm=g("Algorithm"), key_sha1=g("Public key \\(sha1\\)"),
                props=re.findall(r"Prop: (\S+) -> '([^']*)'", t))


def build_boot(stock_zip, stage, avb_pem, log=print, apk=None):
    """-> (path of the new boot.img, report lines). Raises SystemExit when a check fails."""
    stage = Path(stage); stage.mkdir(parents=True, exist_ok=True); apk = Path(apk) if apk else apk_path()
    stock = stage / "boot.stock.img"; stock.write_bytes(zipfile.ZipFile(stock_zip).read("boot.img"))
    sf = footer_info(stock); log("[boot] stock footer: partition %d MiB, image %d bytes, signed by %s" % (sf["part_size"] >> 20, sf["orig_size"], (sf["key_sha1"] or "?")[:12]))
    raw = stage / "boot.patched.img"; w = stage / "magisk-work"
    magisk.patch_boot(apk, stock, raw, None, w, keep=True)
    subprocess.run([str(avb.avbtool()), "erase_footer", "--image", str(raw)], capture_output=True)
    if raw.stat().st_size + 8192 > sf["part_size"]: raise SystemExit("the patched boot image (%d bytes) does not fit the boot partition (%d bytes)" % (raw.stat().st_size, sf["part_size"]))
    out = stage / "boot.img"; shutil.copyfile(raw, out)
    bi.add_footer(out, "boot", sf["part_size"], avb_pem, props=sf["props"])
    lines = verify_boot(out, stock, avb_pem, apk, w); return out, lines


def _mb(tools, *a, cwd, ok=(0,)):
    r = subprocess.run([str(tools / "magiskboot"), *map(str, a)], cwd=str(cwd), capture_output=True, text=True)
    if r.returncode not in ok: raise SystemExit("magiskboot %s failed (%d): %s" % (a[0], r.returncode, (r.stdout + r.stderr).strip()[-300:]))
    return r


def verify_boot(new, stock, avb_pem, apk, work):
    """Checks of a patched boot image against the stock one. -> [lines]; raises SystemExit on the first failure."""
    new, stock, work = Path(new), Path(stock), Path(work); lines = []
    def need(ok, text):
        lines.append(("ok " if ok else "FAIL ") + text)
        if not ok: raise SystemExit("boot image check failed: " + text)
    nf, sf = footer_info(new), footer_info(stock); mine = avb.avb_key_blob(avb_pem)[1]
    need(nf["key_sha1"] == mine, "footer signed with our AVB key (%s)" % mine[:12])
    need(nf["name"] == "boot" and nf["part_size"] == sf["part_size"] and nf["algorithm"] == sf["algorithm"], "footer: partition boot, size %d, algorithm %s as in the stock image" % (nf["part_size"], nf["algorithm"]))
    need(nf["props"] == sf["props"], "footer properties as in the stock image (%s)" % ", ".join("%s=%s" % p for p in nf["props"]))
    r = avb.run("verify_image", "--image", new, "--key", avb_pem, check=False); need(r.returncode == 0, "avbtool verify_image with our key: " + ("ok" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-120:]))
    need(bi.header(new) == bi.header(stock), "header (addresses, OS version, patch level, command line) identical to the stock image")
    tools = magisk.tools(apk); a, b = work / "chk-stock", work / "chk-new"
    for d, img in ((a, stock), (b, new)):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); shutil.copyfile(img, d / "boot.img"); _mb(tools, "unpack", "boot.img", cwd=d, ok=(0,))
    for part in ("dtb", "recovery_dtbo", "second"):
        if (a / part).is_file() or (b / part).is_file(): need((a / part).is_file() and (b / part).is_file() and (a / part).read_bytes() == (b / part).read_bytes(), "%s unchanged" % part)
    ka, kb = (a / "kernel").read_bytes(), (b / "kernel").read_bytes() if (b / "kernel").is_file() else b""
    lines.append("ok  kernel %s (%d bytes)" % ("unchanged" if ka == kb else "patched by Magisk (hexpatch)", len(kb)))
    need(_mb(tools, "cpio", "ramdisk.cpio", "test", cwd=a, ok=(0, 1, 2)).returncode == 0, "stock ramdisk is unpatched")
    need(_mb(tools, "cpio", "ramdisk.cpio", "test", cwd=b, ok=(0, 1, 2)).returncode == 1, "new ramdisk is recognised as Magisk-patched")
    _mb(tools, "cpio", "ramdisk.cpio", "extract .backup/.magisk cfg", cwd=b); (b / "cfg").chmod(0o600); cfg = (b / "cfg").read_text()      # stored with mode 000
    sha1 = _mb(tools, "sha1", "boot.img", cwd=a).stdout.strip()
    need(("SHA1=" + sha1) in cfg, "Magisk config records the SHA-1 of the stock boot image (%s)" % sha1[:12])
    need("KEEPVERITY=true" in cfg and "KEEPFORCEENCRYPT=true" in cfg, "Magisk config: verity and encryption kept")
    _mb(tools, "cpio", "ramdisk.cpio", "extract init init.new", cwd=b); (b / "init.new").chmod(0o600)
    need(hashlib.sha256((b / "init.new").read_bytes()).hexdigest() == hashlib.sha256((tools / "magiskinit").read_bytes()).hexdigest(), "/init is magiskinit of the bundled Magisk")
    for n in ("overlay.d/sbin/magisk.xz", "overlay.d/sbin/init-ld.xz"): need(_mb(tools, "cpio", "ramdisk.cpio", "exists " + n, cwd=b, ok=(0, 1)).returncode == 0, n + " in the ramdisk")
    need(_mb(tools, "cpio", "ramdisk.cpio", "exists .backup/.magisk", cwd=b, ok=(0, 1)).returncode == 0, ".backup/.magisk in the ramdisk")
    lines.append("ok  Magisk %s from the bundled APK" % apk.name)
    shutil.rmtree(a, ignore_errors=True); shutil.rmtree(b, ignore_errors=True)
    return lines
