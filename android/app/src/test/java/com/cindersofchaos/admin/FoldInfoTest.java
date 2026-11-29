package com.cindersofchaos.admin;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Plain-JVM check of FoldInfo, the compact layout of O798 (no JUnit needed), run from the repository root:
 * javac -d out android/app/src/main/java/com/cindersofchaos/admin/FoldInfo.java
 * android/app/src/test/java/com/cindersofchaos/admin/FoldInfoTest.java && java -cp out com.cindersofchaos.admin.FoldInfoTest
 * It also reads the card titles of Comandos > Ações rápidas from CommandsTab.java, SpectateCard.java and
 * LaunchCheckCard.java: every card has a section and no section row names a card that is gone.
 */
public final class FoldInfoTest {
    private static int fails = 0;
    private static int count = 0;

    private static void expect(boolean ok, String what) {
        count++;
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    private static final String SRC = "android/app/src/main/java/com/cindersofchaos/admin/";

    private static List<String> titles(String file) throws Exception {
        Path p = Paths.get(SRC + file);
        String src = new String(Files.readAllBytes(p), StandardCharsets.UTF_8);
        List<String> out = new ArrayList<>();
        Matcher m = Pattern.compile("titledCard\\(\"([^\"]+)\"\\)").matcher(src);
        while (m.find()) {
            out.add(m.group(1));
        }
        return out;
    }

    public static void main(String[] args) throws Exception {
        // normalising and the search
        expect(FoldInfo.norm("Detecção  de BOTS").equals("deteccao de bots"), "norm drops accents, case, double spaces");
        expect(FoldInfo.norm(null).isEmpty(), "norm null");
        expect(FoldInfo.matches("", "anything"), "empty query matches");
        expect(FoldInfo.matches("testers", "Testers  Iniciar Parar"), "plain word");
        expect(FoldInfo.matches("deteccao", "Detecção de bots"), "accent-blind one way");
        expect(FoldInfo.matches("Saúde", "saude e espaco"), "accent-blind the other way");
        expect(FoldInfo.matches("xp reiniciar", "Taxa de XP Gravar e reiniciar"), "every word, any order");
        expect(!FoldInfo.matches("xp pagamento", "Taxa de XP Gravar e reiniciar"), "a missing word fails");
        expect(FoldInfo.matches("  TESTERS ", "Testers"), "query trimmed");

        // sections
        expect(FoldInfo.section("Testers").equals("testers"), "Testers in Testers e bots");
        expect(FoldInfo.section("Pagamentos (doações)").equals("integracoes"), "payments with Discord");
        expect(FoldInfo.section("Algo novo").equals(FoldInfo.FALLBACK), "unknown title to the fallback");
        expect(FoldInfo.sectionTitle("testers").equals("Testers e bots"), "section title");
        expect(FoldInfo.sectionTitle(FoldInfo.ALL).equals("Todas"), "all title");
        expect(FoldInfo.sectionTitle("nope").isEmpty(), "unknown section title");
        Set<String> ids = new LinkedHashSet<>(FoldInfo.sectionIds());
        expect(ids.size() == FoldInfo.SECTIONS.length, "section ids unique");
        expect(ids.contains(FoldInfo.FALLBACK), "fallback is a section");
        for (String s : FoldInfo.SECTION_OF.values()) {
            expect(ids.contains(s), "row names a real section: " + s);
        }
        for (String id : ids) {
            expect(FoldInfo.SECTION_OF.containsValue(id), "section has a card: " + id);
        }

        // visibility: chip or search
        expect(FoldInfo.visible("testers", FoldInfo.ALL, "", "Testers"), "all shows every card");
        expect(FoldInfo.visible("testers", "testers", "", "Testers"), "chip of its section");
        expect(!FoldInfo.visible("servidor", "testers", "", "Login"), "chip of another section hides");
        expect(FoldInfo.visible("testers", "servidor", "testers", "Testers Iniciar"), "search ignores the chip");
        expect(!FoldInfo.visible("servidor", FoldInfo.ALL, "testers", "Login Abrir login Fechar login"), "search hides a miss");
        expect(FoldInfo.visible("servidor", null, "", "Login"), "no chip is all");

        // state keys and values
        expect(FoldInfo.key("comandos", "Detecção de bots").equals("fold.comandos.deteccao_de_bots"), "key slug");
        expect(FoldInfo.key("painel", "Modo beta (testes)").equals("fold.painel.modo_beta_testes"), "key strips brackets");
        expect(FoldInfo.key("comandos", "!!").equals("fold.comandos.card"), "empty slug");
        expect(!FoldInfo.key("comandos", "Serviços").equals(FoldInfo.key("comandos", "Serviços da tela de login (Rust)")),
                "keys differ");
        expect(FoldInfo.opened("1", false) && !FoldInfo.opened("0", true), "stored wins");
        expect(FoldInfo.opened("", true) && !FoldInfo.opened(null, false), "default when nothing stored");
        expect(FoldInfo.store(true).equals("1") && FoldInfo.store(false).equals("0"), "store values");

        // the closed line
        expect(FoldInfo.summary("Toque em Ver para ler o config.lua.").isEmpty(), "prompt is no summary");
        expect(FoldInfo.summary("Puxe para baixo para atualizar.").isEmpty(), "pull prompt is no summary");
        expect(FoldInfo.summary("Modo fechado (bots entre si): toque em Status.").isEmpty(), "label + prompt");
        expect(FoldInfo.summary("Agora: x10  ·  rateExp 1").equals("Agora: x10 · rateExp 1"), "first line, spaces");
        expect(FoldInfo.summary("\n\nAtivo\nmais").equals("Ativo"), "first non-empty line");
        String longLine = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt";
        String cut = FoldInfo.summary(longLine);
        expect(cut.length() <= FoldInfo.SUMMARY_MAX && cut.endsWith("…"), "cut long line: " + cut);
        expect(FoldInfo.summary(null).isEmpty(), "null summary");

        // testers status
        String run = "running=yes\nbots=100\nminutes=60\nonline=37\ncounted=on\n";
        expect(FoldInfo.testersSummary(run).equals("Rodando · 100 testers · 37 online · contam como jogadores"),
                "testers running: " + FoldInfo.testersSummary(run));
        expect(FoldInfo.testersSummary("running=no\nbots=0\nonline=0\ncounted=off").equals("Parados · 0 online"),
                "testers stopped: " + FoldInfo.testersSummary("running=no\nbots=0\nonline=0\ncounted=off"));
        expect(FoldInfo.testersSummary("garbage").isEmpty(), "testers garbage");

        // every quick card of the sources has a section, and every section row is a card of the sources
        List<String> quick = new ArrayList<>(titles("CommandsTab.java"));
        quick.remove("Painel de admin do jogo"); // the head of Painel do jogo, not a quick card
        quick.addAll(titles("SpectateCard.java"));
        quick.addAll(titles("LaunchCheckCard.java"));
        expect(quick.size() >= 20, "found the quick cards: " + quick.size());
        for (String t : quick) {
            expect(FoldInfo.known(t), "quick card has a section: " + t);
        }
        for (String t : FoldInfo.SECTION_OF.keySet()) {
            expect(quick.contains(t), "section row is a card of the sources: " + t);
        }

        System.out.println(fails == 0 ? "FoldInfoTest: " + count + " checks passed" : "FoldInfoTest: " + fails + " of "
                + count + " failed");
        System.exit(fails == 0 ? 0 : 1);
    }
}
