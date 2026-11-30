#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
from __future__ import annotations

import argparse
from pathlib import Path
import re


SENSITIVE_PROPERTY = re.compile(
    r"(?im)^\[(?P<key>[^\]]*(?:serial|imei|meid|iccid|imsi|ssid|bssid|mac|address|token|password|passwd|secret|private[_-]?key)[^\]]*)\]: \[[^\]]*\]$"
)
MAC = re.compile(r"(?i)(?<![0-9a-f])(?:[0-9a-f]{2}:){5}[0-9a-f]{2}(?![0-9a-f])")
EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
IPV4 = re.compile(r"(?<![\d.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])")
ANDROID_ID = re.compile(r"(?i)(?<=android_id[=: ]{1})[0-9a-f]{16}")


def redact(text: str) -> str:
    text = SENSITIVE_PROPERTY.sub(lambda m: f"[{m.group('key')}]: [REDACTED]", text)
    text = MAC.sub("[REDACTED-MAC]", text)
    text = EMAIL.sub("[REDACTED-EMAIL]", text)
    text = IPV4.sub("[REDACTED-IP]", text)
    text = ANDROID_ID.sub("[REDACTED-ANDROID-ID]", text)
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description="Best-effort diagnostic text redaction")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        raise SystemExit("refusing in-place redaction; preserve the source")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(redact(args.input.read_text(encoding="utf-8")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
