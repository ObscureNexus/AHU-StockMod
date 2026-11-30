# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Key vault of the K706 backend: our own OTA key (signs the package and is added to the recovery's otacerts) and our own AVB key (recovery, and every chain we re-sign).
The bootloader trusts the public AOSP testkey_rsa4096 for the root vbmeta; everything below it we chain to our own key.
The vault is per user, not per folder: $K706_KEYS, else $XDG_CONFIG_HOME/ahu-stockmod/keys (~/.config/ahu-stockmod/keys). Older locations (the project's UIS7862/keys, ./keys-k706 next to a bundle) are adopted by COPY on first use. Keys are created on first use and never overwritten."""
import os, subprocess, sys
from pathlib import Path
from ..ctx import R, FROZEN, BASE


def vault():
    if os.environ.get("K706_KEYS"): return Path(os.environ["K706_KEYS"])
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "ahu-stockmod" / "keys"


def legacy_vaults():
    """Vault folders of earlier versions that hold a complete key set (never inside the current vault)."""
    cands = [BASE / "keys-k706"] + ([] if FROZEN else [R.parent / "UIS7862" / "keys"])
    return [c for c in cands if c.is_dir() and all((c / f).is_file() for f in FILES) and c.resolve() != vault().resolve()]


def paths():
    v = vault(); return dict(ota_pem=v / "ota.pem", ota_pk8=v / "ota.pk8", ota_cert=v / "ota.x509.pem", avb_pem=v / "avb_rsa4096.pem")


def _sh(*a, **kw):
    r = subprocess.run([str(x) for x in a], capture_output=True, **kw)
    if r.returncode: raise SystemExit("%s failed: %s" % (a[0], r.stderr.decode(errors="replace")[:300]))
    return r


def ensure(log=print):
    """Create missing keys. -> dict(paths..., created=[names])"""
    p = paths(); v = vault(); created = []; v.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not any(p[k].is_file() for k in ("ota_pem", "avb_pem")):
        old = legacy_vaults()
        if old:                                                  # adopt an earlier vault by COPY: the keys a unit may already trust must not get lost or doubled
            import shutil
            for f in FILES: shutil.copy2(old[0] / f, v / f)
            log("K706 key vault: adopted the earlier vault %s (copied to %s; the old folder is left in place)" % (old[0], v))
            if len(old) > 1: log("  note: another earlier vault exists (%s) and was NOT adopted" % old[1])
    if not (p["ota_pem"].is_file() and p["ota_cert"].is_file() and p["ota_pk8"].is_file()):
        _sh("openssl", "genrsa", "-out", p["ota_pem"], "2048")
        _sh("openssl", "req", "-new", "-x509", "-sha256", "-key", p["ota_pem"], "-out", p["ota_cert"], "-days", "18250", "-subj", "/C=DE/O=AHU-StockMod/CN=K706 OTA")
        _sh("openssl", "pkcs8", "-topk8", "-nocrypt", "-in", p["ota_pem"], "-outform", "DER", "-out", p["ota_pk8"]); created.append("ota")
    if not p["avb_pem"].is_file(): _sh("openssl", "genrsa", "-out", p["avb_pem"], "4096"); created.append("avb")
    for f in p.values(): os.chmod(f, 0o600)
    note = v / "README.txt"
    if not note.is_file():
        note.write_text("K706 key vault of AHU-StockMod.\nBack this folder up OFFLINE before you flash anything. A unit flashed with our recovery only accepts packages signed with ota.pem/ota.pk8\n"
                        "(certificate ota.x509.pem) and boots our recovery only with avb_rsa4096.pem. Lose them and the unit can no longer be updated by this builder.\nNever publish these files.\n")
    if created: log("K706 key vault: created %s in %s" % (", ".join(created), v))
    return dict(p, created=created)


def fingerprint(cert):
    r = _sh("openssl", "x509", "-noout", "-fingerprint", "-sha256", "-in", cert); return r.stdout.decode().strip().split("=", 1)[1]


# ---------------------------------------------------------------- backup / restore (the vault is the only copy of the keys a flashed unit trusts)
FILES = ("ota.pem", "ota.pk8", "ota.x509.pem", "avb_rsa4096.pem")


def _sha(p):
    import hashlib
    h = hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest()


def fingerprint_set():
    """SHA-256 of every key file of the vault (identity of the vault contents)."""
    v = vault(); return {f: _sha(v / f) for f in FILES if (v / f).is_file()}


def backup(dest_dir, passphrase=None):
    """Write an archive of the vault (tar.gz; encrypted with AES-256 if a passphrase is given) into dest_dir, which must be outside the vault, the project and the working folder.
    -> Path. Records the backup in <vault>/.last-backup."""
    import tarfile, tempfile, time, io
    v = vault(); dest = Path(dest_dir).expanduser().resolve()
    if not all((v / f).is_file() for f in FILES): raise SystemExit("the vault is incomplete or empty: nothing to back up (%s)" % v)
    for bad in (v.resolve(), (R.parent).resolve(), BASE.resolve()):
        if dest == bad or bad in dest.parents: raise SystemExit("the backup must go OUTSIDE the vault, the project and the working folder (%s): use a USB stick or another disk" % bad)
    dest.mkdir(parents=True, exist_ok=True); name = "k706-keys-%s.tar.gz" % time.strftime("%Y%m%d-%H%M%S") + (".enc" if passphrase else "")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for f in FILES: t.add(v / f, arcname="k706-keys/" + f)
        info = tarfile.TarInfo("k706-keys/SHA256SUMS"); data = "".join("%s  %s\n" % (h, f) for f, h in fingerprint_set().items()).encode(); info.size = len(data); t.addfile(info, io.BytesIO(data))
    out = dest / name
    if passphrase:
        r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-pass", "env:K706_BKP_PASS", "-out", str(out)], input=buf.getvalue(), capture_output=True, env=dict(os.environ, K706_BKP_PASS=passphrase))
        if r.returncode: raise SystemExit("openssl failed: " + r.stderr.decode(errors="replace")[:200])
    else: out.write_bytes(buf.getvalue())
    os.chmod(out, 0o600); (v / ".last-backup").write_text("%s  %s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), name, _sha(out)), encoding="utf8")
    return out


def _open(archive, passphrase):
    import io, tarfile
    data = Path(archive).read_bytes()
    if str(archive).endswith(".enc"):
        if not passphrase: raise SystemExit("this backup is encrypted: a passphrase is needed")
        r = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "env:K706_BKP_PASS"], input=data, capture_output=True, env=dict(os.environ, K706_BKP_PASS=passphrase))
        if r.returncode: raise SystemExit("could not decrypt (wrong passphrase?)")
        data = r.stdout
    return tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")


def verify_backup(archive, passphrase=None):
    """Does the archive hold exactly the keys of the vault, and are its own checksums right? -> (ok, [lines])"""
    t = _open(archive, passphrase); lines = []; ok = True
    sums = dict(l.split("  ", 1)[::-1] for l in t.extractfile("k706-keys/SHA256SUMS").read().decode().splitlines())
    import hashlib
    cur = fingerprint_set()
    for f in FILES:
        try: h = hashlib.sha256(t.extractfile("k706-keys/" + f).read()).hexdigest()
        except KeyError: ok = False; lines.append("%s: missing in the archive" % f); continue
        good = sums.get(f) == h and cur.get(f) == h; ok &= good; lines.append("%s: %s" % (f, "ok (equal to the vault)" if good else "DIFFERENT from the vault or damaged"))
    return ok, lines


def restore(archive, passphrase=None):
    """Put the keys from a backup into an EMPTY vault (never overwrites existing keys)."""
    v = vault()
    if any((v / f).exists() for f in FILES): raise SystemExit("the vault already holds keys (%s): restore only into an empty vault" % v)
    t = _open(archive, passphrase); v.mkdir(parents=True, exist_ok=True, mode=0o700); import hashlib
    sums = dict(l.split("  ", 1)[::-1] for l in t.extractfile("k706-keys/SHA256SUMS").read().decode().splitlines())
    for f in FILES:
        d = t.extractfile("k706-keys/" + f).read()
        if hashlib.sha256(d).hexdigest() != sums.get(f): raise SystemExit("%s is damaged in the archive: nothing restored" % f)
        (v / f).write_bytes(d); os.chmod(v / f, 0o600)
    return v


def backup_state():
    """-> text for the TUI: when the vault was last backed up (and that the keys have not changed since is NOT tracked)."""
    try: return (vault() / ".last-backup").read_text(encoding="utf8").split("  ")[0]
    except OSError: return None
