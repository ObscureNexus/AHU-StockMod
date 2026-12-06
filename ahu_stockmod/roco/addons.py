# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Catalogue of known community add-ons for the K706 (config/k706_addons.json). Nothing is shipped, downloaded or changed: an APK next to the tool is only
recognised (package, SHA-256) so the screens can say what it is and what it needs; Magisk modules are listed for after the first boot."""
import json
from ..ctx import B


def load():
    """The catalogue entries; a missing or broken file gives an empty catalogue (the screens then simply show no add-on notes)."""
    try: data = json.loads((B / "config/k706_addons.json").read_text(encoding="utf8"))["addons"]
    except (OSError, ValueError, KeyError, TypeError): return []
    return [e for e in data if isinstance(e, dict) and e.get("id") and e.get("kind")]


def known_apk(d):
    """-> (entry, exact) for a scanned APK dict. entry: same package name as a catalogued APK (a candidate only: it can be the original app or another build);
    exact: the SHA-256 is non-empty and equals the catalogued file's. Only an exact match identifies the add-on. (None, False) when the package is not catalogued."""
    for e in load():
        if e.get("kind") == "apk" and e.get("package") and e["package"] == d.get("package"):
            return e, bool(e.get("sha256")) and e.get("sha256") == d.get("sha256")
    return None, False


def identified(d):
    """The catalogue entry of an APK that is exactly the catalogued file, else None."""
    e, exact = known_apk(d)
    return e if exact else None


def tag(d):
    """Short text for the list row, '' when the APK is not catalogued."""
    e, exact = known_apk(d)
    return "" if not e else (("known add-on: " + e["name"]) if exact else ("package of %s, file not verified" % e["name"]))


def modules():
    """Add-ons that are installed after the first boot, not built into the package."""
    return [e for e in load() if e.get("kind") != "apk"]
