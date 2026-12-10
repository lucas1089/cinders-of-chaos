package com.cindersofchaos.admin;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Itens das casas (O950): the reading of chaos-ctl.sh house-store-check [--rescue [--write]] (server/tools/house_store_check.py).
 * The command prints key=value lines (house_store=clean|orphans|rescue-plan|rescued|refused, rows=, orphans=,
 * orphan_items=, owners=, rescue_rows=, rescue_items=, server=started|start-failed|left-stopped, reason=) and one ORPHAN
 * line per row the map lost. The one-line summary in Portuguese. Pure Java, tested by HouseStoreInfoTest on a plain JVM.
 * server/README.md "House item store check (O950)".
 */
final class HouseStoreInfo {
    static final String CHECK = "house-store-check";
    static final String PLAN = "house-store-check --rescue";
    static final String RESCUE = "house-store-check --rescue --write";
    private static final Pattern ORPHAN = Pattern.compile("(?m)^ORPHAN .*$");

    private HouseStoreInfo() {
    }

    /** What one run said. */
    static final class Result {
        final String state;
        final int rows;
        final int orphans;
        final int items;
        final int owners;
        final int rescueRows;
        final int rescueItems;
        final String server;
        final String reason;
        final int lines;

        Result(String state, int rows, int orphans, int items, int owners, int rescueRows, int rescueItems, String server,
               String reason, int lines) {
            this.state = state;
            this.rows = rows;
            this.orphans = orphans;
            this.items = items;
            this.owners = owners;
            this.rescueRows = rescueRows;
            this.rescueItems = rescueItems;
            this.server = server;
            this.reason = reason;
            this.lines = lines;
        }
    }

    private static String value(String out, String key) {
        Matcher m = Pattern.compile("(?m)^" + key + "=(.*)$").matcher(out);
        return m.find() ? m.group(1).trim() : "";
    }

    private static int num(String out, String key) {
        String v = value(out, key);
        Matcher m = Pattern.compile("^(\\d{1,9})").matcher(v);
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    /** The run in the command's output, or null when it has no house_store line (a refusal of chaos-ctl, an ssh error). */
    static Result parse(String out) {
        if (out == null) {
            return null;
        }
        String state = value(out, "house_store");
        if (state.isEmpty()) {
            return null;
        }
        int lines = 0;
        Matcher m = ORPHAN.matcher(out);
        while (m.find()) {
            lines++;
        }
        return new Result(state, num(out, "rows"), num(out, "orphans"), num(out, "orphan_items"), num(out, "owners"),
                num(out, "rescue_rows"), num(out, "rescue_items"), value(out, "server"), value(out, "reason"), lines);
    }

    private static String plural(int n, String one, String many) {
        return n + " " + (n == 1 ? one : many);
    }

    /** One sentence in Portuguese. */
    static String summary(Result r) {
        if (r == null) {
            return "A conferência dos itens das casas não respondeu. Veja os detalhes.";
        }
        String start = "start-failed".equals(r.server)
                ? " O servidor NÃO ligou de novo: ligue em Painel > Servidor > Ligar." : "";
        String orphans = plural(r.orphans, "linha órfã", "linhas órfãs") + " (" + plural(r.items, "item", "itens") + ", "
                + plural(r.owners, "dono", "donos") + ")";
        switch (r.state) {
            case "clean":
                return "Itens das casas em dia: " + plural(r.rows, "linha", "linhas") + ", todas em casas do mapa." + start;
            case "orphans":
                return orphans + " apontam para casas ou tiles que o mapa não tem mais. Nada foi mudado: veja os detalhes e "
                        + "use Plano de resgate antes de ligar o servidor no mapa novo." + start;
            case "rescue-plan":
                return "Plano: " + plural(r.rescueRows, "linha vai", "linhas vão") + " para a caixa de correio do dono ("
                        + plural(r.rescueItems, "item", "itens") + ") de " + orphans + ". Nada foi gravado.";
            case "rescued":
                String left = r.orphans == 0 ? "" : " Ficam " + orphans + " para uma pessoa: veja os detalhes.";
                return "Resgatado: " + plural(r.rescueItems, "item foi", "itens foram") + " para a caixa de correio dos donos ("
                        + plural(r.rescueRows, "linha", "linhas") + ")." + left + start;
            case "refused":
                return "Recusado" + (r.reason.isEmpty() ? "" : " (" + r.reason + ")") + ": nada mudou." + start;
            default:
                return "Resposta desconhecida da conferência dos itens das casas: " + r.state + ".";
        }
    }
}
