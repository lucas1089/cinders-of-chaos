package com.cindersofchaos.client;

/**
 * The plain parts of the Play Integrity request (O828), with no Android class, so a plain JVM tests them
 * (client/android/tests/com/cindersofchaos/client/PlayIntegrityStatusTest.java): the nonce rule, the cloud project
 * number of the manifest, the status line the engine reads (base patch 0229, game_chaosguard playcheck.lua).
 */
public final class PlayIntegrityStatus {
    public static final String PENDING = "pending";
    public static final String OK = "ok";
    public static final String UNAVAILABLE = "unavailable";
    public static final String ERROR = "error";
    public static final int MAX_TOKEN = 6000;

    private PlayIntegrityStatus() {
    }

    /** URL-safe base64, 16 to 500 characters: what Google takes as a nonce */
    public static boolean validNonce(String nonce) {
        if (nonce == null || nonce.length() < 16 || nonce.length() > 500) {
            return false;
        }
        for (int i = 0; i < nonce.length(); i++) {
            char c = nonce.charAt(i);
            boolean ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-' || c == '_';
            if (!ok) {
                return false;
            }
        }
        return true;
    }

    /**
     * The manifest's meta-data "com.cindersofchaos.client.PLAY_INTEGRITY_PROJECT" is "p" and the Google Cloud project
     * number (the "p" keeps it a string; app/build.gradle writes it from -PchaosPlayIntegrity). 0 = not set.
     */
    public static long projectNumber(String meta) {
        if (meta == null || meta.length() < 2 || meta.charAt(0) != 'p') {
            return 0;
        }
        try {
            long n = Long.parseLong(meta.substring(1));
            return n > 0 ? n : 0;
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    /** "state<TAB>value"; the value has no tab or line break and is capped */
    public static String line(String state, String value) {
        String v = value == null ? "" : value.replace('\t', ' ').replace('\n', ' ').replace('\r', ' ');
        int cap = OK.equals(state) ? MAX_TOKEN : 80;
        if (v.length() > cap) {
            if (OK.equals(state)) {
                return ERROR + "\ttoken too long";
            }
            v = v.substring(0, cap);
        }
        return state + "\t" + v;
    }
}
