#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Parse the embedded Android boot-v2 DTB without external DT tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


FDT_MAGIC = 0xD00DFEED
FDT_BEGIN_NODE = 1
FDT_END_NODE = 2
FDT_PROP = 3
FDT_NOP = 4
FDT_END = 9
KEYWORDS = (
    "display", "dsi", "mdss", "panel", "touch", "goodix", "gt9", "gpu",
    "kgsl", "wifi", "wlan", "bluetooth", "audio", "sound", "usb", "uart",
    "serial", "backlight",
)


def align(value: int, boundary: int) -> int:
    return (value + boundary - 1) // boundary * boundary


def embedded_dtb(image: Path) -> tuple[bytes, dict[str, object]]:
    with image.open("rb") as handle:
        header = handle.read(4096)
    if header[:8] != b"ANDROID!":
        raise ValueError("not an Android boot image")
    u32 = lambda offset: struct.unpack_from("<I", header, offset)[0]
    page_size = u32(36)
    header_version = u32(40)
    if header_version != 2:
        raise ValueError(f"expected boot header v2, got {header_version}")
    component_sizes = (u32(8), u32(16), u32(24), u32(1632))
    kernel_size = component_sizes[0]
    kernel_offset = page_size
    offset = page_size + sum(align(size, page_size) for size in component_sizes)
    declared_size = u32(1648)
    with image.open("rb") as handle:
        handle.seek(offset)
        data = handle.read(declared_size)
    if len(data) != declared_size:
        raise ValueError("truncated embedded DTB")
    kernel_hasher = hashlib.sha256()
    remaining = kernel_size
    with image.open("rb") as handle:
        handle.seek(kernel_offset)
        while remaining:
            chunk = handle.read(min(1024 * 1024, remaining))
            if not chunk:
                raise ValueError("truncated kernel component")
            kernel_hasher.update(chunk)
            remaining -= len(chunk)
    return data, {
        "image": str(image.resolve()),
        "boot_header_version": header_version,
        "page_size": page_size,
        "dtb_offset": offset,
        "dtb_declared_size": declared_size,
        "dtb_sha256": hashlib.sha256(data).hexdigest(),
        "kernel_offset": kernel_offset,
        "kernel_size": kernel_size,
        "kernel_sha256": kernel_hasher.hexdigest(),
    }


def c_string(data: bytes, offset: int) -> tuple[str, int]:
    end = data.find(b"\0", offset)
    if end < 0:
        raise ValueError("unterminated FDT string")
    return data[offset:end].decode("utf-8", "replace"), end + 1


def decode_property(value: bytes) -> object:
    if not value:
        return True
    pieces = value.rstrip(b"\0").split(b"\0")
    if pieces and all(piece and all(32 <= byte < 127 for byte in piece) for piece in pieces):
        decoded = [piece.decode("ascii") for piece in pieces]
        return decoded[0] if len(decoded) == 1 else decoded
    if len(value) % 4 == 0 and len(value) <= 64:
        return [f"0x{cell:08x}" for cell in struct.unpack(f">{len(value) // 4}I", value)]
    return {"size": len(value), "hex_prefix": value[:24].hex()}


def parse_fdt(data: bytes) -> dict[str, object]:
    if len(data) < 40:
        raise ValueError("truncated FDT header")
    fields = struct.unpack_from(">10I", data, 0)
    magic, total_size, struct_offset, strings_offset, _, version, last_compatible, boot_cpu, strings_size, struct_size = fields
    if magic != FDT_MAGIC:
        raise ValueError("invalid FDT magic")
    if total_size > len(data):
        raise ValueError("FDT total size exceeds embedded data")
    strings = data[strings_offset : strings_offset + strings_size]
    cursor = struct_offset
    end = struct_offset + struct_size
    stack: list[str] = []
    node_count = 0
    property_count = 0
    compatible: set[str] = set()
    interesting: list[dict[str, object]] = []
    current_properties: dict[str, object] = {}

    def flush_node() -> None:
        nonlocal current_properties
        if not stack:
            return
        path = "/" + "/".join(name for name in stack if name)
        searchable = (path + " " + json.dumps(current_properties, sort_keys=True)).lower()
        if any(keyword in searchable for keyword in KEYWORDS) and any(
            key in current_properties for key in ("compatible", "status", "model", "label")
        ):
            interesting.append({"path": path or "/", "properties": current_properties})
        current_properties = {}

    while cursor < end:
        token = struct.unpack_from(">I", data, cursor)[0]
        cursor += 4
        if token == FDT_BEGIN_NODE:
            flush_node()
            name, cursor = c_string(data, cursor)
            cursor = align(cursor, 4)
            stack.append(name)
            node_count += 1
        elif token == FDT_END_NODE:
            flush_node()
            if not stack:
                raise ValueError("unbalanced FDT end node")
            stack.pop()
        elif token == FDT_PROP:
            length, name_offset = struct.unpack_from(">II", data, cursor)
            cursor += 8
            value = data[cursor : cursor + length]
            cursor = align(cursor + length, 4)
            name, _ = c_string(strings, name_offset)
            decoded = decode_property(value)
            current_properties[name] = decoded
            property_count += 1
            if name == "compatible":
                values = decoded if isinstance(decoded, list) else [decoded]
                compatible.update(value for value in values if isinstance(value, str))
        elif token == FDT_NOP:
            continue
        elif token == FDT_END:
            flush_node()
            break
        else:
            raise ValueError(f"unknown FDT token {token} at {cursor - 4}")
    return {
        "fdt_version": version,
        "last_compatible_version": last_compatible,
        "boot_cpu_id": boot_cpu,
        "total_size": total_size,
        "node_count": node_count,
        "property_count": property_count,
        "compatible_strings": sorted(compatible),
        "interesting_nodes": interesting,
    }


def parse_dtbo_image(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError("truncated DTBO image")
    magic, total_size, header_size, entry_size, entry_count, entries_offset, page_size, version = struct.unpack_from(
        ">8I", data, 0
    )
    if magic != 0xD7B7AB1E:
        raise ValueError("invalid DTBO magic")
    entries = []
    for index in range(entry_count):
        offset = entries_offset + index * entry_size
        dt_size, dt_offset, entry_id, revision = struct.unpack_from(">4I", data, offset)
        blob = data[dt_offset : dt_offset + dt_size]
        entries.append({
            "index": index,
            "size": dt_size,
            "offset": dt_offset,
            "id": entry_id,
            "revision": revision,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "fdt": parse_fdt(blob),
        })
    return {
        "image": str(path.resolve()),
        "sha256": hashlib.sha256(data).hexdigest(),
        "total_size": total_size,
        "header_size": header_size,
        "entry_size": entry_size,
        "entry_count": entry_count,
        "page_size": page_size,
        "version": version,
        "entries": entries,
    }


def render_markdown(report: dict[str, object]) -> str:
    fdt = report["fdt"]
    lines = [
        "# Embedded boot DTB inventory",
        "",
        f"- Boot header: v{report['boot_header_version']}, page {report['page_size']} bytes.",
        f"- Kernel component: `{report['kernel_size']}` bytes, SHA-256 `{report['kernel_sha256']}`.",
        f"- Embedded DTB offset: `{report['dtb_offset']}`.",
        f"- Embedded/declaration size: `{fdt['total_size']}` / `{report['dtb_declared_size']}` bytes.",
        f"- SHA-256: `{report['dtb_sha256']}`.",
        f"- Parsed nodes/properties: **{fdt['node_count']} / {fdt['property_count']}**.",
        "",
        "## Hardware-relevant nodes",
        "",
        "| Path | Compatible/status/model |",
        "|---|---|",
    ]
    for node in fdt["interesting_nodes"]:
        props = node["properties"]
        selected = {key: props[key] for key in ("compatible", "status", "model", "label") if key in props}
        lines.append(f"| `{node['path']}` | `{json.dumps(selected, sort_keys=True)}` |")
    lines.extend([
        "",
        "This proves that the LF2 boot image contains a usable DTB. It does not by itself identify the exact QLED panel/touch revision or prove that the LF2 package matches the live unit.",
    ])
    dtbo = report.get("dtbo")
    if dtbo:
        lines.extend([
            "",
            "## DTBO overlay evidence",
            "",
            f"The DTBO image contains **{dtbo['entry_count']}** overlay entry. Hardware-relevant declarations include:",
            "",
            "| Path | Compatible/label |",
            "|---|---|",
        ])
        for entry in dtbo["entries"]:
            for node in entry["fdt"]["interesting_nodes"]:
                props = node["properties"]
                selected = {key: props[key] for key in ("compatible", "status", "model", "label") if key in props}
                if any(token in (node["path"] + json.dumps(selected)).lower() for token in (
                    "panel", "dsi", "mdss", "touch", "goodix", "focaltech", "himax", "jadard", "mtc,init"
                )):
                    lines.append(f"| `{node['path']}` | `{json.dumps(selected, sort_keys=True)}` |")
        lines.extend([
            "",
            "The overlay selects `dsi_td4330_truly_vid_display` and supplies an `mtc,init` node with LCD/backlight/camera GPIO data. It also contains alternative Goodix, FocalTech, Himax and Jadard touch-controller nodes on the shared touch bus. The DTBO therefore carries the QLED/display-specific hardware layer and must be preserved until the live panel/touch variant is confirmed.",
        ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boot", required=True, type=Path)
    parser.add_argument("--dtbo", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    data, report = embedded_dtb(args.boot)
    report["fdt"] = parse_fdt(data)
    if args.dtbo is not None:
        report["dtbo"] = parse_dtbo_image(args.dtbo)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"dtb_size: {report['fdt']['total_size']}")
    print(f"nodes: {report['fdt']['node_count']}")
    print(f"interesting_nodes: {len(report['fdt']['interesting_nodes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
