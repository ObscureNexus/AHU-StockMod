# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Shared constants, the Geo layout model and the build log of the guided text interface (see tui.py).
Guided text interface (curses, standard library only). Four steps: Inputs > Debloat > Patches > Review & Build.
Writes only profile files under config/profiles/ and build output under out/<profile>/ - never to the device.

Layout conventions (as in htop / lazygit / k9s): title band, step tabs, summary + filter chips, column header,
grouped list with a pointer and scrollbar, boxed detail panel, message line, footer with key chips.
All geometry (margins, paddings, gaps, content rectangle) comes from the Geo class below; the screens only see the content rectangle."""
import contextlib, curses, hashlib, json, locale, os, re, shutil, textwrap, threading, time, traceback
from pathlib import Path
from . import __version__
from .ctx import Ctx, B, R, FWBASE, PARTS, BASE, OUTBASE, STOCKBASE, FROZEN

STEPS = ["Inputs", "Debloat", "Patches", "Review & Build"]
STAGES = ["images", "payload", "verify", "zip", "sign", "chain"]
STAGE_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "F": 5}
STAGE_TXT = {"A": "SAFE TO REMOVE", "B": "TELEPHONY / SIM / DIAGNOSTICS - check first", "C": "HCT HARDWARE LAYER - do NOT remove wholesale",
             "D": "ANDROID CORE / GOOGLE / OTHER - keep unless you know why", "E": "OTHER - currently removed in v2c", "F": "NOT RATED - new on this firmware, kept by default"}
FILTERS = ["all", "A", "B", "C", "D", "E", "F"]
RFILTERS = ["all", "R", "A", "E", "U"]
RISK_FILTER_TXT = {"all": "ALL", "R": "SAFE", "A": "FEATURE", "E": "RISK", "U": "REQUIRED"}
RISK_WORD = {"R": "SAFE", "A": "FEATURE", "E": "RISK", "U": "REQUIRED"}
RISK_SHORT = {"R": "SAFE", "A": "FEATURE - a feature is lost", "E": "RISK - may break related functions", "U": "REQUIRED - never remove"}
NAME_CAP = 38            # widest NAME column in the app list; longer names are cut with ~ and shown in full in the detail panel
NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,40}$")
PROFILES = B / "config" / "profiles"
OK, ERR, WARN, WAIT, RUN = "✓", "✗", "!", "…", "▶"
RISK_TXT = {"R": "recommended: safe to remove", "A": "advanced: a feature is lost", "E": "expert: may break related functions", "U": "unsafe: never remove"}


SEL = curses.A_PROTECT      # pseudo attribute: draw in the selected-row colours (mapped in put)


class Geo:
    """Central terminal geometry in character cells. Nothing else in this module hard-codes margins, paddings or footer rows.

    rows (top to bottom):  product line | GAP_NAV blank | wizard navigation | panel frame ┐
                           PAD_Y padding | content (ch rows, scrolling happens only here) | PAD_Y padding | panel frame ┘
                           gap_foot blank | message line | key bar (footer) | GAP_END blank
    columns: MARGIN_X | panel frame | PAD_X | content (cw cols) | PAD_X | panel frame | MARGIN_X.
    Product line, navigation, panel frame and footer share the outer edges `left` and `right`; panel content starts at `cx0`.
    Low terminals: first gap_foot drops to 0, then PAD_Y drops to 0 (never any overlap)."""
    MARGIN_X = 2          # app margin left/right
    PAD_X = 2             # panel padding left/right
    PAD_Y = 1             # panel padding top/bottom
    GAP_NAV = 1           # blank rows between product line and wizard navigation
    GAP_FOOT = 1          # blank rows between main panel and footer
    GAP_END = 1           # blank rows between footer and the terminal bottom
    FOOT_ROWS = 2         # footer = message line + key bar
    MIN_CONTENT = 12      # below this content height the spacing is reduced step by step

    def __init__(self, h, w):
        self.h, self.w = h, w
        self.left, self.right = self.MARGIN_X, w - 1 - self.MARGIN_X
        self.avail = self.right - self.left + 1                       # width shared by product line, navigation, panel and footer
        self.product_y = 0; self.nav_y = self.product_y + 1 + self.GAP_NAV; self.top = self.nav_y + 1
        self.key_y = h - 1 - self.GAP_END; self.msg_y = self.key_y - 1
        self.gap_foot, self.pad_y = self.GAP_FOOT, self.PAD_Y
        while self._content(self.gap_foot, self.pad_y) < self.MIN_CONTENT and (self.gap_foot or self.pad_y):
            if self.gap_foot: self.gap_foot -= 1
            else: self.pad_y -= 1
        self.bottom = self.msg_y - 1 - self.gap_foot                  # lower frame line of the panel
        self.cx0 = self.left + 1 + self.PAD_X; self.cy0 = self.top + 1 + self.pad_y
        self.cw = self.avail - 2 - 2 * self.PAD_X; self.ch = self._content(self.gap_foot, self.pad_y)
        self.ok = self.ch >= 3 and self.cw >= 40

    def _content(self, gap_foot, pad_y):
        return (self.msg_y - 1 - gap_foot) - self.top - 1 - 2 * pad_y


class Log:
    """stdout replacement for the build thread."""
    def __init__(self, path):
        self.lines = [""]; self.f = open(path, "w", encoding="utf8"); self.lock = threading.Lock()
    def write(self, s):
        with self.lock:
            self.f.write(s); self.f.flush()
            parts = s.split("\n"); self.lines[-1] += parts[0]
            for p in parts[1:]: self.lines.append(p)
    def flush(self): pass
    def tail(self, n):
        with self.lock: return [l for l in self.lines if l][-n:]
