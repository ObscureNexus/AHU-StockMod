# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""ahu-stockmod: CLI and entry point. Without a command the guided TUI starts. See README.md."""
import argparse, json, sys, time
from pathlib import Path
from . import __version__
from .ctx import Ctx, PARTS

STAGES = ["images", "payload", "verify", "zip", "sign", "chain"]


def stage_run(c, name):
    from . import images, pack
    t = time.time(); print(f"[{name}] ...", flush=True)
    if name == "images": images.build_images(c)
    elif name == "payload": pack.check_sizes(c); r = pack.build_payload(c); print("   ", {k: v["mode"] for k, v in r["partitions"].items()})
    elif name == "verify":
        ok, rep = pack.verify_payload(c)
        if not ok: raise SystemExit("verify FAILED, see " + str(c.tmp / "verify.json"))
        print("    all checks passed,", len(rep["partitions"]), "partitions")
    elif name == "zip": u, sizes, _ = pack.build_zip(c); print("   ", sizes)
    elif name == "sign":
        n = pack.sign_zip(c, c.tmp / "ota.unsigned.zip", c.out / "update.zip"); print(f"    signed (pass {n})")
    elif name == "chain":
        ok, tail = pack.check_chain(c)
        print("   ", *tail, sep="\n    ")
        if not ok: raise SystemExit("AVB chain FAILED")
    print(f"[{name}] ok ({time.time()-t:.0f}s)")


OUTPUT_FILES = ("update.zip", "build.log", "verify.json")


def prepare_output(c):
    """Fresh output: only update.zip, build.log and verify.json ever live in the output folder."""
    import shutil
    c.out.mkdir(parents=True, exist_ok=True)
    for n in OUTPUT_FILES: (c.out / n).unlink(missing_ok=True)
    shutil.rmtree(c.tmp, ignore_errors=True)
    from . import images; images.cleanup_stage_link(c)


def finalize(c, keep_work=False):
    """After a successful build: keep verify.json, print the checksum, remove all intermediate files."""
    import shutil
    from . import pack
    z = c.out / "update.zip"
    if (c.tmp / "verify.json").is_file(): shutil.copy2(c.tmp / "verify.json", c.out / "verify.json")
    print(f"\nDone: {z}\nSHA256 {pack.sha256(z)}  ({z.stat().st_size} bytes)")
    if keep_work: print("Intermediate files kept in", c.tmp)
    else: shutil.rmtree(c.tmp, ignore_errors=True)
    from . import images; images.cleanup_stage_link(c)


class Tee:
    def __init__(self, *streams): self.s = streams
    def write(self, t):
        for x in self.s: x.write(t)
    def flush(self):
        for x in self.s: x.flush()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ahu-stockmod", description="AHU-StockMod: edit and repackage the stock firmware of Android head units (QCM6125 A/B OTA, ROCO K706 block OTA), offline. Writes to a unit only in the explicit, confirmed Install step of the K706 flow. Without a command: guided TUI.")
    ap.add_argument("--version", action="version", version="ahu-stockmod " + __version__)
    ap.add_argument("--stock", help="folder with update/ and extracted-images/ (default: config/pipeline.json or ./stock)")
    ap.add_argument("--out", help="output folder (default: out/<profile name>)")
    ap.add_argument("--profile"); ap.add_argument("--patches"); ap.add_argument("--debloat"); ap.add_argument("--pipeline")
    ap.add_argument("--unit", help="brand of your head unit (config/firmware.json); default: the profile's unit_brand, else XTRONS")
    ap.add_argument("--experimental", action="store_true", help="accept an experimental build for a firmware that is not fully supported")
    ap.add_argument("--unit-version", dest="unit_version", help="device version of your unit (Settings > About, e.g. V2 or V2.1); default: that of the brand's supported firmware")
    ap.add_argument("--override-device-version", dest="override", action="store_true", help="hybrid build: put a package of another brand/label with the same /data layout on your unit (experimental)")
    sp = ap.add_subparsers(dest="cmd")
    sp.add_parser("tui", help="guided text interface (default without a command); the selected update.zip decides the platform (QCM6125 or ROCO K706)")
    e = sp.add_parser("extract", help="unpack update.zip and extract all partitions"); e.add_argument("zip"); e.add_argument("dest", help="destination folder (gets update/ + extracted-images/)")
    an = sp.add_parser("analyze", help="read an update.zip (no extraction) and judge it for your unit brand"); an.add_argument("zip"); an.add_argument("--unit", dest="unit_a", help="brand of your head unit"); an.add_argument("--unit-version", dest="unit_version_a", help="device version of your unit")
    ig = sp.add_parser("ingest", help="create a firmware profile from an update.zip and its extracted folder (prints it; --write adds it to config/firmware.json)")
    ig.add_argument("zip"); ig.add_argument("--brand", required=True, help="manufacturer of the unit this firmware belongs to"); ig.add_argument("--stock-dir", dest="stock_dir", required=True, help="folder with extracted-images/ (see: extract)")
    ig.add_argument("--mcu", default="?", help="MCU family (cannot be read from the files)"); ig.add_argument("--customer-apps", dest="customer_apps"); ig.add_argument("--write", action="store_true")
    ra = sp.add_parser("roco-analyze", help="ROCO K706: read a block-OTA update.zip (no extraction) and print what it contains"); ra.add_argument("zip")
    rv = sp.add_parser("roco-verify", help="ROCO K706: offline checks of a block-OTA package (structure, transfer lists, brotli streams, whole-file signature); --quick skips the brotli pass"); rv.add_argument("zip"); rv.add_argument("--quick", action="store_true"); rv.add_argument("--own-apk", action="append", default=[], metavar="FILE", help="with --avb: check that this own APK is in the system image of the finished package (repeatable)"); rv.add_argument("--avb", action="store_true", help="also check verified boot: vbmeta chain keys, hashtree descriptors vs image footers, hash trees (unpacks ~4 GB)"); rv.add_argument("--avb-work", default="/tmp/k706-avb-work")
    ru = sp.add_parser("roco-unpack", help="ROCO K706: unpack the partitions of a block-OTA package to raw ext4 images"); ru.add_argument("zip"); ru.add_argument("dest"); ru.add_argument("--only", help="comma separated partition names")
    rkk = sp.add_parser("roco-keys", help="ROCO K706: create (first use) and show our key vault; --backup / --verify-backup / --restore"); rkk.add_argument("--backup", metavar="DIR", help="write a verified archive of the vault into DIR (must be outside the project and the working folder)"); rkk.add_argument("--encrypt", action="store_true", help="encrypt the backup with a passphrase (AES-256)"); rkk.add_argument("--verify-backup", metavar="FILE"); rkk.add_argument("--restore", metavar="FILE", help="restore into an EMPTY vault")
    rp = sp.add_parser("roco-pull", help="ROCO K706: read recovery + vbmeta from the unit over ADB (read-only) and say whether it is a clean stock pair"); rp.add_argument("host", help="ip or ip:port of the unit (default port 9876)"); rp.add_argument("out")
    rk = sp.add_parser("roco-backup", help="ROCO K706: back up the unit-specific partitions over ADB (read-only on the unit)"); rk.add_argument("host"); rk.add_argument("out"); rk.add_argument("--no-great", action="store_true", help="leave out /great (about 300 MB)")
    rh = sp.add_parser("roco-push", help="ROCO K706: push a verified update.zip to /data/QF/update.zip on the unit (writes that one file after you type YES)"); rh.add_argument("host"); rh.add_argument("zip"); rh.add_argument("state", help="where to store the push record (json)"); rh.add_argument("--overwrite", action="store_true")
    rb = sp.add_parser("roco-bootstrap", help="ROCO K706: build our recovery + root vbmeta from the STOCK pair (offline, never flashes)"); rb.add_argument("recovery"); rb.add_argument("vbmeta"); rb.add_argument("out")
    rr = sp.add_parser("roco-build", help="ROCO K706: build a modified update.zip (recovery-from-boot.p removed, optional --remove-list 'partition:/path' lines), signed with our key; offline"); rr.add_argument("zip"); rr.add_argument("out")
    rr.add_argument("--magisk", action="store_true", help="Magisk-patched boot image (very experimental on the K706: try without root first)"); rr.add_argument("--apk", action="append", default=[], metavar="FILE", help="own APK to preinstall in /system/app (repeatable; needs free space in the system image: remove apps with --debloat)")
    rr.add_argument("--remove-list"); rr.add_argument("--debloat", default="none", help="none | safe | comma separated group ids (see roco-debloat)"); rr.add_argument("--keep-work", action="store_true"); rr.add_argument("--scope", choices=("minimal", "safe", "full"), default="safe", help="what the package writes besides the system images: safe (default: socko + firmware, no bootloader/dtbo), minimal, full (stock script)")
    sp.add_parser("licenses", help="show the license status of everything the builder ships (informational)")
    rd = sp.add_parser("roco-debloat", help="ROCO K706: list the debloat groups (with UAD tiers); --group ID lists the apps of one group"); rd.add_argument("--group")
    sp.add_parser("sizes", help="check the built images against the dynamic partition group limit")
    sp.add_parser("plan", help="show removals, patches and protection warnings; builds nothing")
    sp.add_parser("check", help="check config, input files and system dependencies")
    for s in STAGES: sp.add_parser(s, help=f"run only the '{s}' step")
    b = sp.add_parser("build", help="all steps: " + " > ".join(STAGES) + ". Output: update.zip, build.log, verify.json"); b.add_argument("--from", dest="frm", choices=STAGES, default="images"); b.add_argument("--keep-work", action="store_true", help="keep intermediate files (images, payload) instead of deleting them")
    a = ap.parse_args(argv)
    if a.cmd in (None, "tui"):
        try: import curses  # noqa: F401
        except ImportError: raise SystemExit("Python module 'curses' is missing, so the TUI cannot start. Install a Python with curses support (the other commands still work), then retry.")
        from . import tui; return tui.run(a)
    if a.cmd == "extract":
        from . import deps; deps.ensure("python")
        from . import extract
        if not Path(a.zip).is_file(): raise SystemExit(f"update.zip not found: {a.zip}")
        dst = Path(a.dest).resolve()
        u = extract.unpack_zip(a.zip, dst); r = extract.extract_payload(u / "payload.bin", dst / "extracted-images")
        print(f"{len(r)} partitions -> {dst/'extracted-images'} (SHA-256 checked against the manifest)"); return 0
    if a.cmd == "analyze":
        from . import firmware
        info = firmware.zip_info(a.zip); tier, head, lines = firmware.judge(info, getattr(a, "unit_a", None) or a.unit or "XTRONS", getattr(a, "unit_version_a", None) or a.unit_version)
        print(f"{a.zip}\n  verdict for a {getattr(a, 'unit_a', None) or a.unit or 'XTRONS'} unit: [{firmware.TIERS[tier]}] {head}")
        for l in lines: print("   -", l)
        if "error" not in info:
            print(f"  build {info['post_build']}\n  device version {info['device_version']}, timestamp {info['timestamp']}, pre-device {info['pre_device']}, {info['ota_type']}")
            print("  partitions:", ", ".join(f"{k} {v/2**20:.0f} MiB" for k, v in info["partitions"].items()))
            if info["group"]: print(f"  dynamic group {info['group']['name']}: limit {info['group']['limit']/2**20:.0f} MiB, members {', '.join(info['group']['members'])}")
        return 0 if tier != "invalid" else 1
    if a.cmd == "licenses":
        from . import licenses
        for t, role in licenses.lines(100): print(t)
        print("\n" + licenses.summary()); return 0
    if a.cmd in ("roco-analyze", "roco-verify", "roco-unpack", "roco-keys", "roco-bootstrap", "roco-build", "roco-debloat", "roco-pull", "roco-backup", "roco-push"):
        from .roco import cli as rc; return rc.run(a)
    if a.cmd == "ingest":
        from . import deps, ingest; deps.ensure("python")
        prof, notes = ingest.make_profile(a.zip, a.brand, a.stock_dir, a.mcu, a.customer_apps)
        print(json.dumps(prof, indent=1, ensure_ascii=False))
        for n in notes: print("  note:", n, file=sys.stderr)
        if a.write: print("written to", ingest.write_profile(prof)); 
        else: print("(not written - add --write to put it into config/firmware.json)", file=sys.stderr)
        return 0
    c = Ctx(a.stock, a.out, a.debloat, a.patches, a.profile, a.pipeline, unit={"brand": a.unit, "dv": a.unit_version, "override": a.override})
    from . import images
    if a.cmd == "plan": images.plan(c); return 0
    if a.cmd == "sizes": from . import pack; pack.check_sizes(c); return 0
    if a.cmd == "check":
        from . import deps, pack
        bad = [d for d in deps.run_checks() if not d[0]]
        for ok, t, hint in bad: print(f"[!!] {t}  ->  {hint}")
        images.sources(c); pack.stock_payload(c)
        for p in (() if c.experimental else ("boot", "vbmeta")) + ("payload_key", "payload_pubkey", "vbmeta_system_key", "vbmeta_system_pubkey_bin", "ota_cert", "ota_pk8", "signapk"):
            if not c.p(p).is_file(): raise SystemExit(f"Missing: {c.p(p)}")
        for n in (*PARTS, *c.pipe["carried_images"]):
            if not (c.E / f"{n}.img").is_file(): raise SystemExit(f"Stock image missing: {c.E/(n+'.img')}")
        if bad: raise SystemExit(f"{len(bad)} system dependency check(s) failed.")
        print("Config, inputs and dependencies ok. Output:", c.out); return 0
    if a.cmd in ("build", "images", "payload") and c.plan:
        pl = c.plan; unit = a.unit or c.prof.get("unit_brand", "XTRONS")
        if not pl["ok"]: raise SystemExit(f"Build refused: {pl['head']}\n  " + "\n  ".join(pl["lines"]))
        if pl["tier"] != "supported" and not a.experimental:
            raise SystemExit(f"{c.src_fw['title']}: this is an experimental build for a {unit} unit ({pl['tier']}); it may not boot and the MCU/customer coupling is unverified.\nRepeat with --experimental (and --unit {unit}) if you accept that. The result is never flashed by this tool.")
        if pl["hybrid"]:
            if c.hybrid_missing: raise SystemExit(f"A hybrid build needs the stock firmware of your own unit ({pl['ref']['title']}) extracted at:\n  {c.hybrid_missing}\n(run: ahu-stockmod extract <its update.zip> <that folder>)")
            if not a.override: raise SystemExit("A hybrid build puts a package of another brand/label on your unit with the unit's own device version.\nIt needs --override-device-version (the /data layout is identical, so no data wipe is implied).")
            print(f"HYBRID build for a {unit} unit: system/system_ext/product from {c.src_fw['title']}; boot chain, vendor and hardware partitions from {c.fw['title']}; device version {c.fw['device_version']}")
        else: print(f"EXPERIMENTAL build for a {unit} unit: {c.fw['title']}")
    from . import deps; deps.ensure()
    c.out.mkdir(parents=True, exist_ok=True)
    if a.cmd == "build":
        if a.frm == "images": prepare_output(c)
        with open(c.out / "build.log", "a" if a.frm != "images" else "w", encoding="utf8") as lf:
            real = sys.stdout; sys.stdout = Tee(real, lf)
            print(f"ahu-stockmod {__version__}  profile={c.prof['name']}  {time.strftime('%Y-%m-%d %H:%M:%S')}")
            try:
                for s in STAGES[STAGES.index(a.frm):]: stage_run(c, s)
                finalize(c, a.keep_work)
            finally: sys.stdout = real
        return 0
    stage_run(c, a.cmd); return 0
