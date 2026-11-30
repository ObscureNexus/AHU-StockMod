#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Verify the fail-closed NONFLASHABLE AOSP/HCT analysis-product build."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

try:
    from tools.verify_hct_compat_build import verify as verify_hct_modules
except ModuleNotFoundError:  # Direct execution from tools/.
    from verify_hct_compat_build import verify as verify_hct_modules


PRODUCT_NAME = "qcm6125_hctgs_analysis"
IMAGE_FLAGS = (
    "PRODUCT_BUILD_SYSTEM_IMAGE",
    "PRODUCT_BUILD_SYSTEM_OTHER_IMAGE",
    "PRODUCT_BUILD_SYSTEM_EXT_IMAGE",
    "PRODUCT_BUILD_PRODUCT_IMAGE",
    "PRODUCT_BUILD_VENDOR_IMAGE",
    "PRODUCT_BUILD_ODM_IMAGE",
    "PRODUCT_BUILD_VENDOR_DLKM_IMAGE",
    "PRODUCT_BUILD_ODM_DLKM_IMAGE",
    "PRODUCT_BUILD_SYSTEM_DLKM_IMAGE",
    "PRODUCT_BUILD_CACHE_IMAGE",
    "PRODUCT_BUILD_RAMDISK_IMAGE",
    "PRODUCT_BUILD_USERDATA_IMAGE",
    "PRODUCT_BUILD_RECOVERY_IMAGE",
    "PRODUCT_BUILD_BOOT_IMAGE",
    "PRODUCT_BUILD_INIT_BOOT_IMAGE",
    "PRODUCT_BUILD_DEBUG_BOOT_IMAGE",
    "PRODUCT_BUILD_VENDOR_BOOT_IMAGE",
    "PRODUCT_BUILD_VENDOR_KERNEL_BOOT_IMAGE",
    "PRODUCT_BUILD_DEBUG_VENDOR_BOOT_IMAGE",
    "PRODUCT_BUILD_VBMETA_IMAGE",
    "PRODUCT_BUILD_SUPER_EMPTY_IMAGE",
    "PRODUCT_BUILD_PVMFW_IMAGE",
    "PRODUCT_BUILD_GENERIC_OTA_PACKAGE",
)
POLICY_FILES = (
    "system_ext_sepolicy.cil",
    "system_ext_service_contexts",
    "system_ext_property_contexts",
    "system_ext_file_contexts",
    "system_ext_sepolicy_and_mapping.sha256",
)
CONTEXT_TESTS = (
    "system_ext_service_contexts_test-timestamp",
    "system_ext_property_contexts_test-timestamp",
    "system_ext_hwservice_contexts_test-timestamp",
)
VINTF_FILES = (
    "system/etc/vintf/manifest.xml",
    "system/system_ext/etc/vintf/manifest.xml",
    "system/etc/vintf/compatibility_matrix.device.xml",
    "system/etc/vintf/compatibility_matrix.5.xml",
    "system/etc/vintf/compatibility_matrix.6.xml",
    "system/etc/vintf/compatibility_matrix.7.xml",
    "system/etc/vintf/compatibility_matrix.8.xml",
    "system/etc/vintf/compatibility_matrix.202404.xml",
)
FRAMEWORK_PROVIDER_FILES = (
    "system/system_ext/bin/hwservicemanager",
    "system/system_ext/bin/hw/android.hidl.allocator@1.0-service",
    "system/system_ext/etc/vintf/manifest/hwservicemanager.xml",
    "system/system_ext/etc/vintf/manifest/android.hidl.allocator@1.0-service.xml",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_disabled_image_flags(product_makefile: Path) -> dict[str, str]:
    assignments: dict[str, str] = {}
    pattern = re.compile(r"^\s*(PRODUCT_BUILD_[A-Z0-9_]+)\s*:?=\s*(\S+)\s*$")
    for line in product_makefile.read_text(encoding="utf-8").splitlines():
        match = pattern.match(line)
        if match:
            assignments[match.group(1)] = match.group(2)
    missing = [name for name in IMAGE_FLAGS if name not in assignments]
    enabled = [name for name in IMAGE_FLAGS if assignments.get(name) != "false"]
    if missing or enabled:
        raise ValueError(f"analysis product is not fail-closed: missing={missing}, non_false={enabled}")
    return {name: assignments[name] for name in IMAGE_FLAGS}


def find_forbidden_outputs(product_out: Path) -> list[str]:
    forbidden: list[str] = []
    for path in product_out.rglob("*"):
        if not path.is_file():
            continue
        name = path.name
        if (
            name.endswith(".img")
            or (name.startswith("ota") and name.endswith(".zip"))
            or ("target_files" in name and name.endswith(".zip"))
            or name.startswith("super_empty")
            or (name.startswith("vbmeta") and name.endswith(".bin"))
        ):
            forbidden.append(str(path))
    return sorted(forbidden)


def verify_integration_outputs(out_dir: Path, analysis_product: Path) -> dict[str, object]:
    out_root = out_dir.resolve()
    source_root = analysis_product.resolve()
    product_out = out_root / "target/product" / PRODUCT_NAME
    if not product_out.is_dir():
        raise FileNotFoundError(product_out)

    flags = parse_disabled_image_flags(source_root / "qcm6125_hctgs_analysis.mk")
    policy_dir = product_out / "system/system_ext/etc/selinux"
    policy_artifacts: dict[str, object] = {}
    for name in POLICY_FILES:
        path = policy_dir / name
        if not path.is_file():
            raise FileNotFoundError(path)
        if name != "system_ext_file_contexts" and path.stat().st_size == 0:
            raise ValueError(f"required compiled policy artifact is empty: {path}")
        policy_artifacts[name] = {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }

    cil = (policy_dir / "system_ext_sepolicy.cil").read_text(encoding="utf-8")
    required_cil = (
        "(type hct_car_service)",
        "(type hct_compat_prop)",
        "(allow system_app hct_car_service (service_manager (add find)))",
        "(allow platform_app hct_car_service (service_manager (find)))",
        "(allow system_app hct_compat_prop (file (read getattr map open)))",
    )
    missing_cil = [token for token in required_cil if token not in cil]
    if missing_cil:
        raise ValueError(f"compiled system_ext policy is missing HCT rules: {missing_cil}")

    service_contexts = (policy_dir / "system_ext_service_contexts").read_text(encoding="utf-8")
    property_contexts = (policy_dir / "system_ext_property_contexts").read_text(encoding="utf-8")
    if "carservice u:object_r:hct_car_service:s0" not in service_contexts:
        raise ValueError("compiled service contexts omit carservice")
    if "ro.librehu.hct.backend u:object_r:hct_compat_prop:s0 exact string" not in property_contexts:
        raise ValueError("compiled property contexts omit the fail-closed backend property")

    context_tests: dict[str, str] = {}
    for name in CONTEXT_TESTS:
        path = product_out / "fake_packages" / name
        if not path.is_file():
            raise FileNotFoundError(path)
        context_tests[name] = str(path)

    vintf_artifacts: dict[str, object] = {}
    for relative in VINTF_FILES:
        path = product_out / relative
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(path)
        vintf_artifacts[relative] = {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }

    framework_providers: dict[str, object] = {}
    for relative in FRAMEWORK_PROVIDER_FILES:
        path = product_out / relative
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(path)
        framework_providers[relative] = {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }

    forbidden = find_forbidden_outputs(product_out)
    if forbidden:
        raise ValueError(f"forbidden flash/package outputs exist: {forbidden}")

    return {
        "product": PRODUCT_NAME,
        "product_out": str(product_out),
        "declared_disabled_image_and_ota_flags": flags,
        "policy_artifacts": policy_artifacts,
        "context_validation_markers": context_tests,
        "vintf_artifacts": vintf_artifacts,
        "framework_provider_artifacts": framework_providers,
        "forbidden_outputs": forbidden,
        "checks": {
            "twenty_three_image_and_ota_flags_declared_false": len(flags) == len(IMAGE_FLAGS),
            "compiled_hct_types_and_rules_present": True,
            "compiled_hct_service_context_present": True,
            "compiled_hct_property_context_present": True,
            "aosp_context_validation_targets_passed": len(context_tests) == len(CONTEXT_TESTS),
            "system_manifests_and_framework_matrices_built": len(vintf_artifacts) == len(VINTF_FILES),
            "legacy_framework_vintf_providers_built": len(framework_providers) == len(FRAMEWORK_PROVIDER_FILES),
            "forbidden_flash_and_package_outputs_absent": not forbidden,
        },
    }


def verify(
    out_dir: Path,
    analysis_product: Path,
    staged_module: Path,
    candidate_stage: Path,
) -> dict[str, object]:
    modules = verify_hct_modules(
        out_dir,
        staged_module,
        candidate_stage,
        product_name=PRODUCT_NAME,
    )
    integration = verify_integration_outputs(out_dir, analysis_product)
    checks = {**modules["checks"], **integration["checks"]}
    if not all(checks.values()):
        raise ValueError(f"analysis-product verification failed: {checks}")
    return {
        "schema_version": 1,
        "decision": "PASS — NONFLASHABLE INTEGRATION ONLY",
        "scope": (
            "Android 14/AP2A analysis product; HCT modules plus compiled system_ext SELinux; "
            "no partition image, OTA, target-files package or device write"
        ),
        "configuration": modules["configuration"],
        "modules": modules["modules"],
        "artifacts": modules["artifacts"],
        "stock_imports": modules["stock_imports"],
        "integration": integration,
        "checks": checks,
        "limitations": [
            "This is not an IQP94M245P exact-device product definition.",
            "No exact vendor partition, kernel, DTB/DTBO, boot chain, AVB keys or partition geometry is present.",
            "Compilation does not prove bootability, hardware access or runtime SELinux closure on the head unit.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    config = report["configuration"]
    integration = report["integration"]
    lines = [
        "# HCT NONFLASHABLE analysis-product build",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- Product: `{integration['product']}` on Android **{config['platform_version']}** / **{config['build_id']}**.",
        "- Result: seven HCT modules and the `system_ext` SELinux policy compile together.",
        f"- Safety declaration: **{len(integration['declared_disabled_image_and_ota_flags'])}** image/OTA flags are `false`.",
        "- Output audit: **0** partition images, OTA ZIPs, target-files ZIPs, `super_empty` or VBMeta binaries.",
        "- Device access: none.",
        "",
        "## HCT module artifacts",
        "",
        "| Module | Kind | Size | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for name in report["modules"]:
        row = report["artifacts"][name]
        lines.append(f"| `{name}` | {row['kind']} | {row['size']} | `{row['sha256']}` |")
    lines.extend([
        "",
        "## Compiled SELinux evidence",
        "",
        "The installed CIL contains `hct_car_service`, `hct_compat_prop`, the restricted service-manager rules and read-only property access. Compiled service/property contexts contain `carservice` and `ro.librehu.hct.backend`; AOSP's service, property and hwservice context validation targets all completed.",
        "",
        "| Artifact | Size | SHA-256 |",
        "|---|---:|---|",
    ])
    for name, row in integration["policy_artifacts"].items():
        lines.append(f"| `{name}` | {row['size']} | `{row['sha256']}` |")
    lines.extend([
        "",
        "## Assembled VINTF metadata",
        "",
        f"The targeted build also emits **{len(integration['vintf_artifacts'])}** XML inputs: system and system_ext manifests plus framework matrices for FCM 5/6/7/8/202404 and the reviewed device extension. Official AOSP `hwservicemanager` and allocator binaries/fragments satisfy the stock device matrix's three legacy framework requirements. Full VINTF closure remains separate because this analysis product has no real APEX inventory, kernel inputs or exact vendor/device policy set.",
        "",
        "## Boundary",
        "",
        "This closes the local AOSP/Soong/SELinux integration proof, not the exact-device product. It supplies no kernel, vendor partition, display/touch/GPU/audio/WLAN HAL closure, boot chain, AVB material or physical partition layout and therefore must not be flashed.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--analysis-product", required=True, type=Path)
    parser.add_argument("--staged-module", required=True, type=Path)
    parser.add_argument("--candidate-stage", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.out_dir, args.analysis_product, args.staged_module, args.candidate_stage)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"analysis product: {report['decision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
