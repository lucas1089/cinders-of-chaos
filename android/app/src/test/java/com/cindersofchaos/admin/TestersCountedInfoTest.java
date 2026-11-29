package com.cindersofchaos.admin;

/**
 * Plain-JVM check of TestersCountedInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/TestersCountedInfo.java
 * app/src/test/java/com/cindersofchaos/admin/TestersCountedInfoTest.java && java -cp out com.cindersofchaos.admin.TestersCountedInfoTest
 */
public final class TestersCountedInfoTest {
    private static int fails = 0;

    private static void expect(boolean ok, String what) {
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    // what chaos-ctl.sh testers counted status prints (server/deploy/chaos-ctl.sh counted_status)
    static final String ON = "counted=on\ncounted_until=2026-11-29 19:00:00\ncounted_left_min=200\n"
            + "Contar como jogadores: LIGADO, faltam 3 h 20 min (até 29/11 19:00). Os testers contam como jogadores online; o recorde, a fila e as métricas nunca.\n";
    static final String OFF = "counted=off\nContar como jogadores: desligado (os testers não contam como jogadores online).\n";

    public static void main(String[] args) {
        TestersCountedInfo on = TestersCountedInfo.parse(ON);
        expect(on.on == Boolean.TRUE && on.leftMin == 200 && on.until.equals("2026-11-29 19:00:00"), "on: fields");
        expect(on.summary().equals("Contar como jogadores: LIGADO, faltam 3 h 20 min (até 2026-11-29 19:00:00). Desliga sozinho no fim."),
                "on: summary: " + on.summary());
        TestersCountedInfo off = TestersCountedInfo.parse(OFF);
        expect(off.on == Boolean.FALSE && off.leftMin == 0 && off.until.isEmpty(), "off: fields");
        expect(off.summary().startsWith("Contar como jogadores: desligado"), "off: summary: " + off.summary());
        expect(TestersCountedInfo.parse(null).on == null && TestersCountedInfo.parse("").on == null
                && TestersCountedInfo.parse("chaos-ctl: testers counted on [HOURS] | off | status\n").on == null, "no counted= line: unknown");
        expect(TestersCountedInfo.parse("").summary().contains("?"), "unknown: a question mark");
        // the line of testers status carries the switch too
        TestersCountedInfo st = TestersCountedInfo.parse("running=yes\npid=12\nclosed=off\ncounted=on\ncounted_left_min=45\nhelper=copied\n");
        expect(st.on == Boolean.TRUE && st.leftMin == 45 && st.summary().contains("faltam 45 min.") && !st.summary().contains("até"), "testers status lines: " + st.summary());
        expect(TestersCountedInfo.parse("counted=off\ncounted_left_min=99\n").leftMin == 0, "off ignores a left time");
        expect(TestersCountedInfo.parse("counted=on\ncounted_left_min=x\n").leftMin == 0
                && TestersCountedInfo.parse("counted=on\ncounted_left_min=-5\n").leftMin == 0, "a bad number is 0");
        expect(TestersCountedInfo.left(240).equals("4 h") && TestersCountedInfo.left(61).equals("1 h 1 min")
                && TestersCountedInfo.left(0).equals("0 min") && TestersCountedInfo.left(735).equals("12 h 15 min"), "the time left");
        if (fails > 0) {
            System.exit(1);
        }
        System.out.println("TestersCountedInfoTest ok");
    }
}
