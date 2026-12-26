#!/usr/bin/env python3
"""python3 -I server/tools/install_item_packs_test.py : install_item_packs.py on the committed table and on synthetic server files
(535 rows: ids, kinds, names, otb flags by kind, O867 the game numbers (the sets' curves and class rules, containers,
tools, the generated Lua data, the equip and weapon blocks), FLAG_ANIMATION from item_wire_packs.csv exactly on the animated rows; the nodes
added and verified, idempotent; the items.xml block with article, slot, weapon type and placeholder numbers, kept, rewritten on a
change, refused when an id or a name is taken outside it; a wire table off the rule refused; the client pair guard end to end,
PAIR_ITEM_PACKS = 100, on windows-assets; the install_all wiring). No base server needed (O866)."""
import csv, os, re, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_item_packs as T  # noqa: E402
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
N = 535
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(45497, 45497 + N)), 'table: client ids 45497..46031 in order')
check([r['server_id'] for r in rows] == list(range(49497, 49497 + N)), 'table: server ids 49497..50031 in order')
check(C.PAIR_ITEM_PACKS == 100 and C.PAIR_ASSETS >= C.PAIR_ITEM_PACKS, 'the guard needs pair 100, on windows-assets')
check(all(r['otb_flags'] & T.PICKUP and r['otb_flags'] & T.MOVE for r in rows), 'every item pickupable and moveable')
check(all((r['otb_group'] == T.GROUP_CONTAINER) == (r['kind'] == 'container') for r in rows), 'the packs and only they are containers')
check(all(bool(r['otb_flags'] & T.USEABLE) == (r['kind'] in ('sword', 'greatsword', 'axe', 'club', 'maul', 'tool')) for r in rows),
      'melee weapons and tools multi-use, nothing else')
check(all(bool(r['otb_flags'] & T.ANIM) == (r['phases'] > 1) for r in rows), 'FLAG_ANIMATION exactly when more than one phase')
check(sum(r['phases'] > 1 for r in rows) == 512, '512 animated, 23 still')
check(all(r['kind'] in T.KIND_OTB for r in rows), 'every kind has its otb rule')
check(len({r['name'].lower() for r in rows}) == N, 'no name twice')

# a wire table off the rule is refused
tmp = tmpdir('ipacks_tab_')
wire = list(csv.DictReader(open(T.DEFAULT_WIRE, newline='')))
for mut, what in ((lambda w: w.pop(), 'a missing animated row'),
                  (lambda w: w.append(dict(server='50031', client='46031', animation='1', group='')), 'a still row listed')):  # 50031: one still phase
    bad = [dict(r) for r in wire]
    mut(bad)
    p = os.path.join(tmp, 'w.csv')
    with open(p, 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=['server', 'client', 'animation', 'group'])
        wr.writeheader()
        wr.writerows(bad)
    try:
        T.rows_of(wire=p)
        check(False, 'wire: %s is refused' % what)
    except AssertionError:
        pass
src = list(csv.DictReader(open(T.DEFAULT_TABLE, encoding='utf-8', newline='')))
for mut, what in ((lambda r: r[1].update(server_id='1'), 'a server id off the rule'),
                  (lambda r: r[2].update(kind='spear'), 'an unknown kind'),
                  (lambda r: r[3].update(name=r[4]['name']), 'a name twice'),
                  (lambda r: r.pop(), 'a missing row')):
    bad = [dict(r) for r in src]
    mut(bad)
    p = os.path.join(tmp, 't.csv')
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(src[0]))
        w.writeheader()
        w.writerows(bad)
    try:
        T.rows_of(p)
        check(False, 'table: %s is refused' % what)
    except AssertionError:
        pass

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 535 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
kids, _ = scan(new)
flags = {k[2]: k[5] for k in kids}
check(all(bool(flags[r['server_id']] & T.ANIM) == (r['phases'] > 1) for r in rows), 'otb: the phase byte flag on the animated nodes')
try:
    patch_otb(otb([item_node(49600, 9999, 0, 5)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# O867: the game numbers
G = T.gear_rows()
check([g['server_id'] for g in G] == [r['server_id'] for r in rows], 'gear: one row per icon, in order')
check(all(g['stats'] == T.GS.stats_of(dict(g)) for g in G if g['kind'] in T.GEAR_KINDS), 'gear: the sets\' numbers at the level')
check(all(g['classes'] == T.STAFF_CLASSES for g in G if g['kind'] == 'wand'), 'gear: every caster wields a staff')
check(all(g['classes'] == T.GS.classes_of(g) for g in G if g['kind'] in T.GEAR_KINDS and g['kind'] != 'wand'), 'gear: the sets\' class rules')
check(sum(g['tier'] == 'unique' for g in G) == 61, 'gear: 61 uniques (44 of O867, 17 element build uniques of O873)')
check(all(dict(g['stats'])['containerSize'] in (8, 12, 20, 24) for g in G if g['kind'] == 'container'), 'gear: container sizes')
check(all(not g['stats'] and not g['classes'] for g in G if g['kind'] in ('tool', 'light')), 'gear: tools and lights no numbers')
rc_lua = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_item_packs.py'), '--lua', '--check'],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
check(rc_lua.returncode == 0, 'chaos_item_packs_gear.lua up to date (%s)' % rc_lua.stdout.strip())
mv, note = T.patch_moves('<movements>\n</movements>\n', G)
n_eq = sum(g['kind'] in T.GEAR_KINDS for g in G)
check(mv.count('event="Equip"') == n_eq and mv.count('event="DeEquip"') == n_eq and 'vocation name="Elementalist"' in mv,
      'moves: an Equip / DeEquip pair per gear piece with the class lists')
check(T.patch_moves(mv, G)[0] == mv, 'moves: a second run keeps the block')
wp, note = T.patch_weapons('<weapons>\n</weapons>\n', G)
n_w = sum(g['kind'] in ('sword', 'axe', 'club', 'bow', 'crossbow', 'wand') for g in G)
check(wp.count('<melee ') + wp.count('<distance ') + wp.count('<wand ') == n_w, 'weapons: an entry per weapon')
try:
    T.patch_weapons('<weapons>\n\t<melee id="%d" />\n</weapons>\n' % [g for g in G if g['kind'] == 'sword'][0]['server_id'], G)
    check(False, 'weapons: a taken id stops the script')
except SystemExit:
    pass

# items.xml
by = {r['key']: r for r in rows}
rows_icons, rows = rows, G
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="49') + x1.count('<item id="50') == N and T.XML_NOTE in x1, 'xml: block with 535 items and the note')
sw = [r for r in rows if r['kind'] == 'sword'][0]
check('<item id="%d" article="a" name="%s">' % (sw['server_id'], sw['name']) in x1 or
      '<item id="%d" article="an" name="%s">' % (sw['server_id'], sw['name']) in x1, 'xml: a sword with its article and name')
boots = [r for r in rows if r['kind'] == 'boots' and r['name'].endswith('Boots')][0]
check('article="a pair of" name="%s"' % boots['name'] in x1, 'xml: boots are "a pair of"')
check('key="slotType" value="two-handed"' in x1 and 'key="slotType" value="ring"' in x1 and 'key="containerSize" value="20"' in x1
      and 'key="weaponType" value="wand"' in x1, 'xml: slots, two-handed weapons, the pack size, staffs as wands')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
check('key="attack"' in x1 and 'key="armor"' in x1 and 'key="absorbPercent' in x1, 'xml: the real numbers')
renamed = [dict(r, name='Renamed Thing') if r is sw else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('Renamed Thing') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="49600" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="10" name="%s" />\n</items>' % sw['name'].lower()), rows)
    check(False, 'xml: a stock name stops the script')
except SystemExit as e:
    check('NAME_CLASH' in str(e), 'xml: a stock name stops the script (%s)' % e)


def server(config):
    d = tmpdir('ipackssrv_')
    if config is not None:
        open(os.path.join(d, 'config.lua'), 'w').write(config)
    os.makedirs(os.path.join(d, 'data', 'items'))
    open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(2400, 2400)]))
    open(os.path.join(d, 'data', 'items', 'items.xml'), 'w').write('<?xml version="1.0"?>\n<items>\n</items>\n')
    for sub, root in (('movements', 'movements'), ('weapons', 'weapons')):
        os.makedirs(os.path.join(d, 'data', sub))
        open(os.path.join(d, 'data', sub, sub + '.xml'), 'w').write('<%s>\n</%s>\n' % (root, root))
    return d


def snap(d):
    out = {}
    for root, _, files in os.walk(os.path.join(d, 'data')):
        for n in files:
            out[os.path.join(root, n)] = open(os.path.join(root, n), 'rb').read()
    return out


def run(d, *extra):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_item_packs.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 98\n', 'pair 98'),
                   ('chaosClientPair = 99\n', 'pair 99')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: itempacks skipped') and 'client pair 100' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 100\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 100, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows_icons) and 2400 in ids,
      'pair 100: 535 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50031"' in xmlb and by[rows[-1]['key']]['name'].encode() in xmlb, 'pair 100: items.xml written')
check(b'event="Equip"' in after[os.path.join(d, 'data', 'movements', 'movements.xml')] and
      b'<wand id="' in after[os.path.join(d, 'data', 'weapons', 'weapons.xml')], 'pair 100: movements.xml and weapons.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 100: a second run changes nothing')

# a unique on a pack piece (O1177): uniqueequip takes its Equip entry into its own block; both steps again change nothing
import install_unique_equip as UE  # noqa: E402
moves = lambda: open(os.path.join(d, 'data', 'movements', 'movements.xml'), encoding='utf-8').read()  # noqa: E731
base = re.search(r'event="Equip" itemid="(\d+)" slot="(\w+)" level="(\d+)"', moves())
rule = [{'id': int(base.group(1)), 'name': 'Test Unique', 'slot': base.group(2), 'level': 5, 'lines': [], 'vocations': None}]
one, stock, _ = UE.patch_moves(moves(), rule)
again, _ = T.patch_moves(one, rows)
two, stock2, _ = UE.patch_moves(again, rule)
check(one != moves() and stock[rule[0]['id']]['level'] == int(base.group(3)), 'a unique on a pack piece: its stock rule is taken in')
check(two == one and stock2 == stock, 'a unique on a pack piece: the pack step and uniqueequip a second time give the same file')
bad = one.replace('</movements>', '\t<movevent event="Equip" itemid="%d" slot="head" />\n</movements>' % rule[0]['id'])
try:
    T.patch_moves(bad, rows)
    check(False, 'an entry of another hand is still refused')
except SystemExit as e:
    check('already has an entry' in str(e), 'an entry of another hand is still refused')

# install_all wiring
check('itempacks' in A.STEPS and A.STEPS.index('itempacks') == A.STEPS.index('libraryrealms') + 1, 'install_all: itempacks right after libraryrealms')
check(callable(getattr(A, 'step_itempacks', None)) and 'itempacks    tools/install_item_packs.py' in A.__doc__, 'install_all: the step and its docstring line')

for p in TMP:
    shutil.rmtree(p, ignore_errors=True)
print('install_item_packs_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
