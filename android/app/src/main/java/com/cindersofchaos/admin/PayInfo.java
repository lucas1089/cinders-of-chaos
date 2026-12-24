package com.cindersofchaos.admin;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * The donations card (Pagamentos, O413) in Portuguese: the settings of chaos-ctl.sh pay-set, the same checks of each
 * value (so a typo is told on the phone before anything is sent) and the reading of pay-status. Pure Java, no Android
 * classes. A secret never leaves the phone except on the stdin of pay-set; pay-status never sends one back.
 */
final class PayInfo {
    /** Text settings of pay-set -> label in the app, in the order of the card (the choices are buttons). */
    static final Map<String, String> FIELDS = new LinkedHashMap<>();

    static {
        FIELDS.put("CHAOS_MP_ACCESS_TOKEN", "Mercado Pago: Access Token (senha)");
        FIELDS.put("CHAOS_MP_WEBHOOK_SECRET", "Mercado Pago: assinatura secreta do webhook (senha)");
        FIELDS.put("CHAOS_PAYPAL_CLIENT_ID", "PayPal: Client ID");
        FIELDS.put("CHAOS_PAYPAL_CLIENT_SECRET", "PayPal: Secret (senha)");
        FIELDS.put("CHAOS_PAYPAL_WEBHOOK_ID", "PayPal: Webhook ID");
        FIELDS.put("CHAOS_PAY_SITE_URL", "Endereço do site (vazio: o do site.env)");
        FIELDS.put("CHAOS_PAY_PAYER_EMAIL", "E-mail para Pix sem e-mail da conta");
    }

    private static final Map<String, Pattern> CHECK = new LinkedHashMap<>();

    static {
        // the same patterns as pay_value_ok in chaos-ctl.sh
        CHECK.put("CHAOS_PAY_PIX_PROVIDER", Pattern.compile("^(mercadopago|off)$"));
        CHECK.put("CHAOS_PAY_PAYPAL_PROVIDER", Pattern.compile("^(paypal|off)$"));
        CHECK.put("CHAOS_PAY_SITE_URL", Pattern.compile(
                "^https://[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]{0,200})?$"));
        CHECK.put("CHAOS_PAY_PAYER_EMAIL", Pattern.compile(
                "^[A-Za-z0-9._%+{}-]{1,64}@[A-Za-z0-9-]{1,63}(\\.[A-Za-z0-9-]{1,63}){0,8}\\.[A-Za-z]{2,24}$"));
        CHECK.put("CHAOS_MP_ACCESS_TOKEN", Pattern.compile("^(APP_USR|TEST)-[A-Za-z0-9-]{20,250}$"));
        CHECK.put("CHAOS_MP_WEBHOOK_SECRET", Pattern.compile("^[A-Za-z0-9_-]{16,200}$"));
        CHECK.put("CHAOS_PAYPAL_CLIENT_ID", Pattern.compile("^[A-Za-z0-9_-]{20,200}$"));
        CHECK.put("CHAOS_PAYPAL_CLIENT_SECRET", Pattern.compile("^[A-Za-z0-9_-]{20,200}$"));
        CHECK.put("CHAOS_PAYPAL_WEBHOOK_ID", Pattern.compile("^[A-Za-z0-9]{8,40}$"));
        CHECK.put("CHAOS_PAYPAL_ENV", Pattern.compile("^(sandbox|live)$"));
        CHECK.put("CHAOS_PAYPAL_CATEGORY", Pattern.compile("^(DONATION|DIGITAL_GOODS)$"));
    }

    private PayInfo() {
    }

    /** Every name pay-set takes. */
    static boolean known(String name) {
        return CHECK.containsKey(name);
    }

    /** A password: a masked field, the window secure while it holds text. */
    static boolean secret(String name) {
        return name.equals("CHAOS_MP_ACCESS_TOKEN") || name.equals("CHAOS_MP_WEBHOOK_SECRET")
                || name.equals("CHAOS_PAYPAL_CLIENT_SECRET");
    }

    /** The value as pay-set accepts it; empty is fine (it empties the setting). */
    static boolean valid(String name, String value) {
        Pattern p = CHECK.get(name);
        return p != null && value != null && (value.isEmpty() || p.matcher(value).matches());
    }

    /** What the field says when the value is refused. */
    static String hint(String name) {
        switch (name) {
            case "CHAOS_MP_ACCESS_TOKEN":
                return "Começa com APP_USR- (produção) ou TEST- (teste).";
            case "CHAOS_PAY_SITE_URL":
                return "Precisa começar com https:// (ex.: https://seu-site.com).";
            case "CHAOS_PAY_PAYER_EMAIL":
                return "Um e-mail (pode ter {account}, ex.: doacao+{account}@seu-dominio).";
            case "CHAOS_PAYPAL_WEBHOOK_ID":
                return "Só letras e números (ex.: 1JE4291016473214C).";
            default:
                return "Não parece esse valor. Copie de novo do painel.";
        }
    }

    /** The key=value lines of pay-status before the first "@" section. */
    static Map<String, String> parse(String out) {
        Map<String, String> kv = new LinkedHashMap<>();
        for (String line : (out == null ? "" : out).split("\n")) {
            if (line.startsWith("@")) {
                break;
            }
            int eq = line.indexOf('=');
            if (eq > 0) {
                kv.putIfAbsent(line.substring(0, eq).trim(), line.substring(eq + 1).trim());
            }
        }
        return kv;
    }

    /** What the card says about pay-status: the methods, the PayPal mode, the worker, what is missing. */
    static String summary(String out) {
        Map<String, String> kv = parse(out);
        if (kv.isEmpty()) {
            return "Toque em Estado.";
        }
        StringBuilder s = new StringBuilder();
        String pix = kv.getOrDefault("pix_provider", "off");
        String pp = kv.getOrDefault("paypal_provider", "off");
        s.append("Pix: ").append(pix.equals("mercadopago") ? "ligado (Mercado Pago" + tokenKind(kv) + ")" : word(pix));
        s.append(". PayPal: ").append(pp.equals("paypal")
                ? "ligado (" + ("live".equals(kv.get("paypal_env")) ? "live, dinheiro real" : "sandbox, teste") + ")" : word(pp));
        boolean active = "active".equals(kv.get("worker_active"));
        boolean enabled = "enabled".equals(kv.get("worker_enabled"));
        s.append(". Worker: ").append(active ? "rodando" : enabled ? "ativado, mas parado" : "desligado").append('.');
        String miss = missing(kv);
        if (!miss.isEmpty()) {
            s.append(" Falta: ").append(miss).append('.');
        }
        if ("yes".equals(kv.get("mock"))) {
            s.append(" ATENÇÃO: provedor mock no arquivo (doação sem dinheiro). Salve Desligado ou o provedor real.");
        }
        if ("no".equals(kv.get("env_ok")) && !"missing".equals(kv.get("env_file"))) {
            s.append(" O arquivo não está em 640 root:www-data: qualquer Salvar corrige.");
        }
        return s.toString();
    }

    private static String tokenKind(Map<String, String> kv) {
        String t = kv.getOrDefault("mp_token", "no");
        return t.equals("test") ? ", token de teste" : t.equals("live") ? "" : ", sem token";
    }

    private static String word(String provider) {
        return provider.equals("off") ? "desligado" : provider.equals("mock") ? "MOCK (teste sem dinheiro)" : provider;
    }

    /** The settings a method that is on still needs, as short names ("" when nothing is missing). */
    static String missing(Map<String, String> kv) {
        StringBuilder m = new StringBuilder();
        if ("mercadopago".equals(kv.get("pix_provider"))) {
            add(m, kv, "CHAOS_MP_ACCESS_TOKEN", "Access Token");
            add(m, kv, "CHAOS_MP_WEBHOOK_SECRET", "assinatura do webhook");
        }
        if ("paypal".equals(kv.get("paypal_provider"))) {
            add(m, kv, "CHAOS_PAYPAL_CLIENT_ID", "Client ID");
            add(m, kv, "CHAOS_PAYPAL_CLIENT_SECRET", "Secret");
            add(m, kv, "CHAOS_PAYPAL_WEBHOOK_ID", "Webhook ID");
        }
        if (("mercadopago".equals(kv.get("pix_provider")) || "paypal".equals(kv.get("paypal_provider")))
                && kv.getOrDefault("site_url", "").isEmpty()) {
            m.append(m.length() == 0 ? "" : ", ").append("endereço do site");
        }
        return m.toString();
    }

    private static void add(StringBuilder m, Map<String, String> kv, String key, String label) {
        if (!"yes".equals(kv.get("set_" + key))) {
            m.append(m.length() == 0 ? "" : ", ").append(label);
        }
    }

    /** The field's helper text after pay-status: saved or not, never the value. */
    static String fieldState(String out, String name) {
        String v = parse(out).get("set_" + name);
        if (v == null) {
            return "";
        }
        return v.equals("yes") ? "Salvo. Cole outro valor para trocar; vazio + Salvar apaga."
                : "Vazio. Cole o valor e toque em Salvar.";
    }

    /** The webhook URL to paste in the provider's panel (psp mercadopago or paypal), "" when the site has no address. */
    static String webhook(String out, String psp) {
        return parse(out).getOrDefault("webhook_" + psp, "");
    }

    // ---------------------------------------------------------------- refunds in one tap (O918: pay-find, pay-refund)

    private static final Pattern QUERY = Pattern.compile("^[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}$");
    private static final Pattern ORDER = Pattern.compile("^[1-9][0-9]{0,9}$");
    private static final Pattern VALUE = Pattern.compile("^([0-9]{1,7})(?:[.,]([0-9]{1,2}))?$");

    /** What pay-find takes (the same rule as chaos-ctl.sh and Refund.php queryOk): an id, a name, a provider id. */
    static boolean queryOk(String q) {
        return q != null && QUERY.matcher(q.trim()).matches();
    }

    /** An order number of pay-find. */
    static boolean orderOk(String s) {
        return s != null && ORDER.matcher(s.trim()).matches();
    }

    /**
     * A value typed in reais or dollars ("9,90", "9.90", "10", "R$ 9,90", "US$ 1.98") in cents; 0 when empty (all that is
     * left), -1 when it is not a value or is zero.
     */
    static long cents(String value) {
        String v = value == null ? "" : value.trim().replace("US$", "").replace("R$", "").replace("$", "").trim();
        if (v.isEmpty()) {
            return 0;
        }
        java.util.regex.Matcher m = VALUE.matcher(v);
        if (!m.matches()) {
            return -1;
        }
        String frac = m.group(2) == null ? "00" : (m.group(2).length() == 1 ? m.group(2) + "0" : m.group(2));
        long c = Long.parseLong(m.group(1)) * 100 + Long.parseLong(frac);
        return c > 0 ? c : -1;
    }

    /**
     * The chaos-ctl.sh line of a refund ("pay-refund 12 --yes", "pay-refund 12 990 --already 0 --yes"); null when refused.
     * A part names what was refunded when the dialog was shown (already, in cents: refunded()): the server refuses it when that
     * moved. A tap repeated after a lost answer searches again, and the dialog then warns first (refundAgain).
     */
    static String refundArgs(String order, String value, long already) {
        long c = cents(value);
        if (!orderOk(order) || c < 0 || (c > 0 && already < 0)) {
            return null;
        }
        String args = "pay-refund " + order.trim();
        return args + (c > 0 ? " " + c + " --already " + already : "") + " --yes";
    }

    /** What an order of pay-find had refunded, in cents; -1 when the line does not say. */
    static long refunded(Map<String, String> m) {
        String v = m.getOrDefault("refunded_cents", "");
        return v.matches("[0-9]{1,9}") ? Long.parseLong(v) : -1;
    }

    /** The first lines of the confirm dialog when something was refunded before, "" else. */
    static String refundAgain(Map<String, String> m) {
        long before = refunded(m);
        return before <= 0 ? "" : "ATENÇÃO: já foram devolvidos " + money(before, m.getOrDefault("currency", ""))
                + " deste pedido. Isto devolve mais uma vez. Se você só está repetindo um toque que deu erro, cancele.\n\n";
    }

    /** The order lines of pay-find, each as key=value words (only lines that start with "order="). */
    static java.util.List<Map<String, String>> orders(String out) {
        java.util.List<Map<String, String>> list = new java.util.ArrayList<>();
        for (String line : (out == null ? "" : out).split("\n")) {
            if (!line.startsWith("order=")) {
                continue;
            }
            Map<String, String> m = new LinkedHashMap<>();
            for (String w : line.trim().split(" +")) {
                int eq = w.indexOf('=');
                if (eq > 0) {
                    m.put(w.substring(0, eq), w.substring(eq + 1));
                }
            }
            list.add(m);
        }
        return list;
    }

    /** One order of pay-find, from its number (null when not in the output). */
    static Map<String, String> order(String out, String id) {
        for (Map<String, String> m : orders(out)) {
            if (id != null && id.trim().equals(m.get("order"))) {
                return m;
            }
        }
        return null;
    }

    /** Cents as the player saw them: R$ 1.234,56 or US$ 1,234.56. */
    static String money(long cents, String currency) {
        long whole = cents / 100;
        String frac = String.format(java.util.Locale.ROOT, "%02d", cents % 100);
        String w = String.format(java.util.Locale.ROOT, "%,d", whole);
        if ("BRL".equals(currency)) {
            return "R$ " + w.replace(',', '.') + "," + frac;
        }
        return ("USD".equals(currency) ? "US$ " : "") + w + "." + frac + ("USD".equals(currency) ? "" : " " + currency);
    }

    private static long num(Map<String, String> m, String k) {
        try {
            return Long.parseLong(m.getOrDefault(k, "0"));
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    private static String statusWord(String s) {
        switch (s == null ? "" : s) {
            case "credited":
                return "creditada";
            case "paid":
                return "paga, moedas a caminho";
            case "open":
            case "pending":
                return "aberta, sem pagamento";
            case "refunded":
                return "devolvida antes do crédito";
            case "expired":
                return "expirada";
            case "cancelled":
                return "cancelada";
            case "failed":
                return "falhou";
            default:
                return s;
        }
    }

    /** One order in Portuguese, the line the confirm dialog shows too. */
    static String orderLine(Map<String, String> m) {
        String date = m.getOrDefault("date", "");
        if (date.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}Z")) {
            date = date.substring(8, 10) + "/" + date.substring(5, 7) + "/" + date.substring(0, 4) + " " + date.substring(11, 16) + " UTC";
        }
        String prov = m.getOrDefault("provider", "-");
        String via = prov.equals("mercadopago") ? "Pix (Mercado Pago)" : prov.equals("paypal") ? "PayPal" : prov;
        StringBuilder s = new StringBuilder();
        s.append("#").append(m.getOrDefault("order", "?")).append(" | ").append(date).append(" | ").append(via)
                .append(" | ").append(m.getOrDefault("pack", "")).append(" | ")
                .append(money(num(m, "amount_cents"), m.getOrDefault("currency", ""))).append(" | ")
                .append(statusWord(m.get("status"))).append(" | conta ").append(m.getOrDefault("account", "?"))
                .append(" | ").append(num(m, "coins")).append(" moedas");
        if (num(m, "taken") > 0) {
            s.append(", ").append(num(m, "taken")).append(" já retiradas");
        }
        if (num(m, "refunded_cents") > 0) {
            s.append(" | devolvido ").append(money(num(m, "refunded_cents"), m.getOrDefault("currency", "")));
        }
        String rev = m.getOrDefault("reversal", "-");
        if (rev.equals("charged_back") || rev.equals("disputed")) {
            s.append(" | CONTESTADA");
        }
        String holds = m.getOrDefault("holds", "-");
        if (holds.equals("yes")) {
            s.append(" | a conta ainda tem as moedas");
        } else if (holds.equals("no")) {
            s.append(" | a conta já gastou parte (saldo ").append(m.getOrDefault("balance", "?")).append("; fica em 0)");
        }
        return s.toString();
    }

    /** The card's text after pay-find. */
    static String findSummary(String out) {
        java.util.List<Map<String, String>> list = orders(out);
        if (list.isEmpty()) {
            return "Nenhuma doação encontrada. Busque pelo número do pedido, da conta, pelo nome do personagem ou pelo id do pagamento.";
        }
        StringBuilder s = new StringBuilder(list.size() == 1 ? "1 doação:" : list.size() + " doações (a mais nova primeiro):");
        for (Map<String, String> m : list) {
            s.append("\n").append(orderLine(m));
        }
        return s.toString();
    }

    /** What pay-refund answered, in Portuguese. */
    static String refundSummary(String out) {
        Map<String, String> m = null;
        String text = "";
        for (String line : (out == null ? "" : out).split("\n")) {
            if (line.startsWith("refund=")) {
                m = new LinkedHashMap<>();
                for (String w : line.trim().split(" +")) {
                    int eq = w.indexOf('=');
                    if (eq > 0) {
                        m.put(w.substring(0, eq), w.substring(eq + 1));
                    }
                }
            } else if (line.startsWith("text=")) {
                text = line.substring(5).trim();
            }
        }
        if (m == null) {
            return "Sem resposta do reembolso. Veja o resultado abaixo.";
        }
        if ("ok".equals(m.get("refund"))) {
            String cur = m.getOrDefault("currency", "");
            String left = num(m, "left") > 0 ? " Ainda pode devolver " + money(num(m, "left"), cur) + "." : "";
            return "Reembolso enviado: " + money(num(m, "cents"), cur) + " do pedido #" + m.getOrDefault("order", "?")
                    + ". O jogo tira as moedas que sobraram em segundos (nunca abaixo de 0)." + left;
        }
        switch (m.getOrDefault("reason", "")) {
            case "unknown-order":
                return "Pedido não encontrado. Use Buscar doação para ver o número.";
            case "not-paid":
                return "Esse pedido não foi pago: nada a devolver.";
            case "no-charge":
                return "Esse pedido não tem pagamento no Mercado Pago nem no PayPal (crédito manual).";
            case "charged-back":
                return "Essa doação foi contestada (chargeback): o banco ou o provedor resolve. O jogo já tirou as moedas.";
            case "fully-refunded":
                return "Essa doação já foi devolvida inteira.";
            case "amount-too-high":
                return "Valor acima do que falta devolver"
                        + (m.containsKey("left") ? " (falta " + num(m, "left") + " centavos)" : "") + ".";
            case "already-changed":
            case "refund-pending":
            case "not-credited":
                return text; // the server's text is Portuguese
            case "bad-amount":
                return "Valor inválido.";
            case "mock-live":
                return "Provedor mock num site no ar: recusado (não move dinheiro).";
            case "no-provider":
                return "O provedor desse pedido está desligado. Ligue o Pix ou o PayPal acima e tente de novo.";
            case "provider-refused":
            case "provider-error":
                return "O provedor recusou ou não respondeu. Nada mudou no jogo. " + text;
            case "mismatch":
                return "A resposta do provedor não bate com o pedido. Nada foi devolvido.";
            default:
                return "Reembolso recusado: " + text;
        }
    }
}
