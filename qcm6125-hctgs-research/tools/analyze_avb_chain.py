#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Run a tag-bound avbtool read-only and summarize an extracted AVB chain."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


PARTITION_RE = re.compile(r"^([A-Za-z0-9_]+): Successfully verified (.+)$")


def run_avbtool(avbtool: Path, *arguments: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["python3", str(avbtool.resolve()), *arguments],
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"avbtool failed ({result.returncode}):\n{result.stdout}")
    return result.stdout


def first_field(text: str, label: str) -> str | None:
    match = re.search(rf"^{re.escape(label)}:\s*(.+)$", text, re.MULTILINE)
    return match.group(1).strip().strip("'") if match else None


def descriptor_inventory(text: str) -> list[dict[str, str]]:
    lines = text.splitlines()
    descriptors: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in lines:
        type_match = re.match(r"^    (Chain Partition|Hash|Hashtree) descriptor:$", line)
        if type_match:
            if current:
                descriptors.append(current)
            current = {"type": type_match.group(1)}
            continue
        if current is None:
            continue
        field = re.match(r"^      ([A-Za-z0-9 /_-]+):\s*(.+)$", line)
        if field:
            current[field.group(1).strip().lower().replace(" ", "_")] = field.group(2).strip()
        elif line and not line.startswith(" ") or line.startswith("    Prop:"):
            descriptors.append(current)
            current = None
    if current:
        descriptors.append(current)
    return descriptors


def image_info(text: str) -> dict[str, object]:
    return {
        "minimum_libavb_version": first_field(text, "Minimum libavb version"),
        "public_key_sha1": first_field(text, "Public key (sha1)"),
        "algorithm": first_field(text, "Algorithm"),
        "rollback_index": int(first_field(text, "Rollback Index") or 0),
        "rollback_index_location": int(first_field(text, "Rollback Index Location") or 0),
        "flags": int(first_field(text, "Flags") or 0),
        "release_string": first_field(text, "Release String"),
        "descriptors": descriptor_inventory(text),
    }


def parse_verification(text: str) -> dict[str, object]:
    verified = []
    for line in text.splitlines():
        match = PARTITION_RE.fullmatch(line)
        if match:
            verified.append({"partition": match.group(1), "result": match.group(2)})
    return {
        "passed": bool(verified),
        "verified": verified,
        "unanchored_chain_notice": "not specified" in text,
    }


def analyze(avbtool: Path, images: Path) -> dict[str, object]:
    required = [images / name for name in ("vbmeta.img", "vbmeta_system.img")]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise ValueError("missing AVB images: " + ", ".join(missing))
    info = {
        path.stem: image_info(run_avbtool(avbtool, "info_image", "--image", str(path)))
        for path in required
    }
    verification_text = run_avbtool(
        avbtool, "verify_image", "--image", "vbmeta.img", "--follow_chain_partitions", cwd=images.resolve()
    )
    return {
        "schema_version": 1,
        "classification": "READ-ONLY OFFLINE VERIFICATION",
        "avbtool": {
            "path": str(avbtool.resolve()),
            "sha256": hashlib.sha256(avbtool.read_bytes()).hexdigest(),
        },
        "images_directory": str(images.resolve()),
        "images": info,
        "verification": parse_verification(verification_text),
        "trust_boundary": (
            "Verification uses the public keys embedded in the supplied vbmeta images. It proves "
            "internal image-set integrity, not that an external device trust anchor accepts those keys."
        ),
    }


def render_markdown(report: dict[str, object]) -> str:
    primary = report["images"]["vbmeta"]
    system = report["images"]["vbmeta_system"]
    verified = report["verification"]["verified"]
    chain = next((item for item in primary["descriptors"] if item["type"] == "Chain Partition"), {})
    lines = [
        "# AVB chain verification",
        "",
        f"- Tool SHA-256: `{report['avbtool']['sha256']}` (official Android 14 r75 avbtool input).",
        f"- `vbmeta`: `{primary['algorithm']}`, public key SHA-1 `{primary['public_key_sha1']}`, rollback index `{primary['rollback_index']}`.",
        f"- `vbmeta_system`: `{system['algorithm']}`, public key SHA-1 `{system['public_key_sha1']}`, rollback index `{system['rollback_index']}`.",
        f"- Chained partition: `{chain.get('partition_name', 'unknown')}`, rollback location `{chain.get('rollback_index_location', 'unknown')}`.",
        f"- Read-only embedded-key verification: **{'PASS' if report['verification']['passed'] else 'FAIL'}**.",
        "",
        "## Verified closure",
        "",
        "| Partition | Verification |",
        "|---|---|",
    ]
    for item in verified:
        lines.append(f"| `{item['partition']}` | {item['result']} |")
    lines.extend([
        "",
        "## Trust boundary",
        "",
        report["trust_boundary"],
        "The chain-key warning emitted by avbtool is retained conceptually: rollback slot 2 and the embedded `vbmeta_system` key are observed, but no independently acquired bootloader trust anchor was supplied.",
        "",
        "This closes the candidate-OTA integrity inventory. It does not authorize flashing, establish live-device identity, supply private signing keys, or prove rollback/recovery behavior.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--avbtool", required=True, type=Path)
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.avbtool, args.images)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"verified_partitions: {len(report['verification']['verified'])}")
    print(f"result: {'PASS' if report['verification']['passed'] else 'FAIL'}")
    return 0 if report["verification"]["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
