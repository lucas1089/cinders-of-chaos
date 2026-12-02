#!/usr/bin/env python3
"""Tests of group_by_look.py on a synthetic pair built here (no real pair; numpy and Pillow).

python3 -I mapeditor/tools/group_by_look_test.py
"""
import csv
import json
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'client', 'tools', 'sprites'))
import group_by_look as G  # noqa: E402
import check_pair_test as P  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


def square(x0, y0, n, colour, tweak=None):
    px = {(y * 32 + x): colour for y in range(y0, y0 + n) for x in range(x0, x0 + n)}
    if tweak:
        px.update(tweak)
    return px


RED, BLUE, GREEN = (200, 30, 30, 255), (30, 40, 210, 255), (20, 180, 40, 255)


def ring(cx, cy, colour):
    px = {}
    for y in range(32):
        for x in range(32):
            d = (x - cx) ** 2 + (y - cy) ** 2
            if 25 <= d <= 81:
                px[y * 32 + x] = colour
    return px


def stripes():
    return {(y * 32 + x): ((255, 255, 0, 255) if (x // 3) % 2 else (90, 0, 140, 255))
            for y in range(4, 28) for x in range(4, 28)}


def build_pair(d):
    recs = [P.record(square(6, 6, 14, RED)),                                     # 1
            P.record(square(6, 6, 14, RED)),                                     # 2 same pixels as 1
            P.record(square(6, 6, 14, RED, {6 * 32 + 6: (205, 30, 30, 255)})),   # 3 one pixel a shade off
            P.record(ring(12, 12, BLUE)),                                        # 4
            P.record(ring(18, 17, BLUE)),                                        # 5 the same ring moved
            P.record(square(8, 8, 16, GREEN)),                                   # 6 left half of a 2x1
            P.record(square(8, 8, 16, GREEN)),                                   # 7 right half
            P.record(stripes())]                                                 # 8
    items = [P.entry(b'', [P.group([1])]),          # 100
             P.entry(b'', [P.group([2])]),          # 101 exact duplicate look of 100
             P.entry(b'', [P.group([3])]),          # 102 near duplicate of 100
             P.entry(b'', [P.group([4])]),          # 103
             P.entry(b'', [P.group([5])]),          # 104 near duplicate of 103 (moved)
             P.entry(b'', [P.group([0])]),          # 105 empty look
             P.entry(b'', [P.group([6, 7], w=2)]),  # 106 a 2x1 item
             P.entry(b'', [P.group([8])])]          # 107 alone
    dat, spr = os.path.join(d, 'Tibia.dat'), os.path.join(d, 'Tibia.spr')
    base = P.good_parts()
    with open(dat, 'wb') as f:
        f.write(P.dat_bytes(items, base[2], base[3], base[4]))
    with open(spr, 'wb') as f:
        f.write(P.spr_bytes(recs))
    return dat, spr


def otb_node(sid, cid, group=1):
    props = bytes([group]) + struct.pack('<I', 0)
    props += bytes([0x10]) + struct.pack('<HH', 2, sid) + bytes([0x11]) + struct.pack('<HH', 2, cid)
    esc = bytearray()
    for b in props:
        if b in (0xFD, 0xFE, 0xFF):
            esc.append(0xFD)
        esc.append(b)
    return b'\xfe' + bytes(esc) + b'\xff'


def build_otb(d, pairs):
    root = b'\x00\x00\x00\x00' + b'\xfe\x00' + struct.pack('<I', 0) + b''.join(otb_node(s, c) for s, c in pairs) + b'\xff'
    path = os.path.join(d, 'items.otb')
    with open(path, 'wb') as f:
        f.write(root)
    return path


def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def main():
    d = tempfile.mkdtemp(prefix='group_by_look_test_')
    try:
        dat, spr = build_pair(d)
        # 0x02FE and 0x02FD carry escaped bytes in the otb; client 102 has two server ids (the lowest is listed)
        pairs = [(2000, 100), (2001, 101), (2050, 102), (2002, 102), (0x02FE, 103), (0x02FD, 104), (2005, 106),
                 (2006, 107)]
        otb = build_otb(d, pairs)
        m = G.read_otb(otb)
        ok(m == {100: [2000], 101: [2001], 102: [2002, 2050], 103: [0x02FE], 104: [0x02FD], 106: [2005],
                 107: [2006]}, 'otb read with escaped bytes: %s' % m)
        xml = os.path.join(d, 'items.xml')
        with open(xml, 'w', encoding='latin-1') as f:
            f.write('<items>\n<item id="2000" name="red box"/>\n<item fromid="2001" toid="2002" name="red copy">'
                    '<attribute key="weight" value="1"/></item>\n<item id="766" name="blue ring"/>\n</items>\n')
        names = G.read_names(xml)
        ok(names.get(2000) == 'red box' and names.get(2002) == 'red copy' and names.get(766) == 'blue ring',
           'items.xml names, fromid / toid: %s' % names)

        import datspr
        res = G.analyse(datspr.Dat(dat), datspr.Spr(spr))
        ok(105 not in res['looks'] and len(res['looks']) == 7, 'empty look left out: %s' % sorted(res['looks']))
        ok(res['exact'] == [[100, 101]], 'exact duplicate looks: %s' % res['exact'])
        near = {(a, b) for a, b, _, _ in res['near']}
        ok((100, 102) in near, 'one pixel a shade off is a near duplicate: %s' % res['near'])
        ok((103, 104) in near, 'a moved picture is a near duplicate (cropped hash): %s' % res['near'])
        ok(not any(107 in p or 106 in p for p in near), 'stripes and the 2x1 item have no near duplicate')
        ok(not any(101 in p for p in near), 'an exact copy is reported once, as exact')
        ok(any(v[:2] == [1, 2] and 100 in u and 101 in u for v, u in res['sprite_dups']),
           'duplicate sprites 1 and 2 and their items: %s' % res['sprite_dups'])
        ok(not any(3 in v for v, _ in res['sprite_dups']), 'a sprite one pixel off is no exact duplicate sprite')
        groups = [sorted(i for i, _, _ in g[1]) for g in res['groups']]
        ok([100, 101, 102] in groups and [103, 104] in groups, 'look groups: %s' % groups)
        ok(not any(106 in g or 107 in g for g in groups), 'singletons are not a group: %s' % groups)
        ok(groups[0] == [100, 101, 102], 'biggest group first: %s' % groups)
        res2 = G.analyse(datspr.Dat(dat), datspr.Spr(spr))
        ok(res2['groups'] == res['groups'] and res2['near'] == res['near'], 'same input, same result')
        tight = G.analyse(datspr.Dat(dat), datspr.Spr(spr), near_bits=0, near_hist=0.0)
        tn = {(a, b) for a, b, _, _ in tight['near']}
        ok((100, 102) not in tn and (103, 104) in tn, 'zero thresholds keep only the moved copy: %s' % tight['near'])

        # command line: refuses an --out in the repo, writes the files, merges into an editor folder
        try:
            G.main([dat, spr, '--out', os.path.join(ROOT, 'zz_look_out')])
            ok(False, '--out inside the repository refused')
        except SystemExit as e:
            ok('repository' in str(e), 'refusal text: %s' % e)
        ok(not os.path.exists(os.path.join(ROOT, 'zz_look_out')), 'nothing written in the repo')
        try:
            G.main([dat, spr, '--out', os.path.join(d, 'x'), '--near-bits', '8'])
            ok(False, '--near-bits above 7 refused')
        except SystemExit:
            pass
        out0 = os.path.join(d, 'nootb')
        G.main([dat, spr, '--out', out0])
        ok(not os.path.exists(os.path.join(out0, 'look_groups_tilesets.json')), 'no palette without --otb')
        ok(os.path.exists(os.path.join(out0, 'look_groups.csv')), 'the CSV report without --otb')

        editor = os.path.join(d, 'editor')
        os.makedirs(editor)
        stock = {'raw': {'Stock': [1, 2]}, 'terrain': {'Grounds': [3]}}
        with open(os.path.join(editor, 'tilesets.json'), 'w', encoding='utf-8') as f:
            json.dump(stock, f)
        out = os.path.join(d, 'out')
        G.main([dat, spr, xml, '--otb', otb, '--out', out, '--editor-data', editor])
        pal = json.load(open(os.path.join(out, 'look_groups_tilesets.json')))
        ok(pal == {'raw': {'Look groups': [2000, 2001, 2002, 0x02FE, 0x02FD],
                           'Look duplicates': [2000, 2001, 2002, 0x02FE, 0x02FD]}}, 'palettes in server ids: %s' % pal)
        merged = json.load(open(os.path.join(editor, 'tilesets.json')))
        ok(merged['raw']['Stock'] == [1, 2] and merged['terrain'] == {'Grounds': [3]}, 'stock palettes kept')
        ok(merged['raw']['Look groups'] == pal['raw']['Look groups'], 'palette merged into the editor')
        before = open(os.path.join(editor, 'tilesets.json')).read()
        ok(G.merge_into_editor(editor, pal) is False, 'a second merge changes nothing')
        ok(open(os.path.join(editor, 'tilesets.json')).read() == before, 'idempotent')

        g = rows(os.path.join(out, 'look_groups.csv'))
        ok([r['client_id'] for r in g] == ['100', '101', '102', '103', '104'], 'group rows: %s' % g)
        ok(g[0]['name'] == 'red box' and g[0]['server_id'] == '2000' and g[2]['server_id'] == '2002',
           'names and server ids in the group rows')
        dup = rows(os.path.join(out, 'look_duplicates.csv'))
        ok(dup[0]['kind'] == 'exact' and (dup[0]['client_a'], dup[0]['client_b']) == ('100', '101'),
           'exact row first: %s' % dup[:1])
        ok({(r['client_a'], r['client_b']) for r in dup if r['kind'] == 'near'} >= {('100', '102'), ('103', '104')},
           'near rows')
        sp = rows(os.path.join(out, 'look_duplicate_sprites.csv'))
        ok(sp and sp[0]['sprite_ids'] == '1 2' and sp[0]['client_ids'] == '100 101', 'sprite rows: %s' % sp)
        files = sorted(os.listdir(out))
        ok(files == ['look_duplicate_sprites.csv', 'look_duplicates.csv', 'look_groups.csv',
                     'look_groups_tilesets.json'], 'only the report and the palette, no picture: %s' % files)
        first = {f: open(os.path.join(out, f), 'rb').read() for f in files}
        G.main([dat, spr, xml, '--otb', otb, '--out', out])
        ok(all(open(os.path.join(out, f), 'rb').read() == first[f] for f in files), 'byte for byte the same twice')

        outp = os.path.join(d, 'outpt')
        G.main([dat, spr, '--otb', otb, '--out', outp, '--lang', 'pt'])
        palp = json.load(open(os.path.join(outp, 'look_groups_tilesets.json')))
        ok(sorted(palp['raw']) == ['Duplicados por aparência', 'Grupos por aparência'], 'pt-BR names')
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if fails:
        print('%d failure(s)' % fails)
        return 1
    print('group_by_look_test: all passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
