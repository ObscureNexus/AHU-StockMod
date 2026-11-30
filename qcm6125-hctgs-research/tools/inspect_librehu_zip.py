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
    from .diagnostics import safe_relative_path
except ImportError:  # direct script execution
    from diagnostics import safe_relative_path


def _manifest_records(value: object) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    if isinstance(value, dict):
        keys = set(value)
        if keys & {"path", "name", "file"} and keys & {"sha256", "sha-256", "hash"}:
            records.append(value)
        for child in value.values():
            records.extend(_manifest_records(child))
    elif isinstance(value, list):
        for child in value:
            records.extend(_manifest_records(child))
    return records


def inspect_zip(path: Path, max_total: int) -> dict[str, object]:
    entries: list[dict[str, object]] = []
    seen: set[str] = set()
    total = 0
    manifest_raw: bytes | None = None
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            safe_relative_path(info.filename.rstrip("/"))
            if info.filename in seen:
                raise ValueError(f"duplicate ZIP entry: {info.filename}")
            seen.add(info.filename)
            if info.is_dir():
                continue
            total += info.file_size
            if total > max_total:
                raise ValueError(f"uncompressed ZIP exceeds limit of {max_total} bytes")
            data = archive.read(info)
            digest = hashlib.sha256(data).hexdigest()
            entries.append({"path": info.filename, "size": info.file_size, "sha256": digest})
            if info.filename == "manifest.json":
                manifest_raw = data

    checks: list[dict[str, object]] = []
    if manifest_raw is not None:
        manifest = json.loads(manifest_raw.decode("utf-8"))
        actual = {item["path"]: item for item in entries}
        for record in _manifest_records(manifest):
            name = str(record.get("path") or record.get("name") or record.get("file"))
            expected_hash = str(record.get("sha256") or record.get("sha-256") or record.get("hash")).lower()
            item = actual.get(name)
            checks.append({
                "path": name,
                "present": item is not None,
                "hash_matches": item is not None and item["sha256"] == expected_hash,
                "size_matches": item is not None and (
                    "size" not in record or item["size"] == int(record["size"])
                ),
            })
    return {
        "archive": path.name,
        "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "entry_count": len(entries),
        "uncompressed_bytes": total,
        "entries": entries,
        "manifest_present": manifest_raw is not None,
        "manifest_checks": checks,
        "manifest_all_ok": bool(checks) and all(
            row["present"] and row["hash_matches"] and row["size_matches"] for row in checks
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely inventory and verify a LibreHU diagnostic ZIP")
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-uncompressed-mib", type=int, default=256)
    args = parser.parse_args()
    report = inspect_zip(args.archive, args.max_uncompressed_mib * 1024 * 1024)
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if report["manifest_present"] and report["manifest_all_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
