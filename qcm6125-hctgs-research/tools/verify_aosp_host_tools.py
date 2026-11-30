#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Hash and smoke-test the pinned AOSP host validation tools."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


TOOL_CHECKS = {
    "checkvintf": (["--help"], "check VINTF metadata", 64),
    "assemble_vintf": (["-h"], "Fill in build-time flags", 1),
    "secilc": (["--help"], "Usage:", 1),
    "avbtool": (["version"], "avbtool 1.3.0", 0),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(out_dir: Path) -> dict[str, object]:
    root = out_dir.resolve()
    variables_path = root / "soong" / "soong.aosp_arm64.variables"
    variables = json.loads(variables_path.read_text(encoding="utf-8"))
    configuration = {
        "build_id": variables.get("BuildId"),
        "platform_version": variables.get("Platform_version_name"),
        "platform_sdk": variables.get("Platform_sdk_version"),
        "platform_codename": variables.get("Platform_sdk_codename"),
        "platform_final": variables.get("Platform_sdk_final"),
        "security_patch": variables.get("Platform_security_patch"),
        "sepolicy_version": variables.get("PlatformSepolicyVersion"),
    }
    expected = {
        "build_id": "AP2A.240805.005.S4",
        "platform_version": "14",
        "platform_sdk": 34,
        "platform_codename": "REL",
        "platform_final": True,
    }
    if any(configuration[key] != value for key, value in expected.items()):
        raise ValueError(f"unexpected AOSP build configuration: {configuration}")

    host_bin = root / "host" / "linux-x86" / "bin"
    tools: dict[str, object] = {}
    for name, (arguments, expected_text, expected_returncode) in TOOL_CHECKS.items():
        path = host_bin / name
        if not path.is_file():
            raise FileNotFoundError(path)
        result = subprocess.run(
            [str(path), *arguments],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = result.stdout + result.stderr
        if result.returncode != expected_returncode or expected_text not in output:
            raise ValueError(f"smoke test failed for {name}: rc={result.returncode}")
        tools[name] = {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": sha256(path),
            "smoke_command": [name, *arguments],
            "smoke_returncode": result.returncode,
            "smoke_first_line": output.splitlines()[0],
        }

    return {
        "schema_version": 1,
        "decision": "PASS",
        "scope": "AOSP r75 Android-14/AP2A host validation tools; no image build or device write",
        "out_dir": str(root),
        "configuration": configuration,
        "tools": tools,
    }


def render_markdown(report: dict[str, object]) -> str:
    config = report["configuration"]
    lines = [
        "# AOSP Android 14 host-tool validation",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- Build: **{config['build_id']}**, Android **{config['platform_version']}** / SDK **{config['platform_sdk']}**, codename **{config['platform_codename']}**.",
        f"- Security patch: **{config['security_patch']}**; platform SELinux version: **{config['sepolicy_version']}**.",
        "- Scope: host tools only; no Android image was built and no device was written.",
        "",
        "| Tool | Size | SHA-256 | Smoke test |",
        "|---|---:|---|---|",
    ]
    for name, row in report["tools"].items():
        lines.append(f"| `{name}` | {row['size']} | `{row['sha256']}` | `{row['smoke_first_line']}` |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.out_dir)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"host tools: {report['decision']} ({len(report['tools'])}/{len(TOOL_CHECKS)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
