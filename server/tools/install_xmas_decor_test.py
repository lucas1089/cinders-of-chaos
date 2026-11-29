#!/usr/bin/env python3
"""python3 -I server/tools/install_cliff_art_test.py : install_xmas_decor.py on the committed table and on synthetic server files (658 rows:
ids, kinds, names, flags, lights; the nodes added and verified, idempotent; the items.xml block added once, kept, rewritten on a
change, refused when an id is taken outside it; the client pair guard end to end, PAIR_XMAS = 93; the install_all wiring).
No base server needed (O792)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_xmas_decor as T  # noqa: E402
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
check(len(rows) == 658 and [r['client_id'] for r in rows] == list(range(44606, 45264)), 'table: client ids 44606..45263 in order')
check([r['server_id'] for r in rows] == list(range(48606, 49264)), 'table: server ids 48606..49263 in order')
check(C.PAIR_XMAS == 93 and C.PAIR_ASSETS >= C.PAIR_XMAS, 'the guard needs pair 93, on windows-assets')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'not pickupable, moveable or stackable')
solid = [r for r in rows if r['blocking'] == 'solid']
walls = [r for r in rows if r['blocking'] == 'wall_overlay']
arches = [r for r in rows if r['blocking'] == 'walk_behind']
check(len(solid) == 394 and all(r['otb_flags'] & 5 == 5 for r in solid), 'solid pieces block and block the path')
check(len(walls) == 256 and all(r['otb_flags'] & T.HANG and not r['otb_flags'] & 1 for r in walls), 'wall pieces hang and block nothing')
check(len(arches) == 8 and all(r['otb_flags'] & T.ONTOP and r['top_order'] == 3 and not r['otb_flags'] & 1 for r in arches),
      'arches are on top and block nothing')
lit = [r for r in rows if r['phases'] == 4]
check(len(lit) == 209 and all(r['otb_flags'] & T.ANIM and r['light_level'] == 2 for r in lit), 'lit pieces animate and give light')
check(all(r['name'] == r['name'].lower() and r['name'].isascii() for r in rows), 'English lower case names')

# items.otb
base = otb([item_node(2671, 3582)])
new, c = patch_otb(base, rows)
check(c['new'] == 658 and c['updated'] == 0, 'otb: 658 nodes added')
check(verify_otb(new, rows) >= 658, 'otb: every node verified')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(48700, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="4') == 658 and 'article="a" name="small red present"' in x1, 'xml: block added with 658 items')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='renamed tree') if r['key'] == 'tree_classic' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('renamed tree') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="48700" name="taken" />\n</items>'), rows)
    check(False, 'xml: a taken id stops the script')
except SystemExit:
    pass
# O794: the stock items of these names (loot reads items by name) are left alone; a decor piece of a stock name stops the script
stock = ''.join('\t<item id="%d" name="%s" />\n' % (2688 + i, n)
                for i, n in enumerate(('candy cane', 'Snowman', 'snow globe', 'angel figurine', 'candy tree')))
check(all(r['name'] not in ('candy cane', 'snowman', 'snow globe', 'angel figurine', 'candy tree') for r in rows),
      'table: no decor piece has the name of a stock item')
x4, note4 = T.patch_xml(xml.replace('</items>', stock + '</items>'), rows)
check('added' in note4 and 'name="christmas snowman"' in x4, 'xml: decor names beside the stock items of their old names')
try:
    T.patch_xml(xml.replace('</items>', '\t<item id="7171" name="Christmas Snowman" />\n</items>'), rows)
    check(False, 'xml: a stock item of a decor name stops the script')
except SystemExit as e:
    check("'christmas snowman'" in str(e), 'xml: the refusal names the clash: %s' % e)


def server(config):
    d = tempfile.mkdtemp(prefix='xmassrv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_xmas_decor.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 83\n', 'pair 83'), ('chaosClientPair = 92\n', 'pair 92')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: xmasdecor skipped') and 'client pair 93' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 93\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'installing' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 93, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 93: 658 nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="49263"' in xmlb and b'name="masonry market warming hearth"' in xmlb, 'pair 93: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 93: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 99\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 93\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(48700, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring
check('xmasdecor' in A.STEPS and A.STEPS.index('xmasdecor') == A.STEPS.index('cliffart') + 1, 'install_all: the step runs right after cliffart')
check(A.STEPS.index('xmasdecor') < A.STEPS.index('itemwire'), 'install_all: before itemwire')
check('xmasdecor' in A.__doc__ and 'install_xmas_decor.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_xmasdecor'), 'install_all: the step function')

print('install_xmas_decor_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
