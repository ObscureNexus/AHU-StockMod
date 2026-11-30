# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""License status of everything the builder ships (config/licenses.json). Shown by `ahu-stockmod licenses` and by [l] on the start page. Informational, not legal advice."""
import json, textwrap
from .ctx import B

ORDER = ["obligation", "unknown", "own", "known", "verified"]
LABEL = {"obligation": "ACTION NEEDED", "unknown": "NOT CHECKED", "own": "NO LICENSE YET", "known": "published license", "verified": "verified in file"}


def components():
    try: return json.loads((B / "config/licenses.json").read_text(encoding="utf8"))["components"]
    except OSError: return []


def attention():
    """Components that need a decision before redistribution (obligation, unknown, own)."""
    return [c for c in components() if c["status"] in ("obligation", "unknown", "own")]


def summary():
    c = components(); a = attention()
    return "%d components, %d need attention" % (len(c), len(a)) if c else "license list not available"


def lines(width=100):
    """-> list of (text, role) with role in head/ok/warn/err/dim/base"""
    out = [("LICENSE STATUS OF WHAT THIS BUILDER SHIPS", "head"), ("Informational, not legal advice. Status: ACTION NEEDED / NOT CHECKED / NO LICENSE YET need a decision before you redistribute the bundle.", "dim"), ("", "base")]
    role = {"obligation": "err", "unknown": "warn", "own": "warn", "known": "base", "verified": "ok"}
    for c in sorted(components(), key=lambda c: (ORDER.index(c["status"]), c["title"])):
        out.append(("%s  %s" % (LABEL[c["status"]].ljust(16), c["title"]), role[c["status"]]))
        for k, v in (("License", c["license"]), ("Files", ", ".join(c["files"])), ("Source", c["source"]), ("Note", c["note"])):
            if v:
                for j, l in enumerate(textwrap.wrap(v, max(30, width - 12)) or [""]): out.append(("    %s %s" % ((k + ":").ljust(8) if j == 0 else " " * 8, l), "dim"))
        out.append(("", "base"))
    out.append(("Full texts: licenses/GPL-3.0.txt in the documentation folder; THIRD_PARTY.md has the same list.", "dim"))
    return out
