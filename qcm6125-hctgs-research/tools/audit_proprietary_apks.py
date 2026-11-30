#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

try:
    from .diagnostics import read_source
except ImportError:  # direct script execution
    from diagnostics import read_source


@dataclass(frozen=True)
class App:
    package: str
    version: str
    partition: str
    uid: str
    target_sdk: str
    apk_path: str
    line: int


def parse_apps(text: str) -> list[App]:
    apps: list[App] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        parts = [part.strip() for part in line.split("|")]
        if (len(parts) < 6 or "." not in parts[0] or not parts[5].endswith(".apk") or
                not parts[3].startswith("uid=") or not parts[4].startswith("target=")):
            continue
        package = parts[0]
        if not (package.startswith("android.microntek") or package.startswith("com.microntek") or
                package.startswith("com.hct")):
            continue
        apps.append(App(package, parts[1], parts[2], parts[3].removeprefix("uid="),
                        parts[4].removeprefix("target="), parts[5], line_no))
    return apps


def main() -> int:
    parser = argparse.ArgumentParser(description="Inventory HCT/Microntek APK metadata without copying APKs")
    parser.add_argument("input", type=Path)
    parser.add_argument("--section", default=None)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    text, source = read_source(args.input, args.section)
    apps = parse_apps(text)
    if not apps:
        raise SystemExit("no HCT/Microntek package rows found")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("package", "version", "partition", "uid", "target_sdk", "apk_path", "evidence"))
        for app in apps:
            writer.writerow((app.package, app.version, app.partition, app.uid, app.target_sdk,
                             app.apk_path, f"{source}:{app.line}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
