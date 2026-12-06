#!/usr/bin/env python3
"""python3 -I server/tools/install_crypt_kit_test.py : install_crypt_kit.py on the committed table and on synthetic server files
(115 rows: ids, kinds, names, flags, the six lit pieces and the wire table; the nodes added and verified, idempotent; the items.xml
block added once, kept, rewritten on a change, refused when an id is taken outside it; the client pair guard end to end,
PAIR_CRYPT_KIT = 105; the install_all wiring). No base server needed (O886)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_crypt_kit as T  # noqa: E402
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
N = 115
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(46387, 46387 + N)), "table: client ids 46387..46501 in order")
check([r['server_id'] for r in rows] == list(range(50387, 50387 + N)), "table: server ids 50387..50501 in order")
check(C.PAIR_CRYPT_KIT == 105, 'the guard needs pair 105')
kinds = {}
for r in rows:
    kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
want = {'ground': 18, 'border': 48, 'wall': 12, 'door_closed': 3, 'door_open': 3, 'decor': 15, 'stump': 14, 'hang_s': 1, 'hang_e': 1}
check(kinds == want, 'kinds: %s' % kinds)
check(all(r['speed'] == 100 and r['otb_group'] == 1 for r in rows if r['kind'] == 'ground'), 'grounds: group 1, speed 100')
check(all(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('stump', 'wall', 'door_closed')), 'stumps, walls, closed doors block')
check(all(r['otb_flags'] & T.PATH for r in rows if r['kind'] == 'wall'), 'walls block the path finder')
check(not any(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('ground', 'border', 'decor', 'door_open', 'hang_s', 'hang_e')),
      'grounds, borders, decor, open doors and sconces block nothing')
check(all(r['otb_flags'] & T.HANG for r in rows if r['kind'] in ('hang_s', 'hang_e')), 'the sconces hang')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
lit = sorted(r['key'] for r in rows if r['light_level'])
check(lit == ['brazier', 'candelabrum', 'candles', 'floor_candle', 'sconce_h', 'sconce_v'] and
      all(r['otb_flags'] & T.ANIM for r in rows if r['light_level']), 'six lit pieces flicker and light (%s)' % lit)
check(all(r['name'].startswith('crypt ') for r in rows) and len({r['name'] for r in rows}) == N, 'names start with "crypt ", none twice')
d0 = tempfile.mkdtemp(prefix='cryptwire_')
bad = os.path.join(d0, 'w.csv')
open(bad, 'w').write('server,client,animation,group\n50490,46490,1,\n')
try:
    T.rows_of(wire=bad)
    check(False, 'a wire table without every lit piece is refused')
except AssertionError:
    pass

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 115 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50400, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count(' name="crypt ') == N and 'name="crypt grave earth a"' in x1, 'xml: block added with 115 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='crypt renamed') if r['key'] == 'statue' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('crypt renamed') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="50400" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass


def server(config):
    d = tempfile.mkdtemp(prefix='cryptsrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_crypt_kit.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 100\n', 'pair 100'),
                   ('chaosClientPair = 104\n', 'pair 104')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: cryptkit skipped') and 'client pair 105' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 105\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'installing' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 105, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 105: 115 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50501"' in xmlb and b'crypt floor candle' in xmlb, 'pair 105: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 105: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 107\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 105\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(50400, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('cryptkit' in A.STEPS and A.STEPS.index('cryptkit') == A.STEPS.index('skykit') + 1,
      'install_all: the step runs right after skykit (pair 105 follows the sky kit of pair 104)')
check('cryptkit' in A.__doc__ and 'install_crypt_kit.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_cryptkit'), 'install_all: the step function')

print('install_crypt_kit_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
