#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Classify an AOSP checkout and the remaining product-build blockers."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


CRITICAL_PROJECTS = (
    "build/make", "build/soong", "bionic", "art", "frameworks/base", "frameworks/native",
    "system/core", "system/sepolicy", "system/libvintf", "system/libhidl", "hardware/interfaces",
    "external/avb", "kernel/configs", "prebuilts/vndk/v30", "prebuilts/clang/host/linux-x86",
    "prebuilts/build-tools", "prebuilts/jdk/jdk17",
)
OFFICIAL_RECOMMENDED_FREE_BYTES = 400 * 1024**3
OFFICIAL_REQUIREMENTS_URL = "https://source.android.com/docs/setup/start/requirements"


def nonempty_directory(path: Path) -> bool:
    return path.is_dir() and next(path.iterdir(), None) is not None


def selected_repo_projects(aosp: Path, fallback: list[str]) -> tuple[list[str], str]:
    """Return repo's group-filtered project set without contacting the network."""
    repo = aosp / ".repo/repo/repo"
    if not repo.is_file():
        return fallback, "manifest-fallback"
    try:
        env = os.environ.copy()
        # Recent repo launchers enable a trace file by default. Analysis must
        # remain read-only, including when the checkout is on an external
        # volume mounted outside the writable workspace sandbox.
        env["REPO_TRACE"] = "0"
        result = subprocess.run(
            [str(repo), "list", "-a", "-p"],
            cwd=aosp,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
    except (OSError, subprocess.SubprocessError):
        return fallback, "manifest-fallback"
    selected = sorted({line.split(" : ", 1)[0].strip() for line in result.stdout.splitlines() if line.strip()})
    return (selected, "repo-group-selection") if selected else (fallback, "manifest-fallback")


def analyze(aosp: Path) -> dict[str, object]:
    aosp = aosp.resolve()
    manifest_path = aosp / ".repo/manifests/default.xml"
    if not manifest_path.is_file():
        raise ValueError("AOSP repo manifest not found")
    root = ET.parse(manifest_path).getroot()
    projects = sorted({element.get("path") or element.get("name") for element in root.findall("project")})
    selected, selection_source = selected_repo_projects(aosp, projects)
    present = [path for path in projects if nonempty_directory(aosp / path)]
    selected_present = [path for path in selected if nonempty_directory(aosp / path)]
    selected_set = set(selected)
    unselected_present = [path for path in present if path not in selected_set]
    critical = {path: nonempty_directory(aosp / path) for path in CRITICAL_PROJECTS}
    toolchain_checks = {
        "clang_r510928": (aosp / "prebuilts/clang/host/linux-x86/clang-r510928/bin/clang").is_file(),
        "jdk17_java": (aosp / "prebuilts/jdk/jdk17/linux-x86/bin/java").is_file(),
        "vndk30": nonempty_directory(aosp / "prebuilts/vndk/v30"),
    }
    selected_checkout_complete = bool(selected) and len(selected_present) == len(selected) and all(critical.values())
    stat = os.statvfs(aosp)
    available = stat.f_bavail * stat.f_frsize
    blockers: list[str] = []
    if not selected_checkout_complete:
        blockers.append("The selected Linux/PDK source checkout is incomplete.")
    if not all(toolchain_checks.values()):
        blockers.append("One or more required compiler/JDK/VNDK prebuilts are absent.")
    blockers.extend([
        "No active Android product/device definition exists in this checkout.",
        "Proprietary vendor integration and an assembled VINTF product check are not configured.",
    ])
    return {
        "schema_version": 2,
        "classification": "LOCAL CHECKOUT READINESS",
        "aosp_root": str(aosp),
        "manifest_project_count": len(projects),
        "present_manifest_project_count": len(present),
        "present_manifest_projects": present,
        "selection_source": selection_source,
        "selected_manifest_project_count": len(selected),
        "materialized_selected_project_count": len(selected_present),
        "unselected_materialized_project_count": len(unselected_present),
        "unselected_materialized_projects": unselected_present,
        "selected_checkout_complete": selected_checkout_complete,
        "critical_projects": critical,
        "critical_present": sum(critical.values()),
        "critical_total": len(critical),
        "toolchain_checks": toolchain_checks,
        "toolchain_prebuilts_ready": all(toolchain_checks.values()),
        "available_filesystem_bytes": available,
        "official_recommended_free_bytes": OFFICIAL_RECOMMENDED_FREE_BYTES,
        "official_requirements_url": OFFICIAL_REQUIREMENTS_URL,
        "capacity_gate_passed": available >= OFFICIAL_RECOMMENDED_FREE_BYTES,
        "capacity_shortfall_bytes": max(0, OFFICIAL_RECOMMENDED_FREE_BYTES - available),
        "analysis_checkout_ready": all(critical[path] for path in (
            "build/make", "build/soong", "frameworks/base", "frameworks/native", "system/core", "system/sepolicy"
        )),
        "full_product_build_ready": False,
        "full_product_build_blockers": blockers,
        "download_policy": (
            "Keep the checkout pinned to android-14.0.0_r75 and the Linux/PDK group selection. "
            "Fetch only missing selected projects; do not add CTS, Pixel device trees, kernels or Darwin prebuilts "
            "unless a later, explicit validation requires them."
        ),
    }


def render_markdown(report: dict[str, object]) -> str:
    lines = [
        "# AOSP checkout readiness",
        "",
        f"- Projects in the complete tag manifest: **{report['manifest_project_count']}**.",
        f"- Projects selected by the Linux/PDK group filter: **{report['selected_manifest_project_count']}**.",
        f"- Materialized selected projects: **{report['materialized_selected_project_count']}**.",
        f"- Materialized but unselected manifest projects: **{report['unselected_materialized_project_count']}**.",
        f"- Selected source checkout: **{'COMPLETE' if report['selected_checkout_complete'] else 'INCOMPLETE'}**.",
        f"- Critical project families present: **{report['critical_present']}/{report['critical_total']}**.",
        f"- Required Clang/JDK/VNDK prebuilts: **{'READY' if report['toolchain_prebuilts_ready'] else 'INCOMPLETE'}**.",
        f"- Filesystem available at analysis time: **{report['available_filesystem_bytes'] / 1024**3:.1f} GiB**.",
        f"- Official AOSP checkout/build recommendation: **{report['official_recommended_free_bytes'] / 1024**3:.0f} GiB free**; capacity gate: **{'PASS' if report['capacity_gate_passed'] else 'FAIL'}**.",
        f"- Source-level compatibility work: **{'READY' if report['analysis_checkout_ready'] else 'BLOCKED'}**.",
        "- Full product build: **NOT READY**.",
        "",
        "## Critical projects",
        "",
        "| Project | Present |",
        "|---|---:|",
    ]
    for path, present in report["critical_projects"].items():
        lines.append(f"| `{path}` | {'yes' if present else 'no'} |")
    lines.extend(["", "## Full-build blockers", ""])
    lines.extend(f"- {item}" for item in report["full_product_build_blockers"])
    lines.extend([
        "",
        "## Acquisition policy",
        "",
        report["download_policy"],
        f"The current shortfall against the official recommendation is **{report['capacity_shortfall_bytes'] / 1024**3:.1f} GiB**. See [{report['official_requirements_url']}]({report['official_requirements_url']}).",
        "The checkout may reside on a separately capacity-planned build volume. Completing the selected source checkout does not by itself make a device-specific product safe or flashable.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aosp", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.aosp)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"selected projects: {report['materialized_selected_project_count']}/{report['selected_manifest_project_count']}")
    print("full product build: NOT READY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
