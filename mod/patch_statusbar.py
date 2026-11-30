# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Statusleiste des HCT-SystemUI (Android 13, XTRONS V2 20260717): Uhr mit Datum und/oder Netzwerkverkehr.
Aufruf: python3 patch_statusbar.py ORIGINAL.apk AUSGABE.zip VARIANTE
 VARIANTE: day_time | date_time | netspeed | day_time_netspeed | date_time_netspeed
Ergebnis: ZIP mit den zu ersetzenden/ergaenzenden APK-Eintraegen (classes2.dex, bei netspeed zusaetzlich classes3.dex).
 Datum  : Clock.getSmallTime() - die Muster-Skelette "Hm", "Hms", "hm a", "hms a" werden um "E" (day_time) bzw. "MMMEd" (date_time) erweitert.
 netspeed: neue Klasse com.hct.mod.NetSpeed (mod/netspeed/NetSpeed.java, per javac + d8 als eigenes dex) und ein Aufruf in Clock.onAttachedToWindow();
           die Anzeige wird zur Laufzeit rechts neben der Statusleisten-Uhr eingefuegt (kein Umbau der Layout-Ressourcen).
Vorgehen: apktool dekodiert nur die Smali-Dateien (-r); nur das dex mit der Klasse Clock wird neu uebersetzt, alle anderen APK-Eintraege bleiben unveraendert."""
import subprocess, sys, tempfile, pathlib, zipfile, shutil
R = pathlib.Path(__file__).resolve().parent.parent
src, out, variant = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve(), sys.argv[3]
DATE = {"day_time": "E", "date_time": "MMMEd"}
date = next((k for k in DATE if variant.startswith(k)), None); net = variant.endswith("netspeed")
assert variant in ("day_time", "date_time", "netspeed", "day_time_netspeed", "date_time_netspeed"), variant
APKTOOL = R / "downloads/apktool.jar"; JAR = R / "downloads/sdk/android-13/android.jar"; D8 = R / "host-tools/linux-x86/bin/d8"
AAPT2 = R / "host-tools/linux-x86/bin/aapt2"
cid = [l.split()[1] for l in subprocess.run([str(AAPT2), "dump", "resources", str(src)], capture_output=True, text=True).stdout.splitlines() if l.strip().endswith(" id/clock")]
assert cid and cid[0] == "0x7f0b0188", ("id/clock of this APK differs from the one NetSpeed.java expects", cid)
tmp = pathlib.Path(tempfile.mkdtemp(prefix="statusbar_")); run = lambda *a: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True)
run("java", "-jar", APKTOOL, "d", "-f", "-r", "-o", tmp / "d", src)
hits = list((tmp / "d").glob("smali*/com/android/systemui/statusbar/policy/Clock.smali")); assert len(hits) == 1, hits
f = hits[0]; sub = f.parts[len((tmp / "d").parts)]; dexname = "classes.dex" if sub == "smali" else "classes" + sub.replace("smali_classes", "") + ".dex"
t = f.read_text(encoding="utf8")
if date:
    for old in ('const-string v2, "Hms"', 'const-string v2, "Hm"', 'const-string v2, "hms a"', 'const-string v2, "hm a"'):
        assert t.count(old) == 1, (old, t.count(old)); t = t.replace(old, old.replace('"', '"' + DATE[date], 1))
if net:
    m = ".method public onAttachedToWindow()V"; i = t.index(m); sup = "    invoke-super {p0}, Landroid/widget/TextView;->onAttachedToWindow()V\n"
    j = t.index(sup, i); assert j < t.index(".end method", i)
    t = t[:j + len(sup)] + "\n    invoke-static {p0}, Lcom/hct/mod/NetSpeed;->attach(Landroid/widget/TextView;)V\n" + t[j + len(sup):]
f.write_text(t, encoding="utf8")
run("java", "-jar", APKTOOL, "b", "-o", tmp / "b.apk", tmp / "d")
files = {}
with zipfile.ZipFile(tmp / "b.apk") as zb: files[dexname] = zb.read(dexname)
if net:
    (tmp / "cls").mkdir(); (tmp / "dex").mkdir()
    run("javac", "--release", "11", "-Xlint:-options", "-cp", JAR, "-d", tmp / "cls", R / "mod/netspeed/NetSpeed.java")
    run(D8, "--lib", JAR, "--min-api", "33", "--output", tmp / "dex", *sorted((tmp / "cls/com/hct/mod").glob("*.class")))
    with zipfile.ZipFile(src) as zs: n = len([x for x in zs.namelist() if x.startswith("classes") and x.endswith(".dex")])
    files[f"classes{n + 1}.dex"] = (tmp / "dex/classes.dex").read_bytes()
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
    for k, v in files.items(): zo.writestr(k, v)
shutil.rmtree(tmp, ignore_errors=True)
print("OK", out, variant, {k: len(v) for k, v in files.items()})
