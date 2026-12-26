package com.cindersofchaos.admin;

/**
 * Plain-JVM check of the dashboard figures of StatusInfo in pt-BR (decimal comma), run from the repository root:
 * javac -d out android/app/src/main/java/com/cindersofchaos/admin/StatusInfo.java
 * android/app/src/test/java/com/cindersofchaos/admin/StatusInfoTest.java && java -cp out com.cindersofchaos.admin.StatusInfoTest
 */
public final class StatusInfoTest {
    private static int fails = 0;

    private static void eq(String got, String want, String what) {
        if (!want.equals(got)) {
            fails++;
            System.out.println("FAIL " + what + ": got [" + got + "], want [" + want + "]");
        }
    }

    public static void main(String[] args) {
        StatusInfo s = StatusInfo.parse("service=active\nmem=3000/8000\ndisk=3.1G/40G (8%)\nload=0.42 0.30 1.05\n");
        eq(s.memText(), "2,9 GB de 7,8 GB", "memory in GB with a comma");
        eq(s.diskText(), "3,1 GB de 40 GB", "disk sizes from df");
        eq(s.loadText(), "0,42  ·  0,30  ·  1,05", "load with a comma");
        eq(String.valueOf(s.diskPercent()), "8", "disk percent");
        eq(StatusInfo.parse("service=active\nmem=512/900\n").memText(), "512 MB de 900 MB", "small memory in MB");
        eq(StatusInfo.size("512M"), "512 MB", "df megabytes");
        eq(StatusInfo.size("odd"), "odd", "unknown size kept");
        eq(StatusInfo.parse("service=active\ndisk=?\n").diskText(), "?", "no disk");
        // systemd names the zone the game needs "-03"
        for (String since : new String[] {"Tue 2026-10-20 06:00:01 UTC", "Tue 2026-10-20 03:00:01 -03",
                "Tue 2026-10-20 03:00:01 -0300"}) {
            eq(String.valueOf(StatusInfo.parse("service=active\nsince=" + since + "\n").uptimeSec(1792476301000L)), "300",
                    "uptime from " + since);
        }
        if (fails > 0) {
            System.out.println(fails + " failure(s)");
            System.exit(1);
        }
        System.out.println("StatusInfoTest: ok");
    }
}
