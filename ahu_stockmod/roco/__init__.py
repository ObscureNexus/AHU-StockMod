# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the AHU-StockMod authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
"""ROCO K706 (QF001 / UNISOC UIS7862S, Android 10) backend: full block OTA (new.dat.br + transfer.list, dynamic partitions in super).
Everything here works on files; nothing writes to a device (the ADB tab is separate and read-only until its write part is released)."""
PLATFORM = "roco-k706"
