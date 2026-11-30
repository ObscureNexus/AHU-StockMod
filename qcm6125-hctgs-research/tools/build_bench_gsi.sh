#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Build only the guarded system image for the QCM6125/HCTGS bench candidate.
set -euo pipefail

if (( $# < 2 || $# > 3 )); then
  echo "usage: $0 AOSP_ROOT OUT_DIR [JOBS]" >&2
  exit 2
fi

aosp_root=$(realpath "$1")
out_dir_abs=$(realpath -m "$2")
out_dir=$out_dir_abs
jobs=${3:-8}
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [[ ! $jobs =~ ^[1-9][0-9]*$ ]]; then
  echo "JOBS must be a positive integer" >&2
  exit 2
fi

required=(
  "build/soong/soong_ui.bash"
  "build/soong/dexpreopt/dexpreopt_gen/dexpreopt_gen.go"
  "device/librehu/hct-compat/.librehu-generated"
  "device/librehu/qcm6125_hctgs_gsi/.librehu-generated"
)
for relative in "${required[@]}"; do
  [[ -e "$aosp_root/$relative" ]] || { echo "missing required input: $aosp_root/$relative" >&2; exit 1; }
done
if ! grep -q 'productPackagesPathForRule' \
  "$aosp_root/build/soong/dexpreopt/dexpreopt_gen/dexpreopt_gen.go"; then
  echo "missing required absolute-OUT_DIR dexpreopt host patch" >&2
  exit 1
fi

mkdir -p "$out_dir_abs"
export OUT_DIR="$out_dir"
export REPO_TRACE=0
export PATH="$script_dir/host-bin:$PATH"
cd "$aosp_root"

set +u
# shellcheck disable=SC1091
source build/envsetup.sh >/dev/null
lunch qcm6125_hctgs_gsi-ap2a-userdebug >/dev/null

if [[ $(get_build_var PRODUCT_BUILD_SYSTEM_IMAGE) != true ]]; then
  echo "refusing build: PRODUCT_BUILD_SYSTEM_IMAGE is not true" >&2
  exit 1
fi
for variable in \
  PRODUCT_BUILD_BOOT_IMAGE PRODUCT_BUILD_RECOVERY_IMAGE PRODUCT_BUILD_VENDOR_IMAGE \
  PRODUCT_BUILD_VBMETA_IMAGE PRODUCT_BUILD_SUPER_PARTITION PRODUCT_BUILD_SUPER_EMPTY_IMAGE \
  PRODUCT_BUILD_GENERIC_OTA_PACKAGE; do
  value=$(get_build_var "$variable")
  if [[ $value != false ]]; then
    echo "refusing build: $variable is '$value', expected false" >&2
    exit 1
  fi
done

m -j"$jobs" systemimage
set -u

product_out="$out_dir_abs/target/product/qcm6125_hctgs_gsi"
system_image="$product_out/system.img"
[[ -s $system_image ]] || { echo "missing system image: $system_image" >&2; exit 1; }

mapfile -t forbidden_outputs < <(
  find "$product_out" -maxdepth 1 -type f \( \
    -name 'boot*.img' -o -name 'recovery*.img' -o -name 'dtbo*.img' -o \
    -name 'vendor*.img' -o -name 'odm*.img' -o -name 'super*.img' -o \
    -name 'vbmeta*.img' -o -name 'ota*.zip' -o -name '*target_files*.zip' \
  \) -print
)
if (( ${#forbidden_outputs[@]} )); then
  printf 'refusing result: forbidden candidate output: %s\n' "${forbidden_outputs[@]}" >&2
  exit 1
fi

echo "candidate: $system_image"
echo "allowed image outputs: system.img only"
echo "status: OFFLINE BENCH CANDIDATE — NOT CLEARED FOR INSTALLATION"
