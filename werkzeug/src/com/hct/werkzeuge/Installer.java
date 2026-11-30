// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 the QCM6125-BUILDER authors. Free software under the GNU GPL v3 or later; see LICENSE.
package com.hct.werkzeuge;

import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageInstaller;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** Installs an APK from /system_ext/user-apps through PackageInstaller (silent, because this is a privileged system app). */
final class Installer {
    interface Log { void line(String s); }

    static String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] b = new byte[1 << 16]; int n;
            while ((n = in.read(b)) > 0) md.update(b, 0, n);
        }
        StringBuilder sb = new StringBuilder();
        for (byte x : md.digest()) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    static boolean install(final Context c, Catalog.Entry e, Log log) {
        try {
            File f = new File(Catalog.DIR, e.file);
            if (!f.isFile()) { log.line("  MISSING: " + f); return false; }
            if (!sha256(f).equalsIgnoreCase(e.sha)) { log.line("  Hash mismatch, skipped: " + e.file); return false; }
            PackageInstaller pi = c.getPackageManager().getPackageInstaller();
            PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            sp.setAppPackageName(e.pkg);
            int id = pi.createSession(sp);
            try (PackageInstaller.Session s = pi.openSession(id)) {
                try (OutputStream out = s.openWrite("base.apk", 0, f.length()); InputStream in = new FileInputStream(f)) {
                    byte[] b = new byte[1 << 16]; int n;
                    while ((n = in.read(b)) > 0) out.write(b, 0, n);
                    s.fsync(out);
                }
                final String action = "com.hct.werkzeuge.INSTALL_RESULT." + id;
                final CountDownLatch done = new CountDownLatch(1);
                final int[] status = {-99};
                final String[] msg = {""};
                BroadcastReceiver r = new BroadcastReceiver() {
                    @Override public void onReceive(Context ctx, Intent i) {
                        int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, -99);
                        if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                            Intent confirm = i.getParcelableExtra(Intent.EXTRA_INTENT);
                            if (confirm != null) { confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); ctx.startActivity(confirm); }
                            return; // keep waiting
                        }
                        status[0] = st; msg[0] = String.valueOf(i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
                        done.countDown();
                    }
                };
                c.registerReceiver(r, new IntentFilter(action), Context.RECEIVER_NOT_EXPORTED);
                try {
                    Intent in = new Intent(action).setPackage(c.getPackageName());
                    PendingIntent pend = PendingIntent.getBroadcast(c, id, in, PendingIntent.FLAG_MUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
                    s.commit(pend.getIntentSender());
                    if (!done.await(180, TimeUnit.SECONDS)) { log.line("  Timeout"); return false; }
                } finally {
                    c.unregisterReceiver(r);
                }
                if (status[0] == PackageInstaller.STATUS_SUCCESS) return true;
                log.line("  Error " + status[0] + ": " + msg[0]);
                return false;
            }
        } catch (Exception ex) {
            log.line("  Exception: " + ex);
            return false;
        }
    }
}
