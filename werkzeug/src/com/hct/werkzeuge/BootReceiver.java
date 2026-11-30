// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 the QCM6125-BUILDER authors. Free software under the GNU GPL v3 or later; see LICENSE.
package com.hct.werkzeuge;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import java.util.List;

/** After boot, opens the selection screen as long as apps are still missing and the user has not switched this off. */
public class BootReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context ctx, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        if (ctx.getSharedPreferences("w", 0).getBoolean("auto_done", false)) return;
        List<Catalog.Entry> list = Catalog.load(ctx);
        boolean pending = false;
        for (Catalog.Entry e : list) if (e.installedVersion == null) { pending = true; break; }
        if (!pending) return;
        ctx.startActivity(new Intent(ctx, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("auto", true));
    }
}
