#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Analyze an Android CrAU v2 payload without external tools or network access."""

from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
from typing import Any


OPERATION_TYPES = {
    0: "REPLACE",
    1: "REPLACE_BZ",
    2: "MOVE",
    3: "BSDIFF",
    4: "SOURCE_COPY",
    5: "SOURCE_BSDIFF",
    6: "ZERO",
    7: "DISCARD",
    8: "REPLACE_XZ",
    9: "PUFFDIFF",
    10: "BROTLI_BSDIFF",
    11: "ZUCCHINI",
    12: "LZ4DIFF_BSDIFF",
    13: "LZ4DIFF_PUFFDIFF",
}
SOURCE_OPERATION_TYPES = {2, 3, 4, 5, 9, 10, 11, 12, 13}


def read_varint(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while position < len(data):
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, position
        shift += 7
        if shift >= 70:
            raise ValueError("invalid protobuf varint")
    raise ValueError("truncated protobuf varint")


def parse_message(data: bytes) -> list[tuple[int, int, int | bytes]]:
    fields: list[tuple[int, int, int | bytes]] = []
    position = 0
    while position < len(data):
        key, position = read_varint(data, position)
        number, wire_type = key >> 3, key & 7
        if number == 0:
            raise ValueError("invalid protobuf field zero")
        if wire_type == 0:
            value, position = read_varint(data, position)
        elif wire_type == 1:
            value = data[position : position + 8]
            position += 8
        elif wire_type == 2:
            length, position = read_varint(data, position)
            value = data[position : position + length]
            position += length
        elif wire_type == 5:
            value = data[position : position + 4]
            position += 4
        else:
            raise ValueError(f"unsupported protobuf wire type {wire_type}")
        if position > len(data):
            raise ValueError("truncated protobuf field")
        fields.append((number, wire_type, value))
    return fields


def values(message: list[tuple[int, int, int | bytes]], number: int) -> list[int | bytes]:
    return [value for field, _wire, value in message if field == number]


def first(message: list[tuple[int, int, int | bytes]], number: int, default: Any = None) -> Any:
    found = values(message, number)
    return found[0] if found else default


def text_field(message: list[tuple[int, int, int | bytes]], number: int, default: str = "") -> str:
    value = first(message, number)
    if value is None or not isinstance(value, bytes):
        return default
    return value.decode("utf-8", "strict")


def sha256_file(path: Path, limit: int | None = None) -> str:
    digest = hashlib.sha256()
    remaining = limit
    with path.open("rb") as stream:
        while remaining is None or remaining > 0:
            size = 1024 * 1024 if remaining is None else min(1024 * 1024, remaining)
            chunk = stream.read(size)
            if not chunk:
                break
            digest.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)
    if remaining not in (None, 0):
        raise ValueError(f"{path}: shorter than requested hash range")
    return digest.hexdigest()


def load_properties(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            result[key] = value
    return result


def b64_hex(value: str) -> str:
    return base64.b64decode(value, validate=True).hex()


def analyze(payload: Path, properties_path: Path | None = None, images: Path | None = None) -> dict[str, Any]:
    payload_size = payload.stat().st_size
    with payload.open("rb") as stream:
        header = stream.read(24)
        if len(header) != 24 or header[:4] != b"CrAU":
            raise ValueError("not a CrAU v2 payload")
        version, manifest_size = struct.unpack(">QQ", header[4:20])
        if version != 2:
            raise ValueError(f"unsupported CrAU version {version}")
        metadata_signature_size = struct.unpack(">I", header[20:24])[0]
        manifest_bytes = stream.read(manifest_size)
        if len(manifest_bytes) != manifest_size:
            raise ValueError("truncated payload manifest")
    manifest = parse_message(manifest_bytes)
    metadata_size = 24 + manifest_size
    data_offset = metadata_size + metadata_signature_size
    properties = load_properties(properties_path)
    file_sha256 = sha256_file(payload)
    metadata_sha256 = sha256_file(payload, metadata_size)

    groups: list[dict[str, Any]] = []
    partition_to_group: dict[str, str] = {}
    dynamic_raw = first(manifest, 15)
    snapshot_enabled = False
    vabc_enabled: bool | None = None
    vabc_compression_param: str | None = None
    cow_version: int | None = None
    if isinstance(dynamic_raw, bytes):
        dynamic = parse_message(dynamic_raw)
        snapshot_enabled = bool(first(dynamic, 2, 0))
        if first(dynamic, 3) is not None:
            vabc_enabled = bool(first(dynamic, 3))
        vabc_compression_param = text_field(dynamic, 4) or None
        if first(dynamic, 5) is not None:
            cow_version = int(first(dynamic, 5))
        for raw_group in values(dynamic, 1):
            if not isinstance(raw_group, bytes):
                continue
            group = parse_message(raw_group)
            names = [item.decode("utf-8") for item in values(group, 3) if isinstance(item, bytes)]
            entry = {"name": text_field(group, 1), "size": first(group, 2), "partitions": names}
            groups.append(entry)
            partition_to_group.update({name: entry["name"] for name in names})

    partitions: list[dict[str, Any]] = []
    for raw_partition in values(manifest, 13):
        if not isinstance(raw_partition, bytes):
            continue
        partition = parse_message(raw_partition)
        name = text_field(partition, 1)
        new_info_raw = first(partition, 7)
        if not isinstance(new_info_raw, bytes):
            raise ValueError(f"{name}: missing new partition info")
        new_info = parse_message(new_info_raw)
        operations = [parse_message(raw) for raw in values(partition, 8) if isinstance(raw, bytes)]
        operation_counts = Counter(int(first(operation, 1, 0)) for operation in operations)
        source_operations = 0
        for operation in operations:
            operation_type = int(first(operation, 1, 0))
            has_source_fields = bool(values(operation, 4)) or bool(first(operation, 5, 0)) or first(operation, 9) is not None
            if operation_type in SOURCE_OPERATION_TYPES or has_source_fields:
                source_operations += 1
        size = int(first(new_info, 1, 0))
        expected_hash_raw = first(new_info, 2)
        expected_hash = expected_hash_raw.hex() if isinstance(expected_hash_raw, bytes) else None
        image_check = None
        if images is not None:
            image_path = images / f"{name}.img"
            if image_path.is_file():
                actual_size = image_path.stat().st_size
                actual_hash = sha256_file(image_path)
                image_check = {
                    "path": str(image_path.resolve()),
                    "size": actual_size,
                    "sha256": actual_hash,
                    "size_matches": actual_size == size,
                    "sha256_matches": actual_hash == expected_hash,
                }
        partitions.append({
            "name": name,
            "target_size": size,
            "target_sha256": expected_hash,
            "group": partition_to_group.get(name),
            "postinstall": {
                "run": bool(first(partition, 2, 0)),
                "path": text_field(partition, 3) or None,
                "filesystem_type": text_field(partition, 4) or None,
                "optional": bool(first(partition, 9, 0)),
            },
            "operation_count": len(operations),
            "operation_types": {OPERATION_TYPES.get(key, str(key)): count for key, count in sorted(operation_counts.items())},
            "source_operation_count": source_operations,
            "has_old_partition_info": isinstance(first(partition, 6), bytes),
            "version": text_field(partition, 17) or None,
            "image_check": image_check,
        })

    group_usage = {}
    for group in groups:
        used = sum(item["target_size"] for item in partitions if item["name"] in group["partitions"])
        group_usage[group["name"]] = {"size": group["size"], "used": used, "free": group["size"] - used}

    property_checks: dict[str, bool] = {}
    if properties:
        property_checks = {
            "file_size": int(properties["FILE_SIZE"]) == payload_size,
            "file_hash": b64_hex(properties["FILE_HASH"]) == file_sha256,
            "metadata_size": int(properties["METADATA_SIZE"]) == metadata_size,
            "metadata_hash": b64_hex(properties["METADATA_HASH"]) == metadata_sha256,
        }
    image_checks = [item["image_check"] for item in partitions if item["image_check"] is not None]
    source_free = all(not item["has_old_partition_info"] and item["source_operation_count"] == 0 for item in partitions)
    return {
        "schema_version": 1,
        "classification": "READ-ONLY OFFLINE PAYLOAD ANALYSIS",
        "payload": {
            "path": str(payload.resolve()),
            "file_size": payload_size,
            "file_sha256": file_sha256,
            "version": version,
            "block_size": first(manifest, 3),
            "manifest_size": manifest_size,
            "metadata_size": metadata_size,
            "metadata_signature_size": metadata_signature_size,
            "data_offset": data_offset,
            "data_size": first(manifest, 4),
            "payload_signatures_size": first(manifest, 5),
            "minor_version": first(manifest, 12, 0),
            "max_timestamp": first(manifest, 14),
            "partial_update": bool(first(manifest, 16, 0)),
            "snapshot_enabled": snapshot_enabled,
            "vabc_enabled": vabc_enabled,
            "vabc_compression_param": vabc_compression_param,
            "cow_version": cow_version,
            "security_patch_level": text_field(manifest, 18) or None,
        },
        "properties": {"path": str(properties_path.resolve()) if properties_path else None, "checks": property_checks},
        "partitions": partitions,
        "dynamic_groups": groups,
        "dynamic_group_usage": group_usage,
        "conclusions": {
            "source_partition_data_required": not source_free,
            "payload_kind": "full" if source_free and first(manifest, 12, 0) == 0 else "delta_or_source_dependent",
            "all_property_checks_pass": bool(property_checks) and all(property_checks.values()),
            "all_supplied_image_checks_pass": bool(image_checks) and all(
                check["size_matches"] and check["sha256_matches"] for check in image_checks
            ),
            "supplied_image_count": len(image_checks),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    payload = report["payload"]
    conclusions = report["conclusions"]
    lines = [
        "# LF2 OTA payload manifest analysis",
        "",
        "- Classification: **READ-ONLY OFFLINE PAYLOAD ANALYSIS**.",
        f"- CrAU version `{payload['version']}`, manifest `{payload['manifest_size']}` bytes, block size `{payload['block_size']}` bytes.",
        f"- Payload kind: **{conclusions['payload_kind'].upper()}**; source partition data required: **{'yes' if conclusions['source_partition_data_required'] else 'no'}**.",
        f"- Partial-update flag: `{str(payload['partial_update']).lower()}`; snapshot updates enabled: `{str(payload['snapshot_enabled']).lower()}`.",
        f"- Payload-properties checks: **{'PASS' if conclusions['all_property_checks_pass'] else 'NOT VERIFIED'}**.",
        f"- Extracted-image size and SHA-256 checks: **{'PASS' if conclusions['all_supplied_image_checks_pass'] else 'NOT VERIFIED'}** ({conclusions['supplied_image_count']} images).",
        "",
        "## Partition manifest",
        "",
        "| Partition | Target size | Group | Postinstall | Source prerequisite |",
        "|---|---:|---|---|---|",
    ]
    for item in report["partitions"]:
        group = item["group"] or "static"
        postinstall = item["postinstall"]
        post = postinstall["path"] if postinstall["run"] else "no"
        source = "yes" if item["has_old_partition_info"] or item["source_operation_count"] else "no"
        lines.append(f"| `{item['name']}` | {item['target_size']:,} B | `{group}` | {post} | {source} |")
    lines.extend(["", "## Dynamic groups", ""])
    for group in report["dynamic_groups"]:
        usage = report["dynamic_group_usage"][group["name"]]
        lines.append(
            f"- `{group['name']}`: {group['size']:,} B total, {usage['used']:,} B used, "
            f"{usage['free']:,} B free; members: {', '.join(f'`{name}`' for name in group['partitions'])}."
        )
    lines.extend([
        "",
        "## Packaging decision",
        "",
        "The LF2 reference payload writes all 13 listed partitions and performs no postinstall step. "
        "Because its operations are source-free, the included partitions do not require matching old partition bytes. "
        "A stock-equivalent reconstruction still needs all 13 target images and consistent dynamic-partition metadata.",
        "",
        "A custom userspace-only target changes `system`, `system_ext` and `product`. Its verified target state must also "
        "include consistent `vbmeta_system` and `vbmeta` metadata. Any omitted target-slot partitions, especially `vendor`, "
        "`boot`, `dtbo` and `recovery`, must already match the selected AVB/layout baseline. This cannot be established from "
        "the payload alone.",
        "",
        "## Device-only gates",
        "",
        "- Read-only live `lpdump`/super geometry, active slot and target-slot state.",
        "- Exact live hashes/build identity for boot, DTBO, vbmeta, vbmeta_system, vendor and retained firmware partitions.",
        "- Bootloader/update_engine trust for a newly signed payload and AVB keys, including rollback behavior.",
        "- A tested backup/restore path before any write operation.",
        "",
        "No device write is authorized by this report.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("--properties", type=Path)
    parser.add_argument("--images", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.payload, args.properties, args.images)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"partitions: {len(report['partitions'])}")
    print(f"payload_kind: {report['conclusions']['payload_kind']}")
    print(f"properties: {'PASS' if report['conclusions']['all_property_checks_pass'] else 'NOT VERIFIED'}")
    print(f"images: {'PASS' if report['conclusions']['all_supplied_image_checks_pass'] else 'NOT VERIFIED'}")
    return 0 if report["conclusions"]["all_property_checks_pass"] and report["conclusions"]["all_supplied_image_checks_pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
