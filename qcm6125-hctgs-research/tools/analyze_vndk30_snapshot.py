#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Inventory the flattened VNDK-30 APEX and validate the HAL direct-dependency set."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from tools.analyze_vendor_elf_dependencies import debugfs, list_directory
except ModuleNotFoundError:
    from analyze_vendor_elf_dependencies import debugfs, list_directory


ROOT = "/apex/com.android.vndk.v30"


def read_file(image: Path, internal: str) -> bytes:
    return debugfs(image, f"cat {internal}")


def text_list(image: Path, name: str) -> list[str]:
    data = read_file(image, f"{ROOT}/etc/{name}").decode("utf-8")
    return [line.strip() for line in data.splitlines() if line.strip()]


def library_inventory(image: Path, abi_dir: str) -> dict[str, object]:
    entries = list_directory(image, f"{ROOT}/{abi_dir}")
    files = {
        name: row for name, row in entries.items()
        if row["mode"].startswith(("10", "12"))
    }
    return {
        "path": f"{ROOT}/{abi_dir}",
        "count": len(files),
        "total_bytes": sum(int(row["size"] or 0) for row in files.values()),
        "names": sorted(files),
    }


def analyze(image: Path, dependency_report: Path) -> dict[str, object]:
    dependencies = json.loads(dependency_report.read_text(encoding="utf-8"))
    required = dependencies["summary"]["vndk30_dependencies"]
    lib32 = library_inventory(image, "lib")
    lib64 = library_inventory(image, "lib64")
    available64 = set(lib64["names"])
    lists = {
        name: text_list(image, name)
        for name in (
            "llndk.libraries.30.txt", "vndkcore.libraries.30.txt",
            "vndkprivate.libraries.30.txt", "vndkproduct.libraries.30.txt",
            "vndksp.libraries.30.txt",
        )
    }
    manifest = read_file(image, f"{ROOT}/apex_manifest.pb")
    pubkey = read_file(image, f"{ROOT}/apex_pubkey")
    missing = sorted(set(required) - available64)
    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "source_image": str(image.resolve()),
        "apex": {
            "name": "com.android.vndk.v30",
            "manifest_size": len(manifest),
            "manifest_hex": manifest.hex(),
            "public_key_size": len(pubkey),
            "public_key_sha256": hashlib.sha256(pubkey).hexdigest(),
        },
        "architectures": {"arm": lib32, "arm64": lib64},
        "library_lists": {name: {"count": len(values), "entries": values} for name, values in lists.items()},
        "hal_dependency_coverage": {
            "required_direct_64_bit": len(required),
            "present": len(required) - len(missing),
            "missing": missing,
            "passed": not missing,
        },
        "integration_policy": (
            "Use a build-generated, tag-matched VNDK-30 compatibility APEX in AOSP 14. "
            "The stock flattened APEX is evidence and a closure oracle, not a blind copy candidate."
        ),
    }


def render_markdown(report: dict[str, object]) -> str:
    arm = report["architectures"]["arm"]
    arm64 = report["architectures"]["arm64"]
    coverage = report["hal_dependency_coverage"]
    lines = [
        "# VNDK-30 compatibility snapshot",
        "",
        f"- Flattened APEX: `{report['apex']['name']}` in stock `system_ext.img`.",
        f"- 32-bit libraries: **{arm['count']}**, {arm['total_bytes']:,} bytes.",
        f"- 64-bit libraries: **{arm64['count']}**, {arm64['total_bytes']:,} bytes.",
        f"- APEX public-key SHA-256: `{report['apex']['public_key_sha256']}`.",
        f"- Critical 64-bit HAL direct dependencies covered: **{coverage['present']}/{coverage['required_direct_64_bit']}**.",
        f"- Closure result: **{'PASS' if coverage['passed'] else 'FAIL'}**.",
        "",
        "## Declared library lists",
        "",
        "| List | Entries |",
        "|---|---:|",
    ]
    for name, values in report["library_lists"].items():
        lines.append(f"| `{name}` | {values['count']} |")
    if coverage["missing"]:
        lines.extend(["", "## Missing required libraries", ""])
        lines.extend(f"- `{name}`" for name in coverage["missing"])
    lines.extend([
        "",
        "## Integration decision",
        "",
        report["integration_policy"],
        "AOSP's VNDK snapshot/prebuilt project remains a full-build prerequisite. Importing this 112-MiB flattened directory into the research tree would duplicate firmware data and would not establish APEX signing or linker-namespace correctness.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system-ext", required=True, type=Path)
    parser.add_argument("--dependency-report", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.system_ext, args.dependency_report)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"arm/arm64 libraries: {report['architectures']['arm']['count']}/{report['architectures']['arm64']['count']}")
    print(f"HAL VNDK-30 closure: {'PASS' if report['hal_dependency_coverage']['passed'] else 'FAIL'}")
    return 0 if report["hal_dependency_coverage"]["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
