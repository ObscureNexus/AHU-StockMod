# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Step 3 of the TUI: patches and user apps."""
from .tui_base import *


class PatchesMixin:
    PATCH_INFO = {"launcher3qs": "Two-row grid in the Recents/overview screen instead of one big card. 'focus' also turns off the focus-follows-pointer behaviour. 'grid_clearall' adds the HCT close-all button, which the grid mode otherwise hides; 'grid_nofocus_clearall' also removes the big main tile (default, not yet tested on the device).",
                  "overview_scale_overlay": "Overlay that shrinks the overview cards (static = fixed 0.45 scale, dyn = scale computed from the screen size).",
                  "split_screen_overlay": "Framework overlay that switches on the HCT split-screen gate (config_hct_supportsMultiWindow). Stock turns it on only for a 1024x600 display, so on other panels the Recents long-press split and the split button are off. 'gate_nonresizable' also lets non-resizable apps into split-screen. Experimental: not tested on a device.",
                  "systemui_overlay": "SystemUI overlay for the car: 'clock' = larger status-bar clock (22sp instead of 14sp); 'qs_large' = bigger Quick Settings tiles (3 columns, 96dp high, 18sp text instead of 4 columns, 67dp, 14sp); 'qs_large_clock' = both. Experimental: not tested on a device.",
                  "recents_spacing_overlay": "Recents spacing overlay: 'roomy' = more air and bigger touch targets (row/side margin 24dp, task margin 16dp, page spacing 32dp, action bar and close-all icon 64dp); 'tight' = more room for the cards. Experimental: not tested on a device.",
                  "statusbar_extras": "Status-bar additions (HCT SystemUI): the clock with weekday ('day_time', e.g. Sat 14:05) or weekday and date ('date_time'), and/or a network-traffic readout (down/up per second) right of the clock ('netspeed'; combined: day_time_netspeed, date_time_netspeed). Changes the stock SystemUI APK (only for the exact build it was made for, XTRONS LF2 V2 20260717). Experimental: not tested on a device.",
                  "navbar_overlay": "SystemUI overlay: wider navigation keys (120dp instead of 80dp) and bigger icons (44dp instead of 32dp) in the navigation bar, for touch use in the car. Experimental: not tested on a device.",
                  "volume_overlay": "SystemUI overlay: a more compact volume dialog (panel 48dp wide instead of 56dp, slider 120dp high instead of 192dp, row gap 4dp). It changes the size only, not which dialog appears or whether it is full screen. Experimental: not tested on a device.",
                  "audio_volume": "More media-volume steps: sets ro.config.media_vol_steps (30 or 45 instead of the stock count) and a matching default level in /system/build.prop. The system reads it at boot. How the HCT audio chain and the MCU map the finer steps is unknown, so the volume knob and steering-wheel keys may behave differently. Experimental: not tested on a device.",
                  "settings_dev_tile": "Settings app with the Developer options tile always visible (no factory code needed).",
                  "vulcan_launcher": "Vulcan launcher as the home screen. Needed if you remove the stock launcher LF2Launcher3.",
                  "hct_werkzeuge": "HCT Tools: installer for the bundled user apps plus the built-in manual.",
                  "root_su_visible": "Makes root usable for apps: sets /system/xbin to 0755. The stock image has it at 0750 (root:shell), so apps such as Shizuku or Termux cannot find Magisk's su, although the ADB shell can.",
                  "user_apps": "Offers the APKs below after the first boot (HCT Tools asks you; nothing installs silently). The group switch turns all of them on or off; each app can also be switched on its own.",
                  "magisk_boot": "Boot image with the Magisk daemon (root). Required by this builder. The Magisk app itself is listed under the user apps."}
    PATCH_EXTRA = {"launcher3qs": ("Switch off to keep the stock Recents screen.", "Active after the first boot of the new image."),
                   "overview_scale_overlay": ("Switch off to keep the stock card size.", "Active after the first boot of the new image."),
                   "split_screen_overlay": ("Switch off to keep the stock behaviour (HCT split only on 1024x600 panels).", "Active after the first boot of the new image."),
                   "systemui_overlay": ("Switch off to keep the stock status bar and Quick Settings sizes.", "Active after the first boot of the new image."),
                   "recents_spacing_overlay": ("Switch off to keep the stock Recents spacing.", "Active after the first boot of the new image."),
                   "statusbar_extras": ("Switch off to keep the stock status bar.", "Active after the first boot of the new image."),
                   "navbar_overlay": ("Switch off to keep the stock navigation bar.", "Active after the first boot of the new image."),
                   "volume_overlay": ("Switch off to keep the stock volume dialog.", "Active after the first boot of the new image."),
                   "audio_volume": ("Switch off to keep the stock volume steps (you can also delete the two lines from /system/build.prop later).", "Active after the first boot of the new image."),
                   "settings_dev_tile": ("Switch off: Developer options stay behind the factory code.", "Active after the first boot of the new image."),
                   "vulcan_launcher": ("Keep the stock launcher LF2Launcher3, or install your own launcher APK.", "Active after the first boot of the new image."),
                   "hct_werkzeuge": ("Switch off: no on-device installer or manual (user apps cannot be offered).", "Available after the first boot."),
                   "root_su_visible": ("Switch off and use a service.d script on the device instead (chmod 755 /system/xbin at boot).", "Active after the first boot of the new image (needs the Magisk boot)."),
                   "user_apps": ("Install APKs manually later (package installer, HCT Tools).", "The offer appears after the first boot; nothing installs silently."),
                   "magisk_boot": ("None - required (a stock boot image is untested and rejected).", "Root is active after the first boot.")}
    L3VAR = {(True, False): "grid", (True, True): "grid_clearall", (False, False): "focus", (False, True): "grid_nofocus_clearall"}
    def l3flags(self):
        ch = self.pat["launcher3qs"]["choice"]
        for (tile, clr), v in self.L3VAR.items():
            if v == ch: return {"main_tile": tile, "close_all": clr}
        return {"main_tile": True, "close_all": False}
    def l3set(self, key, val):
        f = self.l3flags(); f[key] = val; self.pat["launcher3qs"]["choice"] = self.L3VAR[(f["main_tile"], f["close_all"])]
    def patch_rows(self):
        rows = [("flag", "launcher3qs", "Recents grid (Launcher3QuickStep)"), ("l3opt", "main_tile", "Big main tile"), ("l3opt", "close_all", "Close-all button"), ("choice", "overview_scale_overlay", "Overview scaling (overlay)"), ("choice", "split_screen_overlay", "Split-screen gate (overlay)"), ("choice", "systemui_overlay", "SystemUI size (overlay)"), ("choice", "recents_spacing_overlay", "Recents spacing (overlay)"), ("choice", "navbar_overlay", "Navigation bar size (overlay)"), ("choice", "volume_overlay", "Volume dialog size (overlay)"), ("choice", "audio_volume", "Media volume steps (build.prop)"), ("choice", "statusbar_extras", "Status-bar extras (SystemUI)"),
                ("flag", "settings_dev_tile", "Settings with dev tile"), ("flag", "vulcan_launcher", "Vulcan launcher (replaces LF2Launcher3)"),
                ("flag", "hct_werkzeuge", "HCT Tools (installer + manual)"), ("flag", "root_su_visible", "Root visible to apps (/system/xbin 0755)"), ("group", "user_apps", "Offer user apps on first boot")]
        if self.apps_open:
            for f, a in self.pat["user_apps"]["apps"].items(): rows.append(("app", f, a["name"] + ("   [your APK]" if a.get("external") else "")))
        rows.append(("fixed", "magisk_boot", "Magisk boot (root daemon)"))
        return rows
    def patch_info(self, kind, key):
        if kind == "l3opt": return {"main_tile": "The large focus tile of the current app in Recents. Off: all tiles use the same grid size (like AOSP 14). Needs the Recents grid.", "close_all": "HCT close-all button at the bottom of Recents. The grid mode hides it by default; this keeps it visible."}[key]
        if kind == "app":
            a = self.pat["user_apps"]["apps"][key]
            return a.get("description") or "Your own APK, found next to the tool."
        return self.PATCH_INFO.get(key, "")
    def pfields(self, kind, key, t):
        P = self.P
        F = [("Effect", self.patch_info(kind, key), P["base"])]
        if kind == "l3opt":
            F.append(("Variant", "launcher3qs = %s" % self.pat["launcher3qs"]["choice"], P["info"])); F.append(("Takes effect", "Active after the first boot of the new image.", P["base"])); F.append(("Note", "Not yet verified on the device for all four combinations." if self.l3flags() not in ({"main_tile": True, "close_all": False}, {"main_tile": False, "close_all": True}) else "Tested on the device.", P["dim"]))
            return F
        if kind == "choice":
            ch = self.pat[key]["choice"]; F.append(("Variant", "%s   (options: %s)" % (ch, " / ".join(self.pat[key]["variants"])), P["info"]))
        if kind == "app":
            a = self.pat["user_apps"]["apps"][key]
            F.append(("Package", a.get("package") or "?", P["info"])); F.append(("File", a.get("path") or key, P["dim"]))
            F.append(("Takes effect", "Offered after the first boot; no extra restart.", P["base"]))
            if not self.pat["user_apps"]["enabled"]: F.append(("Note", "The group switch 'Offer user apps' is off - this app is not offered.", P["warn"]))
        else:
            alt, rs = self.PATCH_EXTRA.get(key, ("", ""))
            if alt: F.append(("Alternative", alt, P["base"]))
            if rs: F.append(("Takes effect", rs, P["base"]))
        if kind == "fixed": F.insert(0, ("Status", "[■] REQUIRED - cannot be switched off", P["bold"]))
        return F
    def screen_patches(self):
        P = self.P; h, w = self.dims(); rows = self.patch_rows()
        self.frame("[↑↓] move  [Space] on/off  [←/→] variant/fold  [Enter] next  [p] back  [q] quit")
        wide = w >= 120; dw = 52; lw = w - dw - 1 if wide else w
        apps = self.pat["user_apps"]["apps"]; nsel = sum(1 for a in apps.values() if a["on"])
        x = 0
        for t, a in (("%d patches on" % sum(1 for k in ("launcher3qs", "overview_scale_overlay", "split_screen_overlay", "systemui_overlay", "recents_spacing_overlay", "navbar_overlay", "volume_overlay", "audio_volume", "statusbar_extras", "settings_dev_tile", "vulcan_launcher", "hct_werkzeuge", "root_su_visible") if self.pat[k]["enabled"]), P["base"]),
                     ("%d of %d user apps selected" % (nsel, len(apps)), P["base"]), ("defaults = v2c state", P["dim"])):
            self.put(0, x, t, a); x += len(t) + 4
        self.rule(1)
        top0 = 3; nrows = max(3, (h - top0) if wide else (h - top0 - 6))      # list and detail panel both end on the last content row h-1
        self.put(top0 - 1, 0, " " * lw, P["hdr"])
        for cx, t in ((1, "   "), (5, "PATCH"), (max(44, lw - 30), "STATE / VARIANT")): self.put(top0 - 1, cx, t, P["hdr"] | curses.A_BOLD)
        cur = self.cur[2] = max(0, min(self.cur[2], len(rows) - 1)); top = self.top[2]
        if cur < top: top = cur
        if cur >= top + nrows: top = cur - nrows + 1
        top = self.top[2] = max(0, top); cvar = max(44, lw - 30)
        for r in range(nrows):
            i = top + r
            if i >= len(rows): break
            kind, k, t = rows[i]; y = top0 + r; is_cur = i == cur; base = SEL if is_cur else 0
            if is_cur: self.put(y, 0, " " * (lw - 1), base)
            self.put(y, 0, "▶" if is_cur else " ", P["focus"] | curses.A_BOLD)
            if kind == "fixed": mk_, ma, st = "[■]", P["bold"], "REQUIRED"
            elif kind == "app": on = apps[k]["on"]; mk_, ma, st = ("[✓]" if on else "[ ]"), (P["base"] if self.pat["user_apps"]["enabled"] else P["dim"]), ""
            elif kind == "l3opt": on = self.l3flags()[k]; mk_, ma, st = ("[✓]" if on else "[ ]"), (P["base"] if self.pat["launcher3qs"]["enabled"] else P["dim"]), ""
            else: on = self.pat[k]["enabled"]; mk_, ma, st = ("[✓]" if on else "[ ]"), (P["focus"] if on else P["dim"]), ("ON" if on else "OFF")
            self.put(y, 1, mk_, ma | base)
            label = t + ("   (n/a on this firmware)" if kind in ("flag", "choice") and self.pat.get(k, {}).get("_na") else "")
            if kind == "group": label = ("▾ " if self.apps_open else "▸ ") + t + "   (%d apps · %d selected)" % (len(apps), nsel)
            self.put(y, 5 + (3 if kind in ("app", "l3opt") else 0), label[: cvar - 8], base | (curses.A_BOLD if kind in ("choice", "flag", "group") else 0) | (P["dim"] if kind == "fixed" and not is_cur else 0))
            if st: self.put(y, cvar, st, (P["bold"] if kind == "fixed" else (P["ok"] if st == "ON" else P["dim"])) | base | curses.A_BOLD)
            if kind == "choice": self.put(y, cvar + 5, "‹%s›" % self.pat[k]["choice"], P["info"] | base)
        self.scrollbar(top0, nrows, len(rows), top, nrows, lw - 1)
        kind, k, t = rows[cur]
        if wide:
            self.draw_box(lw + 1, top0 - 1, dw, nrows + 1, t.strip()); self.draw_fields(lw + 3, top0, dw - 4, top0 + nrows - 2, self.pfields(kind, k, t), 11)
        else:
            yb = top0 + nrows; self.section(yb, t.strip()); self.draw_fields(0, yb + 1, w, h - 1, self.pfields(kind, k, t), 11)
    def patch_keys(self, k):
        rows = self.patch_rows(); n = len(rows)
        if k in (curses.KEY_DOWN, ord("j")): self.cur[2] = min(self.cur[2] + 1, n - 1)
        elif k in (curses.KEY_UP, ord("k")): self.cur[2] = max(self.cur[2] - 1, 0)
        elif k == ord(" "):
            kind, key, _ = rows[self.cur[2]]
            if kind in ("choice", "flag", "group") and self.pat[key].get("_na"): self.flash("Not applicable: " + self.pat[key]["_na"], self.P["warn"])
            elif kind in ("choice", "flag", "group"): self.pat[key]["enabled"] = not self.pat[key]["enabled"]
            elif kind == "l3opt": self.l3set(key, not self.l3flags()[key])
            elif kind == "app": a = self.pat["user_apps"]["apps"][key]; a["on"] = not a["on"]
            else: self.flash("Magisk boot is required - it cannot be switched off.", self.P["warn"])
        elif k in (curses.KEY_LEFT, curses.KEY_RIGHT, ord("v")):
            kind, key, _ = rows[self.cur[2]]
            if kind == "choice":
                v = list(self.pat[key]["variants"]); i = v.index(self.pat[key]["choice"]); self.pat[key]["choice"] = v[(i + (-1 if k == curses.KEY_LEFT else 1)) % len(v)]
            elif kind == "group": self.apps_open = (k != curses.KEY_LEFT)
            elif kind in ("app", "l3opt") and k == curses.KEY_LEFT:
                self.cur[2] = next(i for i, r in enumerate(rows) if r[:2] == (("group", "user_apps") if kind == "app" else ("flag", "launcher3qs")))
            elif k == curses.KEY_LEFT: self.step = 1
        elif k in (10, 13, curses.KEY_ENTER, ord("n")): self.step = 3; self.flash(""); self.cur[3] = 0
        elif k in (ord("p"), 27): self.step = 1; self.flash("")
