#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Wrap a derived payload into an A/B OTA zip with self-consistent metadata (offline)."""
from __future__ import annotations
import argparse, struct, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_ota_payload import parse_message
from build_lf2_derived_payload import encode, f_bytes, f_varint

PAD = 15  # width of padded numeric fields, as in stock metadata


def care_map(stock_pb: bytes, sizes: dict[str, int], fingerprints: dict[str, str]) -> bytes:
    out = b""
    for _, _, entry in [t for t in parse_message(stock_pb) if t[0] == 1]:
        fields = parse_message(entry)
        name = next(v for f, _, v in fields if f == 1).decode()
        if name in sizes:
            prop = next(v for f, _, v in fields if f == 3)
            entry = (f_bytes(1, name.encode()) + f_bytes(2, f"2,0,{sizes[name] // 4096}".encode())
                     + f_bytes(3, prop) + f_bytes(4, fingerprints[name].encode()))
        out += f_bytes(1, entry)
    return out


def prop_text(props: dict[str, str]) -> bytes:
    return ("\n".join(f"{k}={v}" for k, v in sorted(props.items())) + "\n").encode()


def metadata_pb(stock_pb: bytes, ota_props: dict[str, str], meta: dict, partition_states: dict[str, tuple[str, str, str, str]]) -> bytes:
    top = parse_message(stock_pb)
    out: list[tuple[int, int, object]] = []
    seen_pf = 0
    for f, w, v in top:
        if f == 4:
            key = ["ota-property-files", "ota-streaming-property-files"][seen_pf]; seen_pf += 1
            out.append((4, 2, f_bytes(1, key.encode()) + f_bytes(2, ota_props[key].encode())))
        elif f == 6:
            post = (f_bytes(1, b"QCM6125") + f_bytes(2, meta["post-build"].encode()) + f_bytes(3, meta["post-build-incremental"].encode())
                    + f_varint(4, int(meta["post-timestamp"])) + f_bytes(5, meta["post-sdk-level"].encode())
                    + f_bytes(6, meta["post-security-patch-level"].encode()))
            for part in parse_message(v):
                if part[0] == 7:
                    pf = parse_message(part[2]); name = next(x for g, _, x in pf if g == 1).decode()
                    if name in partition_states:
                        d, nm, fp, ts = partition_states[name]
                        part = (7, 2, f_bytes(1, name.encode()) + f_bytes(2, nm.encode()) + f_bytes(3, fp.encode()) + f_bytes(4, ts.encode()))
                    post += f_bytes(7, part[2])
            post += f_bytes(8, meta["post-device-version"].encode())
            out.append((6, 2, post))
        else:
            out.append((f, w, v))
    return encode(out)


def data_offset(info: zipfile.ZipInfo) -> int:
    return info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)


def build(update_dir: Path, stock_update: Path, out_zip: Path, new_images: dict[str, int], fingerprints: dict[str, str],
          meta: dict, partition_states: dict) -> dict:
    payload = (update_dir / "payload.bin").read_bytes()
    props = (update_dir / "payload_properties.txt").read_bytes()
    stock_meta_pb = (stock_update / "META-INF/com/android/metadata.pb").read_bytes()
    care = care_map((stock_update / "care_map.pb").read_bytes(), new_images, fingerprints)
    apex = (stock_update / "apex_info.pb").read_bytes()
    otacert = (stock_update / "META-INF/com/android/otacert").read_bytes()
    msz, mdsz = struct.unpack(">QI", payload[12:24])
    placeholder = {"ota-property-files": " " * 200, "ota-streaming-property-files": " " * 200}
    offsets = None
    for _ in range(3):
        cur = offsets or placeholder
        text = prop_text({**meta, "ota-required-cache": "0", "ota-type": "AB",
                          "ota-property-files": cur["ota-property-files"],
                          "ota-streaming-property-files": cur["ota-streaming-property-files"]})
        pb = metadata_pb(stock_meta_pb, cur, meta, partition_states)
        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_STORED) as z:
            order = [("META-INF/com/android/metadata", text), ("META-INF/com/android/metadata.pb", pb),
                     ("META-INF/com/android/otacert", otacert), ("apex_info.pb", apex), ("care_map.pb", care),
                     ("payload.bin", payload), ("payload_properties.txt", props)]
            for name, data in order:
                zi = zipfile.ZipInfo(name, (2009, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_STORED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, data)
            infos = {i.filename: i for i in z.infolist()}
        def ent(n, f): return f"{f}:{data_offset(infos[n])}:{infos[n].file_size}"
        stream = [ent("payload.bin", "payload.bin"), ent("payload_properties.txt", "payload_properties.txt"),
                  ent("apex_info.pb", "apex_info.pb"), ent("care_map.pb", "care_map.pb"),
                  ent("META-INF/com/android/metadata", "metadata"), ent("META-INF/com/android/metadata.pb", "metadata.pb")]
        pm = f"payload_metadata.bin:{data_offset(infos['payload.bin'])}:{24 + msz + mdsz}"
        new = {"ota-streaming-property-files": ",".join(stream), "ota-property-files": ",".join([pm] + stream)}
        new = {k: v + " " * (200 - len(v)) for k, v in new.items()}
        if new == offsets:
            break
        offsets = new
    return {"zip": str(out_zip), "size": out_zip.stat().st_size, "property_files": offsets["ota-property-files"].strip()}


def main() -> int:
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-dir", type=Path, required=True); ap.add_argument("--stock-update", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True); ap.add_argument("--layout-product", type=Path, required=True)
    ap.add_argument("--image-size", action="append", required=True, metavar="NAME=BYTES_BEFORE_FOOTER")
    a = ap.parse_args()
    def prop(file: Path, key: str) -> str:
        for line in file.read_text().splitlines():
            if line.startswith(key + "="): return line.split("=", 1)[1]
        raise KeyError(key)
    p = a.layout_product
    fp = {"system": prop(p / "system/build.prop", "ro.system.build.fingerprint"),
          "system_ext": prop(p / "system_ext/etc/build.prop", "ro.system_ext.build.fingerprint"),
          "product": prop(p / "product/etc/build.prop", "ro.product.build.fingerprint")}
    ts = prop(p / "system/build.prop", "ro.system.build.date.utc")
    meta = {"post-build": fp["system"], "post-build-incremental": prop(p / "system/build.prop", "ro.build.version.incremental"),
            "post-device-version": "V2", "post-sdk-level": prop(p / "system/build.prop", "ro.build.version.sdk"),
            "post-security-patch-level": prop(p / "system/build.prop", "ro.build.version.security_patch"),
            "post-timestamp": ts, "pre-device": "QCM6125"}
    states = {n: ("", "qssi", fp[n], ts) for n in fp}
    sizes = {n: int(b) for n, _, b in (i.partition("=") for i in a.image_size)}
    print(json.dumps(build(a.update_dir, a.stock_update, a.out, sizes, fp, meta, states), indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
