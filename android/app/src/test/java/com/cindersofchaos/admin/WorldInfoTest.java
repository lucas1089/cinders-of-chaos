package com.cindersofchaos.admin;

/**
 * Plain-JVM check of WorldInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/WorldInfo.java
 * app/src/test/java/com/cindersofchaos/admin/WorldInfoTest.java && java -cp out com.cindersofchaos.admin.WorldInfoTest
 */
public final class WorldInfoTest {
    private static int fails = 0;
    private static int count = 0;

    private static void expect(boolean ok, String what) {
        count++;
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    // made-up outputs of chaos-ctl.sh world-*, in the command's order
    static final String STATUS = "world=\nmap=forgotten\nworlds_dir=/opt/chaos/worlds\navailable=realms\navailable=sky2\n";
    static final String DRY = "world_install=dry-run\nworld=realms\nwould write data/world/realms.otbm\n"
            + "dry run: nothing written\nWARNING: no items.otb in the server\n";
    static final String INSTALLED = "world_install=installed\nworld=realms\nworld_scripts=off\nserver=stopped\n"
            + "write data/world/realms.otbm\n"
            + "world realms installed (map realms, 4 file(s) written); restart the server\n";
    static final String REFUSED = "world_install=refused\nworld=realms\nserver=started\n"
            + "REFUSED map tile audit: UNKNOWN_ID 1 tile(s)\n";
    static final String REVERTED = "world_revert=reverted\nserver=start-failed\nset config.lua mapName\nbackup=x\n";

    public static void main(String[] args) {
        WorldInfo.Result s = WorldInfo.parse(STATUS);
        expect(s != null && s.world.isEmpty() && s.map.equals("forgotten") && s.available.size() == 2, "status fields");
        String t = WorldInfo.summary(s);
        expect(t.startsWith("Mapa base (forgotten)") && t.contains("realms, sky2"), "status: " + t);
        t = WorldInfo.summary(WorldInfo.parse("world=realms\nmap=realms\nworlds_dir=/w\n"));
        expect(t.startsWith("Mundo gerado realms instalado") && t.contains("Nenhum mundo"), "status installed: " + t);
        t = WorldInfo.summary(WorldInfo.parse(DRY));
        expect(t.contains("passou em todas") && t.contains("1 aviso"), "dry run: " + t);
        t = WorldInfo.summary(WorldInfo.parse(INSTALLED));
        expect(t.startsWith("Mundo realms instalado") && t.contains("desligado"), "installed: " + t);
        // O988: the base global events off (also on a world installed already), a failure of that step said plainly
        expect("off".equals(WorldInfo.parse(INSTALLED).scripts), "world_scripts read");
        t = WorldInfo.summary(WorldInfo.parse("world_install=nothing\nworld=realms\nworld_scripts=off\nserver=stopped\n"));
        expect(t.contains("já está instalado") && t.contains("Eventos do mapa base desligados"), "nothing, events off: " + t);
        t = WorldInfo.summary(WorldInfo.parse("world_install=installed\nworld=realms\nworld_scripts=failed\nserver=stopped\n"));
        expect(t.contains("NÃO foram desligados") && t.contains("Instalar mundo de novo"), "events step failed: " + t);
        t = WorldInfo.summary(WorldInfo.parse("world_install=dry-run\nworld=realms\nworld_scripts=failed\n"));
        expect(t.contains("eventos do mapa base falhou"), "events dry run failed: " + t);
        t = WorldInfo.summary(WorldInfo.parse("world_revert=reverted\nworld_scripts=failed\nserver=started\n"));
        expect(t.startsWith("O servidor voltou") && t.contains("NÃO voltaram"), "revert, events not back: " + t);
        WorldInfo.Result r = WorldInfo.parse(REFUSED);
        t = WorldInfo.summary(r);
        expect(r.refusal.startsWith("map tile audit") && t.startsWith("Recusado (map tile audit") && !t.contains("NÃO"),
                "refused: " + t);
        t = WorldInfo.summary(WorldInfo.parse(REVERTED));
        expect(t.startsWith("O servidor voltou") && t.contains("NÃO ligou"), "reverted: " + t);
        expect(WorldInfo.parse("chaos-ctl: world-install NAME [--write]\n") == null, "a chaos-ctl refusal");
        expect(WorldInfo.summary(null).contains("não respondeu"), "no answer");
        expect("world-install realms".equals(WorldInfo.install(" realms ", false))
                && "world-install realms --write".equals(WorldInfo.install("realms", true)), "install command");
        expect(WorldInfo.install("../x", false) == null && WorldInfo.install("a b", false) == null
                && WorldInfo.install("", true) == null && WorldInfo.install("$(id)", true) == null, "bad names");
        expect("world-fetch campanha".equals(WorldInfo.fetch(" campanha ")) && WorldInfo.fetch("../x") == null
                && WorldInfo.fetch("") == null && WorldInfo.fetch("$(id)") == null, "fetch command");
        expect(WorldInfo.STATUS.equals("world-status") && WorldInfo.REVERT.equals("world-revert --write"), "the commands");
        System.out.println(count + " checks, " + fails + " failed");
        if (fails > 0) {
            System.exit(1);
        }
    }
}
