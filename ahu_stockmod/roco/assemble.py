# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Build a modified K706 update.zip from the stock package, offline.
 core edit (always): delete /system/recovery-from-boot.p, so the stock firmware cannot put the factory recovery back on a normal boot (our recovery would be overwritten otherwise);
 optional edits: removals (debloat) per partition. Changed partitions are re-footed and their vbmeta_<x> re-signed with OUR AVB key; the root vbmeta is rebuilt with those chains
 (and the recovery chain) pointing at our key. Unchanged partitions go into the package byte for byte. The package is signed with OUR OTA key."""
import json, os, re, shutil, subprocess, tempfile, time, zipfile
from pathlib import Path
from ..ctx import R
from . import avb, blockota as bo, check, extras, keys, rimg, rmagisk

RECOVERY_PATCH = "/system/recovery-from-boot.p"
SIGNAPK = R / "host-tools/linux-x86/framework/signapk.jar"
CORE = {"system": [RECOVERY_PATCH]}

# What the package writes to raw partitions besides the system images (from the stock updater-script). Scope decides what stays:
#   minimal: dynamic partitions, boot, vbmeta*      safe (default): + socko (kernel modules) + wifi/bt and gps firmware      full: the stock script unchanged (bootloader, TEE, dtbo, NV)
LOADER_PARTS = {"uboot", "uboot_bak", "sml", "sml_bak", "trustos", "trustos_bak", "teecfg", "teecfg_bak"}
SCOPES = {"minimal": "dynamic partitions, boot, vbmeta only", "safe": "+ socko and the wifi/bt/gps firmware (no bootloader, TEE, device tree)", "full": "everything the stock package writes, incl. bootloader and device tree"}
DROP = {"minimal": LOADER_PARTS | {"dtbo", "wcnmodem", "gnssmodem", "socko"}, "safe": LOADER_PARTS | {"dtbo"}, "full": set()}


def scope_script(script, scope):
    """Updater-script and the zip entries to drop for a scope. -> (new script text, set of zip entry names to leave out)"""
    drop = DROP[scope]; out = []; gone = set(); lines = script.split("\n"); i = 0
    while i < len(lines):
        l = lines[i]; m = re.match(r'ui_print\("write (\S+) to partition /\w+ \.\.\.\."\);', l)
        m2 = re.match(r'package_extract_file\("([^"]+)", "[^"]*/by-name/(\w+)"\);', lines[i + 1]) if m and i + 1 < len(lines) else None
        if m2:
            fname, part = m2.group(1), m2.group(2)          # the by-name partition decides (the label in ui_print differs: /tos is trustos)
            if part in drop: gone.add(fname); i += 2; continue
        if "socko" in drop and l.startswith('ui_print("Patching socko image'):
            j = i
            while j < len(lines) and not lines[j].strip().startswith("abort(") : j += 1
            gone |= {"socko.new.dat.br", "socko.transfer.list", "socko.patch.dat"}; i = j + 1; continue
        if scope != "full" and "nvmerge" in l: gone.add(re.search(r'package_extract_file\("([^"]+)"', l).group(1)); i += 1; continue
        out.append(l); i += 1
    text = "\n".join(out)
    still = set(re.findall(r'package_extract_file\("([^"]+)"', text)); gone -= still          # e.g. u-boot.bin is written to uboot AND uboot_bak: both are dropped together, the name is gone
    return text, gone



def sign(src, dst, k):
    r = subprocess.run(["java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", str(SIGNAPK), "-w", str(k["ota_cert"]), str(k["ota_pk8"]), str(src), str(dst)], capture_output=True, text=True)
    if r.returncode: raise SystemExit("signapk failed: " + r.stderr[:300])


def build(stock_zip, out_zip, work, remove=None, log=print, keep_work=False, progress=None, scope="safe", magisk=False, apks=None):
    """remove = {partition: [absolute paths inside the image]} on top of the core edit; magisk = Magisk-patched boot image; apks = own APKs (dicts from extras.scan()), preinstalled in /system/app.
    -> dict(zip, sha256, size, changed, lines, extras)"""
    from . import cli
    if scope not in SCOPES: raise SystemExit("unknown scope %r (minimal, safe, full)" % scope)
    i = cli.info(stock_zip)
    if "error" in i or not cli.is_k706(i): raise SystemExit("not a ROCO K706 block OTA package")
    k = keys.ensure(log); work = Path(work); out_zip = Path(out_zip); work.mkdir(parents=True, exist_ok=True); out_zip.parent.mkdir(parents=True, exist_ok=True)
    edits = {p: list(v) for p, v in CORE.items()}
    if apks and "system" not in edits: edits["system"] = []
    for p, v in (remove or {}).items(): edits.setdefault(p, []).extend(x for x in v if x not in edits.get(p, []))
    ops = i["ops"]; changed = sorted(edits); need = sum(ops["sizes"][p] for p in set(changed) | ({"system", "product"} if set(changed) & {"system", "product"} else set()))
    est = need + (ops["sizes"]["system"] // 2 if "system" in changed else 0) + Path(stock_zip).stat().st_size
    free = shutil.disk_usage(work).free
    if free < est * 1.05: raise SystemExit("not enough free space in %s: about %d MiB needed, %d MiB free" % (work, est >> 20, free >> 20))
    progress = progress or (lambda name: None); progress("images")
    zin = zipfile.ZipFile(stock_zip); lines = []; t0 = time.time(); stage = work / "stage"; stage.mkdir(exist_ok=True); foot = {}; extra_files = []
    vb_parts = {"vbmeta_system": ["system", "product"], "vbmeta_vendor": ["vendor"]}
    redo = [v for v, ps in vb_parts.items() if set(ps) & set(changed)]
    for p in sorted(set(changed) | {x for v in redo for x in vb_parts[v]}):          # footed images are needed for every partition a re-signed vbmeta covers
        img = stage / (p + ".img"); log("[%s] unpack ..." % p); bo.unpack(stock_zip, p, img, ops["sizes"][p]); foot[p] = rimg.footer(img)
        if p in edits:
            rimg.strip(img, foot[p]); done = rimg.remove(img, edits[p], log); ok, msg = rimg.fsck(img)
            if not ok: raise SystemExit("[%s] e2fsck found problems after the edit: %s" % (p, msg))
            lines.append("%s: removed %d path(s), %.1f MiB freed" % (p, len(done), rimg.remove.freed / 2**20))
            if p == "system" and apks:
                placed = extras.install(img, apks, log); extra_files += placed; ok, msg = rimg.fsck(img)
                if not ok: raise SystemExit("[%s] e2fsck found problems after adding your APKs: %s" % (p, msg))
                lines.append("system: %d own app(s) preinstalled in %s (%d files read back and compared)" % (len(apks), extras.APP_DIR, len(placed)))
            z = rimg.zero_free(img); ok, msg = rimg.fsck(img)
            if not ok: raise SystemExit("[%s] e2fsck found problems after zeroing free blocks: %s" % (p, msg))
            rimg.refoot(img, p, foot[p]); log("[%s] edited, %d free blocks zeroed, re-footed" % (p, z))
    outs = {}
    for v in redo:
        o = stage / (v + ".img"); rimg.make_vbmeta(o, [stage / (p + ".img") for p in vb_parts[v]], k["avb_pem"]); outs[v] = o.read_bytes()
    blob, _ = avb.avb_key_blob(k["avb_pem"]); replace = {"recovery": blob}
    if magisk:
        progress("magisk"); bootp, mlines = rmagisk.build_boot(stock_zip, stage / "mg", k["avb_pem"], log); outs["boot"] = bootp.read_bytes(); replace["boot"] = blob
        lines += ["boot: Magisk-patched, footer signed with our AVB key, root vbmeta chain for boot points at our key"] + ["  " + l for l in mlines]
    for v in redo: replace[v] = blob
    root = stage / "vbmeta.img"; avb.build_root(stage and cli_stock_vbmeta(zin, stage), root, replace=replace); outs["vbmeta"] = root.read_bytes()
    new = {}; progress("pack")
    for p in changed:
        log("[%s] pack ..." % p); r = bo.pack(stage / (p + ".img"), p, stage / "pk"); lines.append("%s: %d blocks written, %d zero" % (p, r["new"], r["zero"]))
        for e in (".new.dat.br", ".transfer.list", ".patch.dat"): new[p + e] = stage / "pk" / (p + e)
        (stage / (p + ".img")).unlink()
    unsigned = work / "unsigned.zip"; us = "META-INF/com/google/android/updater-script"
    new_script, gone = scope_script(zin.read(us).decode(), scope); lines.append("scope %s: %s; left out of the package: %s" % (scope, SCOPES[scope], ", ".join(sorted(gone)) or "nothing"))
    with zipfile.ZipFile(unsigned, "w", zipfile.ZIP_STORED) as zo:
        for zi in zin.infolist():
            n = zi.filename
            if n == "META-INF/com/android/otacert" or n in gone: continue
            if n == us: zo.writestr(zipfile.ZipInfo(n, zi.date_time), new_script.encode()); continue
            if n in new: zo.write(new[n], n); continue
            if n[:-4] in outs and n.endswith(".img"): zo.writestr(zipfile.ZipInfo(n, (2009, 1, 1, 0, 0, 0)), outs[n[:-4]]); continue
            ni = zipfile.ZipInfo(n, zi.date_time); ni.compress_type = zipfile.ZIP_STORED; ni.external_attr = zi.external_attr
            with zin.open(zi) as src, zo.open(ni, "w", force_zip64=zi.file_size > (1 << 31)) as dst: shutil.copyfileobj(src, dst, 1 << 22)
    progress("sign"); log("signing ..."); sign(unsigned, out_zip, k); unsigned.unlink()
    shutil.rmtree(stage, ignore_errors=True) if not keep_work else None
    return dict(zip=out_zip, sha256=check.sha256(out_zip), size=out_zip.stat().st_size, changed=changed, lines=lines, seconds=time.time() - t0, resigned=redo, extras=extra_files, magisk=bool(magisk))


def cli_stock_vbmeta(zin, stage):
    p = stage / "vbmeta.stock.img"; p.write_bytes(zin.read("vbmeta.img")); return p
