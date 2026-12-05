# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""CLI part of the ROCO K706 backend: roco-analyze, roco-verify, roco-unpack. Read-only on the package; writes only into the destination folder."""
import json, shutil, sys, time, zipfile
from pathlib import Path
from ..ctx import B
from . import blockota as bo, check


def config():
    return json.loads((B / "config/roco.json").read_text(encoding="utf8"))


def need_tools():
    """System tools of the K706 backend (brotli for the package data, openssl for signatures; e2fsprogs and java as for the QCM6125 builder). Bundled with the builder: avbtool, fec, signapk."""
    from ..deps import _distro
    miss = [t for t in ("brotli", "openssl", "debugfs", "e2fsck", "dumpe2fs", "java") if not shutil.which(t)]
    if miss:
        d = _distro().split()[0:2]; pm = " ".join(d) if d else ""
        hint = {"pacman -S": "pacman -S brotli openssl", "sudo apt": "sudo apt install brotli openssl", "sudo dnf": "sudo dnf install brotli openssl", "sudo zypper": "sudo zypper install brotli openssl"}.get(pm, "install brotli and openssl")
        raise SystemExit("Missing system tool(s): %s\n  install: %s (plus e2fsprogs and a Java runtime if those are listed)" % (", ".join(miss), hint))


def info(path):
    """-> dict with the facts of a K706 block OTA, or {'error': ...}."""
    try: z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e: return {"error": str(e)}
    names = set(z.namelist())
    if "META-INF/com/android/metadata" not in names: return {"error": "no OTA metadata"}
    meta = dict(l.split("=", 1) for l in z.read("META-INF/com/android/metadata").decode().splitlines() if "=" in l)
    if meta.get("ota-type") != "BLOCK" or "dynamic_partitions_op_list" not in names: return {"error": "not a block OTA with dynamic partitions (ota-type=%s)" % meta.get("ota-type")}
    sc = z.read("META-INF/com/google/android/updater-script").decode(errors="replace")
    import re
    plat = re.search(r'ro\.qf\.platform"\) == "([^"]*)"', sc)
    return dict(meta=meta, platform=plat.group(1) if plat else None, ops=bo.read_dynamic_ops(z.read("dynamic_partitions_op_list").decode()),
                writes=re.findall(r'package_extract_file\("([^"]+)", "[^"]*/by-name/([^"]+)"\)', sc), names=sorted(names), size=Path(path).stat().st_size)


def is_k706(i, cfg=None):
    cfg = cfg or config(); m = cfg["match"]
    return "error" not in i and i["platform"] == m["ro_qf_platform"] and i["meta"].get("pre-device") == m["pre_device"] and i["meta"].get("post-sdk-level") == m["post_sdk_level"]


def run(a):
    need_tools(); cfg = config()
    if getattr(a, "zip", None) and not Path(a.zip).is_file(): raise SystemExit("not found: " + a.zip)
    if a.cmd == "roco-analyze":
        i = info(a.zip)
        if "error" in i: print("not usable:", i["error"]); return 1
        m = i["meta"]; k = is_k706(i, cfg)
        print("%s\n  platform: %s" % (a.zip, cfg["title"] if k else "not a ROCO K706 package (ro.qf.platform=%s, pre-device=%s)" % (i["platform"], m.get("pre-device"))))
        print("  build %s\n  Android SDK %s, security patch %s, ota-type %s" % (m.get("post-build"), m.get("post-sdk-level"), m.get("post-security-patch-level"), m.get("ota-type")))
        g = i["ops"]["group"]; print("  dynamic group %s: limit %d MiB; %s" % (g.get("name"), g.get("limit", 0) >> 20, ", ".join("%s %d MiB" % (n, v >> 20) for n, v in i["ops"]["sizes"].items())))
        print("  raw partition writes: " + ", ".join("%s->%s" % (f, p) for f, p in i["writes"]))
        try: print("  certificate:", check.cert_fingerprint(a.zip), "(stock key)" if cfg["stock_cert_sha256"] in check.cert_fingerprint(a.zip) else "(NOT the stock key)")
        except Exception as e: print("  certificate: unreadable (%s)" % e)
        print("  features: patches %s; Magisk: %s" % ("off" if not cfg["features"]["patches"]["enabled"] else "on", cfg["features"]["magisk"]["warning"]))
        return 0 if k else 1
    if a.cmd == "roco-keys":
        from . import keys
        import getpass
        if a.backup:
            keys.ensure(print); pw = getpass.getpass("passphrase for the backup (empty = unencrypted): ") if a.encrypt else None
            if a.encrypt and not pw: raise SystemExit("an empty passphrase: leave out --encrypt for an unencrypted backup")
            out = keys.backup(a.backup, pw); ok, lines = keys.verify_backup(out, pw)
            for l in lines: print("  " + l)
            print("backup written and verified: %s" % out if ok else "backup written but NOT verified: %s" % out); return 0 if ok else 1
        if a.verify_backup:
            pw = getpass.getpass("passphrase: ") if a.verify_backup.endswith(".enc") else None; ok, lines = keys.verify_backup(a.verify_backup, pw)
            for l in lines: print("  " + l)
            print("the backup equals the vault" if ok else "the backup does NOT match the vault"); return 0 if ok else 1
        if a.restore:
            pw = getpass.getpass("passphrase: ") if a.restore.endswith(".enc") else None; v = keys.restore(a.restore, pw); print("restored into", v); return 0
        k = keys.ensure(print); print("vault:", keys.vault()); print("OTA certificate:", keys.fingerprint(k["ota_cert"])); print("last backup:", keys.backup_state() or "NONE - run: roco-keys --backup <folder on another disk>"); return 0
    if a.cmd == "roco-pull":
        from . import adb, bootstrap
        if not adb.have_adb(): raise SystemExit("adb not found (install android-tools)")
        host = adb.norm(a.host); ok, t = adb.connect(host); print("adb connect %s: %s" % (host, t))
        if not ok: raise SystemExit("connect failed")
        f = adb.facts(host)
        for lab, val, st in f["lines"]: print("  [%s] %s: %s" % (st, lab, val))
        if not f["ok"]: raise SystemExit("not a ROCO K706 with a root shell: nothing is read")
        for part in ("recovery", "vbmeta"): adb.pull(host, part, a.out)
        ok2, lines = bootstrap.stock_report(Path(a.out) / "recovery.img", Path(a.out) / "vbmeta.img")
        for l in lines: print("  " + l)
        print("\n%s (read-only on the unit)" % ("clean stock pair: usable as the bootstrap template" if ok2 else "NOT a clean stock pair: not usable as the template")); return 0 if ok2 else 2
    if a.cmd in ("roco-backup", "roco-push"):
        from . import adb, flash
        if not adb.have_adb(): raise SystemExit("adb not found (install android-tools)")
        host = adb.norm(a.host); ok, t = adb.connect(host); print("adb connect %s: %s" % (host, t))
        if not ok: raise SystemExit("connect failed")
        if a.cmd == "roco-backup":
            m = flash.backup(host, a.out, include_great=not a.no_great); print("backup done: %d partitions in %s (read-only on the unit)" % (len(m), a.out)); return 0
        if not (adb.facts(host)["ok"]): raise SystemExit("not a ROCO K706 with a root shell")
        print("This writes ONE file to the unit: %s" % flash.PKG_PATH)
        if input("type YES to push %s: " % a.zip).strip() != "YES": raise SystemExit("not confirmed: nothing was written")
        st = flash.push_package(host, a.zip, a.state, overwrite=a.overwrite); print("pushed, SHA-256 %s" % st["sha256"]); return 0
    if a.cmd == "roco-bootstrap":
        from . import bootstrap
        r = bootstrap.build(a.recovery, a.vbmeta, a.out)
        for l in r["lines"]: print("  " + l)
        ok, res = bootstrap.verify(r["recovery"], r["vbmeta"])
        for s, t in res: print("  [%s] %s" % (s.upper() if s == "FAIL" else s, t))
        print("\nBOOTSTRAP:", "valid (offline checks only; never flashed)" if ok else "NOT valid"); print("  ", r["recovery"], "\n  ", r["vbmeta"]); return 0 if ok else 1
    if a.cmd == "roco-debloat":
        from . import debloat
        if a.group:
            g = next((x for x in debloat.groups() if x["id"] == a.group), None)
            if not g: raise SystemExit("unknown group %r" % a.group)
            print("%s%s\n  %s\n" % (g["title"], "  [PROTECTED]" if g["protected"] else "", g["note"]))
            for it in g["items"]:
                i = debloat.item_info(it); print("  [%s] %-40s %6.1f MB  %s:%s" % (i["tier"], it["pkg"] or it["apk"], it["mb"], it["part"], it["path"]))
                if i["description"]: print("        UAD (%s): %s" % (i["list"], i["description"][:300]))
                if i["needed_by"]: print("        needed by: " + ", ".join(i["needed_by"][:6]))
            print("\ntier: R recommended, A advanced, E expert, U unsafe, - not rated by UAD"); return 0
        print("%-18s %-4s %-10s %8s %3s  %-14s note" % ("group", "dflt", "", "MB", "n", "UAD tiers"))
        for r in debloat.table(): g = next(x for x in debloat.groups() if x["id"] == r[0]); print("%-18s %-4s %-10s %8.1f %3d  %-14s %s" % (r[:5] + (debloat.badge_text(g),) + r[5:]))
        print("\nUAD tiers: R recommended, A advanced, E expert, U unsafe, ? not rated (Universal Android Debloater list, a reference)\nuse: roco-debloat --group <id> for the apps and their UAD descriptions\n     roco-build ... --debloat safe | none | id,id  (safe keeps the Expert/Unsafe items of its groups; protected groups are refused)"); return 0
    if a.cmd == "roco-build":
        from . import assemble, debloat
        rm, ids, mb = debloat.select(a.debloat)
        if ids: print("debloat groups: %s (~%.0f MB)" % (", ".join(ids), mb))
        if a.remove_list:
            for l in Path(a.remove_list).read_text().splitlines():
                l = l.split("#")[0].strip()
                if l: part, _, path = l.partition(":"); rm.setdefault(part, []).append(path)
        from . import extras
        from .. import apks as apkmod
        own = []
        for f in a.apk:
            d = apkmod._one(Path(f)); d["problem"] = extras.problem(d)
            if d["problem"]: raise SystemExit("%s: %s" % (f, d["problem"]))
            own.append(d)
        if a.magisk: print("Magisk: very experimental on the K706. Build and flash WITHOUT root first; add Magisk only when the plain ROM runs.")
        r = assemble.build(a.zip, Path(a.out) / "update.zip", Path(a.out) / "work", {p: list(v) for p, v in rm.items()}, keep_work=a.keep_work, scope=a.scope, magisk=a.magisk, apks=own or None)
        for l in r["lines"]: print("  " + l)
        print("\nbuilt %s (%d MiB, %.0fs)\n  SHA256 %s\n  re-signed vbmeta: %s" % (r["zip"], r["size"] >> 20, r["seconds"], r["sha256"], ", ".join(r["resigned"]) or "none"))
        print("Not flashed. Next: roco-verify --avb %s%s" % (r["zip"], "".join(" --own-apk " + d["path"] for d in own))); return 0
    if a.cmd == "roco-verify":
        ok, res = check.verify(a.zip, deep=not a.quick)
        for s, t in res: print("  [%s] %s" % (s.upper() if s == "FAIL" else s, t))
        if a.avb:
            exp = []
            for f in (getattr(a, "own_apk", None) or []):
                from .. import apks as apkmod
                d = apkmod._one(Path(f)); exp.append(("/system/app/%s/%s.apk" % (d["package"], d["package"]), d["size"], d["sha256"]))
            ok2, res2 = check.verify_avb(a.zip, Path(a.avb_work), expect_files=exp or None); ok = ok and ok2
            for s, t in res2: print("  [%s] %s" % (s.upper() if s == "FAIL" else s, t))
        print("\nRESULT:", "valid" if ok else "NOT valid"); return 0 if ok else 1
    if a.cmd == "roco-unpack":
        i = info(a.zip)
        if "error" in i or not is_k706(i, cfg): raise SystemExit("not a ROCO K706 block OTA: " + i.get("error", "platform/device does not match"))
        dest = Path(a.dest); dest.mkdir(parents=True, exist_ok=True)
        want = a.only.split(",") if a.only else i["ops"]["members"] + ["socko"]
        free = shutil.disk_usage(dest).free; need = sum(i["ops"]["sizes"].get(n, 80 << 20) for n in want)
        if free < need * 1.1: raise SystemExit("not enough free space in %s: need about %d MiB, have %d MiB" % (dest, need >> 20, free >> 20))
        for n in want:
            t = time.time(); r = bo.unpack(a.zip, n, dest / (n + ".img"), i["ops"]["sizes"].get(n))
            print("  %-8s %5d MiB  (%d blocks written, %d zero, %d erase)  %.0fs" % (n, r["bytes"] >> 20, r["new"], r["zero"], r["erase"], time.time() - t), flush=True)
        print("done:", dest); return 0
