package com.cindersofchaos.admin;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Guerra dos Reinos (O864): the reading of chaos-ctl.sh realmwar-swap [--write] (the weekly Frontier swap,
 * server/tools/install_realm_frontier.py --swap). The command prints key=value lines (realmwar_swap=off|skipped|dry-run|
 * written|nothing|refused, zones=, map=, backup=, server=started|start-failed) and then the tool's own lines (one per zone,
 * "refused: ..."). It exits 1 when the war is off or on a refusal, so the lines are read whatever the exit code was. The
 * one-line summary in Portuguese. Pure Java, tested by RealmSwapInfoTest on a plain JVM. server/README.md "Realm War (O864)".
 */
final class RealmSwapInfo {
    static final String DRY_RUN = "realmwar-swap";
    static final String WRITE = "realmwar-swap --write";
    private static final Pattern REFUSED = Pattern.compile("(?m)^refused: (.*)$");

    private RealmSwapInfo() {
    }

    /** What one run said. */
    static final class Result {
        final String state;
        final int zones;
        final String backup;
        final String server;
        final String refusal;

        Result(String state, int zones, String backup, String server, String refusal) {
            this.state = state;
            this.zones = zones;
            this.backup = backup;
            this.server = server;
            this.refusal = refusal;
        }
    }

    private static String value(String out, String key) {
        Matcher m = Pattern.compile("(?m)^" + key + "=(.*)$").matcher(out);
        return m.find() ? m.group(1).trim() : "";
    }

    /** The run in the command's output, or null when it has no realmwar_swap line (a refusal of chaos-ctl, ssh). */
    static Result parse(String out) {
        if (out == null) {
            return null;
        }
        String state = value(out, "realmwar_swap");
        if (state.isEmpty()) {
            return null;
        }
        int zones = 0;
        try {
            zones = Integer.parseInt(value(out, "zones"));
        } catch (NumberFormatException e) {
            zones = 0;
        }
        Matcher r = REFUSED.matcher(out);
        return new Result(state, zones, value(out, "backup"), value(out, "server"), r.find() ? r.group(1).trim() : "");
    }

    private static String zones(int n) {
        return n == 1 ? "1 zona" : n + " zonas";
    }

    /** One sentence in Portuguese. */
    static String summary(Result r) {
        if (r == null) {
            return "A troca da Fronteira não respondeu. Veja os detalhes.";
        }
        String start = "start-failed".equals(r.server)
                ? " O servidor NÃO ligou de novo: ligue em Painel > Servidor > Ligar." : "";
        switch (r.state) {
            case "off":
                return "A Guerra dos Reinos está desligada (realmwar_config.lua enabled = false): nada foi feito.";
            case "skipped":
                return "O par do cliente instalado ainda não tem a arte da Fronteira (par 98): nada foi feito.";
            case "dry-run":
                return "Simulação: " + zones(r.zones) + " da Fronteira trocariam de lado. Nada foi gravado.";
            case "nothing":
                return "Nenhuma zona da Fronteira mudou de dono: nada a trocar, o servidor continuou ligado.";
            case "written":
                return "Trocado: " + (r.zones == 1 ? "1 zona gravada" : r.zones + " zonas gravadas") + " no mapa. Cópia do mapa antes: " + r.backup + "." + start;
            case "refused":
                return "A troca recusou" + (r.refusal.isEmpty() ? "" : " (" + r.refusal + ")")
                        + ": o mapa ficou como estava." + start;
            default:
                return "Resposta desconhecida da troca da Fronteira: " + r.state + ".";
        }
    }
}
