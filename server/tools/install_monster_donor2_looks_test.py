#!/usr/bin/env python3
"""python3 -I server/tools/install_monster_donor2_looks_test.py : install_monster_donor2_looks.py (O1062; install step
`monsterdonor2looks`) on the shipped map and on a synthetic server folder: the map (seventeen hunt monsters on the outfits 3779-3795 of
gen_donor2_monsters.py, each old look the one the committed pool gives it, none in an earlier look map), the client pair guard end to end
(pair 121 or missing: nothing written and a WARNING line; pair 122: base XML and Lua monsters and the pool rows move, colours stay),
idempotent, a file with another look stops the step, a missing file stops it, --dry-run writes nothing, gen_bounty_pool.py turns a new
look back to the old one, the audits read the map at pair 122 (no shared look, every look moves while it stands, none crowded), the step
runs right after campaignbossart. No base server needed."""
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
import install_monster_donor2_looks as M  # noqa: E402
import gen_bounty_pool as G  # noqa: E402
import audit_shared_looks as S  # noqa: E402
import audit_idle_looks as I  # noqa: E402
import gen_donor2_monsters as P  # noqa: E402

TMP = tempfile.mkdtemp(prefix='donor2looks_')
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



T = 'install_monster_donor2_looks.py'
rows = M.read_map()
check([r[0] for r in rows] == [m for _k, _d, m in P.MONSTERS], 'the map follows MONSTERS of gen_donor2_monsters.py')
check([r[2] for r in rows] == list(range(3779, 3796)), 'the new looks: outfits 3779-3795')
check(C.PAIR_DONOR2 == 122 and P.PAIR == 122 and P.FIRST_NEW == 3779, 'the step needs pair 122, whose new outfits start at 3779')
pool_rows = {r['name']: r for r in S.pool_rows()}
for name, old, new in rows:
    check(name in pool_rows and pool_rows[name]['look'] == old, '%s: a hunt monster of the pool on look %d' % (name, old))
earlier = M.earlier_looks()
check(all(n not in earlier for n, _o, _n in rows), 'no monster of the map wears a look of an earlier step')

rc_ = S.load_recolour()
for name, old, new in rows:
    check(S.look_at_pair(name, old, 121, rc_) == old and S.look_at_pair(name, old, 122, rc_) == new,
          'audit_shared_looks: %s wears %d at pair 121 and %d at pair 122' % (name, old, new))
for pair in (121, C.PAIR_DONOR2):
    check(S.check_pool(pair=pair) == [], 'no shared look at pair %d: %s' % (pair, S.check_pool(pair=pair)))
    check(I.check_pool(pair=pair) == [], 'every hunt monster moves while it stands at pair %d: %s' % (pair, I.check_pool(pair=pair)))
    check(I.check_crowded(pair=pair) == [], 'no crowded look at pair %d' % pair)
idle = I.load_idle()
for n in range(3779, 3796):
    check(idle.get(n, (False,))[0] and idle[n][1] >= 4, 'look_idle.csv: %d has an idle group of 4 or more that moves' % n)
at122 = {r['name']: r['look'] for r in I.donor_rows(S.pool_rows(), 122)[0]}
worn = {}
for n, lk in at122.items():
    worn.setdefault(lk, []).append(n)
check(all(worn.get(new) == [name] for name, _o, new in rows), 'every new look is worn by its monster alone at pair 122')

BX = [(n, o) for n, o, _ in rows[:10]] + [('Gargoyle', 95)]
BL = [(n, o) for n, o, _ in rows[10:]]
ptext = pool_text([(n, o, ', head = 78' if i == 0 else '') for i, (n, o, _) in enumerate(rows)] + [('Gargoyle', 95, '')])
for pair in (None, 121):
    d = server(pair, BX, BL, [], ptext)
    before = snapshot(d)
    rc, out = run(T, os.path.join(d, 'data'))
    check(rc == 0 and 'WARNING: monsterdonor2looks skipped' in out and 'client pair 122' in out and snapshot(d) == before,
          'pair %s: warning, exit 0, nothing written' % pair)
d = server(122, BX, BL, [], ptext)
before = snapshot(d)
rc, out = run(T, os.path.join(d, 'data'), '--dry-run')
check(rc == 0 and 'dry run' in out and snapshot(d) == before, 'pair 122 --dry-run writes nothing')
rc, out = run(T, os.path.join(d, 'data'))
check(rc == 0 and '17 moved to their new look' in out and '17 rows moved' in out, 'pair 122: the files and pool rows move (%s)' % out.strip())
mon = os.path.join(d, 'data', 'monster')
want = {n: nl for n, _o, nl in rows}
want['Gargoyle'] = 95
check(looks(mon) == want, 'the monsters wear their new looks, the others keep theirs: %s' % looks(mon))
got = open(os.path.join(d, 'data', 'scripts', 'chaos', 'bounty_pool.lua')).read()
check('look = 3779, head = 78' in got and re.search(r'"Gargoyle".*look = 95\}', got), 'the pool rows follow, colours stay')
after = snapshot(d)
rc, out = run(T, os.path.join(d, 'data'))
check(rc == 0 and '0 moved to their new look, 17 already there' in out and snapshot(d) == after, 'a second run changes nothing')
d3 = server(122, [(rows[0][0], 777)] + BX[1:], BL, [], ptext)
b3 = snapshot(d3)
rc, out = run(T, os.path.join(d3, 'data'))
check(rc == 1 and 'ERROR %s' % rows[0][0] in out and 'has look 777' in out and snapshot(d3) == b3, 'an unknown look stops the step')
rc, out = run(T, os.path.join(server(122, BX, [], [], ptext), 'data'))
check(rc == 1 and 'no monster file' in out, 'a missing monster file stops the step')

for name, old, new in rows:
    check(G.committed_look(name, new) == old and G.committed_look(name, old) == old, 'gen_bounty_pool: %s turns back from %d to %d' % (name, new, old))

import install_all as A  # noqa: E402
check(A.STEPS.index('monsterdonor2looks') == A.STEPS.index('campaignbossart') + 1, 'install_all: the step runs right after campaignbossart')
check('monsterdonor2looks' in A.LOOK_STEPS and callable(getattr(A, 'step_monsterdonor2looks', None))
      and 'install_monster_donor2_looks.py' in A.__doc__, 'the step function exists, the docstring lists it, a look step')

shutil.rmtree(TMP, ignore_errors=True)
print('install_monster_donor2_looks_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
