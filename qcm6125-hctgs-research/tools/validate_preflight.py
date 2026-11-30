#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_GATES = {
    "exact_oem_firmware_with_hash_and_provenance": "Exact IQP94M245P/S10A_123/HCTGS OEM package verified",
    "full_unique_partition_backup_hashed": "Complete unique/boot-critical partition backup hashed",
    "restore_path_independently_verified": "Restore procedure independently proven for this device",
    "fastboot_usb_verified": "Bootloader fastboot and host USB transport verified",
    "fastbootd_verified": "Userspace fastbootd exposure verified",
    "avb_chain_documented": "Complete AVB/vbmeta chain documented",
    "super_metadata_and_stock_images_present": "Current super metadata and exact stock images present",
    "vehicle_bench_test_plan_approved": "Parked bench test and rollback plan approved",
}


def evaluate(data: dict[str, object]) -> dict[str, object]:
    gates = []
    for key, description in REQUIRED_GATES.items():
        passed = data.get(key) is True
        gates.append({"key": key, "description": description, "passed": passed})
    return {
        "decision": "GO" if all(gate["passed"] for gate in gates) else "NO-GO",
        "safe_default": "NO-GO",
        "gates": gates,
        "warning": "This checker never authorizes or performs device writes.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate non-destructive recovery prerequisites")
    parser.add_argument("checklist", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(json.loads(args.checklist.read_text(encoding="utf-8")))
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if report["decision"] == "GO" else 3


if __name__ == "__main__":
    raise SystemExit(main())
