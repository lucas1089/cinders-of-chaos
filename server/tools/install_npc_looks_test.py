#!/usr/bin/env python3
"""Tests of install_npc_looks.py (O1035): the committed table against the look facts and the monster looks, then the step on
synthetic NPC files (rewrite, indentation kept, an item look, idempotence, a missing file, a file another hand changed, our own file
skipped, the pair gate, dry run).

Run: python3 -I server/tools/install_npc_looks_test.py (standard library only)."""
import csv
import os
import re
import shutil
import sys
import tempfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_npc_looks as N  # noqa: E402

REPO = N.REPO
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL: ' + what)


# ---------------------------------------------------------------- the committed table
rows = N.read_table()
facts = N.load_facts()
check(len(rows) >= 150, 'the table has the NPCs of O1035 (%d rows)' % len(rows))
check(len({r['npc'].lower() for r in rows}) == len(rows), 'one row per NPC name')
player = {int(r['look']) for r in csv.DictReader(open(os.path.join(REPO, 'server', 'data', 'monster', 'player_looks.csv'),
                                                      encoding='utf-8'))}
monster = {int(r['look']) for r in csv.DictReader(open(os.path.join(REPO, 'server', 'data', 'monster', 'look_idle.csv'),
                                                       encoding='utf-8'))}
ours_mon = set()
for dp, _dn, fs in os.walk(os.path.join(REPO, 'server', 'data', 'monster')):
    for f in fs:
        if f.endswith('.xml'):
            ours_mon |= {int(x) for x in re.findall(r'<look\b[^>]*\btype="(\d+)"', open(os.path.join(dp, f), encoding='utf-8',
                                                                                          errors='replace').read())}
own = N.L.own_npc_files()
for r in rows:
    lk = r['look']
    f = facts.get(lk)
    check(f is not None, '%s: look %d has a row of npc_look_facts.csv' % (r['npc'], lk))
    if f:
        check(int(f['layers']) >= 2, '%s: look %d has a colour mask' % (r['npc'], lk))
        check(r['addons'] == 0 or int(f['addon_patterns']) >= 3, '%s: look %d draws its addons' % (r['npc'], lk))
    if r['group'] == 'u':
        # a race NPC on a race look with a colour mask: the look stays, only the colours move
        check(str(lk) == r['old_look'], '%s: group u keeps its race look %s' % (r['npc'], r['old_look']))
        continue
    check(f is not None and f['idle'] == 'yes', '%s: look %d moves while it stands' % (r['npc'], lk))
    check(lk in player, '%s: look %d is a player outfit' % (r['npc'], lk))
    check(lk not in monster and lk not in ours_mon, '%s: look %d is no monster look' % (r['npc'], lk))
    check(all(0 <= r[k] <= 132 for k in ('head', 'body', 'legs', 'feet')) and 0 <= r['addons'] <= 3, r['npc'] + ': colours in range')
    check(re.fullmatch(r'\d+|item:\d+', r['old_look']) is not None, r['npc'] + ': old look form')
    check(r['npc'] + '.xml' not in own, r['npc'] + ': a base NPC (ours are set in the repository)')
    check(r['group'] in ('a', 'b', 'c', 'd', 'f', 'g', 'h', 'u') and r['reason'], r['npc'] + ': group and reason')
full = defaultdict(list)
for r in rows:
    full[(r['look'], r['head'], r['body'], r['legs'], r['feet'], r['addons'])].append(r['npc'])
check(all(len(v) == 1 for v in full.values()), 'no two NPCs of the table in the same look and colours: %s' %
      [v for v in full.values() if len(v) > 1][:3])
# our own NPC files: every look a player outfit that moves, or no monster look at least
# a creature by design, never in a town: the chaser of the mini-event Soot Swarm, alone with the players in its arena (O1349)
CREATURES = {'Soot Rat.xml'}
check(CREATURES <= own, 'every exception is a file of ours: %s' % sorted(CREATURES - own))
for f in sorted(own):
    if not f.endswith('.xml') or '/' in f:
        continue
    t = open(os.path.join(REPO, 'server', 'data', 'npc', f), encoding='utf-8').read()
    m = re.search(r'<look\b[^>]*\btype="(\d+)"', t)
    if m:
        lk = int(m.group(1))
        check(f in CREATURES or (lk not in monster and lk not in ours_mon), '%s: look %d is no monster look' % (f, lk))

# ---------------------------------------------------------------- no two NPCs on one full look (owner 2026-12-16: "Alguns estão
# repetidos. Se assegure de não fazer 2 iguais"): the base NPCs of npc_look_base.csv (hashed names) with the rows applied, our
# own NPC files and the NPCs the world generator and the campaign place; only the looks of npc_look_same.csv may repeat
same = N.read_same()
by_hash = {N.name_hash(r['npc']): r for r in rows}
entries = []
for h, lk in N.read_base():
    r = by_hash.get(h)
    if r and str(lk[0]) == r['old_look']:
        lk = (r['look'], r['head'], r['body'], r['legs'], r['feet'], r['addons'], 0)
    entries.append((h, lk))
check(len(entries) >= 900, 'npc_look_base.csv holds the base NPCs (%d)' % len(entries))
hashes = {h for h, _ in entries}
check(all(N.name_hash(r['npc']) in hashes for r in rows), 'every row names an NPC of the base: %s' %
      [r['npc'] for r in rows if N.name_hash(r['npc']) not in hashes][:5])
for f in sorted(own):
    if f.endswith('.xml') and '/' not in f:
        t = open(os.path.join(REPO, 'server', 'data', 'npc', f), encoding='utf-8').read()
        entries.append((N.NAME.search(t).group(1), N.full_look(t)))
dups = N.duplicates(entries, same)
check(dups == [], 'no two NPCs on one look and colours: %d groups, %s' % (len(dups), dups[:3]))
alike = N.clashes(entries, same)
check(alike == [], 'no two NPCs on one look in colours alike: %d pairs, %s' % (len(alike), alike[:3]))
# every exception is a look with no colour mask that NPCs really share, with its count
all_dups = N.duplicates(entries, {})
shared = defaultdict(int)
for lk, names in all_dups:
    shared[str(lk[0])] += len(names)
for r in csv.DictReader(open(N.SAME, encoding='utf-8')):
    check(r['layers'] in ('0', '1') and r['reason'], '%s: an exception is a look with no colour mask' % r['look'])
    check(shared.get(r['look'], 0) == int(r['npcs']), '%s: the exception names %s NPCs, %d share it' % (
        r['look'], r['npcs'], shared.get(r['look'], 0)))
    if r['look'] in facts:
        check(int(facts[r['look']]['layers']) < 2, r['look'] + ': no colour mask')
# the world generator and the campaign: every role draws a moving outfit, no two NPCs of a world on one look
import world_gen as WG  # noqa: E402
for role, pool in WG.NPC_LOOK_POOLS.items():
    for lk in pool:
        check(lk in facts and facts[lk]['idle'] == 'yes' and lk not in monster, 'world NPC %s: look %d moves, no monster' % (role, lk))
sets = [c for t in sorted(WG.NPC_COLOURS) for c in WG.NPC_COLOURS[t]]
pool_looks = sorted({lk for p in WG.NPC_LOOK_POOLS.values() for lk in p})
check(all(N.apart((lk,) + a + (0, 0), (lk,) + b + (0, 0)) for lk in pool_looks for i, a in enumerate(sets) for b in sets[i + 1:]),
      'the colour sets of the world NPCs are pairwise apart on every look of the pools')
for theme in WG.NPC_COLOURS:
    taken, world = set(), []
    for i in range(60):
        role = sorted(WG.NPC_LOOK_POOLS)[i % len(WG.NPC_LOOK_POOLS)]
        lk, c = WG.npc_look(role, theme, taken)
        check((lk, tuple(c)) not in taken and lk in WG.NPC_LOOK_POOLS[role], 'npc_look: a free look of the role')
        taken.add((lk, tuple(c)))
        world.append(('w%d' % i, (lk,) + tuple(c) + (0, 0)))
    check(N.clashes(world, same) == [], '%s: 60 world NPCs, no two alike: %s' % (theme, N.clashes(world, same)[:2]))
check(N.apart((128, 76, 40, 95, 114, 0, 0), (128, 76, 120, 95, 114, 0, 0)) and
      not N.apart((128, 76, 40, 95, 114, 0, 0), (128, 76, 41, 95, 114, 0, 0)) and
      not N.apart((974, 76, 40, 95, 114, 0, 0), (974, 76, 120, 95, 114, 0, 0)) and
      N.apart((974, 114, 40, 95, 114, 0, 0), (974, 19, 120, 95, 114, 0, 0)) and
      N.apart((974, 76, 40, 95, 114, 0, 0), (974, 76, 41, 95, 114, 1, 0)) and
      not N.apart((1064, 76, 40, 95, 114, 2, 0), (1064, 76, 120, 0, 114, 2, 0)) and
      N.apart((974, 76, 40, 95, 114, 0, 0), (973, 76, 40, 95, 114, 0, 0)) and
      not N.apart((66, 0, 0, 0, 0, 0, 0), (66, 10, 20, 30, 40, 0, 0), {'66': 'x'}),
      'apart: a part a step away is alike, a new body on a hooded look is too little, hood and body tell apart, addons and the '
      'look tell apart, the golden look by its small mask and a no-mask look by colours not')
# the facts cover every look compared: the table's, ours, the base NPCs', the world pools'
fact_looks = set(N.fact_looks(rows))
check(set(pool_looks) <= fact_looks and set(pool_looks) <= set(facts), 'the world pools have their facts')
check(fact_looks == set(facts), 'npc_look_facts.csv covers the looks it should (--write-facts): %s' %
      sorted(fact_looks ^ set(facts))[:5])
check(N.duplicates([('A', (1, 2, 3, 4, 5, 0, 0)), ('a', (1, 2, 3, 4, 5, 0, 0)), ('B', (1, 2, 3, 4, 6, 0, 0)),
                    ('C', (7, 0, 0, 0, 0, 0, 0)), ('D', (7, 0, 0, 0, 0, 0, 0)), ('E', (8, 0, 0, 0, 0, 0, 0)),
                    ('F', (8, 0, 0, 0, 0, 0, 0)), ('G', ('item:5',)), ('H', ('item:5',))], {'8': 'x'}) ==
      [(('item:5',), ['G', 'H']), ((7, 0, 0, 0, 0, 0, 0), ['C', 'D'])],
      'duplicates: one name twice is one NPC, colours tell looks apart, an exception look is left out')

# ---------------------------------------------------------------- the step on synthetic files
TABLE_ROWS = [
    dict(npc='Alda Test', old_look='128', look=1221, head=1, body=2, legs=3, feet=4, addons=2, pair=0, group='f', reason='r'),
    dict(npc='Bram Test', old_look='item:2229', look=917, head=5, body=6, legs=7, feet=8, addons=0, pair=0, group='c', reason='r'),
    dict(npc='Cora Test', old_look='57', look=918, head=0, body=0, legs=0, feet=0, addons=0, pair=0, group='d', reason='r'),
    dict(npc='Dorn Missing', old_look='128', look=974, head=0, body=0, legs=0, feet=0, addons=0, pair=0, group='f', reason='r'),
    dict(npc='Eda Later', old_look='136', look=973, head=0, body=0, legs=0, feet=0, addons=0, pair=999, group='f', reason='r'),
]
FILES = {
    'Alda Test.xml': '<?xml version="1.0"?>\n<npc name="Alda Test" script="a.lua">\n\t<look type="128" head="1" body="1" '
                     'legs="1" feet="1" addons="0" />\n\t<parameters />\n</npc>\n',
    'bram.xml': '<npc name="Bram Test" script="b.lua">\r\n    <look typeex="2229" />\r\n</npc>\r\n',
    'Cora Test.xml': '<npc name="Cora Test">\n\t<look type="131" head="1" body="1" legs="1" feet="1"/>\n</npc>\n',
    'Eda Later.xml': '<npc name="Eda Later">\n\t<look type="136" />\n</npc>\n',
}
root = tempfile.mkdtemp(prefix='install_npc_looks_test_')
try:
    data = os.path.join(root, 'data')
    os.makedirs(os.path.join(data, 'npc'))
    with open(os.path.join(root, 'config.lua'), 'w') as fh:
        fh.write('chaosClientPair = 121\n')
    for n, t in FILES.items():
        with open(os.path.join(data, 'npc', n), 'w', newline='') as fh:
            fh.write(t)
    own_name = sorted(f for f in own if f.endswith('.xml') and '/' not in f)[0]
    own_text = '<npc name="%s">\n\t<look type="128" />\n</npc>\n' % own_name[:-4]
    with open(os.path.join(data, 'npc', own_name), 'w') as fh:
        fh.write(own_text)
    rows_own = TABLE_ROWS + [dict(npc=own_name[:-4], old_look='128', look=974, head=0, body=0, legs=0, feet=0, addons=0, pair=0,
                                  group='f', reason='r')]

    def read(n):
        return open(os.path.join(data, 'npc', n), newline='').read()

    before = {n: read(n) for n in FILES}
    ch, done, notes = N.install(data, rows_own, dry=True)
    check(len(ch) == 2 and {n: read(n) for n in FILES} == before, 'dry run: two files would change, nothing written')
    ch, done, notes = N.install(data, rows_own)
    check(sorted(os.path.basename(p) for p in ch) == ['Alda Test.xml', 'bram.xml'], 'the two files on their old look change: %s' % ch)
    check('\t<look type="1221" head="1" body="2" legs="3" feet="4" addons="2" />\n\t<parameters />' in read('Alda Test.xml'),
          'the look line is rewritten, indentation and the rest kept')
    check(read('bram.xml') == '<npc name="Bram Test" script="b.lua">\r\n    <look type="917" head="5" body="6" legs="7" feet="8" '
                              'addons="0" />\r\n</npc>\r\n', 'an item look becomes an outfit, CRLF kept')
    check(read('Cora Test.xml') == FILES['Cora Test.xml'], 'a file on another look is left alone')
    check(any('Cora Test' in n and 'wears 131' in n for n in notes), 'and listed: %s' % notes)
    check(any('Dorn Missing' in n and 'no NPC file' in n for n in notes), 'a row with no file is listed')
    check(read('Eda Later.xml') == FILES['Eda Later.xml'] and any('Eda Later' in n and 'pair 999' in n for n in notes),
          'a row above the recorded pair waits')
    check(read(own_name) == own_text, 'our own NPC file is skipped')
    after = {n: read(n) for n in FILES}
    ch, done, notes = N.install(data, rows_own)
    check(ch == [] and len(done) == 2 and {n: read(n) for n in FILES} == after, 'a second run changes nothing')
    # the command line
    tab = os.path.join(root, 't.csv')
    with open(tab, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=N.HEADER, lineterminator='\n')
        w.writeheader()
        for r in TABLE_ROWS:
            w.writerow(r)
    check(N.main([data, '--table', tab, '--dry-run']) == 0, 'the command line runs')
finally:
    shutil.rmtree(root, ignore_errors=True)

print('install_npc_looks_test: %s' % ('FAILED (%d)' % failed if failed else 'ok'))
sys.exit(1 if failed else 0)
