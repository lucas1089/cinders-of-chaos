#!/usr/bin/env python3
"""python3 -I server/tools/install_ruined_heaven_test.py : install_ruined_heaven.py on the committed table and on synthetic server files
(115 rows: ids, kinds, names, flags, the two lit pieces; the nodes added and verified, idempotent; the items.xml block added once, kept,
rewritten on a change, refused when an id is taken outside it; the client pair guard end to end, PAIR_RUINED_HEAVEN = 97, not on
windows-assets yet; the install_all wiring). No base server needed (O857)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_ruined_heaven as T  # noqa: E402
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
check(len(rows) == N and [r['client_id'] for r in rows] == list(range(45264, 45264 + N)), 'table: client ids 45264..45378 in order')
check([r['server_id'] for r in rows] == list(range(49264, 49264 + N)), 'table: server ids 49264..49378 in order')
check(C.PAIR_RUINED_HEAVEN == 97 and C.PAIR_ASSETS < C.PAIR_RUINED_HEAVEN, 'the guard needs pair 97, not built on windows-assets yet')
kinds = {}
for r in rows:
    kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
check(kinds == {'ground': 18, 'void': 2, 'border': 68, 'decor': 9, 'stump': 18}, 'kinds: 18 grounds, 2 void, 68 border, 9 decor, 18 stumps (%s)' % kinds)
check(all(r['speed'] == 100 and r['otb_group'] == 1 for r in rows if r['kind'] in ('ground', 'void')), 'grounds: group 1, speed 100')
check(all(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('void', 'stump')), 'the void and the stumps block')
check(not any(r['otb_flags'] & T.SOLID for r in rows if r['kind'] in ('ground', 'border', 'decor')), 'grounds, borders and decor block nothing')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
lit = sorted(r['key'] for r in rows if r['light_level'])
check(lit == ['altar', 'halo'] and all(r['otb_flags'] & T.ANIM for r in rows if r['light_level']), 'the halo and the altar flicker and light')
check(all(r['name'].startswith('ruined heaven ') for r in rows) and len({r['name'] for r in rows}) == N, 'names start with "ruined heaven ", none twice')

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == N and c['updated'] == 0, 'otb: 115 nodes added')
check(verify_otb(new, rows) >= N, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(49300, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count(' name="ruined heaven ') == N and 'name="ruined heaven cracked sky marble a"' in x1,
      'xml: block added with 115 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='ruined heaven renamed') if r['key'] == 'halo' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('ruined heaven renamed') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="49300" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass


def server(config):
    d = tempfile.mkdtemp(prefix='rheavensrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_ruined_heaven.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 83\n', 'pair 83'),
                   ('chaosClientPair = 96\n', 'pair 96 (the newest built)')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: ruinedheaven skipped') and 'client pair 97' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 97\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'installing' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 97, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 97: 115 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="49378"' in xmlb and b'ruined heaven burnt altar' in xmlb, 'pair 97: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 97: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 99\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 97\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(49300, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('ruinedheaven' in A.STEPS and A.STEPS.index('ruinedheaven') == A.STEPS.index('xmasdecor') + 1,
      'install_all: the step runs right after xmasdecor')
check('ruinedheaven' in A.__doc__ and 'install_ruined_heaven.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_ruinedheaven'), 'install_all: the step function')

print('install_ruined_heaven_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
