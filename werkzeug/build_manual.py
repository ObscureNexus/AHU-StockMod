# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Converts selected HCT documents (Markdown) into HTML assets for the tools app. Usage: python3 -I build_manual.py"""
import html, re, pathlib, shutil
R = pathlib.Path(__file__).resolve().parent.parent
DOCS = R / "werkzeug/manual-en"   # English manual sources (translated from docs/hct-analysis/*.md)
OUT = R / "werkzeug/assets/manual"
if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir(parents=True)

CSS = """<style>
body{background:#121417;color:#E6E8EB;font-family:sans-serif;font-size:17px;line-height:1.5;margin:0;padding:16px 22px}
h1{font-size:26px;color:#4FA3FF}h2{font-size:22px;color:#7CC0FF;margin-top:28px}h3{font-size:19px;color:#9AD0FF}h4{font-size:17px}
a{color:#4FA3FF}code{background:#23272D;padding:1px 5px;border-radius:4px;font-family:monospace;font-size:15px}
pre{background:#1A1D21;padding:12px;border-radius:6px;overflow-x:auto}pre code{background:none;padding:0}
table{border-collapse:collapse;margin:12px 0;display:block;overflow-x:auto}th,td{border:1px solid #3A4048;padding:6px 10px;text-align:left;vertical-align:top}
th{background:#1F242A}blockquote{border-left:4px solid #4FA3FF;margin:10px 0;padding:2px 14px;color:#B8C0C8}
hr{border:0;border-top:1px solid #3A4048}.warn{background:#3A2A12;border-left:4px solid #FFB020;padding:8px 14px;border-radius:4px}
</style>"""

def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", lambda m: "<code>" + m.group(1) + "</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)   # links as plain text (no targets on the device)
    return s

def convert(md):
    out, lines, i = [], md.split("\n"), 0
    para, lst = [], []
    def flush_p():
        nonlocal para
        if para: out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
    def flush_l():
        nonlocal lst
        if lst:
            tag = "ol" if lst[0][0] else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t)}</li>" for _, t in lst) + f"</{tag}>"); lst = []
    while i < len(lines):
        l = lines[i]
        if l.strip().startswith("```"):
            flush_p(); flush_l(); i += 1; code = []
            while i < len(lines) and not lines[i].strip().startswith("```"): code.append(lines[i]); i += 1
            out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>"); i += 1; continue
        m = re.match(r"^(#{1,4})\s+(.*)$", l)
        if m: flush_p(); flush_l(); n = len(m.group(1)); out.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); i += 1; continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", l): flush_p(); flush_l(); out.append("<hr>"); i += 1; continue
        if l.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) and "-" in lines[i + 1]:
            flush_p(); flush_l()
            cells = lambda s: [c.strip() for c in s.strip().strip("|").split("|")]
            head = cells(l); i += 2; rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"): rows.append(cells(lines[i])); i += 1
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>"); continue
        m = re.match(r"^\s*([-*]|\d+\.)\s+(.*)$", l)
        if m: flush_p(); lst.append((m.group(1)[0].isdigit(), m.group(2))); i += 1; continue
        if l.startswith(">"): flush_p(); flush_l(); out.append("<blockquote>" + inline(l.lstrip("> ")) + "</blockquote>"); i += 1; continue
        if not l.strip(): flush_p(); flush_l(); i += 1; continue
        if lst and l.startswith("  "): lst[-1] = (lst[-1][0], lst[-1][1] + " " + l.strip()); i += 1; continue
        flush_l(); para.append(l.strip()); i += 1
    flush_p(); flush_l()
    return "\n".join(out)

def write(name, title, body_md=None, src=None):
    md = body_md if body_md is not None else (DOCS / src).read_text(encoding="utf-8")
    page = f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{html.escape(title)}</title>{CSS}</head><body>{convert(md)}</body></html>"
    (OUT / name).write_text(page, encoding="utf-8")

WELCOME = """# HCT Tools - Manual

This manual is stored in the system. It explains how to operate the device (XTRONS IQP94M245P, HCT firmware LF2) and contains the technical analysis created while modifying the system.

> **Important:** Much of this is derived from the firmware code and is **not tested** on the device. This is stated where it applies. Never try commands that involve MCU or Bluetooth updates.

## What was changed in the system?
- **Launcher:** a replacement launcher may be installed instead of the HCT launcher (LF2Launcher3); this depends on how the ROM was built.
- **Recents:** grid view in two rows (tablet threshold 300 dp), large main tile reduced.
- **Root:** Magisk daemon in the boot image (the app is a normal user app installed through this installer).
- **Removed apps:** depends on the profile used to build the ROM (typically Chrome, Maps, Gmail, calendar, clock, gallery, file browser, YouTube, telephony/Qualcomm extras and more). Install alternatives where needed.
- **Settings:** developer options always visible.
- **Apps:** this app installer offers the user apps that were added when the ROM was built. Larger apps can be installed from a PC with `adb install`.

## Important notes
- When updating through recovery, do **not** choose "Wipe data/factory reset" if you want to keep your data.
- Reaching recovery: see the page "Reaching recovery".
- Wi-Fi ADB: Settings → Auto → Factory Settings → code `126` → `adbon`, then `adbwf` (valid until reboot). See "Factory codes".
- The state of Magisk is shown in the Magisk app; its setup requires the preparation in the boot image (PREINITDEVICE).
"""

INDEX = []
def add(section, title, name, **kw):
    write(name, title, **kw); INDEX.append((section, title, name))

add("Usage", "Welcome", "00_willkommen.html", body_md=WELCOME)
add("Usage", "Factory codes", "01_factory_codes.html", src="HCT_FACTORY_CODES.md")
add("Usage", "Keys (keycode table)", "02_keycodes.html", src="HCT_KEYCODE_TABLE.md")
add("Usage", "Reaching recovery", "03_recovery.html", src="HCT_RECOVERY_ENTRY.md")
add("Usage", "Update and installation paths", "04_update_pfade.html", src="HCT_UPDATE_INSTALL_PATHS.md")
add("Usage", "Settings and persistence", "05_einstellungen.html", src="HCT_SETTINGS_STORAGE.md")
add("Usage", "Read-only checks (ADB)", "06_readonly_pruefungen.html", src="HCT_RUNTIME_READONLY_CHECKS.md")
add("Technical", "Audio path", "10_audio.html", src="HCT_AUDIO_PATH.md")
add("Technical", "Audio, DSP and volume", "11_audio_dsp.html", src="HCT_AUDIO_DSP_VOLUME_PATHS.md")
add("Technical", "Rear-view camera", "12_kamera.html", src="HCT_BACKVIEW_CAMERA_PATH.md")
add("Technical", "Power and display", "13_strom_display.html", src="HCT_POWER_DISPLAY_PATH.md")
add("Technical", "CAN events", "14_can.html", src="HCT_CAN_EVENTS.md")
add("Technical", "CarManager parameters", "15_carmanager_param.html", src="HCT_CARMANAGER_PARAMETERS.md")
add("Technical", "CarManager callback", "16_carmanager_callback.html", src="HCT_CARMANAGER_CALLBACK.md")
add("Technical", "Callable interfaces", "17_schnittstellen.html", src="HCT_CALLABLE_INTERFACES.md")
add("Technical", "Exported interfaces", "18_exportiert.html", src="HCT_EXPORTED_INTERFACES.md")
add("Technical", "Binder methods", "19_binder.html", src="HCT_BINDER_METHODS.md")
add("Technical", "SystemUI hooks", "20_systemui_hooks.html", src="HCT_SYSTEMUI_HOOKS.md")
add("Technical", "SystemUI functions", "21_systemui_funktionen.html", src="HCT_SYSTEMUI_FUNCTION_INVENTORY.md")
add("Technical", "Native libraries", "22_native.html", src="HCT_NATIVE_LIBRARIES.md")
add("Technical", "Boot and SELinux analysis", "23_selinux.html", src="HCT_SECURITY_POLICY.md")
(OUT / "index.tsv").write_text("".join(f"{s}\t{t}\t{n}\n" for s, t, n in INDEX), encoding="utf-8")
total = sum(f.stat().st_size for f in OUT.iterdir())
print(len(INDEX), "pages,", total // 1024, "KiB")
