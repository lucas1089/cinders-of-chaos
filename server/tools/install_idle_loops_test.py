#!/usr/bin/env python3
"""python3 -I server/tools/install_idle_loops_test.py : install_idle_loops.py (step `idleloops`, O787) on a synthetic
items.otb: below the pair 92 gate the listed nodes keep no FLAG_ANIMATION, from it they get it, only a node whose server
AND client id are the row's, idempotent, lowering the record takes it back; the shipped data/items/item_wire_idle.csv
names the client ids of the 24 recipes of client/tools/sprites/gen_idle_loops.py. No base server and no pair needed."""
import csv
import io
import json
import os
import shutil
import struct
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_idle_loops as I  # noqa: E402
from install_dark_tiles import scan  # noqa: E402
from install_gems import escape, attr, START, END, A_SERVERID, A_CLIENTID  # noqa: E402
from item_wire_table import FLAG_ANIMATION as A  # noqa: E402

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


def flags_of(path):
    kids, _ = scan(open(path, 'rb').read())
    return {k[2]: k[5] for k in kids}


def run(data, *extra):
    out = io.StringIO()
    with redirect_stdout(out):
        rc = I.main([data] + list(extra))
    return rc, out.getvalue()


d = tempfile.mkdtemp(prefix='idle_loops_test_')
try:
    data = os.path.join(d, 'data')
    os.makedirs(os.path.join(data, 'items'))
    otb_path = os.path.join(data, 'items', 'items.otb')
    open(otb_path, 'wb').write(otb([item_node(2047, 2917, 0x60), item_node(2048, 2918, 0x60),
                                    item_node(43120, 39120, 0x2005), item_node(9999, 7777, 0x10)]))
    table = os.path.join(d, 'idle.csv')
    open(table, 'w').write('server,client,animation,group\n2047,2917,1,\n43120,39120,1,\n9999,1234,1,\n55555,555,1,\n')
    cfg = os.path.join(d, 'config.lua')

    open(cfg, 'w').write('chaosClientPair = %d\n' % (client_pair.PAIR_IDLE_LOOPS - 1))
    before = open(otb_path, 'rb').read()
    rc, out = run(data, '--table', table)
    check(rc == 0 and 'WARNING' in out, 'below the gate: a warning, exit 0: %s' % out)
    check(open(otb_path, 'rb').read() == before, 'below the gate: the still nodes stay as they were')

    open(cfg, 'w').write('chaosClientPair = %d\n' % client_pair.PAIR_IDLE_LOOPS)
    rc, out = run(data, '--table', table, '--dry-run')
    check(rc == 0 and open(otb_path, 'rb').read() == before, 'dry run writes nothing')
    rc, out = run(data, '--table', table)
    f = flags_of(otb_path)
    check(rc == 0 and f[2047] == 0x60 | A and f[43120] == 0x2005 | A, 'at the gate: FLAG_ANIMATION on the listed nodes: %s' % out)
    check(f[2048] == 0x60 and f[9999] == 0x10, 'a node not listed, or listed with another client id, is left alone')
    check('2 nodes' in out and 'not present' in out, 'the report counts the nodes and the absent server id: %s' % out)
    check(os.path.exists(otb_path + '.bak') and open(otb_path + '.bak', 'rb').read() == before, 'items.otb.bak keeps the original')
    once = open(otb_path, 'rb').read()
    run(data, '--table', table)
    check(open(otb_path, 'rb').read() == once, 'a second run changes nothing')

    open(cfg, 'w').write('chaosClientPair = %d\n' % (client_pair.PAIR_IDLE_LOOPS - 2))
    run(data, '--table', table)
    check(open(otb_path, 'rb').read() == before, 'lowering the record takes the flags back: the bytes of before')
    os.remove(cfg)
    rc, out = run(data, '--table', table)
    check(rc == 0 and 'missing' in out and open(otb_path, 'rb').read() == before, 'no record: the still form')

    # --gate: the rune and Everfull potion table of pair 95 (O846, step runepotionwire) follows its own gate
    open(cfg, 'w').write('chaosClientPair = %d\n' % (client_pair.PAIR_RUNE_POTION - 1))
    rc, out = run(data, '--table', table, '--gate', 'PAIR_RUNE_POTION')
    check(rc == 0 and open(otb_path, 'rb').read() == before, 'below the pair 95 gate: the still nodes stay (%s)' % out)
    open(cfg, 'w').write('chaosClientPair = %d\n' % client_pair.PAIR_RUNE_POTION)
    rc, out = run(data, '--table', table, '--gate', 'PAIR_RUNE_POTION')
    f = flags_of(otb_path)
    check(rc == 0 and f[2047] == 0x60 | A, 'at the pair 95 gate: FLAG_ANIMATION on: %s' % out)
    # --gate PAIR_ART_RESTORE (O879, step artrestorewire): the same tool, its own gate, both ways
    open(cfg, 'w').write('chaosClientPair = %d\n' % (client_pair.PAIR_ART_RESTORE - 1))
    rc, out = run(data, '--table', table, '--gate', 'PAIR_ART_RESTORE')
    check(rc == 0 and open(otb_path, 'rb').read() == before, 'below the pair 102 gate: no phase byte (%s)' % out)
    open(cfg, 'w').write('chaosClientPair = %d\n' % client_pair.PAIR_ART_RESTORE)
    rc, out = run(data, '--table', table, '--gate', 'PAIR_ART_RESTORE')
    check(rc == 0 and flags_of(otb_path)[2047] == 0x60 | A, 'at the pair 102 gate: FLAG_ANIMATION on: %s' % out)
    open(cfg, 'w').write('chaosClientPair = %d\n' % (client_pair.PAIR_ART_RESTORE - 1))
    rc, out = run(data, '--table', table, '--gate', 'PAIR_ART_RESTORE')
    check(rc == 0 and open(otb_path, 'rb').read() == before, 'lowering below 102 takes the flag back off')
    rc, out = run(data, '--table', table, '--gate', 'NOT_A_PAIR')
    check(rc == 1 and 'not a pair constant' in out, 'a gate that is not a pair constant is refused')
finally:
    shutil.rmtree(d, ignore_errors=True)

# the shipped table: one row per node, animation 1, the client ids of the 24 recipes, none in item_wire.csv
rows = list(csv.DictReader(open(I.TABLE, newline='')))
sids = [int(r['server']) for r in rows]
check(len(sids) == len(set(sids)), 'item_wire_idle.csv: no server id twice')
check(all(r['animation'] == '1' and r['group'] == '' for r in rows), 'item_wire_idle.csv: animation 1, no group')
recipes = os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites', 'art_import', 'idle_loops')
cids = {json.load(open(os.path.join(recipes, f)))['client_id'] for f in os.listdir(recipes) if f.endswith('.json')}
check({int(r['client']) for r in rows} == cids and len(cids) == 24, 'item_wire_idle.csv names the client ids of the 24 recipes')
main = {int(r['server']) for r in csv.DictReader(open(os.path.join(os.path.dirname(I.TABLE), 'item_wire.csv'), newline=''))}
check(not (main & set(sids)), 'no idle loop node is in item_wire.csv too')
check(client_pair.PAIR_IDLE_LOOPS == 92, 'the gate is pair 92')

# the rune and Everfull potion table (O846): the client ids of gen_rune_potion_art.py, in no other wire table
runes = list(csv.DictReader(open(os.path.join(os.path.dirname(I.TABLE), 'item_wire_runes.csv'), newline='')))
rsids = [int(r['server']) for r in runes]
check(len(rsids) == len(set(rsids)) == 48, 'item_wire_runes.csv: 48 nodes, no server id twice')
check(all(r['animation'] == '1' and r['group'] == '' for r in runes), 'item_wire_runes.csv: animation 1, no group')
art = os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites', 'art_import', 'rune_potion_art.csv')
check({(int(r['server']), int(r['client'])) for r in runes}
      == {(int(r['server_id']), int(r['client_id'])) for r in csv.DictReader(open(art, newline=''))},
      'item_wire_runes.csv names the rows of rune_potion_art.csv')
check(not (main & set(rsids)) and not (set(sids) & set(rsids)), 'no rune or potion node is in another wire table')
check(client_pair.PAIR_RUNE_POTION == 95, 'the rune and potion gate is pair 95')

# the override table of the art_items pieces put back in pair 102 (O879): restored ids only, art_items server ids, every
# row also in item_wire.csv with animation 0 (the blank look of pairs 51-101), in no other gated table
restore = list(csv.DictReader(open(os.path.join(os.path.dirname(I.TABLE), 'item_wire_restore.csv'), newline='')))
xsids = [int(r['server']) for r in restore]
check(len(xsids) == len(set(xsids)) == 146, 'item_wire_restore.csv: 146 nodes, no server id twice')
check(all(r['animation'] == '1' and r['group'] == '' for r in restore), 'item_wire_restore.csv: animation 1, no group')
artc = os.path.join(HERE, '..', 'data', 'items', 'art_items.csv')
artmap = {int(r['client_id']): int(r['server_id']) for r in csv.DictReader(open(artc, newline=''))}
restored = {int(r['id']) for r in csv.DictReader(open(os.path.join(HERE, '..', '..', 'client', 'tools', 'sprites', 'pair51_keep.csv'),
                                                         newline='')) if 'O879' in r['reason']}
check(all(int(r['client']) in restored and artmap[int(r['client'])] == int(r['server']) for r in restore),
      'item_wire_restore.csv names restored art_items pieces by their server ids')
mainrows = {int(r['server']): r for r in csv.DictReader(open(os.path.join(os.path.dirname(I.TABLE), 'item_wire.csv'), newline=''))}
check(all(s in mainrows and mainrows[s]['animation'] == '0' for s in xsids),
      'every restored node stays in item_wire.csv with animation 0 (the override turns it on from pair 102)')
check(not (set(xsids) & (set(sids) | set(rsids))), 'no restored node is in the idle or rune table')
check(client_pair.PAIR_ART_RESTORE == 102, 'the restored art gate is pair 102')

print('install_idle_loops_test: %s' % ('OK' if not failed else '%d FAILED' % failed))
sys.exit(1 if failed else 0)
