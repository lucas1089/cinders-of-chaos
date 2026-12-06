#!/usr/bin/env python3
"""python3 -I server/tools/install_void_lip_test.py : install_void_lip.py on the committed table and on synthetic server files
(72 rows: ids, sets, pieces, names, flags; the nodes added and verified, idempotent; the items.xml block added once, kept,
rewritten on a change, refused when an id is taken outside it; the client pair guard end to end, PAIR_VOID_LIP = 107; the
install_all wiring). No base server needed (O906)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_void_lip as T  # noqa: E402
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
N = 72
PIECES = ['n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw']
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(46502, 46502 + N)), 'table: client ids 46502..46573 in order')
check([r['server_id'] for r in rows] == list(range(50502, 50502 + N)), 'table: server ids 50502..50573 in order')
check(C.PAIR_VOID_LIP == 107 and C.PAIR_ASSETS >= 107, 'the guard needs pair 107')
sets = {}
for r in rows:
    sets.setdefault(r['ex']['set'], []).append(r['ex']['piece'])
check(sorted(sets) == ['heaven', 'sky_ash', 'sky_blood', 'sky_cloud', 'sky_marble', 'sky_rot'], 'six sets: %s' % sorted(sets))
check(all(sorted(v) == sorted(PIECES) for v in sets.values()), 'every set holds the 12 border pieces once')
check(all((r['otb_group'], r['otb_flags'], r['top_order']) == (0, T.ONTOP, 1) for r in rows), 'border pieces: group 0, ONTOP, top 1')
check(not any(r['otb_flags'] & (1 | 32 | 64 | 128) for r in rows), 'nothing blocks, nothing pickupable, moveable or stackable')
check(len({r['name'] for r in rows}) == N and all(' void lip ' in r['name'] for r in rows), 'names name the void lip, none twice')

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 72 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50502, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count(' void lip ') == N and 'name="ruined heaven cracked sky marble void lip north"' in x1,
      'xml: block added with 72 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='void lip renamed') if r['client_id'] == 46502 else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('void lip renamed') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="50510" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass


def server(config):
    d = tempfile.mkdtemp(prefix='voidlipsrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_void_lip.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 105\n', 'pair 105'),
                   ('chaosClientPair = 106\n', 'pair 106')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: voidlip skipped') and 'client pair 107' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 107\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 107, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 107: 72 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50573"' in xmlb and b'heaven marble void lip' in xmlb, 'pair 107: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 107: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 109\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 107\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(50502, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('voidlip' in A.STEPS and A.STEPS.index('voidlip') == A.STEPS.index('cryptkit') + 1,
      'install_all: the step runs right after cryptkit (pair 107 follows the crypt kit of pair 105)')
check('voidlip' in A.__doc__ and 'install_void_lip.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_voidlip'), 'install_all: the step function')

print('install_void_lip_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
