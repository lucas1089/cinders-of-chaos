#!/usr/bin/env python3
"""Guard for client base patch 0251: a player's diagonal step in a straight step's time while the server says so (O1005).

The patch adds src/client/chaosdiagstep.h (pure, tested by client/tools/chaosdiagstep_test.cpp) and reads it in
Creature::getStepDuration and the three path finders of map.cpp; the flag is Game::setChaosDiagonalSameStep (Lua
g_game.setChaosDiagonalSameStep, set by the client module game_walkrules from the server's extended opcode 112). This
test reads the patch text and checks that
  * it is the only patch numbered 0251 and touches only its files,
  * the only removed lines are the 7/5 line of getStepDuration and the three 1.4 path costs of base patch 0029,
  * getStepDuration asks the header only for a player (chaosPlayer), with the 0029 numbers 7 / 5 and the flag,
  * the flag is false in the engine (an older server without the message keeps 7/5), with its Lua binding,
  * the header is pure and its rule is the server's ChaosFreestep::playerDiagonalStep of src-patch 0101,
  * the opcode it names is ChaosOpcodes.walkRules of server chaos_constants.lua and the module game_walkrules reads it,
  * no later patch removes one of its lines,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with 0001-0250 applied> it also runs patch --dry-run on the real tree (client/BASE.md "0251").
Run: python3 -I client/tools/diagstep_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0251-diagonal-same-step.patch'
FILES = ['src/client/chaosdiagstep.h', 'src/client/creature.cpp', 'src/client/game.h',
         'src/client/luafunctions_client.cpp', 'src/client/map.cpp']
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


def added(h, f):
    return '\n'.join('\n'.join(n) for _, n in h.get(f, []))


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0251-')] == [NAME], 'one patch numbered 0251')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
body = text[text.index('\ndiff ') + 1:]
touched = sorted(l[6:].split()[0] for l in body.splitlines() if l.startswith('+++ b/'))
check(touched == sorted(FILES), 'files: %s' % touched)
removed = [l[1:].strip() for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed[0] == 'interval = interval * ChaosPlayerDiagonalNum / ChaosPlayerDiagonalDen;' and len(removed) == 4,
      'removed: the 7/5 line and the path costs only: %r' % removed)
check(all('1.4f' in r for r in removed[1:]), 'the three removed path lines are the 0029 costs')
h = hunks(body)

cr = added(h, 'src/client/creature.cpp')
check('#include "chaosdiagstep.h"' in cr, 'creature.cpp includes the header')
check(re.search(r'if \(chaosPlayer\)\s*interval = chaos::diagstep::playerDiagonal\(interval, '
                r'g_game\.isChaosDiagonalSameStep\(\), ChaosPlayerDiagonalNum,\s*ChaosPlayerDiagonalDen\);', cr)
      is not None, 'getStepDuration: only a player, the 0029 numbers and the flag')
mp = added(h, 'src/client/map.cpp')
check(mp.count('chaos::diagstep::pathCost(g_game.isChaosDiagonalSameStep())') == 3, 'the three path finders read the flag')
gh = added(h, 'src/client/game.h')
check('bool m_chaosDiagonalSameStep = false;' in gh, 'false in the engine until the server says so')
lf = added(h, 'src/client/luafunctions_client.cpp')
check('"setChaosDiagonalSameStep", &Game::setChaosDiagonalSameStep' in lf and
      '"isChaosDiagonalSameStep", &Game::isChaosDiagonalSameStep' in lf, 'Lua bindings')

hdr = added(h, 'src/client/chaosdiagstep.h')
check('#include' not in hdr, 'the header is pure (no include)')
check('if (sameStep || den <= 0)\n        return straight;\n    return straight * num / den;' in hdr,
      'the rule of the header')
srv = open(os.path.join(ROOT, 'server', 'src-patches', '0101-freestep.patch'), encoding='utf-8').read()
check('if (sameStep || den <= 0) {\n+\t\treturn straight;\n+\t}\n+\treturn straight * num / den;' in srv,
      'the same rule as the server playerDiagonalStep (src-patch 0101)')
p29 = open(os.path.join(PATCHES, '0029-movement-speed.patch'), encoding='utf-8').read()
check('ChaosPlayerDiagonalNum = 7;' in p29 and 'ChaosPlayerDiagonalDen = 5;' in p29, '0029 still holds 7 / 5')

const = open(os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'chaos_constants.lua'), encoding='utf-8').read()
m = re.search(r'^ChaosOpcodes\.walkRules = (\d+)', const, re.M)
check(m is not None and m.group(1) == '112', 'ChaosOpcodes.walkRules = 112')
check('opcode 112' in text.split('\ndiff ')[0], 'the header comment names opcode 112')
mod = os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_walkrules', 'walkrules.lua')
mtext = open(mod, encoding='utf-8').read() if os.path.isfile(mod) else ''
check('OPCODE = 112' in mtext and 'setChaosDiagonalSameStep' in mtext, 'game_walkrules reads 112 and sets the flag')
check(text.count('base patch 0251') >= 6, 'the changes carry a base patch 0251 comment')

for f in files:
    if f > NAME:
        other = open(os.path.join(PATCHES, f), encoding='utf-8').read()
        gone = [l for l in other.splitlines() if l.startswith('-') and not l.startswith('---')]
        check(not any('diagstep' in l or 'DiagonalSameStep' in l for l in gone), 'no later patch removes it: ' + f)

if testskip.which('patch'):
    tmp = tempfile.mkdtemp(prefix='p0251_')
    try:
        for f, hs in h.items():
            if f.endswith('chaosdiagstep.h'):
                continue  # new file
            path = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8', newline='') as out:
                for old, _ in hs:
                    out.write('// filler\n' * 40)
                    out.write('\n'.join(old) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            check(os.path.isfile(os.path.join(tmp, 'src/client/chaosdiagstep.h')), 'the header is created')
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
print('diagonal same step (0251): ok')
