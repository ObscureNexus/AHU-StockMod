#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Build system/system_ext/product images of the LF2 layout candidate.
# Aborts the build if free space on the OUT_DIR filesystem drops below MIN_FREE_GIB.
set -euo pipefail
if (( $# < 2 || $# > 4 )); then echo "usage: $0 AOSP_ROOT OUT_DIR [JOBS] [MIN_FREE_GIB]" >&2; exit 2; fi
aosp_root=$(realpath "$1"); out_dir=$(realpath -m "$2"); jobs=${3:-8}; min_free=${4:-6}
script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[[ -e $aosp_root/device/librehu/qcm6125_hctgs_layout/.librehu-generated ]] || { echo "layout product not staged" >&2; exit 1; }
mkdir -p "$out_dir"
# Btrfs: transparent compression for the (large, compressible) build tree
btrfs property set "$out_dir" compression zstd 2>/dev/null || chattr +c "$out_dir" 2>/dev/null || true
export OUT_DIR="$out_dir" REPO_TRACE=0 PATH="$script_dir/host-bin:$PATH"
cd "$aosp_root"
set +u; source build/envsetup.sh >/dev/null; lunch qcm6125_hctgs_layout-ap2a-userdebug >/dev/null
(
  while sleep 20; do
    free=$(df -BG --output=avail "$out_dir" | tail -1 | tr -dc 0-9)
    if (( free < min_free )); then echo "DISK GUARD: ${free} GiB free < ${min_free}; stopping build" >&2; pkill -INT -f soong_ui || true; exit 0; fi
  done
) & guard=$!
trap 'kill $guard 2>/dev/null || true' EXIT
m -j"$jobs" systemimage systemextimage productimage
set -u
p="$out_dir/target/product/qcm6125_hctgs_layout"
for i in system system_ext product; do [[ -s $p/$i.img ]] || { echo "missing $i.img" >&2; exit 1; }; done
ls -l "$p"/*.img
