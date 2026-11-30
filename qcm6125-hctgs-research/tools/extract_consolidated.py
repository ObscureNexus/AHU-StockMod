#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
from pathlib import Path

try:
    from .diagnostics import parse_consolidated
except ImportError:  # direct script execution
    from diagnostics import parse_consolidated


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract exact sections from a consolidated LibreHU report")
    parser.add_argument("report", type=Path)
    parser.add_argument("output_dir", type=Path, help="private destination (keep out of version control)")
    args = parser.parse_args()

    sections = parse_consolidated(args.report)
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for section in sections.values():
        target = root.joinpath(*Path(section.name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(section.content, encoding="utf-8", newline="")
    print(f"extracted {len(sections)} sections to private directory {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
