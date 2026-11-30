#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Extract the captured kernel config and check its stock FCM requirements."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


CONFIG_HEADER = re.compile(r"^# Linux/\S+ ([0-9]+\.[0-9]+\.[0-9]+) Kernel Configuration$")
CONFIG_VALUE = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
CONFIG_UNSET = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")

CATEGORIES = {
    "architecture_and_compat": (
        "CONFIG_ARM64", "CONFIG_64BIT", "CONFIG_COMPAT", "CONFIG_ARMV8_DEPRECATED",
        "CONFIG_CP15_BARRIER_EMULATION", "CONFIG_SETEND_EMULATION", "CONFIG_SWP_EMULATION",
    ),
    "android_ipc_and_namespaces": (
        "CONFIG_ANDROID", "CONFIG_ANDROID_BINDER_IPC", "CONFIG_ANDROID_BINDERFS",
        "CONFIG_ANDROID_BINDER_DEVICES", "CONFIG_ASHMEM", "CONFIG_NAMESPACES",
        "CONFIG_PID_NS", "CONFIG_NET_NS", "CONFIG_UTS_NS", "CONFIG_IPC_NS",
    ),
    "security": (
        "CONFIG_SECURITY", "CONFIG_SECURITY_SELINUX", "CONFIG_SECURITY_SELINUX_BOOTPARAM",
        "CONFIG_SECURITY_SELINUX_DEVELOP", "CONFIG_AUDIT", "CONFIG_SECCOMP", "CONFIG_SECCOMP_FILTER",
        "CONFIG_BPF_JIT", "CONFIG_BPF_JIT_ALWAYS_ON",
    ),
    "storage_and_verified_boot": (
        "CONFIG_BLK_DEV_DM", "CONFIG_DM_VERITY", "CONFIG_DM_VERITY_FEC", "CONFIG_DM_CRYPT",
        "CONFIG_EXT4_FS", "CONFIG_EXT4_FS_POSIX_ACL", "CONFIG_F2FS_FS",
        "CONFIG_F2FS_FS_POSIX_ACL", "CONFIG_OVERLAY_FS", "CONFIG_SQUASHFS",
    ),
    "cgroups": (
        "CONFIG_CGROUPS", "CONFIG_CGROUP_BPF", "CONFIG_CGROUP_CPUACCT", "CONFIG_CGROUP_FREEZER",
        "CONFIG_CGROUP_SCHED", "CONFIG_MEMCG", "CONFIG_CPUSETS",
    ),
    "hardware_frameworks": (
        "CONFIG_DRM", "CONFIG_FB", "CONFIG_BACKLIGHT_CLASS_DEVICE", "CONFIG_INPUT_TOUCHSCREEN",
        "CONFIG_SND", "CONFIG_USB", "CONFIG_USB_GADGET", "CONFIG_CFG80211", "CONFIG_WLAN",
    ),
}


def extract_config(report: Path) -> tuple[str, dict[str, str]]:
    version = ""
    config: dict[str, str] = {}
    in_config = False
    for line in report.read_text(encoding="utf-8", errors="replace").splitlines():
        header = CONFIG_HEADER.fullmatch(line)
        if header:
            if in_config:
                raise ValueError("multiple kernel configurations found")
            version = header.group(1)
            in_config = True
            continue
        if not in_config:
            continue
        if line == "# exit=0":
            break
        value = CONFIG_VALUE.fullmatch(line)
        unset = CONFIG_UNSET.fullmatch(line)
        if value:
            config[value.group(1)] = value.group(2).strip('"')
        elif unset:
            config[unset.group(1)] = "n"
    if not version or not config:
        raise ValueError("kernel configuration section not found")
    return version, config


def parse_kconfig_fragment(path: Path) -> dict[str, str]:
    config: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        value = CONFIG_VALUE.fullmatch(line)
        unset = CONFIG_UNSET.fullmatch(line)
        if value:
            config[value.group(1)] = value.group(2).strip('"')
        elif unset:
            config[unset.group(1)] = "n"
    return config


def check_aosp_kernel_source(root: Path, kernel_version: str, config: dict[str, str]) -> dict[str, object]:
    base_path = root / "android-base.config"
    conditional_path = root / "android-base-conditional.xml"
    if not base_path.is_file() or not conditional_path.is_file():
        raise ValueError(f"incomplete AOSP kernel config source: {root}")
    base = parse_kconfig_fragment(base_path)
    raw_xml = conditional_path.read_text(encoding="utf-8")
    meta = ET.fromstring("<root>" + raw_xml + "</root>")
    minimum = meta.find("kernel").get("minlts")
    requirements = dict(base)
    applied_groups = 0
    skipped_groups = 0
    for group in meta.findall("group"):
        conditions = [config_entry(item) for item in group.findall("./conditions/config")]
        if all(config_matches(config.get(str(item["key"])), str(item["required"])) for item in conditions):
            applied_groups += 1
            for item in group.findall("config"):
                entry = config_entry(item)
                requirements[str(entry["key"])] = str(entry["required"])
        else:
            skipped_groups += 1
    mismatches = [
        {"key": key, "required": required, "actual": config.get(key, "n")}
        for key, required in sorted(requirements.items())
        if not config_matches(config.get(key), required)
    ]
    return {
        "source": str(root.resolve()),
        "minimum_lts": minimum,
        "version_compatible": version_tuple(kernel_version) >= version_tuple(minimum),
        "base_requirements": len(base),
        "applicable_conditional_groups": applied_groups,
        "skipped_conditional_groups": skipped_groups,
        "requirements_checked": len(requirements),
        "requirements_matched": len(requirements) - len(mismatches),
        "mismatches": mismatches,
        "passed": version_tuple(kernel_version) >= version_tuple(minimum) and not mismatches,
        "requirement_map": requirements,
    }


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.split("."))


def config_matches(actual: str | None, required: str) -> bool:
    # Kconfig tristate n is equivalent to an absent key in /proc/config.gz.
    return (actual if actual is not None else "n") == required


def config_entry(element: ET.Element) -> dict[str, str | bool | None]:
    key = (element.findtext("key") or "").strip()
    value = element.find("value")
    return {
        "key": key,
        "required": (value.text or "").strip() if value is not None else None,
        "type": value.get("type") if value is not None else None,
    }


def check_fcm(matrix: Path, kernel_version: str, config: dict[str, str]) -> dict[str, object]:
    root = ET.parse(matrix).getroot()
    runtime = version_tuple(kernel_version)
    candidates = []
    for group in root.findall("kernel"):
        declared = group.get("version", "")
        required_version = version_tuple(declared)
        if runtime[:2] == required_version[:2] and runtime >= required_version:
            candidates.append(group)
    if not candidates:
        return {
            "matrix": str(matrix.resolve()), "applicable_groups": 0,
            "version_compatible": False, "passed": False, "requirements": [],
        }

    results = []
    applied_groups = 0
    skipped_groups = 0
    for group_index, group in enumerate(candidates):
        conditions = [config_entry(item) for item in group.findall("./conditions/config")]
        condition_met = all(
            entry["required"] is not None
            and config_matches(config.get(str(entry["key"])), str(entry["required"]))
            for entry in conditions
        )
        if conditions and not condition_met:
            skipped_groups += 1
            continue
        applied_groups += 1
        for item in group.findall("config"):
            entry = config_entry(item)
            actual = config.get(str(entry["key"]))
            required = entry["required"]
            matched = required is not None and config_matches(actual, str(required))
            results.append({
                **entry, "actual": actual if actual is not None else "n", "matched": matched,
                "group": group_index, "minimum_kernel": group.get("version"),
            })
    return {
        "matrix": str(matrix.resolve()),
        "matrix_level": root.get("level"),
        "version_compatible": True,
        "applicable_groups": applied_groups,
        "condition_skipped_groups": skipped_groups,
        "requirements_checked": len(results),
        "requirements_matched": sum(bool(item["matched"]) for item in results),
        "passed": bool(results) and all(bool(item["matched"]) for item in results),
        "requirements": results,
    }


def analyze(report_path: Path, matrix_path: Path, aosp_kernel_config: Path | None = None) -> dict[str, object]:
    version, config = extract_config(report_path)
    fcm = check_fcm(matrix_path, version, config)
    aosp_source = check_aosp_kernel_source(aosp_kernel_config, version, config) if aosp_kernel_config else None
    if aosp_source:
        stock_map = {
            str(item["key"]): str(item["required"])
            for item in fcm["requirements"]
        }
        aosp_source["matches_stock_built_requirement_set"] = aosp_source.pop("requirement_map") == stock_map
    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "source": str(report_path.resolve()),
        "kernel_version": version,
        "config_entries": len(config),
        "fcm_check": fcm,
        "aosp14_source_check": aosp_source,
        "feature_inventory": {
            category: {key: config.get(key, "n") for key in keys}
            for category, keys in CATEGORIES.items()
        },
    }


def render_markdown(report: dict[str, object]) -> str:
    fcm = report["fcm_check"]
    aosp = report.get("aosp14_source_check")
    missing = [entry for entry in fcm["requirements"] if not entry["matched"]]
    lines = [
        "# Stock kernel / FCM-5 analysis",
        "",
        f"- Captured kernel: **{report['kernel_version']}**, {report['config_entries']} parsed Kconfig entries.",
        f"- Applicable FCM-5 groups: **{fcm['applicable_groups']}**; skipped conditional groups: {fcm['condition_skipped_groups']}.",
        f"- Required configs: **{fcm['requirements_matched']}/{fcm['requirements_checked']}** matched.",
        f"- Static FCM kernel result: **{'PASS' if fcm['passed'] else 'FAIL'}**.",
        "",
        "This checks the captured `/proc/config.gz` against the kernel clauses in the stock FCM-5 matrix. It is not a substitute for Android's `checkvintf` runtime check.",
    ]
    if aosp:
        lines.extend([
            "",
            "## Official AOSP 14 r75 source check",
            "",
            f"- Minimum LTS: **{aosp['minimum_lts']}**; runtime version compatible: **{aosp['version_compatible']}**.",
            f"- Requirements: **{aosp['requirements_matched']}/{aosp['requirements_checked']}** matched.",
            f"- Requirement set equals the stock assembled FCM-5 kernel clauses: **{aosp['matches_stock_built_requirement_set']}**.",
            f"- Result: **{'PASS' if aosp['passed'] else 'FAIL'}**.",
        ])
    lines.extend([
        "",
        "## Feature inventory",
        "",
        "| Area | Values |",
        "|---|---|",
    ])
    for category, values in report["feature_inventory"].items():
        rendered = ", ".join(f"{key.removeprefix('CONFIG_')}={value}" for key, value in values.items())
        lines.append(f"| {category.replace('_', ' ')} | `{rendered}` |")
    lines.extend(["", "## FCM mismatches", ""])
    if not missing:
        lines.append("None in the applicable 4.14 groups.")
    else:
        lines.extend(["| Key | Required | Actual |", "|---|---:|---:|"])
        for item in missing:
            lines.append(f"| `{item['key']}` | `{item['required']}` | `{item['actual']}` |")
    lines.extend([
        "",
        "## Interpretation",
        "",
        "The stock 4.14 kernel is suitable as a preservation baseline for a first hybrid bring-up only. Passing FCM-5 does not prove Android 14 userspace compatibility, QLED/touch correctness, or enforcing SELinux operation. The prebuilt boot kernel and its DTBO should remain unchanged for the first bench image.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--matrix", required=True, type=Path)
    parser.add_argument("--aosp-kernel-config", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    result = analyze(args.report, args.matrix, args.aosp_kernel_config)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(result), encoding="utf-8")
    print(f"kernel: {result['kernel_version']}")
    print(f"configs: {result['config_entries']}")
    print(f"fcm: {'PASS' if result['fcm_check']['passed'] else 'FAIL'}")
    return 0 if result["fcm_check"]["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
