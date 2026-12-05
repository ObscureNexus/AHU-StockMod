package com.hct.mod;

/** Reine Rechenlogik fuer die System-Anzeige (keine Android-Klassen, damit sie auf dem Rechner testbar ist). */
public final class StatsMath {
    private StatsMath() {}

    /** Erste Zeile von /proc/stat ("cpu  user nice system idle iowait irq softirq steal ...") -> {idle, total}; null bei unbrauchbarer Zeile. */
    public static long[] parseCpu(String line) {
        if (line == null || !line.startsWith("cpu")) return null;
        String[] p = line.trim().split("\\s+");
        if (p.length < 5) return null;
        long total = 0, idle = 0;
        try {
            int n = Math.min(p.length, 9);                  // user nice system idle iowait irq softirq steal (guest steht schon in user)
            for (int i = 1; i < n; i++) {
                long v = Long.parseLong(p[i]);
                total += v;
                if (i == 4 || i == 5) idle += v;            // idle + iowait
            }
        } catch (NumberFormatException e) {
            return null;
        }
        return new long[] {idle, total};
    }

    /** Auslastung in Prozent (0..100) aus zwei Messungen; -1 wenn nicht berechenbar. */
    public static int cpuPercent(long[] prev, long[] cur) {
        if (prev == null || cur == null) return -1;
        long dt = cur[1] - prev[1], di = cur[0] - prev[0];
        if (dt <= 0 || di < 0 || di > dt) return -1;
        return (int) Math.round(100.0 * (dt - di) / dt);
    }

    /** /proc/meminfo -> belegter Speicher in Prozent (MemTotal gegen MemAvailable; ohne MemAvailable MemFree+Buffers+Cached); -1 bei Fehler. */
    public static int ramPercent(String meminfo) {
        if (meminfo == null) return -1;
        long total = -1, avail = -1, free = -1, buffers = 0, cached = 0;
        for (String l : meminfo.split("\n")) {
            if (l.startsWith("MemTotal:")) total = kb(l);
            else if (l.startsWith("MemAvailable:")) avail = kb(l);
            else if (l.startsWith("MemFree:")) free = kb(l);
            else if (l.startsWith("Buffers:")) buffers = Math.max(0, kb(l));
            else if (l.startsWith("Cached:")) cached = Math.max(0, kb(l));
        }
        if (total <= 0) return -1;
        if (avail < 0) { if (free < 0) return -1; avail = free + buffers + cached; }
        if (avail > total) return -1;
        return (int) Math.round(100.0 * (total - avail) / total);
    }

    private static long kb(String line) {
        try {
            String[] p = line.trim().split("\\s+");
            return Long.parseLong(p[1]);
        } catch (Exception e) {
            return -1;
        }
    }

    /** Wert aus der temp-Datei einer thermal_zone (Milligrad Celsius oder ganze Grad) -> Grad Celsius; -1 wenn unplausibel. */
    public static int tempCelsius(String raw) {
        if (raw == null) return -1;
        try {
            long v = Long.parseLong(raw.trim());
            if (v > 1000) v /= 1000;                        // Milligrad -> Grad
            return (v >= 15 && v <= 130) ? (int) v : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
