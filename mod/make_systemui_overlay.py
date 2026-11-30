# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Baut ein statisches SystemUI-Overlay (RRO, Ziel com.android.systemui) fuer groessere Fahrzeug-Bedienflaechen.
Aufruf: python3 make_systemui_overlay.py clock|qs_large|qs_large_clock AUSGABE.apk
 clock          : status_bar_clock_size = 22sp (HCT setzt 22sp nur bei 1920x1080; sonst 14sp)
 qs_large       : quick_settings_num_columns = 3, qs_tile_height = 96dp, qs_tile_text_size = 18sp
 qs_large_clock : beides
Statisch (isStatic) fuer /product/overlay, signiert mit dem Plattformschluessel (Signatur von framework-res/SystemUI)."""
import subprocess, sys, tempfile, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
mode, out = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
assert mode in ("clock", "qs_large", "qs_large_clock")
AAPT2 = R / "host-tools/linux-x86/bin/aapt2"; ZIPALIGN = R / "host-tools/linux-x86/bin/zipalign"
JAR = R / "downloads/sdk/android-13/android.jar"; K = R / "host-tools/keys/platform"
pkg = "com.hct.overlay.systemui." + mode
tmp = pathlib.Path(tempfile.mkdtemp(prefix="rro_sysui_"))
# Ressourcen je Qualifier: das Original hat fuer qs_tile_height einen sw600dp-Eintrag und fuer status_bar_clock_size einen 1920x1080-Eintrag; ein Overlay ohne
# denselben Qualifier wuerde auf solchen Displays verlieren (belegt im Emulator-Test, siehe CHANGES_V1.2.md).
tile_h, tile_t, cols, clk = "96dp", "18sp", "3", "22sp"
res = {}   # Qualifier-Ordner -> Zeilen
def add(q, line): res.setdefault(q, []).append(line)
if mode in ("clock", "qs_large_clock"):
    add("values", f'<dimen name="status_bar_clock_size">{clk}</dimen>'); add("values-1920x1080", f'<dimen name="status_bar_clock_size">{clk}</dimen>')
if mode in ("qs_large", "qs_large_clock"):
    add("values", f'<integer name="quick_settings_num_columns">{cols}</integer>'); add("values", f'<dimen name="qs_tile_text_size">{tile_t}</dimen>')
    add("values", f'<dimen name="qs_tile_height">{tile_h}</dimen>'); add("values-sw600dp", f'<dimen name="qs_tile_height">{tile_h}</dimen>')
for q, lines in res.items():
    (tmp / "res" / q).mkdir(parents=True); (tmp / "res" / q / "overlay.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    ' + "\n    ".join(lines) + '\n</resources>\n')
(tmp / "AndroidManifest.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{pkg}">
    <overlay android:targetPackage="com.android.systemui" android:isStatic="true" android:priority="20"/>
    <application android:hasCode="false" android:label="HCT SystemUI size"/>
</manifest>
''')
run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True)
run(AAPT2, "compile", "--dir", tmp / "res", "-o", tmp / "res.zip")
run(AAPT2, "link", "--no-resource-deduping", "-o", tmp / "u.apk", "-I", JAR, "--manifest", tmp / "AndroidManifest.xml", "--min-sdk-version", "33", "--target-sdk-version", "33", tmp / "res.zip")
run(ZIPALIGN, "-f", "4", tmp / "u.apk", tmp / "a.apk")
run("java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", R / "host-tools/linux-x86/framework/signapk.jar", "-a", "4", "--min-sdk-version", "33",
    K / "platform.x509.pem", K / "platform.pk8", tmp / "a.apk", out)
print("OK", out, pkg, mode)
