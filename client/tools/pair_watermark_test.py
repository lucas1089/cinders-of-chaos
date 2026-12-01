#!/usr/bin/env python3
"""Tests of pair_watermark.py (O828): the release id read back from encrypted pair files, without the key; files of
before O828, plain files, a folder, JSON. Throwaway keys, a temporary folder only.

python3 -I client/tools/pair_watermark_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import encrypt_pair as E  # noqa: E402
import pair_watermark as W  # noqa: E402

FAILS = []


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


def run(*args):
    return subprocess.run([sys.executable, "-I", os.path.join(HERE, "pair_watermark.py")] + list(args),
                          capture_output=True, text=True)


def main():
    key = os.urandom(32)
    plain = os.urandom(9000)
    with tempfile.TemporaryDirectory() as tmp:
        marked = os.path.join(tmp, "Tibia.spr")
        open(marked, "wb").write(E.encrypt_bytes(key, 93, plain, chunk=4096, rel_id=E.release_id(31, 412)))
        old = os.path.join(tmp, "Tibia.dat")
        open(old, "wb").write(E.encrypt_bytes(key, 93, plain, chunk=4096))
        clear = os.path.join(tmp, "Tibia.otfi")
        open(clear, "w").write("DatSpr\n")

        r = W.read_file(marked)
        eq((r["pair"], r["build"], r["run"], r["release_id"]), (93, 31, 412, (31 << 32) | 412), "marked file")
        eq(r["size_ok"], True, "size ok")
        eq(W.read_file(old)["release_id"], 0, "O827 file: no id")
        eq(W.read_file(clear)["encrypted"], False, "plain file")

        out = run("read", "--file", marked)
        eq(out.returncode, 0, "cli read")
        eq("client build 31, run 412" in out.stdout, True, "cli line: " + out.stdout)
        eq("no release id" in run("read", "--file", old).stdout, True, "cli old file")
        js = json.loads(run("read", "--file", marked, "--json").stdout)
        eq(js["build"], 31, "json build")
        d = run("read", "--dir", tmp)
        eq(d.returncode, 0, "cli dir")
        eq(d.stdout.count("pair 93"), 2, "dir reads both pair files: " + d.stdout)
        eq(len(json.loads(run("read", "--dir", tmp, "--json").stdout)), 2, "dir json")
        # a cut file still names its release, and says the size is wrong
        cut = os.path.join(tmp, "cut.spr")
        open(cut, "wb").write(open(marked, "rb").read()[:-10])
        eq("size WRONG" in run("read", "--file", cut).stdout, True, "cut file")
        # two builds mixed in one folder are pointed out
        open(os.path.join(tmp, "Tibia_2.spr"), "wb").write(E.encrypt_bytes(key, 93, plain, chunk=4096, rel_id=E.release_id(32, 1)))
        eq("different release ids" in run("read", "--dir", tmp).stdout, True, "mixed builds")
        # the key never appears; a file that is not there fails cleanly
        eq(key.hex() in d.stdout + d.stderr, False, "no key printed")
        eq(run("read", "--file", os.path.join(tmp, "none.spr")).returncode, 1, "missing file")
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        eq(run("read", "--dir", empty).returncode, 1, "empty folder")
    if FAILS:
        print("\n".join(FAILS))
        print("pair_watermark: %d failure(s)" % len(FAILS))
        return 1
    print("pair_watermark: all tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
