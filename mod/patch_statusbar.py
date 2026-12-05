# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Statusleiste des HCT-SystemUI (Android 13, XTRONS V2 20260717): Uhr mit Datum und/oder Netzwerkverkehr.
Aufruf: python3 patch_statusbar.py ORIGINAL.apk AUSGABE.zip VARIANTE
 VARIANTE: [day_time|date_time][_netspeed][_stats], mindestens ein Teil; z. B. day_time_netspeed_stats
 stats  : CPU (/proc/stat), RAM (/proc/meminfo) und Temperatur (thermal_zone, wenn lesbar) rechts neben der Uhr (mod/netspeed/SysStats.java)
Ergebnis: ZIP mit den zu ersetzenden/ergaenzenden APK-Eintraegen (classes2.dex, bei netspeed zusaetzlich classes3.dex).
 Datum  : Clock.getSmallTime() - die Muster-Skelette "Hm", "Hms", "hm a", "hms a" werden um "E" (day_time) bzw. "MMMEd" (date_time) erweitert.
 netspeed: neue Klasse com.hct.mod.NetSpeed (mod/netspeed/NetSpeed.java, per javac + d8 als eigenes dex) und ein Aufruf in Clock.onAttachedToWindow();
           die Anzeige wird zur Laufzeit rechts neben der Statusleisten-Uhr eingefuegt (kein Umbau der Layout-Ressourcen).
Vorgehen: apktool dekodiert nur die Smali-Dateien (-r); nur das dex mit der Klasse Clock wird neu uebersetzt, alle anderen APK-Eintraege bleiben unveraendert."""
import subprocess, sys, tempfile, pathlib, zipfile, shutil, hashlib, zlib
def dex_version(data, version):
    """apktool/smali writes the dex version of its own choice (035 or 040); ART refuses invoke-static on interface methods in a 035 dex (IncompatibleClassChangeError,
    found on a real unit: SystemUI crash loop). Set the version of the stock dex files (039) and fix the SHA-1 signature and the Adler-32 checksum."""
    d = bytearray(data); d[4:7] = version
    d[12:32] = hashlib.sha1(bytes(d[32:])).digest()
    d[8:12] = (zlib.adler32(bytes(d[12:])) & 0xFFFFFFFF).to_bytes(4, "little")
    return bytes(d)
R = pathlib.Path(__file__).resolve().parent.parent
src, out, variant = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve(), sys.argv[3]
DATE = {"day_time": "E", "date_time": "MMMEd"}
date = next((k for k in DATE if variant.startswith(k)), None)
rest = set(filter(None, variant[len(date):].split("_"))) if date else set(filter(None, variant.split("_")))
net = "netspeed" in rest; stats = "stats" in rest
assert rest <= {"netspeed", "stats"} and (date or rest), variant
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
if net or stats:
    m = ".method public onAttachedToWindow()V"; i = t.index(m); sup = "    invoke-super {p0}, Landroid/widget/TextView;->onAttachedToWindow()V\n"
    j = t.index(sup, i); assert j < t.index(".end method", i)
    hooks = "".join(f"\n    invoke-static {{p0}}, Lcom/hct/mod/{c};->attach(Landroid/widget/TextView;)V\n" for c, on in (("NetSpeed", net), ("SysStats", stats)) if on)
    t = t[:j + len(sup)] + hooks + t[j + len(sup):]
f.write_text(t, encoding="utf8")
run("java", "-jar", APKTOOL, "b", "-o", tmp / "b.apk", tmp / "d")
files = {}
with zipfile.ZipFile(tmp / "b.apk") as zb: files[dexname] = dex_version(zb.read(dexname), b"039")
with zipfile.ZipFile(src) as zs: stock_ver = zs.read(dexname)[4:7]; assert stock_ver == b"039", ("stock dex version", stock_ver)
if net or stats:
    (tmp / "cls").mkdir(); (tmp / "dex").mkdir()
    srcs = (["NetSpeed.java"] if net else []) + (["SysStats.java", "StatsMath.java"] if stats else [])
    run("javac", "--release", "11", "-Xlint:-options", "-cp", JAR, "-d", tmp / "cls", *[R / "mod/netspeed" / s for s in srcs])
    run(D8, "--lib", JAR, "--min-api", "33", "--output", tmp / "dex", *sorted((tmp / "cls/com/hct/mod").glob("*.class")))
    with zipfile.ZipFile(src) as zs: n = len([x for x in zs.namelist() if x.startswith("classes") and x.endswith(".dex")])
    files[f"classes{n + 1}.dex"] = (tmp / "dex/classes.dex").read_bytes()
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
    for k, v in files.items(): zo.writestr(k, v)
shutil.rmtree(tmp, ignore_errors=True)
print("OK", out, variant, {k: len(v) for k, v in files.items()})
