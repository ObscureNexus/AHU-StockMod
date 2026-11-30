# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Step 4 of the TUI: review, profile saving, build and progress."""
from . import __version__
from .tui_base import *


class BuildMixin:
    def ev(self, raw=False): return self.protect.evaluate(self.deb, self.sel, self.pat, self.prot, ack=() if raw else self.ack)
    def profile_files(self):
        PROFILES.mkdir(exist_ok=True)
        return PROFILES / f"{self.name}.profile.json", PROFILES / f"{self.name}.patches.json"
    def save_profile(self):
        pf, qf = self.profile_files()
        pf.write_text(json.dumps({"name": self.name, "_doc": "Saved from the TUI; overrides on config/debloat.json",
                                  "remove_extra": sorted(self.sel - self.default), "keep": sorted(self.default - self.sel), "acknowledge_critical": sorted(self.ack), "unit_brand": self.unit_brand, "unit_device_version": self.unit_dv, **({"preinit_device": self.preinit} if self.preinit else {}), **({"firmware_id": self.c.fw["id"]} if self.c.fw else {})}, indent=1, ensure_ascii=False), encoding="utf8")
        qf.write_text(json.dumps(self.pat, indent=1, ensure_ascii=False), encoding="utf8")
        return pf, qf
    def make_ctx(self):
        pf, qf = self.save_profile()
        return Ctx(str(self.stock), None, self.args.debloat, str(qf), str(pf), self.args.pipeline, unit=self.unit())
    def review_lines(self, w):
        """-> (list of lines, each a list of (text, attr) segments; protection result)."""
        P = self.P; pr = self.ev(); raw = self.ev(raw=True); L = []
        if self.c.hybrid:
            L.append([(" HYBRID BUILD ", P["bcrit"]), ("  %s on your %s unit (device version %s)" % (self.c.src_fw["title"], self.unit_brand, self.unit_dv), P["bold"])])
            for l in textwrap.wrap("system, system_ext and product come from the package of %s; boot, vendor, dtbo, recovery and the boot chain stay those of your own firmware (%s). "
                                   "The /data layout is identical, ro.build.device.version is set to %s so the HCT updater keeps accepting your own firmware. Not tested on a device; the customer apps may not match your MCU. "
                                   "Keep the original update.zip as the way back." % (self.c.src_fw["brand"], self.c.fw["title"], self.c.fw["device_version"]), max(30, w - 3)): L.append([("  " + l, P["base"])])
            L.append([])
        elif self.c.experimental:
            L.append([(" EXPERIMENTAL BUILD ", P["bcrit"]), ("  %s" % self.c.fw["title"], P["bold"])])
            for l in textwrap.wrap("Not tested on a device. The Magisk boot image is generated from this firmware, patches made for the XTRONS APKs are switched off where the stock APK differs, "
                                   "and the MCU/customer coupling is unverified. Keep the original update.zip as the way back.", max(30, w - 3)): L.append([("  " + l, P["base"])])
            L.append([])
        bw = max(30, w - 2)
        def block(sym, sattr, head, hattr, body, battr=None, ind="  "):
            """symbol + category emphasised; the sentence itself stays in the normal text colour."""
            first = True
            segs = [(sym + " ", sattr | curses.A_BOLD), (head, hattr | curses.A_BOLD)]
            L.append(segs)
            for l in textwrap.wrap(body, bw - len(ind)): L.append([(ind + l, battr if battr is not None else P["base"])])
        if raw["blocked"]:
            L.append([(" CRITICAL APPS REMOVED " + ("- build is blocked until you confirm " if pr["blocked"] else "- confirmed by you "), P["bcrit"])])
            for n, t in raw["blocked"]: block("✗", P["err"], n, P["bold"], t.split(": ", 1)[-1])
            L.append([("[%s] " % ("✓" if not pr["blocked"] else " "), P["err"] | curses.A_BOLD), ("I understand these are removed and I replace them (e.g. my own launcher APK) or do not need them   ", P["base"]), ("[c] confirm", P["focus"])])
            L.append([("Otherwise go back to step 2 and keep them, or enable the replacement launcher in step 3.", P["dim"])]); L.append([])
        open_ = [g for g in pr["groups"] if not g["covered"]]; done = [g for g in pr["groups"] if g["covered"]]
        if open_:
            L.append([("NEEDS AN ALTERNATIVE", P["accent"] | curses.A_BOLD), ("   %d categor%s" % (len(open_), "y" if len(open_) == 1 else "ies"), P["dim"])])
            for g in open_:
                act = ("install an alternative after flashing: " + " / ".join(g["rec"])) if g["rec"] else "no alternative available - keep the app if you need this function"
                block("!", P["warn"], g["role"].upper(), P["warn"], ", ".join(g["apps"]) + "  →  " + act + (". " + g["note"] if g["note"] else ""))
            L.append([])
        if done:
            L.append([("REPLACEMENTS SELECTED", P["accent"] | curses.A_BOLD)])
            for g in done: L.append([("✓ ", P["ok"] | curses.A_BOLD), (g["role"], P["base"]), ("  " + ", ".join(g["apps"]) + "  →  " + ", ".join(g["have"]), P["dim"])])
            L.append([])
        if pr["hardware"]:
            L.append([("CHECK YOUR HARDWARE", P["accent"] | curses.A_BOLD), ("   remove only if it is not fitted", P["dim"])])
            for lab, q, ns in pr["hardware"]: block("?", P["warn"], lab.upper(), P["warn"], ", ".join(ns) + "  -  " + q)
            L.append([])
        if pr["deps"]:
            L.append([("SIDE EFFECTS", P["accent"] | curses.A_BOLD)])
            for n, t in pr["deps"]: block("!", P["dim"], n, P["bold"], t)
            L.append([])
        ids = {i["id"]: i for i in self.deb}
        cd = sorted(ids[i]["name"] for i in self.sel - self.default if ids[i]["stage"] in ("C", "D") and not self.protect.level(ids[i]["name"], self.prot))
        if cd: block("!", P["dim"], "EXTRA STAGE C/D ENTRIES", P["bold"], ", ".join(cd))
        return L, pr
    def screen_build(self):
        P = self.P; h, w = self.dims()
        if self.run: return self.screen_running()
        L, pr = self.review_lines(w)
        self.frame("[c] confirm critical  [n] name  [w] save  [d] details  [↑↓] scroll  [p] back  [q] quit")
        removed = {p: 0 for p in PARTS}
        for i in self.deb:
            if i["id"] in self.sel: removed[i["partition"]] += 1
        exp = self.c.experimental
        pa = [n for k, n in (("launcher3qs", "Recents grid"), ("overview_scale_overlay", "Overview scaling"), ("split_screen_overlay", "Split-screen gate"), ("systemui_overlay", "SystemUI size"), ("recents_spacing_overlay", "Recents spacing"), ("navbar_overlay", "Navigation bar size"), ("volume_overlay", "Volume dialog size"), ("audio_volume", "Media volume steps"), ("statusbar_extras", "Status-bar extras"), ("settings_dev_tile", "Dev tile"), ("vulcan_launcher", "Vulcan launcher"), ("hct_werkzeuge", "HCT Tools"), ("root_su_visible", "Root for apps")) if self.pat[k]["enabled"]]
        apps = [a["name"] for a in self.pat["user_apps"]["apps"].values() if a["on"]] if self.pat["user_apps"]["enabled"] else []
        self.section(0, "PROFILE")
        for j, (k, v, a) in enumerate((("Name", "%s   ([n] rename · [w] save)" % self.name, P["bold"]),
                                       ("Unit", "%s  ·  firmware: %s" % (self.unit_brand, (self.fw_profile() or {"title": "unknown build"})["title"]), P["base"]),
                                       ("Output", "%s/%s/  ->  update.zip, build.log, verify.json" % (self.short(OUTBASE, 40), self.name), P["base"]),
                                       ("Remove", "%d apps  (%s)%s" % (len(self.sel), " · ".join("%s %d" % (p, n) for p, n in removed.items()), ("  ·  saves ~%s" % self.mb(self.freed(self.sel))) if self.sizes else ""), P["base"]),
                                       ("Patches", "%d enabled · Magisk boot required" % len(pa) + (("   " + ", ".join(pa)) if self.rev_open else ""), P["base"]),
                                       ("User apps", (("%d offered after first boot" % len(apps)) + (("   " + ", ".join(apps)) if self.rev_open else "")) if apps else "none", P["base"]),
                                       ("Verification", "size budget · read-back · payload hashes · signature · AVB chain · zip", P["dim"]),
                                       ("Estimated time", "typically a few minutes, up to ~30 min on slow machines", P["dim"]),
                                       *((("Magisk preinit", "%s   ([i] change)" % (self.preinit or "none"), P["warn"]), ("", "copied from the XTRONS unit, not verified for yours. Check: adb shell su -c 'readlink /dev/block/by-name/metadata'", P["dim"])) if exp else ()))):
            self.kv(1 + j, k, v, a, 15)
        ya = 12 if exp else 10; self.section(ya, "REVIEW", "  warnings, alternatives, side effects")
        # review rows ya+1 .. h-4; below them: rule (h-3), action row (h-2), note (h-1) - fixed, never part of the scroll area
        avail = max(2, h - 4 - ya); room = avail if len(L) <= avail else avail - 1; off = self.cur[3] = max(0, min(self.cur[3], max(0, len(L) - room)))
        if not L: self.put(ya + 1, 0, "✓ Nothing to review compared to the default.", P["ok"])
        for j, segs in enumerate(L[off: off + room]):
            x = 0
            for t, a in segs: self.put(ya + 1 + j, x, t, a); x += len(t)
        self.scrollbar(ya + 1, room, len(L), off, room)
        if len(L) > room: self.put(ya + 1 + room, 0, "%d more lines - ↑/↓ to scroll" % max(0, len(L) - room - off), P["dim"])
        yc = h - 2; self.rule(yc - 1)
        if pr["blocked"]: self.put(yc, 0, " BUILD BLOCKED ", P["bcrit"]); self.put(yc, 16, "confirm the critical apps with [c] or keep them in step 2", P["err"])
        elif not NAME_RE.match(self.name): self.put(yc, 0, " INVALID PROFILE NAME ", P["bcrit"]); self.put(yc, 23, "allowed: A-Z a-z 0-9 . _ -  ·  press [n]", P["err"])
        else: self.put(yc, 0, " [ Enter ]  BUILD PROFILE ", P["cta"]); self.put(yc, 28, "[ p ] Back", P["base"]); self.put(yc, 40, "[ q ] Quit", P["base"])
        self.put(yc + 1, 0, "Offline build only · no device will be modified", P["dim"])
    def build_keys(self, k):
        if self.run: return self.running_keys(k)
        if k == curses.KEY_DOWN: self.cur[3] += 1
        elif k == curses.KEY_UP: self.cur[3] -= 1
        elif k == ord("c"):
            raw = self.ev(raw=True)["blocked"]
            if not raw: self.flash("Nothing critical is marked.")
            elif self.ev()["blocked"]:
                if self.confirm("Critical apps are removed (%s). Confirm that you replace them or do not need them? The device may be unusable otherwise." % ", ".join(n for n, _ in raw), self.P["err"]):
                    self.ack |= {n for n, _ in raw}; self.flash("Confirmed. You are responsible for providing these apps.", self.P["warn"])
            else: self.ack -= {n for n, _ in raw}; self.flash("Confirmation withdrawn.")
        elif k == ord("d"): self.rev_open = not self.rev_open
        elif k == ord("i") and self.c.experimental:
            v = self.prompt("Magisk preinit device (block device of /metadata, e.g. mmcblk0p44):", self.preinit)
            if v is not None: self.preinit = v.strip(); self.flash("")
        elif k == ord("n"):
            v = self.prompt("Profile name:", self.name)
            if v:
                if NAME_RE.match(v): self.name = v; self.flash("")
                else: self.flash("Invalid name.", self.P["err"])
        elif k == ord("w"):
            if NAME_RE.match(self.name): pf, _ = self.save_profile(); self.flash("Saved: " + str(pf), self.P["ok"])
        elif k in (ord("p"), curses.KEY_LEFT, 27): self.step = 2; self.flash("")
        elif k in (ord("b"), 10, 13, curses.KEY_ENTER):
            if self.ev()["blocked"]: self.flash("BUILD BLOCKED: confirm the critical apps with [c] or keep them (see above).", self.P["err"]); return
            if not NAME_RE.match(self.name): self.flash("Invalid profile name.", self.P["err"]); return
            out = OUTBASE / self.name
            if out.exists() and any(out.iterdir()) and not self.confirm("out/%s exists and will be overwritten - continue?" % self.name): return
            if not self.confirm("Start the build (a few minutes, writes only to out/%s)?" % self.name): return
            self.start_build()

    # ---- Build ----
    def start_build(self):
        try: c = self.make_ctx()
        except SystemExit as e: self.flash(str(e), self.P["err"]); return
        from . import cli
        cli.prepare_output(c)
        self.run = {"c": c, "log": Log(c.out / "build.log"), "status": {s: "waiting" for s in STAGES}, "done": False, "err": None, "t": time.time(), "result": None}
        threading.Thread(target=self.worker, daemon=True).start()
    def worker(self):
        from . import cli, pack, deps
        r = self.run; c = r["c"]
        with contextlib.redirect_stdout(r["log"]):
            try:
                print(f"ahu-stockmod {__version__}  profile={c.prof['name']}  {time.strftime('%Y-%m-%d %H:%M:%S')}"); deps.ensure()
                for s in STAGES:
                    r["status"][s] = "running"; cli.stage_run(c, s); r["status"][s] = "ok"
                cli.finalize(c)
                z = c.out / "update.zip"; r["result"] = (z, pack.sha256(z), z.stat().st_size)
            except SystemExit as e: r["err"] = str(e) or "aborted"
            except Exception: r["err"] = traceback.format_exc(limit=3)
            for s in STAGES:
                if r["status"][s] == "running": r["status"][s] = "FAILED"
        r["done"] = True
    def screen_running(self):
        P = self.P; r = self.run; h, w = self.dims()
        self.frame("Build running - please wait (Ctrl+C quits the program and leaves the build incomplete)" if not r["done"] else "[q] quit  [p] back to the profile")
        self.band(0, "BUILD %s   ·   %d s" % (r["c"].out.name, time.time() - r["t"]), P["gD"])
        for i, s in enumerate(STAGES):
            st = r["status"][s]; icon, a = {"ok": (OK, P["ok"]), "running": (RUN, P["info"]), "FAILED": (ERR, P["err"]), "waiting": ("·", P["dim"])}[st]
            self.put(1 + i, 0, icon, a); self.put(1 + i, 2, s.ljust(9), a if st != "waiting" else P["dim"]); self.put(1 + i, 12, st, a)
        y = 1 + len(STAGES) + 1; self.band(y, "LOG", P["gD"]); y += 1
        for l in r["log"].tail(max(0, h - 4 - y)): self.put(y, 0, l, P["dim"]); y += 1      # log rows end at h-5; the result block owns h-3..h-1
        if r["done"]:
            if r["err"]:
                self.band(h - 3, "FAILED: " + r["err"].splitlines()[0][: w - 14], P["bcrit"]); self.put(h - 2, 0, "Log: " + str(r["c"].out / "build.log"), P["dim"])
            else:
                z, sha, size = r["result"]; self.band(h - 3, "DONE", P["gA"] | curses.A_BOLD); self.put(h - 2, 0, "%s  (%d bytes)" % (z, size), P["ok"]); self.put(h - 1, 0, "SHA256 " + sha, P["dim"])
    def running_keys(self, k):
        if self.run["done"] and k == ord("p"): self.run = None
