#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Compile only NONFLASHABLE product integration checks; never build images.
set -euo pipefail

if (( $# < 2 || $# > 3 )); then
  echo "usage: $0 AOSP_ROOT OUT_DIR [JOBS]" >&2
  exit 2
fi

aosp_root=$(realpath "$1")
out_dir=$(realpath -m "$2")
jobs=${3:-8}
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [[ ! $jobs =~ ^[1-9][0-9]*$ ]]; then
  echo "JOBS must be a positive integer" >&2
  exit 2
fi

required=(
  "build/soong/soong_ui.bash"
  "device/librehu/hct-compat/.librehu-generated"
  "device/librehu/qcm6125_hctgs_analysis/.librehu-generated"
  "device/librehu/qcm6125_hctgs_analysis/AndroidProducts.mk"
)
for relative in "${required[@]}"; do
  if [[ ! -e "$aosp_root/$relative" ]]; then
    echo "missing required input: $aosp_root/$relative" >&2
    exit 1
  fi
done

mkdir -p "$out_dir"
export OUT_DIR="$out_dir"
export REPO_TRACE=0
# AOSP's guice genrule expects Info-ZIP. The local wrapper implements only its
# archive-copy/delete invocation via the already installed 7z host command.
export PATH="$script_dir/host-bin:$PATH"
cd "$aosp_root"

# AOSP's envsetup and m functions intentionally probe unset variables.
set +u
# shellcheck disable=SC1091
source build/envsetup.sh >/dev/null
lunch qcm6125_hctgs_analysis-ap2a-eng >/dev/null

image_flags=(
  PRODUCT_BUILD_SYSTEM_IMAGE
  PRODUCT_BUILD_SYSTEM_EXT_IMAGE
  PRODUCT_BUILD_PRODUCT_IMAGE
  PRODUCT_BUILD_VENDOR_IMAGE
  PRODUCT_BUILD_BOOT_IMAGE
  PRODUCT_BUILD_RECOVERY_IMAGE
  PRODUCT_BUILD_VBMETA_IMAGE
  PRODUCT_BUILD_SUPER_EMPTY_IMAGE
)
for variable in "${image_flags[@]}"; do
  value=$(get_build_var "$variable")
  if [[ $value != false ]]; then
    echo "refusing build: $variable is '$value', expected false" >&2
    exit 1
  fi
done

modules=(
  hct-car-framework-compat
  hct-car-compat-core
  hct-car-readonly-replay
  HctCarCompatService
  HCTControlInfo
  HCTControlSettings
  HCTWheelStudy
  selinux_policy_system_ext
  framework_compatibility_matrix.xml
  system_manifest.xml
  system_ext_manifest.xml
  hwservicemanager
  android.hidl.allocator@1.0-service
)
m -j"$jobs" "${modules[@]}"
set -u

product_out="$out_dir/target/product/qcm6125_hctgs_analysis"
if [[ -d $product_out ]]; then
  mapfile -t forbidden_outputs < <(
    find "$product_out" -type f \( \
      -name '*.img' -o -name 'ota*.zip' -o -name '*target_files*.zip' -o \
      -name 'super_empty*' -o -name 'vbmeta*.bin' \
    \) -print
  )
else
  forbidden_outputs=()
fi
if (( ${#forbidden_outputs[@]} )); then
  printf 'refusing result: forbidden image/package output: %s\n' "${forbidden_outputs[@]}" >&2
  exit 1
fi

echo "analysis product: qcm6125_hctgs_analysis-ap2a-eng"
echo "built checks: ${modules[*]}"
echo "forbidden image/package outputs: 0"
echo "status: NONFLASHABLE integration build only"
