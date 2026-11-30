#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Compile only the staged HCT compatibility modules in the pinned AP2A tree.
set -euo pipefail

if (( $# < 2 || $# > 3 )); then
  echo "usage: $0 AOSP_ROOT OUT_DIR [JOBS]" >&2
  exit 2
fi

aosp_root=$(realpath "$1")
out_dir=$(realpath -m "$2")
jobs=${3:-8}
if [[ ! $jobs =~ ^[1-9][0-9]*$ ]]; then
  echo "JOBS must be a positive integer" >&2
  exit 2
fi

required=(
  "build/soong/soong_ui.bash"
  "prebuilts/clang/host/linux-x86/clang-r510928/bin/clang"
  "device/librehu/hct-compat/.librehu-generated"
  "device/librehu/hct-compat/Android.bp"
  "device/librehu/hct-compat/proprietary/phase2/Android.bp"
)
for relative in "${required[@]}"; do
  if [[ ! -e "$aosp_root/$relative" ]]; then
    echo "missing required input: $aosp_root/$relative" >&2
    exit 1
  fi
done

mkdir -p "$out_dir"
export OUT_DIR="$out_dir"
export TARGET_PRODUCT=aosp_arm64
export TARGET_RELEASE=ap2a
export TARGET_BUILD_VARIANT=eng
export TARGET_BUILD_TYPE=release
export REPO_TRACE=0

modules=(
  hct-car-framework-compat
  hct-car-compat-core
  hct-car-readonly-replay
  HctCarCompatService
  HCTControlInfo
  HCTControlSettings
  HCTWheelStudy
)

cd "$aosp_root"
# AOSP's envsetup and m functions intentionally probe unset variables.
set +u
# shellcheck disable=SC1091
source build/envsetup.sh >/dev/null
m -j"$jobs" "${modules[@]}"
set -u

echo "built HCT modules: ${modules[*]}"
