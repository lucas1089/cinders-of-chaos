package com.cindersofchaos.admin;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * The card "Login com Google e Discord" (O903) in Portuguese: the checks of chaos-ctl.sh oauth-set (so a typo is told
 * on the phone before anything is sent), the stdin line oauth-set reads and the reading of oauth-status. Pure Java,
 * no Android classes. A client secret never leaves the phone except on the stdin of oauth-set; oauth-status never
 * sends one back.
 */
final class OAuthInfo {
    static final String GOOGLE_ID = "CHAOS_OAUTH_GOOGLE_CLIENT_ID";
    static final String GOOGLE_SECRET = "CHAOS_OAUTH_GOOGLE_CLIENT_SECRET";
    static final String DISCORD_ID = "CHAOS_OAUTH_DISCORD_CLIENT_ID";
    static final String DISCORD_SECRET = "CHAOS_OAUTH_DISCORD_CLIENT_SECRET";
    static final String SITE = "CHAOS_OAUTH_SITE_URL";

    private static final Map<String, Pattern> CHECK = new LinkedHashMap<>();

    static {
        // the same patterns as oauth_value_ok in chaos-ctl.sh
        CHECK.put(GOOGLE_ID, Pattern.compile("^[0-9]{4,30}-[a-z0-9]{8,64}\\.apps\\.googleusercontent\\.com$"));
        CHECK.put(GOOGLE_SECRET, Pattern.compile("^[A-Za-z0-9_-]{20,100}$"));
        CHECK.put(DISCORD_ID, Pattern.compile("^[0-9]{15,22}$"));
        CHECK.put(DISCORD_SECRET, Pattern.compile("^[A-Za-z0-9_-]{24,64}$"));
        CHECK.put(SITE, Pattern.compile(
                "^https://[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]{0,200})?$"));
    }

    private OAuthInfo() {
    }

    static boolean known(String name) {
        return CHECK.containsKey(name);
    }

    static boolean secret(String name) {
        return GOOGLE_SECRET.equals(name) || DISCORD_SECRET.equals(name);
    }

    /** The value as oauth-set accepts it (an empty value is only fine in a pair that empties the provider). */
    static boolean valid(String name, String value) {
        Pattern p = CHECK.get(name);
        return p != null && value != null && p.matcher(value).matches();
    }

    /** The site address: https, or empty (then the site settings' address is used). */
    static boolean validSite(String value) {
        return value != null && (value.isEmpty() || valid(SITE, value.endsWith("/") ? value.substring(0, value.length() - 1) : value));
    }

    /** What the field says when the value is refused. */
    static String hint(String name) {
        switch (name) {
            case GOOGLE_ID:
                return "Termina em .apps.googleusercontent.com (Google Cloud > Credenciais > ID do cliente).";
            case DISCORD_ID:
                return "Só números (Discord Developer Portal > OAuth2 > Client ID).";
            case SITE:
                return "Precisa começar com https:// (ex.: https://seu-site.com).";
            default:
                return "Não parece esse valor. Copie de novo do painel.";
        }
    }

    /**
     * The stdin line of "oauth-set PROVIDER" for an id and a secret: "ID SECRET", "" when both are empty (it empties the
     * provider), null when only one is given or one is refused.
     */
    static String payload(String provider, String id, String secret) {
        String i = id == null ? "" : id.trim();
        String s = secret == null ? "" : secret.trim();
        if (i.isEmpty() && s.isEmpty()) {
            return "";
        }
        String up = "google".equals(provider) ? "GOOGLE" : "discord".equals(provider) ? "DISCORD" : null;
        if (up == null || !valid("CHAOS_OAUTH_" + up + "_CLIENT_ID", i) || !valid("CHAOS_OAUTH_" + up + "_CLIENT_SECRET", s)) {
            return null;
        }
        return i + " " + s;
    }

    /** The key=value lines of oauth-status. */
    static Map<String, String> parse(String out) {
        Map<String, String> kv = new LinkedHashMap<>();
        for (String line : (out == null ? "" : out).split("\n")) {
            int eq = line.indexOf('=');
            if (eq > 0) {
                kv.putIfAbsent(line.substring(0, eq).trim(), line.substring(eq + 1).trim());
            }
        }
        return kv;
    }

    /** What the card says about oauth-status. */
    static String summary(String out) {
        Map<String, String> kv = parse(out);
        if (kv.isEmpty()) {
            return "Toque em Estado.";
        }
        StringBuilder s = new StringBuilder();
        s.append("Google: ").append(state(kv, "google")).append(". Discord: ").append(state(kv, "discord")).append('.');
        if (kv.getOrDefault("redirect_uri", "").isEmpty()) {
            s.append(" Falta o endereço do site: salve-o abaixo.");
        }
        if ("no".equals(kv.get("site_installed"))) {
            s.append(" O site ainda não tem a página de login: atualize o site (Cliente e site).");
        }
        if ("no".equals(kv.get("env_ok")) && !"missing".equals(kv.get("env_file"))) {
            s.append(" O arquivo não está em 640 root:www-data: qualquer Salvar corrige.");
        }
        return s.toString();
    }

    private static String state(Map<String, String> kv, String p) {
        if ("on".equals(kv.get(p))) {
            return "ligado";
        }
        boolean id = "yes".equals(kv.get("set_" + p + "_id"));
        boolean sec = "yes".equals(kv.get("set_" + p + "_secret"));
        return id || sec ? "incompleto (falta " + (id ? "o Client Secret" : "o Client ID") + ")" : "desligado";
    }

    /** The one address to paste in both consoles, "" when the site has no address. */
    static String redirect(String out) {
        return parse(out).getOrDefault("redirect_uri", "");
    }

    /** Google's "authorized JavaScript origin", "" when unknown. */
    static String origin(String out) {
        String o = parse(out).getOrDefault("google_origin", "");
        return o.startsWith("https://") ? o : "";
    }

    /** What oauth-test said, in one line per provider. */
    static String testSummary(String out) {
        Map<String, String> kv = parse(out);
        StringBuilder s = new StringBuilder();
        for (String p : new String[] {"google", "discord", "site"}) {
            String v = kv.get(p);
            if (v == null || v.equals("not-configured")) {
                continue;
            }
            String name = p.equals("site") ? "Site" : p.equals("google") ? "Google" : "Discord";
            boolean ok = v.contains("ok") && !v.contains("fail");
            s.append(s.length() == 0 ? "" : " ").append(name).append(ok ? ": certo." : ": ERRO (" + v + ").");
        }
        return s.length() == 0 ? "Sem provedor com chaves." : s.toString();
    }
}
