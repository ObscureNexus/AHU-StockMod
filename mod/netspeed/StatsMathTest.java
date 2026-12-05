package com.hct.mod;
import java.nio.file.*;
public class StatsMathTest {
    static int fails = 0;
    static void eq(String n, Object a, Object b) { if (!String.valueOf(a).equals(String.valueOf(b))) { fails++; System.out.println("FAIL " + n + ": " + a + " != " + b); } else System.out.println("ok   " + n + " = " + a); }
    public static void main(String[] x) throws Exception {
        long[] a = StatsMath.parseCpu("cpu  100 0 100 800 0 0 0 0 0 0");
        long[] b = StatsMath.parseCpu("cpu  200 0 200 1000 0 0 0 0 0 0");      // dt = 400, idle delta 200 -> 50 %
        eq("cpu 50", StatsMath.cpuPercent(a, b), 50);
        eq("cpu idle only", StatsMath.cpuPercent(StatsMath.parseCpu("cpu 1 0 1 98 0 0 0 0"), StatsMath.parseCpu("cpu 1 0 1 198 0 0 0 0")), 0);
        eq("cpu full", StatsMath.cpuPercent(StatsMath.parseCpu("cpu 0 0 0 100 0 0 0 0"), StatsMath.parseCpu("cpu 100 0 0 100 0 0 0 0")), 100);
        eq("iowait counts as idle", StatsMath.cpuPercent(StatsMath.parseCpu("cpu 0 0 0 0 0 0 0 0"), StatsMath.parseCpu("cpu 0 0 0 50 50 0 0 0")), 0);
        eq("no change", StatsMath.cpuPercent(a, a), -1);
        eq("counter reset", StatsMath.cpuPercent(b, a), -1);
        eq("null prev", StatsMath.cpuPercent(null, a), -1);
        eq("garbage line", StatsMath.parseCpu("intr 1 2 3"), null);
        eq("short line", StatsMath.parseCpu("cpu 1 2"), null);
        eq("non numeric", StatsMath.parseCpu("cpu a b c d e"), null);
        eq("ram 50", StatsMath.ramPercent("MemTotal:  4000000 kB\nMemFree: 100 kB\nMemAvailable: 2000000 kB\n"), 50);
        eq("ram fallback", StatsMath.ramPercent("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 100 kB\nCached: 300 kB\n"), 50);
        eq("ram no total", StatsMath.ramPercent("MemFree: 100 kB\n"), -1);
        eq("ram avail>total", StatsMath.ramPercent("MemTotal: 100 kB\nMemAvailable: 200 kB\n"), -1);
        eq("ram null", StatsMath.ramPercent(null), -1);
        eq("temp milli", StatsMath.tempCelsius("48500\n"), 48);
        eq("temp deg", StatsMath.tempCelsius("52"), 52);
        eq("temp too low", StatsMath.tempCelsius("-3000"), -1);
        eq("temp absurd", StatsMath.tempCelsius("999999"), -1);
        eq("temp junk", StatsMath.tempCelsius("abc"), -1);
        // real files of this host as a smoke test
        String stat = new String(Files.readAllBytes(Paths.get("/proc/stat"))); long[] c1 = StatsMath.parseCpu(stat.split("\n")[0]);
        Thread.sleep(300); long[] c2 = StatsMath.parseCpu(new String(Files.readAllBytes(Paths.get("/proc/stat"))).split("\n")[0]);
        int p = StatsMath.cpuPercent(c1, c2); eq("host /proc/stat parses", c1 != null && c2 != null, true); System.out.println("     host cpu now: " + p + " %");
        int r = StatsMath.ramPercent(new String(Files.readAllBytes(Paths.get("/proc/meminfo")))); eq("host ram plausible", r > 0 && r <= 100, true); System.out.println("     host ram: " + r + " %");
        System.out.println(fails == 0 ? "ALL OK" : fails + " FAILED"); System.exit(fails == 0 ? 0 : 1);
    }
}
