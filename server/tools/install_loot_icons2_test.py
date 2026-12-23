#!/usr/bin/env python3
"""python3 -I server/tools/install_loot_icons2_test.py : install_loot_icons2.py on the committed table and on synthetic server
files (576 rows: ids, categories and their counts, names, otb flags by category (crafting materials, gems and bones stackable,
nothing multi-use); the nodes added and verified, idempotent; the items.xml block kept, rewritten on a change, refused when an id
or a name is taken outside it; the client pair guard end to end, PAIR_FIRE_LOOT = 113; the install_all wiring after packdecor3).
No base server needed (O914)."""
import csv, os, re, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_loot_icons2 as T  # noqa: E402
import install_all as A  # noqa: E402
import client_pair as C  # noqa: E402
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_gems import scan, escape, attr, START, END, A_SERVERID, A_CLIENTID  # noqa: E402

failed = 0
TMP = []


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def tmpdir(prefix):
    d = tempfile.mkdtemp(prefix=prefix)
    TMP.append(d)
    return d


def item_node(sid, cid, flags=0, group=0):
    body = struct.pack('<I', flags) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', cid))
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def otb(nodes):
    root = bytes([START, 0]) + escape(struct.pack('<I', 0))
    return b'\x00\x00\x00\x00' + root + b''.join(nodes) + bytes([END])


rows = T.rows_of()
N = 576
count = {}
for r in rows:
    count[r['category']] = count.get(r['category'], 0) + 1
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(47423, 47423 + N)), 'table: client ids 47423..47998 in order')
check([r['server_id'] for r in rows] == list(range(51423, 51423 + N)), 'table: server ids 51423..51998 in order')
check(count == {'staff': 78, 'sigil': 48, 'undead': 50, 'demon': 50, 'bone': 48, 'craft': 48, 'gem': 48, 'armour': 100,
                'potion': 30, 'treasure': 76}, 'table: the counts per category (%s)' % count)
check(C.PAIR_FIRE_LOOT == 113 and C.PAIR_ASSETS >= C.PAIR_FIRE_LOOT, 'the guard needs pair 113, the pair of the assets')
check(all(r['otb_flags'] & T.PICKUP and r['otb_flags'] & T.MOVE for r in rows), 'every item pickupable and moveable')
check(all(bool(r['otb_flags'] & T.STACK) == (r['category'] in T.STACKABLE) for r in rows),
      'crafting materials, gems and bones stackable, nothing else')
check(not any(r['otb_flags'] & 16 for r in rows), 'nothing multi-use')
check(len({r['name'].lower() for r in rows}) == N, 'no name twice')
check(set(T.CATEGORY_WEIGHT) == set(count), 'a weight for every category')

# a table off the rule is refused
tmp = tmpdir('looticons2_tab_')
with open(T.DEFAULT_TABLE, encoding='utf-8', newline='') as f:
    head, _, tail = f.read().partition('\n\n')
src = list(csv.DictReader(head.splitlines()))
for mut, what in ((lambda r: r[1].update(server_id='1'), 'a server id off the rule'),
                  (lambda r: r[2].update(category='spear'), 'an unknown category'),
                  (lambda r: r[3].update(name=r[4]['name']), 'a name twice'),
                  (lambda r: r[5].update(name='lowercase thing'), 'a name not in title case'),
                  (lambda r: r[6].update(name_pt=''), 'no pt-BR name'),
                  (lambda r: r.pop(), 'a missing row')):
    bad = [dict(r) for r in src]
    mut(bad)
    p = os.path.join(tmp, 't.csv')
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(src[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(bad)
        if tail:
            f.write('\n' + tail)
    try:
        T.rows_of(p)
        check(False, 'table: %s is refused' % what)
    except (AssertionError, KeyError):
        pass

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 576 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(51500, 9999, 0, 5)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="5') == N, 'xml: block with 576 items')
staff = rows[0]
check('id="51423" article="a" name="%s">\n\t\t<attribute key="weight" value="2400" />\n\t\t<attribute key="weaponType" value="wand" />'
      % staff['name'] in x1, 'xml: a staff with its weight and numbers')
sigil = next(r for r in rows if r['category'] == 'sigil')
check('name="%s">\n\t\t<attribute key="weight" value="300" />\n\t</item>' % sigil['name'] in x1, 'xml: a plain item has its weight only')
for root, what, n in (('movements', 'movements.xml', 356), ('weapons', 'weapons.xml', 78)):
    bare = '<%s>\n</%s>\n' % (root, root)
    e1, _ = T.patch_equip(bare, what)
    check(len(set(re.findall(r'(?:itemid|<wand id)="(\d+)"', e1))) == (178 if root == 'movements' else 78)
          and e1.count('itemid="') + e1.count('<wand ') == n, '%s: an entry per piece of gear' % what)
    check(T.patch_equip(e1, what)[0] == e1, '%s: a second run keeps the block' % what)
check('itemid="51867" slot="shield" level="2400"' in T.patch_equip('<movements>\n</movements>\n', 'movements.xml')[0],
      'movements.xml: a gauntlet goes in a hand')
amber = [r for r in rows if r['name'][0] in 'AEIOU'][0]
check('article="an" name="%s"' % amber['name'] in x1, 'xml: "an" before a vowel')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='Renamed Thing') if r is staff else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('Renamed Thing') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="51500" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass
try:
    T.patch_xml(xml.replace('</items>', '\t<item fromid="51990" toid="52010" name="range" />\n</items>'), rows)
    check(False, 'xml: a taken id range stops the script')
except SystemExit:
    pass
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="10" name="%s" />\n</items>' % staff['name'].lower()), rows)
    check(False, 'xml: a stock name stops the script')
except SystemExit as e:
    check('loot_icons2_names.csv' in str(e), 'xml: a stock name stops the script (%s)' % e)


def server(config):
    d = tmpdir('looticons2srv_')
    if config is not None:
        open(os.path.join(d, 'config.lua'), 'w').write(config)
    os.makedirs(os.path.join(d, 'data', 'items'))
    open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(2400, 2400)]))
    open(os.path.join(d, 'data', 'items', 'items.xml'), 'w').write('<?xml version="1.0"?>\n<items>\n</items>\n')
    for root in ('movements', 'weapons'):
        os.makedirs(os.path.join(d, 'data', root))
        open(os.path.join(d, 'data', root, root + '.xml'), 'w').write('<%s>\n</%s>\n' % (root, root))
    return d


def snap(d):
    out = {}
    for root, _, files in os.walk(os.path.join(d, 'data')):
        for n in files:
            out[os.path.join(root, n)] = open(os.path.join(root, n), 'rb').read()
    return out


def run(d, *extra):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_loot_icons2.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 112\n', 'pair 112')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: looticons2 skipped') and 'client pair 113' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 113\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 113, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 113: 576 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="51998"' in xmlb and rows[-1]['name'].encode() in xmlb, 'pair 113: items.xml written')
rc, out = run(d)
check(all(b'51423' in after[os.path.join(d, 'data', n, n + '.xml')] for n in ('movements', 'weapons')), 'pair 113: the equip entries written')
check(rc == 0 and snap(d) == after, 'pair 113: a second run changes nothing')

# install_all wiring
check('looticons2' in A.STEPS and A.STEPS.index('looticons2') == A.STEPS.index('packdecor3') + 1,
      'install_all: looticons2 right after packdecor3')
check(callable(getattr(A, 'step_looticons2', None)) and 'looticons2   tools/install_loot_icons2.py' in A.__doc__,
      'install_all: the step and its docstring line')

for p in TMP:
    shutil.rmtree(p, ignore_errors=True)
print('install_loot_icons2_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
