#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Copy a MindTheGApps checkout (vendor_gapps, Android-14 branch "upsilon") to AOSP_ROOT/vendor/gapps.
# Proprietary Google binaries: personal/offline use only; never publish the result.
set -euo pipefail
(( $# == 2 )) || { echo "usage: $0 VENDOR_GAPPS_CHECKOUT AOSP_ROOT" >&2; exit 2; }
src=$(realpath "$1"); aosp=$(realpath "$2")
[[ -f $src/arm64/arm64-vendor.mk && -d $aosp ]] || { echo "bad inputs" >&2; exit 1; }
mkdir -p "$aosp/vendor/gapps"
rsync -a --delete --exclude=.git --exclude='toybox-*' --exclude=cicd --exclude=/arm --exclude=/x86_64 --exclude='proprietary-files-arm*' --exclude='proprietary-files-x86*' "$src"/ "$aosp/vendor/gapps"/
echo "staged: $aosp/vendor/gapps ($(git -C "$src" rev-parse --short HEAD))"
