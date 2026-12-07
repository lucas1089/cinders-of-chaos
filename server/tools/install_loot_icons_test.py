#!/usr/bin/env python3
"""python3 -I server/tools/install_loot_icons_test.py : install_loot_icons.py on the committed table and on synthetic server files
(196 rows: ids, kinds by category, names, otb flags by kind (clubs multi-use, materials stackable), club levels in their tier band
and the sets' numbers and class rules at that level; the nodes added and verified, idempotent; the items.xml block kept,
rewritten on a change, refused when an id or a name is taken outside it; the equip and weapon blocks of the clubs; the client
pair guard end to end, PAIR_FREE_PACKS = 108; the install_all wiring). No base server needed (O908)."""
import csv, os, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_loot_icons as T  # noqa: E402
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
N = 196
count = {k: sum(r['kind'] == k for r in rows) for k in T.KIND_OTB}
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(46574, 46574 + N)), 'table: client ids 46574..46769 in order')
check([r['server_id'] for r in rows] == list(range(50574, 50574 + N)), 'table: server ids 50574..50769 in order')
check(count == {'club': 58, 'material': 46, 'relic': 44, 'scroll': 48}, 'table: 58 clubs, 46 materials, 44 relics, 48 scrolls (%s)'
      % count)
check(C.PAIR_FREE_PACKS == 108 and C.PAIR_ASSETS >= C.PAIR_FREE_PACKS, 'the guard needs pair 108, the pair of the assets')
check(all(r['otb_flags'] & T.PICKUP and r['otb_flags'] & T.MOVE for r in rows), 'every item pickupable and moveable')
check(all(bool(r['otb_flags'] & T.USEABLE) == (r['kind'] == 'club') for r in rows), 'clubs multi-use, nothing else')
check(all(bool(r['otb_flags'] & T.STACK) == (r['kind'] == 'material') for r in rows), 'materials stackable, nothing else')
check(len({r['name'].lower() for r in rows}) == N, 'no name twice')
clubs = [r for r in rows if r['kind'] == 'club']
check(all(T.TIERS[r['tier']][0] <= r['level'] <= T.TIERS[r['tier']][1] for r in clubs), 'club levels inside their tier band')
check({r['tier'] for r in clubs} == {'hunt', 'boss'}, 'hunt and boss clubs')

# a table off the rule is refused
tmp = tmpdir('looticons_tab_')
with open(T.DEFAULT_TABLE, encoding='utf-8', newline='') as f:
    head, _, tail = f.read().partition('\n\n')
src = list(csv.DictReader(head.splitlines()))
for mut, what in ((lambda r: r[1].update(server_id='1'), 'a server id off the rule'),
                  (lambda r: r[2].update(kind='spear'), 'an unknown kind'),
                  (lambda r: r[3].update(name=r[4]['name']), 'a name twice'),
                  (lambda r: r[0].update(level='5'), 'a club level off its band'),
                  (lambda r: r[0].update(element='wind'), 'an unknown element'),
                  (lambda r: r.pop(), 'a missing row')):
    bad = [dict(r) for r in src]
    mut(bad)
    p = os.path.join(tmp, 't.csv')
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(src[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(bad)
        f.write('\n' + tail)
    try:
        T.rows_of(p)
        check(False, 'table: %s is refused' % what)
    except (AssertionError, KeyError):
        pass

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 196 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50600, 9999, 0, 5)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# the clubs' game numbers
gears = {r['key']: T.gear_of(r) for r in clubs}
G = list(gears.values())
check(all(g['stats'] == T.GS.stats_of(dict(g)) for g in G), 'clubs: the sets\' numbers at the level')
check(all(g['classes'] == T.GS.classes_of(g) and g['classes'] for g in G), 'clubs: the sets\' class rules')
check(all(dict(g['stats']).get('attack', 0) > 0 for g in G), 'clubs: an attack')
lo = min(G, key=lambda g: g['level'])
hi = max(G, key=lambda g: g['level'])
check(dict(hi['stats'])['attack'] > dict(lo['stats'])['attack'], 'clubs: a higher level hits harder')
mv, note = T.patch_moves('<movements>\n</movements>\n', G)
check(mv.count('event="Equip"') == len(G) and mv.count('event="DeEquip"') == len(G), 'moves: an Equip / DeEquip pair per club')
check(T.patch_moves(mv, G)[0] == mv, 'moves: a second run keeps the block')
wp, note = T.patch_weapons('<weapons>\n</weapons>\n', G)
check(wp.count('<melee ') == len(G), 'weapons: a melee entry per club')
try:
    T.patch_weapons('<weapons>\n\t<melee id="%d" />\n</weapons>\n' % G[0]['server_id'], G)
    check(False, 'weapons: a taken id stops the script')
except SystemExit:
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows, gears)
check('added' in note and x1.count('<item id="50') == N, 'xml: block with 196 items')
cl = clubs[0]
check('name="%s">' % cl['name'] in x1 and 'key="weaponType" value="club"' in x1 and 'key="attack"' in x1, 'xml: a club and its numbers')
check('key="slotType" value="two-handed"' in x1, 'xml: the two-handed clubs')
mat = [r for r in rows if r['kind'] == 'material'][0]
check('name="%s">\n\t\t<attribute key="weight" value="%d" />\n\t</item>' % (mat['name'], T.WEIGHT_MATERIAL) in x1,
      'xml: a material with its weight only')
x2, note2 = T.patch_xml(x1, rows, gears)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='Renamed Thing') if r is mat else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed, gears)
check('rewritten' in note3 and x3.count('Renamed Thing') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="50600" name="taken" />\n</items>'), rows, gears)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="10" name="%s" />\n</items>' % mat['name'].lower()), rows, gears)
    check(False, 'xml: a stock name stops the script')
except SystemExit as e:
    check('gen_loot_icons.py' in str(e), 'xml: a stock name stops the script (%s)' % e)


def server(config):
    d = tmpdir('looticonssrv_')
    if config is not None:
        open(os.path.join(d, 'config.lua'), 'w').write(config)
    os.makedirs(os.path.join(d, 'data', 'items'))
    open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(2400, 2400)]))
    open(os.path.join(d, 'data', 'items', 'items.xml'), 'w').write('<?xml version="1.0"?>\n<items>\n</items>\n')
    for sub in ('movements', 'weapons'):
        os.makedirs(os.path.join(d, 'data', sub))
        open(os.path.join(d, 'data', sub, sub + '.xml'), 'w').write('<%s>\n</%s>\n' % (sub, sub))
    return d


def snap(d):
    out = {}
    for root, _, files in os.walk(os.path.join(d, 'data')):
        for n in files:
            out[os.path.join(root, n)] = open(os.path.join(root, n), 'rb').read()
    return out


def run(d, *extra):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_loot_icons.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 107\n', 'pair 107')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: looticons skipped') and 'client pair 108' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 108\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 108, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 108: 196 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50769"' in xmlb and rows[-1]['name'].encode() in xmlb, 'pair 108: items.xml written')
check(b'event="Equip"' in after[os.path.join(d, 'data', 'movements', 'movements.xml')] and
      b'<melee id="' in after[os.path.join(d, 'data', 'weapons', 'weapons.xml')], 'pair 108: movements.xml and weapons.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 108: a second run changes nothing')

# install_all wiring
check('looticons' in A.STEPS and A.STEPS.index('looticons') == A.STEPS.index('voidlip') + 1, 'install_all: looticons right after voidlip')
check(callable(getattr(A, 'step_looticons', None)) and 'looticons    tools/install_loot_icons.py' in A.__doc__,
      'install_all: the step and its docstring line')

for p in TMP:
    shutil.rmtree(p, ignore_errors=True)
print('install_loot_icons_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
