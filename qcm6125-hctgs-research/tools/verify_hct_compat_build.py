#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Verify the image-free Android-14 Soong build of the HCT compatibility modules."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path


MODULES = (
    "hct-car-framework-compat",
    "hct-car-compat-core",
    "hct-car-readonly-replay",
    "HctCarCompatService",
    "HCTControlInfo",
    "HCTControlSettings",
    "HCTWheelStudy",
)
STOCK_MODULES = ("HCTControlInfo", "HCTControlSettings", "HCTWheelStudy")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def artifact(path: Path, kind: str) -> dict[str, object]:
    if not path.is_file():
        raise FileNotFoundError(path)
    return {
        "kind": kind,
        "path": str(path),
        "size": path.stat().st_size,
        "sha256": sha256(path),
    }


def zip_payload(path: Path, member: str) -> bytes:
    try:
        with zipfile.ZipFile(path) as archive:
            return archive.read(member)
    except (zipfile.BadZipFile, KeyError) as error:
        raise ValueError(f"invalid build artifact {path}: missing {member}") from error


def require_tokens(payload: bytes, tokens: tuple[bytes, ...], label: str) -> None:
    missing = [token.decode("ascii") for token in tokens if token not in payload]
    if missing:
        raise ValueError(f"{label} is missing compiled symbols: {', '.join(missing)}")


def load_build_configuration(out_dir: Path) -> dict[str, object]:
    soong_dir = out_dir / "soong"
    preferred = soong_dir / "soong.aosp_arm64.variables"
    if preferred.is_file():
        path = preferred
    else:
        candidates = sorted(soong_dir.glob("soong.*.variables"))
        if len(candidates) != 1:
            raise ValueError(f"expected exactly one Soong variables file, found: {candidates}")
        path = candidates[0]
    variables = json.loads(path.read_text(encoding="utf-8"))
    configuration = {
        "build_id": variables.get("BuildId"),
        "platform_version": variables.get("Platform_version_name"),
        "platform_sdk": variables.get("Platform_sdk_version"),
        "platform_codename": variables.get("Platform_sdk_codename"),
        "platform_final": variables.get("Platform_sdk_final"),
        "security_patch": variables.get("Platform_security_patch"),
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
    return configuration


def verify(
    out_dir: Path,
    staged_module: Path,
    candidate_stage: Path,
    product_name: str = "generic_arm64",
) -> dict[str, object]:
    out_root = out_dir.resolve()
    staged_root = staged_module.resolve()
    candidate_root = candidate_stage.resolve()
    configuration = load_build_configuration(out_root)
    product = out_root / "target" / "product" / product_name

    paths = {
        "hct-car-framework-compat": product / "system/system_ext/framework/hct-car-framework-compat.jar",
        "hct-car-compat-core": out_root / (
            "soong/.intermediates/device/librehu/hct-compat/hct-car-compat-core/"
            "android_common/javac/hct-car-compat-core.jar"
        ),
        "hct-car-readonly-replay": product / "system/system_ext/etc/hct/read-only-replay.tsv",
        "HctCarCompatService": product / (
            "system/system_ext/priv-app/HctCarCompatService/HctCarCompatService.apk"
        ),
    }
    artifacts = {
        name: artifact(path, "intermediate static library" if name == "hct-car-compat-core" else "installed")
        for name, path in paths.items()
    }

    framework_dex = zip_payload(paths["hct-car-framework-compat"], "classes.dex")
    require_tokens(
        framework_dex,
        (
            b"Landroid/microntek/ICarService;",
            b"Landroid/microntek/CarManager;",
            b"Landroid/microntek/HCTApi;",
            b"Landroid/microntek/mfi/MfiManager;",
        ),
        "compatibility framework",
    )
    with zipfile.ZipFile(paths["hct-car-compat-core"]) as archive:
        core_names = set(archive.namelist())
    required_core = {
        "org/librehu/hctcompat/core/ParameterPolicy.class",
        "org/librehu/hctcompat/core/ReplayTable.class",
        "org/librehu/hctcompat/core/StateStore.class",
    }
    if not required_core.issubset(core_names):
        raise ValueError("compatibility core is missing expected compiled classes")

    service_dex = zip_payload(paths["HctCarCompatService"], "classes.dex")
    require_tokens(
        service_dex,
        (
            b"Lorg/librehu/hctcompat/core/ParameterPolicy;",
            b"Lorg/librehu/hctcompat/core/ReplayTable;",
        ),
        "compatibility service",
    )
    zip_payload(paths["HctCarCompatService"], "AndroidManifest.xml")
    zip_payload(paths["HctCarCompatService"], "META-INF/CERT.RSA")

    replay_source = staged_root / "service/etc/read-only-replay.tsv"
    if paths["hct-car-readonly-replay"].read_bytes() != replay_source.read_bytes():
        raise ValueError("installed replay table differs from staged source")

    inventory_path = candidate_root / "inventory.json"
    inventory = {row["module"]: row for row in json.loads(inventory_path.read_text(encoding="utf-8"))}
    stock_imports: dict[str, object] = {}
    for name in STOCK_MODULES:
        row = inventory.get(name)
        if not row or row.get("policy") != "candidate":
            raise ValueError(f"missing candidate inventory record for {name}")
        source = candidate_root / name / f"{name}.apk"
        installed = product / f"system/system_ext/app/{name}/{name}.apk"
        source_hash = sha256(source)
        installed_hash = sha256(installed)
        expected_hash = row.get("sha256")
        if source.stat().st_size != row.get("size") or source_hash != expected_hash:
            raise ValueError(f"private candidate inventory mismatch for {name}")
        if installed_hash != source_hash or installed.read_bytes() != source.read_bytes():
            raise ValueError(f"Soong output changed the presigned stock APK {name}")
        stock_imports[name] = {
            "source_path": str(source),
            "installed_path": str(installed),
            "size": installed.stat().st_size,
            "sha256": installed_hash,
            "byte_identical": True,
            "signature_policy": "presigned; original bytes retained",
        }
        artifacts[name] = artifact(installed, "installed presigned stock APK")

    checks = {
        "android_14_ap2a_configuration": True,
        "seven_requested_modules_have_outputs": len(artifacts) == len(MODULES),
        "aidl_framework_symbols_compiled": True,
        "static_core_classes_compiled": True,
        "static_core_embedded_in_service": True,
        "service_manifest_and_certificate_present": True,
        "replay_table_matches_staged_source": True,
        "three_stock_apks_byte_identical": len(stock_imports) == len(STOCK_MODULES),
        "no_system_image_required_for_validation": True,
    }
    if not all(checks.values()):
        raise ValueError(f"HCT module verification failed: {checks}")

    return {
        "schema_version": 1,
        "decision": "PASS",
        "scope": "image-free Android-14/AP2A Soong build; no device write or flash artifact",
        "out_dir": str(out_root),
        "staged_module": str(staged_root),
        "configuration": configuration,
        "modules": list(MODULES),
        "artifacts": artifacts,
        "stock_imports": stock_imports,
        "checks": checks,
    }


def render_markdown(report: dict[str, object]) -> str:
    config = report["configuration"]
    lines = [
        "# HCT compatibility Soong build",
        "",
        f"- Decision: **{report['decision']}**.",
        f"- Build: **{config['build_id']}**, Android **{config['platform_version']}** / SDK **{config['platform_sdk']}**.",
        "- Scope: seven explicitly selected modules; no system image, OTA package or device write.",
        "- Safety: the service backend remains hardware-disabled; the replay table is read-only test input.",
        "- Stock integrity: all three presigned APK imports are byte-identical to the hash-bound private inputs.",
        "",
        "| Module | Output kind | Size | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for name in report["modules"]:
        row = report["artifacts"][name]
        lines.append(f"| `{name}` | {row['kind']} | {row['size']} | `{row['sha256']}` |")
    lines.extend([
        "",
        "The static `hct-car-compat-core` JAR is an intermediate by design and is embedded in `HctCarCompatService`; the other six artifacts are installed into the generic ARM64 staging tree. This validates Soong compilation and packaging only. It does not prove an exact-device product, VINTF/SELinux image closure, bootability or hardware behavior.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--staged-module", required=True, type=Path)
    parser.add_argument("--candidate-stage", required=True, type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.out_dir, args.staged_module, args.candidate_stage)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(f"HCT Soong modules: {report['decision']} ({len(report['modules'])}/{len(MODULES)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
