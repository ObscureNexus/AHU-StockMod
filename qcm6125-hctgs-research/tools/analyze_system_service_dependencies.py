#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Classify vendor-init references to real /system executables in stock system.img."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


SIZE_PATTERN = re.compile(r"\bSize:\s*(\d+)")


def debugfs(image: Path, command: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["debugfs", "-R", command, str(image)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def inspect_path(image: Path, internal_path: str) -> dict[str, object]:
    stat = debugfs(image, f"stat {internal_path}")
    if b"File not found" in stat.stderr or b"Inode:" not in stat.stdout:
        return {"exists": False, "size": None, "sha256": None, "file_type": None}
    match = SIZE_PATTERN.search(stat.stdout.decode("utf-8", "replace"))
    content = debugfs(image, f"cat {internal_path}").stdout
    if content.startswith(b"\x7fELF"):
        file_type = "elf"
    elif content.startswith(b"#!"):
        file_type = "script"
    else:
        file_type = "data-or-script-without-shebang"
    return {
        "exists": True,
        "size": int(match.group(1)) if match else len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "file_type": file_type,
    }


def classify(path: str, services: list[dict[str, object]], exists: bool) -> str:
    sources = " ".join(str(service["source"]) for service in services)
    automatic = any(not service["disabled"] for service in services)
    if "init.hct.rc" in sources:
        return "hct-stock-component" if exists else "stale-or-optional-hct-reference"
    if automatic and not exists:
        return "boot-risk-missing-in-stock"
    if path in ("/system/bin/sh", "/system/bin/charger", "/system/bin/dumpstate"):
        return "aosp-platform-component"
    if not exists:
        return "stale-or-optional-vendor-reference"
    return "vendor-required-system-component"


def analyze(init_report: Path, system_image: Path) -> dict[str, object]:
    source = json.loads(init_report.read_text(encoding="utf-8"))
    image = system_image.resolve()
    grouped: dict[str, list[dict[str, object]]] = {}
    for service in source["cross_partition_system_services"]:
        grouped.setdefault(service["executable"], []).append(service)
    executables = []
    for path, services in sorted(grouped.items()):
        evidence = inspect_path(image, path)
        row = {
            "path": path,
            "services": [service["name"] for service in services],
            "sources": sorted({service["source"] for service in services}),
            "disabled_only": all(service["disabled"] for service in services),
            **evidence,
        }
        row["classification"] = classify(path, services, bool(evidence["exists"]))
        executables.append(row)
    counts: dict[str, int] = {}
    for row in executables:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "system_image": str(image),
        "executables": executables,
        "summary": {
            "service_reference_count": len(source["cross_partition_system_services"]),
            "unique_path_count": len(executables),
            "existing_path_count": sum(row["exists"] for row in executables),
            "missing_path_count": sum(not row["exists"] for row in executables),
            "classification_counts": counts,
        },
    }


def render_markdown(report: dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        "# Vendor-to-system executable dependencies",
        "",
        "## Result",
        "",
        f"- Vendor init service references: **{summary['service_reference_count']}**.",
        f"- Unique `/system` executable paths: **{summary['unique_path_count']}**.",
        f"- Present in the matching stock system image: **{summary['existing_path_count']}**.",
        f"- Missing even from the matching stock system image: **{summary['missing_path_count']}**.",
        "",
        "| Classification | Count |",
        "|---|---:|",
    ]
    for key, count in sorted(summary["classification_counts"].items()):
        lines.append(f"| `{key}` | {count} |")
    lines.extend([
        "",
        "## Paths",
        "",
        "| Path | Present | Type | Classification | Services |",
        "|---|---|---|---|---|",
    ])
    for row in report["executables"]:
        lines.append(
            f"| `{row['path']}` | {'yes' if row['exists'] else 'no'} | "
            f"{row['file_type'] or '—'} | `{row['classification']}` | "
            f"{', '.join(row['services'])} |"
        )
    lines.extend([
        "",
        "## Hybrid policy",
        "",
        "Only present HCT components with a demonstrated required feature should be imported. Missing paths from disabled stock services are treated as stale/optional configuration, not as extraction failures. A missing executable referenced by an automatic service is a separate boot-risk finding and must be disabled or supplied deliberately.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-report", required=True, type=Path)
    parser.add_argument("--system", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.init_report, args.system)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    for key, value in report["summary"].items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
