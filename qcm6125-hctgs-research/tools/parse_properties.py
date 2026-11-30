#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re

try:
    from .diagnostics import read_source
except ImportError:  # direct script execution
    from diagnostics import read_source


PROPERTY_RE = re.compile(r"^\[([^\]]+)\]: \[(.*)\]$")

# Deliberately excludes serial numbers, network values and fingerprints.
PROFILE_KEYS = {
    "android_release": "ro.build.version.release",
    "android_api": "ro.build.version.sdk",
    "vendor_release": "ro.vendor.build.version.release",
    "vendor_api": "ro.vendor.build.version.sdk",
    "build_id": "ro.build.id",
    "build_incremental": "ro.build.version.incremental",
    "build_type": "ro.build.type",
    "product_device": "ro.product.device",
    "product_board": "ro.product.board",
    "board_platform": "ro.board.platform",
    "mcu_version": "persist.product.mcuversion",
    "treble_enabled": "ro.treble.enabled",
    "dynamic_partitions": "ro.boot.dynamic_partitions",
    "ab_update": "ro.build.ab_update",
    "virtual_ab": "ro.virtual_ab.enabled",
    "slot_suffix": "ro.boot.slot_suffix",
    "flash_locked": "ro.boot.flash.locked",
    "verified_boot_state": "ro.boot.verifiedbootstate",
    "vbmeta_device_state": "ro.boot.vbmeta.device_state",
    "debuggable": "ro.debuggable",
    "security_patch": "ro.build.version.security_patch",
}


@dataclass(frozen=True)
class Property:
    value: str
    line: int


def parse_properties(text: str) -> dict[str, Property]:
    result: dict[str, Property] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        match = PROPERTY_RE.match(line)
        if match:
            result[match.group(1)] = Property(match.group(2), number)
    return result


def build_profile(properties: dict[str, Property], source: str) -> dict[str, object]:
    facts: dict[str, object] = {}
    missing: list[str] = []
    for field, key in PROFILE_KEYS.items():
        item = properties.get(key)
        if item is None:
            missing.append(key)
            continue
        facts[field] = {
            "value": item.value,
            "classification": "CONFIRMED FROM DIAGNOSTIC",
            "confidence": "high",
            "evidence": f"{source}:{item.line} ({key})",
        }
    return {
        "schema_version": 1,
        "sanitized": True,
        "source": source,
        "facts": facts,
        "missing_allowlisted_properties": missing,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a sanitized hardware profile from Android getprop output")
    parser.add_argument("input", type=Path)
    parser.add_argument("--section", default=None, help="section name when input is a consolidated report")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text, source = read_source(args.input, args.section)
    profile = build_profile(parse_properties(text), source)
    rendered = json.dumps(profile, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
