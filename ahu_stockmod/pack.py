# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Build/verify payload, pack and sign the OTA ZIP, verify the AVB chain. All offline, output under <out>/."""
import hashlib, json, re, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
from .ctx import R, TOOLS, PARTS
sys.path.insert(0, str(TOOLS))


def stock_payload(c):
    p = c.U / "payload.bin"
    if not p.is_file(): raise SystemExit(f"Stock payload missing: {p} (run 'extract' first)")
    return p


def check_sizes(c, warn_at=0.97):
    """Dynamic-partition budget: the sum of the new group partitions must fit into the group size from the stock manifest
    (the real super size is not stored in the payload; the group size is the limit update_engine enforces). Returns a dict, raises SystemExit if exceeded."""
    import struct
    from analyze_ota_payload import parse_message
    with open(stock_payload(c), "rb") as h:
        _, _, msz, _ = struct.unpack(">4sQQI", h.read(24)); top = parse_message(h.read(msz))
    stock = {}
    for f, _, v in top:
        if f == 13:
            pf = parse_message(v); n = next(x for k, _, x in pf if k == 1).decode()
            stock[n] = next(x for k, _, x in parse_message(next(x for k, _, x in pf if k == 7)) if k == 1)
    groups = []
    for f, _, v in top:
        if f == 15:
            for g, _, gv in parse_message(v):
                if g == 1:
                    d = {1: [], 2: [], 3: []}
                    for k, _, x in parse_message(gv): d[k].append(x)
                    groups.append((d[1][0].decode(), d[2][0], [x.decode() for x in d[3]]))
    if not groups: raise SystemExit("Stock manifest has no dynamic partition group - cannot check sizes")
    res = []
    for name, limit, members in groups:
        used = {}
        for m in members:
            img = c.work / f"{m}.img"
            used[m] = img.stat().st_size if img.is_file() else stock[m]
            if used[m] % 4096: raise SystemExit(f"{m}: image size {used[m]} is not a multiple of 4096")
        total = sum(used.values()); res.append({"group": name, "limit": limit, "total": total, "members": used})
        print(f"    dynamic group {name}: {total/2**20:.0f} MiB of {limit/2**20:.0f} MiB ({100*total/limit:.1f}%)  " + ", ".join(f"{k} {v/2**20:.0f}" for k, v in used.items()))
        if total > limit:
            raise SystemExit(f"SIZE LIMIT EXCEEDED: group {name} needs {total/2**20:.0f} MiB but the limit is {limit/2**20:.0f} MiB "
                             f"({(total-limit)/2**20:.0f} MiB too much). Remove more apps or drop large user APKs - an OTA this large fails to install on the device.")
        if total > warn_at * limit: print(f"    WARNING: group {name} is above {warn_at*100:.0f}% of its limit - little headroom left")
    return res


def target_images(c):
    w = c.work
    d = {"boot": c.p("boot"), "vbmeta": c.p("vbmeta"), **{n: w / f"{n}.img" for n in (*PARTS, "vbmeta_system")}}
    for n, p in d.items():
        if not Path(p).is_file(): raise SystemExit(f"Image missing: {p}")
    return d


def build_payload(c):
    import build_lf2_derived_payload as bp
    c.tmp.mkdir(parents=True, exist_ok=True); out = c.tmp / "payload.bin"
    r = bp.build(stock_payload(c), {k: Path(v) for k, v in target_images(c).items()}, out, c.p("payload_key"), c.pipe["payload_timestamp"], c.pipe["workers"])
    return r


def verify_payload(c):
    import verify_derived_payload as vp
    imgs = {k: Path(v) for k, v in target_images(c).items()}
    for n in c.pipe["carried_images"]: imgs[n] = c.E / f"{n}.img"
    rep = vp.run(c.tmp / "payload.bin", c.p("payload_pubkey"), imgs, c.tmp / "payload_properties.txt")
    (c.tmp / "verify.json").write_text(json.dumps(rep, indent=1))
    ok = rep["all_checks_pass"] and all(p["matches_target_image"] and p["manifest_hash_match"] for p in rep["partitions"].values())
    return ok, rep


def build_zip(c):
    import build_ota_zip as b
    from analyze_ota_payload import parse_message
    su = c.U
    meta = {k: v.strip() for k, v in (l.split("=", 1) for l in (su / "META-INF/com/android/metadata").read_text().split("\n") if l.startswith(("post-", "pre-")))}
    fps = {}
    for _, _, e in parse_message((su / "care_map.pb").read_bytes()):
        f = parse_message(e); fps[f[0][2].decode()] = f[3][2].decode()
    sizes = {}
    for n in PARTS:
        out = subprocess.run([c.avb, "info_image", "--image", str(c.work / f"{n}.img")], capture_output=True, text=True).stdout
        sizes[n] = int(re.search(r"Original image size:\s+(\d+)", out).group(1))
    unsigned = c.tmp / "ota.unsigned.zip"
    r = b.build(c.tmp, su, unsigned, sizes, fps, meta, {})
    return unsigned, sizes, r


# ---- Signing (signapk -w, two-pass for the property offsets like AOSP) ----
def _sign(c, src, dst):
    subprocess.run(["java", f"-Djava.library.path={R/'host-tools/linux-x86/lib64'}", "-jar", str(c.p("signapk")), "-w",
                    str(c.p("ota_cert")), str(c.p("ota_pk8")), str(src), str(dst)], check=True, stderr=subprocess.DEVNULL)

def _offsets(p):
    out = {}
    with zipfile.ZipFile(p) as z, open(p, "rb") as f:
        for i in z.infolist():
            f.seek(i.header_offset); h = f.read(30); assert h[:4] == b"PK\x03\x04"
            nl, el = struct.unpack("<HH", h[26:30]); out[i.filename] = (i.header_offset + 30 + nl + el, i.file_size)
    return out

def _props(off, total):
    e = lambda n, f: f"{f}:{off[n][0]}:{off[n][1]}"
    stream = [e("payload.bin", "payload.bin"), e("payload_properties.txt", "payload_properties.txt"), e("apex_info.pb", "apex_info.pb"),
              e("care_map.pb", "care_map.pb"), e("META-INF/com/android/metadata", "metadata"), e("META-INF/com/android/metadata.pb", "metadata.pb")]
    pad = lambda v: v + " " * (200 - len(v))
    return pad(",".join([f"payload_metadata.bin:{off['payload.bin'][0]}:{total}"] + stream)), pad(",".join(stream))

def sign_zip(c, unsigned, out):
    tmp = Path(tempfile.mkdtemp(prefix="qcm6125_sign_"))
    try:
        with zipfile.ZipFile(unsigned) as z:
            meta = z.read("META-INF/com/android/metadata").decode()
            entries = [(i.filename, z.read(i.filename)) for i in z.infolist() if i.filename != "META-INF/com/android/otacert"]
            payload = z.read("payload.bin")
        msz, mdsz = struct.unpack(">QI", payload[12:24]); total = 24 + msz + mdsz
        cur = {k: re.search(k + r"=(.*)", meta).group(1) for k in ("ota-property-files", "ota-streaming-property-files")}
        cur = {k: v + " " * (200 - len(v)) if len(v) < 200 else v for k, v in cur.items()}
        for n in range(4):
            zp = tmp / f"u{n}.zip"
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED) as z:
                for name, data in entries:
                    zi = zipfile.ZipInfo(name, (2009, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_STORED; zi.external_attr = 0o644 << 16
                    z.writestr(zi, data)
            sp = tmp / f"s{n}.zip"; _sign(c, zp, sp)
            a, b = _props(_offsets(sp), total); new = {"ota-property-files": a, "ota-streaming-property-files": b}
            if new == cur: shutil.copy(sp, out); return n + 1
            entries = [(nm, d.replace(cur["ota-property-files"].encode(), new["ota-property-files"].encode())
                            .replace(cur["ota-streaming-property-files"].encode(), new["ota-streaming-property-files"].encode())) for nm, d in entries]
            cur = new
        raise SystemExit("Signing: property offsets do not converge")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_chain(c):
    """AVB-Kette: vbmeta -> boot/dtbo/recovery/vendor + vbmeta_system(Chain) -> system/system_ext/product."""
    d = c.tmp / "chain"; d.mkdir(parents=True, exist_ok=True)
    links = {"vbmeta": c.p("vbmeta"), "boot": c.p("boot"), **{n: c.E / f"{n}.img" for n in ("dtbo", "recovery", "vendor")},
             **{n: c.work / f"{n}.img" for n in (*PARTS, "vbmeta_system")}}
    for n, src in links.items():
        l = d / f"{n}.img"; l.unlink(missing_ok=True); l.symlink_to(src)
    r = subprocess.run([c.avb, "verify_image", "--image", str(d / "vbmeta.img"), "--follow_chain_partitions",
                        "--expected_chain_partition", f"vbmeta_system:2:{c.p('vbmeta_system_pubkey_bin')}"], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-6:]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(8 << 20), b""): h.update(ch)
    return h.hexdigest()
