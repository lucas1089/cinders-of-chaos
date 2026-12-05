#!/usr/bin/env python3
"""python3 -I server/tools/install_monster_realmwar_looks_test.py : install_monster_realmwar_looks.py (O864; install step `realmwarbosses`)
on the shipped map and on a synthetic server folder: the map (the Fallen Seraph, the Lord of the Pit and the Chaos Angel on the outfits 3759-3761 of
gen_realm_bosses.py, each old look the stand-in its file of ours gives it; no earlier step), the client pair guard end to end (pair 98
or missing: nothing written and a WARNING line; pair 99: both files move, a base monster on the same stand-in look keeps it),
idempotent, a file with another look stops the step, a missing file stops it, --dry-run writes nothing, the step runs right after
obliquemonsters. No base server needed."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites'))
import client_pair as C  # noqa: E402
import install_monster_realmwar_looks as M  # noqa: E402
import gen_bounty_pool as G  # noqa: E402
import gen_realm_bosses as P  # noqa: E402

TOOL = os.path.join(HERE, 'install_monster_realmwar_looks.py')
TMP = tempfile.mkdtemp(prefix='realmlooks_')
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def run(tool, *args):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, tool)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    return p.returncode, p.stdout


def xml(name, look):
    return '<?xml version="1.0"?>\n<monster name="%s" nameDescription="a %s" race="blood" experience="5" speed="100">\n' \
           '\t<health now="100" max="100"/>\n\t<look type="%d" head="10" body="20" corpse="6068"/>\n</monster>\n' % (name, name, look)


def lua(name, look):
    return 'local mType = Game.createMonsterType("%s")\nlocal monster = {}\nmonster.description = "a %s"\n' \
           'monster.outfit = {\n\tlookType = %d,\n\tlookHead = 10,\n\tlookAddons = 0,\n}\nmonster.health = 100\nmType:register(monster)\n' % (name, name, look)


def pool_text(rows_):
    return 'return {\n\thunt = {\n' + ''.join(
        '\t\t{name = "%s", level = 5, exp = 1, health = 9, spawns = 9, look = %d%s},\n' % r for r in rows_) + '\t},\n\tbosses = {\n\t},\n}\n'


def server(pair, base_xml, base_lua, ours, pool=None):
    d = tempfile.mkdtemp(dir=TMP)
    if pair is not None:
        open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = %d\n' % pair)
    mon = os.path.join(d, 'data', 'monster')
    for sub, items, make in (('monsters/misc', base_xml, xml), ('lua/misc', base_lua, lua), ('monsters/chaos', ours, xml)):
        os.makedirs(os.path.join(mon, sub))
        for name, look in items:
            open(os.path.join(mon, sub, name.lower().replace(' ', '_') + ('.lua' if make is lua else '.xml')), 'w').write(make(name, look))
    if pool is not None:
        os.makedirs(os.path.join(d, 'data', 'scripts', 'chaos'))
        open(os.path.join(d, 'data', 'scripts', 'chaos', 'bounty_pool.lua'), 'w').write(pool)
    return d


def snapshot(d):
    out = {}
    for dp, _dn, fs in os.walk(d):
        for f in fs:
            out[os.path.join(dp, f)] = open(os.path.join(dp, f), 'rb').read()
    return out


def looks(mon):
    out = {}
    for dp, _dn, fs in os.walk(mon):
        for f in fs:
            text = open(os.path.join(dp, f)).read()
            m = re.search(r'<look type="(\d+)"', text) or re.search(r'lookType = (\d+)', text)
            n = re.search(r'<monster name="([^"]+)"', text) or re.search(r'createMonsterType\("([^"]+)"', text)
            if m and n:
                out[n.group(1)] = int(m.group(1))
    return out


# ---- the shipped map
rows = M.read_map()
check(rows == [('Fallen Seraph', 1488, 3759), ('Lord of the Pit', 1536, 3760), ('Chaos Angel', 1488, 3761)], 'the map: %s' % rows)
check(C.PAIR_REALM_BOSSES == 99 and P.PAIR == 99 and P.FIRST_NEW == 3759, 'the step needs pair 99, whose new outfits start at 3759')
check([int(r['new']) for r in P.rows()] == [r[2] for r in rows], 'the outfits are the table rows of gen_realm_bosses.py')
check([r[0] for r in rows] == [m for _k, m in P.MONSTERS], 'the map follows MONSTERS of gen_realm_bosses.py')
check(M.earlier_looks() == {}, 'no earlier step gave the bosses a look')
for name, old, _new in rows:
    f = os.path.join(HERE, '..', 'data', 'monster', 'monsters', 'chaos', 'realmwar', name.lower().replace(' ', '_') + '.xml')
    check(re.search(r'<look type="%d"' % old, open(f).read()) is not None, 'the repository file of %s keeps the stand-in %d' % (name, old))

# ---- the guard and the step end to end (synthetic server: the three boss files of ours, a base monster on the same stand-in look)
BX = [('Kaelgor the Infernal Warlord', 1536)]
OURS = [('Fallen Seraph', 1488), ('Lord of the Pit', 1536), ('Chaos Angel', 1488)]
for pair in (None, 97, 98):
    d = server(pair, BX, [], OURS)
    before = snapshot(d)
    rc, out = run('install_monster_realmwar_looks.py', os.path.join(d, 'data'))
    check(rc == 0 and 'WARNING: realmwarbosses skipped' in out and 'client pair 99' in out and snapshot(d) == before,
          'pair %s: warning, exit 0, nothing written (%s)' % (pair, out.strip()))
d = server(99, BX, [], OURS)
before = snapshot(d)
rc, out = run('install_monster_realmwar_looks.py', os.path.join(d, 'data'), '--dry-run')
check(rc == 0 and 'dry run' in out and snapshot(d) == before, 'pair 99 --dry-run writes nothing')
rc, out = run('install_monster_realmwar_looks.py', os.path.join(d, 'data'))
check(rc == 0 and '3 moved to their new look' in out, 'pair 99: the three files move (%s)' % out.strip())
mon = os.path.join(d, 'data', 'monster')
check(looks(mon) == {'Fallen Seraph': 3759, 'Lord of the Pit': 3760, 'Chaos Angel': 3761, 'Kaelgor the Infernal Warlord': 1536},
      'the bosses wear their new looks, a base monster on the same stand-in keeps it: %s' % looks(mon))
after = snapshot(d)
rc, out = run('install_monster_realmwar_looks.py', os.path.join(d, 'data'))
check(rc == 0 and '0 moved to their new look, 3 already there' in out and snapshot(d) == after, 'a second run changes nothing')
d3 = server(99, BX, [], [('Fallen Seraph', 777), ('Lord of the Pit', 1536), ('Chaos Angel', 1488)])
b3 = snapshot(d3)
rc, out = run('install_monster_realmwar_looks.py', os.path.join(d3, 'data'))
check(rc == 1 and 'ERROR Fallen Seraph' in out and 'has look 777' in out and snapshot(d3) == b3, 'a look that is none of the known ones stops the step')
rc, out = run('install_monster_realmwar_looks.py', os.path.join(server(99, BX, [], OURS[:1]), 'data'))
check(rc == 1 and 'ERROR Lord of the Pit: no monster file' in out, 'a missing monster file stops the step')

# ---- the install step is wired after the oblique step
import install_all as A  # noqa: E402
check(A.STEPS.index('realmwarbosses') == A.STEPS.index('obliquemonsters') + 1, 'install_all: the step runs right after obliquemonsters')
check(callable(getattr(A, 'step_realmwarbosses', None)) and 'install_monster_realmwar_looks.py' in A.__doc__,
      'the step function exists, the docstring lists the step')

shutil.rmtree(TMP, ignore_errors=True)
print('install_monster_realmwar_looks_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
