#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Run checkvintf on analysis-framework metadata plus the preserved LF2 vendor profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


FQINSTANCE = re.compile(
    r"^\s*([A-Za-z0-9_.-]+@[0-9]+(?:\.[0-9]+)*::[A-Za-z0-9_]+/[^\s]+)\s*$",
    re.MULTILINE,
)
MISSING_FRAMEWORK = re.compile(
    r"^([a-z][A-Za-z0-9_.-]+):\n\s+required:",
    re.MULTILINE,
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_gaps(text: str) -> tuple[list[str], list[str]]:
    missing_framework = sorted(set(MISSING_FRAMEWORK.findall(text)))
    undeclared_device = sorted(set(FQINSTANCE.findall(text)))
    return missing_framework, undeclared_device


def check(
    checkvintf: Path,
    out_dir: Path,
    stock_profile: Path,
    fixture_root: Path,
    product: str = "qcm6125_hctgs_analysis",
) -> dict[str, object]:
    tool = checkvintf.resolve()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", product):
        raise ValueError(f"invalid product name: {product!r}")
    product_out = out_dir.resolve() / "target/product" / product
    stock = stock_profile.resolve()
    fixtures = fixture_root.resolve()
    required = (
        tool,
        product_out / "system/etc/vintf/manifest.xml",
        product_out / "system/system_ext/etc/vintf/manifest.xml",
        stock / "vendor/etc/vintf/manifest.xml",
        stock / "vendor/etc/vintf/compatibility_matrix.xml",
        fixtures / "apex/apex-info-list.xml",
        fixtures / "empty-odm",
    )
    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)

    command = [
        str(tool),
        "--check-compat",
        "--dirmap", f"/system:{product_out / 'system'}",
        "--dirmap", f"/system_ext:{product_out / 'system/system_ext'}",
        "--dirmap", f"/vendor:{stock / 'vendor'}",
        "--dirmap", f"/product:{stock / 'product'}",
        "--dirmap", f"/odm:{fixtures / 'empty-odm'}",
        "--dirmap", f"/apex:{fixtures / 'apex'}",
        "--property", "ro.product.first_api_level=30",
    ]
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    combined = result.stderr + result.stdout
    missing_framework, undeclared_device = parse_gaps(combined)
    incompatible = result.returncode == 65 and "INCOMPATIBLE" in combined
    if result.returncode not in (0, 65):
        raise RuntimeError(f"checkvintf infrastructure failure ({result.returncode}): {combined[-2000:]}")
    if result.returncode == 65 and not incompatible:
        raise RuntimeError("checkvintf returned EX_DATAERR without an INCOMPATIBLE result")

    vendor_manifest = ET.parse(stock / "vendor/etc/vintf/manifest.xml").getroot()
    decision = (
        "PASS — LIMITED NON-APEX SUBSET"
        if result.returncode == 0
        else "PARTIAL — EXACT-DEVICE VINTF INPUTS REQUIRED"
    )
    return {
        "schema_version": 1,
        "product": product,
        "decision": decision,
        "compatible": result.returncode == 0,
        "checkvintf_exit_code": result.returncode,
        "target_fcm_level": vendor_manifest.get("target-level"),
        "tool": {"path": str(tool), "size": tool.stat().st_size, "sha256": sha256(tool)},
        "inputs": {
            "product_out": str(product_out),
            "stock_profile": str(stock),
            "apex_inventory": "explicit empty analysis fixture; no APEX packages were built",
            "odm": "explicit empty analysis fixture; LF2 profile contains no ODM VINTF metadata",
        },
        "gaps": {
            "missing_framework_manifest_requirements": missing_framework,
            "device_instances_absent_from_framework_matrix": undeclared_device,
            "missing_framework_manifest_requirement_count": len(missing_framework),
            "device_instance_matrix_gap_count": len(undeclared_device),
        },
        "interpretation": [
            "The generated AOSP framework matrices are real build outputs.",
            "The preserved LF2 vendor manifest and device matrix are real stock-profile inputs.",
            (
                "The reviewed analysis-product device framework matrix covers every stock Qualcomm/HCT vendor HAL instance seen by checkvintf."
                if not undeclared_device else
                "The current framework matrices do not yet cover every stock Qualcomm/HCT vendor HAL instance."
            ),
            (
                "All stock device-matrix framework requirements are now provided by the explicitly built AOSP hwservicemanager and HIDL allocator modules."
                if not missing_framework else
                "Some stock device-matrix framework providers are still absent from the targeted analysis build."
            ),
            "A complete exact-device product must use the reviewed matrix with its real APEX inventory and kernel inputs, then rerun checkvintf.",
        ],
        "raw_summary": {
            "stdout_last_line": result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "",
            "stderr_contains_incompatible_error": "ERROR: files are incompatible" in result.stderr,
        },
    }


def render_markdown(report: dict[str, object]) -> str:
    gaps = report["gaps"]
    lines = [
        f"# {report['product']} VINTF check",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- `checkvintf` result: **{'COMPATIBLE' if report['compatible'] else 'INCOMPATIBLE'}** (exit {report['checkvintf_exit_code']}).",
        f"- Stock target FCM level: **{report['target_fcm_level']}**.",
        f"- Missing framework-manifest requirements: **{gaps['missing_framework_manifest_requirement_count']}**.",
        f"- Vendor instances absent from the assembled framework matrices: **{gaps['device_instance_matrix_gap_count']}**.",
        "- Scope: assembled AOSP system/system_ext VINTF XML versus preserved LF2 vendor XML; empty ODM and APEX analysis fixtures.",
        "",
        "## Missing framework providers in the targeted build",
        "",
    ]
    lines.extend(f"- `{name}`" for name in gaps["missing_framework_manifest_requirements"])
    if not gaps["missing_framework_manifest_requirements"]:
        lines.append("- None; the explicitly built AOSP `hwservicemanager` and HIDL allocator fragments satisfy all stock device-matrix framework requirements.")
    lines.extend([
        "",
        "## Device-specific matrix gap",
        "",
        (
            "The reviewed analysis-product `DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE` now covers all Qualcomm, display, radio, Wi-Fi and HCT-specific instances exported by the preserved stock vendor manifest. Its clauses remain review-only evidence and do not prove that those HALs work at runtime."
            if not gaps["device_instances_absent_from_framework_matrix"] else
            "The assembled framework matrices still omit stock vendor instances. The matrix must be derived from verified stock declarations and reviewed semantically; it must not be extended merely to silence the checker."
        ),
        "",
        "Representative instances:",
        "",
    ])
    for instance in gaps["device_instances_absent_from_framework_matrix"][:20]:
        lines.append(f"- `{instance}`")
    remaining = gaps["device_instance_matrix_gap_count"] - 20
    if remaining > 0:
        lines.append(f"- … plus **{remaining}** additional instances in the JSON evidence.")
    lines.extend([
        "",
        "## Boundary",
        "",
        (
            "This is a successful but deliberately limited non-APEX integration check, not a device compatibility or flash pass. Formal closure requires the complete exact-device product, its actual activated APEX inventory, kernel inputs and the exact vendor/device policy set."
            if report["compatible"] else
            "This is a useful negative integration result, not a device compatibility pass. Formal closure requires the complete exact-device product, its actual activated APEX inventory, the reviewed device framework matrix, kernel inputs and the exact vendor/device policy set."
        ),
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkvintf", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--stock-profile", required=True, type=Path)
    parser.add_argument("--fixture-root", required=True, type=Path)
    parser.add_argument("--product", default="qcm6125_hctgs_analysis")
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = check(args.checkvintf, args.out_dir, args.stock_profile, args.fixture_root, args.product)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(f"VINTF gaps: {report['gaps']['missing_framework_manifest_requirement_count']} framework, {report['gaps']['device_instance_matrix_gap_count']} device instances")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
