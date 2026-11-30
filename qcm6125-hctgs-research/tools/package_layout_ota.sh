#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
# Post-build packaging: AVB footers + vbmeta_system, then two OTA variants (clean, Magisk) with offline verification.
# usage: package_layout_ota.sh OUT_DIR AOSP_ROOT STOCK_UPDATE_DIR MAGISK_STAGE TS ARTIFACT_DIR
set -euo pipefail
(( $# == 6 )) || { echo "usage: $0 OUT_DIR AOSP_ROOT STOCK_UPDATE_DIR MAGISK_STAGE TS ARTIFACT_DIR" >&2; exit 2; }
out=$(realpath "$1"); aosp=$(realpath "$2"); stockdir=$(realpath "$3"); mg=$(realpath "$4"); ts=$5; art=$(realpath -m "$6")
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); root=$(dirname "$here")
host=$(dirname "$aosp")/out/aosp-14.0.0_r75-host-tools-ap2a/host/linux-x86/bin
export PATH="$host:$PATH"; avb="$host/avbtool"; sec="$aosp/build/make/target/product/security"
P="$out/target/product/qcm6125_hctgs_layout"; stockimg="$stockdir/../extracted-images"
S="$art/stage"; mkdir -p "$S" "$art"; cd "$S"
key=$S/testkey.pem; [[ -f $key ]] || openssl pkcs8 -inform DER -nocrypt -in "$sec/testkey.pk8" -out "$key"
openssl x509 -in "$sec/testkey.x509.pem" -pubkey -noout > "$S/testkey_pub.pem"
salt=$(head -c32 /dev/urandom | xxd -p -c64); declare -A raw
for i in system system_ext product; do
  cp "$P/$i.img" "$i.img"; s=$(stat -c %s "$i.img"); raw[$i]=$s
  ps=$(( (s*103/100 + 4096*16) / 4096 * 4096 ))
  "$avb" add_hash_footer --image "$i.img" --partition_name "$i" --partition_size "$ps" --hash_algorithm sha256 --salt "$salt" --fec_num_roots 2 >/dev/null
done
fp=$(cat "$P/build_fingerprint.txt")
"$avb" make_vbmeta_image --output vbmeta_system.img --algorithm SHA256_RSA2048 --key "$aosp/external/avb/test/data/testkey_rsa2048.pem" \
  --rollback_index 1659657600 --rollback_index_location 0 \
  --include_descriptors_from_image product.img --include_descriptors_from_image system.img --include_descriptors_from_image system_ext.img \
  $(for n in system system_ext product; do echo --prop com.android.build.$n.os_version:14 --prop com.android.build.$n.fingerprint:$fp --prop com.android.build.$n.security_patch:2024-08-05; done)
truncate -s 4096 vbmeta_system.img
for i in system system_ext product; do "$avb" verify_image --image $i.img | tail -1; done
imgs=(--image system=$S/system.img --image system_ext=$S/system_ext.img --image product=$S/product.img --image vbmeta_system=$S/vbmeta_system.img)
verifyimgs=("${imgs[@]}")
for n in vendor boot vbmeta recovery dtbo tz xbl rpm devcfg; do verifyimgs+=(--image $n=$stockimg/$n.img); done
build_variant() {  # name, extra payload args..., then verify args
  local name=$1; shift; local d="$S/variant-$name"; mkdir -p "$d"
  python3 -I "$here/build_lf2_derived_payload.py" --stock "$stockdir/payload.bin" --key "$key" --timestamp "$ts" --workers 16 --out "$d/payload.bin" "${imgs[@]}" "$@" >/dev/null
  python3 -I "$here/build_ota_zip.py" --update-dir "$d" --stock-update "$stockdir" --out "$d/ota-$name.zip" --layout-product "$P" \
    --image-size system=${raw[system]} --image-size system_ext=${raw[system_ext]} --image-size product=${raw[product]} >/dev/null
  echo "variant $name: $(stat -c %s "$d/ota-$name.zip") bytes"
}
verify() { # name, overrides name=path ...
  local name=$1; shift; local v=("${verifyimgs[@]}"); for o in "$@"; do v+=(--image "$o"); done
  python3 -I "$here/verify_derived_payload.py" --payload "$S/variant-$name/payload.bin" --pubkey "$S/testkey_pub.pem" --properties "$S/variant-$name/payload_properties.txt" "${v[@]}" --json "$root/generated/derived-payload-verification-$name.json" | python3 -c "import sys,json;d=json.load(sys.stdin);print('verify $name:',d['all_checks_pass'])"
}
build_variant clean
build_variant magisk --image boot=$mg/boot-magisk.img --image vbmeta=$mg/vbmeta-magisk.img
verify clean
# for the Magisk variant the expected boot/vbmeta images are the patched ones (later --image wins in the dict)
verify magisk boot=$mg/boot-magisk.img vbmeta=$mg/vbmeta-magisk.img
for n in clean magisk; do cp "$S/variant-$n/ota-$n.zip" "$art/"; cp "$S/variant-$n/payload_properties.txt" "$art/payload_properties-$n.txt"; done
cp "$S/vbmeta_system.img" "$art/"; (cd "$art" && sha256sum ota-*.zip | tee SHA256SUMS)
