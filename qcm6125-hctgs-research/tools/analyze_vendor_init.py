#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Inventory vendor init services and hardware paths directly from vendor.img."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


LS_PATTERN = re.compile(r"^/\d+/([0-7]{6})/\d+/\d+/([^/]+)/([^/]*)/$")
DEVICE_PATTERN = re.compile(r"(?<![\w])(/dev/[A-Za-z0-9_.:/-]+)")
SYS_PATTERN = re.compile(r"(?<![\w])(/sys/[A-Za-z0-9_.:/-]+)")


def debugfs(image: Path, command: str) -> bytes:
    result = subprocess.run(
        ["debugfs", "-R", command, str(image)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0 or b"File not found" in result.stderr:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip())
    return result.stdout


def list_rc_files(image: Path, root: str) -> list[str]:
    text = debugfs(image, f"ls -p {root}").decode("utf-8", "replace")
    files = []
    for line in text.splitlines():
        match = LS_PATTERN.match(line)
        if match and match.group(2).endswith(".rc") and match.group(1).startswith("10"):
            files.append(root + "/" + match.group(2))
    return sorted(files)


def parse_rc(text: str, source: str) -> dict[str, object]:
    services: list[dict[str, object]] = []
    triggers: list[str] = []
    current: dict[str, object] | None = None
    world_writable: list[dict[str, str]] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        tokens = stripped.split()
        if tokens[0] == "service" and len(tokens) >= 3:
            current = {
                "name": tokens[1],
                "executable": tokens[2],
                "arguments": tokens[3:],
                "source": source,
                "class": [],
                "user": None,
                "groups": [],
                "interfaces": [],
                "capabilities": [],
                "seclabel": None,
                "disabled": False,
                "oneshot": False,
            }
            services.append(current)
            continue
        if tokens[0] == "on":
            current = None
            triggers.append(stripped[3:].strip())
        if tokens[0] in ("chmod", "chown") and len(tokens) >= 3:
            if tokens[0] == "chmod" and tokens[1] in ("0666", "0777"):
                world_writable.append({"mode": tokens[1], "path": tokens[2], "source": source})
        if current is None or not raw_line[:1].isspace():
            continue
        option = tokens[0]
        if option == "class":
            current["class"] = tokens[1:]
        elif option == "user" and len(tokens) > 1:
            current["user"] = tokens[1]
        elif option == "group":
            current["groups"] = tokens[1:]
        elif option == "interface":
            current["interfaces"].append(" ".join(tokens[1:]))
        elif option == "capabilities":
            current["capabilities"] = tokens[1:]
        elif option == "seclabel" and len(tokens) > 1:
            current["seclabel"] = tokens[1]
        elif option == "disabled":
            current["disabled"] = True
        elif option == "oneshot":
            current["oneshot"] = True
    return {
        "services": services,
        "triggers": triggers,
        "device_nodes": sorted(set(DEVICE_PATTERN.findall(text))),
        "sysfs_paths": sorted(set(SYS_PATTERN.findall(text))),
        "world_writable": world_writable,
    }


def analyze(vendor_image: Path) -> dict[str, object]:
    image = vendor_image.resolve()
    if not image.is_file():
        raise ValueError(f"vendor image missing: {image}")
    paths = list_rc_files(image, "/etc/init") + list_rc_files(image, "/etc/init/hw")
    parsed = []
    for path in paths:
        text = debugfs(image, f"cat {path}").decode("utf-8", "replace")
        parsed.append(parse_rc(text, path))
    services = [service for item in parsed for service in item["services"]]
    device_nodes = sorted({path for item in parsed for path in item["device_nodes"]})
    sysfs_paths = sorted({path for item in parsed for path in item["sysfs_paths"]})
    world_writable = [row for item in parsed for row in item["world_writable"]]
    hardware_services = [
        service for service in services
        if service["executable"].startswith("/vendor/bin/hw/")
    ]
    cross_partition_services = [
        service for service in services
        if service["executable"].startswith("/system/")
        and not service["executable"].startswith("/system/vendor/")
    ]
    legacy_vendor_alias_services = [
        service for service in services
        if service["executable"].startswith("/system/vendor/")
    ]
    hct_services = [
        service for service in services
        if "hct" in service["name"].lower()
        or "hct" in service["executable"].lower()
        or "mtc" in service["name"].lower()
    ]
    return {
        "schema_version": 1,
        "classification": "OFFLINE STATIC ANALYSIS",
        "rc_files": paths,
        "services": services,
        "device_nodes": device_nodes,
        "sysfs_paths": sysfs_paths,
        "world_writable_rules": world_writable,
        "summary": {
            "rc_file_count": len(paths),
            "service_count": len(services),
            "vendor_hw_service_count": len(hardware_services),
            "cross_partition_system_service_count": len(cross_partition_services),
            "legacy_system_vendor_alias_service_count": len(legacy_vendor_alias_services),
            "hct_service_count": len(hct_services),
            "device_node_count": len(device_nodes),
            "sysfs_path_count": len(sysfs_paths),
            "world_writable_rule_count": len(world_writable),
        },
        "hardware_services": hardware_services,
        "cross_partition_system_services": cross_partition_services,
        "legacy_system_vendor_alias_services": legacy_vendor_alias_services,
        "hct_services": hct_services,
    }


def render_markdown(report: dict[str, object]) -> str:
    summary = report["summary"]
    lines = [
        "# Vendor init and hardware-path inventory",
        "",
        "## Result",
        "",
        f"- Parsed vendor init files: **{summary['rc_file_count']}**.",
        f"- Declared services: **{summary['service_count']}**.",
        f"- Services executing from `/vendor/bin/hw`: **{summary['vendor_hw_service_count']}**.",
        f"- Vendor init services executing `/system/*`: **{summary['cross_partition_system_service_count']}**.",
        f"- Services using the legacy `/system/vendor` alias (still vendor-owned): **{summary['legacy_system_vendor_alias_service_count']}**.",
        f"- HCT/MTC-named services: **{summary['hct_service_count']}**.",
        f"- Referenced `/dev` paths: **{summary['device_node_count']}**.",
        f"- World-writable `0666`/`0777` rules: **{summary['world_writable_rule_count']}**.",
        "",
        "## Hardware HAL services",
        "",
        "| Service | Executable | User | Groups |",
        "|---|---|---|---|",
    ]
    for service in report["hardware_services"]:
        groups = " ".join(service["groups"])
        lines.append(f"| `{service['name']}` | `{service['executable']}` | {service['user'] or 'default'} | {groups} |")
    lines.extend([
        "",
        "## HCT-specific coupling",
        "",
        "The stock `init.hct.rc` modifies permissions for MCU/video/serial nodes including `/dev/mtc-car`, `/dev/mtc-av`, `/dev/mtc-dab`, `/dev/mtc-cvbs`, `/dev/mtc-360-*`, `/dev/ttyS*`, `/dev/ttyHS*`, `/dev/ttyV*` and `/dev/goc_serial`. It also starts multiple scripts from `/system/bin` in response to HCT properties. Replacing system while retaining vendor therefore requires either preserving those exact framework-side scripts or deliberately reimplementing each required feature.",
        "",
        "The stock file grants several nodes mode `0666` or `0777`. Those permissions are evidence of the original behavior, not a policy to copy into the hybrid ROM. A new implementation should use narrow SELinux domains, ownership and Binder mediation.",
        "",
        "## Cross-partition services",
        "",
        "| Service | `/system` executable | Triggered/disabled |",
        "|---|---|---|",
    ])
    for service in report["cross_partition_system_services"]:
        lines.append(
            f"| `{service['name']}` | `{service['executable']}` | "
            f"{'disabled' if service['disabled'] else 'automatic'} |"
        )
    lines.extend(["", "## HCT device nodes", ""])
    hct_nodes = [
        path for path in report["device_nodes"]
        if any(token in path for token in ("mtc", "ttyS", "ttyHS", "ttyV", "goc"))
    ]
    lines.extend(f"- `{path}`" for path in hct_nodes)
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.vendor)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    for key, value in report["summary"].items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
