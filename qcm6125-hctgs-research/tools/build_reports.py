#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild all sanitized Phase-A reports")
    parser.add_argument("consolidated_report", type=Path)
    parser.add_argument("--zip", type=Path, help="optional original LibreHU ZIP for byte comparison")
    parser.add_argument("--output-dir", type=Path, default=Path("generated"))
    args = parser.parse_args()
    tools = Path(__file__).resolve().parent
    report = args.consolidated_report.resolve()
    archive = args.zip.resolve() if args.zip else None
    analysis_source = archive or report
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    commands = [
        ["verify_consolidated.py", str(report), "--output", str(output / "consolidated-verification.json")],
        ["parse_properties.py", str(analysis_source), "--section", "android/getprop.txt", "--output",
         str(output / "hardware-profile.json")],
        ["parse_partitions.py", str(analysis_source), "--section", "android/partitions.txt", "--csv",
         str(output / "partitions.csv"), "--summary", str(output / "partition-summary.json")],
        ["audit_proprietary_apks.py", str(analysis_source), "--section", "android/packages.txt", "--output",
         str(output / "hct-apps.csv")],
    ]
    for command in commands:
        subprocess.run([sys.executable, str(tools / command[0]), *command[1:]], check=True)

    if args.zip:
        subprocess.run([
            sys.executable, str(tools / "inspect_librehu_zip.py"), str(archive),
            "--output", str(output / "zip-inventory.json"),
        ], check=True)
        subprocess.run([
            sys.executable, str(tools / "compare_diagnostic_sources.py"), str(report), str(archive),
            "--output", str(output / "source-comparison.json"),
        ], check=True)

    preflight = subprocess.run([
        sys.executable, str(tools / "validate_preflight.py"),
        str(tools.parent / "config" / "preflight.json"), "--output", str(output / "preflight-report.json"),
    ], check=False)
    if preflight.returncode not in {0, 3}:
        return preflight.returncode
    print(f"sanitized reports rebuilt in {output}; preflight remains exit {preflight.returncode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
