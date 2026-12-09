#!/usr/bin/env python3
"""Test of install_banana_monsters.py (O948, step `bananamonsters`): python3 -I server/tools/install_banana_monsters_test.py

The committed swaps against the plans (the plan, its old monster and packs exist; every new monster is a file of ours of
gen_banana_monsters.py, inside its hunt's band by the audit's slack; the old monster keeps another hunt), the committed map (the
stand-in looks of the files, the new looks 3764-3765), then the step on a synthetic server folder: below pair 118 nothing changes (a
WARNING), at 118 the chosen packs move by the share (file order, whole blocks only, a mixed block, an apex block, a pack block and another
plan's blocks untouched) with the mark chaosbanana, the monster file moves from its stand-in look to the new one, the bounty pool gets the counts of the spawn file and a row for
the new monster in its order, a second run changes nothing, a rerun after `contentareas` wrote the plain blocks again moves the same
blocks, --dry-run writes nothing, a plan without blocks, a new monster without a file and a file whose look is neither of its map row stop
the step; the step runs right after packmonsters in install_all.py."""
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
import install_banana_monsters as X  # noqa: E402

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
          + block('p1', 'Zed', 20) + block('p2', 'Old A', 30) + block('p1', 'Old A', 35, extra=' chaosapex="Old B"') + block('p1', 'Old A', 37, extra=' chaospack="Old B"')
          + block('p1', 'Old A', 40).replace('<monster name="Old A" x="2"', '<monster name="Zed" x="2"') + '</spawns>\n')
    open(os.path.join(data, 'world', 'm-spawn.xml'), 'w', encoding='latin-1').write(sp)
    open(os.path.join(data, 'monster', 'monsters', 'chaos', 'g.xml'), 'w').write(MONSTER % ('New One', 33100, 29300, 29300, 900, 1430, 1470))
    mp = os.path.join(root, 'looks.csv')
    with open(mp, 'w', newline='') as f:
        f.write('monster,look,new_look\nNew One,900,3764\n')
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
    import gen_banana_monsters as G
    lv = {m: l for _k, m, l, _f, _s in G.MONSTERS}
    check(sorted({s[2] for s in swaps}) == sorted(lv), 'every monster of gen_banana_monsters.py spawns')
    check([(s[0], s[1], s[2], s[3]) for s in swaps] == [('shroudhallow_tomb', 'Acid Hydra', 'Crimson Lich', 1.0),
                                                       ('vespergloom_halls', 'Wan Sentry', 'Stormguard', 1.0)],
          'the lich takes the Acid Hydra packs of Shroudhallow Tomb, the Stormguard the Wan Sentry packs of Vespergloom Halls: %s'
          % swaps)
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
    for plan, old, new, share in swaps:
        other = [i for i, p in plans.items() if i != plan and any(s['monster'] == old for s in p['spawns'])]
        check(other, '%s keeps another hunt (%s)' % (old, other))
    looks = X.read_map()
    check(looks == {'Crimson Lich': (3204, 3764), 'Stormguard': (1421, 3765)}, 'the committed map: %s' % looks)
    check(G.file_look('crimson_lich.xml') == 3204 and G.file_look('stormguard.xml') == 1421,
          'the committed files keep their stand-in looks')
    check(client_pair.PAIR_BANANA_MONSTERS == 118 and client_pair.PAIR_BANANA_MONSTERS == G.PAIR,
          'the gate is pair 118, the client tool says the same')
    check(X.read_later() == {}, 'no later step moves the O948 monsters on')
    import install_apex_hunts as AH
    check('chaosbanana' in AH.MARKS, 'the apex, owner and pack swaps leave a chaosbanana block alone')
    sys.path.insert(0, HERE)
    import install_all as A
    check(A.STEPS.index('bananamonsters') == A.STEPS.index('packmonsters') + 1, 'install_all: the step runs right after packmonsters')
    check('bananamonsters' in A.__doc__ and 'install_banana_monsters.py' in A.__doc__, 'install_all: the docstring lists the step')

    tmp = tempfile.mkdtemp(prefix='o948banana')
    try:
        # ---- below pair 118
        data, sw, mp = setup(os.path.join(tmp, 's117'), 117)
        spf = os.path.join(data, 'world', 'm-spawn.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'below 118: exit 0')
        check(read(spf) == before, 'below 118: nothing written')
        # ---- at pair 118
        data, sw, mp = setup(os.path.join(tmp, 's118'), 118)
        spf, pool = os.path.join(data, 'world', 'm-spawn.xml'), os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua')
        g = os.path.join(data, 'monster', 'monsters', 'chaos', 'g.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp, '--dry-run']) == 0 and read(spf) == before and '"900"' in read(g),
              'dry run writes nothing')
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'the step runs')
        check('<look type="3764"' in read(g), 'the monster file wears the new look')
        t = read(spf)
        blocks = X.X.BLOCK.findall(t)
        names = [sorted(set(n for _a, n, _c in X.X.MON.findall(b))) for b in blocks]
        check(names == [['Old A'], ['New One'], ['New One'], ['New One'], ['Zed'], ['Old A'], ['Old A'], ['Old A'], ['Old A', 'Zed']],
              'the moved blocks: %s' % names)
        check(all('chaosbanana="Old A"' in blocks[i] for i in (1, 2, 3)) and 'chaosbanana' not in blocks[0] + blocks[5] + blocks[6] + blocks[7],
              'the mark, an apex and a pack block untouched')
        pt = open(pool, encoding='utf-8').read()
        rows = [(m.group(1), int(m.group(2)), int(m.group(5)), int(m.group(6))) for m in X.X.POOL_ROW.finditer(pt)]
        check(rows == [('Rat', 4, 548, 21), ('Old A', 1400, 14, 10), ('New One', 1450, 9, 3764), ('Zed', 1500, 9, 12)],
              'the pool: %s' % rows)
        t1, p1 = read(spf), open(pool, encoding='utf-8').read()
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0 and read(spf) == t1 and open(pool, encoding='utf-8').read() == p1,
              'a second run changes nothing')
        open(spf, 'w', encoding='latin-1').write(before)
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0 and read(spf) == t1, 'the same blocks move again after contentareas')
        # ---- refusals
        with open(sw, 'a') as f:
            f.write('p9,Old A,New One,1\n')
        check(X.main([data, '--swaps', sw, '--map', mp]) == 1, 'a plan without blocks stops the step')
        data2, sw2, mp2 = setup(os.path.join(tmp, 'nofile'), 118)
        os.remove(os.path.join(data2, 'monster', 'monsters', 'chaos', 'g.xml'))
        check(X.main([data2, '--swaps', sw2, '--map', mp2]) == 1, 'a new monster without a file stops the step')
        data3, sw3, mp3 = setup(os.path.join(tmp, 'otherlook'), 118)
        g3 = os.path.join(data3, 'monster', 'monsters', 'chaos', 'g.xml')
        g3t = read(g3).replace('type="900"', 'type="77"')
        open(g3, 'w').write(g3t)
        before3 = read(os.path.join(data3, 'world', 'm-spawn.xml'))
        check(X.main([data3, '--swaps', sw3, '--map', mp3]) == 1 and read(os.path.join(data3, 'world', 'm-spawn.xml')) == before3,
              'a file with another look stops the step, nothing written')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('install_banana_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
