#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Inspect selected stock vendor HAL ELF dependencies without copying blobs."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path


ARTIFACTS = (
    ("audio-service", "/bin/hw/android.hardware.audio.service"),
    ("audio-impl", "/lib64/hw/android.hardware.audio@6.0-impl.so"),
    ("audio-effect-impl", "/lib64/hw/android.hardware.audio.effect@6.0-impl.so"),
    ("audio-primary", "/lib64/hw/audio.primary.trinket.so"),
    ("gatekeeper-service", "/bin/hw/android.hardware.gatekeeper@1.0-service-qti"),
    ("gatekeeper-impl", "/lib64/hw/android.hardware.gatekeeper@1.0-impl-qti.so"),
    ("composer-service", "/bin/hw/android.hardware.graphics.composer@2.4-service"),
    ("hwcomposer", "/lib64/hw/hwcomposer.trinket.so"),
    ("mapper-4-impl", "/lib64/hw/android.hardware.graphics.mapper@4.0-impl-qti-display.so"),
    ("power-service", "/bin/hw/android.hardware.power-service"),
    ("camera-service", "/bin/hw/android.hardware.camera.provider@2.4-service"),
    ("camera-provider-impl", "/lib64/hw/android.hardware.camera.provider@2.4-impl.so"),
    ("bluetooth-service", "/bin/hw/android.hardware.bluetooth@1.0-service-qti"),
    ("bluetooth-impl", "/lib64/hw/android.hardware.bluetooth@1.0-impl-qti.so"),
    ("gnss-service", "/bin/hw/android.hardware.gnss@2.1-service-qti"),
    ("gnss-impl", "/lib64/hw/android.hardware.gnss@2.1-impl-qti.so"),
    ("wifi-service", "/bin/hw/android.hardware.wifi@1.0-service"),
    ("sensors-service", "/bin/hw/android.hardware.sensors@2.0-service.multihal"),
    ("usb-service", "/bin/hw/android.hardware.usb@1.0-service"),
    ("mfi-service", "/bin/hw/android.hardware.mtc.mfi@1.0-service"),
    ("mfi-impl", "/lib64/hw/android.hardware.mtc.mfi@1.0-impl.so"),
    ("mfi-hardware-module", "/lib64/hw/mfi.default.so"),
)

LS_PATTERN = re.compile(r"^/\d+/([0-7]{6})/\d+/\d+/([^/]+)/([^/]*)/$")
NEEDED_PATTERN = re.compile(r"\(NEEDED\).*Shared library: \[([^]]+)\]")
SONAME_PATTERN = re.compile(r"\(SONAME\).*Library soname: \[([^]]+)\]")


def debugfs(image: Path, command: str) -> bytes:
    result = subprocess.run(
        ["debugfs", "-R", command, str(image)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0 or b"File not found" in result.stderr:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"debugfs failed for {command}: {detail}")
    return result.stdout


def list_directory(image: Path, internal_path: str) -> dict[str, dict[str, object]]:
    output = debugfs(image, f"ls -p {internal_path}").decode("utf-8", "replace")
    entries: dict[str, dict[str, object]] = {}
    for line in output.splitlines():
        match = LS_PATTERN.match(line)
        if not match:
            continue
        mode, name, size_text = match.groups()
        if name in (".", ".."):
            continue
        entries[name] = {
            "mode": mode,
            "size": int(size_text) if size_text.isdigit() else None,
        }
    return entries


def inspect_elf(image: Path, internal_path: str) -> dict[str, object]:
    payload = debugfs(image, f"cat {internal_path}")
    with tempfile.NamedTemporaryFile(prefix="vendor-elf-", dir="/tmp") as handle:
        handle.write(payload)
        handle.flush()
        result = subprocess.run(
            ["readelf", "-d", handle.name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    if result.returncode != 0:
        raise ValueError(f"readelf failed for {internal_path}: {result.stderr.strip()}")
    needed = NEEDED_PATTERN.findall(result.stdout)
    soname_match = SONAME_PATTERN.search(result.stdout)
    return {
        "path": "/vendor" + internal_path,
        "size": len(payload),
        "soname": soname_match.group(1) if soname_match else None,
        "needed": needed,
    }


def build_library_index(images: dict[str, Path]) -> dict[str, list[dict[str, str]]]:
    roots = (
        ("vendor", "/lib64", "vendor"),
        ("vendor", "/lib64/hw", "vendor-hw"),
        ("system", "/system/lib64", "framework"),
        ("system", "/system/apex/com.android.vndk.current/lib64", "vndk-current"),
        ("system", "/system/apex/com.android.runtime/lib64/bionic", "runtime-bionic"),
        ("system_ext", "/lib64", "system-ext"),
        ("system_ext", "/apex/com.android.vndk.v30/lib64", "vndk-30"),
        ("system_ext", "/apex/com.android.vndk.v31/lib64", "vndk-31"),
        ("system_ext", "/apex/com.android.vndk.v32/lib64", "vndk-32"),
        ("product", "/lib64", "product"),
    )
    index: dict[str, list[dict[str, str]]] = {}
    for partition, root, kind in roots:
        try:
            entries = list_directory(images[partition], root)
        except ValueError:
            continue
        for name, metadata in entries.items():
            if metadata["mode"].startswith("10") or metadata["mode"].startswith("12"):
                index.setdefault(name, []).append({
                    "partition": partition,
                    "path": root + "/" + name,
                    "kind": kind,
                })
    return index


def preferred_resolution(locations: list[dict[str, str]]) -> dict[str, str] | None:
    order = {
        "vendor": 0,
        "vendor-hw": 0,
        "vndk-30": 1,
        "runtime-bionic": 2,
        "framework": 3,
        "system-ext": 4,
        "vndk-current": 5,
        "vndk-31": 6,
        "vndk-32": 7,
        "product": 8,
    }
    return min(locations, key=lambda row: order.get(row["kind"], 99)) if locations else None


def analyze(images: dict[str, Path]) -> dict[str, object]:
    missing_images = [str(path) for path in images.values() if not path.is_file()]
    if missing_images:
        raise ValueError("missing images: " + ", ".join(missing_images))
    library_index = build_library_index(images)
    artifacts = []
    missing_artifacts = []
    for role, internal_path in ARTIFACTS:
        try:
            row = inspect_elf(images["vendor"], internal_path)
        except ValueError as error:
            missing_artifacts.append({"role": role, "path": internal_path, "error": str(error)})
            continue
        dependencies = []
        for name in row.pop("needed"):
            locations = library_index.get(name, [])
            dependencies.append({
                "name": name,
                "preferred": preferred_resolution(locations),
                "all_stock_locations": locations,
            })
        row.update({"role": role, "dependencies": dependencies})
        artifacts.append(row)

    dependency_names = {dep["name"] for row in artifacts for dep in row["dependencies"]}
    unresolved = sorted(
        name for name in dependency_names
        if not library_index.get(name)
    )
    vndk30 = sorted(
        name for name in dependency_names
        if (preferred_resolution(library_index.get(name, [])) or {}).get("kind") == "vndk-30"
    )
    vendor_owned = sorted(
        name for name in dependency_names
        if (preferred_resolution(library_index.get(name, [])) or {}).get("kind") in ("vendor", "vendor-hw")
    )
    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "scope": "selected 64-bit hardware-critical vendor HAL executables and implementations",
        "artifacts": artifacts,
        "missing_artifacts": missing_artifacts,
        "summary": {
            "artifact_count": len(artifacts),
            "unique_direct_dependencies": len(dependency_names),
            "vendor_owned_dependencies": vendor_owned,
            "vndk30_dependencies": vndk30,
            "unresolved_direct_dependencies": unresolved,
        },
    }


def render_markdown(report: dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        "# Vendor HAL dependency inventory",
        "",
        "## Result",
        "",
        f"- Inspected artifacts: **{summary['artifact_count']}**.",
        f"- Unique direct ELF dependencies: **{summary['unique_direct_dependencies']}**.",
        f"- Dependencies resolving to stock vendor: **{len(summary['vendor_owned_dependencies'])}**.",
        f"- Dependencies preferring the Android-11 VNDK-30 compatibility APEX: **{len(summary['vndk30_dependencies'])}**.",
        f"- Unresolved by the scanned 64-bit linker roots: **{len(summary['unresolved_direct_dependencies'])}**.",
        "",
        "No proprietary binary was copied into the research tree. Each ELF was streamed from vendor.img to a temporary file for readelf and discarded immediately.",
        "",
        "## Critical artifacts",
        "",
        "| Role | Stock path | Direct dependencies |",
        "|---|---|---:|",
    ]
    for row in report["artifacts"]:
        lines.append(f"| {row['role']} | `{row['path']}` | {len(row['dependencies'])} |")
    lines.extend([
        "",
        "## Android-14 implication",
        "",
        "The vendor HAL layer is not self-contained: selected services link both vendor-owned libraries and framework compatibility libraries. A hybrid build must preserve the exact vendor-side closure and provide a compatible VNDK-30 runtime. The minimal AOSP-14 tree currently contains neither the VNDK-30 prebuilts nor enough build projects to prove that closure.",
        "",
        "This inventory covers direct 64-bit dependencies only. Transitive dependencies, 32-bit services, dlopen-loaded modules, firmware, init properties, SELinux domains and device nodes remain separate work items.",
    ])
    if summary["vndk30_dependencies"]:
        lines.extend(["", "### Direct VNDK-30 dependencies", ""])
        lines.extend(f"- `{name}`" for name in summary["vndk30_dependencies"])
    if summary["unresolved_direct_dependencies"]:
        lines.extend(["", "### Not resolved in scanned roots", ""])
        lines.extend(f"- `{name}`" for name in summary["unresolved_direct_dependencies"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for partition in ("system", "system_ext", "product", "vendor"):
        parser.add_argument(f"--{partition.replace('_', '-')}", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    images = {partition: getattr(args, partition) for partition in ("system", "system_ext", "product", "vendor")}
    report = analyze(images)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"artifacts: {report['summary']['artifact_count']}")
    print(f"direct dependencies: {report['summary']['unique_direct_dependencies']}")
    print(f"vndk-30 dependencies: {len(report['summary']['vndk30_dependencies'])}")
    print(f"unresolved: {len(report['summary']['unresolved_direct_dependencies'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
