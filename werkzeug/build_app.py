# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Builds HctWerkzeuge.apk (without Gradle): aapt2 + javac + d8 + zipalign + signapk (platform key). Usage: python3 -I build_app.py"""
import subprocess, shutil, zipfile, pathlib, sys, os
R = pathlib.Path(__file__).resolve().parent.parent; A = R / "werkzeug"
HT = R / "host-tools/linux-x86"; JAR = R / "downloads/sdk/android-13/android.jar"; K = R / "host-tools/keys/platform"
B = A / "build"
if B.exists(): shutil.rmtree(B)
(B / "gen").mkdir(parents=True); (B / "classes").mkdir()
def run(*a, **k):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, **k)
    if r.returncode: sys.exit(f"FAIL {a[0]}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r.stdout + r.stderr
subprocess.run([sys.executable, "-I", str(A / "build_manual.py")], check=True)
run(HT / "bin/aapt2", "compile", "--dir", A / "res", "-o", B / "res.zip")
run(HT / "bin/aapt2", "link", "-o", B / "base.apk", "-I", JAR, "--manifest", A / "AndroidManifest.xml", "-A", A / "assets",
    "--java", B / "gen", "--min-sdk-version", "33", "--target-sdk-version", "33", "--version-code", "1", "--version-name", "1.0", B / "res.zip")
srcs = [str(p) for p in (A / "src").rglob("*.java")] + [str(p) for p in (B / "gen").rglob("*.java")]
run("javac", "--release", "11", "-encoding", "UTF-8", "-Xlint:-options", "-classpath", JAR, "-d", B / "classes", *srcs)
classes = [str(p) for p in (B / "classes").rglob("*.class")]
d8 = HT / "bin/d8"
out = run(d8, "--release", "--min-api", "33", "--lib", JAR, "--output", B, *classes) if d8.exists() else None
assert (B / "classes.dex").exists(), out
with zipfile.ZipFile(B / "base.apk") as zin, zipfile.ZipFile(B / "withdex.apk", "w", zipfile.ZIP_DEFLATED) as zo:
    for i in zin.infolist():
        data = zin.read(i.filename)
        zo.writestr(i, data, compress_type=zipfile.ZIP_STORED if i.filename == "resources.arsc" else zipfile.ZIP_DEFLATED)
    zo.write(B / "classes.dex", "classes.dex")
run(HT / "bin/zipalign", "-f", "-p", "4", B / "withdex.apk", B / "aligned.apk")
OUTAPK = A / "HctWerkzeuge.apk"
run("java", f"-Djava.library.path={HT/'lib64'}", "-jar", HT / "framework/signapk.jar", "-a", "4", "--min-sdk-version", "33",
    K / "platform.x509.pem", K / "platform.pk8", B / "aligned.apk", OUTAPK)
print("OK", OUTAPK, OUTAPK.stat().st_size)
