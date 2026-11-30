#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from .diagnostics import parse_consolidated
except ImportError:  # direct script execution
    from diagnostics import parse_consolidated


def verify(path: Path) -> dict[str, object]:
    sections = parse_consolidated(path)
    if "manifest.json" not in sections:
        raise ValueError("manifest.json section is missing")
    manifest = json.loads(sections["manifest.json"].content)
    rows = []
    skipped = []
    for entry in manifest.get("entries", []):
        name = entry.get("name")
        if "skipped" in entry:
            skipped.append({"path": name, "reason": entry.get("skipped")})
            continue
        section = sections.get(name)
        actual = section.content.encode("utf-8") if section else None
        rows.append({
            "path": name,
            "present": section is not None,
            "size_matches": actual is not None and len(actual) == entry.get("size"),
            "hash_matches": actual is not None and hashlib.sha256(actual).hexdigest() == entry.get("sha256"),
        })
    listed = {row["path"] for row in rows} | {row["path"] for row in skipped}
    unlisted = sorted(set(sections) - listed - {"manifest.json"})
    return {
        "source": path.name,
        "section_count": len(sections),
        "manifest_anonymised": manifest.get("anonymised"),
        "verified_entry_count": len(rows),
        "skipped_entry_count": len(skipped),
        "all_listed_entries_valid": bool(rows) and all(
            row["present"] and row["size_matches"] and row["hash_matches"] for row in rows
        ),
        "unlisted_sections": unlisted,
        "skipped": skipped,
        "checks": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify consolidated sections against their embedded manifest")
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify(args.report)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if result["all_listed_entries_valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
