#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Report android.microntek method references from private APKs without copying code."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from extract_dex_api import DexFormatError, DexReader, iter_dex_inputs


def audit(path: Path, java_prefix: str) -> list[tuple[str, str, str, str, str]]:
    descriptor_prefix = "L" + java_prefix.replace(".", "/")
    readers = [DexReader(data, entry_name) for entry_name, data in iter_dex_inputs(path)]
    locally_defined = set().union(*(reader.defined_types for reader in readers))
    references: set[tuple[str, str, str, tuple[str, ...]]] = set()
    for reader in readers:
        references.update(reader.method_references(descriptor_prefix, locally_defined))
    return [
        (path.name, class_name, method, return_type, ";".join(parameters))
        for class_name, method, return_type, parameters in sorted(references)
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifacts", nargs="+", type=Path)
    parser.add_argument("--prefix", default="android.microntek.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        rows = [row for artifact in args.artifacts for row in audit(artifact, args.prefix)]
    except (OSError, DexFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    handle = args.output.open("w", newline="", encoding="utf-8") if args.output else sys.stdout
    try:
        writer = csv.writer(handle)
        writer.writerow(("artifact", "class", "method", "return_type", "parameters"))
        writer.writerows(rows)
    finally:
        if args.output:
            handle.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
