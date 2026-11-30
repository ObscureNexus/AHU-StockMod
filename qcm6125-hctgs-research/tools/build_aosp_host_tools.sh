#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Build only the pinned AOSP host-side validation tools; no images are created.
set -euo pipefail

usage() {
  echo "usage: $0 AOSP_ROOT OUT_DIR [JOBS]" >&2
}

if (( $# < 2 || $# > 3 )); then
  usage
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
  ".repo/manifests/default.xml"
  "build/soong/soong_ui.bash"
  "prebuilts/clang/host/linux-x86/clang-r510928/bin/clang"
  "prebuilts/jdk/jdk17/linux-x86/bin/java"
  "system/libvintf/Android.bp"
  "external/selinux/secilc/Android.bp"
  "external/avb/Android.bp"
)
for relative in "${required[@]}"; do
  if [[ ! -e "$aosp_root/$relative" ]]; then
    echo "missing required AOSP input: $aosp_root/$relative" >&2
    exit 1
  fi
done

case "$out_dir/" in
  "$aosp_root/"*)
    echo "OUT_DIR must be outside the source checkout" >&2
    exit 2
    ;;
esac

mkdir -p "$out_dir"
export OUT_DIR="$out_dir"
export TARGET_PRODUCT=aosp_arm64
export TARGET_RELEASE=ap2a
export TARGET_BUILD_VARIANT=eng
export TARGET_BUILD_TYPE=release
export REPO_TRACE=0

cd "$aosp_root"
# shellcheck disable=SC1091
set +u
source build/envsetup.sh >/dev/null
m -j"$jobs" checkvintf assemble_vintf secilc avbtool
set -u

host_bin="$OUT_DIR/host/linux-x86/bin"
for tool in checkvintf assemble_vintf secilc avbtool; do
  if [[ ! -e "$host_bin/$tool" ]]; then
    echo "build completed but expected host output is missing: $host_bin/$tool" >&2
    exit 1
  fi
  echo "built: $host_bin/$tool"
done
