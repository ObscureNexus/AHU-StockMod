# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Guided text interface (curses, standard library only): App core (drawing primitives, layout helpers, main loop). The four steps live in
tui_inputs / tui_debloat / tui_patches / tui_build, shared constants and the Geo layout model in tui_base."""
from . import __version__
from .tui_base import *
from .tui_inputs import InputsMixin
from .tui_debloat import DebloatMixin
from .tui_patches import PatchesMixin
from .tui_build import BuildMixin
from .tui_roco import RocoMixin, NAMES as ROCO_STEPS


class App(InputsMixin, DebloatMixin, PatchesMixin, BuildMixin, RocoMixin):
    plat = "qcm"          # 'roco' when the selected package is a ROCO K706 block OTA: same interface, the K706 screens and steps
    @property
    def step_names(self): return ROCO_STEPS if self.plat == "roco" else STEPS
    @property
    def product_sub(self): return "ROCO K706 (UIS7862, Android 10)" if self.plat == "roco" else "HCT QCM6125"
    def __init__(self, scr, args):
        from . import protect, firmware
        self.scr = scr; self.args = args; self.protect = protect; self.relayout()
        self.pres = json.loads((B / "config/presets.json").read_text(encoding="utf8")); self.exp_ack = False; self.ovr_ack = False; self.picker = False; self.pcur = 0; self.ptop = 0
        c0 = Ctx(args.stock, args.out, args.debloat, args.patches, args.profile, args.pipeline)
        self.unit_brand = c0.prof.get("unit_brand", "XTRONS"); self.unit_dv = c0.prof.get("unit_device_version") or firmware.default_version(self.unit_brand)
        if not c0.prof.get("unit_brand"):          # no unit in a profile: preset brand/version from the already extracted stock (never from a selected zip)
            u = firmware.stock_unit(c0.stock)
            if u: self.unit_brand, self.unit_dv = u
        self.name = c0.prof["name"] if args.profile else "my-rom"; self.ack = set(c0.prof.get("acknowledge_critical", []))
        self.cur = {1: 0, 2: 0, 3: 0}; self.top = {1: 0, 2: 0}; self.filter = 0; self.rev_open = False; self.zips = []; self.zip_i = 0; self.zinfo = None
        self.msg = ""; self.msg_attr = None; self.step = 0; self.run = None; self.recheck = True; self.apks = []; self.ok_inputs = False; self.sizes = {}
        self.stock = c0.stock; self.rfilter = 0; self.apk_open = False; self.apps_open = True; self.zip = None
        self.reload_ctx(self.stock); self.sel = (self.default | set(self.c.prof["remove_extra"])) - set(self.c.prof["keep"]); self.ack = set(c0.prof.get("acknowledge_critical", []))
        try: curses.curs_set(0)
        except curses.error: pass          # terminal without cursor control
        scr.keypad(True); self.init_colors()

    # ---- colors / drawing primitives ----
    def init_colors(self):
        from . import theme
        self.P, self.selpair, self.pname = theme.build()
        self.P["bold"] |= curses.A_BOLD; self.scr.bkgd(" ", self.P["base"])
    def relayout(self):
        h, w = self.scr.getmaxyx(); self.g = Geo(h, w)
    def dims(self):
        """Content rectangle (rows, cols) inside frame and padding. Screens work in this rectangle only: (0, 0) is its top-left cell."""
        return self.g.ch, self.g.cw
    def rput(self, y, x, s, attr=0, xmax=None):
        """Raw (terminal-level) write, clipped to the columns <= xmax (default: the terminal)."""
        g = self.g; lim = (g.w - 2) if xmax is None else min(xmax, g.w - 2)
        if 0 <= y < g.h and 0 <= x <= lim:
            try: self.scr.addstr(y, x, s[: lim - x + 1], attr)
            except curses.error: pass
    def selmap(self, attr):
        pn = curses.pair_number(attr & curses.A_COLOR); role = self.pname.get(pn, "base")
        alt = self.selpair.get(role)
        if not self.selpair: return attr | curses.A_REVERSE          # monochrome / NO_COLOR: the selected row is drawn inverted
        return (attr & ~curses.A_COLOR) | alt if alt else attr
    def put(self, y, x, s, attr=0):
        """Content write in content coordinates, clipped hard to the content rectangle: nothing can reach padding, frame or footer. attr may carry SEL."""
        g = self.g
        if attr & SEL: attr = self.selmap(attr & ~SEL)
        if x < 0: s = s[-x:]; x = 0
        if 0 <= y < g.ch and x < g.cw and s:
            try: self.scr.addstr(g.cy0 + y, g.cx0 + x, s[: g.cw - x], attr)
            except curses.error: pass
    def band(self, y, text, attr, x=0):
        w = self.dims()[1]; self.put(y, x, text.ljust(w - x), attr)
    def rule(self, y, title="", attr=None):
        w = self.dims()[1]; attr = self.P["border"] if attr is None else attr
        t = ("─ " + title + " ") if title else ""
        self.put(y, 0, (t + "─" * (w - len(t))), attr)
    def chips(self, y, x, items):
        """items: list of (text, attr); drawn as ' text ' with a gap."""
        for t, a in items:
            self.put(y, x, " " + t + " ", a); x += len(t) + 3
        return x
    def scrollbar(self, y0, n, total, top, shown, x=None):
        """Scrollbar in column x (default: the inner right edge)."""
        if total <= shown: return
        col = self.dims()[1] - 1 if x is None else x
        thumb = max(1, n * shown // total); pos = (n - thumb) * top // max(1, total - shown)
        for i in range(n): self.put(y0 + i, col, "█" if pos <= i < pos + thumb else "│", self.P["border"] if not pos <= i < pos + thumb else self.P["accent"])
    MSG_TTL = 5.0          # seconds an OK / info message stays; warnings and errors stay until the next key
    msg_t = 0.0; msg_sticky = False; hints_full = ""
    def flash(self, text, attr=None, sticky=None):
        """Message line. A repeated identical message keeps its age; sticky=True: a standing status (e.g. 'Ready'), never timed out."""
        if text != self.msg or attr != self.msg_attr: self.msg_t = time.monotonic(); self.msg_sticky = bool(sticky)
        elif sticky is not None: self.msg_sticky = sticky
        self.msg = text; self.msg_attr = attr
    def msg_kind(self):
        """'ok' / 'err' / 'warn' / '' (info) of the current message: the kind travels with the attribute object (theme.Attr), None = warning."""
        return "warn" if self.msg_attr is None else {"ok": "ok", "err": "err", "warn": "warn"}.get(getattr(self.msg_attr, "kind", ""), "")
    def msg_expire(self):
        """Idle tick: OK / info messages leave after MSG_TTL seconds. -> True when the line changed."""
        if self.msg and not self.msg_sticky and self.msg_kind() in ("ok", "") and time.monotonic() - self.msg_t > self.MSG_TTL:
            self.msg = ""; self.msg_attr = None; return True
        return False
    def msg_on_key(self):
        """A key press acknowledges a warning or an error."""
        if self.msg and not self.msg_sticky and self.msg_kind() in ("err", "warn"): self.msg = ""; self.msg_attr = None
    def frame(self, hints):
        """Product line, wizard navigation, panel frame, message line and footer, all from Geo."""
        g = self.g; self.scr.erase(); P = self.P; L, R = g.left, g.right
        # product line: product (white, bold) + dim subtitle + dim domain; hidden by priority: subtitle first, then domain. Nothing wraps or is truncated.
        prod = "AHU-StockMod v%s" % __version__; sub = getattr(self, "product_sub", "HCT QCM6125"); dom = "www.obscurenexus.com"
        self.rput(g.product_y, L, " " * g.avail, P["bar"], R); self.rput(g.product_y, L, prod, P["title"], R)
        if g.avail >= len(prod) + 3 + len(sub) + 3 + len(dom): self.rput(g.product_y, L + len(prod) + 3, sub, P["bar"], R)
        if g.avail >= len(prod) + 3 + len(dom): self.rput(g.product_y, R - len(dom) + 1, dom, P["bar"], R)
        # wizard navigation (GAP_NAV blank rows below the product line) + step counter on the right edge
        steps = getattr(self, "step_names", STEPS); r = "Step %d of %d" % (self.step + 1, len(steps)); navw = sum(len(st) + 5 for st in steps)
        self.rput(g.nav_y, R - len(r) + 1, r, P["bold"] | curses.A_BOLD, R)
        x = L
        for i, st in enumerate(steps):
            if navw + 2 + len(r) > g.avail and i != self.step: continue          # too narrow for the full navigation: show only the active step
            if i == self.step: self.rput(g.nav_y, x, " %d %s " % (i + 1, st), P["tab"], R); x += len(st) + 5
            elif i < self.step: self.rput(g.nav_y, x, " ✓", P["ok"], R); self.rput(g.nav_y, x + 2, " %s " % st, P["base"], R); x += len(st) + 5
            else: self.rput(g.nav_y, x, " %d %s " % (i + 1, st), P["dim"], R); x += len(st) + 5
        # main panel frame
        B_ = P["border"]
        if g.bottom > g.top:
            self.rput(g.top, L, "╭" + "─" * (g.avail - 2) + "╮", B_, R)
            for y in range(g.top + 1, g.bottom): self.rput(y, L, "│", B_, R); self.rput(y, R, "│", B_, R)
            self.rput(g.bottom, L, "╰" + "─" * (g.avail - 2) + "╯", B_, R)
        # footer: message line, key bar
        glyph = {"ok": OK + " ", "err": ERR + " ", "warn": WARN + " "}.get(self.msg_kind(), "") if self.msg else ""          # not colour alone: the kind is also a symbol
        self.rput(g.msg_y, L, (glyph + self.msg)[: g.avail], self.msg_attr if self.msg_attr is not None else P["warn"], R)
        self.hints_full = hints; self.key_bar(hints)
    KEEP_KEYS = ("Enter", "p", "q", "Esc", "?")          # primary action, back, quit: never dropped when the key bar is too narrow
    def key_bar(self, hints, help=True):
        """Footer key bar. Too narrow: whole entries are dropped from the right (never inside a label); Enter / p / q / Esc stay."""
        g = self.g; P = self.P; items = [(k, l.strip()) for k, l in re.findall(r"\[([^\]]+)\]\s*([^\[]*)", hints)]
        self.rput(g.key_y, g.left, " " * g.avail, P["bar"], g.right)
        if not items: self.rput(g.key_y, g.left, " " + hints[: g.avail - 1], P["bar"], g.right); return           # plain status text, e.g. while a build runs
        if help: items.append(("?", "help"))
        width = lambda it: len(it[0]) + 2 + len(it[1]) + 3
        while sum(width(it) for it in items) > g.avail:
            drop = next((i for i in range(len(items) - 1, -1, -1) if items[i][0] not in self.KEEP_KEYS), None)
            if drop is None: break
            items.pop(drop)
        x = g.left
        for k, label in items:
            self.rput(g.key_y, x, " " + k + " ", P["key"], g.right); x += len(k) + 2
            lab = " " + label + "  "; self.rput(g.key_y, x, lab, P["bar"], g.right); x += len(lab)
    def too_small(self):
        """Terminal too small for the panel: say so on the first row; nothing else is drawn."""
        self.scr.erase(); self.rput(0, 0, "Terminal too small (%dx%d) - enlarge it, or press q." % (self.g.w, self.g.h), self.P["warn"])
    def prompt(self, label, default=""):
        """Input line in the footer message row (same left/right edges as the footer)."""
        g = self.g; s = default; self.scr.timeout(-1)
        try:
            while True:
                self.rput(g.msg_y, g.left, " " * g.avail, self.P["base"], g.right); self.rput(g.msg_y, g.left, (label + " " + s + "▌")[-g.avail:], self.P["focus"] | curses.A_BOLD, g.right); self.scr.refresh()
                k = self.scr.getch()
                if k in (10, 13, curses.KEY_ENTER): return s.strip()
                if k == 27: return None
                if k in (curses.KEY_BACKSPACE, 127, 8): s = s[:-1]
                elif 32 <= k < 0x110000 and k != curses.KEY_RESIZE: s += chr(k)
        finally: self.scr.timeout(300)
    def confirm(self, text, attr=None):
        g = self.g; self.rput(g.msg_y, g.left, " " * g.avail, self.P["base"], g.right); self.rput(g.msg_y, g.left, (text + "  [y/N]")[: g.avail], attr or self.P["warn"] | curses.A_BOLD, g.right)
        self.key_bar("[y] yes, go ahead  [n] cancel  [Esc] cancel", help=False); self.scr.refresh()          # the normal key bar is replaced while a question is open
        self.scr.timeout(-1)
        try: return self.scr.getch() in (ord("y"), ord("Y"))
        finally: self.scr.timeout(300)
    def help_view(self):
        """[?]: the keys of the current page as the key bar lists them, in a box that scrolls when it does not fit (the bar drops entries when narrow).
        Up/Down/PgUp/PgDn scroll, any other key closes."""
        g = self.g; P = self.P; items = [(k, l.strip()) for k, l in re.findall(r"\[([^\]]+)\]\s*([^\[]*)", self.hints_full)]
        rows = items or [("", "No keys are active right now.")]
        kw = max(len(k) for k, _ in rows); wd = min(g.avail - 4, max(36, kw + 8 + max(len(l) for _, l in rows))); tw = max(8, wd - 6 - kw)          # text width of a label
        lines = []
        for k, l in rows:
            parts = textwrap.wrap(l, tw) or [""]
            lines += [(k if j == 0 else "", t) for j, t in enumerate(parts)]
        ht = max(5, min(len(lines) + 3, g.bottom - g.top)); cap = ht - 3; off = 0
        x0 = g.left + (g.avail - wd) // 2; y0 = g.top + 1; B_ = P["border"]; self.scr.timeout(-1)
        try:
            while True:
                more = len(lines) > cap; off = max(0, min(off, len(lines) - cap))
                for y in range(ht): self.rput(y0 + y, x0, " " * wd, P["base"], x0 + wd)
                self.rput(y0, x0, "╭" + "─" * (wd - 2) + "╮", B_, x0 + wd); self.rput(y0 + ht - 1, x0, "╰" + "─" * (wd - 2) + "╯", B_, x0 + wd)
                for y in range(1, ht - 1): self.rput(y0 + y, x0, "│", B_, x0 + wd); self.rput(y0 + y, x0 + wd - 1, "│", B_, x0 + wd)
                self.rput(y0, x0 + 2, " Keys on this page ", P["accent"] | curses.A_BOLD, x0 + wd)
                for i, (k, l) in enumerate(lines[off: off + cap]):
                    if k: self.rput(y0 + 1 + i, x0 + 2, " " + k + " ", P["key"], x0 + wd - 2)
                    self.rput(y0 + 1 + i, x0 + 4 + kw + 2, l, P["base"], x0 + wd - 2)
                foot = ("%d-%d/%d  ↑↓ more" % (off + 1, min(off + cap, len(lines)), len(lines))) if more else "any key closes"
                self.rput(y0 + ht - 2, x0 + 2, foot, P["dim"], x0 + wd - 2); self.scr.refresh()
                k = self.scr.getch()
                if more and k in (curses.KEY_DOWN, curses.KEY_UP, curses.KEY_NPAGE, curses.KEY_PPAGE):
                    off += {curses.KEY_DOWN: 1, curses.KEY_UP: -1, curses.KEY_NPAGE: cap, curses.KEY_PPAGE: -cap}[k]; continue
                return
        finally: self.scr.timeout(300)
    def licenses_line(self):
        from . import licenses
        return licenses.summary() + "   [l] details"
    def licenses_view(self):
        """Full-screen, scrollable license status (config/licenses.json). [↑↓/PgUp/PgDn] scroll, [Esc]/[q] back."""
        from . import licenses
        off = 0; self.scr.timeout(-1)
        try:
            while True:
                self.relayout()
                if not self.g.ok: self.too_small()
                else:
                    h, w = self.dims(); L = licenses.lines(w); room = max(1, h - 1); off = max(0, min(off, max(0, len(L) - room)))
                    self.frame("[↑↓] scroll  [PgUp/PgDn] page  [Esc] back")
                    role = {"head": self.P["accent"] | curses.A_BOLD, "ok": self.P["ok"], "warn": self.P["warn"] | curses.A_BOLD, "err": self.P["err"] | curses.A_BOLD, "dim": self.P["dim"], "base": self.P["base"]}
                    for j, (t, r) in enumerate(L[off:off + room]): self.put(j, 0, t[: w - 2], role.get(r, self.P["base"]))
                    self.scrollbar(0, room, len(L), off, room)
                    self.put(h - 1, 0, licenses.summary(), self.P["dim"])
                self.scr.refresh(); k = self.scr.getch()
                if k in (27, ord("q"), ord("l"), ord("b")): return
                if k == curses.KEY_DOWN: off += 1
                elif k == curses.KEY_UP: off -= 1
                elif k == curses.KEY_NPAGE: off += max(1, self.dims()[0] - 3)
                elif k == curses.KEY_PPAGE: off -= max(1, self.dims()[0] - 3)
        finally: self.scr.timeout(300)
    def clean_dialog(self):
        """Startpage action: delete the helper-file cache / temporary files / saved profiles (each asked separately). Stock folders, build output and the K706 key vault are never touched."""
        from . import clean
        ts = clean.targets()
        if not ts: return self.flash("Nothing to clean: no cache, no temporary files, no saved profiles.", self.P["ok"])
        done = []; quit_after = False
        for t in ts:
            if not self.confirm("Delete %s, %s?  %s" % (t["title"], clean.fmt(t["size"]), t["note"]), self.P["warn"] | curses.A_BOLD): continue
            try: clean.remove(t); done.append(t["id"]); quit_after |= t["exits"]
            except SystemExit as e: return self.flash(str(e), self.P["err"])
        if not done: return self.flash("Nothing deleted.")
        if quit_after: self.quit_msg = "Cache deleted (%s). It is rebuilt from the .pyz at the next start." % ", ".join(done); self.want_quit = True
        else: self.flash("Deleted: %s. Stock folders, build output and keys were not touched." % ", ".join(done), self.P["ok"])
    def status_line(self, y, ok, text, detail="", x=0):
        """ ✓ text   detail   (icon colored)"""
        P = self.P; icon, a = {True: (OK, P["ok"]), False: (ERR, P["err"]), None: (WAIT, P["warn"])}[ok]
        self.put(y, x, icon, a); self.put(y, x + 2, text, 0 if ok else a)
        if detail: self.put(y, x + 3 + len(text), detail, P["dim"])

    # ---- shared layout helpers ----
    def short(self, p, n=48):
        s = str(p); hm = str(Path.home())
        if s.startswith(hm): s = "~" + s[len(hm):]
        return s if len(s) <= n else "…" + s[-(n - 1):]
    def section(self, y, title, extra=""):
        P = self.P; w = self.dims()[1]
        self.put(y, 0, title, P["accent"] | curses.A_BOLD)
        if extra: self.put(y, 1 + len(title), extra, P["dim"])
        x0 = 2 + len(title) + len(extra)
        self.put(y, x0, "─" * max(0, w - x0), P["border"])
    def kv(self, y, label, value, attr=None, lw=16, x=0):
        self.put(y, x, label.ljust(lw), self.P["dim"]); self.put(y, x + lw, value, self.P["base"] if attr is None else attr)
    def kvw(self, y, label, value, attr=None, lw=16, x=0):
        """kv with the value wrapped to the free width (nothing is cut). Returns the next free row."""
        w = self.dims()[1]; lines = textwrap.wrap(value, max(24, w - x - lw)) or [""]
        for j, l in enumerate(lines): self.kv(y + j, label if j == 0 else "", l, attr, lw, x)
        return y + len(lines)
    def draw_box(self, x, y, wd, ht, title=""):
        P = self.P; b = P["border"]
        self.put(y, x, "╭" + "─" * (wd - 2) + "╮", b)
        for j in range(1, ht - 1): self.put(y + j, x, "│", b); self.put(y + j, x + wd - 1, "│", b)
        self.put(y + ht - 1, x, "╰" + "─" * (wd - 2) + "╯", b)
        if title: self.put(y, x + 2, " " + title[: wd - 6] + " ", P["accent"] | curses.A_BOLD)
    def draw_fields(self, x, y, wd, maxy, fields, lw=11):
        P = self.P; lw = max(lw, max((len(f[0]) for f in fields), default=0) + 2)      # label column: two cells of air to the value
        for lab, val, a in fields:
            lines = textwrap.wrap(val, max(10, wd - lw)) or [""]
            for j, l in enumerate(lines):
                if y > maxy: return
                if j == 0: self.put(y, x, lab.ljust(lw), P["dim"])
                self.put(y, x + lw, l, a); y += 1
    def draw(self):
        self.relayout()
        if not self.g.ok: return self.too_small()
        if self.plat == "roco" and self.step > 0: return self.roco_draw()
        [self.screen_inputs, self.screen_debloat, self.screen_patches, self.screen_build][self.step]()

    def loop(self):
        self.scr.timeout(300)
        dirty = True
        while True:
            if dirty: self.draw(); self.scr.refresh()
            k = self.scr.getch()
            busy = lambda: bool(self.run and not self.run["done"]) or bool(getattr(self, "rrun", None) and not self.rrun["done"])
            if k == -1:
                expired = self.msg_expire(); dirty = busy() or getattr(self, "_was_running", False) or expired; self._was_running = busy(); continue       # idle tick: redraw only while a build runs (and once after it ends)
            dirty = True
            if getattr(self, "want_quit", False): return
            if k == curses.KEY_RESIZE: continue
            if not self.g.ok and k != ord("q"): continue          # terminal too small: only q works
            self.msg_on_key()
            if k == ord("?"): self.help_view(); continue
            if self.plat == "roco":
                if self.roco_key(k) or getattr(self, "want_quit", False): return
                continue
            if self.step == 1 and self.picker: self.picker_keys(k); continue
            if k == ord("q"):
                if self.run and not self.run["done"]: continue
                if self.step == 3 or self.confirm("Quit? (an unsaved selection is lost)"): return
                continue
            [self.input_keys, self.debloat_keys, self.patch_keys, self.build_keys][self.step](k)
            if getattr(self, "want_quit", False): return


def run(args):
    import sys
    if not sys.stdin.isatty() or not sys.stdout.isatty(): raise SystemExit("The TUI needs a terminal (stdin/stdout are not a TTY). Use a command, e.g. 'plan' or 'build'.")
    if os.environ.get("TERM", "") in ("", "dumb"): raise SystemExit("TERM=%r does not support the TUI. Use a real terminal (e.g. TERM=xterm-256color) or a command such as 'plan' or 'build'." % os.environ.get("TERM", ""))
    locale.setlocale(locale.LC_ALL, "")
    if os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit") and os.environ.get("QCM_COLORS") != "256" and any(Path(d, "x", "xterm-direct").exists() or Path(d, "78", "xterm-direct").exists() for d in ("/usr/share/terminfo", "/lib/terminfo", "/etc/terminfo", str(Path.home() / ".terminfo"), "/usr/lib/terminfo")):
        os.environ["TERM"] = "xterm-direct"          # exact theme colours; set QCM_COLORS=256 to force the 256-colour approximation
    holder = {}
    def go(scr):
        try:
            app = App(scr, args); holder["app"] = app; app.loop()
        except KeyboardInterrupt: pass
    curses.wrapper(go)
    if getattr(holder.get("app"), "quit_msg", None): print(holder["app"].quit_msg)
    return 0
