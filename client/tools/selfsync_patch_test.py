#!/usr/bin/env python3
"""Guard for client base patch 0242: the own character follows the server's map centre (O920, safety net).

Owner video 2026-12-08: the client drew the own character on one tile while the server had it 3 east and 3 south (a
dropped 0x6D; server src-patch 0100 removes the cause). The patch adds src/client/chaosselfsync.h (pure, tested by
client/tools/chaosselfsync_test.cpp) and one branch in the deferred check of Map::setCentralPosition. This test reads the
patch text and checks that
  * it is the only patch numbered 0242 and touches only the header and map.cpp,
  * the only removed line is the stock "on its tile: return" test, which now opens the new branch and still returns,
  * the branch compares with g_map.getCentralPosition() (the centre after the whole packet, not an earlier row's),
    moves the character the way parseCreatureMove does (removeThing, then addThing at the centre) and logs one warning,
  * the stock repair of a character off its tile is kept after the branch,
  * no later patch removes one of its lines,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with 0001-0241 applied> it also runs patch --dry-run on the real tree (client/BASE.md "0242").
Run: python3 -I client/tools/selfsync_patch_test.py (standard library only)."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0242-own-character-follows-server-centre.patch'
FILES = ['src/client/chaosselfsync.h', 'src/client/map.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def hunks(text):
    out, cur, old, new = {}, None, None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:].split()[0]
            out[cur] = []
            old = new = None
        elif line.startswith('@@'):
            old, new = [], []
            out[cur].append((old, new))
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff '):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0242-')] == [NAME], 'one patch numbered 0242')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
body = text[text.index('diff -'):]
touched = [l[6:].split()[0] for l in body.splitlines() if l.startswith('+++ b/')]
check(touched == FILES, 'files: %s' % touched)
removed = [l[1:].strip() for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == ['if(tile && tile->hasThing(localPlayer))'], 'only the stock on-its-tile test is replaced: %r' % removed)
h = hunks(body)
new_map = '\n'.join('\n'.join(n) for _, n in h.get('src/client/map.cpp', []))
check('#include "chaosselfsync.h"' in new_map, 'map.cpp includes the header')
i_branch = new_map.find('if(tile && tile->hasThing(localPlayer)) {')
i_centre = new_map.find('const Position centre = g_map.getCentralPosition();', i_branch)
i_decide = new_map.find('chaos::selfsync::decide(', i_centre)
i_remove = new_map.find('g_map.removeThing(localPlayer);', i_decide)
i_add = new_map.find('g_map.addThing(localPlayer, centre, -1);', i_remove)
i_log = new_map.find('g_logger.warning(', i_add)
i_ret = new_map.find('return;', i_log)
i_stock = new_map.find('Position oldPos = localPlayer->getPosition();', i_ret)
check(min(i_branch, i_centre, i_decide, i_remove, i_add, i_log, i_ret, i_stock) >= 0,
      'branch order: test, centre now, decide, remove, add at the centre, warning, return, then the stock repair')
check('[selfsync] own character was on' in new_map, 'the warning names the repair')
check(text.count('base patch 0242') >= 2, 'the changes carry a base patch 0242 comment')
for f in files:
    if f > NAME:
        other = open(os.path.join(PATCHES, f), encoding='utf-8').read()
        gone = [l for l in other.splitlines() if l.startswith('-') and not l.startswith('---')]
        check(not any('selfsync' in l for l in gone), 'no later patch removes it: ' + f)

if testskip.which('patch'):
    tmp = tempfile.mkdtemp(prefix='p0242_')
    try:
        for f, hs in h.items():
            if f.endswith('chaosselfsync.h'):
                continue  # new file
            path = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as out:
                for old, _ in hs:
                    out.write('// filler\n' * 40)
                    out.write('\n'.join(old) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            check(os.path.isfile(os.path.join(tmp, 'src/client/chaosselfsync.h')), 'the header is created')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tree = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if tree:
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'dry run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('own character follows the server centre (0242): ok')
