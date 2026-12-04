#!/usr/bin/env python3
"""Test of install_owner_monsters.py (O841, step `ownermonsters`): python3 -I server/tools/install_owner_monsters_test.py

The committed swaps against the plans (the plan, its old monster and packs exist; every new monster is a file of ours of
gen_owner_monsters.py, inside its hunt's band by the audit's slack), the committed map (the stand-in look of the file, the new look 3747),
then the step on a synthetic server folder: below pair 94 nothing changes (a WARNING), at 94 the chosen packs move by the share (file
order, whole blocks only, a mixed block, an apex block and another plan's blocks untouched) with the mark chaosowner, the monster file
moves from its stand-in look to the new one, the bounty pool gets the counts of the spawn file and a row for the new monster in its
order, a second run changes nothing, a rerun after `contentareas` wrote the plain blocks again moves the same blocks, --dry-run writes
nothing, a plan without blocks, a new monster without a file and a file whose look is neither of its map row stop the step; the step
runs right after apexhunts in install_all.py."""
import collections
import csv
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_owner_monsters as X  # noqa: E402

PLANS = os.path.join(HERE, 'areaplan', 'plans')
failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def block(plan, name, cx, n=3, extra=''):
    mons = ''.join('\t\t<monster name="%s" x="%d" y="0" z="7" spawntime="75" />\n' % (name, i) for i in range(n))
    tag = ' chaoscontent="%s"' % plan if plan else ''
    return '\t<spawn centerx="%d" centery="100" centerz="7" radius="1"%s%s>\n%s\t</spawn>\n' % (cx, tag, extra, mons)


MONSTER = '''<?xml version="1.0" encoding="UTF-8"?>
<monster name="%s" nameDescription="x" race="undead" experience="%d" speed="36" manacost="0">
	<health now="%d" max="%d"/>
	<look type="%d" corpse="6068"/>
	<level min="%d" max="%d"/>
</monster>
'''
POOL = '''return {
	hunt = {
		{name = "Rat", level = 4, exp = 5, health = 20, spawns = 548, look = 21},
		{name = "Old A", level = 1400, exp = 1, health = 1, spawns = 99, look = 10},
		{name = "Zed", level = 1500, exp = 1, health = 1, spawns = 9, look = 12},
	},
	bosses = {
	},
}
'''


def setup(root, pair):
    data = os.path.join(root, 'data')
    os.makedirs(os.path.join(data, 'world'))
    os.makedirs(os.path.join(data, 'monster', 'monsters', 'chaos'))
    os.makedirs(os.path.join(data, 'scripts', 'chaos'))
    open(os.path.join(root, 'config.lua'), 'w').write('mapName = "m"\n' + ('chaosClientPair = %d\n' % pair if pair else ''))
    open(os.path.join(data, 'world', 'm.otbm'), 'wb').write(b'')
    sp = ('<?xml version="1.0"?>\n<spawns>\n' + block(None, 'Old A', 1) + ''.join(block('p1', 'Old A', 10 + i) for i in range(3))
          + block('p1', 'Zed', 20) + block('p2', 'Old A', 30) + block('p1', 'Old A', 35, extra=' chaosapex="Old B"')
          + block('p1', 'Old A', 40).replace('<monster name="Old A" x="2"', '<monster name="Zed" x="2"') + '</spawns>\n')
    open(os.path.join(data, 'world', 'm-spawn.xml'), 'w', encoding='latin-1').write(sp)
    open(os.path.join(data, 'monster', 'monsters', 'chaos', 'g.xml'), 'w').write(MONSTER % ('New One', 33100, 29300, 29300, 900, 1430, 1470))
    mp = os.path.join(root, 'looks.csv')
    with open(mp, 'w', newline='') as f:
        f.write('monster,look,new_look\nNew One,900,3747\n')
    open(os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua'), 'w').write(POOL)
    sw = os.path.join(root, 'swaps.csv')
    with open(sw, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['plan', 'old', 'new', 'share'])
        w.writerow(['p1', 'Old A', 'New One', '1'])
    return data, sw, mp


def read(p):
    return open(p, encoding='latin-1').read()


def main():
    # ---- the committed files
    swaps = X.read_swaps()
    plans = {}
    for name in os.listdir(PLANS):
        p = json.load(open(os.path.join(PLANS, name), encoding='utf-8'))
        plans[p['id']] = p
    sys.path.insert(0, os.path.join(X.REPO, 'client', 'tools', 'sprites'))
    import gen_owner_monsters as G
    lv = {m: l for _k, m, l, _f in G.MONSTERS}
    check(sorted({s[2] for s in swaps}) == sorted(lv), 'every monster of gen_owner_monsters.py spawns')
    check([(s[0], s[1], s[2], s[3]) for s in swaps] == [('hushbone_barrows', 'Rimeshroud Revenant', 'Ghoul Shaman', 1.0)],
          'the Ghoul Shaman takes the Rimeshroud Revenant packs of Hushbone Barrows: %s' % swaps)
    for plan, old, new, share in swaps:
        p = plans.get(plan)
        check(p is not None, '%s is a plan' % plan)
        if p is None:
            continue
        c = collections.Counter()
        for s in p['spawns']:
            c[s['monster']] += s['count']
        check(c[old] > 0, '%s: %s is a monster of the plan' % (plan, old))
        lo, hi = p['level']
        check(lo * 0.8 <= lv[new] <= hi * 1.2, '%s: %s (%d) inside the band %d-%d by the slack 0.2' % (plan, new, lv[new], lo, hi))
    looks = X.read_map()
    check(looks == {'Ghoul Shaman': (3234, 3747)}, 'the committed map: %s' % looks)
    check(G.file_look('ghoul_shaman.xml') == 3234, 'the committed file keeps the stand-in look 3234')
    check(client_pair.PAIR_GHOUL == 94 and client_pair.PAIR_GHOUL == G.PAIR, 'the gate is pair 94, the client tool says the same')
    sys.path.insert(0, HERE)
    import install_all as A
    check(A.STEPS.index('ownermonsters') == A.STEPS.index('apexhunts') + 1, 'install_all: the step runs right after apexhunts')
    check('ownermonsters' in A.__doc__ and 'install_owner_monsters.py' in A.__doc__, 'install_all: the docstring lists the step')

    tmp = tempfile.mkdtemp(prefix='o841owner')
    try:
        # ---- below pair 94
        data, sw, mp = setup(os.path.join(tmp, 's93'), 93)
        spf = os.path.join(data, 'world', 'm-spawn.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'below 94: exit 0')
        check(read(spf) == before, 'below 94: nothing written')
        # ---- at pair 94
        data, sw, mp = setup(os.path.join(tmp, 's94'), 94)
        spf, pool = os.path.join(data, 'world', 'm-spawn.xml'), os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua')
        g = os.path.join(data, 'monster', 'monsters', 'chaos', 'g.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp, '--dry-run']) == 0 and read(spf) == before and '"900"' in read(g),
              'dry run writes nothing')
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'the step runs')
        check('<look type="3747"' in read(g), 'the monster file wears the new look')
        t = read(spf)
        blocks = X.X.BLOCK.findall(t)
        names = [sorted(set(n for _a, n, _c in X.X.MON.findall(b))) for b in blocks]
        check(names == [['Old A'], ['New One'], ['New One'], ['New One'], ['Zed'], ['Old A'], ['Old A'], ['Old A', 'Zed']],
              'the moved blocks: %s' % names)
        check(all('chaosowner="Old A"' in blocks[i] for i in (1, 2, 3)) and 'chaosowner' not in blocks[0] + blocks[5] + blocks[6],
              'the mark, an apex block untouched')
        pt = open(pool, encoding='utf-8').read()
        rows = [(m.group(1), int(m.group(2)), int(m.group(5)), int(m.group(6))) for m in X.X.POOL_ROW.finditer(pt)]
        check(rows == [('Rat', 4, 548, 21), ('Old A', 1400, 11, 10), ('New One', 1450, 9, 3747), ('Zed', 1500, 9, 12)],
              'the pool: %s' % rows)
        t1, p1 = read(spf), open(pool, encoding='utf-8').read()
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0 and read(spf) == t1 and open(pool, encoding='utf-8').read() == p1,
              'a second run changes nothing')
        open(spf, 'w', encoding='latin-1').write(before)
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0 and read(spf) == t1, 'the same blocks move again after contentareas')
        # ---- a later step (obliquemonsters, O847) moved the new monster on: a rerun counts it as done and keeps that look in the pool
        lp = os.path.join(tmp, 'later.csv')
        with open(lp, 'w', newline='') as f:
            f.write('monster,look,new_look\nNew One,900,3800\n')
        g0 = read(g)
        open(g, 'w').write(g0.replace('type="3747"', 'type="3800"'))
        open(pool, 'w', encoding='utf-8').write(p1.replace('look = 3747', 'look = 3800'))
        gt, p2 = read(g), open(pool, encoding='utf-8').read()
        check(X.main([data, '--swaps', sw, '--map', mp, '--later', lp]) == 0 and read(g) == gt
              and open(pool, encoding='utf-8').read() == p2 and read(spf) == t1, 'a later look counts as done, file and pool kept')
        check(X.main([data, '--swaps', sw, '--map', mp, '--later', mp]) == 1, 'without that later map the look stops the step')
        check(X.read_later().get('Ghoul Shaman') == 3754, 'the committed later map: the Ghoul Shaman on 3754 at pair 96 (%s)' % X.read_later())
        open(g, 'w').write(gt.replace('type="3800"', 'type="3747"'))
        open(pool, 'w', encoding='utf-8').write(p1)
        # ---- refusals
        with open(sw, 'a') as f:
            f.write('p9,Old A,New One,1\n')
        check(X.main([data, '--swaps', sw, '--map', mp]) == 1, 'a plan without blocks stops the step')
        data2, sw2, mp2 = setup(os.path.join(tmp, 'nofile'), 94)
        os.remove(os.path.join(data2, 'monster', 'monsters', 'chaos', 'g.xml'))
        check(X.main([data2, '--swaps', sw2, '--map', mp2]) == 1, 'a new monster without a file stops the step')
        data3, sw3, mp3 = setup(os.path.join(tmp, 'otherlook'), 94)
        g3 = os.path.join(data3, 'monster', 'monsters', 'chaos', 'g.xml')
        g3t = read(g3).replace('type="900"', 'type="77"')
        open(g3, 'w').write(g3t)
        before3 = read(os.path.join(data3, 'world', 'm-spawn.xml'))
        check(X.main([data3, '--swaps', sw3, '--map', mp3]) == 1 and read(os.path.join(data3, 'world', 'm-spawn.xml')) == before3,
              'a file with another look stops the step, nothing written')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('install_owner_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
