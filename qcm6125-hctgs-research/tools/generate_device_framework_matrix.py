#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Generate a review-only device framework matrix from verified checkvintf gaps."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

try:
    from tools.analyze_vintf import load_manifest, manifest_xml_files
except ModuleNotFoundError:  # Direct execution from tools/.
    from analyze_vintf import load_manifest, manifest_xml_files


FQINSTANCE = re.compile(
    r"^([A-Za-z0-9_.-]+)@([0-9]+(?:\.[0-9]+)*)::([A-Za-z0-9_]+)/([^\s]+)$"
)


def stock_instances(stock_profile: Path) -> set[str]:
    vintf_root = stock_profile.resolve() / "vendor/etc/vintf"
    entries, _ = load_manifest(manifest_xml_files(vintf_root))
    result: set[str] = set()
    for entry in entries:
        if entry["format"] != "hidl":
            continue
        for version in entry["versions"]:
            for interface, instances in entry["interfaces"].items():
                for instance in instances:
                    result.add(f"{entry['name']}@{version}::{interface}/{instance}")
    return result


def build_matrix(instances: list[str]) -> tuple[ET.Element, dict[str, object]]:
    groups: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    invalid: list[str] = []
    for fqinstance in sorted(set(instances)):
        match = FQINSTANCE.fullmatch(fqinstance)
        if not match:
            invalid.append(fqinstance)
            continue
        name, version, interface, instance = match.groups()
        groups[(name, version)][interface].add(instance)
    if invalid:
        raise ValueError(f"non-HIDL or malformed matrix gaps: {invalid}")

    root = ET.Element("compatibility-matrix", {"version": "2.0", "type": "framework"})
    root.append(ET.Comment(
        " REVIEW ONLY: mechanically derived from LF2 stock manifests and the analysis-product checkvintf gap; not device boot evidence. "
    ))
    for (name, version), interfaces in sorted(groups.items()):
        hal = ET.SubElement(root, "hal", {"format": "hidl", "optional": "true"})
        ET.SubElement(hal, "name").text = name
        ET.SubElement(hal, "version").text = version
        for interface_name, values in sorted(interfaces.items()):
            interface = ET.SubElement(hal, "interface")
            ET.SubElement(interface, "name").text = interface_name
            for value in sorted(values):
                ET.SubElement(interface, "instance").text = value
    ET.indent(root, space="    ")
    return root, {
        "hal_clauses": len(groups),
        "instances": len(set(instances)),
        "names": len({key[0] for key in groups}),
    }


def generate(vintf_report: Path, stock_profile: Path) -> tuple[ET.Element, dict[str, object]]:
    source = json.loads(vintf_report.read_text(encoding="utf-8"))
    gaps = source["gaps"]["device_instances_absent_from_framework_matrix"]
    stock = stock_instances(stock_profile)
    absent = sorted(set(gaps) - stock)
    if absent:
        raise ValueError(f"checkvintf gaps not present in preserved stock manifests: {absent}")
    root, counts = build_matrix(gaps)
    return root, {
        "schema_version": 1,
        "decision": "GENERATED FOR REVIEW — NOT ACTIVATION EVIDENCE",
        "source_vintf_report": str(vintf_report.resolve()),
        "stock_profile": str(stock_profile.resolve()),
        "counts": counts,
        "all_entries_present_in_stock_manifest": True,
        "all_entries_originated_in_checkvintf_gap": True,
        "required_entries": 0,
        "optional_entries": counts["instances"],
        "constraints": [
            "Every entry is optional because AOSP forbids required HALs in DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE.",
            "Optional means allowed to appear in vendor, not proven usable by Android 14 framework clients.",
            "The matrix must be rebuilt and checked with the complete exact-device APEX/product inputs.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    counts = report["counts"]
    return "\n".join([
        "# Device framework matrix candidate",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- Source instances: **{counts['instances']}** across **{counts['names']}** HAL names and **{counts['hal_clauses']}** name/version clauses.",
        "- Provenance: every entry occurs both in the preserved LF2 vendor manifests and in the assembled analysis-product `checkvintf` gap.",
        "- Required entries: **0**; every clause is `optional=\"true\"` as required for a device framework compatibility matrix.",
        "",
        "This matrix is a reviewed-input candidate, not proof that the corresponding Qualcomm/HCT services work with AOSP 14. It only declares that these stock-vendor instances are allowed for this device family. Runtime clients, SELinux, VNDK, native libraries and hardware behavior remain separate gates.",
    ]) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vintf-report", required=True, type=Path)
    parser.add_argument("--stock-profile", required=True, type=Path)
    parser.add_argument("--matrix", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    root, report = generate(args.vintf_report, args.stock_profile)
    args.matrix.parent.mkdir(parents=True, exist_ok=True)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(args.matrix, encoding="utf-8", xml_declaration=True)
    with args.matrix.open("a", encoding="utf-8") as handle:
        handle.write("\n")
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(f"matrix: {report['counts']['instances']} instances / {report['counts']['hal_clauses']} clauses")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
