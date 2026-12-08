#!/usr/bin/env python3
"""A workflow that runs the main client on the real sprite pair against a live server records that pair on the server (UI tour review 2026-12-08).

The client reads one animation byte after every item whose look is animated in Tibia.dat (feature GameItemAnimationPhase).
The server writes that byte only for an item node with FLAG_ANIMATION in items.otb, and the install steps that set the flag
for the animated looks of a pair (runepotionwire, idleloops, naturewire, ...) wait for config.lua chaosClientPair.
tools/ci/unity_live_check.sh records it only with UL_CLIENT_PAIR. Without it every 0x6E of a backpack that holds such an item
(the Everfull potions of pair 95) comes short: "Container 0 could not be opened (item 38649): InputMessage eof reached".

Rule: a workflow that puts the windows-assets pair into a client (things-1098) and starts unity_live_check.sh --serve-only
sets UL_CLIENT_PAIR in the env of that step. The Unity prototype is out of CI (O842) and listed in SKIP.

python3 -I tools/ci/check_live_pair.py   (exit 1 and the workflows when one breaks the rule)
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKIP = {"unity-prototype.yml": "the Unity player is out of CI since O842 (run by hand)"}
STEP_RE = re.compile(r"^(\s*)- (name|uses|run|id|if):")


def steps(text):
    """[(first line number, step text)] of every step of a workflow (a list item that starts with name / uses / run / id / if)."""
    out = []
    cur = None
    indent = None
    for n, line in enumerate(text.split("\n"), 1):
        m = STEP_RE.match(line)
        if m:
            if cur is not None:
                out.append(cur)
            cur = (n, [line])
            indent = len(m.group(1))
            continue
        if cur is None:
            continue
        if line.strip() and not line.lstrip().startswith("#") and len(line) - len(line.lstrip()) <= indent:
            out.append(cur)
            cur = None
            continue
        cur[1].append(line)
    if cur is not None:
        out.append(cur)
    return [(n, "\n".join(body)) for n, body in out]


def problems(text):
    """The broken steps of one workflow text: [(line, message)]."""
    if "things-1098" not in text:
        return []
    found = []
    for line, body in steps(text):
        if "unity_live_check.sh --serve-only" not in body:
            continue
        if not re.search(r"^\s*UL_CLIENT_PAIR:\s*\S", body, re.M):
            found.append((line, "starts unity_live_check.sh --serve-only for a client on the real pair without UL_CLIENT_PAIR"
                                " (set UL_CLIENT_PAIR: assets)"))
    return found


def main():
    bad = 0
    for path in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml"))):
        if os.path.basename(path) in SKIP:
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for line, msg in problems(text):
            print("%s:%d: %s" % (os.path.relpath(path, ROOT), line, msg))
            bad += 1
    if bad:
        print("check_live_pair: %d step(s) break the rule" % bad)
        return 1
    print("check_live_pair: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
