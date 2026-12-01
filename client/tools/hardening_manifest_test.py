#!/usr/bin/env python3
"""Tests of hardening_manifest.py (O828): what each workflow flag turns on, the show lines chaos-ctl.sh hardening-status
prints, refusals. A temporary folder only.

python3 -I client/tools/hardening_manifest_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hardening_manifest as H  # noqa: E402

FAILS = []


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


def run(*args):
    return subprocess.run([sys.executable, "-I", os.path.join(HERE, "hardening_manifest.py")] + list(args),
                          capture_output=True, text=True)


def main():
    plain = H.build(31)
    eq(sum(plain["protections"].values()), 0, "a default build claims nothing")
    eq(plain["release_id"], 0, "no release id without an encrypted pair")
    full = H.build(31, (31 << 32) | 5, "windows", True, True, True, True)
    p = full["protections"]
    eq((p["pair_key"], p["pair_watermark"], p["key_masked"], p["anti_debug"], p["process_lock"], p["obfuscate"]),
       (True, True, True, True, True, True), "every flag on (windows)")
    eq(p["play_integrity"], False, "Play Integrity is Android only")
    eq(H.build(31, 0, "windows", True)["protections"]["pair_watermark"], False, "an encrypted pair without an id")
    eq(H.build(31, 9, "windows", False)["release_id"], 0, "the id means nothing without an encrypted pair")
    a = H.build(31, 0, "android", False, True, False, True)["protections"]
    eq((a["anti_debug"], a["process_lock"], a["play_integrity"]), (True, False, True), "android: no lock step, integrity")
    for bad in ((0,), (70000,), (31, -1), (31, 1 << 64), (31, 0, "mac")):
        try:
            H.build(*bad)
            FAILS.append("no error for %r" % (bad,))
        except ValueError:
            pass
    lines = H.show_lines(full)
    eq(lines[:4], ["client_build=31", "platform=windows", "release_id=%d" % ((31 << 32) | 5), "release=build 31 run 5"],
       "show head")
    eq("process_lock=on" in lines and "play_integrity=off" in lines, True, "show flags")
    eq(len([l for l in lines if l.endswith(("=on", "=off"))]), len(H.MEASURES), "one line per measure")
    try:
        H.show_lines({"format": 9})
        FAILS.append("show: another format accepted")
    except ValueError:
        pass
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "chaos_hardening.json")
        r = run("write", out, "--build", "31", "--release-id", "0x1f00000005", "--pair-key", "ON", "--harden-runtime", "ON",
                "--obfuscate", "OFF")
        eq(r.returncode, 0, "write: " + r.stderr)
        doc = json.load(open(out))
        eq(doc["release_id"], (31 << 32) | 5, "release id written")
        eq(doc["protections"]["obfuscate"], False, "OFF stays off")
        eq(os.path.exists(out + ".tmp"), False, "written atomically")
        s = run("show", out)
        eq(s.returncode, 0, "show")
        eq("anti_debug=on" in s.stdout and "release=build 31 run 5" in s.stdout, True, "show output: " + s.stdout)
        eq(run("write", out, "--build", "0").returncode, 1, "bad build refused")
        open(out, "w").write("{}")
        eq(run("show", out).returncode, 1, "not a manifest")
        eq(run("show", os.path.join(tmp, "none.json")).returncode, 1, "missing file")
    if FAILS:
        print("\n".join(FAILS))
        print("hardening_manifest: %d failure(s)" % len(FAILS))
        return 1
    print("hardening_manifest: all tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
