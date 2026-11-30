#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Verify the system-only Android 14 QCM6125/HCTGS bench candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


PRODUCT = "qcm6125_hctgs_gsi"
REQUIRED_FILES = (
    "system/system_ext/framework/hct-car-framework-compat.jar",
    "system/system_ext/priv-app/HctCarCompatService/HctCarCompatService.apk",
    "system/system_ext/etc/hct/read-only-replay.tsv",
    "system/system_ext/app/HCTControlInfo/HCTControlInfo.apk",
    "system/system_ext/app/HCTControlSettings/HCTControlSettings.apk",
    "system/system_ext/app/HCTWheelStudy/HCTWheelStudy.apk",
    "system/system_ext/bin/hwservicemanager",
    "system/system_ext/bin/hw/android.hidl.allocator@1.0-service",
    "system/etc/vintf/compatibility_matrix.device.xml",
)
STOCK_GROUP_BYTES = 6438256640


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def forbidden_outputs(product_out: Path) -> list[str]:
    forbidden: list[str] = []
    for path in product_out.iterdir():
        if not path.is_file():
            continue
        name = path.name
        if (
            name.endswith(".img") and name != "system.img"
            or name.startswith("ota") and name.endswith(".zip")
            or "target_files" in name and name.endswith(".zip")
        ):
            forbidden.append(str(path))
    return sorted(forbidden)


def parse_properties(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def verify_image_payload(debugfs: Path, image: Path, relative_paths: tuple[str, ...]) -> dict[str, str]:
    """Prove that required files are in the ext4 image, not only in PRODUCT_OUT."""
    verified: dict[str, str] = {}
    for relative in relative_paths:
        image_path = f"/{relative}"
        result = subprocess.run(
            [str(debugfs.resolve()), "-R", f"stat {image_path}", str(image.resolve())],
            text=True,
            capture_output=True,
            check=False,
        )
        combined = result.stdout + result.stderr
        if result.returncode != 0 or "File not found" in combined or "Inode:" not in combined:
            raise ValueError(f"required payload absent from system.img: {image_path}")
        inode_line = next(line.strip() for line in combined.splitlines() if "Inode:" in line)
        verified[image_path] = inode_line
    return verified


def verify(out_dir: Path, avbtool: Path, debugfs: Path, candidate_stage: Path) -> dict[str, object]:
    product_out = out_dir.resolve() / "target/product" / PRODUCT
    image = product_out / "system.img"
    if not image.is_file() or image.stat().st_size == 0:
        raise FileNotFoundError(image)
    forbidden = forbidden_outputs(product_out)
    if forbidden:
        raise ValueError(f"forbidden candidate outputs: {forbidden}")

    artifacts: dict[str, object] = {}
    for relative in REQUIRED_FILES:
        path = product_out / relative
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(path)
        artifacts[relative] = {
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }

    private = {
        "HCTControlInfo": candidate_stage / "HCTControlInfo/HCTControlInfo.apk",
        "HCTControlSettings": candidate_stage / "HCTControlSettings/HCTControlSettings.apk",
        "HCTWheelStudy": candidate_stage / "HCTWheelStudy/HCTWheelStudy.apk",
    }
    installed = {
        "HCTControlInfo": product_out / "system/system_ext/app/HCTControlInfo/HCTControlInfo.apk",
        "HCTControlSettings": product_out / "system/system_ext/app/HCTControlSettings/HCTControlSettings.apk",
        "HCTWheelStudy": product_out / "system/system_ext/app/HCTWheelStudy/HCTWheelStudy.apk",
    }
    stock_imports: dict[str, object] = {}
    for name in private:
        source_hash = sha256(private[name])
        installed_hash = sha256(installed[name])
        if source_hash != installed_hash:
            raise ValueError(f"installed candidate APK changed: {name}")
        stock_imports[name] = {"sha256": source_hash, "byte_identical": True}

    result = subprocess.run(
        [str(avbtool.resolve()), "info_image", "--image", str(image.resolve())],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"avbtool failed ({result.returncode}): {result.stderr[-2000:]}")
    avb_lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not any("Hashtree descriptor" in line for line in avb_lines):
        raise ValueError("system image has no AVB hashtree descriptor")

    properties = parse_properties(product_out / "system/system/build.prop")
    if properties.get("ro.build.version.release") != "14":
        raise ValueError("candidate is not Android 14")
    image_size = image.stat().st_size
    if image_size >= STOCK_GROUP_BYTES:
        raise ValueError("system image exceeds the complete LF2 dynamic group")
    image_payload = verify_image_payload(
        debugfs,
        image,
        REQUIRED_FILES + ("system/build.prop",),
    )

    return {
        "schema_version": 1,
        "decision": "PASS — OFFLINE SYSTEM-ONLY BENCH CANDIDATE",
        "deployment_decision": "BLOCKED — NOT CLEARED FOR INSTALLATION",
        "product": PRODUCT,
        "android_release": properties.get("ro.build.version.release"),
        "build_id": properties.get("ro.build.id"),
        "image": {
            "path": str(image),
            "size": image_size,
            "sha256": sha256(image),
            "smaller_than_stock_dynamic_group": image_size < STOCK_GROUP_BYTES,
            "avb_info": avb_lines,
        },
        "required_artifacts": artifacts,
        "verified_image_payload": image_payload,
        "stock_apk_imports": stock_imports,
        "forbidden_outputs": forbidden,
        "checks": {
            "android_14": True,
            "system_image_present": True,
            "system_image_has_avb_hashtree": True,
            "hct_components_present": len(artifacts) == len(REQUIRED_FILES),
            "hct_components_present_inside_system_image": len(image_payload) == len(REQUIRED_FILES) + 1,
            "stock_hct_apks_byte_identical": all(row["byte_identical"] for row in stock_imports.values()),
            "system_image_smaller_than_stock_dynamic_group": image_size < STOCK_GROUP_BYTES,
            "boot_vendor_super_vbmeta_ota_outputs_absent": not forbidden,
        },
        "limitations": [
            "The image uses AOSP test-key AVB material and is not trusted by the preserved stock AVB chain.",
            "The product is a userdebug compliance-style GSI and includes AOSP's system_ext debug policy.",
            "No live super geometry, active-slot identity, restore proof or hardware boot test is available.",
            "Stock boot, DTBO, recovery, vendor and MCU firmware are not part of this candidate.",
            "A passing offline report does not authorize installation or change the NO-GO deployment decision.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    image = report["image"]
    lines = [
        "# Android 14 QCM6125/HCTGS bench GSI candidate",
        "",
        f"- Build decision: **{report['decision']}**.",
        f"- Deployment decision: **{report['deployment_decision']}**.",
        f"- Android: **{report['android_release']}**, build `{report['build_id']}`.",
        f"- Artifact: `system.img`, **{image['size']} bytes**.",
        f"- SHA-256: `{image['sha256']}`.",
        "- Other partition/OTA images: **0**.",
        "",
        "## Integrated HCT components",
        "",
        "The image contains the compatibility boot jar, platform-signed HCT compatibility service, hardware-disabled replay table, official legacy HIDL framework providers and the reviewed LF2 device matrix. Every required path was checked inside the final ext4 image, not only in the staging tree. The three stock HCT UI APKs are byte-identical to their hash-verified private inputs.",
        "",
        "## AVB and size",
        "",
        "The system image contains an AVB hashtree footer and fits inside the total LF2 dynamic-partition group. This is only a storage upper bound; installing a GSI would still require verified live logical-partition geometry and a compatible AVB procedure.",
        "",
        "## Hard boundary",
        "",
    ]
    lines.extend(f"- {item}" for item in report["limitations"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--avbtool", required=True, type=Path)
    parser.add_argument("--debugfs", required=True, type=Path)
    parser.add_argument("--candidate-stage", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.out_dir, args.avbtool, args.debugfs, args.candidate_stage)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(report["deployment_decision"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
