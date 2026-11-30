#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Build and round-trip a tiny unsigned CrAU v2 payload for offline smoke testing."""

from __future__ import annotations

import argparse
import base64
import bz2
import hashlib
import json
import lzma
from pathlib import Path
import struct
from typing import Any
import zipfile

try:
    from tools.analyze_ota_payload import first, parse_message, text_field, values
except ModuleNotFoundError:  # Direct execution from the tools directory.
    from analyze_ota_payload import first, parse_message, text_field, values


BLOCK_SIZE = 4096


def encode_varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("negative varint")
    encoded = bytearray()
    while value >= 0x80:
        encoded.append((value & 0x7F) | 0x80)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def field_varint(number: int, value: int) -> bytes:
    return encode_varint((number << 3) | 0) + encode_varint(value)


def field_bytes(number: int, value: bytes) -> bytes:
    return encode_varint((number << 3) | 2) + encode_varint(len(value)) + value


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def build_payload(image: bytes, partition_name: str = "smoke") -> tuple[bytes, bytes]:
    if len(image) % BLOCK_SIZE:
        raise ValueError("image size must be block aligned")
    compressed = lzma.compress(image, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32)
    extent = field_varint(1, 0) + field_varint(2, len(image) // BLOCK_SIZE)
    operation = b"".join([
        field_varint(1, 8),
        field_varint(2, 0),
        field_varint(3, len(compressed)),
        field_bytes(6, extent),
        field_varint(7, len(image)),
        field_bytes(8, sha256(compressed)),
    ])
    partition_info = field_varint(1, len(image)) + field_bytes(2, sha256(image))
    partition = b"".join([
        field_bytes(1, partition_name.encode("utf-8")),
        field_bytes(7, partition_info),
        field_bytes(8, operation),
    ])
    manifest = b"".join([
        field_varint(3, BLOCK_SIZE),
        field_varint(12, 0),
        field_bytes(13, partition),
        field_varint(16, 0),
    ])
    header = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0)
    return header + manifest + compressed, manifest


def payload_properties(payload: bytes, manifest: bytes) -> str:
    metadata_size = 24 + len(manifest)
    entries = {
        "FILE_HASH": base64.b64encode(sha256(payload)).decode("ascii"),
        "FILE_SIZE": str(len(payload)),
        "METADATA_HASH": base64.b64encode(sha256(payload[:metadata_size])).decode("ascii"),
        "METADATA_SIZE": str(metadata_size),
    }
    return "\n".join(f"{key}={value}" for key, value in entries.items()) + "\n"


def extract_payload(payload: bytes) -> dict[str, bytes]:
    if len(payload) < 24 or payload[:4] != b"CrAU":
        raise ValueError("not a CrAU payload")
    version, manifest_size, metadata_signature_size = struct.unpack(">QQI", payload[4:24])
    if version != 2:
        raise ValueError(f"unsupported payload version {version}")
    manifest_start = 24
    manifest_end = manifest_start + manifest_size
    data_start = manifest_end + metadata_signature_size
    manifest = parse_message(payload[manifest_start:manifest_end])
    block_size = int(first(manifest, 3, BLOCK_SIZE))
    extracted: dict[str, bytes] = {}
    for raw_partition in values(manifest, 13):
        if not isinstance(raw_partition, bytes):
            continue
        partition = parse_message(raw_partition)
        name = text_field(partition, 1)
        info_raw = first(partition, 7)
        if not isinstance(info_raw, bytes):
            raise ValueError(f"{name}: missing partition info")
        info = parse_message(info_raw)
        target_size = int(first(info, 1, 0))
        target_hash = first(info, 2)
        output = bytearray(target_size)
        for raw_operation in values(partition, 8):
            if not isinstance(raw_operation, bytes):
                continue
            operation = parse_message(raw_operation)
            operation_type = int(first(operation, 1, 0))
            offset = int(first(operation, 2, 0))
            length = int(first(operation, 3, 0))
            blob = payload[data_start + offset : data_start + offset + length]
            blob_hash = first(operation, 8)
            if isinstance(blob_hash, bytes) and sha256(blob) != blob_hash:
                raise ValueError(f"{name}: operation data hash mismatch")
            if operation_type == 0:
                decoded = blob
            elif operation_type == 1:
                decoded = bz2.decompress(blob)
            elif operation_type == 8:
                decoded = lzma.decompress(blob, format=lzma.FORMAT_XZ)
            else:
                raise ValueError(f"{name}: unsupported smoke-test operation {operation_type}")
            cursor = 0
            for raw_extent in values(operation, 6):
                if not isinstance(raw_extent, bytes):
                    continue
                extent = parse_message(raw_extent)
                start = int(first(extent, 1, 0)) * block_size
                count = int(first(extent, 2, 0)) * block_size
                output[start : start + count] = decoded[cursor : cursor + count]
                cursor += count
            if cursor != len(decoded):
                raise ValueError(f"{name}: decoded data does not match destination extents")
        result = bytes(output)
        if isinstance(target_hash, bytes) and sha256(result) != target_hash:
            raise ValueError(f"{name}: final image hash mismatch")
        extracted[name] = result
    return extracted


def run(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    source_image = b"".join(
        hashlib.sha256(f"LF2 offline OTA smoke block {index}".encode()).digest() * 128
        for index in range(4)
    )
    payload, manifest = build_payload(source_image)
    properties = payload_properties(payload, manifest)
    zip_path = output_dir / "mini-ota.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("update/payload.bin", payload)
        archive.writestr("update/payload_properties.txt", properties)
    with zipfile.ZipFile(zip_path, "r") as archive:
        names = archive.namelist()
        unpacked_payload = archive.read("update/payload.bin")
        unpacked_properties = archive.read("update/payload_properties.txt").decode("utf-8")
    extracted = extract_payload(unpacked_payload)
    extracted_image = extracted["smoke"]
    (output_dir / "source-smoke.img").write_bytes(source_image)
    (output_dir / "smoke.img").write_bytes(source_image)
    (output_dir / "extracted-smoke.img").write_bytes(extracted_image)
    (output_dir / "payload.bin").write_bytes(unpacked_payload)
    (output_dir / "payload_properties.txt").write_text(unpacked_properties, encoding="utf-8")
    checks = {
        "zip_members_exact": names == ["update/payload.bin", "update/payload_properties.txt"],
        "payload_survived_zip": unpacked_payload == payload,
        "properties_survived_zip": unpacked_properties == properties,
        "image_byte_identical": extracted_image == source_image,
        "image_sha256_identical": sha256(extracted_image) == sha256(source_image),
    }
    report = {
        "schema_version": 1,
        "classification": "LOCAL UNSIGNED OTA FORMAT SMOKE TEST",
        "result": "PASS" if all(checks.values()) else "FAIL",
        "scope": {
            "payload_format": "CrAU v2 full payload",
            "operation": "REPLACE_XZ",
            "partition": "smoke",
            "target_size": len(source_image),
            "signed": False,
            "uses_aosp_releasetools": False,
        },
        "artifacts": {
            "zip": str(zip_path.resolve()),
            "payload": str((output_dir / "payload.bin").resolve()),
            "source_image": str((output_dir / "source-smoke.img").resolve()),
            "extracted_image": str((output_dir / "extracted-smoke.img").resolve()),
        },
        "checks": checks,
        "limits": [
            "Does not test AOSP target_files or ota_from_target_files.",
            "Does not test payload, AVB, or outer ZIP signatures.",
            "Does not establish update_engine or bootloader acceptance.",
        ],
    }
    (output_dir / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.output_dir)
    print(f"result: {report['result']}")
    for name, passed in report["checks"].items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")
    return 0 if report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
