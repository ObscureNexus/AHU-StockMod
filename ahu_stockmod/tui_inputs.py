# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Step 1 of the TUI: unit, firmware and input checks."""
from .tui_base import *


def qcm_zips():
    """All update.zip candidates (A/B OTAs, QCM6125 platform) next to the tool, in a stable order."""
    import zipfile
    out = []
    for z in sorted(BASE.glob("*.zip")):
        if z.name.startswith("lf2-mod-ota"): continue
        try:
            with zipfile.ZipFile(z) as f:
                if "payload.bin" in f.namelist(): out.append(z)
        except (zipfile.BadZipFile, OSError): pass
    return out


class InputsMixin:
    def find_zips(self):
        """A/B (QCM6125) packages first, then ROCO K706 block OTAs next to the tool; in the source tree also the K706 stock package of UIS7862/. The package picks the platform."""
        from .tui_roco import find_k706
        out = qcm_zips(); tree = not (getattr(self, "stock", None) and (Path(self.stock) / "update/payload.bin").is_file())          # source tree: the UIS7862 package only when no QCM6125 stock is extracted
        self.k706_zips = find_k706(tree=tree)
        for z in self.k706_zips:
            if z.resolve() not in [o.resolve() for o in out]: out.append(z)
        return out
    def apply_fw(self):
        """Aliases of customer apps (protection, description, risk) for the firmware of the current Ctx."""
        from . import firmware
        self.prot = self.protect.load(self.c.aliases)
        ai = json.loads((B / "config/app_info.json").read_text(encoding="utf8")); self.info = ai["apps"]; self.meta = ai.get("meta", {})
        firmware.alias_info(self.c.aliases, self.info, self.meta)
    def stock_for(self, prof):
        """Stock folder of a firmware profile (the reference firmware keeps the legacy folder)."""
        if not prof: return self.stock
        if FROZEN: return STOCKBASE if prof.get("build_supported") and prof["brand"] == "XTRONS" else STOCKBASE / prof["id"]
        return FWBASE / prof["stock_dir"]
    def unit(self): return {"brand": self.unit_brand, "dv": self.unit_dv, "override": self.ovr_ack}
    def reload_ctx(self, stock):
        """New Ctx for another stock folder: app catalog, defaults, patches and protection follow the firmware."""
        prev = getattr(self, "stock", None); self.stock = Path(stock).resolve(); changed = prev is None or prev != self.stock
        self.c = Ctx(str(self.stock), None, self.args.debloat, self.args.patches, self.args.profile, self.args.pipeline, unit=self.unit())
        self.deb = self.c.deb["items"]; self.pat = self.c.pat; self.default = {i["id"] for i in self.deb if i["remove"]}
        self.sel = (self.default | set(self.c.prof["remove_extra"])) - set(self.c.prof["keep"]); self.ack = set()
        self.preinit = self.c.prof.get("preinit_device") or (self.c.fw or {}).get("preinit_device") or ""; self.apply_fw()
        if changed: self.sizes = {}          # app sizes belong to the stock images; a unit change on the same stock keeps them
        self.cur[1] = 0; self.top[1] = 0
    def follow_zip(self):
        """Selecting a package switches to the stock folder of its firmware (if that firmware is known)."""
        from . import firmware
        prof = firmware.match_profile(self.zinfo or {}); tgt = self.stock_for(prof) if prof else None
        if tgt and Path(tgt).resolve() != self.stock.resolve() and (Path(tgt) / "update").is_dir(): self.reload_ctx(tgt)
        elif tgt and Path(tgt).resolve() != self.stock.resolve(): self.stock = Path(tgt).resolve()
    def firmware_state(self):
        """-> (extracted?, known firmware?, post-build). Known = a profile of config/firmware.json; the reference firmware is additionally checked by boot hash."""
        from . import firmware
        meta = self.stock / "update/META-INF/com/android/metadata"; boot = self.stock / "extracted-images/boot.img"
        if not (self.stock / "update/payload.bin").is_file() or not meta.is_file() or not boot.is_file(): return False, False, "not extracted yet"
        pb = next((l.split("=", 1)[1] for l in meta.read_text().splitlines() if l.startswith("post-build=")), "?")
        prof = firmware.match_profile({"post_build": pb})
        if not prof: return True, False, pb
        if prof["build_supported"] and prof["brand"] == "XTRONS":
            pipe = json.loads((B / "config/pipeline.json").read_text(encoding="utf8"))
            h = hashlib.sha256(boot.read_bytes()).hexdigest() if boot.stat().st_size < 1 << 28 else ""
            return True, (pb == pipe["expected_post_build"] and h == pipe["expected_boot_sha256"]), pb
        return True, True, pb
    def rescan(self, full=True):
        """full: everything (start, [r], extraction). Light (unit or zip switch): only what depends on the choice - dependency checks, APK list and sizes are kept."""
        from . import deps, apks
        if full or not hasattr(self, "dep"): self.dep = deps.run_checks()
        self.zips = self.find_zips()
        self.zip_i = min(self.zip_i, max(0, len(self.zips) - 1)); self.zip = self.zips[self.zip_i] if self.zips else None
        self.plat = "roco" if self.zip and self.zip in self.k706_zips else "qcm"
        if self.plat == "roco":          # ROCO K706 package selected: the K706 screens take over, nothing of the QCM6125 extraction is needed
            self.roco_init(); self.analyze(); self.tools = self.check_tools(); self.recheck = False; self.step = min(self.step, 0); return
        self.refresh_zinfo()
        self.follow_zip(); self.fw = self.firmware_state()
        if full: self.sizes = {}
        if self.fw[0] and not self.sizes:
            try:
                from . import sizes as _sz
                self.sizes = _sz.app_sizes(self.deb, self.stock / "extracted-images")
            except Exception as e: self.flash("App sizes unavailable: %s" % e)
        apps = self.pat["user_apps"]["apps"]; prior = {k: a["on"] for k, a in apps.items() if a.get("external")}
        builtin = {k for k, a in apps.items() if not a.get("external")}
        try: self.apks = apks.scan(BASE, builtin)
        except Exception as e: self.apks = []; self.flash("APK scan failed: %s" % e)
        apks.merge_into_patches(self.pat, self.apks)
        for k, on in prior.items():
            if k in apps: apps[k]["on"] = on
        self.recheck = False
    def fw_profile(self):
        from . import firmware
        return firmware.match_profile({"post_build": self.fw[2]})
    def refresh_zinfo(self):
        from . import firmware
        self.zinfo = firmware.zip_info(self.zip) if self.zip else None
    def tier(self):
        """(tier, headline, lines) of the selected update.zip for the chosen unit brand."""
        from . import firmware
        return firmware.judge(self.zinfo, self.unit_brand, self.unit_dv) if self.zinfo else ("invalid", "no update.zip with payload.bin in this folder", [])
    def stock_tier(self):
        """Tier of the extracted stock folder for your unit (Ctx plan): supported | experimental | hybrid | blocked | analysis | invalid."""
        ex, fwok, pb = self.fw
        if not ex: return "invalid"
        if not fwok or not self.c.plan: return "analysis"
        return self.c.plan["tier"]
    def screen_inputs(self):
        P = self.P; h, w = self.dims()
        if self.recheck: self.rescan(full=self.recheck is True)
        if self.plat == "roco": return self.r_inputs()
        stt0 = self.stock_tier() if self.fw[0] and self.fw[1] else ""
        self.frame("[Enter] next  [m] unit  [v] version" + ("  [z] zip" if len(self.zips) > 1 else "") + "  [e] extract" + ("  [x] confirm experimental" if stt0 in ("experimental", "hybrid") else "") + ("  [o] confirm override" if stt0 == "hybrid" else "") + "  [r] rescan  [a] APKs  [c] clean up  [l] licenses" + "  [q] quit")
        ex, fwok, pb = self.fw; y = 0
        self.section(y, "YOUR UNIT"); y += 1
        self.kv(y, "Manufacturer", self.unit_brand, P["bold"] | curses.A_BOLD); self.put(y, 16 + len(self.unit_brand) + 3, "[m] change", P["dim"]); y += 1
        self.kv(y, "Device version", self.unit_dv or "?", P["bold"] | curses.A_BOLD); self.put(y, 16 + len(self.unit_dv or "?") + 3, "[v] change  (Settings > About: the suffix of the build number, e.g. NA-V2.1)", P["dim"]); y += 1
        self.kv(y, "", "Both decide which firmware counts as supported. The MCU is never touched.", P["dim"]); y += 2
        self.section(y, "FIRMWARE"); y += 1
        prof = self.fw_profile() if ex else None
        # Package: what the extracted stock image is (one identity line; the full fingerprint and the paths are under DETAILS)
        if ex and fwok and prof: dt = re.search(r"eng\.hct\.(\d{8})", pb); self.kv(y, "Package", prof["title"] if not dt else "%s · %s" % (prof["title"].split(" (")[0], dt.group(1)), P["bold"])
        elif ex: self.kv(y, "Package", "✗ unknown or modified firmware - Next is locked", P["err"])
        else: self.kv(y, "Package", "… not extracted yet - press [e]", P["warn"])
        y += 1
        # Compatibility: one verdict for the selected update.zip (or, without one, for the extracted image) and the selected unit
        if self.zip: tr, head, lines = self.tier()
        elif ex and fwok and self.c.plan: tr, head, lines = self.c.plan["tier"], self.c.plan["head"], self.c.plan["lines"]
        else: tr, head, lines = None, "", []
        if tr:
            ic, a = {"supported": ("✓ ", P["ok"]), "experimental": ("! ", P["warn"] | curses.A_BOLD), "hybrid": ("! ", P["warn"] | curses.A_BOLD), "blocked": ("✗ ", P["err"]), "analysis": ("· ", P["dim"]), "invalid": ("✗ ", P["err"])}[tr]
            txt = ("Supported build profile · selected unit: %s %s" % (self.unit_brand, self.unit_dv or "?")) if tr == "supported" else head
            y = self.kvw(y, "Compatibility", ic + txt, a)
            if tr != "supported" and ex and fwok and self.zip: lines = lines + ["a build uses the extracted package, not this update.zip"]
            wrapped = [x for l in lines for x in (textwrap.wrap("· " + l, max(24, w - 16), subsequent_indent="  ") or [""])]
            for l in wrapped[: max(0, h - 12 - y)]: self.put(y, 16, l, P["dim"]); y += 1
        if self.zip:
            n = len(self.zips); self.kv(y, "update.zip", "%.1f MB%s" % (self.zip.stat().st_size / 2**20, ("   %s  (%d of %d, [z] switch)" % (self.short(self.zip.name, 44), self.zip_i + 1, n)) if n > 1 else "")); y += 1
        elif not ex: self.kv(y, "update.zip", "✗ none with payload.bin in this folder", P["err"]); y += 1
        else: self.kv(y, "update.zip", "– not needed (already extracted)", P["dim"]); y += 1
        if ex and fwok and self.stock_tier() == "experimental":
            self.kv(y, "Build base", "%s (extracted)" % self.c.fw["title"], P["base"]); y += 1
            y = self.kvw(y, "Magisk", "preinit device %s - copied from the XTRONS unit, not verified for yours (change it in the Review step with [i])" % (self.preinit or "none"), P["warn"])
        if ex and fwok and self.stock_tier() in ("experimental", "hybrid"):
            y = self.kvw(y, "Experimental", ("[✓] " if self.exp_ack else "[ ] ") + "I understand: untested on a device, MCU/customer coupling unverified   [x] confirm", P["warn"] | curses.A_BOLD if not self.exp_ack else P["ok"])
        if ex and fwok and self.stock_tier() == "hybrid":
            ref = self.c.plan["ref"]; self.kv(y, "Hybrid", "your own firmware is the base: %s" % ref["title"], P["base"]); y += 1
            self.kv(y, "", ("✓ extracted at " + self.short(self.c.stock, 60)) if not self.c.hybrid_missing else "✗ not extracted: " + self.short(self.c.hybrid_missing, 60) + "  (select its update.zip with [z] and press [e])", P["ok"] if not self.c.hybrid_missing else P["err"]); y += 1
            self.kv(y, "Override", ("[✓] " if self.ovr_ack else "[ ] ") + "put this package on my unit with my device version %s (same /data layout)   [o] confirm" % self.unit_dv, P["warn"] | curses.A_BOLD if not self.ovr_ack else P["ok"]); y += 1
        y += 1
        tot = sum(d["size"] for d in self.apks); bad_apk = sum(1 for d in self.apks if d["problem"])
        self.section(y, "EXTRA APKS", "  optional"); y += 1
        self.kv(y, "Found", "%d APK%s · %.1f MB total%s" % (len(self.apks), "" if len(self.apks) == 1 else "s", tot / 2**20, ("  ·  %d with problems" % bad_apk) if bad_apk else ""), P["base"] if self.apks else P["dim"]); y += 1
        self.kv(y, "Where", "put APKs next to this file, then press [r]  ·  [a] %s list" % ("hide" if self.apk_open else "show"), P["dim"]); y += 1
        if self.apk_open and self.apks:
            room = max(1, h - 7 - y); shown = self.apks[:room]; szw = 9
            fw_ = min(max(len(d["file"]) for d in self.apks), max(20, w // 3)); pw = min(max(len(d["package"] or "?") for d in self.apks), max(16, w - 2 - fw_ - 2 - szw - 3)); cp = 2 + fw_ + 2; cs = w - szw
            self.put(y, 2, "FILE", P["dim"]); self.put(y, cp, "PACKAGE", P["dim"]); self.put(y, cs, "SIZE".rjust(szw), P["dim"]); y += 1
            for d in shown:
                self.put(y, 0, (OK if not d["problem"] else ERR), P["ok"] if not d["problem"] else P["err"])
                self.put(y, 2, d["file"][:fw_], P["base"]); self.put(y, cp, (d["package"] or "?")[:pw] + (("  - " + d["problem"]) if d["problem"] else ""), P["dim"] if not d["problem"] else P["err"])
                self.put(y, cs, ("%.1f MB" % (d["size"] / 2**20)).rjust(szw), P["base"]); y += 1
            if len(self.apks) > room: self.put(y, 2, "+%d more" % (len(self.apks) - room), P["dim"]); y += 1
        y += 1
        self.section(y, "SYSTEM CHECKS"); y += 1
        bad = [d for d in self.dep if not d[0]]
        if not bad: y = self.kvw(y, "Checks", "✓ %d of %d passed  ·  Linux x86_64, Python, e2fsprogs, Java, bundled tools, disk space" % (len(self.dep), len(self.dep)), P["ok"])
        for ok, t, hint in bad: self.kv(y, "✗ " + t[: 12], hint, P["err"]); y += 1
        y += 1
        if y <= h - 7:
            self.section(y, "DETAILS"); y += 1
            self.draw_fields(0, y, w, h - 2, ([("Fingerprint", pb, P["info"])] if ex else []) + [("Stock folder", str(self.stock), P["dim"]), ("Output", "%s/<profile>/" % OUTBASE, P["dim"]), ("Licenses", self.licenses_line(), P["dim"])], 16)
        self.put(h - 1, 0, " " * w); self.put(h - 1, 0, "●", P["focus"]); self.put(h - 1, 2, "Nothing is ever written to the device · offline build only", P["base"])
        stt = self.stock_tier(); need_ack = stt in ("experimental", "hybrid"); missing = self.c.hybrid_missing if stt == "hybrid" else None
        self.ok_inputs = ex and fwok and not bad and (stt == "supported" or (need_ack and self.exp_ack and (stt != "hybrid" or (self.ovr_ack and not missing))))
        if ex and fwok and not bad and stt in ("analysis", "blocked"): self.flash("This firmware cannot be built for your unit (%s)." % stt, P["warn"])
        elif ex and fwok and not bad and stt == "hybrid" and missing: self.flash("Hybrid build: extract the stock firmware of your own unit first (%s)." % self.short(missing, 60), P["warn"])
        elif ex and fwok and not bad and need_ack and not (self.exp_ack and (stt != "hybrid" or self.ovr_ack)): self.flash("Experimental: confirm with [x]%s to continue." % (" and [o]" if stt == "hybrid" else ""), P["warn"])
        self.flash("Ready - press Enter." if self.ok_inputs and not self.msg else self.msg, P["ok"] if self.ok_inputs and not self.msg else self.msg_attr, sticky=True if (self.ok_inputs and not self.msg) else None)
    def input_keys(self, k):
        if k == ord("c"): self.clean_dialog()
        elif k == ord("l"): self.licenses_view()
        elif k == ord("r"): self.recheck = True; self.flash("")
        elif k == ord("a"): self.apk_open = not self.apk_open
        elif k == ord("x"): self.exp_ack = not self.exp_ack
        elif k == ord("o"): self.ovr_ack = not self.ovr_ack; self.reload_ctx(self.stock); self.recheck = self.recheck or "light"
        elif k == ord("v"):
            from . import firmware
            vs = firmware.unit_versions(self.unit_brand)
            if vs: self.unit_dv = vs[(vs.index(self.unit_dv) + 1) % len(vs)] if self.unit_dv in vs else vs[0]; self.exp_ack = self.ovr_ack = False; self.reload_ctx(self.stock); self.recheck = self.recheck or "light"; self.flash("")
        elif k == ord("m"):
            from . import firmware
            bl = firmware.config()["brands"]; self.unit_brand = bl[(bl.index(self.unit_brand) + 1) % len(bl)] if self.unit_brand in bl else bl[0]; self.unit_dv = firmware.default_version(self.unit_brand); self.exp_ack = self.ovr_ack = False; self.reload_ctx(self.stock); self.recheck = self.recheck or "light"; self.flash("")
        elif k == ord("z") and len(self.zips) > 1: self.zip_i = (self.zip_i + 1) % len(self.zips); self.recheck = self.recheck or "light"; self.flash("")
        elif k == ord("s"):
            v = self.prompt("Stock folder (containing update/ and extracted-images/):", str(self.stock))
            if v:
                p = Path(v).expanduser()
                if p.is_dir(): self.stock = p.resolve(); self.recheck = True; self.flash("")
                else: self.flash("Folder does not exist.", self.P["err"])
        elif k == ord("e"):
            z = self.zip
            if not z:
                v = self.prompt("Path to update.zip:"); z = Path(v).expanduser() if v else None
            if not z or not Path(z).is_file(): self.flash("No update.zip.", self.P["err"]); return
            from . import firmware
            allowed, exp, why = firmware.build_allowed(self.zinfo or {}, self.unit_brand, self.unit_dv) if self.zip else (True, False, "")
            if not allowed: self.flash("Extraction is only offered for firmware you can build: %s." % why, self.P["warn"]); return
            dst = self.stock_for(firmware.match_profile(self.zinfo or {})) if self.zip else self.stock
            if (dst / "update").exists() and any((dst / "update").iterdir()):
                if not self.confirm("%s exists and will be replaced - continue?" % dst): return
                shutil.rmtree(dst / "update", ignore_errors=True); shutil.rmtree(dst / "extracted-images", ignore_errors=True)
            self.flash("Extracting - please wait (about a minute) ...", self.P["info"]); self.draw(); self.scr.refresh()
            try:
                from . import extract
                u = extract.unpack_zip(z, dst); r = extract.extract_payload(u / "payload.bin", dst / "extracted-images")
                self.reload_ctx(dst)
                self.flash(f"{len(r)} partitions extracted, SHA-256 checked against the manifest.", self.P["ok"])
            except (SystemExit, Exception) as e: self.flash("Extraction failed: %s" % (e if str(e) else type(e).__name__), self.P["err"])
            self.recheck = True
        elif k in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT, ord("n")):
            if self.ok_inputs: self.step = 1; self.flash("")
            else: self.flash("Inputs/dependencies incomplete.", self.P["err"])
