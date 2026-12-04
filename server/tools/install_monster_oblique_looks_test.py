#!/usr/bin/env python3
"""python3 -I server/tools/install_monster_oblique_looks_test.py : install_monster_oblique_looks.py (O847; install step `obliquemonsters`)
on the shipped map and on a synthetic server folder: the map (eleven monsters on the outfits 3748-3758 of gen_oblique_monsters.py, each
old look the one its file of ours or the committed pool gives it; the earlier looks it replaces: the Ironbound Troll's recolour copy 3390,
Kaelgor 3345 and Nyxareth 3296 of the look swaps, the Ghoul Shaman's 3747 of the owner step), the client pair guard end to end (pair 95 or
missing: nothing written and a WARNING line; pair 96: base XML and Lua monsters, files of ours on an earlier pair's look and the pool rows
move, colours stay, a missing pool row is passed over), idempotent, a file with another look stops the step, a missing file stops it,
--dry-run writes nothing, the earlier steps (monsterrecolour, monsterswaplooks) meet the pair 96 look on a second run as done,
gen_bounty_pool.py turns a new look back to the old one, the audits read the map at pair 96 (no shared look, every look moves while it
stands, none crowded), the step runs right after ownermonsters. No base server needed."""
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
import install_monster_oblique_looks as M  # noqa: E402
import gen_bounty_pool as G  # noqa: E402
import audit_shared_looks as S  # noqa: E402
import audit_idle_looks as I  # noqa: E402
import gen_oblique_monsters as P  # noqa: E402

TOOL = os.path.join(HERE, 'install_monster_oblique_looks.py')
TMP = tempfile.mkdtemp(prefix='obliquelooks_')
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
names = ['Fury', 'Elite Ice Witch', 'Greater Death Minion', 'Cobra Assassin', 'Lizard Magistrate', 'Ironbound Troll', 'Ghoul Shaman',
         'Ice Lich', 'Plague Warbringer', 'Kaelgor the Infernal Warlord', 'Nyxareth the Void Archon']
check([r[0] for r in rows] == names, 'the eleven monsters, in outfit order')
check([r[2] for r in rows] == list(range(3748, 3759)), 'the new looks: outfits 3748-3758')
check(C.PAIR_OBLIQUE_MONSTERS == 96 and P.PAIR == 96 and P.FIRST_NEW == 3748, 'the step needs pair 96, whose new outfits start at 3748')
check([int(r['new']) for r in P.rows()] == [r[2] for r in rows], 'the outfits are the table rows of gen_oblique_monsters.py')
check([r[0] for r in rows] == [m for _k, m in P.MONSTERS], 'the map follows MONSTERS of gen_oblique_monsters.py')
pool_rows = {r['name']: r for r in S.pool_rows()}
lv = P.D.P.pool_levels()
for name, old, new in rows:
    if name in P.POOLED_BY_STEP or name.startswith(('Kaelgor', 'Nyxareth')):
        check(name not in pool_rows, '%s: no row of the committed pool' % name)
    else:
        check(name in pool_rows and pool_rows[name]['look'] == old and name in lv, '%s: a hunt monster of the pool on look %d' % (name, old))
earlier = M.earlier_looks()
check(earlier.get('Ironbound Troll') == {3390} and earlier.get('Kaelgor the Infernal Warlord') == {3345}
      and earlier.get('Nyxareth the Void Archon') == {3296} and earlier.get('Ghoul Shaman') == {3747},
      'the earlier looks it replaces: recolour, look swaps, the owner step (%s)' % {n: earlier.get(n) for n in names if n in earlier})
check(all(n not in earlier for n in names if n not in ('Ironbound Troll', 'Kaelgor the Infernal Warlord', 'Nyxareth the Void Archon',
                                                        'Ghoul Shaman')), 'the other monsters wear no look of an earlier step')

# ---- the audits read the map: the earlier look below pair 96, the new one from it
rc_ = S.load_recolour()
for name, old, new in rows:
    at = S.look_at_pair(name, old, 95, rc_)
    check(at in earlier.get(name, {old}) and S.look_at_pair(name, old, 96, rc_) == new and S.look_at_pair(name, at, 96, rc_) == new,
          'audit_shared_looks: %s wears %d at pair 95 and %d at pair 96' % (name, at, new))
    check(S.look_at_pair(name, new, 95, rc_) == at, 'a file written for pair 96 reads as the pair 95 look for pair 95 (%s)' % name)
for pair in (95, C.PAIR_OBLIQUE_MONSTERS):
    check(S.check_pool(pair=pair) == [], 'no shared look at pair %d: %s' % (pair, S.check_pool(pair=pair)))
    check(I.check_pool(pair=pair) == [], 'every hunt monster moves while it stands at pair %d: %s' % (pair, I.check_pool(pair=pair)))
    check(I.check_crowded(pair=pair) == [], 'no crowded look at pair %d' % pair)
idle = I.load_idle()
for n in range(3748, 3759):
    check(idle.get(n, (False,))[0] and idle[n][1] == 4, 'look_idle.csv: %d has an idle group of 4 that moves' % n)
at96 = {r['name']: r['look'] for r in I.donor_rows(S.pool_rows(), C.PAIR_OBLIQUE_MONSTERS)[0]}
at95 = {r['name']: r['look'] for r in I.donor_rows(S.pool_rows(), 95)[0]}
pooled = {r[0] for r in rows if r[0] in pool_rows}
check({n for n in at96 if at96[n] != at95[n]} == pooled and all(at96[n] == new for n, _o, new in rows if n in pooled),
      'the pool reads the same at pair 95 and 96 but for the pooled monsters of the map')
worn = {}
for n, lk in at96.items():
    worn.setdefault(lk, []).append(n)
check(all(worn[new] == [name] for name, _o, new in rows if name in pooled), 'every new look is worn by its monster alone at pair 96')
inst = [r for r in S.pool_rows()] + [{'name': 'Ghoul Shaman', 'look': 3747, 'spawns': 9}]
check(any(r['name'] == 'Ghoul Shaman' and r['look'] == 3754 for r in I.donor_rows(inst, 96)[0])
      and any(r['name'] == 'Ghoul Shaman' and r['look'] == 3747 for r in I.donor_rows(inst, 95)[0]),
      'an installed pool row of the owner step (3747) reads 3747 at pair 95, 3754 at pair 96')

# ---- the guard and the step end to end (synthetic server: base XML and Lua monsters, files of ours on earlier looks)
BX = [('Fury', 149), ('Greater Death Minion', 65), ('Cobra Assassin', 1007), ('Ice Witch', 149)]
BL = [('Lizard Magistrate', 115), ('Plague Warbringer', 1421)]
OURS = [('Elite Ice Witch', 149), ('Ironbound Troll', 3390), ('Ghoul Shaman', 3747), ('Ice Lich', 3204),
        ('Kaelgor the Infernal Warlord', 3345), ('Nyxareth the Void Archon', 1538)]
ptext = pool_text([('Fury', 149, ', head = 78'), ('Elite Ice Witch', 149, ''), ('Ice Witch', 149, ''), ('Greater Death Minion', 65, ''),
                   ('Cobra Assassin', 1007, ''), ('Lizard Magistrate', 115, ''), ('Ironbound Troll', 3390, ''), ('Ice Lich', 3204, ''),
                   ('Plague Warbringer', 1421, '')])
for pair in (None, 94, 95):
    d = server(pair, BX, BL, OURS, ptext)
    before = snapshot(d)
    rc, out = run('install_monster_oblique_looks.py', os.path.join(d, 'data'))
    check(rc == 0 and 'WARNING: obliquemonsters skipped' in out and 'client pair 96' in out and snapshot(d) == before,
          'pair %s: warning, exit 0, nothing written' % pair)
d = server(96, BX, BL, OURS, ptext)
before = snapshot(d)
rc, out = run('install_monster_oblique_looks.py', os.path.join(d, 'data'), '--dry-run')
check(rc == 0 and 'dry run' in out and snapshot(d) == before, 'pair 96 --dry-run writes nothing')
rc, out = run('install_monster_oblique_looks.py', os.path.join(d, 'data'))
check(rc == 0 and '11 moved to their new look' in out and '8 rows moved' in out, 'pair 96: eleven files and eight pool rows move (%s)' % out.strip())
mon = os.path.join(d, 'data', 'monster')
want = {n: nl for n, _o, nl in rows}
want['Ice Witch'] = 149
check(looks(mon) == want, 'the monsters wear their new looks, the others keep theirs: %s' % looks(mon))
check('head="10"' in open(os.path.join(mon, 'monsters', 'misc', 'fury.xml')).read(), 'a base XML keeps its colour fields')
got = open(os.path.join(d, 'data', 'scripts', 'chaos', 'bounty_pool.lua')).read()
check('look = 3748, head = 78' in got and 'look = 3753}' in got and re.search(r'"Ice Witch".*look = 149\}', got)
      and 'Ghoul Shaman' not in got, 'the pool rows follow, a missing row is passed over')
after = snapshot(d)
rc, out = run('install_monster_oblique_looks.py', os.path.join(d, 'data'))
check(rc == 0 and '0 moved to their new look, 11 already there' in out and snapshot(d) == after, 'a second run changes nothing')
# the earlier steps meet the pair 96 look on a second run (an install_all.py update, or --only) as done
mp = os.path.join(TMP, 'recolour.csv')
open(mp, 'w').write('monster,look,new_look\nIronbound Troll,1495,3390\n')
rc, out = run('install_monster_recolour.py', os.path.join(d, 'data'), '--map', mp)
check(rc == 0 and '1 already there' in out and snapshot(d) == after, 'monsterrecolour: the Ironbound Troll on 3753 counts as done (%s)' % out.strip())
sp = os.path.join(TMP, 'swap.csv')
open(sp, 'w').write('monster,look,new_look\nKaelgor the Infernal Warlord,1536,3345\nNyxareth the Void Archon,1538,3296\n')
rc, out = run('install_monster_swap_looks.py', os.path.join(d, 'data'), '--map', sp)
check(rc == 0 and '2 already there' in out and snapshot(d) == after, 'monsterswaplooks: Kaelgor and Nyxareth on 3757 / 3758 count as done (%s)' % out.strip())
# a pool row the owner step added (3747) moves with the file
d2 = server(96, BX, BL, OURS, ptext.replace('\t},\n\tbosses', '\t\t{name = "Ghoul Shaman", level = 1450, exp = 1, health = 9, spawns = 9, look = 3747},\n\t},\n\tbosses'))
rc, out = run('install_monster_oblique_looks.py', os.path.join(d2, 'data'))
check(rc == 0 and '9 rows moved' in out and 'look = 3754}' in open(os.path.join(d2, 'data', 'scripts', 'chaos', 'bounty_pool.lua')).read(),
      'the Ghoul Shaman row of the owner step moves to 3754')
rc, out = run('install_monster_oblique_looks.py', os.path.join(server(99, BX, BL, OURS, ptext), 'data'))
check(rc == 0 and '11 moved' in out, 'pair 99 installs')
d3 = server(96, [('Fury', 777)] + BX[1:], BL, OURS, ptext)
b3 = snapshot(d3)
rc, out = run('install_monster_oblique_looks.py', os.path.join(d3, 'data'))
check(rc == 1 and 'ERROR Fury' in out and 'has look 777' in out and snapshot(d3) == b3, 'a look that is none of the known ones stops the step')
rc, out = run('install_monster_oblique_looks.py', os.path.join(server(96, BX, [], OURS, ptext), 'data'))
check(rc == 1 and 'ERROR Lizard Magistrate: no monster file' in out, 'a missing monster file stops the step')
rc, out = run('install_monster_oblique_looks.py', os.path.join(server(96, BX, BL, OURS, None), 'data'))
check(rc == 0 and 'bounty_pool.lua: not installed' in out and '11 moved' in out, 'no installed pool: skipped, the files move')

# ---- the pool generator gives the committed pool back from a server that wears the new looks
for name, old, new in rows:
    check(G.committed_look(name, new) == old and G.committed_look(name, old) == old, 'gen_bounty_pool: %s turns back from %d to %d' % (name, new, old))
check(G.committed_look('Ice Witch', 3749) == 3749, 'gen_bounty_pool: another monster is untouched')

# ---- the install step is wired after the owner step
import install_all as A  # noqa: E402
check(A.STEPS.index('obliquemonsters') == A.STEPS.index('ownermonsters') + 1, 'install_all: the step runs right after ownermonsters')
check(all(A.STEPS.index(s) < A.STEPS.index('obliquemonsters') for s in ('monsterrecolour', 'monsterswaplooks', 'monsterrelooklooks',
                                                                         'apexhunts', 'ownermonsters')), 'after every earlier look step')
check(callable(getattr(A, 'step_obliquemonsters', None)) and 'install_monster_oblique_looks.py' in A.__doc__,
      'the step function exists, the docstring lists the step')

shutil.rmtree(TMP, ignore_errors=True)
print('install_monster_oblique_looks_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
