# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Patch Launcher3QuickStep (classes5.dex), zwei Änderungen:
1) DisplayController$Info.isTablet: Schwelle 6000dp -> 300dp (schaltet das Overview-Grid frei).
2) (optional, --focus-off) RecentsView.applyLoadPlan: mFocusedTaskViewId immer -1 (keine große "Fokus-Kachel"; wie AOSP-14 Grid-Only-Overview).
Beide Patches sind offsetgenau abgesichert (Assertions); Prüfsummen (SHA-1/Adler32) werden neu berechnet."""
import zipfile, struct, hashlib, zlib, sys

src, dst = sys.argv[1], sys.argv[2]
FOCUS_OFF = "--focus-off" in sys.argv   # optional: Fokus-Kachel ganz abschalten (Standard: aus; Größe stattdessen per Overlay, siehe make_overlay.py)
zin = zipfile.ZipFile(src)
raw = bytearray(zin.read("classes5.dex"))

# ---- 1) isTablet ------------------------------------------------------------------------
OLD = struct.pack("<f", 6000.0); NEW = struct.pack("<f", 300.0)
off = 0x2092f4 + 16 + 8   # code_offset von isTablet; insns bei +16: invoke(6) move-result(2) const(6)
assert raw[off] == 0x14 and raw[off+1] == 1 and bytes(raw[off+2:off+6]) == OLD, bytes(raw[off:off+6]).hex()
raw[off+2:off+6] = NEW

# ---- 2) Fokus-Aufgabe abschalten (nur mit --focus-off) ---------------------------------------
if FOCUS_OFF:
    def u32(o): return struct.unpack_from("<I", raw, o)[0]
    def u16(o): return struct.unpack_from("<H", raw, o)[0]
    def uleb(o):
        r = s = 0
        while True:
            b = raw[o]; o += 1; r |= (b & 0x7f) << s; s += 7
            if not b & 0x80: return r, o
    def string(i):
        o = u32(u32(0x3c) + 4 * i); _, o = uleb(o); e = raw.index(0, o); return bytes(raw[o:e]).decode("utf8", "replace")
    def type_name(i): return string(u32(u32(0x44) + 4 * i))
    def field(i):
        o = u32(0x54) + 8 * i; return type_name(u16(o)), string(u32(o + 4))

    # if-eqz v2,+7 ; invoke-virtual {v2},TaskView.getTaskViewId ; move-result v6 ; goto +2 ; const/4 v6,-1 ; iput v6,v0,<field>
    pat = bytes.fromhex("38020700" "6e10") 
    hits = []
    i = 0
    while True:
        i = raw.find(pat, i)
        if i < 0: break
        if bytes(raw[i+8:i+10]) == bytes.fromhex("0200") and bytes(raw[i+10:i+16]) == bytes.fromhex("0a06" "2802" "12f6") \
                and raw[i+16] == 0x59 and raw[i+17] == 0x06:
            cls, name = field(u16(i + 18))
            if cls == "Lcom/android/quickstep/views/RecentsView;" and name == "mFocusedTaskViewId":
                hits.append(i)
        i += 1
    assert len(hits) == 1, f"erwartet genau 1 Treffer, gefunden {len(hits)}"
    p = hits[0]
    # Methode muss RecentsView.applyLoadPlan sein: Muster liegt unmittelbar vor updateTaskSize-Aufruf; zusätzlich Sprungziel prüfen
    assert raw[p+20] == 0x76  # invoke-direct/range direkt danach ...
    mo = u32(0x5c) + 8 * u16(p + 22)
    assert string(u32(mo + 4)) == "updateTaskSize" and type_name(u16(mo)) == "Lcom/android/quickstep/views/RecentsView;"  # ... und zwar updateTaskSize
    raw[p:p+4] = bytes([0x28, 0x07, 0x00, 0x00])   # goto +7 (-> const/4 v6,-1) ; nop
    print("Fokus-Patch bei", hex(p))


# ---- 3) "Alle schliessen" (optional, --clear-all) --------------------------------------------
# HCT hat in OverviewActionsView einen Schliessen-Button (clear_all_btn). Im Grid-Modus (showAsGrid) blendet RecentsView die Leiste aus, solange die
# Fokus-Aufgabe nicht an der erwarteten Scrollposition steht (updateActionsViewFocusedScroll / animateActionsViewIn). Beide Pruefungen werden entfernt.
if "--clear-all" in sys.argv:
    import re
    def u32(o): return struct.unpack_from("<I", raw, o)[0]
    def u16(o): return struct.unpack_from("<H", raw, o)[0]
    def uleb(o):
        r = sh = 0
        while True:
            b = raw[o]; o += 1; r |= (b & 0x7f) << sh; sh += 7
            if not b & 0x80: return r, o
    def string(i):
        o = u32(u32(0x3c) + 4 * i); _, o = uleb(o); e = raw.index(0, o); return bytes(raw[o:e]).decode("utf8", "replace")
    def type_name(i): return string(u32(u32(0x44) + 4 * i))
    mids = [i for i in range(u32(0x58)) if string(u32(u32(0x5c) + 8 * i + 4)) == "isFocusedTaskInExpectedScrollPosition"
            and type_name(u16(u32(0x5c) + 8 * i)) == "Lcom/android/quickstep/views/RecentsView;"]
    assert len(mids) == 1, mids
    pat = re.compile(b"\x70\x10" + struct.pack("<H", mids[0]) + b".\x00\x0a(.)\x38\\1(..)", re.S)
    hits = [m.start() for m in pat.finditer(bytes(raw))]
    assert len(hits) == 2, f"erwartet 2 Aufrufstellen, gefunden {len(hits)}"
    for h in hits:
        assert raw[h + 6] == 0x0a and raw[h + 8] == 0x38
        raw[h + 8:h + 12] = bytes(4)       # if-eqz vX,+N  ->  2 x nop: die Leiste bleibt immer sichtbar
        print("Clear-all-Patch bei", hex(h + 8))


# ---- Prüfsummen ---------------------------------------------------------------------------
raw[12:32] = hashlib.sha1(bytes(raw[32:])).digest()
raw[8:12] = struct.pack("<I", zlib.adler32(bytes(raw[12:])) & 0xffffffff)
with zipfile.ZipFile(dst, "w") as zo:
    for i in zin.infolist():
        data = bytes(raw) if i.filename == "classes5.dex" else zin.read(i.filename)
        zi = zipfile.ZipInfo(i.filename, i.date_time); zi.compress_type = i.compress_type
        zi.external_attr = i.external_attr; zi.extra = b""
        zo.writestr(zi, data)
print("fertig", dst)
