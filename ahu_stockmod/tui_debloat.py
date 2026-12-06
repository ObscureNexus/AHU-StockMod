# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Step 2 of the TUI: app list, filters and package lists."""
from .tui_base import *


class DebloatMixin:
    def rk_of(self, it): return self.meta.get(it["name"], "?/?").split("/")[-1]
    def view(self):
        f = FILTERS[self.filter]; rf = RFILTERS[self.rfilter]
        items = sorted((i for i in self.deb if (f == "all" or i["stage"] == f) and (rf == "all" or self.rk_of(i) == rf)), key=lambda i: (STAGE_ORDER[i["stage"]], i["name"].lower()))
        rows, pos, last = [], [], None
        for it in items:
            if it["stage"] != last:
                grp = [x for x in items if x["stage"] == it["stage"]]
                if rows: rows.append(("gap",))
                rows.append(("hdr", it["stage"], len(grp), [x["id"] for x in grp if x["id"] in self.sel])); last = it["stage"]
            pos.append(len(rows)); rows.append(("item", it))
        return items, rows, pos
    def visible(self): return self.view()[0]
    def freed(self, ids): return sum(self.sizes.get(i, 0) for i in ids)
    def mb(self, n): return "%.0f MB" % (n / 2**20)
    def dfields(self, it, merged):
        P = self.P; n = it["name"]; rk = self.rk_of(it); on = it["id"] in self.sel; lvl = self.protect.level(n, self.prot); sz = self.sizes.get(it["id"])
        from . import sizes as _sz
        state = "[−] REMOVE" if on else ("[■] KEEP (required)" if rk == "U" or lvl == "critical" else "[✓] KEEP")
        rattr = {"R": P["dim"], "A": P["base"], "E": P["err"], "U": P["bold"]}.get(rk, P["dim"])
        F = ([("Name", n, P["bold"])] if len(n) > NAME_CAP else []) + [("About", self.info.get(n, "no description"), P["base"]), ("Location", "%s/%s/%s" % (it["partition"], it["dir"], n), P["dim"])]
        if merged: F.append(("Status", "Stage %s · %s · %s · %s" % (it["stage"], RISK_WORD.get(rk, "UNRATED"), state.split("  ")[0], _sz.fmt(sz).strip() if sz is not None else "size n/a"), rattr))
        else:
            F += [("Stage", "%s  %s" % (it["stage"], STAGE_TXT[it["stage"]]), P["base"]), ("Risk", RISK_SHORT.get(rk, "UNRATED"), rattr),
                  ("State", "[−] REMOVE" if on else ("[■] KEEP (required)" if rk == "U" or lvl == "critical" else "[✓] KEEP"), P["accent"] if on else P["base"]),
                  ("Default", ("remove" if it["id"] in self.default else "keep") + ("  (changed)" if on != (it["id"] in self.default) else ""), P["dim"]),
                  ("Size", _sz.fmt(sz).strip() if sz is not None else "n/a", P["base"])]
        note = self.protect.note(n, self.prot); hw = self.protect.hardware(n, self.prot); dp = self.protect.dependency(n, self.prot)
        if note: F.append(("Impact", note, P["err"] if note.startswith(("CRITICAL", "LAUNCHER")) else P["base"]))
        if hw: F.append(("Hardware", hw, P["base"]))
        if dp: F.append(("Depends", dp, P["base"]))
        return F
    def screen_debloat(self):
        P = self.P; h, w = self.dims()
        if self.picker: return self.screen_picker()
        self.frame("[↑↓] move  [Space] toggle  [Tab] stage  [f] risk  [l] lists  [r] reset  [Enter] next  [p] back  [q] quit")
        items, rows, pos = self.view(); pr = self.ev(); n_rem = len(self.sel)
        wide = w >= 120; dw = 48; lw = w - dw - 1 if wide else w         # list columns 0..lw-1 (scrollbar in lw-1); detail box = the remaining columns up to the right edge
        # summary
        x = 0
        warn_n = len(pr["blocked"]) + len(pr["warnings"])
        for t, a in (("REMOVE %d" % n_rem, P["accent"] | curses.A_BOLD), ("KEEP %d" % (len(self.deb) - n_rem), P["base"]), (("SAVES ~%s" % self.mb(self.freed(self.sel))) if self.sizes else "SAVES n/a", P["info"]),
                     ("WARNINGS %d" % warn_n, P["warn"] | curses.A_BOLD if warn_n else P["dim"]), ("DEFAULT REMOVE %d" % len(self.default), P["dim"])):
            self.put(0, x, t, a); x += len(t) + 4
        leg = "[−] remove   [✓] keep   [■] required"
        if x - 4 + 3 + len(leg) <= w: self.put(0, w - len(leg), leg, P["dim"])      # same row as the key figures, right aligned to the inner edge
        for yy, lab, names, cur, keyhint in ((2, "STAGE", FILTERS, self.filter, "Tab"), (3, "RISK", [RISK_FILTER_TXT[r] for r in RFILTERS], self.rfilter, "f")):
            self.put(yy, 0, lab.ljust(7), P["dim"]); x = 7
            for i, f in enumerate(names):
                lab2 = f.upper() if lab == "STAGE" else f
                self.put(yy, x, " " + lab2 + " ", P["tab"] if i == cur else P["dim"]); x += len(lab2) + 3
            self.put(yy, x + 1, "[%s]" % keyhint, P["dim"])
        # table geometry
        top0 = 6; nrows = max(3, (h - top0) if wide else (h - top0 - 6))      # list and detail panel both end on the last content row h-1
        avail = lw - 1; cn = 5; longest = min(NAME_CAP, max((len(i["name"]) for i in self.deb), default=16)); fixed = 1 + 9 + 10 + 9 + 7          # FLAG, RISK, SIZE stay compact; the NAME column takes the width that is left (the counter shares the SIZE header row)
        nm = max(16, min(longest, avail - cn - fixed)); show_desc = (not wide) and avail - cn - fixed - longest >= 20
        if show_desc: nm = longest
        cf = cn + nm + 1; cr = cf + 9; cs = cr + 10; cd = cs + 10
        self.put(top0 - 1, 0, " " * lw, P["hdr"])
        for cx, t in ((1, "   "), (cn, "NAME"), (cf, "FLAG"), (cr, "RISK"), (cs, "     SIZE")) + (((cd, "DESCRIPTION"),) if show_desc else ()): self.put(top0 - 1, cx, t, P["hdr"] | curses.A_BOLD)
        cur = self.cur[1] = max(0, min(self.cur[1], len(items) - 1)); top = self.top[1]
        tgt = pos[cur] - 1 if pos and pos[cur] > 0 and rows[pos[cur] - 1][0] == "hdr" else (pos[cur] if pos else 0)
        if tgt < top: top = tgt
        if pos and pos[cur] >= top + nrows: top = pos[cur] - nrows + 1
        top = self.top[1] = max(0, min(top, max(0, len(rows) - nrows)))
        from . import sizes as _sz
        for r in range(nrows):
            i = top + r
            if i >= len(rows): break
            row = rows[i]; y = top0 + r
            if row[0] == "gap": continue
            if row[0] == "hdr":
                st, tot, mk = row[1], row[2], row[3]
                self.put(y, 0, "%s  %s" % (st, STAGE_TXT[st]), P["accent"] | curses.A_BOLD)
                self.put(y, 3 + len(st) + len(STAGE_TXT[st]), "·  %d apps, %d to remove%s" % (tot, len(mk), (" (%s)" % self.mb(self.freed(mk))) if self.sizes and mk else ""), P["dim"]); continue
            it = row[1]; on = it["id"] in self.sel; lvl = self.protect.level(it["name"], self.prot); is_cur = (items[cur] is it); base = SEL if is_cur else 0; rk = self.rk_of(it)
            if is_cur: self.put(y, 0, " " * (lw - 1), base)
            self.put(y, 0, "▶" if is_cur else " ", P["focus"] | curses.A_BOLD)
            if on: mk_, ma = "[−]", P["accent"] | curses.A_BOLD
            elif rk == "U" or lvl == "critical": mk_, ma = "[■]", P["bold"]
            else: mk_, ma = "[✓]", P["dim"]
            self.put(y, 1, mk_, ma | base)
            self.put(y, cn, it["name"] if len(it["name"]) <= nm else it["name"][: nm - 1] + "~", base | (P["base"] if not is_cur else 0) | curses.A_BOLD)
            if lvl == "critical": self.put(y, cf, "CONFIRM", P["warn"] | base | curses.A_BOLD)
            elif lvl == "important": self.put(y, cf, "ALT", P["accent"] | base)
            word = RISK_WORD.get(rk, "-")
            if rk == "R" and all(self.rk_of(x_) == "R" for x_ in items if x_["stage"] == it["stage"]): word = "safe"
            self.put(y, cr, word, ({"R": P["dim"], "A": P["base"], "E": P["err"], "U": P["bold"]}.get(rk, P["dim"])) | base | (curses.A_BOLD if rk in "EU" else 0))
            self.put(y, cs, _sz.fmt(self.sizes.get(it["id"]) if self.sizes else None).rjust(9), P["dim"] | base)
            if show_desc: self.put(y, cd, self.info.get(it["name"], "")[: max(0, avail - cd)], P["base"] | base)
        self.scrollbar(top0, nrows, len(rows), top, nrows, lw - 1)
        cnt = "%d/%d" % (cur + 1, len(items)); self.put(top0 - 1, lw - len(cnt), cnt, P["hdr"])
        if not items: self.put(top0, 1, "No app matches this filter - [Tab] changes the stage, [f] the risk.", P["dim"]); return          # empty state: say what to do
        it = items[cur]
        if wide:
            self.draw_box(lw + 1, top0 - 1, dw, nrows + 1, it["name"])
            self.draw_fields(lw + 3, top0, dw - 4, top0 + nrows - 2, self.dfields(it, False), 10)
        else:
            yb = top0 + nrows; self.section(yb, it["name"])
            self.draw_fields(0, yb + 1, w, h - 1, self.dfields(it, True), 9)
    # ---- package lists (presets) ----
    def preset_items(self, ps):
        risks = ps.get("risks") or ["R", "A", "E"]; cats = ps.get("cats")
        out = []
        for it in self.deb:
            if ps.get("hw"):
                if it["name"] in self.protect.hardware_names(self.prot): out.append(it)
                continue
            m = self.meta.get(it["name"])
            if not m: continue
            cat, rk = m.split("/")
            if rk in risks and (cats is None or cat in cats): out.append(it)
        return out
    def preset_name(self, ps):
        """List name in the same risk language as the main list: a pure risk list is shown as 'SAFE — Recommended' (word and level come from RISK_WORD / RISK_TXT)."""
        r = ps.get("risks")
        if r and len(r) == 1 and r[0] in RISK_WORD: return "%s — %s" % (RISK_WORD[r[0]], RISK_TXT[r[0]].split(":")[0].capitalize())
        return ps["name"]
    def markable(self, its):
        """Apps of a list that a preset really marks: required (U) and critical protected apps are skipped."""
        return [it for it in its if self.meta[it["name"]].split("/")[-1] != "U" and self.protect.level(it["name"], self.prot) != "critical"]
    def preset_rows(self):
        rows, last = [], None
        for ps in self.pres["presets"]:
            if ps["group"] != last: rows.append(("hdr", ps["group"])); last = ps["group"]
            rows.append(("ps", ps))
        return rows
    def screen_picker(self):
        P = self.P; h, w = self.dims(); rows = self.preset_rows(); nrows = max(3, min(len(rows), h - 10))      # header at 2, list from 3, then one blank row, rule and 5 detail rows directly below the list
        self.frame("[↑/↓] select  [m] mark for removal  [k] keep (unmark)  [Esc] back to the list")
        self.chips(0, 0, [("PACKAGE LISTS", P["tab"]), ("mark or unmark many apps at once; required and protected apps are skipped", P["dim"])])
        self.put(2, 0, " " * w, P["hdr"])
        for cx, t in ((2, "TO REMOVE"), (14, "LIST"), (w - 7, "TOTAL")): self.put(2, cx, t, P["hdr"] | curses.A_BOLD)
        ps_rows = [i for i, r in enumerate(rows) if r[0] == "ps"]
        self.pcur = max(0, min(self.pcur, len(ps_rows) - 1)); cr = ps_rows[self.pcur]
        top = self.ptop
        tgt = cr - 1 if rows[cr - 1][0] == "hdr" else cr
        if tgt < top: top = tgt
        if cr >= top + nrows: top = cr - nrows + 1
        top = self.ptop = max(0, top)
        for r in range(nrows):
            i = top + r
            if i >= len(rows): break
            y = 3 + r; row = rows[i]
            if row[0] == "hdr": self.band(y, row[1].upper(), P["gD"] | curses.A_BOLD); continue
            ps = row[1]; its = self.preset_items(ps); mk = sum(1 for x in its if x["id"] in self.sel); is_cur = i == cr; base = SEL if is_cur else 0
            if is_cur: self.put(y, 0, " " * (w - 1), base)
            self.put(y, 0, "▶" if is_cur else " ", P["focus"] | curses.A_BOLD)
            st, a = "%d/%d" % (mk, len(its)), (P["accent"] if its and mk == len(its) else (P["base"] if mk else P["dim"]))
            nm_ = self.preset_name(ps); skipped = len(its) - len(self.markable(its))
            self.put(y, 2, st.rjust(7), a | base | curses.A_BOLD); self.put(y, 14, nm_, base | curses.A_BOLD)
            if skipped and not ps.get("keep_only"): self.put(y, 14 + len(nm_) + 2, "· %d protected, skipped" % skipped, P["dim"] | base)
            self.put(y, w - 7, str(len(its)).rjust(5), base | P["dim"])
        self.scrollbar(3, nrows, len(rows), top, nrows)
        ps = rows[cr][1]; its = self.preset_items(ps); yb = 3 + nrows + 1
        self.rule(yb, self.preset_name(ps), P["info"])
        for j, line in enumerate(textwrap.wrap(ps["description"], w)[:2]): self.put(yb + 1 + j, 0, line)
        cnt = {k: sum(1 for x in its if self.meta[x["name"]].endswith("/" + k)) for k in "RAEU"}
        self.put(yb + 3, 0, "risk mix:", P["dim"]); x = 10
        for k, a in (("R", "ok"), ("A", "info"), ("E", "warn"), ("U", "err")): t = "%s %d" % (RISK_WORD[k], cnt[k]); self.put(yb + 3, x, t, P[a] | curses.A_BOLD); x += len(t) + 3
        sample = ", ".join(i["name"] for i in its[:6]) + (" ..." if len(its) > 6 else "")
        self.put(yb + 4, 0, "apps: " + sample, P["dim"])
        if ps.get("keep_only"): self.put(yb + 5, 0, "This list is never marked for removal - [k] restores these apps to 'keep'.", P["warn"])
    def picker_keys(self, k):
        rows = self.preset_rows(); ps_rows = [r[1] for r in rows if r[0] == "ps"]; n = len(ps_rows)
        if k == curses.KEY_DOWN: self.pcur = min(self.pcur + 1, n - 1)
        elif k == curses.KEY_UP: self.pcur = max(self.pcur - 1, 0)
        elif k in (27, ord("l"), ord("q"), curses.KEY_LEFT, ord("p")): self.picker = False; self.flash("")
        elif k == ord("k"):
            ps = ps_rows[self.pcur]; its = self.preset_items(ps); before = len(self.sel)
            for it in its: self.sel.discard(it["id"])
            self.flash("%s: %d apps set to keep." % (self.preset_name(ps), before - len(self.sel)), self.P["ok"])
        elif k in (ord("m"), 10, 13, curses.KEY_ENTER):
            ps = ps_rows[self.pcur]
            if ps.get("keep_only"): self.flash("This list is never marked for removal.", self.P["err"]); return
            its = [it for it in self.preset_items(ps) if self.meta[it["name"]].split("/")[-1] != "U"]
            skipped = [it["name"] for it in its if self.protect.level(it["name"], self.prot) == "critical"]
            its = [it for it in its if it["name"] not in skipped]
            risky = [it for it in its if self.meta[it["name"]].endswith("/E")]; imp = [it for it in its if self.protect.level(it["name"], self.prot) == "important"]
            msg = "Mark %d apps from '%s' for removal?" % (len(its), self.preset_name(ps))
            if risky: msg += " %d are expert-rated." % len(risky)
            if imp: msg += " %d need an alternative." % len(imp)
            if (risky or imp or ps["id"].startswith("uad-")) and not self.confirm(msg): return
            before = len(self.sel)
            for it in its: self.sel.add(it["id"])
            self.flash("%s: %d newly marked%s." % (self.preset_name(ps), len(self.sel) - before, (", %d critical skipped" % len(skipped)) if skipped else ""), self.P["ok"])
    def debloat_keys(self, k):
        items = self.visible(); n = len(items)
        if k == ord("l"): self.picker = True; self.flash(""); return
        if k in (curses.KEY_DOWN, ord("j")): self.cur[1] = min(self.cur[1] + 1, n - 1)
        elif k in (curses.KEY_UP, ord("k")): self.cur[1] = max(self.cur[1] - 1, 0)
        elif k == curses.KEY_NPAGE: self.cur[1] = min(self.cur[1] + 15, n - 1)
        elif k == curses.KEY_PPAGE: self.cur[1] = max(self.cur[1] - 15, 0)
        elif k == curses.KEY_HOME: self.cur[1] = 0
        elif k == curses.KEY_END: self.cur[1] = n - 1
        elif k in (9, curses.KEY_BTAB):
            self.filter = (self.filter + (1 if k == 9 else -1)) % len(FILTERS); self.cur[1] = 0; self.top[1] = 0
        elif k == ord("f"): self.rfilter = (self.rfilter + 1) % len(RFILTERS); self.cur[1] = 0; self.top[1] = 0
        elif k == ord(" ") and n:
            it = items[self.cur[1]]      # no prompt: CRIT/IMP flags, the detail panel and the review step carry the warnings
            if it["id"] in self.sel: self.sel.discard(it["id"])
            else: self.sel.add(it["id"])
        elif k in (ord("+"), ord("-")):
            add = k == ord("+")
            if add and any(i["stage"] in ("C", "D") or self.protect.level(i["name"], self.prot) for i in items) and not self.confirm("This includes stage C/D or protected apps. Mark all anyway?", self.P["err"]): return
            for it in items: (self.sel.add if add else self.sel.discard)(it["id"])
        elif k == ord("r"):
            if self.confirm("Reset the selection to the default (v2c)?"): self.sel = set(self.default)
        elif k in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT, ord("n")): self.step = 2; self.flash("")
        elif k in (ord("p"), curses.KEY_LEFT, 27): self.step = 0; self.flash("")
