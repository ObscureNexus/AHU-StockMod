# Helper files the program needs (not in this repository)

`ahu-stockmod` as a single-file bundle (`.pyz`) carries its helper files and is the way to USE the tool: download it from the Releases page. Running from this source tree, or building the bundle with `tools/make_bundle.py`, needs helper files that are not published here (size, and their redistribution rights differ):

| Helper | Where it comes from |
|---|---|
| `host-tools/linux-x86/bin/{aapt2,avbtool,fec}`, `framework/signapk.jar`, `lib64/*` | built from AOSP (Apache-2.0 / MIT), see `THIRD_PARTY.md` |
| `host-tools/keys/avb/*`, `host-tools/keys/platform/*` | the public AOSP test keys |
| `host-tools/src/{avbtool.py,unpack_bootimg.py}` | AOSP |
| `mod/*.apk`, `mod/pk2048.bin`, `downloads/vulcan.apk`, `user-apps/*`, `werkzeug/HctWerkzeuge.apk` | patched manufacturer apps and third-party apps; see `THIRD_PARTY.md` for status; the K706 flow does not need them |
| stock firmware (`update.zip`) | from your device manufacturer |

Layout when running from source: the repository root is the project root; put the helper folders next to `ahu_stockmod/`. The ROCO K706 commands (`roco-*`) need only the AOSP tools in `host-tools/`, `brotli`, `openssl`, `e2fsprogs`, Java and `adb`.
