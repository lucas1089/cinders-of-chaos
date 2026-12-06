package com.cindersofchaos.admin;

/**
 * Plain-JVM check of OAuthInfo (no JUnit needed): javac -d out app/src/main/java/com/cindersofchaos/admin/OAuthInfo.java
 * app/src/test/java/com/cindersofchaos/admin/OAuthInfoTest.java && java -cp out com.cindersofchaos.admin.OAuthInfoTest
 */
public final class OAuthInfoTest {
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
        String gid = "123456789012-abcdefghijklmnop.apps.googleusercontent.com";
        String gsec = "GOCSPX-abcdefghijklmnopqrstuv";
        String did = "112233445566778899";
        String dsec = "abcdefghijklmnopqrstuvwxyz012345";
        // the same values chaos_ctl_test.py test_oauth saves through oauth-set
        expect(OAuthInfo.valid(OAuthInfo.GOOGLE_ID, gid) && OAuthInfo.valid(OAuthInfo.GOOGLE_SECRET, gsec), "google pair");
        expect(OAuthInfo.valid(OAuthInfo.DISCORD_ID, did) && OAuthInfo.valid(OAuthInfo.DISCORD_SECRET, dsec), "discord pair");
        expect(OAuthInfo.secret(OAuthInfo.GOOGLE_SECRET) && OAuthInfo.secret(OAuthInfo.DISCORD_SECRET)
                && !OAuthInfo.secret(OAuthInfo.GOOGLE_ID) && !OAuthInfo.secret(OAuthInfo.SITE), "secret fields");
        expect(OAuthInfo.known(OAuthInfo.SITE) && !OAuthInfo.known("CHAOS_PAY_SITE_URL"), "known names");
        String[][] bad = {{OAuthInfo.GOOGLE_ID, "evil.example.com"}, {OAuthInfo.GOOGLE_ID, gid + " x"},
            {OAuthInfo.GOOGLE_ID, "12-ABC.apps.googleusercontent.com"}, {OAuthInfo.GOOGLE_SECRET, "short"},
            {OAuthInfo.GOOGLE_SECRET, gsec + "$(id)"}, {OAuthInfo.GOOGLE_SECRET, gsec + "\nX=1"},
            {OAuthInfo.DISCORD_ID, "12345"}, {OAuthInfo.DISCORD_ID, "abc123456789012345"},
            {OAuthInfo.DISCORD_SECRET, "bad$(id)secretxxxxxxxxxxxxxx"}, {OAuthInfo.DISCORD_SECRET, ""},
            {OAuthInfo.SITE, "http://example.org"}, {OAuthInfo.SITE, "https://example.org/?a=1"},
            {OAuthInfo.SITE, "https://u@example.org"}, {"CHAOS_OAUTH_OTHER", "x"}};
        for (String[] b : bad) {
            expect(!OAuthInfo.valid(b[0], b[1]), "refused: " + b[0] + "=" + b[1].replace("\n", "\\n"));
        }
        expect(OAuthInfo.validSite("") && OAuthInfo.validSite("https://example.org/") && !OAuthInfo.validSite("http://x.org"),
                "site field");
        // the stdin line of oauth-set
        expect((gid + " " + gsec).equals(OAuthInfo.payload("google", " " + gid, gsec + " ")), "google payload");
        expect((did + " " + dsec).equals(OAuthInfo.payload("discord", did, dsec)), "discord payload");
        expect("".equals(OAuthInfo.payload("google", "", " ")), "both empty empties");
        expect(OAuthInfo.payload("google", gid, "") == null && OAuthInfo.payload("google", "", gsec) == null, "half a pair refused");
        expect(OAuthInfo.payload("google", did, dsec) == null, "the other provider's keys refused");
        expect(OAuthInfo.payload("facebook", gid, gsec) == null, "unknown provider refused");
        expect(OAuthInfo.payload("discord", did, dsec + "\nCHAOS_X=1") == null, "no second line through the secret");
        // oauth-status
        expect("Toque em Estado.".equals(OAuthInfo.summary("")), "empty status");
        String off = "google=off\ndiscord=off\nset_google_id=no\nset_google_secret=no\nset_discord_id=no\nset_discord_secret=no\n"
                + "site_url=https://example.org\nredirect_uri=https://example.org/chaos_oauth.php\ngoogle_origin=https://example.org\n"
                + "env_file=missing\nenv_ok=no\nsite_installed=no\n";
        String s = OAuthInfo.summary(off);
        expect(s.startsWith("Google: desligado. Discord: desligado."), "off summary: " + s);
        expect(s.contains("atualize o site") && !s.contains("640"), "site missing, no file yet: " + s);
        expect("https://example.org/chaos_oauth.php".equals(OAuthInfo.redirect(off)), "redirect uri");
        expect("https://example.org".equals(OAuthInfo.origin(off)), "google origin");
        String on = "google=on\ndiscord=off\nset_google_id=yes\nset_google_secret=yes\nset_discord_id=yes\nset_discord_secret=no\n"
                + "site_url=\nredirect_uri=\ngoogle_origin=(no site address)\nenv_file=644 root:root\nenv_ok=no\nsite_installed=yes\n";
        s = OAuthInfo.summary(on);
        expect(s.startsWith("Google: ligado. Discord: incompleto (falta o Client Secret)."), "on summary: " + s);
        expect(s.contains("Falta o endereço do site") && s.contains("640 root:www-data"), "site address and mode: " + s);
        expect(OAuthInfo.redirect(on).isEmpty() && OAuthInfo.origin(on).isEmpty(), "no address, no origin");
        expect(!s.contains(gsec) && !s.contains(dsec), "no secret in a summary");
        // oauth-test
        expect("Google: certo. Site: certo.".equals(OAuthInfo.testSummary(
                "google=400 ok (the id and the secret are known)\ndiscord=not-configured\nsite=ok providers=google\n")), "test ok");
        String t = OAuthInfo.testSummary("google=400 ok (the id and the secret are known)\n"
                + "discord=401 fail invalid_client (wrong id or secret)\nsite=fail providers=google (expected google,discord)\n");
        expect(t.contains("Discord: ERRO") && t.contains("Site: ERRO") && t.startsWith("Google: certo."), "test fail: " + t);
        expect("Sem provedor com chaves.".equals(OAuthInfo.testSummary("nothing to test: no keys saved\n")), "nothing to test");

        System.out.println(fails == 0 ? "OAuthInfoTest: " + count + " checks OK" : "OAuthInfoTest: " + fails + " of " + count + " FAILED");
        if (fails != 0) {
            System.exit(1);
        }
    }
}
