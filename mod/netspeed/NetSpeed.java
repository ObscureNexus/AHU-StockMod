package com.hct.mod;

import android.net.TrafficStats;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Locale;

/** Zeigt den Netzwerkverkehr (Down/Up pro Sekunde) rechts neben der Uhr der Statusleiste. Wird aus Clock.onAttachedToWindow() aufgerufen.
 *  Nur die Clock mit der id "clock" (0x7f0b0188 im SystemUI-Build 20260717) innerhalb der PhoneStatusBarView bekommt die Anzeige. */
public final class NetSpeed {
    private static final int CLOCK_ID = 0x7f0b0188;

    private NetSpeed() {}

    public static void attach(final TextView clock) {
        try {
            if (clock.getId() != CLOCK_ID) return;
            // Nicht waehrend der Attach-Verteilung des Elternelements einfuegen (Kindliste wuerde sich verschieben): auf den naechsten Looper-Durchlauf warten.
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
            for (int i = 0; i < row.getChildCount(); i++) if (row.getChildAt(i) instanceof Speed) return;
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT);
            row.addView(new Speed(clock), row.indexOfChild(clock) + 1, lp);
        } catch (Throwable ignored) {
        }
    }

    static final class Speed extends TextView {
        private final TextView mClock;
        private final Handler mHandler = new Handler(Looper.getMainLooper());
        private long mRx, mTx, mTime;
        private boolean mRunning;
        private final Runnable mTick = new Runnable() {
            @Override public void run() {
                update();
                if (mRunning) mHandler.postDelayed(this, 1000);
            }
        };

        Speed(TextView clock) {
            super(clock.getContext());
            mClock = clock;
            setSingleLine(true);
            setGravity(Gravity.CENTER_VERTICAL | Gravity.START);
            setTextSize(TypedValue.COMPLEX_UNIT_PX, clock.getTextSize());
            setTextColor(clock.getCurrentTextColor());
            if (clock.getTypeface() != null) setTypeface(clock.getTypeface());
            int pad = (int) (8 * getResources().getDisplayMetrics().density);
            setPadding(pad, 0, pad, 0);
            setText("↓0K ↑0K");
        }

        @Override protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            mRunning = true;
            mRx = TrafficStats.getTotalRxBytes();
            mTx = TrafficStats.getTotalTxBytes();
            mTime = SystemClock.elapsedRealtime();
            mHandler.removeCallbacks(mTick);
            mHandler.postDelayed(mTick, 1000);
        }

        @Override protected void onDetachedFromWindow() {
            mRunning = false;
            mHandler.removeCallbacks(mTick);
            super.onDetachedFromWindow();
        }

        private void update() {
            long rx = TrafficStats.getTotalRxBytes(), tx = TrafficStats.getTotalTxBytes(), now = SystemClock.elapsedRealtime();
            long dt = now - mTime;
            if (rx < 0 || tx < 0 || dt <= 0) return;
            long dRx = Math.max(0, rx - mRx), dTx = Math.max(0, tx - mTx);
            mRx = rx; mTx = tx; mTime = now;
            setTextColor(mClock.getCurrentTextColor());
            setText("↓" + fmt(dRx * 1000f / dt) + " ↑" + fmt(dTx * 1000f / dt));
        }

        private static String fmt(float bytesPerSecond) {
            float kb = bytesPerSecond / 1024f;
            if (kb < 10f) return String.format(Locale.US, "%.1fK", kb);
            if (kb < 1000f) return String.format(Locale.US, "%.0fK", kb);
            return String.format(Locale.US, "%.1fM", kb / 1024f);
        }
    }
}
