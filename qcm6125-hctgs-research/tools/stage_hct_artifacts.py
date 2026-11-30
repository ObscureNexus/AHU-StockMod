#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Stage selected proprietary HCT artifacts from read-only ext images.

Outputs belong under private/ and must not be committed or redistributed.
The tool invokes debugfs only with its read-only `dump` request.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath


DEFAULT_POLICIES = {"candidate"}


@dataclass(frozen=True)
class Artifact:
    module: str
    source_image: str
    source_path: str
    phase: int
    policy: str
    reason: str


def load_manifest(path: Path) -> list[Artifact]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    artifacts: list[Artifact] = []
    for row in rows:
        source = PurePosixPath(row["source_path"])
        if source.is_absolute() or ".." in source.parts or not source.parts:
            raise ValueError(f"unsafe source path: {row['source_path']!r}")
        module = row["module"]
        if not module or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in module):
            raise ValueError(f"unsafe module name: {module!r}")
        artifacts.append(
            Artifact(
                module=module,
                source_image=row["source_image"],
                source_path=str(source),
                phase=int(row["phase"]),
                policy=row["policy"],
                reason=row["reason"],
            )
        )
    return artifacts


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_plan(
    artifacts: list[Artifact], image_map: dict[str, Path], output: Path, policies: set[str]
) -> list[tuple[Artifact, Path, Path]]:
    plan: list[tuple[Artifact, Path, Path]] = []
    for artifact in artifacts:
        if artifact.policy not in policies:
            continue
        if artifact.source_image not in image_map:
            raise ValueError(f"no image supplied for {artifact.source_image}")
        source_image = image_map[artifact.source_image]
        destination = output / artifact.module / PurePosixPath(artifact.source_path).name
        plan.append((artifact, source_image, destination))
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--system", type=Path)
    parser.add_argument("--system-ext", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--policy", action="append", dest="policies")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    image_map = {
        name: path
        for name, path in {"system": args.system, "system_ext": args.system_ext}.items()
        if path is not None
    }
    try:
        artifacts = load_manifest(args.manifest)
        plan = build_plan(
            artifacts,
            image_map,
            args.output,
            set(args.policies or DEFAULT_POLICIES),
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        for artifact, image, destination in plan:
            print(f"{artifact.module}: {image}:{artifact.source_path} -> {destination}")
        return 0

    inventory = []
    for artifact, image, destination in plan:
        if not image.is_file():
            print(f"error: image not found: {image}", file=sys.stderr)
            return 2
        if any(character in str(destination) for character in ('"', "\n", "\r")):
            print(f"error: unsupported output path: {destination}", file=sys.stderr)
            return 2
        destination.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["debugfs", "-R", f'dump "{artifact.source_path}" "{destination}"', str(image)],
            text=True,
            capture_output=True,
        )
        if result.returncode or not destination.is_file():
            print(result.stderr.strip() or f"failed to extract {artifact.module}", file=sys.stderr)
            return 2
        inventory.append(
            {
                **asdict(artifact),
                "destination": str(destination),
                "size": destination.stat().st_size,
                "sha256": sha256(destination),
            }
        )
    inventory_path = args.output / "inventory.json"
    inventory_path.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"staged {len(inventory)} artifacts; inventory: {inventory_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
