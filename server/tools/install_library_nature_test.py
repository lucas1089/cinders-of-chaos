#!/usr/bin/env python3
"""python3 -I server/tools/install_library_nature_test.py : install_library_nature.py on the committed table and on synthetic server
files (200 rows: ids, kinds, names, flags by kind, the water and lava that block, nine 12 piece edge sets, FLAG_ANIMATION from
item_wire_nature.csv; the nodes added and verified, idempotent; the items.xml block added once, kept, rewritten on a change,
refused when an id is taken outside it; a row off the rule or a wire table that misses a row refused; the client pair guard end to
end, PAIR_LIBRARY_NATURE = 103; the install_all wiring of `librarynature` and `naturewire`). No base server needed (O880)."""
import csv, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_library_nature as T  # noqa: E402
import install_all as A  # noqa: E402
import client_pair as C  # noqa: E402
from install_pack_items import patch_otb, verify_otb  # noqa: E402
from install_gems import scan, escape, attr, START, END, A_SERVERID, A_CLIENTID  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL:', what)


def item_node(sid, cid, flags=0, group=0):
    body = struct.pack('<I', flags) + attr(A_SERVERID, struct.pack('<H', sid)) + attr(A_CLIENTID, struct.pack('<H', cid))
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def otb(nodes):
    root = bytes([START, 0]) + escape(struct.pack('<I', 0))
    return b'\x00\x00\x00\x00' + root + b''.join(nodes) + bytes([END])


rows = T.rows_of()
N = 200
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(46032, 46032 + N)), 'table: client ids 46032..46231 in order')
check([r['server_id'] for r in rows] == list(range(50032, 50032 + N)), 'table: server ids 50032..50231 in order')
check(C.PAIR_LIBRARY_NATURE == 103, 'the guard needs pair 103')
kinds = {}
for r in rows:
    kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
check(kinds == {'ground': 25, 'void': 32, 'border': 108, 'solid': 30, 'flat': 5}, 'kinds (%s)' % kinds)
check(all(r['speed'] > 0 and r['otb_group'] == 1 for r in rows if r['kind'] in ('ground', 'void')), 'grounds: group 1 with a speed')
check(all(r['otb_flags'] & T.SOLID and r['otb_flags'] & (T.PATH if r['kind'] == 'solid' else 0) == (T.PATH if r['kind'] == 'solid' else 0)
          for r in rows if r['kind'] in ('void', 'solid')), 'the lava and the solid decor block')
check(not any(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('ground', 'border', 'flat')), 'grounds, borders and flat decor block nothing')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
check(all(r['top_order'] == 1 and r['otb_flags'] & T.ONTOP for r in rows if r['kind'] == 'border'), 'edges on top, order 1')
check(all(bool(r['otb_flags'] & T.ANIM) == (r['phases'] > 1) for r in rows), 'animated exactly when more than one phase')
check(all(r['name'].startswith(T.ROLES) for r in rows) and len({r['name'] for r in rows}) == N, 'names start with their role, none twice')
check(sum(1 for r in rows if r['otb_flags'] & T.ANIM) == 105, '105 animated nodes')
check(all(r['light_level'] > 0 for r in rows if r['ex']['family'] in ('nat_lava', 'nat_lavafall', 'nat_brazier', 'nat_flame')),
      'lava and fire keep their light')

# a row off the rule is refused
tmp = tempfile.mkdtemp(prefix='lnature_tab_')
src = list(csv.DictReader(open(T.DEFAULT_TABLE, encoding='utf-8', newline='')))
for mut, what in ((lambda r: r[0].update(otb_flags='1'), 'a ground that blocks'),
                  (lambda r: r[1].update(server_id='1'), 'a server id off the rule'),
                  (lambda r: r[2].update(name='marsh floor'), 'a name off the prefix'),
                  (lambda r: r[3].update(otb_flags=str(int(r[3]['otb_flags']) | T.ANIM)), 'FLAG_ANIMATION in the table'),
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
check(c['new'] == N and c['updated'] == 0, 'otb: 200 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50100, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="50') == N and 'name="swamp bog edge n"' in x1, 'xml: block added with 200 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='lava renamed') if r['key'] == 'nat_lava_a' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('lava renamed') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="50100" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass


def server(config):
    d = tempfile.mkdtemp(prefix='lnaturesrv_')
    if config is not None:
        open(os.path.join(d, 'config.lua'), 'w').write(config)
    os.makedirs(os.path.join(d, 'data', 'items'))
    open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(2400, 2400)]))
    open(os.path.join(d, 'data', 'items', 'items.xml'), 'w').write('<?xml version="1.0"?>\n<items>\n</items>\n')
    return d


def snap(d):
    out = {}
    for root, _, files in os.walk(os.path.join(d, 'data')):
        for n in files:
            out[os.path.join(root, n)] = open(os.path.join(root, n), 'rb').read()
    return out


def run(d, *extra):
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_library_nature.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 100\n', 'pair 100'),
                   ('chaosClientPair = 102\n', 'pair 102')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: librarynature skipped') and 'client pair 103' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 103\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'installing' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 103, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 103: 200 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50231"' in xmlb and b'banner standard m' in xmlb, 'pair 103: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 103: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 104\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 103\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(50100, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('librarynature' in A.STEPS and A.STEPS.index('librarynature') == A.STEPS.index('itempacks') + 1,
      'install_all: the step runs right after itempacks')
check('naturewire' in A.STEPS and A.STEPS.index('naturewire') == A.STEPS.index('artrestorewire') + 1 and
      A.STEPS.index('naturewire') > A.STEPS.index('runepotionwire') > A.STEPS.index('itemwire'),
      'install_all: naturewire after itemwire, runepotionwire and artrestorewire')
check('librarynature' in A.__doc__ and 'install_library_nature.py' in A.__doc__ and 'naturewire' in A.__doc__,
      'install_all: the docstring lists the steps')
check(hasattr(A, 'step_librarynature') and hasattr(A, 'step_naturewire'), 'install_all: the step functions')
import inspect  # noqa: E402
src_nw = inspect.getsource(A.step_naturewire)
check('item_wire_nature.csv' in src_nw and "'PAIR_LIBRARY_NATURE'" in src_nw, 'naturewire: the nature table behind PAIR_LIBRARY_NATURE')

# the wire table must list exactly the animated rows
w = os.path.join(tmp, 'w.csv')
lines = open(T.DEFAULT_WIRE, encoding='utf-8').read().split('\n')
open(w, 'w').write('\n'.join(lines[:-2]) + '\n')
try:
    T.rows_of(T.DEFAULT_TABLE, w)
    check(False, 'a wire table that misses an animated row is refused')
except AssertionError:
    pass

print('install_library_nature_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
