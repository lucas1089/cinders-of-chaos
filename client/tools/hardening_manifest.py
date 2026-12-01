#!/usr/bin/env python3
"""What a client build says about its protections (O828; chaos-ctl.sh hardening-status reads it on the VPS).

  python3 -I client/tools/hardening_manifest.py write OUT.json --build N [--release-id ID] [--platform windows]
         [--pair-key ON|OFF] [--harden-runtime ON|OFF] [--obfuscate ON|OFF] [--play-integrity ON|OFF]
  python3 -I client/tools/hardening_manifest.py show FILE.json      key=value lines (what hardening-status prints)

The workflows write chaos_hardening.json beside the exe of the client download (windows-package.yml) and next to the
APK (android-client.yml); server/deploy/publish_client_update.sh copies the client download's file to
updates/live/hardening.json on the site. It holds the build number, the release id of the encrypted pair (the
watermark, pair_watermark.py), and which O827 / O828 measures the build was made with. No key, no secret, no name: it
is public by design (players can read what the exe does anyway).
"""
import argparse
import json
import os
import sys

FORMAT = 1
PLATFORMS = ("windows", "linux", "android")
# what each measure means, for the show lines and the docs (docs/CLIENT_HARDENING.md)
MEASURES = (
    ("pair_key", "sprite pair encrypted, key from the login server (O827, base patch 0223)"),
    ("pair_watermark", "release id in the encrypted pair's header (O828, base patch 0227)"),
    ("key_masked", "pair key split / masked at rest, sprite buffers wiped (O828, base patches 0227 / 0228)"),
    ("anti_debug", "a debugger stops the sprite key at the login (O828, base patch 0225, release flag)"),
    ("process_lock", "process DACL / not dumpable (O828, base patch 0226, release flag)"),
    ("obfuscate", "release compiler flags: LTO, hidden symbols, stripped (O827, chaos_hardening.cmake)"),
    ("play_integrity", "Google Play Integrity token at the login (O828, base patch 0229, Android)"),
)


def on(v):
    return str(v).strip().upper() in ("ON", "TRUE", "1", "YES")


def build(client_build, release_id=0, platform="windows", pair_key=False, harden_runtime=False, obfuscate=False,
          play_integrity=False):
    if not 1 <= int(client_build) <= 65535:
        raise ValueError("client build 1..65535")
    if not 0 <= int(release_id) < 1 << 64:
        raise ValueError("release id 0..2^64-1")
    if platform not in PLATFORMS:
        raise ValueError("platform: " + ", ".join(PLATFORMS))
    harden = bool(harden_runtime)
    return {
        "format": FORMAT,
        "client_build": int(client_build),
        "release_id": int(release_id) if pair_key else 0,
        "platform": platform,
        "protections": {
            "pair_key": bool(pair_key),
            "pair_watermark": bool(pair_key) and int(release_id) > 0,
            # 0227 / 0228 are in every build from O828 on; they only matter with an encrypted pair
            "key_masked": bool(pair_key),
            "anti_debug": harden,
            # the process lock has no step on Android (a release APK is already not dumpable)
            "process_lock": harden and platform != "android",
            "obfuscate": bool(obfuscate),
            "play_integrity": bool(play_integrity) and platform == "android",
        },
    }


def show_lines(doc):
    if not isinstance(doc, dict) or doc.get("format") != FORMAT or not isinstance(doc.get("protections"), dict):
        raise ValueError("not a hardening manifest of format %d" % FORMAT)
    rid = int(doc.get("release_id") or 0)
    out = ["client_build=%s" % doc.get("client_build"), "platform=%s" % doc.get("platform"),
           "release_id=%d" % rid]
    if rid:
        out.append("release=build %d run %d" % (rid >> 32, rid & 0xFFFFFFFF))
    p = doc["protections"]
    for key, _ in MEASURES:
        out.append("%s=%s" % (key, "on" if p.get(key) else "off"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("out")
    w.add_argument("--build", type=int, required=True)
    w.add_argument("--release-id", type=lambda v: int(v, 0), default=0)
    w.add_argument("--platform", default="windows")
    for flag in ("pair-key", "harden-runtime", "obfuscate", "play-integrity"):
        w.add_argument("--" + flag, default="OFF")
    s = sub.add_parser("show")
    s.add_argument("file")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "write":
            doc = build(a.build, a.release_id, a.platform, on(a.pair_key), on(a.harden_runtime), on(a.obfuscate),
                        on(a.play_integrity))
            tmp = a.out + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                json.dump(doc, f, indent=1, sort_keys=True)
                f.write("\n")
            os.replace(tmp, a.out)
            print("%s: %s" % (a.out, ", ".join(k for k, v in sorted(doc["protections"].items()) if v) or "no protection"))
        else:
            with open(a.file, encoding="utf-8") as f:
                doc = json.load(f)
            print("\n".join(show_lines(doc)))
    except (ValueError, OSError) as e:
        print("hardening_manifest: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
