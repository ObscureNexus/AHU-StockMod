# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Baut ein statisches Overlay (RRO, Ziel com.android.launcher3q = Launcher3QuickStep) fuer die Abstaende/Groessen in Recents.
Aufruf: python3 make_recents_overlay.py roomy|tight AUSGABE.apk
 roomy : mehr Luft, groessere Touchflaechen (Zeilenabstand 24dp, Seitenrand 24dp, Taskrand 16dp, Seitenabstand 32dp, Aktionsleiste 64dp, Alle-schliessen-Symbol 64dp)
 tight : mehr Platz fuer die Karten (Zeilenabstand 0, Seitenrand 0, Taskrand 4dp, Seitenabstand 8dp, Aktionsleiste 44dp, Alle-schliessen-Symbol 50dp)
Der Taskrand hat im Original einen land-Eintrag (8dp); er wird deshalb zusaetzlich in values-land gesetzt.
Statisch (isStatic) fuer /product/overlay, signiert mit dem Plattform-Testschluessel."""
import subprocess, sys, tempfile, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
mode, out = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
V = {"roomy": dict(row=24, side=24, task=16, page=32, actions=64, closeall=64), "tight": dict(row=0, side=0, task=4, page=8, actions=44, closeall=50)}
assert mode in V; v = V[mode]
AAPT2 = R / "host-tools/linux-x86/bin/aapt2"; ZIPALIGN = R / "host-tools/linux-x86/bin/zipalign"
JAR = R / "downloads/sdk/android-13/android.jar"; K = R / "host-tools/keys/platform"
pkg = "com.hct.overlay.recents." + mode
tmp = pathlib.Path(tempfile.mkdtemp(prefix="rro_recents_"))
# Das Original hat je Wert Eintraege fuer sw600dp / sw720dp / land; der Overlay muss dieselben Qualifier setzen, sonst gewinnt auf grossen Displays das Original.
QUAL = {"overview_grid_row_spacing": ("values", "values-sw600dp", "values-sw720dp"), "overview_grid_side_margin": ("values", "values-sw600dp"),
        "overview_task_margin": ("values", "values-sw600dp", "values-sw720dp", "values-land"), "overview_page_spacing": ("values", "values-sw600dp", "values-sw720dp"),
        "overview_actions_height": ("values",), "close_all_icon_size": ("values",)}
VAL = {"overview_grid_row_spacing": v["row"], "overview_grid_side_margin": v["side"], "overview_task_margin": v["task"], "overview_page_spacing": v["page"],
       "overview_actions_height": v["actions"], "close_all_icon_size": v["closeall"]}
res = {}
for name, quals in QUAL.items():
    for q in quals: res.setdefault(q, []).append(f'<dimen name="{name}">{VAL[name]}dp</dimen>')
for q, lines in res.items():
    (tmp / "res" / q).mkdir(parents=True); (tmp / "res" / q / "overlay.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    ' + "\n    ".join(lines) + '\n</resources>\n')
(tmp / "AndroidManifest.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{pkg}">
    <overlay android:targetPackage="com.android.launcher3q" android:isStatic="true" android:priority="11"/>
    <application android:hasCode="false" android:label="HCT Recents spacing"/>
</manifest>
''')
run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True)
run(AAPT2, "compile", "--dir", tmp / "res", "-o", tmp / "res.zip")
run(AAPT2, "link", "--no-resource-deduping", "-o", tmp / "u.apk", "-I", JAR, "--manifest", tmp / "AndroidManifest.xml", "--min-sdk-version", "33", "--target-sdk-version", "33", tmp / "res.zip")
run(ZIPALIGN, "-f", "4", tmp / "u.apk", tmp / "a.apk")
run("java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", R / "host-tools/linux-x86/framework/signapk.jar", "-a", "4", "--min-sdk-version", "33",
    K / "testkey.x509.pem", K / "testkey.pk8", tmp / "a.apk", out)
print("OK", out, pkg, mode)
