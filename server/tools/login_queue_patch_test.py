#!/usr/bin/env python3
"""Guard for engine src-patch 0105: the login waiting list sends the true place and the list length (S4).

Checks the patch shape (one file, the three changed lines), applies it with --fuzz=0 to a protocolgame.cpp rebuilt
from its own hunks (context and removed lines at the old line numbers), and holds the place rule on a model: the
place counts from the front of the lists, so the first in line is let in first. SRC_TREE=DIR also dry-runs the patch
on a real tree that has 0001-0104.

Run: python3 -I server/tools/login_queue_patch_test.py
"""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0105-login-queue-place-of-total.patch'
FAILS = []


def check(ok, what):
    if not ok:
        FAILS.append(what)
        print('FAIL:', what, file=sys.stderr)


def hunks(text):
    """(old start, old lines) of each hunk: context and removed lines in order."""
    out, cur = [], None
    for line in text.splitlines():
        m = re.match(r'^@@ -(\d+),\d+ \+\d+,\d+ @@', line)
        if m:
            cur = (int(m.group(1)), [])
            out.append(cur)
        elif cur is not None and line[:1] in (' ', '-') and not line.startswith('--- '):
            cur[1].append(line[1:])
    return out


def model_place(prio, normal, guid):
    """The place findClient gives after the patch: 1-based from the front, the priority list first."""
    if guid in prio:
        return prio.index(guid) + 1
    if guid in normal:
        return len(prio) + normal.index(guid) + 1
    return None


def main():
    matches = sorted(f for f in os.listdir(PATCHES) if f.startswith('0105-'))
    check(matches == [NAME], 'only %s has number 0105 (got %s)' % (NAME, matches))
    with open(os.path.join(PATCHES, NAME), encoding='utf-8') as f:
        text = f.read()
    check('\r' not in text, 'LF line endings')
    targets = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(targets == ['src/protocolgame.cpp'], 'only protocolgame.cpp (got %s)' % targets)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('--- ')]
    added = [l[1:].strip() for l in text.splitlines() if l.startswith('+') and not l.startswith('+++ ')]
    check(len(removed) == 3, 'three base lines change (got %d)' % len(removed))
    check(any('std::distance(priorityWaitList.begin(), it) + 1' in l for l in added), 'priority place from the front')
    check(any('std::distance(waitList.begin(), it) + 1' in l for l in added), 'normal place from the front')
    check(not any('std::distance(it,' in l for l in added), 'no place counted from the end')
    check(any('place {:d} of {:d} on the waiting list.' in l for l in added), 'the message names the length')
    check(any('priorityWaitList.size() + waitList.size()' in l for l in added), 'the length is both lists')

    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as td:
            lines = []
            for start, body in hunks(text):
                while len(lines) < start - 1:
                    lines.append('// filler %d' % len(lines))
                lines.extend(body)
            os.makedirs(os.path.join(td, 'src'))
            with open(os.path.join(td, 'src', 'protocolgame.cpp'), 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(lines) + '\n')
            r = subprocess.run(['patch', '-d', td, '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)],
                               capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0 on its own context: ' + r.stdout + r.stderr)
        tree = testskip.given('SRC_TREE', 'the run on the real server tree')
        if tree:
            r = subprocess.run(['patch', '-d', tree, '-p1', '--fuzz=0', '--dry-run', '-s', '-i',
                                os.path.join(PATCHES, NAME)], capture_output=True, text=True)
            check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)

    # the place rule: the front of the line is place 1, the priority list before the normal one
    prio, normal = [11, 12], [21, 22, 23]
    check(model_place(prio, normal, 11) == 1, 'first priority player is place 1')
    check(model_place(prio, normal, 21) == 3, 'first normal player after the priority list')
    check(model_place(prio, normal, 23) == 5, 'last in line is the length')
    # with one seat free, only place 1 passes the capacity check (online + place <= max)
    online, max_players = 99, 100
    let_in = [g for g in prio + normal if online + model_place(prio, normal, g) <= max_players]
    check(let_in == [11], 'the first in line is let in first (got %s)' % let_in)

    if FAILS:
        print('%d failure(s)' % len(FAILS))
        return 1
    print('login_queue_patch_test: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
