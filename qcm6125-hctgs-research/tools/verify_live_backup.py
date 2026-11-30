#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Verify two offline live-partition backup reads without accessing a device."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_image(root: Path, name: str, expected_bytes: int) -> dict[str, object]:
    path = root / f"{name}.img"
    result: dict[str, object] = {
        "path": str(path),
        "exists": path.is_file(),
        "regular_non_symlink": path.is_file() and not path.is_symlink(),
        "expected_bytes": expected_bytes,
    }
    if not result["regular_non_symlink"]:
        result.update({"actual_bytes": None, "size_matches": False, "sha256": None})
        return result
    actual = path.stat().st_size
    result.update({
        "actual_bytes": actual,
        "size_matches": actual == expected_bytes,
        "sha256": sha256(path),
    })
    return result


def verify(requirements: Path, read_a: Path, read_b: Path) -> dict[str, object]:
    spec = json.loads(requirements.read_text(encoding="utf-8"))
    if spec.get("classification") != "BACKUP REQUIREMENTS ONLY — NO DEVICE I/O":
        raise ValueError("unrecognized backup requirements file")
    if read_a.resolve() == read_b.resolve():
        raise ValueError("read A and read B must be different directories")
    if not read_a.is_dir() or not read_b.is_dir():
        raise FileNotFoundError("both backup-read directories must exist")

    rows: list[dict[str, object]] = []
    for item in spec["required_partitions"]:
        name = item["name"]
        a = inspect_image(read_a, name, item["expected_bytes"])
        b = inspect_image(read_b, name, item["expected_bytes"])
        separate_files = False
        if a["regular_non_symlink"] and b["regular_non_symlink"]:
            separate_files = not (read_a / f"{name}.img").samefile(read_b / f"{name}.img")
        hashes_match = bool(a["sha256"] and a["sha256"] == b["sha256"])
        passed = bool(
            a["size_matches"] and b["size_matches"] and separate_files and hashes_match
        )
        rows.append({
            "name": name,
            "sensitive_unique": item["sensitive_unique"],
            "read_a": a,
            "read_b": b,
            "separate_files": separate_files,
            "hashes_match": hashes_match,
            "passed": passed,
        })

    passed_count = sum(bool(row["passed"]) for row in rows)
    total = len(rows)
    return {
        "schema_version": 1,
        "decision": "PASS — TWO-READ BACKUP FILE SET VERIFIED" if passed_count == total else "BLOCKED — BACKUP FILE SET INCOMPLETE OR INCONSISTENT",
        "scope": "offline files only; no device I/O and no restore-path proof",
        "requirements": str(requirements.resolve()),
        "read_a": str(read_a.resolve()),
        "read_b": str(read_b.resolve()),
        "required_partition_count": total,
        "passed_partition_count": passed_count,
        "failed_partition_count": total - passed_count,
        "expected_bytes_per_read": spec["required_uncompressed_bytes"],
        "partitions": rows,
        "limitations": [
            "Separate files and matching hashes do not by themselves prove that acquisition occurred in two independent device reads.",
            "userdata, volatile diagnostics, RPMB and the whole-device block node are outside this verifier's required set.",
            "A verified backup is not a restore-path proof and does not authorize flashing.",
        ],
    }


def render_markdown(report: dict[str, object]) -> str:
    lines = [
        "# Live backup file-set verification",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- Required partitions: **{report['required_partition_count']}**.",
        f"- Passed: **{report['passed_partition_count']}**; failed: **{report['failed_partition_count']}**.",
        f"- Expected bytes per read: **{report['expected_bytes_per_read']}**.",
        "- Device access: none.",
        "",
        "| Partition | Size A | Size B | Separate files | SHA-256 match | Result |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in report["partitions"]:
        lines.append(
            f"| `{row['name']}` | {row['read_a']['actual_bytes']} | {row['read_b']['actual_bytes']} | "
            f"{'yes' if row['separate_files'] else 'no'} | {'yes' if row['hashes_match'] else 'no'} | "
            f"{'PASS' if row['passed'] else 'FAIL'} |"
        )
    lines.extend(["", "## Boundary", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requirements", type=Path)
    parser.add_argument("--read-a", required=True, type=Path)
    parser.add_argument("--read-b", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.requirements, args.read_a, args.read_b)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(report["decision"])
    print(f"partitions: {report['passed_partition_count']}/{report['required_partition_count']}")
    return 0 if report["failed_partition_count"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
