#!/usr/bin/env python3
"""Tests of tools/ci/check_live_pair.py (UI tour review 2026-12-08)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_live_pair as C  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print("FAIL: " + what)


GOOD = """jobs:
  t:
    steps:
      - name: Put the sprite pair into the client
        run: |
          cat assets/things/things-1098.tar.xz.part* | xz -d
      - name: Start the server
        env:
          UL_WORK: /tmp/ul
          UL_CLIENT_PAIR: assets
        run: |
          bash chaos/tools/ci/unity_live_check.sh --serve-only
      - name: Next
        run: echo hi
"""
BAD = GOOD.replace("          UL_CLIENT_PAIR: assets\n", "")
NOPAIR = BAD.replace("things-1098", "nothing")

check(C.problems(GOOD) == [], "a step with UL_CLIENT_PAIR passes")
p = C.problems(BAD)
check(len(p) == 1 and p[0][0] == 7, "a serve-only step without UL_CLIENT_PAIR is named at its first line: %r" % (p,))
check(C.problems(NOPAIR) == [], "a workflow without the real pair in a client is not held")
check(len(C.steps(GOOD)) == 3, "three steps found")
LATER = BAD.replace("      - name: Next\n", "      - name: Next\n        env:\n          UL_CLIENT_PAIR: assets\n")
check(len(C.problems(LATER)) == 1, "a later step's UL_CLIENT_PAIR does not cover the server step")
check(C.main() == 0, "the committed workflows pass")

if fails:
    print("%d failure(s)" % fails)
    sys.exit(1)
print("check_live_pair_test: OK")
