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
        check(f['idle'] == 'yes', '%s: look %d moves while it stands' % (r['npc'], lk))
        check(int(f['layers']) >= 2, '%s: look %d has a colour mask' % (r['npc'], lk))
        check(r['addons'] == 0 or int(f['addon_patterns']) >= 3, '%s: look %d draws its addons' % (r['npc'], lk))
    check(lk in player, '%s: look %d is a player outfit' % (r['npc'], lk))
    check(lk not in monster and lk not in ours_mon, '%s: look %d is no monster look' % (r['npc'], lk))
    check(all(0 <= r[k] <= 132 for k in ('head', 'body', 'legs', 'feet')) and 0 <= r['addons'] <= 3, r['npc'] + ': colours in range')
    check(re.fullmatch(r'\d+|item:\d+', r['old_look']) is not None, r['npc'] + ': old look form')
    check(r['npc'] + '.xml' not in own, r['npc'] + ': a base NPC (ours are set in the repository)')
    check(r['group'] in ('a', 'b', 'c', 'd', 'f', 'g') and r['reason'], r['npc'] + ': group and reason')
full = defaultdict(list)
for r in rows:
    full[(r['look'], r['head'], r['body'], r['legs'], r['feet'])].append(r['npc'])
check(all(len(v) == 1 for v in full.values()), 'no two NPCs of the table in the same look and colours: %s' %
      [v for v in full.values() if len(v) > 1][:3])
# our own NPC files: every look a player outfit that moves, or no monster look at least
for f in sorted(own):
    if not f.endswith('.xml') or '/' in f:
        continue
    t = open(os.path.join(REPO, 'server', 'data', 'npc', f), encoding='utf-8').read()
    m = re.search(r'<look\b[^>]*\btype="(\d+)"', t)
    if m:
        lk = int(m.group(1))
        check(lk not in monster and lk not in ours_mon, '%s: look %d is no monster look' % (f, lk))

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
