#!/usr/bin/env python3
"""Test of install_pack_monsters2.py (O916, step `packmonsters2`): python3 -I server/tools/install_pack_monsters2_test.py

The committed swaps against the plans (the plan, its old monster and packs exist; every new monster is a file of ours of
gen_pack_monsters2.py, inside its hunt's band by the audit's slack, each spawns once, shares 0.3-0.6 so the old monster keeps packs),
the committed map (the stand-in looks of the files, the new looks 3764-3787), then the step on a synthetic server folder (the monster file
in a subfolder of chaos/): below pair 115 nothing changes (a WARNING), at 115 the chosen packs move by the share 0.5 (file order, whole
blocks only, a mixed block, an apex block, an owner block, a block of the O909 step and another plan's blocks untouched) with the mark
chaospack2, the monster file moves from its stand-in look to the new one, the bounty pool gets the counts of the spawn file and a row for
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
import install_pack_monsters2 as X  # noqa: E402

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
    os.makedirs(os.path.join(data, 'monster', 'monsters', 'chaos', 'pack2'))
    os.makedirs(os.path.join(data, 'scripts', 'chaos'))
    open(os.path.join(root, 'config.lua'), 'w').write('mapName = "m"\n' + ('chaosClientPair = %d\n' % pair if pair else ''))
    open(os.path.join(data, 'world', 'm.otbm'), 'wb').write(b'')
    sp = ('<?xml version="1.0"?>\n<spawns>\n' + block(None, 'Old A', 1) + ''.join(block('p1', 'Old A', 10 + i) for i in range(3))
          + block('p1', 'Zed', 20) + block('p2', 'Old A', 30) + block('p1', 'Old A', 35, extra=' chaosapex="Old B"') + block('p1', 'Old A', 37, extra=' chaosowner="Old B"')
          + block('p1', 'Old A', 38, extra=' chaospack="Old B"')
          + block('p1', 'Old A', 40).replace('<monster name="Old A" x="2"', '<monster name="Zed" x="2"') + '</spawns>\n')
    open(os.path.join(data, 'world', 'm-spawn.xml'), 'w', encoding='latin-1').write(sp)
    open(os.path.join(data, 'monster', 'monsters', 'chaos', 'pack2', 'g.xml'), 'w').write(MONSTER % ('New One', 16850, 5770, 5770, 900, 1430, 1470))
    mp = os.path.join(root, 'looks.csv')
    with open(mp, 'w', newline='') as f:
        f.write('monster,look,new_look\nNew One,900,3764\n')
    open(os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua'), 'w').write(POOL)
    sw = os.path.join(root, 'swaps.csv')
    with open(sw, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['plan', 'old', 'new', 'share'])
        w.writerow(['p1', 'Old A', 'New One', '0.5'])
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
    import gen_pack_monsters2 as G
    lv = {m: l for _k, _c, _n, m, l, _f in G.MONSTERS}
    news = [s[2] for s in swaps]
    check(sorted(news) == sorted(lv) and len(set(news)) == len(news), 'every monster of gen_pack_monsters2.py spawns, by one swap each')
    check(len(swaps) == 24 and all(0.3 <= s[3] <= 0.6 for s in swaps), 'the old monster keeps part of its packs: %s' % [s[3] for s in swaps])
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
    check(sorted(looks) == sorted(lv) and [looks[m][1] for _k, _c, _n, m, _l, _f in G.MONSTERS] == list(range(3764, 3788)),
          'the committed map: the new looks 3764-3787 in the order of the table')
    check(all(G.file_look(f) == looks[m][0] and looks[m][0] <= 3763 for _k, _c, _n, m, _l, f in G.MONSTERS),
          'the committed files keep their stand-in looks of pair 114')
    check(client_pair.PAIR_PACK_MONSTERS2 == 115 and client_pair.PAIR_PACK_MONSTERS2 == G.PAIR,
          'the gate is pair 115, the client tool says the same')
    check(X.read_later() == {}, 'no later step moves the pack monsters on')
    import install_apex_hunts as AH
    check('chaospack2' in AH.MARKS and 'chaospack' in AH.MARKS, 'the other swap steps leave a chaospack2 block alone, and this one a chaospack block')
    sys.path.insert(0, HERE)
    import install_all as A
    check(A.STEPS.index('packmonsters2') == A.STEPS.index('packmonsters') + 1, 'install_all: the step runs right after packmonsters')
    check('packmonsters2' in A.__doc__ and 'install_pack_monsters2.py' in A.__doc__, 'install_all: the docstring lists the step')

    tmp = tempfile.mkdtemp(prefix='o916pack')
    try:
        # ---- below pair 115
        data, sw, mp = setup(os.path.join(tmp, 's114'), 114)
        spf = os.path.join(data, 'world', 'm-spawn.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'below 115: exit 0')
        check(read(spf) == before, 'below 115: nothing written')
        # ---- at pair 115
        data, sw, mp = setup(os.path.join(tmp, 's115'), 115)
        spf, pool = os.path.join(data, 'world', 'm-spawn.xml'), os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua')
        g = os.path.join(data, 'monster', 'monsters', 'chaos', 'pack2', 'g.xml')
        before = read(spf)
        check(X.main([data, '--swaps', sw, '--map', mp, '--dry-run']) == 0 and read(spf) == before and '"900"' in read(g),
              'dry run writes nothing')
        check(X.main([data, '--swaps', sw, '--map', mp]) == 0, 'the step runs')
        check('<look type="3764"' in read(g), 'the monster file wears the new look')
        t = read(spf)
        blocks = X.X.BLOCK.findall(t)
        names = [sorted(set(n for _a, n, _c in X.X.MON.findall(b))) for b in blocks]
        check(names == [['Old A'], ['Old A'], ['New One'], ['Old A'], ['Zed'], ['Old A'], ['Old A'], ['Old A'], ['Old A'], ['Old A', 'Zed']],
              'the moved blocks (share 0.5: the second of three): %s' % names)
        check('chaospack2="Old A"' in blocks[2] and 'chaospack2' not in ''.join(blocks[:2] + blocks[3:]),
              'the mark; an apex, an owner and an O909 block untouched')
        pt = open(pool, encoding='utf-8').read()
        rows = [(m.group(1), int(m.group(2)), int(m.group(5)), int(m.group(6))) for m in X.X.POOL_ROW.finditer(pt)]
        check(rows == [('Rat', 4, 548, 21), ('Old A', 1400, 23, 10), ('New One', 1450, 3, 3764), ('Zed', 1500, 9, 12)],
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
        data2, sw2, mp2 = setup(os.path.join(tmp, 'nofile'), 115)
        os.remove(os.path.join(data2, 'monster', 'monsters', 'chaos', 'pack2', 'g.xml'))
        check(X.main([data2, '--swaps', sw2, '--map', mp2]) == 1, 'a new monster without a file stops the step')
        data3, sw3, mp3 = setup(os.path.join(tmp, 'otherlook'), 115)
        g3 = os.path.join(data3, 'monster', 'monsters', 'chaos', 'pack2', 'g.xml')
        g3t = read(g3).replace('type="900"', 'type="77"')
        open(g3, 'w').write(g3t)
        before3 = read(os.path.join(data3, 'world', 'm-spawn.xml'))
        check(X.main([data3, '--swaps', sw3, '--map', mp3]) == 1 and read(os.path.join(data3, 'world', 'm-spawn.xml')) == before3,
              'a file with another look stops the step, nothing written')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('install_pack_monsters2_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
