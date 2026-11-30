# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""HCTSettingsMsm13: dev-options tile always enabled (SettingsActivity.doUpdateTilesList: sget-boolean showDev -> const/4 v1,1 ; nop)."""
import zipfile, hashlib, zlib, struct, sys
src, dst = sys.argv[1], sys.argv[2]
zin = zipfile.ZipFile(src)
raw = bytearray(zin.read("classes.dex"))
off = 0x32550c + 16 + 0xf3 * 2
assert raw[off] == 0x63 and raw[off + 1] == 0x01, bytes(raw[off:off + 4]).hex()
raw[off:off + 4] = bytes([0x12, 0x11, 0x00, 0x00])
raw[12:32] = hashlib.sha1(bytes(raw[32:])).digest()
raw[8:12] = struct.pack("<I", zlib.adler32(bytes(raw[12:])) & 0xffffffff)
with zipfile.ZipFile(dst, "w") as zo:
    for i in zin.infolist():
        if i.filename.startswith("META-INF/") and i.filename.endswith((".SF", ".RSA", ".MF")): continue
        data = bytes(raw) if i.filename == "classes.dex" else zin.read(i.filename)
        zi = zipfile.ZipInfo(i.filename, i.date_time); zi.compress_type = i.compress_type; zi.external_attr = i.external_attr
        zo.writestr(zi, data)
print("ok", off)
