#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""Regenerate THIRD_PARTY.md from config/licenses.json (so the document and the program show the same list)."""
import sys, textwrap
from pathlib import Path
here = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(here))
from ahu_stockmod import licenses
out = ["# Third-party and own material", "", "Generated from `config/licenses.json` by `tools/make_third_party.py`; the same list is shown by `ahu-stockmod licenses` and by `[l]` on the start page. Informational, not legal advice.", "",
       "Status: **ACTION NEEDED** = you owe something when you redistribute; **NOT CHECKED** = rights not checked; **NO LICENSE YET** = own work without a chosen license; *published license* = the upstream project's license, not checked in the shipped file; *verified in file* = license text read in the file.", ""]
for c in sorted(licenses.components(), key=lambda c: (licenses.ORDER.index(c["status"]), c["title"])):
    out += ["## %s - %s" % (licenses.LABEL[c["status"]], c["title"]), "", "- License: %s" % c["license"], "- Files: %s" % ", ".join("`%s`" % f for f in c["files"])] + (["- Source: %s" % c["source"]] if c["source"] else []) + ["- Note: %s" % c["note"], ""]
out += ["Full text of the GPL-3.0: `licenses/GPL-3.0.txt`.", ""]
(here / "THIRD_PARTY.md").write_text("\n".join(out), encoding="utf8"); print("THIRD_PARTY.md written,", len(licenses.components()), "components")
