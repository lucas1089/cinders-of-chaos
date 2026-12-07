#!/usr/bin/env python3
"""python3 -I server/tools/install_pack_tiles_test.py : install_pack_tiles.py on the committed table and on synthetic server files
(the rows: ids, kinds, flags by kind, speeds, lights, the 12 edges of each ground; the nodes added and verified, idempotent; the
items.xml block added once, kept, rewritten on a change, refused when an id or a name is taken outside it; a row off the rule
refused; the client pair guard end to end, PAIR_PACK_TILES = 110; the install_all wiring). No base server needed (O910)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_pack_tiles as T  # noqa: E402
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
N = len(rows)
check(N == 123 and [r['client_id'] for r in rows] == list(range(46770, 46770 + N)), 'table: client ids 46770..46892 in order')
check([r['server_id'] for r in rows] == list(range(50770, 50770 + N)), 'table: server ids 50770..50892 in order')
check(C.PAIR_PACK_TILES == 110, 'the guard needs pair 110')
kinds = {}
for r in rows:
    kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
check(kinds.get('ground') == 12 and kinds.get('border') == 48 and kinds.get('solid', 0) + kinds.get('flat', 0) == N - 60,
      'kinds (%s)' % kinds)
check(all(r['speed'] > 0 and r['otb_group'] == 1 for r in rows if r['kind'] == 'ground'), 'grounds: group 1 with a speed')
check({r['speed'] for r in rows if r['kind'] == 'ground'} == {130, 150, 160, 170}, 'four ground speeds')
check(all(r['otb_flags'] & T.SOLID and r['otb_flags'] & T.PATH for r in rows if r['kind'] == 'solid'), 'solid decor blocks')
check(not any(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('ground', 'border', 'flat')),
      'grounds, borders and flat decor block nothing')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
check(all(r['top_order'] == 1 and r['otb_flags'] & T.ONTOP for r in rows if r['kind'] == 'border'), 'edges on top, order 1')
check(any(r['light_level'] for r in rows) and all(r['light_level'] == 0 for r in rows if r['kind'] in ('ground', 'border')),
      'some decor glows, no ground or edge does')

# a row off the rule is refused
tmp = tempfile.mkdtemp(prefix='packtiles_tab_')
text = open(T.DEFAULT_TABLE, encoding='utf-8').read()
head, _sep, tail = text.partition('\n\n')
lines = head.split('\n')
for k, (old, new, what) in enumerate(((',ground:150 minimap:', ',notwalkable ground:150 minimap:', 'a ground with other flags'),
                                      (',50771,', ',1,', 'a server id off the rule'),
                                      (',wildwood grass b,', ',Wildwood Grass b,', 'a title case name'))):
    bad = list(lines)
    for i in range(1, len(bad)):
        if old in bad[i]:
            bad[i] = bad[i].replace(old, new, 1)
            break
    p = os.path.join(tmp, 't%d.csv' % k)
    open(p, 'w', encoding='utf-8', newline='').write('\n'.join(bad) + '\n\n' + tail)
    try:
        T.rows_of(p)
        check(False, 'table: %s is refused' % what)
    except AssertionError:
        pass
p = os.path.join(tmp, 'gap.csv')
open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines[:3] + lines[4:]) + '\n\n' + tail)
try:
    T.rows_of(p)
    check(False, 'table: a missing row is refused')
except AssertionError:
    pass

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: %d nodes added' % N)
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50800, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="50') == N and 'name="wildwood grass edge dnw"' in x1, 'xml: block added')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='renamed moss') if r['key'] == 'deep_moss_a' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('renamed moss') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
for extra, what in (('\t<item id="50800" name="taken" />\n', 'a taken id'),
                    ('\t<item id="100" name="dark fir" />\n', 'a stock item of the same name')):
    try:
        T.patch_xml(xml.replace('</items>', extra + '</items>'), rows)
        check(False, 'xml: %s stops the script' % what)
    except SystemExit:
        pass


def server(config):
    d = tempfile.mkdtemp(prefix='packtilessrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_pack_tiles.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 108\n', 'pair 108'),
                   ('chaosClientPair = 109\n', 'pair 109')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: packtiles skipped') and 'client pair 110' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 110\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 110, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 110: the nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50892"' in xmlb and b'shadow slate edge dsw' in xmlb, 'pair 110: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 110: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 111\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 110\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(50800, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('packtiles' in A.STEPS and A.STEPS.index('packtiles') == A.STEPS.index('looticons') + 1,
      'install_all: the step runs right after looticons')
check('packtiles' in A.__doc__ and 'install_pack_tiles.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_packtiles'), 'install_all: the step function')

print('install_pack_tiles_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
