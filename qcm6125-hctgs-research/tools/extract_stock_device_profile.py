#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Extract a small, hash-inventoried device profile from stock firmware images.

Only an allowlist of text metadata is copied out of the large ext4 images.  Boot,
DTBO and AVB images are inspected in place and are never duplicated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path


GENERATED_MARKER = ".librehu-generated"
TEXT_ARTIFACTS = {
    "system": (
        "/system/build.prop",
        "/system/etc/vintf/compatibility_matrix.3.xml",
        "/system/etc/vintf/compatibility_matrix.4.xml",
        "/system/etc/vintf/compatibility_matrix.5.xml",
        "/system/etc/vintf/compatibility_matrix.6.xml",
        "/system/etc/vintf/compatibility_matrix.7.xml",
        "/system/etc/vintf/manifest.xml",
        "/system/etc/vintf/compatibility_matrix.device.xml",
        "/system/etc/vintf/manifest/android.frameworks.stats@1.0-service.xml",
        "/system/etc/vintf/manifest/android.hidl.allocator@1.0-service.xml",
        "/system/etc/vintf/manifest/android.system.keystore2-service.xml",
        "/system/etc/vintf/manifest/android.system.suspend@1.0-service.xml",
        "/system/etc/vintf/manifest/manifest_android.frameworks.cameraservice.service@2.2.xml",
        "/system/etc/vintf/manifest/manifest_media_c2_software.xml",
        "/system/etc/vintf/manifest/secure_element-service.xml",
        "/system/etc/selinux/mapping/30.0.cil",
        "/system/etc/selinux/mapping/30.0.compat.cil",
        "/system/etc/selinux/plat_file_contexts",
        "/system/etc/selinux/plat_hwservice_contexts",
        "/system/etc/selinux/plat_property_contexts",
        "/system/etc/selinux/plat_service_contexts",
    ),
    "system_ext": (
        "/etc/build.prop",
        "/etc/vintf/manifest.xml",
        "/etc/vintf/manifest/atcmdfwd-saidl.xml",
        "/etc/vintf/manifest/vendor.qti.hardware.sigma_miracast.xml",
        "/etc/vintf/manifest/vendor.qti.qesdsys.service.xml",
        "/etc/selinux/system_ext_file_contexts",
        "/etc/selinux/system_ext_hwservice_contexts",
        "/etc/selinux/system_ext_property_contexts",
        "/etc/selinux/system_ext_seapp_contexts",
        "/etc/selinux/system_ext_service_contexts",
        "/etc/selinux/system_ext_sepolicy.cil",
    ),
    "product": ("/etc/build.prop",),
    "vendor": (
        "/build.prop",
        "/etc/vintf/manifest.xml",
        "/etc/vintf/compatibility_matrix.xml",
        "/etc/fstab.default",
        "/etc/fstab.emmc",
        "/ueventd.rc",
        "/etc/vintf/manifest/android.hardware.atrace@1.0-service.xml",
        "/etc/vintf/manifest/android.hardware.boot@1.1.xml",
        "/etc/vintf/manifest/android.hardware.cas@1.2-service.xml",
        "/etc/vintf/manifest/android.hardware.gnss@2.1-service-qti.xml",
        "/etc/vintf/manifest/android.hardware.graphics.composer-qti-display.xml",
        "/etc/vintf/manifest/android.hardware.graphics.mapper-impl-qti-display.xml",
        "/etc/vintf/manifest/android.hardware.health@2.1.xml",
        "/etc/vintf/manifest/android.hardware.keymaster@4.1-service-default-qti.xml",
        "/etc/vintf/manifest/android.hardware.lights-qti.xml",
        "/etc/vintf/manifest/android.hardware.mtc.mfi@1.0-service.xml",
        "/etc/vintf/manifest/android.hardware.neuralnetworks@1.3-service-qti.xml",
        "/etc/vintf/manifest/android.hardware.sensors@2.0-multihal.xml",
        "/etc/vintf/manifest/android.hardware.usb@1.0-service.xml",
        "/etc/vintf/manifest/android.hardware.wifi.hostapd.xml",
        "/etc/vintf/manifest/android.hardware.wifi@1.0-service.xml",
        "/etc/vintf/manifest/manifest.xml",
        "/etc/vintf/manifest/manifest_android.hardware.drm@1.3-service.clearkey.xml",
        "/etc/vintf/manifest/power.xml",
        "/etc/vintf/manifest/vendor.qti.gnss@4.0-service.xml",
        "/etc/vintf/manifest/vendor.qti.hardware.display.allocator-service.xml",
        "/etc/vintf/manifest/vendor.qti.hardware.servicetracker@1.2-service.xml",
        "/etc/vintf/manifest/vendor.qti.hardware.wifi.wifimyftm@1.0-service.xml",
        "/etc/selinux/plat_sepolicy_vers.txt",
        "/etc/selinux/vendor_file_contexts",
        "/etc/selinux/vendor_hwservice_contexts",
        "/etc/selinux/vendor_property_contexts",
        "/etc/selinux/vendor_seapp_contexts",
        "/etc/selinux/vendor_service_contexts",
        "/etc/selinux/vndservice_contexts",
        "/etc/selinux/vendor_sepolicy.cil",
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_boot_header(data: bytes) -> dict[str, object]:
    if len(data) < 608:
        raise ValueError("boot header is truncated")
    if data[:8] != b"ANDROID!":
        raise ValueError("not an Android boot image")

    def u32(offset: int) -> int:
        return struct.unpack_from("<I", data, offset)[0]

    def c_string(start: int, size: int) -> str:
        return data[start : start + size].split(b"\0", 1)[0].decode("ascii", "replace")

    os_version_raw = u32(44)
    version = os_version_raw >> 11
    patch = os_version_raw & 0x7FF
    return {
        "magic": "ANDROID!",
        "kernel_size": u32(8),
        "kernel_address": u32(12),
        "ramdisk_size": u32(16),
        "ramdisk_address": u32(20),
        "second_size": u32(24),
        "second_address": u32(28),
        "tags_address": u32(32),
        "page_size": u32(36),
        "header_version": u32(40),
        "os_version_raw": os_version_raw,
        "os_version": (
            f"{(version >> 14) & 0x7F}.{(version >> 7) & 0x7F}.{version & 0x7F}"
        ),
        "os_patch_level": f"{2000 + (patch >> 4):04d}-{patch & 0xF:02d}",
        "board_name": c_string(48, 16),
        "cmdline": c_string(64, 512),
    }


def inspect_boot_image(path: Path) -> dict[str, object]:
    with path.open("rb") as handle:
        header = parse_boot_header(handle.read(4096))
    return {
        "source": str(path.resolve()),
        "size": path.stat().st_size,
        "sha256": sha256_file(path),
        "header": header,
    }


def inspect_container_image(path: Path, expected_magic: bytes) -> dict[str, object]:
    with path.open("rb") as handle:
        magic = handle.read(4)
    if magic != expected_magic:
        raise ValueError(f"unexpected magic in {path}: {magic.hex()}")
    return {
        "source": str(path.resolve()),
        "size": path.stat().st_size,
        "sha256": sha256_file(path),
        "magic_hex": magic.hex(),
    }


def protobuf_fields(data: bytes) -> list[tuple[int, int, int | bytes]]:
    """Decode enough protobuf wire format for update_engine metadata."""
    fields: list[tuple[int, int, int | bytes]] = []
    offset = 0

    def varint() -> int:
        nonlocal offset
        value = 0
        for shift in range(0, 70, 7):
            if offset >= len(data):
                raise ValueError("truncated protobuf varint")
            byte = data[offset]
            offset += 1
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return value
        raise ValueError("oversized protobuf varint")

    while offset < len(data):
        tag = varint()
        number, wire = tag >> 3, tag & 7
        if number == 0:
            raise ValueError("invalid protobuf field number")
        if wire == 0:
            value: int | bytes = varint()
        elif wire == 1:
            if offset + 8 > len(data):
                raise ValueError("truncated protobuf fixed64")
            value = data[offset : offset + 8]
            offset += 8
        elif wire == 2:
            size = varint()
            if offset + size > len(data):
                raise ValueError("truncated protobuf bytes")
            value = data[offset : offset + size]
            offset += size
        elif wire == 5:
            if offset + 4 > len(data):
                raise ValueError("truncated protobuf fixed32")
            value = data[offset : offset + 4]
            offset += 4
        else:
            raise ValueError(f"unsupported protobuf wire type: {wire}")
        fields.append((number, wire, value))
    return fields


def parse_payload_manifest(data: bytes) -> dict[str, object]:
    partitions: list[dict[str, object]] = []
    groups: list[dict[str, object]] = []
    snapshot_enabled: bool | None = None
    max_timestamp: int | None = None
    for number, wire, value in protobuf_fields(data):
        if number == 13 and wire == 2 and isinstance(value, bytes):
            name = None
            new_size = None
            for part_number, part_wire, part_value in protobuf_fields(value):
                if part_number == 1 and part_wire == 2 and isinstance(part_value, bytes):
                    name = part_value.decode("utf-8")
                elif part_number == 7 and part_wire == 2 and isinstance(part_value, bytes):
                    for info_number, info_wire, info_value in protobuf_fields(part_value):
                        if info_number == 1 and info_wire == 0 and isinstance(info_value, int):
                            new_size = info_value
            if name is not None:
                partitions.append({"name": name, "new_size": new_size})
        elif number == 14 and wire == 0 and isinstance(value, int):
            max_timestamp = value
        elif number == 15 and wire == 2 and isinstance(value, bytes):
            for dynamic_number, dynamic_wire, dynamic_value in protobuf_fields(value):
                if dynamic_number == 1 and dynamic_wire == 2 and isinstance(dynamic_value, bytes):
                    group_name = None
                    group_size = None
                    partition_names: list[str] = []
                    for group_number, group_wire, group_value in protobuf_fields(dynamic_value):
                        if group_number == 1 and group_wire == 2 and isinstance(group_value, bytes):
                            group_name = group_value.decode("utf-8")
                        elif group_number == 2 and group_wire == 0 and isinstance(group_value, int):
                            group_size = group_value
                        elif group_number == 3 and group_wire == 2 and isinstance(group_value, bytes):
                            partition_names.append(group_value.decode("utf-8"))
                    groups.append({
                        "name": group_name,
                        "size": group_size,
                        "partitions": partition_names,
                    })
                elif dynamic_number == 2 and dynamic_wire == 0 and isinstance(dynamic_value, int):
                    snapshot_enabled = bool(dynamic_value)
    return {
        "partitions": partitions,
        "max_timestamp": max_timestamp,
        "dynamic_partition_metadata": {
            "groups": groups,
            "snapshot_enabled": snapshot_enabled,
        },
    }


def inspect_payload(path: Path) -> dict[str, object]:
    with path.open("rb") as handle:
        header = handle.read(24)
        if len(header) != 24 or header[:4] != b"CrAU":
            raise ValueError(f"not an Android OTA payload: {path}")
        version, manifest_size, metadata_signature_size = struct.unpack(">QQI", header[4:24])
        if manifest_size > 16 * 1024 * 1024:
            raise ValueError("implausibly large OTA manifest")
        manifest = handle.read(manifest_size)
        if len(manifest) != manifest_size:
            raise ValueError("truncated OTA manifest")
    return {
        "source": str(path.resolve()),
        "size": path.stat().st_size,
        "sha256": sha256_file(path),
        "payload_version": version,
        "manifest_size": manifest_size,
        "metadata_signature_size": metadata_signature_size,
        "manifest": parse_payload_manifest(manifest),
    }


def debugfs_cat(image: Path, internal_path: str) -> bytes:
    result = subprocess.run(
        ["debugfs", "-R", f"cat {internal_path}", str(image)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"debugfs could not read {internal_path} from {image}: {detail}")
    return result.stdout


def extract_profile(
    images: dict[str, Path],
    boot: Path,
    recovery: Path,
    dtbo: Path,
    vbmeta: Path,
    vbmeta_system: Path,
    payload: Path,
    output: Path,
    replace: bool = False,
) -> Path:
    required = [*images.values(), boot, recovery, dtbo, vbmeta, vbmeta_system, payload]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise ValueError("missing firmware images: " + ", ".join(missing))
    if shutil.which("debugfs") is None:
        raise RuntimeError("debugfs is required")

    destination = output.resolve()
    if destination.exists():
        if not (destination / GENERATED_MARKER).is_file():
            raise ValueError(f"refusing to replace unmanaged destination: {destination}")
        if not replace:
            raise FileExistsError(f"generated destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=".stock-profile-", dir=destination.parent))
    inventory: list[dict[str, object]] = []
    try:
        for partition, paths in TEXT_ARTIFACTS.items():
            image = images[partition].resolve()
            for internal_path in paths:
                content = debugfs_cat(image, internal_path)
                relative = Path(partition) / internal_path.lstrip("/")
                target = staged / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                inventory.append({
                    "partition": partition,
                    "source_image": str(image),
                    "internal_path": internal_path,
                    "output": str(relative),
                    "size": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                })

        image_metadata = {
            "boot": inspect_boot_image(boot),
            "recovery": inspect_boot_image(recovery),
            "dtbo": inspect_container_image(dtbo, bytes.fromhex("d7b7ab1e")),
            "vbmeta": inspect_container_image(vbmeta, b"AVB0"),
            "vbmeta_system": inspect_container_image(vbmeta_system, b"AVB0"),
            "ota_payload": inspect_payload(payload),
        }
        (staged / "image-metadata.json").write_text(
            json.dumps(image_metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (staged / "inventory.json").write_text(
            json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (staged / GENERATED_MARKER).write_text(
            "Generated by tools/extract_stock_device_profile.py; rerun the tool instead of editing.\n",
            encoding="utf-8",
        )
        if destination.exists():
            shutil.rmtree(destination)
        os.replace(staged, destination)
    finally:
        if staged.exists():
            shutil.rmtree(staged)
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for partition in TEXT_ARTIFACTS:
        parser.add_argument(f"--{partition.replace('_', '-')}", required=True, type=Path)
    parser.add_argument("--boot", required=True, type=Path)
    parser.add_argument("--recovery", required=True, type=Path)
    parser.add_argument("--dtbo", required=True, type=Path)
    parser.add_argument("--vbmeta", required=True, type=Path)
    parser.add_argument("--vbmeta-system", required=True, type=Path)
    parser.add_argument("--payload", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    images = {partition: getattr(args, partition) for partition in TEXT_ARTIFACTS}
    target = extract_profile(
        images,
        args.boot,
        args.recovery,
        args.dtbo,
        args.vbmeta,
        args.vbmeta_system,
        args.payload,
        args.output,
        args.replace,
    )
    print(f"profile: {target}")
    print(f"text artifacts: {sum(len(paths) for paths in TEXT_ARTIFACTS.values())}")
    print("large images copied: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
