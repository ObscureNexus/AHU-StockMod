#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Patch the stock LF2 boot.img with Magisk (offline, host magiskboot) and re-sign vbmeta with the stock AVB test key.
# usage: magisk_patch_and_resign.sh MAGISK_APK STOCK_IMAGES_DIR AOSP_ROOT HOST_TOOLS_BIN WORKDIR
set -euo pipefail
(( $# == 5 )) || { echo "usage: $0 MAGISK_APK STOCK_IMAGES_DIR AOSP_ROOT HOST_TOOLS_BIN WORKDIR" >&2; exit 2; }
apk=$(realpath "$1"); stock=$(realpath "$2"); aosp=$(realpath "$3"); bin=$(realpath "$4"); work=$(realpath -m "$5")
avb="$bin/avbtool"; keys="$aosp/external/avb/test/data"
mkdir -p "$work"; cd "$work"; rm -rf mg pk && mkdir mg
unzip -oq "$apk" 'lib/x86_64/libmagiskboot.so' 'lib/arm64-v8a/*' -d mg
cp mg/lib/x86_64/libmagiskboot.so magiskboot
cp mg/lib/arm64-v8a/libmagiskinit.so magiskinit; cp mg/lib/arm64-v8a/libmagisk.so magisk; cp mg/lib/arm64-v8a/libinit-ld.so init-ld
chmod 755 magiskboot magiskinit magisk init-ld
# 1. strip stock AVB footer, unpack
cp "$stock/boot.img" boot.img; "$avb" erase_footer --image boot.img
sha=$(./magiskboot sha1 boot.img)
./magiskboot unpack boot.img >/dev/null
./magiskboot cpio ramdisk.cpio test && { echo "stock ramdisk expected"; } || { rc=$?; [[ $rc == 0 ]] || { echo "ramdisk status $rc (not stock)" >&2; exit 1; }; }
cp ramdisk.cpio ramdisk.cpio.orig
./magiskboot compress=xz magisk magisk.xz; ./magiskboot compress=xz init-ld init-ld.xz
printf 'KEEPVERITY=true\nKEEPFORCEENCRYPT=true\nRECOVERYMODE=false\nVENDORBOOT=false\nSHA1=%s\n' "$sha" > config
./magiskboot cpio ramdisk.cpio "add 0750 init magiskinit" "mkdir 0750 overlay.d" "mkdir 0750 overlay.d/sbin" \
  "add 0644 overlay.d/sbin/magisk.xz magisk.xz" "add 0644 overlay.d/sbin/init-ld.xz init-ld.xz" "patch" \
  "backup ramdisk.cpio.orig" "mkdir 000 .backup" "add 000 .backup/.magisk config"
for dt in dtb kernel_dtb extra; do [[ -f $dt ]] && { ./magiskboot dtb $dt test && { ./magiskboot dtb $dt patch && echo "dtb patched: $dt" || echo "dtb unchanged: $dt"; }; }; done
if [[ -f kernel ]]; then
  p=false
  ./magiskboot hexpatch kernel 49010054011440B93FA00F71E9000054010840B93FA00F7189000054001840B91FA00F7188010054 A1020054011440B93FA00F7140020054010840B93FA00F71E0010054001840B91FA00F7181010054 && p=true || true
  ./magiskboot hexpatch kernel 821B8012 E2FF8F12 && p=true || true
  ./magiskboot hexpatch kernel 70726F63615F636F6E66696700 70726F63615F6D616769736B00 && p=true || true
  $p || rm -f kernel
fi
./magiskboot repack boot.img new-boot.img >/dev/null
# 2. AVB: new hash footer on the patched boot (partition size as stock), vbmeta re-signed with the stock key
cp new-boot.img boot-magisk.img
# boot props are carried by the boot footer (as in the stock image); other props come from their own image footers
bootprops=()
while IFS= read -r l; do bootprops+=(--prop "$l"); done < <("$avb" info_image --image "$stock/boot.img" | sed -n "s/^ *Prop: \(com\.android\.build\.boot\..*\) -> '\(.*\)'$/\1:\2/p")
"$avb" add_hash_footer --image boot-magisk.img --partition_size 67108864 --partition_name boot --hash_algorithm sha256 --algorithm NONE "${bootprops[@]}"
"$avb" extract_public_key --key "$keys/testkey_rsa2048.pem" --output pk/vbmeta_system.pub 2>/dev/null || { mkdir -p pk; "$avb" extract_public_key --key "$keys/testkey_rsa2048.pem" --output pk/vbmeta_system.pub; }
"$avb" make_vbmeta_image --output vbmeta-magisk.img --algorithm SHA256_RSA4096 --key "$keys/testkey_rsa4096.pem" --rollback_index 0 \
  --chain_partition vbmeta_system:2:pk/vbmeta_system.pub \
  --include_descriptors_from_image boot-magisk.img --include_descriptors_from_image "$stock/dtbo.img" \
  --include_descriptors_from_image "$stock/recovery.img" --include_descriptors_from_image "$stock/vendor.img"
truncate -s 8192 vbmeta-magisk.img
"$avb" verify_image --image vbmeta-magisk.img --key "$keys/testkey_rsa4096.pem" 2>&1 | tail -3
ls -l boot-magisk.img vbmeta-magisk.img
