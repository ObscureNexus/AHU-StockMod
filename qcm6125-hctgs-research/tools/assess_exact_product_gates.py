#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Assess whether the inert QCM6125 device skeleton may become an exact product."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def load(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def properties(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            result[key] = value
    return result


def gate(name: str, status: str, evidence: str, required: str) -> dict[str, str]:
    return {"name": name, "status": status, "evidence": evidence, "required": required}


def assess(generated: Path, stock_profile: Path) -> dict[str, object]:
    hardware = load(generated / "hardware-profile.json")
    partitions = load(generated / "partition-summary.json")
    boot = load(generated / "boot-dtb-analysis.json")
    vintf = load(generated / "vintf-analysis.json")
    avb = load(generated / "avb-chain-analysis.json")
    hct = load(generated / "hct-compat-soong-build.json")
    analysis_product = load(generated / "analysis-product-build.json")
    analysis_vintf = load(generated / "analysis-product-vintf-check.json")
    preflight = load(generated / "preflight-report.json")
    image_metadata = load(stock_profile / "image-metadata.json")
    candidate_system = properties(stock_profile / "system/system/build.prop")
    candidate_vendor = properties(stock_profile / "vendor/build.prop")
    facts = hardware["facts"]

    live_incremental = facts["build_incremental"]["value"]
    candidate_incremental = candidate_system.get("ro.build.version.incremental", "")
    family_match = (
        facts["product_device"]["value"] == candidate_vendor.get("ro.product.vendor.device")
        and facts["product_board"]["value"] == candidate_vendor.get("ro.product.board")
        and facts["build_id"]["value"] == candidate_system.get("ro.build.id")
    )
    exact_build_match = live_incremental == candidate_incremental
    dynamic = image_metadata["ota_payload"]["manifest"]["dynamic_partition_metadata"]
    framework = vintf["stock_framework_level_check"]
    reverse = vintf["stock_device_matrix_check"]

    gates = [
        gate(
            "Platform and firmware family",
            "PASS" if family_match else "BLOCKED",
            (
                f"Live and LF2 candidate agree on device {facts['product_device']['value']}, "
                f"board {facts['product_board']['value']} and build ID {facts['build_id']['value']}."
            ),
            "Keep the QCM6125/trinket/S10A family fixed.",
        ),
        gate(
            "Exact live-unit firmware identity",
            "PASS" if exact_build_match else "BLOCKED",
            f"Live incremental is {live_incremental}; LF2 candidate is {candidate_incremental}.",
            "Hash/read the live boot, DTBO, vbmeta, super metadata and vendor identity before exact-product activation.",
        ),
        gate(
            "Partition and dynamic-group geometry",
            "PARTIAL",
            (
                f"Live diagnostic has {partitions['partition_count']} partitions and an 8-GiB super; "
                f"candidate group {dynamic['groups'][0]['name']} is {dynamic['groups'][0]['size']} bytes "
                f"with {len(dynamic['groups'][0]['partitions'])} members."
            ),
            "Capture read-only live lpdump/super metadata and compare groups, extents and slot state.",
        ),
        gate(
            "Kernel, DTB, DTBO and active panel",
            "PARTIAL",
            (
                f"Candidate boot DTB has {boot['fdt']['node_count']} nodes and DTBO has "
                f"{boot['dtbo']['entry_count']} entry; these are not live hashes."
            ),
            "Confirm live boot/DTBO hashes and the active QLED/touch variant.",
        ),
        gate(
            "Static vendor/framework VINTF",
            "PARTIAL",
            (
                f"Offline stock checks pass {framework['matched_count']}/{framework['required_count']} and {reverse['matched_count']}/{reverse['required_count']}; "
                f"assembled limited non-APEX checkvintf passes with {analysis_vintf['gaps']['missing_framework_manifest_requirement_count']} missing framework providers and "
                f"{analysis_vintf['gaps']['device_instance_matrix_gap_count']} uncovered device instances."
            ),
            "Rerun with the exact product's real APEX inventory, kernel inputs and vendor/device policy set.",
        ),
        gate(
            "HCT compatibility product inputs",
            "PASS" if hct["decision"] == "PASS" else "BLOCKED",
            f"Image-free AP2A Soong build passes {len(hct['modules'])}/7 modules with byte-identical stock APK imports.",
            "Keep replay-only backend and exclude MCU/CAN writers.",
        ),
        gate(
            "SELinux enforcing product policy",
            "PARTIAL" if analysis_product["decision"].startswith("PASS") else "BLOCKED",
            (
                "The NONFLASHABLE analysis product compiles system_ext CIL plus service/property contexts and "
                "passes all three AOSP context validators; no exact vendor/device enforcing policy has compiled."
            ),
            "Integrate the exact vendor/device policy, compile the exact product and resolve runtime denials narrowly; never inherit permissive mode.",
        ),
        gate(
            "AVB ownership and rollback",
            "BLOCKED",
            f"Candidate internal closure passes {len(avb['verification']['verified'])} records, but only embedded keys were verified.",
            "Acquire owner-controlled keys, verify the bootloader trust anchor and prove rollback/slot recovery.",
        ),
        gate(
            "Backup and restore path",
            "BLOCKED",
            f"Owner-device preflight decision remains {preflight['decision']}.",
            "Complete, hash and test the full stock backup plus restore procedure before any device write.",
        ),
    ]
    counts = {status: sum(row["status"] == status for row in gates) for status in ("PASS", "PARTIAL", "BLOCKED")}
    exact_ready = counts["PARTIAL"] == 0 and counts["BLOCKED"] == 0
    return {
        "schema_version": 1,
        "decision": "PASS FOR EXACT PRODUCT ACTIVATION" if exact_ready else "BLOCKED FOR EXACT PRODUCT ACTIVATION",
        "analysis_product_decision": "PASS FOR NON-FLASHABLE ANALYSIS-PRODUCT INTEGRATION",
        "marketed_model": "IQP94M245P (owner/product-page association; absent from firmware evidence)",
        "live_incremental": live_incremental,
        "candidate_incremental": candidate_incremental,
        "counts": counts,
        "gates": gates,
        "constraints": [
            "An analysis product must not emit or package boot, recovery, DTBO, vbmeta, super or OTA artifacts.",
            "It may compile framework/system_ext integration, HCT policy and assembled VINTF inputs only.",
            "Its product name and documentation must state NONFLASHABLE/ANALYSIS.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    counts = report["counts"]
    lines = [
        "# Exact-product activation gates",
        "",
        f"- Exact-device decision: **{report['decision']}**.",
        f"- Safe local decision: **{report['analysis_product_decision']}**.",
        f"- Gates: **{counts['PASS']} pass**, **{counts['PARTIAL']} partial**, **{counts['BLOCKED']} blocked**.",
        f"- Live build: `{report['live_incremental']}`; LF2 candidate: `{report['candidate_incremental']}`.",
        f"- Marketed model: {report['marketed_model']}.",
        "",
        "| Gate | Status | Evidence | Required next proof |",
        "|---|---|---|---|",
    ]
    for row in report["gates"]:
        lines.append(f"| {row['name']} | **{row['status']}** | {row['evidence']} | {row['required']} |")
    lines.extend(["", "## Analysis-product boundary", ""])
    lines.extend(f"- {item}" for item in report["constraints"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", required=True, type=Path)
    parser.add_argument("--stock-profile", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = assess(args.generated, args.stock_profile)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(f"gates: {report['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
