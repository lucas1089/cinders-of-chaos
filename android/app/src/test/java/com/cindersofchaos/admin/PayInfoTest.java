package com.cindersofchaos.admin;

/**
 * Plain-JVM check of PayInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/PayInfo.java
 * app/src/test/java/com/cindersofchaos/admin/PayInfoTest.java && java -cp out com.cindersofchaos.admin.PayInfoTest
 */
public final class PayInfoTest {
    private static int fails = 0;
    private static int count = 0;

    private static void expect(boolean ok, String what) {
        count++;
        if (!ok) {
            fails++;
            System.out.println("FAIL " + what);
        }
    }

    public static void main(String[] args) {
        String tok = "APP_USR-1234567890123456-110512-0a1b2c3d4e5f60718293a4b5c6d7e8f9-123456789";
        expect(PayInfo.valid("CHAOS_MP_ACCESS_TOKEN", tok), "live token");
        expect(PayInfo.valid("CHAOS_MP_ACCESS_TOKEN", "TEST-" + tok.substring(8)), "test token");
        expect(PayInfo.valid("CHAOS_MP_ACCESS_TOKEN", ""), "empty empties");
        expect(PayInfo.valid("CHAOS_PAY_PIX_PROVIDER", "mercadopago") && PayInfo.valid("CHAOS_PAY_PIX_PROVIDER", "off"), "pix provider");
        expect(PayInfo.valid("CHAOS_PAY_PAYPAL_PROVIDER", "paypal") && PayInfo.valid("CHAOS_PAYPAL_ENV", "live")
                && PayInfo.valid("CHAOS_PAYPAL_ENV", "sandbox"), "paypal provider and env");
        expect(PayInfo.valid("CHAOS_PAY_SITE_URL", "https://example.org") && PayInfo.valid("CHAOS_PAY_SITE_URL", "https://a.example.org:8443/site/"),
                "site url");
        expect(PayInfo.valid("CHAOS_PAY_PAYER_EMAIL", "donor+{account}@example.org"), "payer e-mail pattern");
        expect(PayInfo.valid("CHAOS_PAYPAL_WEBHOOK_ID", "1JE4291016473214C"), "webhook id");
        String[][] bad = {{"CHAOS_PAY_PIX_PROVIDER", "mock"}, {"CHAOS_PAY_PAYPAL_PROVIDER", "mock"}, {"CHAOS_PAYPAL_ENV", "production"},
            {"CHAOS_PAY_SITE_URL", "http://example.org"}, {"CHAOS_PAY_SITE_URL", "https://example.org/?a=1"},
            {"CHAOS_PAY_SITE_URL", "https://u@example.org"}, {"CHAOS_MP_ACCESS_TOKEN", "abc"},
            {"CHAOS_MP_ACCESS_TOKEN", tok + "$(id)"}, {"CHAOS_MP_ACCESS_TOKEN", " " + tok},
            {"CHAOS_MP_WEBHOOK_SECRET", "abc\nX=1"}, {"CHAOS_PAYPAL_CLIENT_SECRET", "short"},
            {"CHAOS_PAYPAL_WEBHOOK_ID", "ab cd"}, {"CHAOS_PAY_PAYER_EMAIL", "nope"}, {"CHAOS_PAYPAL_CATEGORY", "GOODS"},
            {"CHAOS_PAY_ALLOW_MOCK", "1"}, {"CHAOS_PAY_PAYER_SALT", "x"}};
        for (String[] b : bad) {
            expect(!PayInfo.valid(b[0], b[1]), "refused: " + b[0] + "=" + b[1].replace("\n", "\\n"));
        }
        expect(!PayInfo.valid("CHAOS_MP_ACCESS_TOKEN", null), "null");
        expect(PayInfo.secret("CHAOS_MP_ACCESS_TOKEN") && PayInfo.secret("CHAOS_PAYPAL_CLIENT_SECRET")
                && !PayInfo.secret("CHAOS_PAYPAL_CLIENT_ID"), "secrets");
        for (String k : PayInfo.FIELDS.keySet()) {
            expect(PayInfo.known(k), "field is a pay-set name: " + k);
        }
        expect(!PayInfo.known("CHAOS_PAY_ALLOW_MOCK"), "mock switch is not settable");

        String out = "pix_provider=mercadopago\npaypal_provider=paypal\npaypal_env=sandbox\nmp_token=test\n"
                + "set_CHAOS_MP_ACCESS_TOKEN=yes\nset_CHAOS_MP_WEBHOOK_SECRET=no\nset_CHAOS_PAYPAL_CLIENT_ID=yes\n"
                + "set_CHAOS_PAYPAL_CLIENT_SECRET=yes\nset_CHAOS_PAYPAL_WEBHOOK_ID=yes\nenv_file=640 root:www-data\nenv_ok=yes\n"
                + "site_url=https://example.org\nwebhook_mercadopago=https://example.org/chaos_pay_webhook.php?psp=mercadopago\n"
                + "webhook_paypal=https://example.org/chaos_pay_webhook.php?psp=paypal\nworker_enabled=enabled\nworker_active=active\n"
                + "mock=no\n@log\nwebhook_paypal=https://evil.example/\n";
        String sum = PayInfo.summary(out);
        expect(sum.equals("Pix: ligado (Mercado Pago, token de teste). PayPal: ligado (sandbox, teste). Worker: rodando. "
                + "Falta: assinatura do webhook."), "summary: " + sum);
        expect(PayInfo.webhook(out, "paypal").equals("https://example.org/chaos_pay_webhook.php?psp=paypal"), "webhook before @log");
        expect(PayInfo.webhook(out, "mercadopago").endsWith("?psp=mercadopago"), "mp webhook");
        expect(PayInfo.fieldState(out, "CHAOS_MP_ACCESS_TOKEN").startsWith("Salvo") && PayInfo.fieldState(out, "CHAOS_MP_WEBHOOK_SECRET").startsWith("Vazio")
                && PayInfo.fieldState(out, "CHAOS_PAY_SITE_URL").isEmpty(), "field states");
        String off = "pix_provider=off\npaypal_provider=off\nworker_enabled=disabled\nworker_active=inactive\nenv_file=missing\nenv_ok=no\n";
        expect(PayInfo.summary(off).equals("Pix: desligado. PayPal: desligado. Worker: desligado."), "off: " + PayInfo.summary(off));
        String mock = "pix_provider=mock\npaypal_provider=paypal\npaypal_env=live\nset_CHAOS_PAYPAL_CLIENT_ID=yes\n"
                + "set_CHAOS_PAYPAL_CLIENT_SECRET=yes\nset_CHAOS_PAYPAL_WEBHOOK_ID=yes\nsite_url=\nmock=yes\nenv_ok=no\nenv_file=644 root:root\n";
        String ms = PayInfo.summary(mock);
        expect(ms.contains("MOCK") && ms.contains("ATENÇÃO") && ms.contains("live, dinheiro real") && ms.contains("Falta: endereço do site")
                && ms.contains("640"), "mock, live, no site, bad mode: " + ms);
        expect(PayInfo.summary("").equals("Toque em Estado."), "empty");
        expect(PayInfo.webhook("", "paypal").isEmpty(), "no webhook before status");
        // refunds in one tap (O918): pay-find and pay-refund
        expect(PayInfo.queryOk("12") && PayInfo.queryOk("Ash Walker") && PayInfo.queryOk("3C679366HH908993F")
                && PayInfo.queryOk(" 123456789 "), "find words");
        for (String q : new String[] {"", " ", "a@b.c", "x'; id", "$(id)", "-rf", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", null}) {
            expect(!PayInfo.queryOk(q), "find word refused: " + q);
        }
        expect(PayInfo.cents("9,90") == 990 && PayInfo.cents("9.90") == 990 && PayInfo.cents("10") == 1000
                && PayInfo.cents("R$ 9,9") == 990 && PayInfo.cents("US$ 1.98") == 198 && PayInfo.cents("0,05") == 5, "values in cents");
        expect(PayInfo.cents("") == 0 && PayInfo.cents(null) == 0 && PayInfo.cents("  ") == 0, "empty: all that is left");
        for (String v : new String[] {"0", "0,00", "-5", "9,999", "1.234,56", "abc", "9 90", "12345678"}) {
            expect(PayInfo.cents(v) == -1, "value refused: " + v);
        }
        expect("pay-refund 12 --yes".equals(PayInfo.refundArgs("12", "", 0)), "refund all: " + PayInfo.refundArgs("12", "", 0));
        expect("pay-refund 12 990 --already 0 --yes".equals(PayInfo.refundArgs(" 12 ", "9,90", 0)), "refund a part: nothing refunded before");
        expect("pay-refund 12 990 --already 200 --yes".equals(PayInfo.refundArgs("12", "9,90", 200)), "refund a part: names what the dialog showed");
        expect(PayInfo.refundArgs("12", "9,90", -1) == null, "a part without what was refunded before is never sent");
        expect(PayInfo.refundArgs("0", "", 0) == null && PayInfo.refundArgs("12;id", "", 0) == null && PayInfo.refundArgs("", "", 0) == null
                && PayInfo.refundArgs("12", "x", 0) == null && PayInfo.refundArgs("12345678901", "", 0) == null && PayInfo.refundArgs(null, "", 0) == null,
                "refund refused before anything is sent");
        String found = "found=2\n"
                + "order=13 date=2026-12-02T09:15Z account=78 provider=paypal method=paypal pack=coins1000 amount_cents=998 currency=USD "
                + "status=credited coins=1100 taken=200 refunded_cents=200 reversal=refunded balance=900 holds=yes psp_id=5O190127TN364715T\n"
                + "order=12 date=2026-12-01T14:03Z account=77 provider=mercadopago method=pix pack=coins500 amount_cents=4990 currency=BRL "
                + "status=credited coins=1025 taken=0 refunded_cents=0 reversal=- balance=300 holds=no psp_id=123456789\n";
        expect(PayInfo.orders(found).size() == 2 && "13".equals(PayInfo.orders(found).get(0).get("order")), "find lines");
        String l12 = PayInfo.orderLine(PayInfo.order(found, "12"));
        expect(l12.equals("#12 | 01/12/2026 14:03 UTC | Pix (Mercado Pago) | coins500 | R$ 49,90 | creditada | conta 77 | 1025 moedas"
                + " | a conta já gastou parte (saldo 300; fica em 0)"), "order line: " + l12);
        String l13 = PayInfo.orderLine(PayInfo.order(found, "13"));
        expect(l13.contains("PayPal") && l13.contains("US$ 9.98") && l13.contains("200 já retiradas") && l13.contains("devolvido US$ 2.00")
                && l13.contains("a conta ainda tem"), "order line PayPal: " + l13);
        expect(PayInfo.refunded(PayInfo.order(found, "13")) == 200 && PayInfo.refunded(PayInfo.order(found, "12")) == 0, "what was refunded before");
        expect(PayInfo.refunded(new java.util.HashMap<>()) == -1 && PayInfo.refunded(PayInfo.orders("order=1 refunded_cents=x").get(0)) == -1,
                "an order line without the amount: unknown, never 0");
        String again = PayInfo.refundAgain(PayInfo.order(found, "13"));
        expect(again.startsWith("ATENÇÃO: já foram devolvidos US$ 2.00 deste pedido. Isto devolve mais uma vez."), "the dialog warns before a second part: " + again);
        expect(PayInfo.refundAgain(PayInfo.order(found, "12")).isEmpty(), "no warning before the first refund");
        expect(PayInfo.order(found, "99") == null && PayInfo.order(found, null) == null, "no such order");
        expect(PayInfo.findSummary(found).startsWith("2 doações") && PayInfo.findSummary("found=0\n").startsWith("Nenhuma"), "find summary");
        expect(PayInfo.money(123456, "BRL").equals("R$ 1.234,56") && PayInfo.money(100000, "USD").equals("US$ 1,000.00"), "money");
        String okOut = "refund=ok order=12 provider=mercadopago refund_id=9001 refund_status=approved cents=1000 currency=BRL "
                + "refunded_total=1000 left=3990 sync=reversal\n";
        String rs = PayInfo.refundSummary(okOut);
        expect(rs.startsWith("Reembolso enviado: R$ 10,00 do pedido #12.") && rs.contains("nunca abaixo de 0")
                && rs.contains("Ainda pode devolver R$ 39,90."), "refund ok: " + rs);
        expect(PayInfo.refundSummary("refund=refused reason=fully-refunded order=12\ntext=x\n").equals("Essa doação já foi devolvida inteira."),
                "refused: full");
        expect(PayInfo.refundSummary("refund=refused reason=amount-too-high order=12 left=3990\n").contains("3990"), "refused: too high");
        expect(PayInfo.refundSummary("refund=refused reason=charged-back order=12\n").contains("chargeback"), "refused: chargeback");
        String moved = PayInfo.refundSummary("refund=refused reason=already-changed order=12 already=990 left=4000\ntext=Já foram devolvidos R$ 9,90 deste pedido.\n");
        expect(moved.startsWith("Já foram devolvidos R$ 9,90 deste pedido."), "refused: another part went first: " + moved);
        expect(PayInfo.refundSummary("refund=refused reason=refund-pending order=12\ntext=O provedor ainda processa.\n").equals("O provedor ainda processa."),
                "refused: a refund under way");
        expect(PayInfo.refundSummary("").startsWith("Sem resposta"), "no answer");

        System.out.println("PayInfoTest: " + count + " checks, " + fails + " failures");
        System.exit(fails == 0 ? 0 : 1);
    }
}
