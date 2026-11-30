#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re

try:
    from .diagnostics import read_source
except ImportError:  # direct script execution
    from diagnostics import read_source


BLOCK_RE = re.compile(r"^\s*\d+\s+\d+\s+(\d+)\s+(\S+)\s*$")
LINK_RE = re.compile(r"\s(\S+) -> (/dev/block/\S+)\s*$")
DIR_RE = re.compile(r"^== (/dev/block/\S*by-name)\s*$")


@dataclass(frozen=True)
class Partition:
    name: str
    target: str
    block_device: str
    blocks_kib: int | None
    slot: str
    base_name: str
    source_line: int


def split_slot(name: str) -> tuple[str, str]:
    if name.endswith("_a") or name.endswith("_b"):
        return name[-1], name[:-2]
    return "", name


def parse_partitions(text: str) -> list[Partition]:
    sizes: dict[str, int] = {}
    links: dict[str, Partition] = {}
    current_dir = ""
    for number, line in enumerate(text.splitlines(), start=1):
        block = BLOCK_RE.match(line)
        if block:
            sizes[block.group(2)] = int(block.group(1))
            continue
        directory = DIR_RE.match(line)
        if directory:
            current_dir = directory.group(1)
            continue
        link = LINK_RE.search(line)
        if not link or not current_dir:
            continue
        name, target = link.groups()
        # Duplicate listings are normal. Prefer /dev/block/by-name evidence.
        if name in links:
            continue
        device = PurePosixPath(target).name
        slot, base = split_slot(name)
        links[name] = Partition(name, target, device, sizes.get(device), slot, base, number)
    return sorted(links.values(), key=lambda item: item.name)


def summarize(partitions: list[Partition], source: str) -> dict[str, object]:
    names = {p.name for p in partitions}
    bases: dict[str, set[str]] = {}
    for item in partitions:
        if item.slot:
            bases.setdefault(item.base_name, set()).add(item.slot)
    complete_pairs = sorted(base for base, slots in bases.items() if slots == {"a", "b"})
    return {
        "schema_version": 1,
        "source": source,
        "classification": "CONFIRMED FROM DIAGNOSTIC",
        "partition_count": len(partitions),
        "has_super": "super" in names,
        "complete_ab_pairs": complete_pairs,
        "critical_present": {name: name in names for name in (
            "boot_a", "boot_b", "recovery_a", "recovery_b", "dtbo_a", "dtbo_b",
            "vbmeta_a", "vbmeta_b", "super", "persist", "modemst1", "modemst2", "fsg", "fsc",
        )},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Parse read-only Android by-name partition listings")
    parser.add_argument("input", type=Path)
    parser.add_argument("--section", default=None)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    args = parser.parse_args()
    text, source = read_source(args.input, args.section)
    partitions = parse_partitions(text)
    if not partitions:
        raise SystemExit("no by-name partition symlinks found")
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("name", "target", "block_device", "blocks_kib", "slot", "base_name", "evidence"))
        for item in partitions:
            writer.writerow((item.name, item.target, item.block_device, item.blocks_kib or "", item.slot,
                             item.base_name, f"{source}:{item.source_line}"))
    args.summary.write_text(json.dumps(summarize(partitions, source), indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
