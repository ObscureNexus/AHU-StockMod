# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Shared context: paths and configs. Nothing here writes anything."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

_here = Path(__file__).resolve()
FROZEN = _here.parent.parent.is_file()          # running from a single-file .pyz
if FROZEN:
    ARCHIVE = _here.parent.parent; BASE = ARCHIVE.parent       # BASE = folder containing the .pyz and update.zip
    def _prepare_cache(archive, cache):
        import zipfile
        stamp = f"{archive.stat().st_size}-{archive.stat().st_mtime_ns}"; sf = cache / ".stamp"
        if sf.is_file() and sf.read_text() == stamp: return
        print("Unpacking bundled helper files (one-time) ...", file=sys.stderr)
        try: cache.mkdir(parents=True, exist_ok=True); (cache / ".w").write_text("x"); (cache / ".w").unlink()
        except OSError as e: raise SystemExit(f"Cannot write to {cache.parent} ({e}). The folder containing ahu-stockmod.pyz must be writable (about 300 MB cache, plus stock and output). Copy the file into a writable folder.")
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                if not i.filename.startswith("assets/") or i.is_dir() or i.filename == "assets/sbvariants.xz": continue
                dst = cache / i.filename[len("assets/"):]
                if ".." in dst.relative_to(cache).parts: raise SystemExit("unsafe path in archive")
                dst.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, open(dst, "wb") as o: shutil.copyfileobj(src, o, 1 << 20)
                if "/bin/" in i.filename or i.filename.endswith(".sh"): dst.chmod(0o755)
        with zipfile.ZipFile(archive) as z:                  # status-bar patch variants: one solid LZMA blob -> the individual ZIPs
            if "assets/sbvariants.xz" in z.namelist():
                import lzma, json, struct
                raw = lzma.decompress(z.read("assets/sbvariants.xz")); hl, = struct.unpack_from("<I", raw, 0); hdr = json.loads(raw[4:4 + hl]); pos = 4 + hl
                for v in hdr:
                    dst = cache / v["path"]; dst.parent.mkdir(parents=True, exist_ok=True)
                    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
                        for n, size in v["entries"]: zo.writestr(n, raw[pos:pos + size]); pos += size
                del raw
        from . import delta                  # variant files that the bundle stores as base + delta
        for d in sorted(cache.rglob("*.delta")):
            base_rel, _, _ = delta.parse(d.read_bytes()); target = d.with_suffix("")
            try: target.write_bytes(delta.apply((cache / base_rel).read_bytes(), d.read_bytes()))
            except (OSError, ValueError) as e: raise SystemExit(f"Cannot rebuild {target.name} from its delta ({e}). Delete {cache} and start again.")
            d.unlink()
        sf.write_text(stamp)
    def _cache_root(archive):
        """Helper-file cache (~320 MB, read-only afterwards): $AHU_STOCKMOD_CACHE, else ~/.cache/ahu-stockmod/<archive id> - shared by every working folder.
        If that is not writable, the folder next to the .pyz is used (older behaviour). Only the two newest archive ids are kept."""
        import hashlib
        aid = hashlib.sha256(f"{archive.stat().st_size}-{archive.stat().st_mtime_ns}".encode()).hexdigest()[:12]
        base = Path(os.environ.get("AHU_STOCKMOD_CACHE") or os.environ.get("QCM6125_CACHE") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ahu-stockmod")
        try:
            base.mkdir(parents=True, exist_ok=True); (base / ".w").write_text("x"); (base / ".w").unlink()
        except OSError: return archive.parent / ".ahu-stockmod"
        try:
            others = sorted((d for d in base.iterdir() if d.is_dir() and d.name != aid), key=lambda d: d.stat().st_mtime, reverse=True)
            for d in others[1:]: shutil.rmtree(d, ignore_errors=True)
        except OSError: pass
        return base / aid
    R = _cache_root(ARCHIVE); _prepare_cache(ARCHIVE, R)
    B = R / "AHU-StockMod"; OUTBASE = BASE / "out"; STOCKBASE = BASE / "stock"; TMPBASE = BASE / ".ahu-stockmod-tmp"      # big temporary work stays in the working folder
else:
    B = _here.parent.parent; R = B if (B / "mod").is_dir() else B.parent       # source tree: the repository root holds mod/ itself; the working tree keeps it one level up (QCM6125/)
    BASE = Path.cwd(); OUTBASE = B / "out"; STOCKBASE = None; TMPBASE = B / ".tmp"
FWBASE = R / "_firmware"          # source mode: extracted firmware folders (frozen: stock/<id> next to the .pyz)
PARTS = ("system", "system_ext", "product")


def stock_dir_for(prof):
    """Folder with update/ and extracted-images/ of a firmware profile (the legacy folder for the reference firmware when frozen)."""
    if FROZEN: return STOCKBASE if prof.get("build_supported") and prof["brand"] == "XTRONS" else STOCKBASE / prof["id"]
    return FWBASE / prof["stock_dir"]
TOOLS = R / "qcm6125-hctgs-research/tools"


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf8"))


class Ctx:
    def __init__(self, stock=None, out=None, debloat=None, patches=None, profile=None, pipeline=None, unit=None):
        self.unit = unit or {}
        c = B / "config"
        self.pipe = _load(pipeline or c / "pipeline.json")
        self.deb = _load(debloat or c / "debloat.json")
        self.pat = _load(patches or c / "patches.json")
        for k, v in _load(c / "patches.json").items():       # profiles saved by an older version lack newer switches: take them from the defaults (off)
            self.pat.setdefault(k, v)
        self.prof = _load(profile or c / "profile.json")
        self.stock = (Path(stock).resolve() if stock else (STOCKBASE if FROZEN else FWBASE / self.pipe["stock_dir"]))
        self.E = self.stock / "extracted-images"
        self.U = self.stock / "update"
        self.out = Path(out).resolve() if out else OUTBASE / self.prof["name"]
        self.tmp = TMPBASE / self.out.name       # intermediate files (images, payload, unsigned zip); removed after a successful build
        self.work = self.tmp / "work"
        self.staging = self.tmp / "staging"
        self.avb = str(R / "host-tools/linux-x86/bin/avbtool")
        os.environ["PATH"] = str(R / "host-tools/linux-x86/bin") + ":" + os.environ["PATH"]
        self._identify()
        for protected in (R / "mod", R / "ota-mod"):
            if self.out == protected or protected in self.out.parents:
                raise SystemExit(f"Output folder {self.out} is inside {protected.name}/ - refused (the old pipeline stays untouched).")

    def p(self, key):
        if self.experimental and key in ("boot", "vbmeta"): return self.tmp / "magisk" / ("boot.img" if key == "boot" else "vbmeta.img")   # generated from this firmware
        return R / self.pipe[key]

    def _identify(self):
        """Which known firmware is the stock folder? Sets fw (the firmware the build is based on), src_fw (where system/system_ext/product come from), experimental, hybrid,
        aliases and SE (extracted images the three app partitions are read from); adapts pipeline values, app catalog and patches for non-reference firmware."""
        from . import firmware
        self.fw = self.src_fw = None; self.experimental = self.hybrid = False; self.aliases = {}; self.SE = self.E; self.plan = None; self.hybrid_missing = None
        meta = self.U / "META-INF/com/android/metadata"
        if not meta.is_file(): return
        kv = dict(l.split("=", 1) for l in meta.read_text(errors="replace").splitlines() if "=" in l)
        info = {"post_build": kv.get("post-build"), "pre_device": kv.get("pre-device"), "device_version": kv.get("post-device-version")}
        prof = firmware.match_profile(info)
        if kv.get("post-timestamp", "").isdigit(): self.pipe["payload_timestamp"] = int(kv["post-timestamp"])
        if not prof: return
        brand = self.unit.get("brand") or self.prof.get("unit_brand", "XTRONS")
        dv = self.unit.get("dv") or self.prof.get("unit_device_version") or firmware.default_version(brand)
        self.plan = firmware.plan(info, brand, dv); self.fw = self.src_fw = prof; self.aliases = prof.get("aliases", {})
        if self.plan["tier"] == "hybrid":
            ref = self.plan["ref"]; rstock = stock_dir_for(ref)
            if not (rstock / "update/META-INF/com/android/metadata").is_file() or not (rstock / "extracted-images/boot.img").is_file(): self.hybrid_missing = rstock; return
            self.hybrid = True; self.SE = self.E; self.stock = rstock.resolve(); self.E = self.stock / "extracted-images"; self.U = self.stock / "update"
            self.fw = ref; self.pipe["payload_timestamp"] = int(dict(l.split("=", 1) for l in (self.U / "META-INF/com/android/metadata").read_text().splitlines() if "=" in l)["post-timestamp"])
            prof = ref
        if not prof["build_supported"]:
            self.experimental = True
            self.pipe.update(expected_post_build=prof["post_build"], expected_boot_sha256=None)
            out = subprocess.run([self.avb, "info_image", "--image", str(self.E / "vbmeta_system.img")], capture_output=True, text=True).stdout if (self.E / "vbmeta_system.img").is_file() else ""
            m = re.search(r"Rollback Index:\s+(\d+)", out)
            if m: self.pipe["vbmeta_system_rollback_index"] = int(m.group(1))
        if (self.experimental or self.hybrid) and (self.SE / "system.img").is_file():
            from . import catalog
            self.deb = dict(self.deb, items=catalog.build(self, self.deb["items"]))
            self._gate_patches()

    _GATE = {}          # (image, mtime_ns, size, apk path) -> sha256 of that stock APK (the image does not change between key presses)

    def _gate_patches(self):
        """Patched APKs are only valid for the exact stock APK they were made from."""
        import hashlib, tempfile
        for k, spec in [(k, v["stock_apk"]) for k, v in self.pat.items() if isinstance(v, dict) and "stock_apk" in v]:
            img = self.SE / f"{spec['partition']}.img"; ok = False
            if img.is_file():
                st = img.stat(); key = (str(img), st.st_mtime_ns, st.st_size, spec["path"]); got = self._GATE.get(key)
                if got is None:
                    with tempfile.TemporaryDirectory(prefix="qcm_gate_") as t:
                        dst = Path(t) / "x.apk"; subprocess.run(["debugfs", "-R", f"dump {spec['path']} {dst}", str(img)], capture_output=True)
                        got = self._GATE[key] = hashlib.sha256(dst.read_bytes()).hexdigest() if dst.is_file() else ""
                ok = got == spec["sha256"]
                alt = self.pat[k].get("by_sha", {}).get(got)         # patched files for other firmware families, chosen by the stock APK they were made from
                if not ok and alt:
                    self.pat[k]["variants"] = {n: p for n, p in alt.items() if not n.startswith("_")}; ok = True
                    if self.pat[k].get("choice") not in self.pat[k]["variants"]: self.pat[k]["choice"] = next(iter(self.pat[k]["variants"]))
            if not ok: self.pat[k]["enabled"] = False; self.pat[k]["_na"] = "the stock APK of this firmware differs from the one the patch was made for"
