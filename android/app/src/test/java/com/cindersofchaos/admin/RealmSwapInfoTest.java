package com.cindersofchaos.admin;

/**
 * Plain-JVM check of RealmSwapInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/RealmSwapInfo.java
 * app/src/test/java/com/cindersofchaos/admin/RealmSwapInfoTest.java && java -cp out com.cindersofchaos.admin.RealmSwapInfoTest
 */
public final class RealmSwapInfoTest {
    private static int fails = 0;
    private static int count = 0;

    private static void expect(boolean ok, String what) {
        count++;
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    // made-up outputs of chaos-ctl.sh realmwar-swap, in the command's order
    static final String DRY = "realmwar_swap=dry-run\nzones=2\nmap=/w/chaos.otbm\n"
            + "realmfrontier: the Realm War is on\nbroken_bridge: swap hell (owner hell, 120 tile(s) to write)\n";
    static final String WRITTEN = "realmwar_swap=written\nzones=1\nmap=/w/chaos.otbm\n"
            + "backup=/w/chaos.otbm.realmwar-swap-20261214-060000\nserver=started\nmap: 0 tile(s) added, 300 replaced\n";
    static final String REFUSED = "realmwar_swap=refused\nzones=2\nmap=/w/chaos.otbm\nbackup=/w/b\nserver=start-failed\n"
            + "refused: map write guard: a far tile changed\n";

    public static void main(String[] args) {
        RealmSwapInfo.Result d = RealmSwapInfo.parse(DRY);
        expect(d != null && d.state.equals("dry-run") && d.zones == 2, "dry run fields");
        String s = RealmSwapInfo.summary(d);
        expect(s.startsWith("Simulação: 2 zonas") && s.contains("Nada foi gravado"), "dry run: " + s);
        RealmSwapInfo.Result w = RealmSwapInfo.parse(WRITTEN);
        s = RealmSwapInfo.summary(w);
        expect(w.server.equals("started") && s.contains("1 zona gravada no mapa") && s.contains("realmwar-swap-20261214")
                && !s.contains("NÃO"), "written: " + s);
        RealmSwapInfo.Result r = RealmSwapInfo.parse(REFUSED);
        s = RealmSwapInfo.summary(r);
        expect(r.refusal.startsWith("map write guard") && s.contains("ficou como estava") && s.contains("NÃO ligou"),
                "refused: " + s);
        expect(RealmSwapInfo.summary(RealmSwapInfo.parse("realmwar_swap=off\n")).contains("desligada"), "off");
        expect(RealmSwapInfo.summary(RealmSwapInfo.parse("realmwar_swap=nothing\nzones=0\n")).contains("continuou ligado"),
                "nothing");
        expect(RealmSwapInfo.summary(RealmSwapInfo.parse("realmwar_swap=skipped\n")).contains("par 98"), "skipped");
        expect(RealmSwapInfo.parse("chaos-ctl: realmwar-swap [--write]\n") == null, "a chaos-ctl refusal has no result");
        expect(RealmSwapInfo.parse(null) == null && RealmSwapInfo.summary(null).contains("não respondeu"), "null");
        expect(RealmSwapInfo.parse("realmwar_swap=dry-run\nzones=x\n").zones == 0, "bad zones count");
        expect(RealmSwapInfo.DRY_RUN.equals("realmwar-swap") && RealmSwapInfo.WRITE.equals("realmwar-swap --write"),
                "the commands");
        System.out.println("RealmSwapInfoTest: " + count + " checks, " + fails + " failed");
        if (fails > 0) {
            System.exit(1);
        }
    }
}
