#!/usr/bin/env python3
"""python3 -I server/tools/install_pack_decor2_test.py : install_pack_decor2.py on the committed table and on synthetic server
files (the rows: ids, kinds, families, blocking by kind, the animation flag on the animated pieces only, lights, the split parts;
the nodes added and verified, idempotent; the items.xml block added once, kept, rewritten on a change, refused when an id or a
name is taken outside it; a row off the rule refused; the client pair guard end to end, PAIR_PACK_DECOR2 = 111; the install_all
wiring after packtiles of O910 or, without it, after looticons). No base server needed (O911)."""
import os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_pack_decor2 as T  # noqa: E402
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
check(N == 97 and [r['client_id'] for r in rows] == list(range(46893, 46893 + N)), 'table: client ids 46893..46989 in order')
check([r['server_id'] for r in rows] == list(range(50893, 50893 + N)), 'table: server ids 50893..50989 in order')
check(C.PAIR_PACK_DECOR2 == 111 and C.PAIR_ASSETS >= 111, 'the guard needs pair 111; PAIR_ASSETS covers it (112 since O912)')
fams = {}
for r in rows:
    fams[r['family']] = fams.get(r['family'], 0) + 1
check(set(fams) == {'undead', 'cursed'} and all(v >= 30 for v in fams.values()), 'two families (%s)' % fams)
check(all(r['otb_flags'] & T.SOLID and r['otb_flags'] & T.PATH for r in rows if r['kind'] == 'solid'), 'solid decor blocks')
check(not any(r['otb_flags'] & (T.SOLID | T.PATH) for r in rows if r['kind'] == 'flat'), 'flat decor blocks nothing')
check(not any(r['otb_flags'] & (32 | 64 | 128) for r in rows), 'nothing pickupable, moveable or stackable')
anim = [r for r in rows if r['phases'] > 1]
check(len(anim) == 6 and all(r['otb_flags'] & T.ANIM and r['ms'] == 150 for r in anim), 'six animated pieces at 150 ms a phase')
check(not any(r['otb_flags'] & T.ANIM for r in rows if r['phases'] == 1), 'no animation flag on a still piece')
check(any(r['light_level'] for r in rows), 'some decor glows')
parts = {}
for r in rows:
    if r['part']:
        parts.setdefault(r['key'][:-2], []).append(r['part'])
check(parts.get('bone_colossus') == ['a', 'b'] and all(v[0] == 'a' and len(v) >= 2 for v in parts.values()),
      'the colossus and the other big pieces cut in parts a, b (%s)' % parts)
check(all(int(r['size'].split('x')[0]) <= 4 and int(r['size'].split('x')[1]) <= 4 for r in rows), 'no piece over 4x4 tiles')

# a row off the rule is refused
tmp = tempfile.mkdtemp(prefix='packdecor2_tab_')
text = open(T.DEFAULT_TABLE, encoding='utf-8').read()
head, sep, tail = text.partition('\n\n')
lines = head.rstrip('\n').split('\n')
for k, (old, new, what) in enumerate(((',notwalkable notmoveable blockpath minimap:', ',notmoveable minimap:', 'a solid piece without its flags'),
                                      (',50894,', ',1,', 'a server id off the rule'),
                                      (',16777221,', ',5,', 'an animated piece without the animation flag'),
                                      (',crowned bone colossus (part b),', ',Crowned Bone Colossus (part b),', 'a title case name'))):
    bad = list(lines)
    for i in range(1, len(bad)):
        if old in bad[i]:
            bad[i] = bad[i].replace(old, new, 1)
            break
    else:
        check(False, 'test: %r not in the table' % old)
    p = os.path.join(tmp, 't%d.csv' % k)
    open(p, 'w', encoding='utf-8', newline='').write('\n'.join(bad) + '\n' + (sep + tail if sep else ''))
    try:
        T.rows_of(p)
        check(False, 'table: %s is refused' % what)
    except AssertionError:
        pass
p = os.path.join(tmp, 'gap.csv')
open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines[:3] + lines[4:]) + '\n')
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
kids, _ = scan(new)
flags = {k[2]: k[5] for k in kids}
check(all(bool(flags[r['server_id']] & T.ANIM) == (r['phases'] > 1) for r in rows), 'otb: the animation flag follows the phases')
again, c2 = patch_otb(new, rows)
check(again == new and c2['new'] == 0 and c2['updated'] == 0, 'otb: a second run changes nothing')
try:
    patch_otb(otb([item_node(50900, 9999, 0, 2)]), rows)
    check(False, 'otb: a server id of another item stops the script')
except (SystemExit, AssertionError):
    pass

# items.xml
xml = '<?xml version="1.0"?>\n<items>\n\t<item id="2671" name="a ham" />\n</items>\n'
x1, note = T.patch_xml(xml, rows)
check('added' in note and x1.count('<item id="50') == N and 'name="weeping dead oak"' in x1, 'xml: block added')
x2, note2 = T.patch_xml(x1, rows)
check(x2 == x1 and 'up to date' in note2, 'xml: a second run keeps the block')
renamed = [dict(r, name='renamed oak') if r['key'] == 'weeping_dead_oak' else r for r in rows]
x3, note3 = T.patch_xml(x1, renamed)
check('rewritten' in note3 and x3.count('renamed oak') == 1 and x3.count(T.XML_BEGIN) == 1, 'xml: block rewritten')
for extra, what in (('\t<item id="50900" name="taken" />\n', 'a taken id'),
                    ('\t<item id="100" name="weeping dead tree" />\n', 'a stock item of the same name')):
    try:
        T.patch_xml(xml.replace('</items>', extra + '</items>'), rows)
        check(False, 'xml: %s stops the script' % what)
    except SystemExit:
        pass


def server(config):
    d = tempfile.mkdtemp(prefix='packdecor2srv_')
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
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install_pack_decor2.py'), os.path.join(d, 'data')] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


for cfg, label in ((None, 'no config.lua'), ('x = 1\n', 'no key'), ('chaosClientPair = 109\n', 'pair 109'),
                   ('chaosClientPair = 110\n', 'pair 110')):
    d = server(cfg)
    before = snap(d)
    rc, out = run(d)
    check(rc == 0 and out.startswith('WARNING: packdecor2 skipped') and 'client pair 111' in out and snap(d) == before,
          'guard, %s: skipped with a message, nothing written (%s)' % (label, out.strip()[:100]))
d = server('chaosClientPair = 111\n')
rc, out = run(d, '--dry-run')
check(rc == 0 and 'dry run' in out and 'items.otb.bak' not in os.listdir(os.path.join(d, 'data', 'items')),
      'pair 111, dry run: reads and reports, writes nothing')
rc, out = run(d)
after = snap(d)
kids, _ = scan(after[os.path.join(d, 'data', 'items', 'items.otb')])
ids = {k[2]: k[3] for k in kids}
check(rc == 0 and all(ids.get(r['server_id']) == r['client_id'] for r in rows) and 2400 in ids,
      'pair 111: the nodes with their client ids, the stock node kept (%s)' % out.strip()[-80:])
check(os.path.exists(os.path.join(d, 'data', 'items', 'items.otb.bak')), 'items.otb.bak kept')
xmlb = after[os.path.join(d, 'data', 'items', 'items.xml')]
check(b'id="50989"' in xmlb and b'crowned bone colossus (part a)' in xmlb, 'pair 111: items.xml written')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'pair 111: a second run changes nothing')
open(os.path.join(d, 'config.lua'), 'w').write('chaosClientPair = 112\n')
rc, out = run(d)
check(rc == 0 and snap(d) == after, 'a higher pair installs the same')
d = server('chaosClientPair = 111\n')
open(os.path.join(d, 'data', 'items', 'items.otb'), 'wb').write(otb([item_node(50900, 9999, 0, 2)]))
before = snap(d)
rc, out = run(d)
check(rc != 0 and snap(d) == before, 'a server id that belongs to another item stops the install, nothing written')

# the wiring: after packtiles (O910) when it is there, else after looticons
prev = 'packtiles' if 'packtiles' in A.STEPS else 'looticons'
check('packdecor2' in A.STEPS and A.STEPS.index('packdecor2') == A.STEPS.index(prev) + 1,
      'install_all: the step runs right after %s' % prev)
check('packdecor2' in A.__doc__ and 'install_pack_decor2.py' in A.__doc__, 'install_all: the docstring lists the step')
check(hasattr(A, 'step_packdecor2'), 'install_all: the step function')

print('install_pack_decor2_test:', 'OK' if not failed else '%d failure(s)' % failed)
sys.exit(1 if failed else 0)
