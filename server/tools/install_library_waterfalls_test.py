#!/usr/bin/env python3
"""python3 -I server/tools/install_library_waterfalls_test.py : install_library_waterfalls.py on the committed table and on synthetic
server files (64 rows: ids, kinds, names, flags by kind, the falls and deep pools that block, the shallow pool that does not,
FLAG_ANIMATION from item_wire_waterfalls.csv; the nodes added and verified, idempotent; the items.xml block added once, kept,
rewritten on a change, refused when an id is taken outside it; a row off the rule or a wire table that misses a row refused; the
client pair guard end to end, PAIR_WATERFALLS = 116; the install_all wiring of `librarywaterfalls` and `waterfallswire`). No base
server needed (O942)."""
import csv, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_library_waterfalls as T  # noqa: E402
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
N = 64
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(48419, 48419 + N)), 'table: client ids 48419..48482 in order')
check([r['server_id'] for r in rows] == list(range(52419, 52419 + N)), 'table: server ids 52419..52482 in order')
check(C.PAIR_WATERFALLS == 116 and C.PAIR_WATERFALLS > C.PAIR_FX_FEET, 'the guard needs pair 116')
kinds = {}
for r in rows:
    kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
check(kinds == {'ground': 1, 'void': 3, 'solid': 26, 'flat': 34}, 'kinds (%s)' % kinds)
check(all(r['kind'] == 'solid' for r in rows if '_fall' in r['key'] or '_stream_' in r['key'] or '_body_' in r['key']),
      'every fall blocks')
check([r['key'] for r in rows if r['kind'] == 'ground'] == ['wf_classic_pool'], 'the classic pool is the walkable water')
check(all(r['speed'] > 0 and r['otb_group'] == 1 for r in rows if r['kind'] in ('ground', 'void')), 'grounds: group 1 with a speed')
check(all(r['otb_flags'] & T.SOLID and r['otb_flags'] & (T.PATH if r['kind'] == 'solid' else 0) == (T.PATH if r['kind'] == 'solid' else 0)
          for r in rows if r['kind'] in ('void', 'solid')), 'the deep water and the falls block')
check(not any(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('ground', 'flat')), 'the shallow pool, lips and foam block nothing')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
check(all(bool(r['otb_flags'] & T.ANIM) == (r['phases'] > 1) for r in rows), 'animated exactly when more than one phase')
check(all(r['name'].startswith(T.ROLES) for r in rows) and len({r['name'] for r in rows}) == N, 'names start with their role, none twice')
check(sum(1 for r in rows if r['otb_flags'] & T.ANIM) == 64, '64 animated nodes')
check({r['ex']['family'] for r in rows} == {'wf_' + s for s in ('classic', 'curtain', 'glacial', 'jade', 'night', 'nightglow', 'swamp')},
      'the six sets and the night glow twin')

# a row off the rule is refused
tmp = tempfile.mkdtemp(prefix='lwaterfalls_tab_')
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
check(c['new'] == N and c['updated'] == 0, 'otb: 64 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(52430, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="524') == N and 'name="waterfall classic fall south"' in x1, 'xml: block added with 64 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='waterfall renamed') if r['key'] == 'wf_jade_water' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('waterfall renamed') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="52430" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass


def server(config):
    d = tempfile.mkdtemp(prefix='lwaterfallssrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_library_waterfalls.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 103\n', 'pair 103'),
                   ('chaosClientPair = 115\n', 'pair 115')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: librarywaterfalls skipped') and 'client pair 116' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 116\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'installing' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 116, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 116: 64 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="52482"' in xmlb and b'waterfall swamp foam east' in xmlb, 'pair 116: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 116: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 117\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 116\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(52430, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('librarywaterfalls' in A.STEPS and A.STEPS.index('librarywaterfalls') == A.STEPS.index('packdecor4') + 1,
      'install_all: the step runs right after packdecor4')
check('waterfallswire' in A.STEPS and A.STEPS.index('waterfallswire') == A.STEPS.index('skykitwire') + 1 and
      A.STEPS.index('waterfallswire') > A.STEPS.index('itemwire') and A.STEPS.index('waterfallswire') > A.STEPS.index('librarywaterfalls'),
      'install_all: waterfallswire after itemwire and skykitwire')
check('librarywaterfalls' in A.__doc__ and 'install_library_waterfalls.py' in A.__doc__ and 'waterfallswire' in A.__doc__,
      'install_all: the docstring lists the steps')
check(hasattr(A, 'step_librarywaterfalls') and hasattr(A, 'step_waterfallswire'), 'install_all: the step functions')
import inspect  # noqa: E402
src_ww = inspect.getsource(A.step_waterfallswire)
check('item_wire_waterfalls.csv' in src_ww and "'PAIR_WATERFALLS'" in src_ww, 'waterfallswire: the table behind PAIR_WATERFALLS')

# the wire table must list exactly the animated rows
w = os.path.join(tmp, 'w.csv')
lines = open(T.DEFAULT_WIRE, encoding='utf-8').read().split('\n')
open(w, 'w').write('\n'.join(lines[:-2]) + '\n')
try:
    T.rows_of(T.DEFAULT_TABLE, w)
    check(False, 'a wire table that misses an animated row is refused')
except AssertionError:
    pass

print('install_library_waterfalls_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
