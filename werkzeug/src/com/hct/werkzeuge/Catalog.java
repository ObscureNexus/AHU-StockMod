// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 the QCM6125-BUILDER authors. Free software under the GNU GPL v3 or later; see LICENSE.
package com.hct.werkzeuge;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.List;

/** Reads /system_ext/user-apps/catalog.tsv: file, name, package, description, preselected (1/0), SHA-256. */
final class Catalog {
    static final String DIR = "/system_ext/user-apps";

    static final class Entry {
        String file, label, pkg, desc, sha;
        boolean preselected;
        String installedVersion; // null = not installed
    }

    static List<Entry> load(Context c) {
        List<Entry> out = new ArrayList<>();
        File f = new File(DIR, "catalog.tsv");
        if (!f.isFile()) return out;
        try (BufferedReader r = new BufferedReader(new FileReader(f))) {
            String line;
            while ((line = r.readLine()) != null) {
                if (line.isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split("\t", -1);
                if (p.length < 6) continue;
                Entry e = new Entry();
                e.file = p[0]; e.label = p[1]; e.pkg = p[2]; e.desc = p[3];
                e.preselected = "1".equals(p[4]); e.sha = p[5];
                e.installedVersion = installedVersion(c, e.pkg);
                out.add(e);
            }
        } catch (Exception ignored) { }
        return out;
    }

    static String installedVersion(Context c, String pkg) {
        try {
            PackageInfo pi = c.getPackageManager().getPackageInfo(pkg, 0);
            return pi.versionName == null ? "?" : pi.versionName;
        } catch (PackageManager.NameNotFoundException e) {
            return null;
        }
    }
}
