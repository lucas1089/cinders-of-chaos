package com.cindersofchaos.admin;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Mundo gerado (O963): the reading of chaos-ctl.sh world-status / world-install NAME [--write] / world-revert [--write]
 * (server/tools/install_world.py). The commands print key=value lines (world=, map=, worlds_dir=, available=NAME,
 * world_install=dry-run|installed|nothing|refused, world_revert=dry-run|reverted|refused,
 * world_scripts=dry-run|off|on|failed (O988: the base global events that name base map positions, off on the world, on
 * again after a revert), server=stopped|started|start-failed|left-stopped) and then the tools' lines (REFUSED ...,
 * WARNING ...). The one-line
 * summary in Portuguese. Pure Java, tested by WorldInfoTest on a plain JVM. server/README.md "Installing a generated world
 * (new map phase 1) (O963)".
 */
final class WorldInfo {
    static final String STATUS = "world-status";
    static final String REVERT_DRY = "world-revert";
    static final String REVERT = "world-revert --write";
    private static final Pattern NAME = Pattern.compile("^[A-Za-z0-9_][A-Za-z0-9._-]{0,63}$");

    private WorldInfo() {
    }

    /** The command for a world folder name, or null for a name chaos-ctl would refuse. */
    static String install(String name, boolean write) {
        if (name == null || !NAME.matcher(name.trim()).matches()) {
            return null;
        }
        return "world-install " + name.trim() + (write ? " --write" : "");
    }

    /** world-fetch NAME: the world folder from the release world-NAME of the private repository, or null for a bad name. */
    static String fetch(String name) {
        if (name == null || !NAME.matcher(name.trim()).matches()) {
            return null;
        }
        return "world-fetch " + name.trim();
    }

    /** What one run said. */
    static final class Result {
        final String install;
        final String revert;
        final String world;
        final String map;
        final List<String> available;
        final String server;
        final String scripts;
        final String refusal;
        final int warnings;

        Result(String install, String revert, String world, String map, List<String> available, String server,
               String scripts, String refusal, int warnings) {
            this.install = install;
            this.revert = revert;
            this.world = world;
            this.map = map;
            this.available = available;
            this.server = server;
            this.scripts = scripts;
            this.refusal = refusal;
            this.warnings = warnings;
        }
    }

    private static String value(String out, String key) {
        Matcher m = Pattern.compile("(?m)^" + key + "=(.*)$").matcher(out);
        return m.find() ? m.group(1).trim() : "";
    }

    private static boolean has(String out, String key) {
        return Pattern.compile("(?m)^" + key + "=").matcher(out).find();
    }

    /** The run in the output, or null when it has none of the keys (a refusal of chaos-ctl, an ssh error). */
    static Result parse(String out) {
        if (out == null || !(has(out, "world_install") || has(out, "world_revert") || has(out, "worlds_dir"))) {
            return null;
        }
        List<String> avail = new ArrayList<>();
        Matcher a = Pattern.compile("(?m)^available=(\\S+)$").matcher(out);
        while (a.find()) {
            avail.add(a.group(1));
        }
        Matcher r = Pattern.compile("(?m)^REFUSED (.*)$").matcher(out);
        String refusal = r.find() ? r.group(1).trim() : "";
        int warns = 0;
        Matcher w = Pattern.compile("(?m)^WARNING").matcher(out);
        while (w.find()) {
            warns++;
        }
        return new Result(value(out, "world_install"), value(out, "world_revert"), value(out, "world"), value(out, "map"),
                avail, value(out, "server"), value(out, "world_scripts"), refusal, warns);
    }

    private static String warn(Result r) {
        return r.warnings == 0 ? "" : " " + r.warnings + (r.warnings == 1 ? " aviso" : " avisos") + ": veja os detalhes.";
    }

    /** One sentence in Portuguese. */
    static String summary(Result r) {
        if (r == null) {
            return "O comando do mundo não respondeu. Veja os detalhes.";
        }
        String start = "start-failed".equals(r.server)
                ? " O servidor NÃO ligou de novo: ligue em Painel > Servidor > Ligar." : "";
        String why = r.refusal.isEmpty() ? "" : " (" + r.refusal + ")";
        boolean failed = "failed".equals(r.scripts);
        if (!r.install.isEmpty()) {
            if (failed && !"refused".equals(r.install)) {
                return "dry-run".equals(r.install)
                        ? "A conferência dos eventos do mapa base falhou. Veja os detalhes."
                        : "Mundo " + r.world + " instalado, mas os eventos do mapa base NÃO foram desligados. Veja os "
                        + "detalhes e toque em Instalar mundo de novo." + start;
            }
            switch (r.install) {
                case "dry-run":
                    return "O mundo " + r.world + " passou em todas as conferências. Nada foi gravado." + warn(r);
                case "nothing":
                    return "O mundo " + r.world + " já está instalado"
                            + ("off".equals(r.scripts) ? ". Eventos do mapa base desligados." : ": nada a fazer.") + warn(r);
                case "installed":
                    return "Mundo " + r.world + " instalado e eventos do mapa base desligados. O servidor ficou "
                            + "desligado: rode Itens das casas e, pelo shell da VPS, o wipe antes de ligar." + warn(r);
                case "refused":
                    return "Recusado" + why + ": nada mudou." + start;
                default:
                    return "Resposta desconhecida da instalação do mundo: " + r.install + ".";
            }
        }
        if (!r.revert.isEmpty()) {
            switch (r.revert) {
                case "dry-run":
                    return "Voltar ao mapa anterior: dá para fazer. Nada foi gravado.";
                case "reverted":
                    return "O servidor voltou ao mapa anterior; os arquivos do mundo ficam."
                            + (failed ? " Os eventos do mapa base NÃO voltaram: veja os detalhes." : "") + start;
                case "refused":
                    return "Recusado" + why + ": nada mudou." + start;
                default:
                    return "Resposta desconhecida da volta ao mapa anterior: " + r.revert + ".";
            }
        }
        String now = r.world.isEmpty() ? "Mapa base (" + r.map + "), nenhum mundo gerado instalado."
                : "Mundo gerado " + r.world + " instalado (mapName " + r.map + ").";
        String list = r.available.isEmpty() ? " Nenhum mundo na pasta de mundos."
                : " Na pasta: " + String.join(", ", r.available) + ".";
        return now + list;
    }
}
