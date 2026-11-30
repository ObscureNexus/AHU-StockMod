// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 the QCM6125-BUILDER authors. Free software under the GNU GPL v3 or later; see LICENSE.
package com.hct.werkzeuge;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

/** HCT Tools: tabs "App Installer" (checkbox selection) and "Manual" (dual pane, assets). */
public class MainActivity extends Activity {
    private static final int BG = Color.parseColor("#121417"), FG = Color.parseColor("#E6E8EB"), ACC = Color.parseColor("#4FA3FF"), DIM = Color.parseColor("#9AA3AD");

    private FrameLayout content;
    private View installerView, manualView;
    private TextView tabInstaller, tabManual, logView;
    private LinearLayout listBox;
    private final List<CheckBox> boxes = new ArrayList<>();
    private List<Catalog.Entry> entries = new ArrayList<>();
    private Button btnInstall;
    private boolean busy;

    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }

    private TextView text(String s, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s); t.setTextSize(sp); t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        LinearLayout tabs = new LinearLayout(this);
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setPadding(dp(12), dp(8), dp(12), dp(4));
        tabInstaller = tab("App Installer"); tabManual = tab("Manual");
        tabInstaller.setOnClickListener(v -> show(true));
        tabManual.setOnClickListener(v -> show(false));
        tabs.addView(tabInstaller); tabs.addView(tabManual);
        root.addView(tabs, new LinearLayout.LayoutParams(-1, -2));
        content = new FrameLayout(this);
        root.addView(content, new LinearLayout.LayoutParams(-1, 0, 1f));
        installerView = buildInstaller();
        manualView = buildManual();
        content.addView(installerView); content.addView(manualView);
        setContentView(root);
        show(!getIntent().getBooleanExtra("manual", false));
    }

    private TextView tab(String s) {
        TextView t = text(s, 20, FG, true);
        t.setPadding(dp(20), dp(12), dp(20), dp(12));
        return t;
    }

    private void show(boolean installer) {
        installerView.setVisibility(installer ? View.VISIBLE : View.GONE);
        manualView.setVisibility(installer ? View.GONE : View.VISIBLE);
        tabInstaller.setTextColor(installer ? ACC : DIM);
        tabManual.setTextColor(installer ? DIM : ACC);
    }

    // ---------------------------------------------------------------- Installer
    private View buildInstaller() {
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        v.setPadding(dp(16), dp(8), dp(16), dp(8));
        TextView intro = text("Choose the apps to install. All files are stored in the system (/system_ext/user-apps) "
                + "and are checked against their SHA-256 before installation. Apps that are already installed are not preselected.", 15, DIM, false);
        v.addView(intro);
        ScrollView sv = new ScrollView(this);
        listBox = new LinearLayout(this);
        listBox.setOrientation(LinearLayout.VERTICAL);
        sv.addView(listBox);
        v.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1f));
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.addView(button("All", v1 -> setAll(true)));
        row.addView(button("None", v1 -> setAll(false)));
        btnInstall = button("Install", v1 -> startInstall());
        row.addView(btnInstall);
        row.addView(button("Later", v1 -> finish()));
        row.addView(button("Don't show again", v1 -> {
            getSharedPreferences("w", 0).edit().putBoolean("auto_done", true).apply(); finish(); }));
        HorizontalScrollHost hs = new HorizontalScrollHost(this);
        hs.addView(row);
        v.addView(hs, new LinearLayout.LayoutParams(-1, -2));
        logView = text("", 13, FG, false);
        logView.setTypeface(Typeface.MONOSPACE);
        ScrollView ls = new ScrollView(this);
        ls.addView(logView);
        v.addView(ls, new LinearLayout.LayoutParams(-1, dp(120)));
        refresh();
        return v;
    }

    /** Simple horizontal container (HorizontalScrollView) so narrow displays can reach all buttons. */
    private static final class HorizontalScrollHost extends android.widget.HorizontalScrollView {
        HorizontalScrollHost(android.content.Context c) { super(c); }
    }

    private Button button(String s, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(s); b.setAllCaps(false); b.setOnClickListener(l);
        return b;
    }

    private void refresh() {
        entries = Catalog.load(this);
        listBox.removeAllViews(); boxes.clear();
        if (entries.isEmpty()) {
            listBox.addView(text("No apps found in the catalog (" + Catalog.DIR + "/catalog.tsv).", 16, FG, false));
        }
        for (Catalog.Entry e : entries) {
            CheckBox cb = new CheckBox(this);
            cb.setText(e.label + (e.installedVersion != null ? "   ✓ installed (" + e.installedVersion + ")" : ""));
            cb.setTextColor(FG); cb.setTextSize(18);
            cb.setChecked(e.preselected && e.installedVersion == null);
            listBox.addView(cb);
            TextView d = text(e.desc, 13, DIM, false);
            d.setPadding(dp(48), 0, 0, dp(10));
            listBox.addView(d);
            boxes.add(cb);
        }
    }

    private void setAll(boolean on) { for (CheckBox c : boxes) c.setChecked(on); }

    private void log(final String s) {
        runOnUiThread(() -> logView.append(s + "\n"));
    }

    private void startInstall() {
        if (busy) return;
        final List<Catalog.Entry> todo = new ArrayList<>();
        for (int i = 0; i < boxes.size(); i++) if (boxes.get(i).isChecked()) todo.add(entries.get(i));
        if (todo.isEmpty()) { log("Nothing selected."); return; }
        busy = true; btnInstall.setEnabled(false);
        new Thread(() -> {
            int ok = 0, bad = 0;
            for (Catalog.Entry e : todo) {
                log("Installing " + e.label + " ...");
                if (Installer.install(this, e, this::log)) { ok++; log("  OK"); } else bad++;
            }
            log("Done: " + ok + " installed, " + bad + " problems.");
            getSharedPreferences("w", 0).edit().putBoolean("auto_done", true).apply();
            runOnUiThread(() -> { busy = false; btnInstall.setEnabled(true); refresh(); });
        }).start();
    }

    // ---------------------------------------------------------------- Manual
    private static final class Doc { String section, title, file; }

    private View buildManual() {
        final List<Doc> docs = new ArrayList<>();
        final List<String> labels = new ArrayList<>();
        final List<Integer> docIndex = new ArrayList<>(); // position in labels -> index in docs, or -1 (section header)
        try (BufferedReader r = new BufferedReader(new InputStreamReader(getAssets().open("manual/index.tsv"), "UTF-8"))) {
            String line, last = null;
            while ((line = r.readLine()) != null) {
                String[] p = line.split("\t");
                if (p.length < 3) continue;
                Doc d = new Doc(); d.section = p[0]; d.title = p[1]; d.file = p[2];
                if (!d.section.equals(last)) { labels.add("— " + d.section + " —"); docIndex.add(-1); last = d.section; }
                labels.add("   " + d.title); docIndex.add(docs.size()); docs.add(d);
            }
        } catch (Exception ignored) { }
        LinearLayout split = new LinearLayout(this);
        split.setOrientation(LinearLayout.HORIZONTAL);
        final ListView lv = new ListView(this);
        lv.setBackgroundColor(Color.parseColor("#1A1D21"));
        lv.setAdapter(new ArrayAdapter<String>(this, android.R.layout.simple_list_item_1, labels) {
            @Override public View getView(int pos, View cv, ViewGroup parent) {
                TextView t = (TextView) super.getView(pos, cv, parent);
                boolean head = docIndex.get(pos) < 0;
                t.setTextColor(head ? ACC : FG); t.setTextSize(head ? 15 : 17);
                t.setTypeface(head ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
                return t;
            }
            @Override public boolean isEnabled(int pos) { return docIndex.get(pos) >= 0; }
        });
        final WebView wv = new WebView(this);
        wv.setBackgroundColor(BG);
        WebSettings ws = wv.getSettings();
        ws.setJavaScriptEnabled(false); ws.setAllowFileAccess(false); ws.setDefaultTextEncodingName("utf-8");
        lv.setOnItemClickListener((p, v, pos, id) -> {
            int di = docIndex.get(pos);
            if (di >= 0) wv.loadUrl("file:///android_asset/manual/" + docs.get(di).file);
        });
        split.addView(lv, new LinearLayout.LayoutParams(0, -1, 3f));
        split.addView(wv, new LinearLayout.LayoutParams(0, -1, 7f));
        if (!docs.isEmpty()) wv.loadUrl("file:///android_asset/manual/" + docs.get(0).file);
        return split;
    }
}
