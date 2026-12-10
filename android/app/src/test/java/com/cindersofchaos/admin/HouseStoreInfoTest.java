package com.cindersofchaos.admin;

/**
 * Plain-JVM check of HouseStoreInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/HouseStoreInfo.java
 * app/src/test/java/com/cindersofchaos/admin/HouseStoreInfoTest.java && java -cp out com.cindersofchaos.admin.HouseStoreInfoTest
 */
public final class HouseStoreInfoTest {
    private static int fails = 0;
    private static int count = 0;

    private static void expect(boolean ok, String what) {
        count++;
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    // made-up outputs of chaos-ctl.sh house-store-check, in the command's order
    static final String ORPHANS = "house_store=orphans\nrows=10500\norphans=2\norphan_items=4\nowners=1\nhouse_gone=0\n"
            + "tile_gone=1\nother_house=1\nunreadable=0\n"
            + "ORPHAN TILE_GONE house=1 \"Ash Row 1\" owner=Kael(10) tile=150,150,7 items=3 (top=1): no tile at the position.\n"
            + "ORPHAN OTHER_HOUSE house=1 \"Ash Row 1\" owner=Kael(10) tile=200,200,7 items=1 (top=1): the tile is house 2 now.\n";
    static final String PLAN = "house_store=rescue-plan\nrows=10500\norphans=2\norphan_items=4\nowners=1\n"
            + "ORPHAN TILE_GONE house=1 \"A\" owner=Kael(10) tile=150,150,7 items=3 (top=1): x. rescue: 3 item(s) to the mailbox\n"
            + "ORPHAN TILE_GONE house=1 \"A\" owner=Kael(10) tile=151,150,7 items=1 (top=1): x. stays: furniture\n"
            + "rescue_rows=1\nrescue_items=3\n";
    static final String RESCUED = "house_store=rescued\nrows=10499\norphans=1\norphan_items=1\nowners=1\n"
            + "ORPHAN TILE_GONE house=1 \"A\" owner=Kael(10) tile=151,150,7 items=1 (top=1): x. stays: furniture\n"
            + "rescue_rows=1\nrescue_items=3\nserver=started\n";

    public static void main(String[] args) {
        HouseStoreInfo.Result o = HouseStoreInfo.parse(ORPHANS);
        expect(o != null && o.state.equals("orphans") && o.rows == 10500 && o.orphans == 2 && o.items == 4 && o.owners == 1
                && o.lines == 2, "orphans fields");
        String s = HouseStoreInfo.summary(o);
        expect(s.startsWith("2 linhas órfãs (4 itens, 1 dono)") && s.contains("Nada foi mudado"), "orphans: " + s);
        HouseStoreInfo.Result p = HouseStoreInfo.parse(PLAN);
        s = HouseStoreInfo.summary(p);
        expect(p.rescueRows == 1 && p.rescueItems == 3 && s.startsWith("Plano: 1 linha vai") && s.contains("3 itens")
                && s.contains("Nada foi gravado"), "plan: " + s);
        HouseStoreInfo.Result r = HouseStoreInfo.parse(RESCUED);
        s = HouseStoreInfo.summary(r);
        expect(r.server.equals("started") && s.startsWith("Resgatado: 3 itens foram") && s.contains("Ficam 1 linha órfã")
                && !s.contains("NÃO"), "rescued: " + s);
        s = HouseStoreInfo.summary(HouseStoreInfo.parse("house_store=clean\nrows=7\norphans=0\norphan_items=0\nowners=0\n"));
        expect(s.equals("Itens das casas em dia: 7 linhas, todas em casas do mapa."), "clean: " + s);
        s = HouseStoreInfo.summary(HouseStoreInfo.parse("house_store=refused\nreason=the game server runs\nserver=start-failed\n"));
        expect(s.startsWith("Recusado (the game server runs): nada mudou.") && s.contains("NÃO ligou"), "refused: " + s);
        expect(HouseStoreInfo.parse("chaos-ctl: house-store-check [--rescue [--write]]\n") == null, "a chaos-ctl refusal");
        expect(HouseStoreInfo.parse(null) == null, "null");
        expect(HouseStoreInfo.summary(null).contains("não respondeu"), "no result");
        expect(HouseStoreInfo.CHECK.equals("house-store-check") && HouseStoreInfo.PLAN.equals("house-store-check --rescue")
                && HouseStoreInfo.RESCUE.equals("house-store-check --rescue --write"), "the commands");
        System.out.println("HouseStoreInfoTest: " + count + " checks, " + fails + " failed");
        if (fails > 0) {
            System.exit(1);
        }
    }
}
