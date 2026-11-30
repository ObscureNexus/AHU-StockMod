#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

try:
    from .diagnostics import parse_consolidated, safe_relative_path
except ImportError:  # direct script execution
    from diagnostics import parse_consolidated, safe_relative_path


def compare(report_path: Path, zip_path: Path) -> dict[str, object]:
    sections = parse_consolidated(report_path)
    archive_entries: dict[str, bytes] = {}
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            safe_relative_path(info.filename)
            if info.filename in archive_entries:
                raise ValueError(f"duplicate ZIP entry: {info.filename}")
            archive_entries[info.filename] = archive.read(info)

    checks = []
    for name in sorted(set(sections) | set(archive_entries)):
        section = sections.get(name)
        zip_bytes = archive_entries.get(name)
        report_bytes = section.content.encode("utf-8") if section else None
        checks.append({
            "path": name,
            "in_consolidated": section is not None,
            "in_zip": zip_bytes is not None,
            "bytes_match": report_bytes is not None and zip_bytes is not None and report_bytes == zip_bytes,
        })
    all_match = bool(checks) and all(
        row["in_consolidated"] and row["in_zip"] and row["bytes_match"] for row in checks
    )
    return {
        "consolidated": report_path.name,
        "archive": zip_path.name,
        "archive_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "entry_count": len(checks),
        "all_entries_byte_identical": all_match,
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Byte-compare a consolidated report with its source ZIP")
    parser.add_argument("report", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compare(args.report, args.archive)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if result["all_entries_byte_identical"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
