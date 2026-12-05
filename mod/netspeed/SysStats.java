package com.hct.mod;

import android.os.Handler;
import android.os.Looper;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.FileInputStream;
import java.io.IOException;
import java.util.Locale;

/** Zeigt CPU-Auslastung (aus /proc/stat), belegten Arbeitsspeicher (/proc/meminfo) und, wenn lesbar, die Temperatur (/sys/class/thermal) rechts neben der Uhr.
 *  Wird wie NetSpeed aus Clock.onAttachedToWindow() aufgerufen. Was nicht lesbar ist (SELinux), wird als "--" angezeigt bzw. weggelassen. */
public final class SysStats {
    private static final int CLOCK_ID = 0x7f0b0188;

    private SysStats() {}

    public static void attach(final TextView clock) {
        try {
            if (clock.getId() != CLOCK_ID) return;
            clock.post(new Runnable() {
                @Override public void run() { insert(clock); }
            });
        } catch (Throwable ignored) {
        }
    }

    private static void insert(TextView clock) {
        try {
            boolean inStatusBar = false;
            for (ViewParent p = clock.getParent(); p != null; p = p.getParent()) {
                if ("PhoneStatusBarView".equals(p.getClass().getSimpleName())) { inStatusBar = true; break; }
            }
            if (!inStatusBar) return;
            ViewParent par = clock.getParent();
            if (!(par instanceof LinearLayout)) return;
            LinearLayout row = (LinearLayout) par;
            for (int i = 0; i < row.getChildCount(); i++) if (row.getChildAt(i) instanceof Stats) return;
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT);
            row.addView(new Stats(clock), row.indexOfChild(clock) + 1, lp);
        } catch (Throwable ignored) {
        }
    }

    static final class Stats extends TextView {
        private final TextView mClock;
        private final Handler mHandler = new Handler(Looper.getMainLooper());
        private long[] mPrev;
        private int mTick;
        private int mTemp = -1;
        private boolean mRunning;
        private final Runnable mRun = new Runnable() {
            @Override public void run() {
                update();
                if (mRunning) mHandler.postDelayed(this, 1000);
            }
        };

        Stats(TextView clock) {
            super(clock.getContext());
            mClock = clock;
            setSingleLine(true);
            setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
            setTextSize(TypedValue.COMPLEX_UNIT_PX, clock.getTextSize());
            setTextColor(clock.getCurrentTextColor());
            if (clock.getTypeface() != null) setTypeface(clock.getTypeface());
            int pad = (int) (8 * getResources().getDisplayMetrics().density);
            setPadding(pad, 0, pad, 0);
            setText("C --  R --");
        }

        @Override protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            mRunning = true;
            mPrev = readCpu();
            mHandler.removeCallbacks(mRun);
            mHandler.postDelayed(mRun, 1000);
        }

        @Override protected void onDetachedFromWindow() {
            mRunning = false;
            mHandler.removeCallbacks(mRun);
            super.onDetachedFromWindow();
        }

        private void update() {
            long[] cur = readCpu();
            int cpu = StatsMath.cpuPercent(mPrev, cur);
            if (cur != null) mPrev = cur;
            int ram = StatsMath.ramPercent(readFile("/proc/meminfo", 2048));
            if (mTick++ % 3 == 0) mTemp = readTemp();            // Temperatur nur alle 3 s
            StringBuilder sb = new StringBuilder();
            sb.append("C ").append(cpu < 0 ? "--" : String.format(Locale.US, "%d%%", cpu));
            sb.append("  R ").append(ram < 0 ? "--" : String.format(Locale.US, "%d%%", ram));
            if (mTemp > 0) sb.append("  ").append(mTemp).append("°C");
            setTextColor(mClock.getCurrentTextColor());
            setText(sb.toString());
        }

        private static long[] readCpu() {
            BufferedReader r = null;
            try {
                r = new BufferedReader(new FileReader("/proc/stat"), 512);
                return StatsMath.parseCpu(r.readLine());
            } catch (Throwable t) {
                return null;
            } finally {
                if (r != null) try { r.close(); } catch (IOException ignored) { }
            }
        }

        /** Hoechste plausible Temperatur der Zonen, deren Typ nach CPU/SoC aussieht; sonst der hoechste Wert ueberhaupt. */
        private static int readTemp() {
            int best = -1, bestAny = -1;
            try {
                for (int i = 0; i < 24; i++) {
                    File dir = new File("/sys/class/thermal/thermal_zone" + i);
                    if (!dir.isDirectory()) continue;
                    int t = StatsMath.tempCelsius(readFile(dir.getPath() + "/temp", 32));
                    if (t < 0) continue;
                    String type = readFile(dir.getPath() + "/type", 64);
                    type = type == null ? "" : type.toLowerCase(Locale.US);
                    if (t > bestAny) bestAny = t;
                    if ((type.contains("cpu") || type.contains("soc") || type.contains("tsens")) && t > best) best = t;
                }
            } catch (Throwable ignored) {
            }
            return best > 0 ? best : bestAny;
        }

        private static String readFile(String path, int max) {
            FileInputStream in = null;
            try {
                in = new FileInputStream(path);
                byte[] b = new byte[max];
                int n = in.read(b);
                return n > 0 ? new String(b, 0, n, "UTF-8") : null;
            } catch (Throwable t) {
                return null;
            } finally {
                if (in != null) try { in.close(); } catch (IOException ignored) { }
            }
        }
    }
}
