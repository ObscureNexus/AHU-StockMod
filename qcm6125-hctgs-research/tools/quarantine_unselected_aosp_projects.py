#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Reversibly move materialized, unselected AOSP worktrees out of Soong's scan path."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def quarantine(aosp: Path, analysis_path: Path, destination: Path) -> dict[str, object]:
    root = aosp.resolve()
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(f"destination already exists: {destination}")
    if destination.is_relative_to(root):
        raise ValueError("quarantine destination must be outside the AOSP source tree")

    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    rows = analysis.get("unselected_materialized_projects", [])
    moves: list[tuple[str, Path, Path]] = []
    for raw in rows:
        relative = Path(raw)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"unsafe project path: {raw}")
        source = (root / relative).resolve()
        target = destination / relative
        if not source.is_relative_to(root) or not source.is_dir():
            raise ValueError(f"project worktree is absent or escapes AOSP root: {raw}")
        if target.exists():
            raise FileExistsError(f"quarantine target already exists: {target}")
        moves.append((relative.as_posix(), source, target))

    moved: list[tuple[Path, Path]] = []
    destination.mkdir(parents=True)
    try:
        for _, source, target in moves:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, target)
            moved.append((source, target))
    except Exception:
        for source, target in reversed(moved):
            source.parent.mkdir(parents=True, exist_ok=True)
            os.rename(target, source)
        raise

    inventory: dict[str, object] = {
        "schema_version": 1,
        "aosp_root": str(root),
        "destination": str(destination),
        "moved_count": len(moves),
        "projects": [relative for relative, _, _ in moves],
        "scope": "worktrees only; repo project/object stores were not moved or deleted",
    }
    (destination / "quarantine-inventory.json").write_text(
        json.dumps(inventory, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return inventory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aosp", required=True, type=Path)
    parser.add_argument("--analysis", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    result = quarantine(args.aosp, args.analysis, args.destination)
    print(f"quarantined worktrees: {result['moved_count']}")
    print(f"inventory: {Path(result['destination']) / 'quarantine-inventory.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
