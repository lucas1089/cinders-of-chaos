package com.cindersofchaos.client;

/**
 * Plain JVM test of PlayIntegrityStatus (O828):
 *   mkdir -p /tmp/pit && javac -d /tmp/pit client/android/app/src/main/java/com/cindersofchaos/client/PlayIntegrityStatus.java
 *     client/android/tests/com/cindersofchaos/client/PlayIntegrityStatusTest.java && java -cp /tmp/pit com.cindersofchaos.client.PlayIntegrityStatusTest
 */
public final class PlayIntegrityStatusTest {
    private static int fails = 0;
    private static int checks = 0;

    private static void eq(Object got, Object want, String what) {
        checks++;
        if (got == null ? want != null : !got.equals(want)) {
            fails++;
            System.out.println("FAIL " + what + ": got " + got + ", want " + want);
        }
    }

    public static void main(String[] args) {
        eq(PlayIntegrityStatus.validNonce("abcdefghijklmnop"), true, "16 characters");
        eq(PlayIntegrityStatus.validNonce("abcdefghijklmno"), false, "15 characters");
        eq(PlayIntegrityStatus.validNonce("aZ09-_aZ09-_aZ09-_"), true, "URL-safe set");
        eq(PlayIntegrityStatus.validNonce("abcdefghijklmnop+"), false, "plus is not URL-safe");
        eq(PlayIntegrityStatus.validNonce("abcdefghijklmnop="), false, "no padding");
        eq(PlayIntegrityStatus.validNonce(null), false, "null");
        eq(PlayIntegrityStatus.validNonce(new String(new char[501]).replace('\0', 'a')), false, "over 500");

        eq(PlayIntegrityStatus.projectNumber("p123456789012"), 123456789012L, "project number");
        eq(PlayIntegrityStatus.projectNumber("p0"), 0L, "zero");
        eq(PlayIntegrityStatus.projectNumber(""), 0L, "empty (built without it)");
        eq(PlayIntegrityStatus.projectNumber(null), 0L, "no meta-data");
        eq(PlayIntegrityStatus.projectNumber("123"), 0L, "no p");
        eq(PlayIntegrityStatus.projectNumber("pabc"), 0L, "not a number");
        eq(PlayIntegrityStatus.projectNumber("p-5"), 0L, "negative");

        eq(PlayIntegrityStatus.line("pending", ""), "pending\t", "pending");
        eq(PlayIntegrityStatus.line("ok", "tok.en_-"), "ok\ttok.en_-", "token");
        eq(PlayIntegrityStatus.line("error", "a\tb\nc"), "error\ta b c", "no tab or line break in the value");
        eq(PlayIntegrityStatus.line("error", new String(new char[200]).replace('\0', 'e')).length(), "error\t".length() + 80, "error capped");
        eq(PlayIntegrityStatus.line("ok", new String(new char[6001]).replace('\0', 't')), "error\ttoken too long", "token too long");
        eq(PlayIntegrityStatus.line("unavailable", null), "unavailable\t", "null value");

        if (fails > 0) {
            System.out.println(fails + " of " + checks + " checks failed");
            System.exit(1);
        }
        System.out.println("PlayIntegrityStatusTest: " + checks + " checks OK");
    }
}
