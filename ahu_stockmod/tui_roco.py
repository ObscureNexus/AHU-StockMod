# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""ROCO K706 screens of the ONE guided interface (App in tui.py): when the selected package is a K706 block OTA the same step bar shows Inputs > Debloat > Patches > Review & Build > Bootstrap > ADB.
Offline except the unit survey and the partition read in the Bootstrap step, which are READ-ONLY (connect, read properties, read partitions with dd)."""
import contextlib, curses, json, shutil, threading, time, traceback, zipfile
from pathlib import Path
from .tui_base import *
from .roco import adb, addons, assemble, bootstrap, check, cli as rcli, debloat, extras, flash, keys

NAMES = ["Inputs", "Debloat", "Patches", "Review & Build", "Bootstrap", "Install"]


def find_k706(tree=False):
    """ROCO K706 block-OTA packages next to the tool (any *.zip in the working folder), plus $K706_STOCK and, in the source tree, UIS7862/firmware/original/update.zip."""
    e = os.environ.get("K706_STOCK"); out = []
    cands = ([Path(e)] if e else []) + sorted(BASE.glob("*.zip")) + ([] if FROZEN or not tree else [R.parent / "UIS7862/firmware/original/update.zip"])
    for p in cands:
        if p in out or not p.is_file() or p.name.startswith("lf2-mod-ota"): continue
        try:
            with zipfile.ZipFile(p) as z:
                if "dynamic_partitions_op_list" not in z.namelist(): continue          # cheap pre-check before reading the metadata
        except (zipfile.BadZipFile, OSError): continue
        i = rcli.info(p)
        if rcli.is_k706(i): out.append(p)
    return out


def default_zip():
    z = find_k706(tree=True); return z[0] if z else None


def default_pair():
    for d in (R.parent / "UIS7862/_DUMP/_stock", BASE / "k706-stock"):
        if (d / "recovery.img").is_file() and (d / "vbmeta.img").is_file(): return d
    return None


class RocoMixin:
    """State lives in r* attributes so it never collides with the QCM6125 screens."""
    def roco_init(self):
        if getattr(self, "_roco_ready", False): return
        self._roco_ready = True; self.rrun = None; self.rinfo = None; self.rcur = 0; self.rtop = 0; self.rcfg = rcli.config()
        self.inst_checks = None; self.inst_great = True; self.rscope = "safe"; self.rout = OUTBASE / "k706"; self.rpair = default_pair(); self.pair_rep = None; self.host = ""; self.serial = None; self.facts = None; self.pulled = None
        self.ritems = debloat.items(); self.rrm = {i["id"] for i in self.ritems if i["default"]}; self.rfilter_s = 0; self.rfilter_r = 0; self.tools = self.check_tools(); self.rk706 = False
        self.rmagisk = False; self.rapks = []; self.rapk_on = set(); self._rapk_seen = set(); self.rscan_apks()

    # ---- state ----
    SYS_BASE_FREE_MB = 14                  # free space of the stock system image after the core edit (measured: 7.9 MiB + 6.6 MiB of recovery-from-boot.p)

    def rscan_apks(self):
        """APKs next to the tool, with the K706 checks. New valid ones are switched on; choices of earlier scans stay."""
        try: self.rapks = extras.scan()
        except Exception: self.rapks = []
        good = {d["path"] for d in self.rapks if not d["problem"]}; new = good - self._rapk_seen
        self.rapk_on = (self.rapk_on & good) | new; self._rapk_seen |= new

    def rsel_apks(self): return [d for d in self.rapks if d["path"] in self.rapk_on and not d["problem"]]

    def rapk_space(self):
        """-> (needed MiB, available MiB estimate) for the selected own APKs in the system image."""
        per = sum(i["mb"] for i in self.ritems if i["id"] in self.rrm and i["part"] == "system")
        return sum(extras.footprint(d) for d in self.rsel_apks()) / 2**20, self.SYS_BASE_FREE_MB + per

    def check_tools(self):
        miss = [t for t in ("brotli", "openssl", "debugfs", "e2fsck", "dumpe2fs", "java") if not shutil.which(t)]
        return miss

    def analyze(self):
        self.rinfo = rcli.info(self.zip) if self.zip else None
        self.rk706 = bool(self.rinfo) and rcli.is_k706(self.rinfo, self.rcfg)
        self.pair_rep = None
        if self.rpair:
            try: self.pair_rep = bootstrap.stock_report(self.rpair / "recovery.img", self.rpair / "vbmeta.img")
            except (SystemExit, Exception) as e: self.pair_rep = (False, [str(e)[:100]])

    def start_job(self, title, fn, stages=None, logname="job.log"):
        """Run fn in a thread with its output in the log pane. With `stages` (ordered names) fn receives a callback stage(name) and the screen shows the QCM6125-style stage list."""
        self.rout.mkdir(parents=True, exist_ok=True)
        self.rrun = {"title": title, "log": Log(self.rout / logname), "done": False, "err": None, "t": time.time(), "result": [], "stages": ({n: "waiting" for n in stages} if stages else None)}
        def stage(name):
            st = self.rrun["stages"]
            for n, v in st.items():
                if v == "running": st[n] = "ok"
            st[name] = "running"
        def worker():
            r = self.rrun
            with contextlib.redirect_stdout(r["log"]):
                try: r["result"] = (fn(stage) if stages else fn()) or []
                except SystemExit as e: r["err"] = str(e) or "aborted"
                except Exception: r["err"] = traceback.format_exc(limit=3)
            if r["stages"]:
                for n, v in r["stages"].items():
                    if v == "running": r["stages"][n] = "FAILED" if r["err"] else "ok"
            r["done"] = True
        threading.Thread(target=worker, daemon=True).start()

    # ---- drawing ----
    def roco_draw(self):
        [self.r_inputs, self.r_debloat, self.r_patches, self.r_build, self.r_bootstrap, self.r_install][self.step]()

    def job_screen(self, hint):
        P = self.P; r = self.rrun; h, w = self.dims()
        if r.get("stages"): return self.build_running(hint)
        self.frame("Running - please wait" if not r["done"] else hint)
        self.band(0, "%s   ·   %d s" % (r["title"], time.time() - r["t"]), P["gD"]); y = 2
        for l in r["log"].tail(max(0, h - 8)): self.put(y, 0, l, P["dim"]); y += 1
        if r["done"]:
            if r["err"]: self.band(h - 3, "FAILED: " + r["err"].splitlines()[-1][: w - 12], P["bcrit"])
            else:
                self.band(h - 3, "DONE", P["gA"] | curses.A_BOLD)
                for i, l in enumerate(r["result"][:2]): self.put(h - 2 + i, 0, l[: w], P["ok"] if i == 0 else P["dim"])
        return True

    STAGE_NAMES = ["images", "pack", "sign", "verify", "chain"]
    STAGE_TXT = {"images": "unpack, remove, zero, re-foot, vbmeta", "pack": "new.dat.br + transfer lists", "sign": "package signature (our OTA key)", "magisk": "Magisk boot image + checks (our AVB key)", "verify": "structure, brotli streams, signature", "chain": "verified boot: vbmeta keys, hash trees"}

    def build_running(self, hint):
        """Same screen as the QCM6125 build progress: stage list, log, result block."""
        P = self.P; r = self.rrun; h, w = self.dims()
        self.frame("Build running - please wait (Ctrl+C quits the program and leaves the build incomplete)" if not r["done"] else "[p] back to the review  [q] quit")
        self.band(0, "BUILD %s   ·   %d s" % (self.rout.name, time.time() - r["t"]), P["gD"])
        for i, st_name in enumerate(r["stages"]):
            st = r["stages"][st_name]; icon, a = {"ok": (OK, P["ok"]), "running": (RUN, P["info"]), "FAILED": (ERR, P["err"]), "waiting": ("·", P["dim"])}[st]
            self.put(1 + i, 0, icon, a); self.put(1 + i, 2, st_name.ljust(9), a if st != "waiting" else P["dim"]); self.put(1 + i, 12, st.ljust(8), a); self.put(1 + i, 22, self.STAGE_TXT.get(st_name, ""), P["dim"])
        y = 1 + len(r["stages"]) + 1; self.band(y, "LOG", P["gD"]); y += 1
        for l in r["log"].tail(max(0, h - 4 - y)): self.put(y, 0, l[: w], P["dim"]); y += 1
        if r["done"]:
            if r["err"]:
                self.band(h - 3, "FAILED: " + r["err"].splitlines()[-1][: w - 14], P["bcrit"]); self.put(h - 2, 0, "Log: " + str(self.rout / "build.log"), P["dim"])
            else:
                self.band(h - 3, r["result"][0] if r["result"] else "DONE", P["gA"] | curses.A_BOLD)
                for j, l in enumerate(r["result"][1:3]): self.put(h - 2 + j, 0, l[: w], P["ok"] if j == 0 else P["dim"])
        return True

    def r_inputs(self):
        """Start page of a K706 session: the same layout as the QCM6125 start page (YOUR UNIT, FIRMWARE, EXTRA APKS, SYSTEM CHECKS, DETAILS)."""
        if self.rrun: return self.job_screen("[p] back")
        P = self.P; h, w = self.dims()
        self.frame("[Enter] next" + ("  [z] zip" if len(self.zips) > 1 else "") + "  [r] rescan  [v] verify  [k] keys  [c] clean up  [l] licenses  [q] quit")
        i = self.rinfo; ok_pkg = bool(i) and "error" not in i and self.rk706; m = i["meta"] if ok_pkg else {}; y = 0
        self.section(y, "YOUR UNIT"); y += 1
        self.kv(y, "Manufacturer", "ROCO / QF001", P["bold"] | curses.A_BOLD); self.put(y, 16 + 12 + 3, "UNISOC UIS7862S, the only platform of this package type", P["dim"]); y += 1
        self.kv(y, "Device version", "K706 · Android 10", P["bold"] | curses.A_BOLD); self.put(y, 16 + 17 + 3, "taken from the package (ro.qf.platform 7862)", P["dim"]); y += 1
        self.kv(y, "", "Both decide which firmware counts as supported. The MCU is never touched.", P["dim"]); y += 2
        self.section(y, "FIRMWARE"); y += 1
        if ok_pkg: self.kv(y, "Package", "%s · SDK %s · patch %s" % (self.rcfg["title"].split(" (")[0], m.get("post-sdk-level"), m.get("post-security-patch-level")), P["bold"])
        else: self.kv(y, "Package", "✗ not a ROCO K706 package - Next is locked", P["err"])
        y += 1
        if ok_pkg:
            try: fp = check.cert_fingerprint(self.zip); st = self.rcfg["stock_cert_sha256"] in fp
            except Exception: st = False
            y = self.kvw(y, "Compatibility", "✓ Supported build profile · selected unit: ROCO K706" + ("" if st else "  (signed with a key that is not the manufacturer's)"), P["ok"] if st else P["warn"])
        elif i and "error" in i: y = self.kvw(y, "Compatibility", "✗ " + i["error"], P["err"])
        if self.zip: n = len(self.zips); self.kv(y, "update.zip", "%.1f MB%s" % (self.zip.stat().st_size / 2**20, ("   %s  (%d of %d, [z] switch)" % (self.short(self.zip.name, 44), self.zip_i + 1, n)) if n > 1 else "")); y += 1
        y = self.kvw(y, "Magisk", "optional, step 3 - very experimental here: build and flash WITHOUT root first, add Magisk only when the plain ROM runs", P["warn"])
        y = self.kvw(y, "Patches", "off for this platform (they are made for Android 13 / QCM6125 APKs)", P["dim"])
        y += 1
        self.section(y, "EXTRA APKS", "  optional"); y += 1
        bad = [d for d in self.rapks if d["problem"]]; tot = sum(d["size"] for d in self.rapks if not d["problem"]) / 2**20
        self.kv(y, "Found", "%d APK(s) usable · %.1f MB%s" % (len(self.rapks) - len(bad), tot, ("   ·   %d not usable on the K706 (step 3 shows why)" % len(bad)) if bad else "") + ("   ·   known: " + ", ".join(sorted({addons.known_apk(d)[0]["name"] for d in self.rapks if not d["problem"] and addons.known_apk(d)[0]})) if any(addons.known_apk(d)[0] for d in self.rapks if not d["problem"]) else ""), P["base"] if self.rapks else P["dim"]); y += 1
        self.kv(y, "Where", "put APKs next to this file, then press [r]  ·  preinstalled in /system/app, switch them on or off in step 3", P["dim"]); y += 2
        self.section(y, "SYSTEM CHECKS"); y += 1
        kp = keys.paths(); have = kp["ota_pem"].is_file() and kp["avb_pem"].is_file()
        if not self.tools: y = self.kvw(y, "Checks", "✓ brotli, openssl, e2fsprogs, Java and the bundled tools are present", P["ok"])
        else: self.kv(y, "✗ tools", "missing: " + ", ".join(self.tools), P["err"]); y += 1
        self.kv(y, "Key vault", ("✓ " if have else "· ") + str(self.short(keys.vault(), w - 24)) + ("" if have else "  (created at the first build, [k] now)"), P["ok"] if have else P["dim"]); y += 1
        bk = keys.backup_state() if have else None
        self.kv(y, "Key backup", ("✓ last backup " + bk) if bk else ("NOT backed up - a flashed unit trusts only these keys: roco-keys --backup <folder on another disk>" if have else "-"), P["ok"] if bk else (P["warn"] if have else P["dim"])); y += 2
        if y <= h - 6:
            self.section(y, "DETAILS"); y += 1
            self.draw_fields(0, y, w, h - 2, ([("Fingerprint", m.get("post-build", "?"), P["info"])] if ok_pkg else []) + [("Stock package", str(self.zip or "-"), P["dim"]), ("Output", "%s/" % self.rout, P["dim"]), ("Licenses", self.licenses_line(), P["dim"])], 16)
        self.put(h - 1, 0, " " * w); self.put(h - 1, 0, "●", P["focus"]); self.put(h - 1, 2, "Building and reading the unit over ADB write nothing to the unit · only the Install step writes, every action confirmed", P["base"])
        ready = ok_pkg and not self.tools
        if not ready and ok_pkg: self.flash("Install the missing tools first.", P["warn"])
        self.flash("Ready - press Enter." if ready and not self.msg else self.msg, P["ok"] if ready and not self.msg else self.msg_attr, sticky=True if (ready and not self.msg) else None)

    def msg_lines(self):
        return "Flow: Inputs -> Debloat -> Patches (off for the K706) -> Review & Build (offline update.zip, signed with our key) -> Bootstrap (read the stock pair from the unit over ADB, build our recovery + vbmeta) -> Install (backup, push, flash the bootstrap, start the update; every write confirmed)."

    # ---- Debloat: same screen as the QCM6125 step (summary, STAGE and RISK filters, table, detail box); groups are the headers, UAD tiers are the risk ----
    RFILT = ["all", "R", "A", "E", "U", "-"]
    RFILT_TXT = {"all": "ALL", "R": "SAFE", "A": "FEATURE", "E": "RISK", "U": "REQUIRED", "-": "NOT RATED"}
    SFILT = ["all", "A", "B", "C"]

    def rview(self):
        f = self.SFILT[self.rfilter_s]; rf = self.RFILT[self.rfilter_r]
        items = [i for i in self.ritems if (f == "all" or i["stage"] == f) and (rf == "all" or i["tier"] == rf)]
        rows, pos, last = [], [], None
        for it in items:
            if it["group"] != last:
                grp = [x for x in items if x["group"] == it["group"]]
                if rows: rows.append(("gap",))
                rows.append(("hdr", it, len(grp), [x["id"] for x in grp if x["id"] in self.rrm])); last = it["group"]
            pos.append(len(rows)); rows.append(("item", it))
        return items, rows, pos

    def r_fields(self, it, merged):
        P = self.P; on = it["id"] in self.rrm; info = it["info"]; t = it["tier"]
        rattr = {"R": P["dim"], "A": P["base"], "E": P["err"], "U": P["bold"]}.get(t, P["dim"])
        state = "[−] REMOVE" if on else ("[■] KEEP (protected)" if it["protected"] else "[✓] KEEP")
        F = [("About", info["description"] or "No UAD entry (vendor-specific app). " + it["gnote"], P["base"]), ("Location", "%s:%s" % (it["part"], it["path"]), P["dim"])]
        if it["pkg"]: F.insert(0, ("Package", it["pkg"], P["dim"]))
        if merged: F.append(("Status", "Stage %s · %s · %s · %.1f MB" % (it["stage"], self.RFILT_TXT[t], state.split("  ")[0], it["mb"]), rattr))
        else:
            F += [("Group", it["group_title"][:60], P["base"]), ("Stage", "%s  %s" % (it["stage"], debloat.STAGE_TXT[it["stage"]]), P["base"]), ("Risk", "%s%s" % (debloat.TIER_TXT[t], ("  (UAD list: %s)" % info["list"]) if info["list"] else ""), rattr),
                  ("State", state, P["accent"] if on else P["base"]), ("Default", ("remove" if it["default"] else "keep") + ("  (changed)" if on != it["default"] else ""), P["dim"]), ("Size", "%.1f MB" % it["mb"], P["base"])]
        if info["needed_by"]: F.append(("Needed by", ", ".join(info["needed_by"][:6]), P["base"]))
        if it["protected"]: F.append(("Impact", "PROTECTED: removing it breaks the unit; the builder never removes it", P["err"]))
        return F

    def r_debloat(self):
        P = self.P; h, w = self.dims()
        self.frame("[↑↓] move  [Space] toggle  [Tab] stage  [f] risk  [r] reset  [Enter] next  [p] back  [q] quit")
        items, rows, pos = self.rview(); n_rem = len(self.rrm); mbsum = sum(i["mb"] for i in self.ritems if i["id"] in self.rrm)
        wide = w >= 120; dw = 48; lw = w - dw - 1 if wide else w
        warn_n = sum(1 for i in self.ritems if i["id"] in self.rrm and i["tier"] in ("E", "U")); x = 0
        for t, a in (("REMOVE %d" % n_rem, P["accent"] | curses.A_BOLD), ("KEEP %d" % (len(self.ritems) - n_rem), P["base"]), ("SAVES ~%.0f MB" % mbsum, P["info"]),
                     ("WARNINGS %d" % warn_n, P["warn"] | curses.A_BOLD if warn_n else P["dim"]), ("DEFAULT REMOVE %d" % sum(1 for i in self.ritems if i["default"]), P["dim"])):
            self.put(0, x, t, a); x += len(t) + 4
        leg = "[−] remove   [✓] keep   [■] protected"
        if x - 4 + 3 + len(leg) <= w: self.put(0, w - len(leg), leg, P["dim"])
        for yy, lab, names, cur, keyhint in ((2, "STAGE", self.SFILT, self.rfilter_s, "Tab"), (3, "RISK", [self.RFILT_TXT[r] for r in self.RFILT], self.rfilter_r, "f")):
            self.put(yy, 0, lab.ljust(7), P["dim"]); x = 7
            for i, f in enumerate(names):
                lab2 = f.upper() if lab == "STAGE" else f
                self.put(yy, x, " " + lab2 + " ", P["tab"] if i == cur else P["dim"]); x += len(lab2) + 3
            self.put(yy, x + 1, "[%s]" % keyhint, P["dim"])
        top0 = 6; nrows = max(3, (h - top0) if wide else (h - top0 - 6))
        avail = lw - 1; cn = 5; longest = min(NAME_CAP, max((len(i["name"]) for i in self.ritems), default=16)); fixed = 1 + 9 + 10 + 9 + 7
        nm = max(16, min(longest, avail - cn - fixed)); show_desc = (not wide) and avail - cn - fixed - longest >= 20
        if show_desc: nm = longest
        cf = cn + nm + 1; cr = cf + 9; cs = cr + 10; cd = cs + 10
        self.put(top0 - 1, 0, " " * lw, P["hdr"])
        for cx, t in ((1, "   "), (cn, "NAME"), (cf, "FLAG"), (cr, "RISK"), (cs, "     SIZE")) + (((cd, "DESCRIPTION"),) if show_desc else ()): self.put(top0 - 1, cx, t, P["hdr"] | curses.A_BOLD)
        cur = self.rcur = max(0, min(self.rcur, len(items) - 1)); top = self.rtop
        tgt = pos[cur] - 1 if pos and pos[cur] > 0 and rows[pos[cur] - 1][0] == "hdr" else (pos[cur] if pos else 0)
        if tgt < top: top = tgt
        if pos and pos[cur] >= top + nrows: top = pos[cur] - nrows + 1
        top = self.rtop = max(0, min(top, max(0, len(rows) - nrows)))
        for r in range(nrows):
            i = top + r
            if i >= len(rows): break
            row = rows[i]; y = top0 + r
            if row[0] == "gap": continue
            if row[0] == "hdr":
                it0, tot, mk = row[1], row[2], row[3]
                self.put(y, 0, "%s  %s" % (it0["stage"], it0["group"]), P["accent"] | curses.A_BOLD)
                self.put(y, 3 + len(it0["stage"]) + len(it0["group"]), "·  %d apps, %d to remove%s%s" % (tot, len(mk), (" (%.0f MB)" % sum(x_["mb"] for x_ in self.ritems if x_["id"] in mk)) if mk else "", "  PROTECTED" if it0["protected"] else ""), P["dim"]); continue
            it = row[1]; on = it["id"] in self.rrm; is_cur = (items[cur] is it); base = SEL if is_cur else 0; t = it["tier"]
            if is_cur: self.put(y, 0, " " * (lw - 1), base)
            self.put(y, 0, "▶" if is_cur else " ", P["focus"] | curses.A_BOLD)
            if on: mk_, ma = "[−]", P["accent"] | curses.A_BOLD
            elif it["protected"]: mk_, ma = "[■]", P["bold"]
            else: mk_, ma = "[✓]", P["dim"]
            self.put(y, 1, mk_, ma | base)
            self.put(y, cn, it["name"] if len(it["name"]) <= nm else it["name"][: nm - 1] + "~", base | (P["base"] if not is_cur else 0) | curses.A_BOLD)
            if it["protected"]: self.put(y, cf, "KEEP", P["warn"] | base | curses.A_BOLD)
            word = {"R": "SAFE", "A": "FEATURE", "E": "RISK", "U": "REQUIRED"}.get(t, "-")
            self.put(y, cr, word, ({"R": P["dim"], "A": P["base"], "E": P["err"], "U": P["bold"]}.get(t, P["dim"])) | base | (curses.A_BOLD if t in "EU" else 0))
            self.put(y, cs, ("%.1f MB" % it["mb"]).rjust(9), P["dim"] | base)
            if show_desc: self.put(y, cd, (it["info"]["description"] or "")[: max(0, avail - cd)], P["base"] | base)
        self.scrollbar(top0, nrows, len(rows), top, nrows, lw - 1)
        cnt = "%d/%d" % (cur + 1, len(items)); self.put(top0 - 1, lw - len(cnt), cnt, P["hdr"])
        if not items: self.put(top0, 1, "No app matches this filter - [Tab] changes the stage, [f] the risk.", P["dim"]); return          # empty state: say what to do
        it = items[cur]
        if wide:
            self.draw_box(lw + 1, top0 - 1, dw, nrows + 1, it["name"])
            self.draw_fields(lw + 3, top0, dw - 4, top0 + nrows - 2, self.r_fields(it, False), 10)
        else:
            yb = top0 + nrows; self.section(yb, it["name"])
            self.draw_fields(0, yb + 1, w, h - 1, self.r_fields(it, True), 9)

    def r_patches(self):
        P = self.P; h, w = self.dims(); self.frame("[↑↓] move  [Space] on/off  [n] next  [p] back  [q] quit")
        self.section(0, "PATCHES AND OWN APPS"); y = 1
        for l in textwrap.wrap("The patches of this builder for the QCM6125 head units (launcher grid, split screen, status bar and so on) are made for Android 13 APKs and stay off on the K706 (Android 10). Available here: Magisk and your own APKs.", w): self.put(y, 0, l, P["dim"]); y += 1
        y += 1; rows = [("magisk", None)] + [("apk", d) for d in self.rapks]; self.rcur = max(0, min(self.rcur, len(rows) - 1))
        for j, (kind, d) in enumerate(rows):
            cur = j == self.rcur; base = SEL if cur else 0
            if kind == "magisk":
                self.put(y, 0, " " * w, base); self.put(y, 1, "[%s] " % ("x" if self.rmagisk else " "), P["bold"] | base); self.put(y, 5, "Magisk (root)", P["bold"] | base)
                self.put(y, 26, "very experimental · never tried on a unit · build and flash without it first", P["warn"] | base)
            else:
                on = d["path"] in self.rapk_on; bad = d["problem"]
                self.put(y, 0, " " * w, base); self.put(y, 1, "[%s] " % ("x" if on and not bad else ("!" if bad else " ")), (P["err"] if bad else P["bold"]) | base)
                self.put(y, 5, self.short(d["label"] or d["file"], 20), P["bold"] | base)
                meta = ("%s · %s · %.1f MB · min SDK %s" % (d["package"], d["version"] or "?", d["size"] / 2**20, d.get("min_sdk") or "?")) if not bad else bad
                self.put(y, 26, meta, (P["err"] if bad else P["base"]) | base)
                kt = addons.tag(d); room = w - 26 - len(meta) - 3          # the tag only gets what the metadata leaves free; the detail below always tells the rest
                if kt and not bad and room >= 14: self.put(y, 26 + len(meta) + 3, kt[:room], P["info"] | base)
            y += 1
        if not self.rapks: self.put(y, 5, "no APKs next to the tool: put them in the folder of the .pyz and press [r] on step 1", P["dim"]); y += 1
        y += 1; kind, d = rows[self.rcur]
        if kind == "magisk":
            for l in textwrap.wrap("The boot image of the package is patched with the Magisk of this tool (31.1) and signed with our AVB key; the root vbmeta then names our key for boot. Verity and encryption stay on. Magisk is a root-level change and has never been tried on a K706. Build and flash the plain ROM first, add Magisk only when that runs. Install the Magisk app as one of your own APKs (the file next to the tool or user-apps/Magisk-31.1.apk).", w): self.put(y, 0, l, P["base"]); y += 1
        else:
            for l in textwrap.wrap("Preinstalled as a system app in /system/app/<package>/ (arm64 libraries are extracted to lib/arm64 like the apps of the manufacturer). Needs free space in the system image: remove apps in step 2. The apps must run on Android 10 (SDK 29); split APKs are not supported. After the build every file is read back and compared.", w): self.put(y, 0, l, P["base"]); y += 1
            e, exact = addons.known_apk(d)
            if e:
                txt = ("%s: %s" % (e["name"], e["note"])) if exact else ("This file has the package name of %s but is not the catalogued file (version %s): it may be the original app or another build, so the note below is not verified for it. %s" % (e["name"], e["version"], e["note"]))
                for l in textwrap.wrap(txt, w): self.put(y, 0, l, P["info"]); y += 1
        need, avail = self.rapk_space(); y += 1
        if self.rsel_apks(): self.kv(y, "Space", "%d app(s) need about %.0f MiB, about %.0f MiB available in the system image (free %d MiB + removed in step 2)" % (len(self.rsel_apks()), need, avail, self.SYS_BASE_FREE_MB), P["err"] if need > avail else P["ok"]); y += 1
        self.kv(y, "always done", "/system/recovery-from-boot.p is removed (the stock system would otherwise restore the factory recovery over ours)", P["base"])

    def r_review_lines(self, w):
        """Review block of the K706 build, same form as the QCM6125 one: [(text, attr), ...] per line."""
        P = self.P; L = []; bw = max(30, w - 2)
        def block(sym, sattr, head, hattr, body, ind="  "):
            L.append([(sym + " ", sattr | curses.A_BOLD), (head, hattr | curses.A_BOLD)])
            for l in textwrap.wrap(body, bw - len(ind)): L.append([(ind + l, P["base"])])
        risky = [i for i in self.ritems if i["id"] in self.rrm and i["tier"] in ("E", "U")]
        if risky:
            L.append([("RISKY APPS SELECTED", P["accent"] | curses.A_BOLD), ("   rated Expert/Unsafe by UAD; go back to step 2 to keep them", P["dim"])])
            for i in risky: block("!", P["warn"], i["name"].upper(), P["warn"], (i["info"]["description"] or "no description")[:200])
            L.append([])
        unrated = [i for i in self.ritems if i["id"] in self.rrm and i["tier"] == "-"]
        if unrated:
            L.append([("NOT RATED BY UAD", P["accent"] | curses.A_BOLD), ("   vendor-specific apps, check the detail box in step 2", P["dim"])])
            block("?", P["warn"], "%d APP(S)" % len(unrated), P["warn"], ", ".join(i["name"] for i in unrated)); L.append([])
        sel = self.rsel_apks()
        if self.rmagisk or sel:
            L.append([("ADDED", P["accent"] | curses.A_BOLD), ("   Magisk and your own APKs   (step 3)", P["dim"])])
            if self.rmagisk: block("!", P["warn"], "MAGISK (VERY EXPERIMENTAL)", P["warn"], "Boot image patched with Magisk 31.1, signed with our AVB key, root vbmeta chain for boot points at our key; verity and encryption stay on. Never tried on a K706: build and flash without it first.")
            if sel:
                need, avail = self.rapk_space()
                block("!" if need > avail else "✓", P["err"] if need > avail else P["ok"], "OWN APPS (%d)" % len(sel), P["err"] if need > avail else P["base"], ", ".join(d["label"] or d["file"] for d in sel) + ". Preinstalled in /system/app; about %.0f MiB needed, about %.0f MiB available%s. Read back from the image and from the finished package after the build." % (need, avail, " - NOT ENOUGH: remove more apps in step 2" if need > avail else ""))
            L.append([])
        L.append([("ALWAYS DONE", P["accent"] | curses.A_BOLD)])
        block("✓", P["ok"], "RECOVERY STAYS OURS", P["base"], "/system/recovery-from-boot.p is removed, otherwise the stock system restores the factory recovery over ours at a normal boot.")
        block("✓", P["ok"], "OUR KEYS", P["base"], "vbmeta of every changed partition and the root vbmeta (recovery chain) are signed with our AVB key; the package with our OTA key. Keep the key vault: %s" % self.short(keys.vault(), 50)); L.append([])
        L.append([("NOT INCLUDED", P["accent"] | curses.A_BOLD)])
        block("·", P["dim"], "PATCHES", P["bold"], "Off for the K706 (made for Android 13 / QCM6125 APKs).")
        if not self.rmagisk: block("·", P["dim"], "MAGISK", P["bold"], "Off. Very experimental on the K706: build and flash the plain ROM first.")
        L.append([("SCOPE", P["accent"] | curses.A_BOLD), ("   what the package writes to raw partitions besides system/product/vendor   [s] change", P["dim"])])
        if self.rscope == "full": block("!", P["err"], "FULL: WRITES THE BOOTLOADER", P["err"], "The package also rewrites u-boot, sml, trustos, teecfg (the only writes that can hard-brick a unit: power loss in them leaves it dead) and the device tree (dtbo; the one in the package is NOT the one of the unit it was dumped from). Use it only if you know why.")
        else: block("✓", P["ok"], "SAFE: %s" % ("socko + wifi/bt/gps firmware, boot, vbmeta" if self.rscope == "safe" else "boot and vbmeta only (no socko, no firmware)"), P["base"], "Not written: u-boot, sml, trustos, teecfg and the device tree (dtbo). The unit keeps its own." + ("" if self.rscope == "safe" else " Only for a unit that already runs this exact firmware."))
        L.append([])
        block("!", P["warn"], "INSTALLING NEEDS OUR BOOTSTRAP", P["warn"], "The factory recovery refuses packages that are not the manufacturer's. Build the bootstrap in step 5 (our recovery + vbmeta) first; it goes onto the unit once, before this package. Do not reboot the unit between the bootstrap and the update: the stock system would restore the factory recovery.")
        block("·", P["dim"], "FLASHING", P["bold"], "Nothing is written to the unit by this builder. Bootstrap and package are installed by you, after your own go-ahead.")
        return L

    def r_build(self):
        P = self.P; h, w = self.dims()
        if self.rrun: return self.job_screen("[p] back")
        L = self.r_review_lines(w); self.frame("[Enter] build  [s] scope  [o] output folder  [↑↓] scroll  [n] next  [p] back  [q] quit")
        rm, n_apps, mb = debloat.select_items(self.rrm, self.ritems); per = {k: sum(i["mb"] for i in self.ritems if i["id"] in self.rrm and i["part"] == k) for k in ("system", "product", "vendor")}
        warn = sum(1 for i in self.ritems if i["id"] in self.rrm and i["tier"] in ("E", "U")); open_ = getattr(self, "rev_open", False)
        self.section(0, "PROFILE")
        rows = (("Name", "%s   ([o] output folder)" % self.rout.name, P["bold"]),
                ("Unit", "ROCO K706  ·  firmware: %s" % (self.rinfo["meta"].get("post-build", "?") if self.rinfo and "meta" in self.rinfo else "?"), P["base"]),
                ("Output", "%s/  ->  update.zip, build.log, verify.json" % self.short(self.rout, 50), P["base"]),
                ("Remove", "%d apps  (%s)  ·  saves ~%.0f MB" % (n_apps, " · ".join("%s %.0f MB" % (k, v) for k, v in per.items()), mb), P["base"]),
                ("Scope", "%s - %s" % (self.rscope, assemble.SCOPES[self.rscope]), P["warn"] if self.rscope == "full" else P["base"]),
                ("Patches", "0 enabled (off for the K706)", P["base"]),
                ("Magisk", "ON - very experimental, never tried on a K706" if self.rmagisk else "off (step 3; very experimental, try the plain ROM first)", P["warn"] if self.rmagisk else P["dim"]),
                ("Own apps", ("%d APK(s) preinstalled in /system/app: %s" % (len(self.rsel_apks()), self.short(", ".join(d["label"] or d["file"] for d in self.rsel_apks()), 60))) if self.rsel_apks() else "none (step 3)", P["base"] if self.rsel_apks() else P["dim"]),
                ("Verification", "structure · transfer lists · brotli streams · signature · verified-boot chain · hash trees  (runs automatically after the build)", P["dim"]),
                ("Estimated time", "build about 1-2 minutes, verification a few more; needs ~6 GB free (about 10 GB with the verified-boot check)", P["dim"]))
        for j, (k, v, a) in enumerate(rows): self.kv(1 + j, k, v, a, 15)
        ya = 12; self.section(ya, "REVIEW", "  warnings, always-done steps, what is not included")
        avail = max(2, h - 4 - ya); room = avail if len(L) <= avail else avail - 1; self.roff = off = max(0, min(getattr(self, "roff", 0), max(0, len(L) - room)))
        for j, segs in enumerate(L[off: off + room]):
            x = 0
            for t, a in segs: self.put(ya + 1 + j, x, t, a); x += len(t)
        self.scrollbar(ya + 1, room, len(L), off, room)
        if len(L) > room: self.put(ya + 1 + room, 0, "%d more lines - ↑/↓ to scroll" % max(0, len(L) - room - off), P["dim"])
        yc = h - 2; self.rule(yc - 1)
        ok = self.rk706 and not self.tools
        if not ok: self.put(yc, 0, " BUILD BLOCKED ", P["bcrit"]); self.put(yc, 16, ("missing tools: " + ", ".join(self.tools)) if self.tools else "no valid ROCO K706 package on step 1", P["err"])
        else: self.put(yc, 0, " [ Enter ]  BUILD update.zip ", P["cta"]); self.put(yc, 32, "[ p ] Back", P["base"]); self.put(yc, 44, "[ q ] Quit", P["base"])
        self.put(yc + 1, 0, "Offline build only · no device will be modified", P["dim"])

    def r_bootstrap(self):
        if self.rrun: return self.job_screen("[p] back")
        P = self.P; h, w = self.dims(); self.frame("[h] unit address  [c] check the unit  [a] read the pair from the unit  [s] stock folder  [Enter] build  [p] back  [q] quit")
        self.section(0, "BOOTSTRAP = our recovery + root vbmeta (from the STOCK pair)"); y = 1
        self.kv(y, "stock pair", self.short(self.rpair, w - 20) if self.rpair else "not set - press [a] (read it from the unit) or [s] (folder with recovery.img + vbmeta.img)", P["base"] if self.rpair else P["err"]); y += 1
        if self.pair_rep:
            ok, lines = self.pair_rep; self.status_line(y, ok, "clean stock pair" if ok else "NOT a clean stock pair"); y += 1
            for l in lines[:4]: self.put(y, 2, l[: w - 2], P["dim"] if ok else P["warn"]); y += 1
            if not ok:
                for l in textwrap.wrap("A pair that already carries another tool's certificate cannot be the template: it would carry that certificate into our recovery. If the unit has such a bootstrap, use the untouched stock pair from the firmware backup instead ([s]).", w - 2): self.put(y, 2, l, P["warn"]); y += 1
        y += 1; self.section(y, "UNIT (ADB)", "  read-only"); y += 1
        self.kv(y, "adb", "found" if adb.have_adb() else "NOT found - install android-tools", P["ok"] if adb.have_adb() else P["err"]); y += 1
        self.kv(y, "address", (adb.norm(self.host) + ("   connected" if self.facts and self.facts["ok"] else "")) if self.host else "not set - press [h] (the unit's IP, default port %d)" % adb.DEFAULT_PORT, P["base"] if self.host else P["dim"]); y += 1
        if self.facts:
            for lab, val, st in self.facts["lines"]:
                if y > h - 9: break
                if st in ("ok", "FAIL"): self.status_line(y, st == "ok", lab.ljust(16), val[: w - 24])
                else: self.kv(y, lab, val)
                y += 1
            self.put(y, 0, "unit looks like a K706" if self.facts["ok"] else "NOT a ROCO K706 (or no root shell): nothing is read", P["ok"] if self.facts["ok"] else P["err"]); y += 1
        y += 1; self.kv(y, "output", self.short(self.rout / "bootstrap", w - 20)); y += 2
        for l in textwrap.wrap("Reading from the unit is read-only (dd of the recovery and vbmeta partitions into %s). The recovery keeps the manufacturer's certificate next to ours, so the manufacturer's own packages stay installable." % self.short(self.rout / "device", 50), w): self.put(y, 0, l, P["dim"]); y += 1
        y += 1
        for l in textwrap.wrap("DO NOT REBOOT between the bootstrap and the update: the stock system puts the factory recovery back at every normal boot (flash_recovery), which undoes the bootstrap, and under our vbmeta that recovery fails verification (the unit then hangs on the logo; only SPD helps). Start the update from the unit's own update screen right after the bootstrap. Network ADB and developer mode are also forgotten at every reboot.", w): self.put(y, 0, l, P["err"]); y += 1
        self.put(y + 1, 0, "Building is offline. The bootstrap is written to the unit only in step 6 (Install), after three confirmations.", P["warn"])

    # ---- Install: the only step that WRITES to the unit; every action is separately confirmed ----
    def r_install(self):
        if self.rrun: return self.job_screen("[p] back")
        P = self.P; h, w = self.dims()
        self.frame("[b] backup (read)  [g] /great in backup  [u] push package  [c] check gates (read)  [f] flash + install  [p] back  [q] quit")
        have = self.serial and self.facts and self.facts["ok"]
        self.section(0, "UNIT"); y = 1
        self.kv(y, "address", (adb.norm(self.host) + ("   connected" if have else "   not connected - go back to step 5: [h] address, [c] check")) if self.host else "not set - step 5: [h] address, [c] check the unit", P["base"] if have else P["warn"]); y += 2
        serialno = ""
        if have: serialno = self.unit_serial()
        self.section(y, "1  BACKUP", "  read-only: the partitions that exist only on this unit"); y += 1
        okb, tb = flash.backup_ok(self.rout / "backup", serialno) if serialno else (False, "connect first")
        self.status_line(y, okb if okb else None, "partition backup", tb + ("   [g] /great %s" % ("included (about 300 MB)" if self.inst_great else "left out")), 0); y += 2
        self.section(y, "2  PACKAGE ON THE UNIT", "  writes ONE file: /data/QF/update.zip"); y += 1
        zip_ok = (self.rout / "update.zip").is_file(); self.kv(y, "package", self.short(self.rout / "update.zip", w - 20) if zip_ok else "not built yet (step 4)", P["base"] if zip_ok else P["err"]); y += 1
        pk = (False, "")
        if have and (self.rout / "push.json").is_file():
            try: pk = flash.package_on_unit(self.serial, self.rout / "push.json")
            except Exception as e: pk = (False, str(e)[:60])
        self.status_line(y, True if pk[0] else None, "pushed", pk[1] or "not pushed yet  ([u])", 0); y += 2
        self.section(y, "3  BOOTSTRAP + INSTALL", "  writes recovery and vbmeta, then starts the update from the recovery"); y += 1
        if self.inst_checks:
            ok, res = self.inst_checks
            for o, t in res: 
                if y > h - 9: break
                self.status_line(y, o, t[: w - 6], "", 0); y += 1
            self.put(y, 0, "all gates open: [f] is available" if ok else "gates closed: [f] is locked", P["ok"] if ok else P["err"]); y += 1
        else: self.put(y, 0, "press [c] to check the gates (read-only): bootstrap, backup, package, unit state, keys", P["dim"]); y += 1
        y += 1
        for l in textwrap.wrap("[f] asks three times: rescue routes ready (KEY-wire stick with the manufacturer's package, SPD tool with the PAC), the unit's serial typed, the word FLASH typed. After the write the unit goes straight into the recovery (no normal boot, rule 2); it installs for several minutes. Do not touch or power it off. If the write or its read-back fails the previous recovery + vbmeta are written back and nothing is rebooted.", w): 
            if y > h - 2: break
            self.put(y, 0, l, P["warn"]); y += 1
        self.put(h - 1, 0, "Nothing is written until you confirm in [u] / [f]; the builder otherwise only reads.", P["dim"])

    def unit_serial(self):
        """The unit's identity from the survey ('' when neither a serial number nor an eMMC id could be read: flashing stays blocked)."""
        v = next((v for l, v, st in (self.facts or {"lines": []})["lines"] if l == "serial"), "")
        return "" if v in ("", "none readable") else v

    def rk_install(self, k):
        have = self.serial and self.facts and self.facts["ok"]
        serialno = self.unit_serial() if have else ""
        if k == ord("g"): self.inst_great = not self.inst_great; return
        if not have: return self.flash("connect to the unit first (step 5: [h], [c])", self.P["err"])
        if not serialno: return self.flash("the unit has no readable serial number or eMMC id: backup, push and flash stay blocked", self.P["err"])
        host = self.serial; out = self.rout
        if k == ord("b"):
            self.start_job("backup of the unit-specific partitions (read-only)", lambda: self.backup_job(host, out, self.inst_great), logname="install.log")
        elif k == ord("u"):
            if not (out / "update.zip").is_file(): return self.flash("build the package first (step 4)", self.P["err"])
            ow = False
            if flash.sh(host, "ls %s 2>/dev/null" % flash.PKG_PATH)[1]:
                if not self.confirm("%s already exists on the unit. Overwrite it?" % flash.PKG_PATH, self.P["warn"] | curses.A_BOLD): return
                ow = True
            if not self.confirm("Push the package to the unit (writes only %s, about %d MiB)?" % (flash.PKG_PATH, (out / "update.zip").stat().st_size >> 20), self.P["warn"] | curses.A_BOLD): return
            self.start_job("push the package to the unit", lambda: self.push_job(host, out, ow), logname="install.log")
        elif k == ord("c"):
            if not (self.rpair and self.pair_rep and self.pair_rep[0]): return self.flash("no clean stock pair (step 5)", self.P["err"])
            pair = self.rpair; self.start_job("check the gates (read-only)", lambda: self.gates_job(host, out, pair), logname="install.log")
        elif k == ord("f"):
            if not (self.inst_checks and self.inst_checks[0]): return self.flash("gates are closed: run [c] first and fix what it lists", self.P["err"])
            if not self.confirm("1/3  Rescue routes READY? (KEY-wire stick with the manufacturer's package, SPD tool with the PAC, partition backup saved)", self.P["err"] | curses.A_BOLD): return
            v = self.prompt("2/3  type this unit's serial (%s) to confirm:" % serialno, "")
            if v is None or v.strip() != serialno: return self.flash("serial did not match: nothing was written", self.P["err"])
            v = self.prompt("3/3  type FLASH to write recovery + vbmeta and start the update:", "")
            if v is None or v.strip() != "FLASH": return self.flash("not confirmed: nothing was written", self.P["err"])
            pair = self.rpair; self.start_job("FLASH bootstrap and start the update", lambda: self.flash_job(host, out, serialno, pair), logname="install.log")

    def backup_job(self, host, out, great):
        m = flash.backup(host, out / "backup", include_great=great); return ["backup done: %d partitions in %s" % (len(m), out / "backup")]

    def push_job(self, host, out, overwrite):
        st = flash.push_package(host, out / "update.zip", out / "push.json", overwrite=overwrite); return ["pushed %s (%d bytes)" % (st["path"], st["size"]), "SHA-256 " + st["sha256"]]

    def gates_job(self, host, out, pair):
        ok, res = flash.checks(host, out / "bootstrap", out / "update.zip", {"recovery": pair / "recovery.img", "vbmeta": pair / "vbmeta.img"}, out / "push.json", out / "backup")
        self.inst_checks = (ok, res)
        for o, t in res: print("[%s] %s" % ("ok" if o else "NO", t))
        return ["all gates open: [f] is available" if ok else "gates closed: see the list above"]

    def flash_job(self, host, out, serialno, pair):
        ok, res = flash.checks(host, out / "bootstrap", out / "update.zip", {"recovery": pair / "recovery.img", "vbmeta": pair / "vbmeta.img"}, out / "push.json", out / "backup")
        for o, t in res: print("[%s] %s" % ("ok" if o else "NO", t))
        if not ok: raise SystemExit("a gate closed since the last check: nothing was written")
        r = flash.flash(host, out / "bootstrap", out / "preflash", serialno, log=print)
        self.inst_checks = None
        return ["bootstrap written and verified, update started in the recovery", "the unit reboots into the recovery by itself; the connection ends now"]

    # ---- keys ----
    def roco_key(self, k):
        """One key in a K706 session (called from App.loop). -> True to quit."""
        if self.rrun:
            if self.rrun["done"] and k in (ord("p"), 27): self.rrun = None; self.analyze()
            return False
        if k == ord("q"): return self.confirm("Quit?")
        n = len(NAMES)
        if self.step == 0 and k in (10, 13, curses.KEY_ENTER, ord("n"), curses.KEY_RIGHT) and not (self.rk706 and not self.tools):
            self.flash("Next is locked: no valid ROCO K706 package, or system tools are missing.", self.P["err"]); return False
        if self.step in (0, 1, 2) and k in (10, 13, curses.KEY_ENTER): k = ord("n")        # Enter = next on Inputs, Debloat and Patches (as in the QCM6125 steps)
        if k in (ord("n"), curses.KEY_RIGHT) and self.step < n - 1: self.step += 1; self.rcur = 0; self.msg = ""; return False
        if k in (ord("p"), curses.KEY_LEFT, 27) and self.step > 0: self.step -= 1; self.rcur = 0; self.msg = ""; return False
        [self.rk_inputs, self.rk_debloat, self.rk_patches, self.rk_build, self.rk_bootstrap, self.rk_install][self.step](k); return getattr(self, "want_quit", False)

    def rk_patches(self, k):
        rows = [("magisk", None)] + [("apk", d) for d in self.rapks]
        if k == curses.KEY_DOWN: self.rcur = min(len(rows) - 1, self.rcur + 1)
        elif k == curses.KEY_UP: self.rcur = max(0, self.rcur - 1)
        elif k == ord(" "):
            kind, d = rows[max(0, min(self.rcur, len(rows) - 1))]
            if kind == "magisk":
                if self.rmagisk or self.confirm("Magisk on the K706 is very experimental and has never been tried on a unit. Switch it on anyway?", self.P["warn"] | curses.A_BOLD): self.rmagisk = not self.rmagisk
            elif d["problem"]: self.flash("not usable: " + d["problem"], self.P["err"])
            else: self.rapk_on ^= {d["path"]}

    def rk_inputs(self, k):
        if k == ord("c"): self.clean_dialog()
        elif k == ord("l"): self.licenses_view()
        elif k == ord("z") and len(self.zips) > 1: self.zip_i = (self.zip_i + 1) % len(self.zips); self.recheck = "light"
        elif k == ord("r"): self.recheck = True; self.rscan_apks(); self.flash("")
        elif k == ord("k"):
            if self.confirm("Create the key vault now if it does not exist (writes only %s)?" % keys.vault()): kp = keys.ensure(lambda s: None); self.flash("keys ready: OTA cert " + keys.fingerprint(kp["ota_cert"])[:23] + "...", self.P["ok"])
        elif k == ord("v"):
            if not self.zip: return self.flash("no package", self.P["err"])
            def job():
                ok, res = check.verify(str(self.zip), deep=False)
                for s, t in res: print("[%s] %s" % (s, t))
                return ["valid" if ok else "NOT valid"]
            self.start_job("verify (quick)", job)

    def rk_debloat(self, k):
        items, rows, pos = self.rview()
        if k == curses.KEY_DOWN: self.rcur = min(len(items) - 1, self.rcur + 1)
        elif k == curses.KEY_UP: self.rcur = max(0, self.rcur - 1)
        elif k == curses.KEY_NPAGE: self.rcur = min(len(items) - 1, self.rcur + 10)
        elif k == curses.KEY_PPAGE: self.rcur = max(0, self.rcur - 10)
        elif k == 9: self.rfilter_s = (self.rfilter_s + 1) % len(self.SFILT); self.rcur = 0; self.rtop = 0
        elif k == ord("f"): self.rfilter_r = (self.rfilter_r + 1) % len(self.RFILT); self.rcur = 0; self.rtop = 0
        elif k == ord(" ") and items:
            it = items[self.rcur]
            if it["protected"]: self.flash("%s is in a protected group: never removed." % it["name"], self.P["warn"])
            else: self.rrm ^= {it["id"]}
        elif k == ord("r"): self.rrm = {i["id"] for i in self.ritems if i["default"]}; self.flash("reset to the defaults (safe preset: Expert/Unsafe apps stay)")

    def rk_build(self, k):
        if k == curses.KEY_DOWN: self.roff = getattr(self, "roff", 0) + 1
        elif k == curses.KEY_UP: self.roff = max(0, getattr(self, "roff", 0) - 1)
        elif k == ord("s"):
            order = ["minimal", "safe", "full"]; nxt = order[(order.index(self.rscope) + 1) % 3]
            if nxt == "full" and not self.confirm("FULL also rewrites the bootloader and the device tree. Really select it?", self.P["err"] | curses.A_BOLD): return
            self.rscope = nxt
        elif k == ord("o"):
            v = self.prompt("output folder:", str(self.rout))
            if v: self.rout = Path(v).expanduser()
        elif k in (10, 13, curses.KEY_ENTER):
            if not (self.rk706 and not self.tools): return self.flash("build blocked: see the screen", self.P["err"])
            out = self.rout
            if (out / "update.zip").exists() and not self.confirm("%s exists and will be overwritten - continue?" % (out / "update.zip")): return
            if not self.confirm("Start the build and the verification (a few minutes, writes only to %s)?" % self.short(out, 40)): return
            rm, n_apps, mb = debloat.select_items(self.rrm, self.ritems); zipf = self.zip
            scope = self.rscope; mg = self.rmagisk; own = self.rsel_apks()
            stages = ["images"] + (["magisk"] if mg else []) + ["pack", "sign", "verify", "chain"]
            self.start_job("build update.zip", lambda stage: self.build_job(stage, zipf, out, {p: list(v) for p, v in rm.items()}, scope, mg, own), stages=stages, logname="build.log")

    def build_job(self, stage, zipf, out, rm, scope="safe", magisk=False, apks=None):
        """Build, then verify automatically: structure + streams + signature, then the verified-boot chain (needs ~5 GB; skipped with a note when there is less)."""
        for n in ("update.zip", "verify.json"): (out / n).unlink(missing_ok=True)          # build.log is the log of this very job
        r = assemble.build(zipf, out / "update.zip", out / "work", rm, progress=stage, scope=scope, magisk=magisk, apks=apks)
        for l in r["lines"]: print(l)
        print("built %s (%d MiB, %.0f s)" % (r["zip"], r["size"] >> 20, r["seconds"]))
        stage("verify"); ok, res = check.verify(str(r["zip"]), deep=True)
        for st, t in res: print("[%s] %s" % (st, t))
        allres = [("package", st, t) for st, t in res]; ok2 = None
        if shutil.disk_usage(out).free > 5 * 2**30:
            stage("chain"); ok2, res2 = check.verify_avb(str(r["zip"]), out / "work-avb", expect_files=r.get("extras") or None)
            for st, t in res2: print("[%s] %s" % (st, t))
            allres += [("chain", st, t) for st, t in res2]
        else: print("[warn] verified-boot check skipped: it needs about 5 GB of free space")
        good = ok and ok2 is not False
        (out / "verify.json").write_text(json.dumps({"package_ok": ok, "chain_ok": ok2, "sha256": r["sha256"], "magisk": bool(magisk), "own_apks": [{"file": d["file"], "package": d["package"], "sha256": d["sha256"], **({"addon": addons.identified(d)["id"]} if addons.identified(d) else {})} for d in (apks or [])], "checks": allres}, indent=1), encoding="utf8")
        shutil.rmtree(out / "work", ignore_errors=True)
        if not good: raise SystemExit("verification FAILED, see %s" % (out / "verify.json"))
        return ["DONE · verification passed" + ("" if ok2 is not None else " (package checks only)"), "%s  (%d bytes)" % (r["zip"], r["size"]), "SHA256 " + r["sha256"]]

    def adb_read_job(self, host):
        """Job body: connect, survey the unit (must be a K706 with a root shell), read recovery + vbmeta with dd into out/k706/device, classify the pair. Read-only on the unit."""
        host = adb.norm(host); ok, t = adb.connect(host); print("adb connect %s: %s" % (host, t))
        if not ok: raise SystemExit("connect failed: " + t[:100])
        self.serial = host; self.facts = adb.facts(host)
        for lab, val, st in self.facts["lines"]: print("  [%s] %s: %s" % (st, lab, val))
        if not self.facts["ok"]: raise SystemExit("not a ROCO K706 with a root shell: nothing is read")
        d = self.rout / "device"
        for part in ("recovery", "vbmeta"): adb.pull(host, part, d)
        ok2, lines = bootstrap.stock_report(d / "recovery.img", d / "vbmeta.img"); self.pulled = (ok2, ["clean stock pair" if ok2 else "NOT a clean stock pair (a bootstrap of another tool is on the unit?)"] + lines)
        self.rpair = d
        for l in self.pulled[1]: print("  " + l)
        return ["read from the unit into %s" % d, "clean stock pair: usable as the template" if ok2 else "NOT a clean stock pair: not usable as the template (see above)"]

    def rk_bootstrap(self, k):
        if k == ord("h"):
            v = self.prompt("unit address (ip or ip:port):", self.host)
            if v is not None: self.host = v; self.serial = None; self.facts = None
        elif k == ord("c"):
            if not self.host: return self.flash("set the address first with [h]", self.P["err"])
            if not adb.have_adb(): return self.flash("adb not found", self.P["err"])
            ok, t = adb.connect(self.host); self.serial = adb.norm(self.host)
            if not ok: self.facts = None; return self.flash("connect failed: " + t[:80], self.P["err"])
            try: self.facts = adb.facts(self.serial); self.flash("connected, read-only survey done", self.P["ok"])
            except Exception as e: self.flash("read failed: %s" % str(e)[:80], self.P["err"])
        elif k == ord("a"):
            if not adb.have_adb(): return self.flash("adb not found (install android-tools)", self.P["err"])
            v = self.host or self.prompt("unit address (ip or ip:port, default port %d):" % adb.DEFAULT_PORT, self.host)
            if not v: return
            self.host = v; self.start_job("read recovery + vbmeta from the unit (ADB, read-only)", lambda: self.adb_read_job(v))
        elif k == ord("s"):
            v = self.prompt("folder with the stock recovery.img + vbmeta.img:", str(self.rpair or ""))
            if v:
                p = Path(v).expanduser()
                if (p / "recovery.img").is_file() and (p / "vbmeta.img").is_file(): self.rpair = p; self.analyze(); self.flash("")
                else: self.flash("recovery.img and vbmeta.img not both there", self.P["err"])
        elif k in (10, 13, curses.KEY_ENTER):
            if not self.rpair: return self.flash("no stock pair set: press [a] or [s]", self.P["err"])
            if not (self.pair_rep and self.pair_rep[0]): return self.flash("not a clean stock pair - refused", self.P["err"])
            pair, out = self.rpair, self.rout
            def job():
                r = bootstrap.build(pair / "recovery.img", pair / "vbmeta.img", out / "bootstrap")
                for l in r["lines"]: print(l)
                ok, res = bootstrap.verify(r["recovery"], r["vbmeta"])
                for s, t in res: print("[%s] %s" % (s, t))
                return ["bootstrap %s (offline checks only, never flashed)" % ("valid" if ok else "NOT valid"), str(r["recovery"].parent)]
            self.start_job("build bootstrap", job)
