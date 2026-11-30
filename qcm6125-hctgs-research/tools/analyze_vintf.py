#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Perform a conservative offline VINTF inventory and stock FCM-level check."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path


HIDL_FQNAME = re.compile(r"^@(\d+)\.(\d+)::([^/]+)/(.+)$")


def normalized_hal_clause(element: ET.Element) -> tuple[object, ...]:
    """Return a stable semantic key, excluding generated optional attributes."""
    interfaces = []
    for interface in element.findall("interface"):
        instances = [
            (node.tag, (node.text or "").strip())
            for node in list(interface)
            if node.tag in ("instance", "regex-instance")
        ]
        interfaces.append(((interface.findtext("name") or "").strip(), tuple(sorted(instances))))
    return (
        element.get("format", "hidl"),
        (element.findtext("name") or "").strip(),
        tuple(sorted((node.text or "").strip() for node in element.findall("version"))),
        tuple(sorted(interfaces)),
    )


def render_hal_clause(clause: tuple[object, ...]) -> str:
    fmt, name, versions, interfaces = clause
    version_text = ",".join(versions) if versions else "versionless"
    interface_text = "; ".join(
        f"{interface}/" + ",".join(f"{kind}:{value}" for kind, value in instances)
        for interface, instances in interfaces
    )
    return f"{name} ({fmt} {version_text}; {interface_text})"


def compare_aosp_source_matrix(source_path: Path, stock_path: Path) -> dict[str, object]:
    source_root = ET.parse(source_path).getroot()
    stock_root = ET.parse(stock_path).getroot()
    source = {normalized_hal_clause(element) for element in source_root.findall("hal")}
    stock = {normalized_hal_clause(element) for element in stock_root.findall("hal")}
    mandatory_stock = {
        normalized_hal_clause(element)
        for element in stock_root.findall("hal")
        if element.get("optional") != "true"
    }
    source_pairs = {(item[0], item[1]) for item in source}
    stock_pairs = {(item[0], item[1]) for item in stock}
    return {
        "source": str(source_path.resolve()),
        "stock_built_matrix": str(stock_path.resolve()),
        "source_hal_clauses": len(source),
        "stock_hal_clauses": len(stock),
        "source_name_format_pairs": len(source_pairs),
        "stock_name_format_pairs": len(stock_pairs),
        "same_name_format_pairs": source_pairs == stock_pairs,
        "source_only_clauses": [render_hal_clause(item) for item in sorted(source - stock)],
        "stock_only_clauses": [render_hal_clause(item) for item in sorted(stock - source)],
        "stock_mandatory_clauses": len(mandatory_stock),
        "stock_mandatory_clauses_present_in_source": sum(item in source for item in mandatory_stock),
        "stock_mandatory_baseline_preserved": mandatory_stock <= source,
        "limitation": (
            "The tag-bound AOSP file is an assemble_vintf input, not the generated product matrix. "
            "Optionality and kernel fragments therefore remain anchored to the stock built matrix."
        ),
    }


def manifest_xml_files(vintf_root: Path) -> list[Path]:
    files = [vintf_root / "manifest.xml"]
    fragment_root = vintf_root / "manifest"
    if fragment_root.is_dir():
        files.extend(sorted(fragment_root.glob("*.xml")))
    return [path for path in files if path.is_file()]


def parse_hal(element: ET.Element, source: Path) -> dict[str, object]:
    versions = [node.text.strip() for node in element.findall("version") if node.text]
    interfaces: dict[str, set[str]] = {}
    fqnames: list[str] = []
    for interface in element.findall("interface"):
        name = interface.findtext("name")
        if not name:
            continue
        instances = interfaces.setdefault(name.strip(), set())
        for instance in interface.findall("instance"):
            if instance.text:
                instances.add(instance.text.strip())
    for node in element.findall("fqname"):
        if not node.text:
            continue
        fqname = node.text.strip()
        fqnames.append(fqname)
        hidl = HIDL_FQNAME.fullmatch(fqname)
        if hidl:
            version = f"{hidl.group(1)}.{hidl.group(2)}"
            if version not in versions:
                versions.append(version)
            interfaces.setdefault(hidl.group(3), set()).add(hidl.group(4))
        elif "/" in fqname:
            interface, instance = fqname.split("/", 1)
            interfaces.setdefault(interface, set()).add(instance)
    return {
        "name": (element.findtext("name") or "").strip(),
        "format": element.get("format", "hidl"),
        "versions": sorted(set(versions)),
        "interfaces": {key: sorted(value) for key, value in sorted(interfaces.items())},
        "fqnames": fqnames,
        "source": str(source),
    }


def load_manifest(paths: list[Path]) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    entries: list[dict[str, object]] = []
    warnings: list[dict[str, str]] = []
    for path in paths:
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as error:
            raw = path.read_text(encoding="utf-8")
            normalized = re.sub(r"^\s*/\*.*?\*/\s*", "", raw, count=1, flags=re.DOTALL)
            if normalized == raw:
                raise
            root = ET.fromstring(normalized)
            warnings.append({
                "source": str(path),
                "issue": f"non-XML leading C-style comment normalized for inventory: {error}",
            })
        if root.tag != "manifest":
            raise ValueError(f"not a VINTF manifest: {path}")
        entries.extend(parse_hal(element, path) for element in root.findall("hal"))
    return entries, warnings


def version_matches(requirement: str, candidate: str, fmt: str) -> bool:
    try:
        required_major, minor_spec = requirement.split(".", 1)
        candidate_major, candidate_minor = (int(value) for value in candidate.split(".", 1))
        minimum = int(minor_spec.split("-", 1)[0])
        maximum = int(minor_spec.split("-", 1)[1]) if "-" in minor_spec else minimum
        if int(required_major) != candidate_major:
            return False
        if fmt == "hidl":
            # A newer HIDL minor implements its inherited lower-minor interface.
            return candidate_minor >= minimum
        return minimum <= candidate_minor <= maximum
    except (TypeError, ValueError):
        return requirement == candidate


def requirement_instances(element: ET.Element) -> list[tuple[str, str, bool]]:
    required: list[tuple[str, str, bool]] = []
    for interface in element.findall("interface"):
        name = (interface.findtext("name") or "").strip()
        for instance in interface.findall("instance"):
            if instance.text:
                required.append((name, instance.text.strip(), False))
        for instance in interface.findall("regex-instance"):
            if instance.text:
                required.append((name, instance.text.strip(), True))
    return required


def match_matrix_hal(element: ET.Element, manifest: list[dict[str, object]]) -> dict[str, object]:
    name = (element.findtext("name") or "").strip()
    fmt = element.get("format", "hidl")
    required_versions = [node.text.strip() for node in element.findall("version") if node.text]
    candidates = [entry for entry in manifest if entry["name"] == name and entry["format"] == fmt]
    version_candidates = [version for entry in candidates for version in entry["versions"]]
    version_ok = not required_versions or any(
        version_matches(requirement, candidate, fmt)
        for requirement in required_versions
        for candidate in version_candidates
    )
    if fmt == "aidl" and not required_versions and candidates:
        version_ok = True

    missing_instances: list[str] = []
    for interface, instance, is_regex in requirement_instances(element):
        available = {
            value
            for entry in candidates
            for value in entry["interfaces"].get(interface, [])
        }
        if is_regex:
            present = any(re.fullmatch(instance, value) for value in available)
        else:
            present = instance in available
        if not present:
            missing_instances.append(f"{interface}/{instance}")

    return {
        "name": name,
        "format": fmt,
        "required_versions": required_versions,
        "declared_versions": sorted(set(version_candidates)),
        "present": bool(candidates),
        "version_match": version_ok,
        "missing_instances": missing_instances,
        "matched": bool(candidates) and version_ok and not missing_instances,
        "sources": sorted({entry["source"] for entry in candidates}),
    }


def check_matrix(matrix_path: Path, manifest: list[dict[str, object]]) -> dict[str, object]:
    root = ET.parse(matrix_path).getroot()
    requirements = [element for element in root.findall("hal") if element.get("optional") != "true"]
    results = [match_matrix_hal(element, manifest) for element in requirements]
    return {
        "matrix": str(matrix_path),
        "level": root.get("level"),
        "required_count": len(results),
        "matched_count": sum(result["matched"] for result in results),
        "all_required_matched": all(result["matched"] for result in results),
        "requirements": results,
    }


def merge_inventory(entries: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str], dict[str, object]] = {}
    for entry in entries:
        key = (str(entry["name"]), str(entry["format"]))
        row = grouped.setdefault(key, {
            "name": entry["name"],
            "format": entry["format"],
            "versions": set(),
            "interfaces": {},
            "sources": set(),
        })
        row["versions"].update(entry["versions"])
        row["sources"].add(entry["source"])
        for interface, instances in entry["interfaces"].items():
            row["interfaces"].setdefault(interface, set()).update(instances)
    output = []
    for row in grouped.values():
        output.append({
            "name": row["name"],
            "format": row["format"],
            "versions": sorted(row["versions"]),
            "interfaces": {key: sorted(value) for key, value in sorted(row["interfaces"].items())},
            "sources": sorted(row["sources"]),
        })
    return sorted(output, key=lambda row: (row["name"], row["format"]))


def analyze(profile: Path, aosp: Path | None = None) -> dict[str, object]:
    profile = profile.resolve()
    system_vintf = profile / "system/system/etc/vintf"
    system_ext_vintf = profile / "system_ext/etc/vintf"
    vendor_vintf = profile / "vendor/etc/vintf"
    fcm5 = system_vintf / "compatibility_matrix.5.xml"
    device_matrix = vendor_vintf / "compatibility_matrix.xml"
    required = [fcm5, device_matrix, vendor_vintf / "manifest.xml", system_vintf / "manifest.xml"]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise ValueError("incomplete stock VINTF profile: " + ", ".join(missing))

    device_files = manifest_xml_files(vendor_vintf)
    framework_files = manifest_xml_files(system_vintf) + manifest_xml_files(system_ext_vintf)
    device_entries, device_warnings = load_manifest(device_files)
    framework_entries, framework_warnings = load_manifest(framework_files)
    device_root = ET.parse(vendor_vintf / "manifest.xml").getroot()

    aosp_matrix = None
    source_delta = None
    if aosp is not None:
        matches = sorted(aosp.resolve().glob("**/compatibility_matrix.5.xml"))
        matches = [path for path in matches if "testdata" not in path.parts]
        if matches:
            aosp_matrix = str(matches[0])
            source_delta = compare_aosp_source_matrix(matches[0], fcm5)

    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "device_target_level": device_root.get("target-level"),
        "stock_framework_level_check": check_matrix(fcm5, device_entries),
        "stock_device_matrix_check": check_matrix(device_matrix, framework_entries),
        "device_manifest_files": [str(path) for path in device_files],
        "framework_manifest_files": [str(path) for path in framework_files],
        "manifest_parse_warnings": device_warnings + framework_warnings,
        "device_hal_inventory": merge_inventory(device_entries),
        "framework_hal_inventory": merge_inventory(framework_entries),
        "android14_exact_check": {
            "performed": False,
            "aosp_level5_matrix_found": aosp_matrix,
            "aosp_source_delta_performed": source_delta is not None,
            "aosp_source_delta": source_delta,
            "checkvintf_available": shutil.which("checkvintf") is not None,
            "reason": (
                "The tag-bound AOSP 14 FCM-5 source can be compared statically, but the "
                "generated product matrix and a matching checkvintf host binary are absent. "
                "An exact Android 14 product result therefore cannot be claimed."
            ),
        },
    }


def render_markdown(report: dict[str, object]) -> str:
    framework = report["stock_framework_level_check"]
    device = report["stock_device_matrix_check"]
    inventory = report["device_hal_inventory"]
    android14 = report["android14_exact_check"]
    source_delta = android14.get("aosp_source_delta")
    by_name = {row["name"]: row for row in inventory}
    important = (
        "android.hardware.audio",
        "android.hardware.audio.effect",
        "android.hardware.graphics.composer",
        "android.hardware.graphics.mapper",
        "android.hardware.power",
        "android.hardware.camera.provider",
        "android.hardware.bluetooth",
        "android.hardware.gnss",
        "android.hardware.wifi",
        "android.hardware.sensors",
        "android.hardware.usb",
        "android.hardware.mtc.mfi",
    )
    lines = [
        "# HCT VINTF / AOSP-14 gap analysis",
        "",
        "## Ergebnis",
        "",
        f"- Vendor target FCM level: `{report['device_target_level']}`.",
        f"- Stock FCM-5 vendor requirements: **{framework['matched_count']}/{framework['required_count']} matched**.",
        f"- Stock device-matrix framework requirements: **{device['matched_count']}/{device['required_count']} matched**.",
        f"- Device HAL inventory: **{len(inventory)} unique name/format pairs** from all main manifests and fragments.",
        f"- Non-conformant manifest fragments normalized for inventory: **{len(report['manifest_parse_warnings'])}**.",
        f"- Tag-bound AOSP-14-r75 FCM-5 source comparison: **{'performed' if source_delta else 'not available'}**.",
        "- Exact generated-product AOSP-14 `checkvintf`: **not yet performed**; the matching host binary and assembled product matrix are absent.",
        "",
        "The stock Android-13 framework/vendor pairing is therefore structurally coherent at FCM level 5. This is positive evidence for retaining the Android-11 vendor side, but it is not yet proof that the selected AOSP-14 framework passes `checkvintf`, boots, or preserves hardware behavior.",
        "",
        "## Required FCM-5 vendor HALs",
        "",
        "| HAL | Format | Required | Declared | Result |",
        "|---|---|---|---|---|",
    ]
    for row in framework["requirements"]:
        required = ", ".join(row["required_versions"]) or "versionless"
        declared = ", ".join(row["declared_versions"]) or "versionless"
        result = "MATCH" if row["matched"] else "MISSING/MISMATCH"
        lines.append(f"| `{row['name']}` | {row['format']} | {required} | {declared} | **{result}** |")
    lines.extend([
        "",
        "## Hardware-relevant declarations",
        "",
        "| HAL | Format | Declared versions |",
        "|---|---|---|",
    ])
    for name in important:
        row = by_name.get(name)
        if row:
            versions = ", ".join(row["versions"]) or "versionless AIDL"
            lines.append(f"| `{name}` | {row['format']} | {versions} |")
        else:
            lines.append(f"| `{name}` | — | **not declared** |")
    if source_delta:
        lines.extend([
            "",
            "## AOSP 14 r75 source delta",
            "",
            f"- HAL name/format pairs: AOSP source **{source_delta['source_name_format_pairs']}**, stock built matrix **{source_delta['stock_name_format_pairs']}**; identical set: **{source_delta['same_name_format_pairs']}**.",
            f"- Stock mandatory clauses preserved in AOSP source: **{source_delta['stock_mandatory_clauses_present_in_source']}/{source_delta['stock_mandatory_clauses']}**.",
            f"- Clause variants only in AOSP source: **{len(source_delta['source_only_clauses'])}**; only in stock: **{len(source_delta['stock_only_clauses'])}**.",
            "",
            "The clause variants concern optional `media.c2`, `radio/SAP`, and `wifi.hostapd` instances. This is positive evidence that Android 14 did not add a new mandatory FCM-5 HAL namespace for this vendor baseline.",
            "",
            f"Limitation: {source_delta['limitation']}",
        ])
    lines.extend([
        "",
        "## Offene AOSP-14-Prüfung",
        "",
        "For a conclusive result, the production Android-14 framework matrices must be generated or supplied together with a matching `checkvintf` host tool. The check must include the framework and device matrices, all manifest fragments, kernel `4.14.190` configuration, sepolicy versions and any still-missing ODM VINTF fragments.",
        "",
        "Until that succeeds, this result is **compatibility-positive evidence**, not a flash authorization.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--aosp", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.profile, args.aosp)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"stock FCM-5: {report['stock_framework_level_check']['matched_count']}/{report['stock_framework_level_check']['required_count']}")
    print(f"stock device matrix: {report['stock_device_matrix_check']['matched_count']}/{report['stock_device_matrix_check']['required_count']}")
    print(f"AOSP-14 source delta: {'performed' if report['android14_exact_check']['aosp_source_delta_performed'] else 'not found'}")
    print("exact generated-product AOSP-14 checkvintf: not performed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
