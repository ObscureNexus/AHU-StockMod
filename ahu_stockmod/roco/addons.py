# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Catalogue of known community add-ons for the K706 (config/k706_addons.json). Nothing is shipped, downloaded or changed: an APK next to the tool is only
recognised (package, SHA-256) so the screens can say what it is and what it needs; Magisk modules are listed for after the first boot."""
import json
from ..ctx import B


def load():
    return json.loads((B / "config/k706_addons.json").read_text(encoding="utf8"))["addons"]


def known_apk(d):
    """-> (entry, exact) for a scanned APK dict (package match; exact = same SHA-256 as the catalogued file), or (None, False)."""
    for e in load():
        if e.get("kind") == "apk" and e.get("package") and e["package"] == d.get("package"):
            return e, e.get("sha256") == d.get("sha256")
    return None, False


def tag(d):
    """Short text for the list row, '' when the APK is not catalogued."""
    e, exact = known_apk(d)
    return "" if not e else ("known add-on: " + e["name"] + ("" if exact else " (another version than %s)" % e["version"]))


def modules():
    """Add-ons that are installed after the first boot, not built into the package."""
    return [e for e in load() if e.get("kind") != "apk"]
