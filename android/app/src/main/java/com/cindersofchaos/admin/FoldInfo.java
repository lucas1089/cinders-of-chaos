package com.cindersofchaos.admin;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * The compact layout (O798), the pure part: the sections of Comandos > Ações rápidas, which card goes where, the search
 * (pt-BR, accent and case blind), the key a card's open / closed state is kept under, and the one line a closed card
 * shows. No Android class here: FoldInfoTest runs it on a plain JVM.
 */
final class FoldInfo {
    private FoldInfo() {
    }

    /** The chip that shows every section. */
    static final String ALL = "todas";
    static final String ALL_TITLE = "Todas";

    /** Section id and title, in the order of the chip row and of the list. */
    static final String[][] SECTIONS = {
        {"servidor", "Servidor"},
        {"jogadores", "Jogadores"},
        {"testers", "Testers e bots"},
        {"mapa", "Mapa e conteúdo"},
        {"cliente", "Cliente e site"},
        {"integracoes", "Discord e pagamentos"},
        {"sistema", "Sistema (VPS)"},
    };

    /** Where an unknown card title lands. */
    static final String FALLBACK = "sistema";

    /** Card title (as the card's heading reads) to section id. */
    static final Map<String, String> SECTION_OF = new LinkedHashMap<>();

    static {
        String[][] rows = {
            {"Versão do servidor", "servidor"},
            {"Login", "servidor"},
            {"Taxa de XP", "servidor"},
            {"Modo beta (testes)", "servidor"},
            {"Recarregar uma tabela", "servidor"},
            {"Conferir lançamento", "servidor"},
            {"Aviso para todos", "jogadores"},
            {"Expulsar um personagem", "jogadores"},
            {"Assistir jogador", "jogadores"},
            {"Contas", "jogadores"},
            {"Mini-eventos", "jogadores"},
            {"Testers", "testers"},
            {"Bots de jornada", "testers"},
            {"Mapa dos bots", "testers"},
            {"Detecção de bots", "testers"},
            {"Mapas pedidos", "mapa"},
            {"Casas do mapa", "mapa"},
            {"Itens das casas", "mapa"},
            {"Mapa revelado (beta)", "mapa"},
            {"Mapa do site", "mapa"},
            {"Mundo gerado", "mapa"},
            {"Dados de spawn", "mapa"},
            {"Guerra dos Reinos", "mapa"},
            {"Par do cliente", "cliente"},
            {"Chave das sprites", "cliente"},
            {"Site e update do client", "cliente"},
            {"Downloads no R2", "cliente"},
            {"Serviços da tela de login (Rust)", "cliente"},
            {"Discord (anúncios do jogo)", "integracoes"},
            {"Bot do Discord (bugs e patch notes)", "integracoes"},
            {"Ember, a IA do canal Help", "integracoes"},
            {"Pagamentos (doações)", "integracoes"},
            {"Login com Google e Discord", "integracoes"},
            {"Saúde e espaço", "sistema"},
            {"Failsafe (volta sozinho)", "sistema"},
            {"Ids largos de magia", "sistema"},
            {"VPS", "sistema"},
            {"Serviços", "sistema"},
            {"Servidor como usuário chaos", "sistema"},
            {"Túnel Cloudflare", "sistema"},
            {"Site pela Cloudflare", "sistema"},
        };
        for (String[] r : rows) {
            SECTION_OF.put(r[0], r[1]);
        }
    }

    /** The section id of a card title; unknown titles go to {@link #FALLBACK}. */
    static String section(String title) {
        String s = SECTION_OF.get(title == null ? "" : title.trim());
        return s == null ? FALLBACK : s;
    }

    static boolean known(String title) {
        return SECTION_OF.containsKey(title == null ? "" : title.trim());
    }

    /** The title of a section id ("Todas" for {@link #ALL}), or "" when unknown. */
    static String sectionTitle(String id) {
        if (ALL.equals(id)) {
            return ALL_TITLE;
        }
        for (String[] s : SECTIONS) {
            if (s[0].equals(id)) {
                return s[1];
            }
        }
        return "";
    }

    /** The section ids in order. */
    static List<String> sectionIds() {
        List<String> out = new ArrayList<>();
        for (String[] s : SECTIONS) {
            out.add(s[0]);
        }
        return out;
    }

    /** Lower case, no accents, single spaces: "Detecção  de BOTS" -> "deteccao de bots". */
    static String norm(String s) {
        if (s == null) {
            return "";
        }
        String d = Normalizer.normalize(s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "");
        return d.toLowerCase(Locale.ROOT).replaceAll("\\s+", " ").trim();
    }

    /** Every word of the query is somewhere in the text (accent and case blind); an empty query matches all. */
    static boolean matches(String query, String text) {
        String q = norm(query);
        if (q.isEmpty()) {
            return true;
        }
        String t = norm(text);
        for (String w : q.split(" ")) {
            if (!t.contains(w)) {
                return false;
            }
        }
        return true;
    }

    /**
     * Whether a card shows: a search looks in every section (the chip only picks a section while the field is empty),
     * otherwise the chosen chip decides.
     */
    static boolean visible(String cardSection, String chosen, String query, String text) {
        if (!norm(query).isEmpty()) {
            return matches(query, text);
        }
        return chosen == null || ALL.equals(chosen) || chosen.equals(cardSection);
    }

    /** The preference key of a card's open state: "fold.comandos.deteccao_de_bots". */
    static String key(String tab, String title) {
        String slug = norm(title).replaceAll("[^a-z0-9]+", "_").replaceAll("^_+|_+$", "");
        return "fold." + norm(tab).replaceAll("[^a-z0-9]+", "_") + "." + (slug.isEmpty() ? "card" : slug);
    }

    /** The stored value ("1" open, "0" closed) or the card's default when nothing is stored. */
    static boolean opened(String stored, boolean def) {
        if ("1".equals(stored)) {
            return true;
        }
        if ("0".equals(stored)) {
            return false;
        }
        return def;
    }

    static String store(boolean open) {
        return open ? "1" : "0";
    }

    static final int SUMMARY_MAX = 64;

    /**
     * The one line under a closed card's title: the first non-empty line of its status text, "" for the prompts that
     * only say which button to tap ("Toque em Ver..."), cut to {@link #SUMMARY_MAX} letters.
     */
    static String summary(String raw) {
        if (raw == null) {
            return "";
        }
        String line = "";
        for (String l : raw.split("\n")) {
            if (!l.trim().isEmpty()) {
                line = l.trim().replaceAll("\\s+", " ");
                break;
            }
        }
        String n = norm(line);
        if (n.startsWith("toque em") || n.startsWith("toque para") || n.startsWith("puxe para")) {
            return "";
        }
        // "Modo fechado (bots entre si): toque em Status." and the like: a label with only a prompt after it
        int colon = line.indexOf(':');
        if (colon > 0 && norm(line.substring(colon + 1)).startsWith("toque em")) {
            return "";
        }
        if (line.length() > SUMMARY_MAX) {
            line = line.substring(0, SUMMARY_MAX - 1).trim() + "…";
        }
        return line;
    }

    /** "Testers" card: the closed line from a testers status reply (running, how many, online, counted). */
    static String testersSummary(String raw) {
        Map<String, String> kv = new LinkedHashMap<>();
        if (raw != null) {
            for (String line : raw.split("\n")) {
                int eq = line.indexOf('=');
                if (eq > 0) {
                    kv.put(line.substring(0, eq).trim(), line.substring(eq + 1).trim());
                }
            }
        }
        if (!kv.containsKey("running")) {
            return "";
        }
        StringBuilder s = new StringBuilder("yes".equals(kv.get("running")) ? "Rodando" : "Parados");
        String bots = kv.getOrDefault("bots", "");
        if ("yes".equals(kv.get("running")) && !bots.isEmpty() && !bots.equals("0")) {
            s.append(" · ").append(bots).append(" testers");
        }
        String online = kv.getOrDefault("online", "");
        if (!online.isEmpty()) {
            s.append(" · ").append(online).append(" online");
        }
        if ("on".equals(kv.get("counted"))) {
            s.append(" · contam como jogadores");
        }
        return summary(s.toString());
    }
}
