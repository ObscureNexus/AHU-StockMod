# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Modify the images (system/system_ext/product) from config/*.json. Output: <out>/work."""
import subprocess, shutil, os, re, hashlib, tempfile
from pathlib import Path
from .ctx import R, PARTS

LBL = "u:object_r:system_file:s0"


def selection(deb, prof):
    ids = {i["id"] for i in deb["items"]}
    sel = ({i["id"] for i in deb["items"] if i["remove"]} | set(prof["remove_extra"])) - set(prof["keep"])
    bad = sel - ids
    if bad: raise SystemExit(f"Unknown IDs in profile: {sorted(bad)}")
    return sel


def removals(deb, prof):
    """-> {partition: [path in the filesystem]}"""
    ids = {i["id"]: i for i in deb["items"]}
    sel = selection(deb, prof)
    bad = sel - set(ids)
    if bad: raise SystemExit(f"Unknown IDs in profile: {sorted(bad)}")
    out = {p: [] for p in PARTS}
    for i in sorted(sel):
        it = ids[i]; pre = "/system" if it["partition"] == "system" else ""
        out[it["partition"]].append(f"{pre}/{it['dir']}/{it['name']}")
    return out


def sources(c):
    """Active patches -> source files; checks existence."""
    PAT = c.pat; s = {}
    def need(k, rel):
        p = R / rel
        if not p.is_file(): raise SystemExit(f"Missing: {rel} ({k})")
        s[k] = p
    for k in ("launcher3qs", "overview_scale_overlay", "split_screen_overlay", "systemui_overlay", "recents_spacing_overlay", "navbar_overlay", "statusbar_extras"):
        if PAT.get(k, {}).get("enabled"): need(k, PAT[k]["variants"][PAT[k]["choice"]])
    for k in ("settings_dev_tile", "vulcan_launcher", "hct_werkzeuge"):
        if PAT[k]["enabled"]: need(k, PAT[k]["apk"])
    if PAT["user_apps"]["enabled"]:
        s["user_apps"] = []
        for f, a in PAT["user_apps"]["apps"].items():
            if not a["on"]: continue
            if a.get("external"):
                if not Path(a["path"]).is_file(): raise SystemExit(f"Missing: {a['path']} (user APK)")
                s["user_apps"].append(Path(a["path"]))
            else: need("ua:" + f, f"{PAT['user_apps']['dir']}/{f}"); s["user_apps"].append(s.pop("ua:" + f))
    if not PAT["magisk_boot"]["enabled"]: raise SystemExit("magisk_boot=false is unsupported/untested")
    from . import protect
    lnames = set(protect.load(c.aliases)["launcher_names"])
    if PAT["vulcan_launcher"]["enabled"] != any(p.rsplit("/", 1)[-1] in lnames for p in removals(c.deb, c.prof)["system_ext"]):
        print("WARNING: Vulcan and the stock launcher removal do not match (no default launcher possible?)")
    return s


def plan(c):
    r = removals(c.deb, c.prof); s = sources(c)
    from . import protect
    pr = protect.evaluate(c.deb["items"], selection(c.deb, c.prof), c.pat, protect.load(c.aliases), ack=c.prof.get("acknowledge_critical", []))
    for _, t in pr["blocked"]: print("BLOCKED (build refused):", t)
    for _, t in pr["acknowledged"]: print("CONFIRMED BY YOU:", t)
    for _, t in pr["warnings"]: print("WARNING:", t)
    for t in pr["covered"]: print("OK:", t)
    for p in PARTS:
        print(f"[{p}] remove: {len(r[p])}")
        for x in r[p]: print("   -", x)
    print("Patches:", {k: ([x.name for x in v] if isinstance(v, list) else v.name) for k, v in s.items()})


def run(*a, ok=(0,), **k):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, **k)
    if r.returncode not in ok: raise SystemExit(f"FAIL {a}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout + r.stderr

def ls(img, path):
    res = []
    for l in run("debugfs", "-R", f"ls -p {path}", img).splitlines():
        p = l.split("/")
        if len(p) > 6 and p[5] not in (".", ".."): res.append((p[5], p[2].startswith("04")))
    return res
def rmtree_cmds(img, path, cmds):
    for n, isdir in ls(img, path):
        if isdir: rmtree_cmds(img, f"{path}/{n}", cmds)
        else: cmds.append(f"rm {path}/{n}")
    cmds.append(f"rmdir {path}")
_WRITES = []   # (dst in image, host source) of every file written; checked after debugfs ran


def add_file(cmds, src, dst):
    _WRITES.append((dst, str(src)))
    cmds += [f"write {src} {dst}", f"sif {dst} uid 0", f"sif {dst} gid 0", f"sif {dst} mode 0100644", f"ea_set {dst} security.selinux {LBL}"]
def add_dir(cmds, dst):
    cmds += [f"mkdir {dst}", f"sif {dst} uid 0", f"sif {dst} gid 0", f"sif {dst} mode 040755", f"ea_set {dst} security.selinux {LBL}"]
def stage_link(c):
    return Path(tempfile.gettempdir()) / f"qcm6125-stage-{os.getuid()}-{c.out.name}"


def stage_root(c):
    """debugfs splits arguments at spaces, so every source path it gets must be free of them. If the staging folder
    lives in a path with spaces, hand debugfs a space-free symlink to it instead (no copy)."""
    real = c.staging; real.mkdir(parents=True, exist_ok=True)
    if " " not in str(real): return real
    link = stage_link(c)
    if " " in str(link): raise SystemExit(f"Cannot create a space-free staging path ({link}) - set TMPDIR to a folder without spaces.")
    if link.is_symlink() or link.exists(): link.unlink()
    link.symlink_to(real); return link


def cleanup_stage_link(c):
    l = stage_link(c)
    if l.is_symlink(): l.unlink()


def stage(c, src, name):
    root = stage_root(c); shutil.copy2(src, c.staging / name); return str(root / name)


def verify_image(img, writes, removed):
    """Read the finished filesystem back: every written file must exist with the right size, every removed path must be gone."""
    from pathlib import PurePosixPath
    bad, parents = [], {}
    for dst, src in writes:
        p = PurePosixPath(dst); parents.setdefault(str(p.parent), []).append((p.name, os.path.getsize(src)))
    for parent, files in parents.items():
        sizes = {}
        for l in run("debugfs", "-R", f"ls -l {parent}", img, ok=(0, 1, 2)).splitlines():
            t = l.split()
            if len(t) >= 9 and t[0].isdigit(): sizes[t[-1]] = int(t[5])
        for n, sz in files:
            if sizes.get(n) != sz: bad.append(f"{parent}/{n}: expected {sz} bytes, found {sizes.get(n)}")
    for p in removed:
        if "not found" not in run("debugfs", "-R", f"stat {p}", img, ok=(0, 1, 2)).lower(): bad.append(f"still present after removal: {p}")
    if bad:
        raise SystemExit("IMAGE CHECK FAILED - the filesystem does not contain what was planned:\n  - " + "\n  - ".join(bad[:15]) + (f"\n  ... and {len(bad)-15} more" if len(bad) > 15 else ""))
    return len(writes), len(removed)
def replace_file(cmds, src, dst, mode="0100600"):
    """Replace an existing file by new content keeping owner root and the system_file label."""
    _WRITES.append((dst, str(src)))
    cmds += [f"rm {dst}", f"write {src} {dst}", f"sif {dst} uid 0", f"sif {dst} gid 0", f"sif {dst} mode {mode}", f"ea_set {dst} security.selinux {LBL}"]
def edit_system_props(c, img, cmds, extra):
    """One rewrite of /system/build.prop: hybrid build keeps the unit's device version (otherwise the HCT updater would refuse later packages of the unit's own firmware); `extra` = properties to set (audio steps)."""
    text = run("debugfs", "-R", "cat /system/build.prop", img); notes = []
    if c.hybrid:
        text, n = re.subn(r"(?m)^ro\.build\.device\.version=.*$", "ro.build.device.version=" + c.fw["device_version"], text)
        if n != 1: raise SystemExit("ro.build.device.version not found exactly once in /system/build.prop")
        notes.append(f"hybrid: ro.build.device.version -> {c.fw['device_version']}")
    for k, v in extra.items():
        text, n = re.subn(r"(?m)^" + re.escape(k) + r"=.*$", lambda m: f"{k}={v}", text)
        if n > 1: raise SystemExit(f"{k} appears {n} times in /system/build.prop")
        if n == 0: text = text.rstrip("\n") + f"\n{k}={v}\n"
        notes.append(f"{k}={v}")
    f = c.staging / "build.prop.new"; c.staging.mkdir(parents=True, exist_ok=True); f.write_text(text, encoding="utf8"); replace_file(cmds, stage_root(c) / "build.prop.new", "/system/build.prop")
    for n in notes: print("  " + n)
def replace_apk(cmds, img, d, apk, src):
    cmds.append(f"rm {d}/{apk}")
    for n, isdir in ls(img, d + "/oat"):
        if isdir:
            for m, _ in ls(img, f"{d}/oat/{n}"): cmds.append(f"rm {d}/oat/{n}/{m}")
            cmds.append(f"rmdir {d}/oat/{n}")
        else: cmds.append(f"rm {d}/oat/{n}")
    cmds.append(f"rmdir {d}/oat")
    add_file(cmds, src, f"{d}/{apk}")

def statusbar_apk(c, img, patch_zip):
    """Stock SystemUI APK out of the image with the dex files of the patch ZIP replaced/added (all other entries byte-identical), signed with the platform key."""
    import zipfile, re
    root = stage_root(c); stock = root / "SystemUI-stock.apk"; unsigned = root / "SystemUI-unsigned.apk"; out = root / "HCTSystemUIMsm13.apk"
    run("debugfs", "-R", f"dump /priv-app/HCTSystemUIMsm13/HCTSystemUIMsm13.apk {stock}", img)
    if not stock.is_file(): raise SystemExit("Cannot read the stock SystemUI APK from the image.")
    with zipfile.ZipFile(patch_zip) as zp: new = {n: zp.read(n) for n in zp.namelist()}
    old = [n for n, d in new.items() if n.endswith(".dex") and d[4:7] < b"039"]
    if old: raise SystemExit(f"The status-bar patch contains dex files older than version 039 ({', '.join(old)}): ART fails with IncompatibleClassChangeError and SystemUI crashes in a loop (seen on a real unit). Regenerate the patch with the current mod/patch_statusbar.py.")
    with zipfile.ZipFile(stock) as zi, zipfile.ZipFile(unsigned, "w") as zo:
        for it in zi.infolist():
            if it.filename.startswith("META-INF/") and re.search(r"\.(SF|RSA|DSA|EC)$|MANIFEST\.MF$", it.filename): continue
            zo.writestr(it, new.pop(it.filename) if it.filename in new else zi.read(it.filename), compress_type=it.compress_type)
        for n, data in new.items(): zo.writestr(n, data, compress_type=zipfile.ZIP_DEFLATED)       # added entries (e.g. classes3.dex)
    keys = R / "host-tools/keys/platform"
    subprocess.run(["java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", str(c.p("signapk")), "-a", "4", "--min-sdk-version", "33",
                    str(keys / "platform.x509.pem"), str(keys / "platform.pk8"), str(unsigned), str(out)], check=True, stderr=subprocess.DEVNULL)
    stock.unlink(); unsigned.unlink(); return str(out)


def generated_apk(c, img, key, S):
    """Patched APK made at build time from the stock APK in the image (byte patch of one dex file, offsets asserted), signed with the key the stock app is signed with.
    Nothing modified of the manufacturer's code is shipped with the tool."""
    import hashlib, sys
    PAT = c.pat[key]; spec = PAT["stock_apk"]; root = stage_root(c)
    stock = root / (key + "-stock.apk"); out = root / (key + "-patched.apk"); signed = root / (key + ".apk")
    run("debugfs", "-R", f"dump {spec['path']} {stock}", img)
    if not stock.is_file(): raise SystemExit(f"Cannot read the stock APK {spec['path']} from the image.")
    got = hashlib.sha256(stock.read_bytes()).hexdigest()
    if got != spec["sha256"]: raise SystemExit(f"{key}: the stock APK in the image ({got[:12]}...) is not the one the patch was made for ({spec['sha256'][:12]}...).")
    args = PAT.get("variant_args", {}).get(PAT.get("choice"), [])
    subprocess.run([sys.executable, "-I", str(S[key]), str(stock), str(out), *args], check=True, stdout=subprocess.DEVNULL)
    kdir = R / "host-tools/keys/platform"; kname = PAT["generate"]["sign"]
    subprocess.run(["java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", str(c.p("signapk")), "-a", "4", "--min-sdk-version", "33",
                    str(kdir / f"{kname}.x509.pem"), str(kdir / f"{kname}.pk8"), str(out), str(signed)], check=True, stderr=subprocess.DEVNULL)
    stock.unlink(); out.unlink(); return str(signed)


def build_fs(c, name, S):
    W = c.work; E = c.E; AVB = c.avb; PAT = c.pat
    W.mkdir(parents=True, exist_ok=True)
    img = W / f"{name}.img"; shutil.copyfile(c.SE / f"{name}.img", img)
    run(AVB, "erase_footer", "--image", img); orig = img.stat().st_size
    with open(img, "r+b") as f: f.truncate(orig + PAT["extra_space_mb"][name] * 2**20)
    run("e2fsck", "-fy", img, ok=(0, 1)); run("resize2fs", img)
    run("e2fsck", "-fy", "-E", "unshare_blocks", img, ok=(0, 1))
    cmds = []; _WRITES.clear(); removed = []
    for p in removals(c.deb, c.prof)[name]:
        if not ls(img, p): print("  (not present)", p); continue
        rmtree_cmds(img, p, cmds); removed.append(p)
    xbin = name == "system" and PAT.get("root_su_visible", {}).get("enabled")
    if xbin: cmds.append("sif /system/xbin mode 040755")        # apps must be able to enter /system/xbin to find Magisk's su
    if name == "system" and c.hybrid: edit_system_props(c, img, cmds, {})
    if name == "system_ext":
        if "launcher3qs" in S: replace_apk(cmds, img, "/priv-app/Launcher3QuickStep", "Launcher3QuickStep.apk", generated_apk(c, img, "launcher3qs", S))
        if "statusbar_extras" in S: replace_apk(cmds, img, "/priv-app/HCTSystemUIMsm13", "HCTSystemUIMsm13.apk", statusbar_apk(c, img, S["statusbar_extras"]))
        if "settings_dev_tile" in S: replace_apk(cmds, img, "/priv-app/HCTSettingsMsm13", "HCTSettingsMsm13.apk", generated_apk(c, img, "settings_dev_tile", S))
        if "hct_werkzeuge" in S:
            add_dir(cmds, "/priv-app/HctWerkzeuge"); add_file(cmds, stage(c, S["hct_werkzeuge"], "HctWerkzeuge.apk"), "/priv-app/HctWerkzeuge/HctWerkzeuge.apk")
        if "user_apps" in S:
            add_dir(cmds, "/user-apps")
            safe = lambda n: re.sub(r"[^A-Za-z0-9._-]", "_", n)       # debugfs cannot handle spaces
            rows = ["# File\tName\tPackage\tDescription\tPreselected\tSHA-256"]
            for f in sorted(S["user_apps"]):
                add_file(cmds, stage(c, f, safe(f.name)), "/user-apps/" + safe(f.name))
                a = PAT["user_apps"]["apps"][f.name]
                rows.append("\t".join([safe(f.name), a["name"], a["package"], a.get("description", "Added by the user (APK next to the builder)."), "1", hashlib.sha256(f.read_bytes()).hexdigest()]))
            (c.staging / "catalog.tsv").write_text("\n".join(rows) + "\n", encoding="utf8"); add_file(cmds, str(stage_root(c) / "catalog.tsv"), "/user-apps/catalog.tsv")
    if name == "product":
        if "vulcan_launcher" in S:
            add_dir(cmds, "/app/Vulcan"); add_file(cmds, stage(c, S["vulcan_launcher"], "Vulcan.apk"), "/app/Vulcan/Vulcan.apk")
        if "overview_scale_overlay" in S: add_file(cmds, stage(c, S["overview_scale_overlay"], "L3OverviewScale.apk"), "/overlay/L3OverviewScale.apk")
        if "split_screen_overlay" in S: add_file(cmds, stage(c, S["split_screen_overlay"], "HctSplitScreen.apk"), "/overlay/HctSplitScreen.apk")
        if "systemui_overlay" in S: add_file(cmds, stage(c, S["systemui_overlay"], "HctSystemUI.apk"), "/overlay/HctSystemUI.apk")
        if "recents_spacing_overlay" in S: add_file(cmds, stage(c, S["recents_spacing_overlay"], "HctRecents.apk"), "/overlay/HctRecents.apk")
        if "navbar_overlay" in S: add_file(cmds, stage(c, S["navbar_overlay"], "HctNavBar.apk"), "/overlay/HctNavBar.apk")
    (W / f"{name}.cmds").write_text("\n".join(cmds) + "\n")
    out = run("debugfs", "-w", "-f", W / f"{name}.cmds", img)
    errs = [l for l in out.splitlines() if l.strip() and not l.startswith(("debugfs:", "debugfs 1.", "Allocated inode"))]   # everything except the echoed commands
    if errs: print("debugfs messages (%d):" % len(errs), errs[:10])
    if xbin:
        st = run("debugfs", "-R", "stat /system/xbin", img, ok=(0, 1, 2))
        if not re.search(r"Mode:\s+0755\b", st): raise SystemExit("IMAGE CHECK FAILED - /system/xbin is not 0755:\n" + st[:300])
        print("  system: /system/xbin set to 0755 (root visible to apps)")
    nw, nr = verify_image(img, _WRITES, removed); print(f"  {name}: image check ok ({nw} files written, {nr} paths removed)")
    run("e2fsck", "-fy", "-f", "-D", img, ok=(0, 1)); run("e2fsck", "-fn", img)
    run("resize2fs", "-M", img); run("e2fsck", "-fn", img)
    info = run("dumpe2fs", "-h", img)
    bc = int(re.search(r"Block count:\s+(\d+)", info).group(1)); bs = int(re.search(r"Block size:\s+(\d+)", info).group(1))
    with open(img, "r+b") as f: f.truncate(bc * bs)
    print(name, "orig", orig, "fs", bc * bs, "cmds", len(cmds)); return img, bc * bs

def stock_props(c, name):
    props = re.findall(r"Prop: (\S+) -> '([^']*)'", run(c.avb, "info_image", "--image", c.SE / f"{name}.img"))
    seen = []; [seen.append(p) for p in props if p not in seen]; return seen
def footer(c, name, img, fssize):
    AVB = c.avb
    part_size = (int(fssize * 1.025) + 4095) // 4096 * 4096
    args = [AVB, "add_hashtree_footer", "--image", img, "--partition_size", part_size, "--partition_name", name,
            "--hash_algorithm", "sha256", "--fec_num_roots", 2, "--salt", os.urandom(32).hex()]
    for k, v in stock_props(c, name): args += ["--prop", f"{k}:{v}"]
    run(*args); print(name, "final", img.stat().st_size)



def check_protection(c):
    from . import protect
    r = protect.evaluate(c.deb["items"], selection(c.deb, c.prof), c.pat, protect.load(c.aliases), ack=c.prof.get("acknowledge_critical", []))
    if r["blocked"]:
        raise SystemExit("BUILD BLOCKED - critical apps would be removed:\n  - " + "\n  - ".join(t for _, t in r["blocked"]) +
                         "\nKeep these apps, enable the replacement launcher, or confirm that you accept their removal "
                         "(TUI: review step, key [c]; CLI: add the app name to \"acknowledge_critical\" in the profile). Rules: config/protect.json")
    for _, t in r["acknowledged"]: print("NOTE (confirmed by you):", t)
    return r


def build_images(c):
    check_protection(c)
    S = sources(c); c.work.mkdir(parents=True, exist_ok=True)
    for n in PARTS:
        img, sz = build_fs(c, n, S); footer(c, n, img, sz)
    run(c.avb, "make_vbmeta_image", "--output", c.work / "vbmeta_system.img", "--key", c.p("vbmeta_system_key"), "--algorithm", "SHA256_RSA2048",
        "--rollback_index", c.pipe["vbmeta_system_rollback_index"], "--padding_size", 4096,
        *sum((["--include_descriptors_from_image", c.work / f"{n}.img"] for n in PARTS), []))
    if c.experimental:
        from . import magisk
        magisk.build_boot_and_vbmeta(c, c.prof.get("preinit_device") or (c.fw or {}).get("preinit_device"))
    from . import pack
    pack.check_sizes(c)
