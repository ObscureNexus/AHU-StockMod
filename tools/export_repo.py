#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Export the publishable part of the working tree into a clean repository folder (positive list: only what is named here is copied) and scan the result.
Usage: python3 tools/export_repo.py --dest /path/to/AHU-StockMod [--dry-run] [--init]
Never copied: firmware, dumps, keys, vendor/third-party APKs and images, bundles, build output. The scan refuses (exit 1) when it finds a private key, a personal path or
address, a device serial/IMEI known from the local dumps, a binary file or a file over 5 MB. --init runs `git init` and one local commit with a neutral identity (no remote, no push)."""
import argparse, fnmatch, getpass, os, re, shutil, subprocess, sys, zipfile
from pathlib import Path

B = Path(__file__).resolve().parent.parent            # working tree: AHU-StockMod/
W = B.parent                                          # QCM6125/ (mod, werkzeug, research ...)

# (source dir, glob patterns relative to it, destination prefix in the repo). The repo root corresponds to B; W-level material lands next to it.
ALLOW = [
    (B, ["ahu_stockmod/**/*.py", "ahu-stockmod", "config/*.json", "tools/*.py", "README.md", "CHANGELOG.md", "AUTHORS.md", "SECURITY.md", "CONTRIBUTING.md", "tests/*.py", ".github/workflows/*.yml", "CHANGES_V1.2.md", "CHANGES_V1.3.md", "RESCUE_K706.md", "TEST_K706_GERAET.md", "TEST_V1.2_GERAET.md",
         "THIRD_PARTY.md", "LICENSE", "licenses/GPL-3.0.txt", "licenses/Vulcan-MIT.txt", "docs/*.md", "docs/screenshots/*.png", "docs/icon/*.png"], ""),
    (W / "werkzeug", ["src/**/*.java", "res/**/*.xml", "AndroidManifest.xml", "*.py", "LICENSE", "LICENSE.md", "manual-en/*.md"], "werkzeug/"),
    (W / "mod", ["make_split_overlay.py", "make_systemui_overlay.py", "make_recents_overlay.py", "make_navvol_overlay.py", "patch_statusbar.py", "patch_l3qs.py", "patch_settings.py", "netspeed/*.java"], "mod/"),
    (W / "qcm6125-hctgs-research", ["tools/*.py", "tools/*.sh", "LICENSE", "README.md"], "qcm6125-hctgs-research/"),
    (W / "HCT-Analysis", ["*.md"], "docs/hct-analysis/"),   # HANDOFF_* are internal notes: dropped by EXCLUDE
]
EXCLUDE = ["docs/hct-analysis/HANDOFF_*"]
# personal paths in documents are rewritten on export (then the scan must find none)
USER = getpass.getuser(); HOME = str(Path.home())
SANITIZE = [(re.compile(r"\[recovery-gates\.md\]\(docs/recovery-gates\.md\)"), "recovery gates (not part of this repository)"), (re.compile(r"\[SECURITY\.md\]\(SECURITY\.md\)"), "[SECURITY.md](../SECURITY.md)"),
            (re.compile(r"(?<![\w/.-])(?:\.\./)*docs/hct-analysis/"), "docs/hct-analysis/"), (re.compile(re.escape(str(W))), "<project>"), (re.compile(re.escape(HOME) + r"/AHU-out"), "<work>/AHU-out"), (re.compile(r"/run/media/" + re.escape(USER) + r"/[0-9a-f-]{36}"), "/mnt/backup"), (re.compile(re.escape(HOME)), "~")]
GITIGNORE = """# helper files and third-party material are NOT part of the repository (see HELPER_FILES.md)
/host-tools/
/user-apps/
/downloads/
/baseline/
/_firmware/
/stock/
/out/
/dist/
/.tmp/
/.ahu-stockmod-tmp/
/mod/*.apk
/mod/*.zip
/mod/staging/
/mod/originals/
/mod/work/
__pycache__/
*.pyc
*.pyz
*.apk
*.img
*.zip
*.pem
*.pk8
*.key
*.jks
*.keystore
keys/
keys-k706/
config/profiles/
"""
HELPER = """# Helper files the program needs (not in this repository)

`ahu-stockmod` as a single-file bundle (`.pyz`) carries its helper files and is the way to USE the tool: download it from the Releases page. Running from this source tree, or building the bundle with `tools/make_bundle.py`, needs helper files that are not published here (size, and their redistribution rights differ):

| Helper | Where it comes from |
|---|---|
| `host-tools/linux-x86/bin/{aapt2,avbtool,fec}`, `framework/signapk.jar`, `lib64/*` | built from AOSP (Apache-2.0 / MIT), see `THIRD_PARTY.md` |
| `host-tools/keys/avb/*`, `host-tools/keys/platform/*` | the public AOSP test keys |
| `host-tools/src/{avbtool.py,unpack_bootimg.py}` | AOSP |
| `mod/*.apk`, `mod/pk2048.bin`, `downloads/vulcan.apk`, `user-apps/*`, `werkzeug/HctWerkzeuge.apk` | patched manufacturer apps and third-party apps; see `THIRD_PARTY.md` for status; the K706 flow does not need them |
| stock firmware (`update.zip`) | from your device manufacturer |

Layout when running from source: the repository root is the project root; put the helper folders next to `ahu_stockmod/`. The ROCO K706 commands (`roco-*`) need only the AOSP tools in `host-tools/`, `brotli`, `openssl`, `e2fsprogs`, Java and `adb`.
"""
BAD_TEXT = [(re.compile(re.escape(HOME)), "personal path"), (re.compile(r"\b" + re.escape(USER) + r"\b", re.I), "user name"), (re.compile(r"@(googlemail|gmail)\.", re.I), "e-mail address"),
            (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"), (re.compile(r"(?<![0-9A-Za-z])\d{15}(?![0-9A-Za-z])"), "IMEI-like 15-digit number"),
            (re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])"), "MAC-like address"), (re.compile("/tmp/" + "claude-"), "session path")]


def dump_ids():
    """Serial/IMEI-like values of the local device dumps (read at run time, never stored in this script)."""
    ids = set()
    z = B.parent.parent / "UIS7862/_DUMP/partition-backup.zip"
    try:
        for l in zipfile.ZipFile(z).read("partition-backup.txt").decode().splitlines():
            if l.startswith("serial"): ids.add(l.split()[-1])
    except (OSError, KeyError): pass
    return {i for i in ids if len(i) >= 8}


def sanitized(f):
    """File content after the path rewriting (bytes); binary files unchanged."""
    raw = f.read_bytes()
    if b"\0" in raw[:4096]: return raw
    t = raw.decode("utf8", "replace")
    for rx, rep in SANITIZE: t = rx.sub(rep, t)
    return t.encode("utf8")


def collect():
    files = []
    for src, pats, dst in ALLOW:
        for pat in pats:
            for f in sorted(src.glob(pat)):
                rel = dst + f.relative_to(src).as_posix()
                if f.is_file() and "__pycache__" not in f.parts and not any(fnmatch.fnmatch(rel, e) for e in EXCLUDE): files.append((f, rel))
    return sorted(set(files), key=lambda x: x[1])


def scan(items, ids):
    problems = []
    for f, rel in items:
        if f.stat().st_size > 5 << 20: problems.append((rel, "larger than 5 MB")); continue
        raw = sanitized(f)
        if rel.startswith(("docs/screenshots/", "docs/icon/")) and rel.endswith(".png"):       # screenshots of the program and the project icon: PNG without text/EXIF chunks (looked at by a human before they were added)
            if raw[:8] != b"\x89PNG\r\n\x1a\n" or any(c in raw for c in (b"tEXt", b"iTXt", b"zTXt", b"eXIf")): problems.append((rel, "not a plain PNG or carries metadata"))
            continue
        if b"\0" in raw[:4096]: problems.append((rel, "binary file")); continue
        t = raw.decode("utf8", "replace")
        for rx, what in BAD_TEXT:
            m = rx.search(t)
            if m: problems.append((rel, "%s: %r" % (what, t[max(0, m.start() - 20):m.end() + 20].replace("\n", " "))))
        for i in ids:
            if i in t: problems.append((rel, "device serial from a local dump"))
    return problems


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dest", required=True); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--init", action="store_true"); ap.add_argument("--update", action="store_true", help="sync an already exported repository and commit the difference"); ap.add_argument("-m", dest="msg", default="Update from the working tree"); a = ap.parse_args()
    dest = Path(a.dest).resolve()
    if B in dest.parents or dest == B or W in dest.parents: raise SystemExit("the destination must be outside the working tree")
    items = collect(); problems = scan(items, dump_ids())
    for rel, what in problems: print("  PROBLEM  %-60s %s" % (rel, what))
    tot = sum(f.stat().st_size for f, _ in items)
    print("%d files, %.1f MB; %d problem(s)" % (len(items), tot / 1e6, len(problems)))
    if problems: print("refusing to export"); return 1
    if a.dry_run: print("dry run: nothing written"); return 0
    if a.update:
        if not (dest / ".git").is_dir(): raise SystemExit("--update needs an exported repository with a .git folder")
        keep = {rel for _, rel in items} | {".gitignore", "HELPER_FILES.md"}
        for t in subprocess.run(["git", "-C", str(dest), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines():
            if t not in keep: (dest / t).unlink(missing_ok=True)                  # a file that left the positive list leaves the repository
    elif dest.exists() and any(dest.iterdir()): raise SystemExit("the destination exists and is not empty: %s (export into a new folder, or use --update)" % dest)
    for f, rel in items:
        o = dest / rel; o.parent.mkdir(parents=True, exist_ok=True); o.write_bytes(sanitized(f)); shutil.copymode(f, o)
    (dest / ".gitignore").write_text(GITIGNORE, encoding="utf8"); (dest / "HELPER_FILES.md").write_text(HELPER, encoding="utf8")
    print("exported to", dest)
    if a.update:
        run = lambda *c: subprocess.run(["git", "-C", str(dest), *c], check=True, capture_output=True, text=True)
        run("add", "-A")
        if not run("status", "--porcelain").stdout.strip(): print("repository already up to date"); return 0
        run("commit", "-m", a.msg + "\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nCo-Authored-By: ObscureNexus <3017539+ObscureNexus@users.noreply.github.com>\n"); print(run("log", "--oneline", "-1").stdout.strip()); return 0
    if a.init:
        run = lambda *c: subprocess.run(["git", "-C", str(dest), *c], check=True, capture_output=True, text=True)
        run("init", "-b", "main"); run("config", "user.name", "AHU-StockMod authors"); run("config", "user.email", "noreply@ahu-stockmod.invalid")
        run("add", "-A"); msg = "Initial import of AHU-StockMod v1.2-dev (formerly QCM6125-BUILDER)\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n"
        run("commit", "-m", msg); print(run("log", "--oneline", "-1").stdout.strip())
    return 0


if __name__ == "__main__": sys.exit(main())
