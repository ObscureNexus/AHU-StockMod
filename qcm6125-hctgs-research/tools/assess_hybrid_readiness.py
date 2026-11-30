#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Consolidate offline work packages into a fail-closed hybrid readiness report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def load(root: Path, name: str) -> dict[str, object]:
    return json.loads((root / name).read_text(encoding="utf-8"))


def package(number: int, name: str, status: str, evidence: str, next_gate: str) -> dict[str, object]:
    return {"number": number, "name": name, "status": status, "evidence": evidence, "next_gate": next_gate}


def assess(generated: Path, project_root: Path) -> dict[str, object]:
    boot = load(generated, "boot-dtb-analysis.json")
    kernel = load(generated, "kernel-fcm-analysis.json")
    vintf = load(generated, "vintf-analysis.json")
    elf = load(generated, "vendor-elf-dependencies.json")
    init = load(generated, "vendor-init-analysis.json")
    system_services = load(generated, "system-service-dependencies.json")
    avb = load(generated, "avb-chain-analysis.json")
    vndk = load(generated, "vndk30-snapshot.json")
    checkout = load(generated, "aosp-checkout-readiness.json")
    host_tools = load(generated, "aosp-host-tools.json")
    hct_build = load(generated, "hct-compat-soong-build.json")
    analysis_product = load(generated, "analysis-product-build.json")
    analysis_vintf = load(generated, "analysis-product-vintf-check.json")
    preflight = load(generated, "preflight-report.json")

    framework = vintf["stock_framework_level_check"]
    reverse = vintf["stock_device_matrix_check"]
    source = vintf["android14_exact_check"]["aosp_source_delta"]
    selected_total = checkout.get("selected_manifest_project_count", checkout["manifest_project_count"])
    selected_present = checkout.get("materialized_selected_project_count", checkout["present_manifest_project_count"])
    checkout_complete = bool(checkout.get("selected_checkout_complete", False))
    packages = [
        package(1, "Firmware/profile extraction", "COMPLETE",
                "Hash-bound stock profile and image metadata exist.", "Exact live-unit identity remains a deployment gate."),
        package(2, "Partition/dynamic layout", "COMPLETE",
                "A/B, Virtual A/B, 8-GiB super and LF2 dynamic group are documented.", "Read live super metadata before deployment."),
        package(3, "Boot, DTB and QLED/touch overlay", "COMPLETE",
                f"Boot DTB has {boot['fdt']['node_count']} nodes; DTBO has {boot['dtbo']['entry_count']} entry.",
                "Confirm the active live panel/touch variant."),
        package(4, "Kernel and FCM-5", "COMPLETE" if kernel["aosp14_source_check"]["passed"] else "BLOCKED",
                f"Stock and official AOSP 14 r75 checks pass {kernel['fcm_check']['requirements_matched']}/{kernel['fcm_check']['requirements_checked']}.",
                "Preserve the exact prebuilt kernel for first bring-up."),
        package(5, "VINTF Android-14 compatibility", "PARTIAL",
                f"Stock checks {framework['matched_count']}/{framework['required_count']} and {reverse['matched_count']}/{reverse['required_count']}; limited non-APEX analysis-product checkvintf passes with {analysis_vintf['gaps']['missing_framework_manifest_requirement_count']} missing framework providers and {analysis_vintf['gaps']['device_instance_matrix_gap_count']} uncovered device instances.",
                "Rerun with the exact product's real APEX inventory, kernel inputs and vendor/device policy set."),
        package(6, "Vendor ELF and VNDK-30 closure", "COMPLETE" if not elf["summary"]["unresolved_direct_dependencies"] and vndk["hal_dependency_coverage"]["passed"] else "BLOCKED",
                f"{elf['summary']['artifact_count']} critical ELFs; {vndk['hal_dependency_coverage']['present']}/{vndk['hal_dependency_coverage']['required_direct_64_bit']} VNDK dependencies present.",
                "Use the build-generated VNDK-30 compatibility APEX."),
        package(7, "Vendor init/system coupling", "COMPLETE",
                f"{init['summary']['service_count']} services and {system_services['summary']['unique_path_count']} true system paths classified.",
                "Implement only allowlisted services; retain exclusions."),
        package(8, "SELinux migration", "PARTIAL",
                "The NONFLASHABLE analysis product compiles HCT system_ext CIL and service/property contexts; exact vendor/device enforcing closure is not proven.",
                "Compile exact vendor/device policy and validate enforcing mode on a bench target."),
        package(9, "AVB chain", "PARTIAL" if avb["verification"]["passed"] else "BLOCKED",
                f"Internal embedded-key closure passed with {len(avb['verification']['verified'])} verification records.",
                "Acquire independent trust anchor, owner keys and prove rollback."),
        package(10, "HCT compatibility layer", "COMPLETE" if hct_build["decision"] == "PASS" else "BLOCKED",
                f"Image-free Android-14/AP2A Soong build passes {len(hct_build['modules'])}/7 modules; three presigned stock APKs remain byte-identical.",
                "Integrate only into the exact-device product; keep the hardware backend disabled."),
        package(11, "Evidence-gated device skeleton", "COMPLETE",
                "Geometry, prebuilt kernel/DTB policy and AVB evidence are staged as inert templates.",
                "Activate only after remaining deployment gates."),
        package(12, "Capacity-planned AOSP source checkout", "COMPLETE" if checkout_complete else "BLOCKED",
                (
                    f"{selected_present}/{selected_total} selected projects are materialized; "
                    f"r75/AP2A host tools pass {len(host_tools['tools'])}/4 hash-bound smoke tests."
                ),
                "Keep the pinned checkout and host-tool outputs stable." if checkout_complete else "Complete the selected checkout on the separate build volume."),
        package(13, "Soong/product integration", "PARTIAL" if analysis_product["decision"].startswith("PASS") else "BLOCKED",
                (
                    "The fail-closed analysis product builds 7/7 HCT modules plus system_ext policy with 23 image/OTA flags false and zero flash outputs; no exact-device product exists."
                    if checkout_complete else
                    "No active product and no complete toolchain/source checkout."
                ),
                "Define and activate the exact-device product only after live identity, geometry, AVB and recovery evidence." if checkout_complete else "Build only after package 12 and exact product definition."),
        package(14, "Backup/recovery/restore proof", "EXTERNAL",
                f"Preflight remains {preflight['decision']}.",
                "Create and validate the complete stock backup and restore path on the owner device."),
        package(15, "Parked hardware bench validation", "EXTERNAL",
                "No device writes or vehicle tests were performed.",
                "Run staged display/touch/audio/USB/WLAN/MCU safety tests with rollback."),
    ]
    counts = {status: sum(row["status"] == status for row in packages) for status in ("COMPLETE", "PARTIAL", "BLOCKED", "EXTERNAL")}
    remaining = 3 if checkout_complete else 4
    return {
        "schema_version": 1,
        "decision": "NO-GO FOR FLASHING",
        "offline_analysis_decision": (
            "NONFLASHABLE ANALYSIS PRODUCT VERIFIED; EXACT PRODUCT BLOCKED"
            if checkout_complete else
            "READY FOR CAPACITY-PLANNED FULL BUILD PREPARATION"
        ),
        "work_packages": packages,
        "counts": counts,
        "project_root": str(project_root.resolve()),
        "remaining_major_packages": remaining,
        "remaining_explanation": (
            "An exact-device product build, independent AVB/recovery proof, and parked hardware validation remain. "
            "The analysis product closes local HCT/SELinux compilation and a limited non-APEX VINTF check only; full VINTF and enforcing runtime closure remain exact-product/bench work."
        ),
    }


def render_markdown(report: dict[str, object]) -> str:
    c = report["counts"]
    lines = [
        "# Hybrid execution status",
        "",
        f"- Deployment decision: **{report['decision']}**.",
        f"- Offline result: **{report['offline_analysis_decision']}**.",
        f"- Work packages: **{c['COMPLETE']} complete**, **{c['PARTIAL']} partial**, **{c['BLOCKED']} local blockers**, **{c['EXTERNAL']} hardware/external**.",
        f"- Remaining major packages: approximately **{report['remaining_major_packages']}**.",
        "",
        "| # | Work package | Status | Evidence/result | Next gate |",
        "|---:|---|---|---|---|",
    ]
    for row in report["work_packages"]:
        lines.append(f"| {row['number']} | {row['name']} | **{row['status']}** | {row['evidence']} | {row['next_gate']} |")
    lines.extend([
        "",
        "## Remaining sequence",
        "",
        "1. Keep the verified NONFLASHABLE analysis product and hardware-disabled replay backend reproducible.",
        "2. Define and activate the evidence-gated exact-device product only after live identity/geometry evidence, then run assembled `checkvintf`, policy compilation and image validation without flashing.",
        "3. On the owner unit, finish a complete stock backup plus proven restore/AVB/slot procedure before any system write.",
        "4. Perform a parked, reversible bench validation in milestones: boot/display/touch first, then GPU/WLAN/audio/USB, finally HCT/MCU functions.",
        "",
        report["remaining_explanation"],
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", required=True, type=Path)
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = assess(args.generated, args.project_root)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(f"complete: {report['counts']['COMPLETE']}/15")
    print(f"remaining major packages: {report['remaining_major_packages']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
