#!/usr/bin/env python3
"""python3 -I server/tools/install_monster_redraw_looks_test.py : install_monster_redraw_looks.py (O1129; install step
`monsterredrawlooks`): the map against the lot of pair 124 and its words file, the looks the committed monster files and pool have, the
client pair guard end to end (pair 123 or missing: nothing written and a WARNING line; pair 124: files, hunt rows and the boss row move),
idempotent, another look or a missing file stops the step, --dry-run writes nothing, gen_bounty_pool.py turns a new look back, the audits
read the map at pair 124, the step order, monsterdonor2looks still runs with its own map. No base server needed."""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import client_pair as C  # noqa: E402
import install_monster_redraw_looks as M  # noqa: E402
import gen_bounty_pool as G  # noqa: E402
import audit_shared_looks as S  # noqa: E402
import audit_idle_looks as I  # noqa: E402

ART = os.path.join(REPO, 'client', 'tools', 'sprites', 'art_import')
TMP = tempfile.mkdtemp(prefix='redrawlooks_')
failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def run(d, *args, tool='install_monster_redraw_looks.py'):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, tool), os.path.join(d, 'data')] + list(args), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


def server(pair, monsters):
    d = tempfile.mkdtemp(dir=TMP)
    if pair is not None:
        open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = %d\n' % pair)
    mon, scripts = os.path.join(d, 'data', 'monster', 'monsters'), os.path.join(d, 'data', 'scripts', 'chaos')
    os.makedirs(mon)
    os.makedirs(scripts)
    for name, look in monsters:
        open(os.path.join(mon, name.lower().replace(' ', '_') + '.xml'), 'w').write(
            '<?xml version="1.0"?>\n<monster name="%s" nameDescription="a %s" race="fire" experience="5" speed="100">\n'
            '\t<look type="%d" head="57" body="57" corpse="6068"/>\n</monster>\n' % (name, name, look))
    row = '\t\t{name = "%s", level = 5, exp = 1, health = 9, spawns = 9, look = %d, head = 57},\n'
    open(os.path.join(scripts, 'bounty_pool.lua'), 'w').write(
        'return {\n\thunt = {\n' + ''.join(row % m for m in monsters if 'Vharzul' not in m[0]) + '\t},\n\tbosses = {\n'
        + ''.join(row % m for m in monsters if 'Vharzul' in m[0]) + '\t},\n}\n')
    return d


def snapshot(d):
    return {os.path.join(p, f): open(os.path.join(p, f), 'rb').read() for p, _d, fs in os.walk(d) for f in fs}


rows = M.read_map()
check([r[2] for r in rows] == [3796, 3797, 3798] and C.PAIR_REDRAW == 124, 'three looks, 3796-3798, of pair 124')
lot = next(q for q in json.load(open(os.path.join(ART, 'forge_objects', 'objects.json'), encoding='utf-8'))['lots'] if q['pair'] == 124)
outfits = [o for o in lot['objects'] if o['cat'] == 'outfit']
check([(o['name'], lot['first_outfit'] + k) for k, o in enumerate(outfits)][:3] == [(n, new) for n, _o, new in rows], 'the lot has them in map order')
check(all(o['frames'] == [4, 8] for o in outfits[:3]), 'an idle of 4 and a walk of 8')
words = list(csv.DictReader(open(os.path.join(ART, 'slagborer_vharzul_words.csv'), encoding='utf-8', newline='')))
check([(w['key'], w['monster']) for w in words] == [(o['key'], o['name']) for o in outfits[:3]], 'the words file names the three')
check(all(os.path.exists(os.path.join(ART, w['source'])) and w['prompt'] for w in words), 'each pose source is a file of ours, each prompt is kept')

pool = open(S.POOL, encoding='utf-8').read()
for name, old, new in rows:
    check(re.search(r'name = "%s"[^\n]*look = %d\b' % (name, old), pool), '%s: look %d in the committed pool' % (name, old))
    check(name not in M.M.earlier_looks(M.EARLIER), '%s is in no earlier map' % name)
    check(S.look_at_pair(name, old, 123, {}) == old and S.look_at_pair(name, old, 124, {}) == new, '%s: %d at 123, %d at 124' % (name, old, new))
    check(G.committed_look(name, new) == old and G.committed_look(name, old) == old, 'gen_bounty_pool: %s turns back' % name)
for pair in (123, 124):
    check(S.check_pool(pair=pair) == [] and I.check_pool(pair=pair) == [] and I.check_crowded(pair=pair) == [], 'the look audits at pair %d' % pair)
at = {r['name']: r['look'] for r in I.donor_rows(S.pool_rows(), 124)[0]}
check(at['Slagborer'] == 3796 and at['Slagborer Queen'] == 3797, 'audit_idle_looks reads the map at 124')
idle = I.load_idle()
check(all(idle.get(new, (False,))[0] and idle[new][1] == 4 for _n, _o, new in rows), 'look_idle.csv has the three')

old = [(n, o) for n, o, _ in rows] + [('Rat', 21)]
for pair in (None, 123):
    d = server(pair, old)
    before = snapshot(d)
    rc, out = run(d)
    check(rc == 0 and 'WARNING: monsterredrawlooks skipped' in out and 'client pair 124' in out and snapshot(d) == before, 'pair %s: nothing written' % pair)
d = server(124, old)
before = snapshot(d)
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and snapshot(d) == before, '--dry-run writes nothing')
rc, out = run(d)
check(rc == 0 and '3 moved to their new look' in out and '3 rows moved' in out, 'pair 124: files and rows move (%s)' % out.strip())
text = ''.join(v.decode() for v in snapshot(d).values())
check(all('look type="%d"' % new in text and 'look = %d, head = 57' % new in text for _n, _o, new in rows), 'every file and row has its new look')
check('look type="21"' in text and 'look = 21,' in text, 'the others keep theirs')
after = snapshot(d)
rc, out = run(d)
check(rc == 0 and '0 moved to their new look, 3 already there' in out and snapshot(d) == after, 'a second run changes nothing')
d = server(124, [('Slagborer', 777)] + old[1:])
before = snapshot(d)
rc, out = run(d)
check(rc == 1 and 'has look 777' in out and snapshot(d) == before, 'an unknown look stops the step')
rc, out = run(server(124, old[1:]))
check(rc == 1 and 'Slagborer: no monster file' in out, 'a missing file stops the step')
rc, out = run(server(124, old), tool='install_monster_donor2_looks.py')
check(rc == 1 and 'Metal Gargoyle: no monster file' in out and 'Slagborer' not in out, 'monsterdonor2looks keeps its own map')

import install_all as A  # noqa: E402
check(A.STEPS.index('monsterredrawlooks') == A.STEPS.index('monsterdonor2looks') + 1, 'install_all: right after monsterdonor2looks')
check(callable(getattr(A, 'step_monsterredrawlooks', None)) and 'install_monster_redraw_looks.py' in A.__doc__, 'the step function and its docstring line')

shutil.rmtree(TMP, ignore_errors=True)
print('install_monster_redraw_looks_test: %s' % ('ok' if not failed else '%d failed' % failed))
sys.exit(1 if failed else 0)
