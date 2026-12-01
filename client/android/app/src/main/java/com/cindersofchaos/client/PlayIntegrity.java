package com.cindersofchaos.client;

import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;

import java.lang.reflect.Method;

/**
 * Play Integrity for the official game client (O828, client base patch 0229; server data/scripts/chaos/playintegrity.lua).
 * The engine calls ChaosActivity.apkUpdate("integrity_start", nonce) and then ("integrity_status") until the state is not
 * "pending"; the token goes to the server unread, the server asks Google (server/deploy/play_integrity_verify.py).
 *
 * The Play Integrity library (com.google.android.play:integrity) is reached through reflection: the APK carries it only
 * when built with -PchaosPlayIntegrity=PROJECT_NUMBER (app/build.gradle). Without it, or without the project number,
 * every request answers "unavailable" and the server's "log" mode lets the player in (its "enforce" mode too, unless
 * refuseUnavailable is set). Calls (Google's classic request):
 *   IntegrityManagerFactory.create(context).requestIntegrityToken(
 *       IntegrityTokenRequest.builder().setNonce(nonce).setCloudProjectNumber(n).build())  -> Task
 * The Task is polled (isComplete, isSuccessful, getResult().token(), getException()), so no listener class is needed.
 */
final class PlayIntegrity {
    private static final String META = "com.cindersofchaos.client.PLAY_INTEGRITY_PROJECT";
    private static PlayIntegrity instance;

    private final Context context;
    private Object task = null;
    private String last = PlayIntegrityStatus.line(PlayIntegrityStatus.UNAVAILABLE, "not started");

    private PlayIntegrity(Context context) {
        this.context = context.getApplicationContext();
    }

    static synchronized PlayIntegrity get(Context context) {
        if (instance == null) {
            instance = new PlayIntegrity(context);
        }
        return instance;
    }

    private long project() {
        try {
            ApplicationInfo ai = context.getPackageManager().getApplicationInfo(context.getPackageName(),
                    PackageManager.GET_META_DATA);
            Bundle md = ai.metaData;
            return PlayIntegrityStatus.projectNumber(md == null ? null : md.getString(META));
        } catch (Exception e) {
            return 0;
        }
    }

    /** "1" when a request started, "0" when not (no library, no project number, a bad nonce) */
    synchronized String start(String nonce) {
        task = null;
        if (!PlayIntegrityStatus.validNonce(nonce)) {
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.ERROR, "bad nonce");
            return "0";
        }
        long number = project();
        if (number == 0) {
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.UNAVAILABLE, "no project number");
            return "0";
        }
        try {
            Class<?> factory = Class.forName("com.google.android.play.core.integrity.IntegrityManagerFactory");
            Object manager = factory.getMethod("create", Context.class).invoke(null, context);
            Class<?> requestClass = Class.forName("com.google.android.play.core.integrity.IntegrityTokenRequest");
            Object builder = requestClass.getMethod("builder").invoke(null);
            builder = builder.getClass().getMethod("setNonce", String.class).invoke(builder, nonce);
            builder = builder.getClass().getMethod("setCloudProjectNumber", long.class).invoke(builder, number);
            Object request = builder.getClass().getMethod("build").invoke(builder);
            Method ask = manager.getClass().getMethod("requestIntegrityToken", requestClass);
            ask.setAccessible(true);
            task = ask.invoke(manager, request);
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.PENDING, "");
            return "1";
        } catch (ClassNotFoundException e) {
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.UNAVAILABLE, "no library");
        } catch (Throwable e) {
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.ERROR, e.getClass().getSimpleName());
        }
        return "0";
    }

    /** "state<TAB>value" (PlayIntegrityStatus.line) */
    synchronized String status() {
        if (task == null) {
            return last;
        }
        try {
            Class<?> t = task.getClass();
            if (!(Boolean) t.getMethod("isComplete").invoke(task)) {
                return PlayIntegrityStatus.line(PlayIntegrityStatus.PENDING, "");
            }
            if ((Boolean) t.getMethod("isSuccessful").invoke(task)) {
                Object response = t.getMethod("getResult").invoke(task);
                Method token = response.getClass().getMethod("token");
                token.setAccessible(true);
                last = PlayIntegrityStatus.line(PlayIntegrityStatus.OK, (String) token.invoke(response));
            } else {
                Object ex = t.getMethod("getException").invoke(task);
                // Google's error code is in the message ("-1: ..."); the text stays short and has no device id
                last = PlayIntegrityStatus.line(PlayIntegrityStatus.ERROR, ex == null ? "failed" : ex.getClass().getSimpleName()
                        + (ex instanceof Exception && ((Exception) ex).getMessage() != null
                        ? " " + ((Exception) ex).getMessage().split(":")[0] : ""));
            }
        } catch (Throwable e) {
            last = PlayIntegrityStatus.line(PlayIntegrityStatus.ERROR, e.getClass().getSimpleName());
        }
        task = null;
        return last;
    }
}
