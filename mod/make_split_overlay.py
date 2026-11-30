# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Baut ein statisches Framework-Overlay (RRO, Ziel "android") fuer Split-Screen auf HCT-Geraeten.
Aufruf: python3 make_split_overlay.py gate|gate_nonresizable AUSGABE.apk
 gate               : bool config_hct_supportsMultiWindow = true  (hebt die HCT-Sperre fuer Displays != 1024x600 auf)
 gate_nonresizable  : zusaetzlich integer config_supportsNonResizableMultiWindow = 1 (nicht skalierbare Apps duerfen in den Split)
Statisch (isStatic) fuer /product/overlay. Signiert mit dem Plattform-Testschluessel (= Signatur von framework-res)."""
import subprocess, sys, tempfile, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
mode, out = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
assert mode in ("gate", "gate_nonresizable")
AAPT2 = R / "host-tools/linux-x86/bin/aapt2"; ZIPALIGN = R / "host-tools/linux-x86/bin/zipalign"
JAR = R / "downloads/sdk/android-13/android.jar"; K = R / "host-tools/keys/platform"
pkg = "com.hct.overlay.splitscreen" + ("" if mode == "gate" else ".nonresizable")
tmp = pathlib.Path(tempfile.mkdtemp(prefix="rro_split_"))
(tmp / "res/values").mkdir(parents=True); (tmp / "res/values-1280x480").mkdir(parents=True)
items = '    <bool name="config_hct_supportsMultiWindow">true</bool>\n'
if mode == "gate_nonresizable": items += '    <integer name="config_supportsNonResizableMultiWindow">1</integer>\n'
(tmp / "res/values/config.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n' + items + '</resources>\n')
# Dasaita traegt fuer 1280x480 ausdruecklich false ein; ein Overlay ohne gleichen Qualifier wuerde dort verlieren.
(tmp / "res/values-1280x480/config.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <bool name="config_hct_supportsMultiWindow">true</bool>\n</resources>\n')
(tmp / "AndroidManifest.xml").write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{pkg}">
    <overlay android:targetPackage="android" android:isStatic="true" android:priority="20"/>
    <application android:hasCode="false" android:label="HCT Split-Screen"/>
</manifest>
''')
run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True)
run(AAPT2, "compile", "--dir", tmp / "res", "-o", tmp / "res.zip")
run(AAPT2, "link", "--no-resource-deduping", "-o", tmp / "u.apk", "-I", JAR, "--manifest", tmp / "AndroidManifest.xml", "--min-sdk-version", "33", "--target-sdk-version", "33", tmp / "res.zip")
run(ZIPALIGN, "-f", "4", tmp / "u.apk", tmp / "a.apk")
run("java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", R / "host-tools/linux-x86/framework/signapk.jar", "-a", "4", "--min-sdk-version", "33",
    K / "platform.x509.pem", K / "platform.pk8", tmp / "a.apk", out)
print("OK", out, pkg, mode)
