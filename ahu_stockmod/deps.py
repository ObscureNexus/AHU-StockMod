# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Checks system dependencies. -> list of (ok, text, hint)."""
import platform, re, shutil, subprocess, sys
from pathlib import Path
from .ctx import R, OUTBASE


def _distro():
    try:
        t = Path("/etc/os-release").read_text()
        ids = " ".join(l.split("=", 1)[1].strip('"').lower() for l in t.splitlines() if l.startswith(("ID=", "ID_LIKE=")))
    except OSError: ids = ""
    if any(x in ids for x in ("arch", "cachyos", "manjaro")): return "pacman -S e2fsprogs jre-openjdk-headless"
    if any(x in ids for x in ("debian", "ubuntu", "mint")): return "sudo apt install e2fsprogs default-jre-headless"
    if any(x in ids for x in ("fedora", "rhel", "centos")): return "sudo dnf install e2fsprogs java-latest-openjdk-headless"
    if "suse" in ids: return "sudo zypper install e2fsprogs java-17-openjdk-headless"
    return "install the packages e2fsprogs (debugfs, e2fsck, resize2fs, dumpe2fs) and a Java runtime (JRE >= 11)"


def _java_major(text):
    m = re.search(r'version "(\d+)(?:\.(\d+))?', text)
    if not m: return None
    return int(m.group(2) or 0) if m.group(1) == "1" else int(m.group(1))


def run_checks(min_free_gib=12, scope="all"):
    """scope='python' -> only the Python interpreter/module checks (enough for 'extract'); 'all' -> everything."""
    out = []; hint = _distro(); tag = "sys"
    def add(t, ok, text, h): out.append((t, ok, text, h))
    add("sys", platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86_64 (the bundled tools are x86_64 ELF binaries, glibc >= 2.17; Alpine/musl and ARM are not supported)", "unsupported system")
    add("py", sys.version_info >= (3, 9), "Python >= 3.9 (%d.%d)" % sys.version_info[:2], "install a newer Python")
    for m in ("lzma", "bz2", "curses"):
        try: __import__(m); ok = True
        except ImportError: ok = False
        add("py", ok, f"Python module {m}", "install a Python build with %s support" % m)
    if scope == "python": return [(ok, text, h) for t, ok, text, h in out if t == "py"]
    for b in ("debugfs", "e2fsck", "resize2fs", "dumpe2fs"):
        add("sys", shutil.which(b) is not None, f"{b} (e2fsprogs)", hint)
    java = shutil.which("java"); jok = False; jt = "java (JRE >= 11)"
    if java:
        r = subprocess.run([java, "-version"], capture_output=True, text=True); first = (r.stderr.splitlines() or ["?"])[0]
        major = _java_major(r.stderr); jok = r.returncode == 0 and major is not None and major >= 11
        jt = "java >= 11: " + first[:50] + ("" if jok else "  (too old or unreadable)")
    add("sys", jok, jt, hint)
    for t in ("avbtool", "fec", "aapt2"):
        p = R / "host-tools/linux-x86/bin" / t
        if not p.is_file(): add("sys", False, f"bundled {t} missing", "rebuild the bundle (tools/make_bundle.py)"); continue
        if not shutil.which("ldd"): add("sys", False, f"{t}: cannot verify libraries (ldd not found)", "install libc-bin (Debian/Ubuntu) / glibc (Arch, Fedora)"); continue
        ldd = subprocess.run(["ldd", str(p)], capture_output=True, text=True)
        missing = [l.split()[0] for l in ldd.stdout.splitlines() if "not found" in l]
        add("sys", not missing, f"{t}: libraries " + ("ok" if not missing else "missing: " + ", ".join(missing)), "check system libraries (glibc/libstdc++)")
    OUTBASE.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(OUTBASE.parent).free / 2**30
    add("sys", free >= min_free_gib, "Free space %.0f GiB (needs about %d GiB incl. stock extraction)" % (free, min_free_gib), "free up disk space")
    return [(ok, text, h) for t, ok, text, h in out if scope == "all" or t == "py"]


def ensure(scope="all"):
    """Used by every command that does real work: stop with a clear list if something is missing."""
    bad = [d for d in run_checks(scope=scope) if not d[0]]
    if bad:
        raise SystemExit("System dependency check failed:\n" + "\n".join(f"  [!!] {t}  ->  {h}" for _, t, h in bad) + "\nRun './ahu-stockmod check' (or the TUI) to see all checks.")
