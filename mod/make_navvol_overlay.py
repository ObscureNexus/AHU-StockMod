# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Baut ein statisches SystemUI-Overlay (RRO, Ziel com.android.systemui) fuer Navigationsleiste oder Lautstaerkedialog.
Aufruf: python3 make_navvol_overlay.py navbar_large|volume_compact AUSGABE.apk
 navbar_large   : Navigationstasten breiter und Symbole groesser (navigation_key_width 120dp, navigation_extra_key_width 48dp, navigation_icon_size 44dp)
 volume_compact : kleinerer Lautstaerkedialog (Panelbreite 48dp, Reglerhoehe 120dp / quer 96dp, Zeilenabstand 4dp)
Alle Qualifier, die das Original fuer die Werte hat, werden mitgesetzt (sonst gewinnt der qualifizierte Originalwert; siehe CHANGES_V1.2.md).
Die Namen und Qualifier stammen aus dem HCT-SystemUI (HCTSystemUIMsm13.apk, aapt2 dump resources).
Statisch (isStatic) fuer /product/overlay, signiert mit dem Plattformschluessel (Signatur von framework-res/SystemUI)."""
import subprocess, sys, tempfile, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
mode, out = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
# Modus -> {Qualifier: [(Name, Wert)]}
SPEC = {
 "navbar_large": {"values": [("navigation_key_width", "120dp"), ("navigation_extra_key_width", "48dp"), ("navigation_icon_size", "44dp")],
                  "values-1920x1080": [("navigation_key_width", "120dp"), ("navigation_extra_key_width", "48dp")],
                  "values-712x480": [("navigation_extra_key_width", "48dp")]},
 "volume_compact": {"values": [("volume_dialog_panel_width", "48dp"), ("volume_row_slider_height", "120dp"), ("volume_dialog_row_margin_bottom", "4dp")],
                    "values-land": [("volume_row_slider_height", "96dp")],
                    "values-land-television": [("volume_dialog_panel_width", "48dp")]},
}
assert mode in SPEC
AAPT2 = R / "host-tools/linux-x86/bin/aapt2"; ZIPALIGN = R / "host-tools/linux-x86/bin/zipalign"
JAR = R / "downloads/sdk/android-13/android.jar"; K = R / "host-tools/keys/platform"
pkg = "com.hct.overlay.systemui." + mode
tmp = pathlib.Path(tempfile.mkdtemp(prefix="rro_navvol_"))
for q, items in SPEC[mode].items():
    (tmp / "res" / q).mkdir(parents=True)
    (tmp / "res" / q / "overlay.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    ' + "\n    ".join(f'<dimen name="{n}">{v}</dimen>' for n, v in items) + '\n</resources>\n')
(tmp / "AndroidManifest.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{pkg}">
    <overlay android:targetPackage="com.android.systemui" android:isStatic="true" android:priority="21"/>
    <application android:hasCode="false" android:label="HCT SystemUI {mode}"/>
</manifest>
''')
run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True)
run(AAPT2, "compile", "--dir", tmp / "res", "-o", tmp / "res.zip")
run(AAPT2, "link", "--no-resource-deduping", "-o", tmp / "u.apk", "-I", JAR, "--manifest", tmp / "AndroidManifest.xml", "--min-sdk-version", "33", "--target-sdk-version", "33", tmp / "res.zip")
run(ZIPALIGN, "-f", "4", tmp / "u.apk", tmp / "a.apk")
run("java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", R / "host-tools/linux-x86/framework/signapk.jar", "-a", "4", "--min-sdk-version", "33",
    K / "platform.x509.pem", K / "platform.pk8", tmp / "a.apk", out)
print("OK", out, pkg, mode)
