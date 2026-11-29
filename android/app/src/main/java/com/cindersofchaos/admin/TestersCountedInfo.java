package com.cindersofchaos.admin;

/**
 * Comandos > Ações rápidas > Testers > Contar como jogadores (O797): the reading of chaos-ctl.sh testers counted status
 * (counted=on|off, counted_until, counted_left_min) and its line in Portuguese. While the switch is on the tester bots count as
 * players online (status protocol, site, the app); the players record, the waiting list and the metrics never count them. The
 * switch ends by itself. Pure Java, tested by TestersCountedInfoTest on a plain JVM. server/README.md "Tester bots".
 */
final class TestersCountedInfo {
    /** null: the output had no counted= line (a refusal, an ssh error, a server without O797). */
    final Boolean on;
    final int leftMin;
    final String until;

    private TestersCountedInfo(Boolean on, int leftMin, String until) {
        this.on = on;
        this.leftMin = leftMin;
        this.until = until;
    }

    static TestersCountedInfo parse(String out) {
        Boolean on = null;
        int left = 0;
        String until = "";
        if (out != null) {
            for (String line : out.split("\n")) {
                String l = line.trim();
                if (l.equals("counted=on")) {
                    on = Boolean.TRUE;
                } else if (l.equals("counted=off")) {
                    on = Boolean.FALSE;
                } else if (l.startsWith("counted_left_min=")) {
                    try {
                        left = Math.max(0, Integer.parseInt(l.substring(17).trim()));
                    } catch (NumberFormatException e) {
                        left = 0;
                    }
                } else if (l.startsWith("counted_until=")) {
                    until = l.substring(14).trim();
                }
            }
        }
        return new TestersCountedInfo(on, on == Boolean.TRUE ? left : 0, on == Boolean.TRUE ? until : "");
    }

    /** "3 h 20 min", "45 min", "4 h" */
    static String left(int minutes) {
        int h = Math.max(0, minutes) / 60, m = Math.max(0, minutes) % 60;
        if (h == 0) {
            return m + " min";
        }
        return m == 0 ? h + " h" : h + " h " + m + " min";
    }

    /** The card's line. */
    String summary() {
        if (on == null) {
            return "Contar como jogadores: ? (o servidor não respondeu; atualize o servidor se o comando não existe)";
        }
        if (!on) {
            return "Contar como jogadores: desligado (os testers não contam como jogadores online)";
        }
        return "Contar como jogadores: LIGADO, faltam " + left(leftMin) + (until.isEmpty() ? "" : " (até " + until + ")")
                + ". Desliga sozinho no fim.";
    }
}
