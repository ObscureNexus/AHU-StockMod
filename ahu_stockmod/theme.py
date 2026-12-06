# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Central colour theme: "Mutagen Ooze" (Obscure Nexus). Every colour of the TUI comes from here.
Terminals with direct colour (TERM=xterm-direct, selected by tui.run when COLORTERM says truecolor) get the exact hex values; otherwise the nearest
xterm-256 colour is used, and on 8-colour terminals the nearest basic colour. (init_color is not used: Konsole and others ignore palette changes.)"""
import curses, os

PALETTE = {                      # semantic token -> hex
    "bg": "#1d0038", "shell": "#240047", "surface": "#2a0841", "menu": "#350a58", "deep": "#160326",
    "active": "#400d8a", "selection": "#5b2678", "list_hl": "#208bab", "hover": "#6929b6", "line": "#3a254b",
    "fg": "#d4d4d4", "strong": "#ffffff", "muted": "#8c8499",
    "border": "#5b2678", "border_strong": "#710e8c",
    "green": "#2aff87", "green_bright": "#00ff70", "cyan": "#00dbff", "aqua": "#62fff9",
    "yellow": "#ffcb00", "lavender": "#e692ff", "magenta": "#ff4fdb", "red": "#ff2b00",
}
# role -> (foreground token, background token). Backgrounds equal to "bg" get a selected-row twin ("@sel") with the "selection" background.
ROLES = {
    "base": ("fg", "bg"), "bold": ("strong", "bg"), "dim": ("muted", "bg"), "ok": ("green_bright", "bg"), "warn": ("yellow", "bg"),
    "err": ("red", "bg"), "info": ("cyan", "bg"), "link": ("cyan", "bg"), "focus": ("green", "bg"), "accent": ("lavender", "bg"), "border": ("border", "bg"),
    "title": ("strong", "shell"), "bar": ("muted", "shell"), "hdr": ("fg", "shell"),
    "tab": ("green", "active"), "key": ("green", "active"),
    "gA": ("green", "menu"), "gB": ("yellow", "menu"), "gC": ("magenta", "menu"), "gD": ("lavender", "menu"), "gE": ("muted", "menu"),
    "cta": ("deep", "green"), "bcrit": ("strong", "red"), "bimp": ("deep", "yellow"),
}
SEL_FG = {"dim": "fg", "err": "strong", "border": "lavender", "base": "strong"}     # foregrounds that need a lighter twin on the selection background


class Attr(int):
    """A curses attribute that remembers which message role it is for (ok / err / warn / info): on monochrome terminals several roles share one value."""
    kind = ""
    def __new__(cls, v, kind): o = int.__new__(cls, v); o.kind = kind; return o


def _tag_kinds(P):
    for k in ("ok", "err", "warn", "info"): P[k] = Attr(P[k], k)
    return P


def _rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _near256(rgb):
    lv = (0, 95, 135, 175, 215, 255); best = None
    cands = [(16 + 36 * r + 6 * g + b, (lv[r], lv[g], lv[b])) for r in range(6) for g in range(6) for b in range(6)] + [(232 + i, (8 + 10 * i,) * 3) for i in range(24)]
    for idx, c in cands:
        d = sum((a - b) ** 2 for a, b in zip(rgb, c))
        if best is None or d < best[0]: best = (d, idx)
    return best[1]


def _near8(rgb):
    basic = {curses.COLOR_BLACK: (0, 0, 0), curses.COLOR_RED: (255, 0, 0), curses.COLOR_GREEN: (0, 255, 0), curses.COLOR_YELLOW: (255, 255, 0),
             curses.COLOR_BLUE: (0, 0, 255), curses.COLOR_MAGENTA: (255, 0, 255), curses.COLOR_CYAN: (0, 255, 255), curses.COLOR_WHITE: (255, 255, 255)}
    return min(basic, key=lambda k: sum((a - b) ** 2 for a, b in zip(rgb, basic[k])))


def build():
    """-> (P, selpair, pname). P: role -> attr; selpair: role -> attr for the selected-row variant; pname: pair number -> role."""
    P, selpair, pname = {}, {}, {}
    if not curses.has_colors() or os.environ.get("NO_COLOR"):          # monochrome terminal or NO_COLOR: attributes only
        for k in ROLES: P[k] = 0
        for k in ("title", "tab", "key", "cta", "hdr", "gA", "gB", "gC", "gD", "gE", "bcrit", "bimp"): P[k] = curses.A_REVERSE
        P["dim"] = curses.A_DIM; P["err"] = P["bold"] = curses.A_BOLD; P["warn"] = curses.A_UNDERLINE          # warn != ok != err stays readable
        return _tag_kinds(P), {}, {}
    curses.start_color(); ids = {}
    direct = curses.COLORS >= 1 << 24            # TERM=xterm-direct: a colour number is the packed 0xRRGGBB value
    for tok, hexv in PALETTE.items():
        rgb = _rgb(hexv)
        ids[tok] = (rgb[0] << 16 | rgb[1] << 8 | rgb[2]) if direct else (_near256(rgb) if curses.COLORS >= 256 else _near8(rgb))
    n = 0
    def pair(f, b):
        nonlocal n
        n += 1; curses.init_pair(n, ids[f], ids[b]); return n
    for role, (f, b) in ROLES.items():
        pn = pair(f, b); pname[pn] = role; P[role] = curses.color_pair(pn)
        if b == "bg":
            sn = pair(SEL_FG.get(role, f), "selection"); selpair[role] = curses.color_pair(sn)
    for role in ("title", "tab", "key", "err", "bcrit", "cta"): P[role] |= curses.A_BOLD
    return _tag_kinds(P), selpair, pname
