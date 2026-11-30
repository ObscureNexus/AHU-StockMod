#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Build a fail-closed live backup requirement set from the observed partition map."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


EXCLUDED_BLOCK_DEVICES = {
    "mmcblk0": "whole-device image is about 233 GiB and duplicates named partitions",
    "mmcblk0rpmb": "RPMB is not a normal raw partition and needs a device-specific secure procedure",
}
SEPARATE_USER_DATA = {
    "userdata": "personal/encrypted data; handle separately with explicit privacy and capacity planning",
}
VOLATILE_OPTIONAL = {
    "logdump": "diagnostic log storage",
    "logfs": "diagnostic log storage",
    "rawdump": "crash dump storage",
}
UNIQUE_SENSITIVE = {
    "devinfo", "fsc", "fsg", "keystore", "metadata", "modemst1", "modemst2", "persist",
    "privdata1", "privdata2", "secdata", "ssd", "storsec", "uefivarstore",
}


def load_partitions(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def classify(rows: list[dict[str, str]]) -> dict[str, object]:
    required = []
    excluded = []
    separate = []
    optional = []
    for row in rows:
        name = row["name"]
        entry = {
            "name": name,
            "expected_bytes": int(row["blocks_kib"]) * 1024,
            "source_block_device": row["target"],
            "sensitive_unique": name in UNIQUE_SENSITIVE,
        }
        if name in EXCLUDED_BLOCK_DEVICES:
            excluded.append({**entry, "reason": EXCLUDED_BLOCK_DEVICES[name]})
        elif name in SEPARATE_USER_DATA:
            separate.append({**entry, "reason": SEPARATE_USER_DATA[name]})
        elif name in VOLATILE_OPTIONAL:
            optional.append({**entry, "reason": VOLATILE_OPTIONAL[name]})
        else:
            required.append(entry)
    return {
        "schema_version": 1,
        "classification": "BACKUP REQUIREMENTS ONLY — NO DEVICE I/O",
        "required_partitions": required,
        "required_partition_count": len(required),
        "required_uncompressed_bytes": sum(item["expected_bytes"] for item in required),
        "unique_sensitive_count": sum(bool(item["sensitive_unique"]) for item in required),
        "separate_userdata": separate,
        "optional_volatile": optional,
        "excluded_special_devices": excluded,
        "acceptance": [
            "Every required image has the exact observed byte size.",
            "Every image has SHA-256 recorded in a machine-readable manifest.",
            "Two independent reads produce identical SHA-256 values.",
            "The backup is stored off-device and the sensitive subset is encrypted at rest.",
            "A restore path is proven independently before any system write.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    lines = [
        "# Live stock backup requirements",
        "",
        "This is an offline requirement set only. It performs no ADB, root, fastboot, block-device read or write.",
        "",
        f"- Required named partitions: **{report['required_partition_count']}**.",
        f"- Expected uncompressed payload: **{report['required_uncompressed_bytes'] / 1024**3:.2f} GiB**.",
        f"- Unique/sensitive partitions inside that set: **{report['unique_sensitive_count']}**.",
        "- `userdata` is a separate privacy/capacity decision.",
        "- Whole `mmcblk0` and RPMB are not treated as ordinary image files.",
        "",
        "## Required partition set",
        "",
        "| Partition | Expected bytes | Sensitive/unique |",
        "|---|---:|---:|",
    ]
    for item in report["required_partitions"]:
        lines.append(f"| `{item['name']}` | {item['expected_bytes']} | {'yes' if item['sensitive_unique'] else 'no'} |")
    lines.extend(["", "## Acceptance criteria", ""])
    lines.extend(f"- {item}" for item in report["acceptance"])
    lines.extend([
        "",
        "The backup gate remains unresolved until these criteria are met on the live IQP94M245P and a restore has been demonstrated. The LF2 OTA candidate is not a substitute for unique partitions such as `persist`, `fsg`, `modemst*`, private data, metadata or device state.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partitions", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = classify(load_partitions(args.partitions))
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"required partitions: {report['required_partition_count']}")
    print(f"expected bytes: {report['required_uncompressed_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
