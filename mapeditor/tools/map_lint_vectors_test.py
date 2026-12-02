#!/usr/bin/env python3
"""The shared vectors of the editor's map error rules (O837): the Python audits give what the file says.

    python3 -I mapeditor/tools/map_lint_vectors_test.py            # check
    python3 -I mapeditor/tools/map_lint_vectors_test.py --write    # rebuild map_lint_vectors.json from the cases below

mapeditor/tools/map_lint_vectors.json holds synthetic items (the attributes audit_map_synth.py writes into items.otb /
items.xml, and the facts the editor's core reads: known, ground, solid, door, teleport, roof, dup), the border and wall
tables, the 256 border and 16 wall neighbour patterns, and cases of tiles and houses with the findings expected.
This test writes each case as a synthetic map, runs server/tools/audit_map_tiles.py (O511) and
server/tools/audit_houses.py (O513) on it and compares their findings, and the facts of their item tables, with the
file; mapeditor/tools/maplint_core_test.cpp runs the editor's C++ port (editor/core/cindersmaplint.h, patch 0044) on
the same file. A rule changed on one side fails one of the two tests. Needs numpy (as the audits do).
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TOOLS = os.path.join(ROOT, 'server', 'tools')
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
import audit_houses as H  # noqa: E402
import audit_map_synth as S  # noqa: E402
import audit_map_tiles as A  # noqa: E402
import map_tile_rules as R  # noqa: E402

VECTORS = os.path.join(HERE, 'map_lint_vectors.json')
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL', what)


# ------------------------------------------------------------------------------------------------ the cases (--write)
ITEMS = {
    351: dict(name='cave floor', group=1), 101: dict(name='earth', group=1), 500: dict(name='tin roof', group=1),
    902: dict(name='lava', group=1, flags=1),
    5632: dict(name='dirt wall n', order=1), 5633: dict(name='dirt wall e', order=1),
    3361: dict(name='stone wall v', flags=1, order=2), 3362: dict(name='stone wall h', flags=1, order=2),
    3363: dict(name='stone wall pole', flags=1, order=2), 3365: dict(name='stone wall corner', flags=1, order=2),
    200: dict(name='table'), 201: dict(name='statue', flags=1), 210: dict(name='pebble'),
    300: dict(name='wooden door', group=13, flags=1), 400: dict(name='magic forcefield', group=7),
    700: dict(name='gold coin', flags=1 << 7),
}
TABLES = {'borders': [[5632, 'n', [101]], [5633, 'e', [101]]],
          'walls': [[3361, 'stone', 'vertical'], [3362, 'stone', 'horizontal'], [3363, 'stone', 'pole'],
                    [3365, 'stone', 'corner']]}


def patch(ox, oy, z=7, w=5, h=5):
    return {(ox + dx, oy + dy, z): dict(items=[351]) for dx in range(w) for dy in range(h)}


def case_faults():
    """one region per tile code, as in audit_map_tiles_test.py"""
    tiles, reg = {}, {}
    for k, code in enumerate(A.CODES):
        reg[code] = (100 + 20 * k, 100)
        tiles.update(patch(*reg[code]))

    def at(code, dx=2, dy=2):
        return (reg[code][0] + dx, reg[code][1] + dy, 7)
    tiles[at('NO_GROUND')] = dict(items=[200])
    tiles[at('GROUND_NOT_FIRST')] = dict(items=[200, 351])
    tiles[at('DUP_ITEM')] = dict(items=[351, 5632, 5632])
    tiles[at('DUP_ITEM', 2, 1)] = dict(items=[101])
    tiles[at('UNKNOWN_ID')] = dict(items=[351, 9999])
    tiles[at('ORPHAN_BORDER')] = dict(items=[351, 5632])
    tiles[at('WALL_MISMATCH')] = dict(items=[351, 3362])
    tiles[at('BLOCKED_DOOR')] = dict(items=[351, 300])
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        tiles[at('BLOCKED_DOOR', 2 + dx, 2 + dy)] = dict(items=[351, 201])
    tiles[at('BLOCKED_ON_SPECIAL')] = dict(items=[351, 201, (400, {'tele': at('BLOCKED_ON_SPECIAL', 0, 0)})])
    tiles[at('BLOCKED_TELEPORT')] = dict(items=[351, (400, {'tele': (3000, 3000, 7)})])
    del tiles[at('ROOF_NO_SUPPORT')]
    tiles[(reg['ROOF_NO_SUPPORT'][0] + 2, reg['ROOF_NO_SUPPORT'][1] + 2, 6)] = dict(items=[500])
    tiles[at('TOO_MANY_ITEMS')] = dict(items=[351] + [210] * 12)
    return tiles


def case_clean():
    """nothing to find: a wall row, a bordered edge, an open door, a teleport to floor, a roofed tile, coins"""
    cx, cy = 100, 300
    tiles = patch(cx, cy, 7, 12, 8)
    tiles[(cx, cy, 7)] = dict(items=[351, 3362])
    tiles[(cx + 1, cy, 7)] = dict(items=[351, 3362])
    tiles[(cx + 2, cy, 7)] = dict(items=[351, 3362])
    tiles[(cx + 5, cy + 2, 7)] = dict(items=[101])
    tiles[(cx + 5, cy + 3, 7)] = dict(items=[351, 5632])
    tiles[(cx + 7, cy + 2, 7)] = dict(items=[351, 300])
    tiles[(cx + 9, cy + 2, 7)] = dict(items=[351, (400, {'tele': (cx + 10, cy + 2, 7)})])
    tiles[(cx + 1, cy + 5, 6)] = dict(items=[500])
    tiles[(cx + 3, cy + 5, 7)] = dict(items=[351] + [210] * 11)
    tiles[(cx + 4, cy + 5, 7)] = dict(items=[351, 700, 700])
    tiles[(cx + 6, cy + 5, 7)] = dict(items=[351, 200], inline=True)
    tiles[(cx + 8, cy + 5, 7)] = dict(items=[351, 3363])
    return tiles


def case_mixed():
    """findings side by side: orphan and fine border pieces on one tile and next to each other, a ring of walls with
    one wrong piece, a door on solid ground, two grounds, a roof over a lone item, a door twice, a teleport onto the
    door on lava"""
    ox, oy = 400, 400
    tiles = patch(ox, oy, 7, 10, 10)
    tiles[(ox + 1, oy + 1, 7)] = dict(items=[351, 5633, 5632])       # e has its earth east of it, n is an orphan
    tiles[(ox + 2, oy + 1, 7)] = dict(items=[101])
    tiles[(ox + 1, oy + 2, 7)] = dict(items=[351, 5633])              # cave floor east of it: an orphan
    tiles[(ox + 3, oy + 2, 7)] = dict(items=[351, 5633])              # an orphan too (earth is south-east only)
    tiles[(ox + 4, oy + 3, 7)] = dict(items=[101])
    tiles[(ox + 3, oy + 3, 7)] = dict(items=[351, 5633])              # earth east of it: fine
    # a 4 x 3 wall ring at (ox + 5..8, oy + 5..7): corners and sides, one of them wrong
    ring = {(5, 5): 3363, (6, 5): 3362, (7, 5): 3362, (8, 5): 3362, (5, 6): 3361, (8, 6): 3361,
            (5, 7): 3361, (6, 7): 3362, (7, 7): 3362, (8, 7): 3365}
    ring[(6, 5)] = 3361                                               # wrong: a vertical piece in the top row
    for (dx, dy), wid in ring.items():
        tiles[(ox + dx, oy + dy, 7)] = dict(items=[351, wid])
    tiles[(ox + 1, oy + 5, 7)] = dict(items=[902, 300])               # a door on solid lava: blocked on special
    tiles[(ox + 1, oy + 7, 7)] = dict(items=[351, 101, 210])          # a second ground
    tiles[(ox + 2, oy + 8, 6)] = dict(items=[500, 210])               # a roof over a lone pebble: built, so held up
    tiles[(ox + 2, oy + 8, 7)] = dict(items=[210])                    # the pebble has no ground
    tiles[(ox + 9, oy + 9, 7)] = dict(items=[351, 300, 300])          # a door twice
    tiles[(ox + 7, oy + 1, 7)] = dict(items=[351, (400, {'tele': (ox + 1, oy + 5, 7)})])   # onto the lava door
    return tiles


def case_houses():
    """the houses of audit_houses_test.py: one clean and one for each house code"""
    codes = {1: None, 2: 'MULTI_FLOOR', 3: 'NO_DOOR', 4: 'DOOR_UNREACHABLE', 5: 'ENTRY_BLOCKED', 6: 'HOUSE_FLAGS',
             7: 'SIZE', 8: 'ROOF_SHARE'}
    tiles, rows = {}, []
    for h in codes:
        ox, oy = 100 + 20 * h, 100
        side = 2 if h == 7 else 4
        for dx in range(side + 2):
            for dy in range(side + 2):
                tiles[(ox + dx, oy + dy, 7)] = dict(items=[351])
        for dx in range(1, side + 1):
            for dy in range(1, side + 1):
                x, y = ox + dx, oy + dy
                flags = 1 if h != 6 or (dx, dy) != (1, 1) else 0
                tiles[(x, y, 7)] = dict(items=[351], house=h, flags=flags if h == 6 else 0)
                if not (h == 8 and dy > 1):
                    tiles[(x, y, 6)] = dict(items=[500])
        door = (ox + 1, oy + 1, 7) if h == 7 else (ox + 2, oy + 1, 7)
        if h != 3:
            tiles[door] = dict(items=[351, 300], house=h, flags=tiles[door].get('flags', 0))
        if h == 4:
            tiles[(door[0], door[1] - 1, 7)] = dict(items=[351, 201])
        entry = (door[0], door[1] - 1, 7) if h not in (4, 5) else ((ox + 4, oy, 7) if h == 4 else (9999, 9999, 7))
        rows.append(dict(id=h, name='House %d' % h, entry=entry))
    ox, oy = 140, 100
    tiles[(ox + 1, oy + 1, 6)] = dict(items=[351], house=2)
    tiles[(ox + 1, oy + 1, 5)] = dict(items=[351], house=2)
    tiles[(ox + 1, oy + 1, 4)] = dict(items=[500])
    # a house tile on the map with no row in houses.xml, with a pvp flag
    tiles[(300, 300, 7)] = dict(items=[351, 300], house=9, flags=16)
    return tiles, rows


CASES = [('tile_faults', case_faults, None), ('clean', case_clean, None), ('mixed', case_mixed, None),
         ('houses', None, case_houses)]


def tiles_to_json(tiles):
    out = []
    for (x, y, z) in sorted(tiles, key=lambda k: (k[2], k[1], k[0])):
        t = tiles[(x, y, z)]
        row = {'at': [x, y, z], 'items': []}
        tele = []
        for k, it in enumerate(t['items']):
            if isinstance(it, int):
                row['items'].append(it)
            else:
                row['items'].append(it[0])
                if it[1].get('tele'):
                    tele.append([k] + list(it[1]['tele']))
        if t.get('house'):
            row['house'] = t['house']
        if t.get('flags'):
            row['flags'] = t['flags']
        if tele:
            row['tele'] = tele
        if t.get('inline'):
            row['inline'] = True
        out.append(row)
    return out


def tiles_from_json(rows):
    tiles = {}
    for r in rows:
        items = list(r['items'])
        for k, x, y, z in r.get('tele', []):
            items[k] = (items[k], {'tele': (x, y, z)})
        tiles[tuple(r['at'])] = dict(items=items, house=r.get('house', 0), flags=r.get('flags', 0),
                                     inline=r.get('inline', False))
    return tiles


# ------------------------------------------------------------------------------------------------ the Python side
def py_tables(tables):
    borders, grounds = {}, {}
    for k, (pid, name, over) in enumerate(tables['borders']):
        fam = 'fam%d' % k
        grounds[fam] = set(over)
        borders.setdefault(pid, []).append(('set%d' % k, name, {fam}))
    walls = {pid: (brush, kind) for pid, brush, kind in tables['walls']}
    return dict(borders=borders, grounds=grounds, walls=walls)


def run_case(tmp, items, tables, case):
    tiles = tiles_from_json(case['tiles'])
    mp = os.path.join(tmp, case['name'] + '.otbm')
    S.write_map(mp, tiles, case['name'] + '-house.xml')
    w, found = A.load_world(mp, os.path.join(tmp, 'items.otb'), os.path.join(tmp, 'items.xml'), log=lambda *_: None,
                            tables=py_tables(tables))
    f = A.audit(w, teles_found=found)
    lines = sorted('%s %d,%d,%d %s' % (c, x, y, z, t) for c in A.CODES for x, y, z, t in f.rows(c))
    hl = []
    if case.get('houses') is not None:
        houses = {r['id']: dict(name=r['name'], entry=tuple(r['entry']), size=0) for r in case['houses']}
        hf, _meta = H.audit(w, houses)
        hl = sorted('%s house=%d' % (code, h) for h, rows in hf.items() for code, _d in rows)
    return w, lines, hl


def facts_of(w, ids):
    out = {}
    for i in ids:
        out[str(i)] = {'known': bool(w.known_lut[i]), 'ground': bool(w.ground_lut[i]), 'solid': bool(w.solid_lut[i]),
                       'door': i in w.doors, 'teleport': i in w.teles, 'roof': bool(w.roof_lut[i]),
                       'dup': bool(w.dup_lut[i])}
    return out


def build():
    data = {'about': 'Shared vectors of the map error rules (O837): written by map_lint_vectors_test.py --write from '
                     'server/tools/audit_map_tiles.py and audit_houses.py; read by maplint_core_test.cpp and '
                     'json_tile_core_test.cpp. Do not edit by hand.',
            'items': {str(k): v for k, v in sorted(ITEMS.items())}, 'tables': TABLES,
            'border_patterns': {}, 'wall_patterns': {}, 'cases': []}
    for m in range(256):
        data['border_patterns'][str(m)] = ','.join(R.border_pieces(*[bool((m >> k) & 1) for k in range(8)]))
    for m in range(16):
        data['wall_patterns'][str(m)] = R.wall_piece(*[bool((m >> k) & 1) for k in range(4)])
    for name, tf, hf in CASES:
        if hf:
            tiles, rows = hf()
            case = {'name': name, 'tiles': tiles_to_json(tiles),
                    'houses': [{'id': r['id'], 'name': r['name'], 'entry': list(r['entry'])} for r in rows]}
        else:
            case = {'name': name, 'tiles': tiles_to_json(tf())}
        data['cases'].append(case)
    return data


def dump(data):
    """one line per tile, so a diff of the file reads well"""
    lines = ['{']
    keys = list(data)
    for k, key in enumerate(keys):
        end = ',' if k < len(keys) - 1 else ''
        if key != 'cases':
            lines.append('  %s: %s%s' % (json.dumps(key), json.dumps(data[key], ensure_ascii=False), end))
            continue
        lines.append('  "cases": [')
        for c, case in enumerate(data['cases']):
            lines.append('    {')
            ck = list(case)
            for j, f in enumerate(ck):
                e2 = ',' if j < len(ck) - 1 else ''
                if f == 'tiles':
                    lines.append('      "tiles": [')
                    for t, row in enumerate(case['tiles']):
                        lines.append('        %s%s' % (json.dumps(row), ',' if t < len(case['tiles']) - 1 else ''))
                    lines.append('      ]' + e2)
                else:
                    lines.append('      %s: %s%s' % (json.dumps(f), json.dumps(case[f]), e2))
            lines.append('    }' + (',' if c < len(data['cases']) - 1 else ''))
        lines.append('  ]' + end)
    lines.append('}')
    return '\n'.join(lines) + '\n'


def main(argv):
    write = '--write' in argv
    data = build() if write else json.load(open(VECTORS, encoding='utf-8'))
    items = {int(k): v for k, v in data['items'].items()}
    tmp = tempfile.mkdtemp(prefix='map_lint_vectors_')
    try:
        S.write_items(tmp, items)
        for m, want in data['border_patterns'].items():
            got = ','.join(R.border_pieces(*[bool((int(m) >> k) & 1) for k in range(8)]))
            check(got == want, 'border pattern %s: %s, the file says %s' % (m, got, want))
        for m, want in data['wall_patterns'].items():
            got = R.wall_piece(*[bool((int(m) >> k) & 1) for k in range(4)])
            check(got == want, 'wall pattern %s: %s, the file says %s' % (m, got, want))
        check(len(data['border_patterns']) == 256 and len(data['wall_patterns']) == 16, 'all 256 + 16 patterns')
        all_ids = set(items) | {9999}
        total = 0
        for case in data['cases']:
            w, lines, hl = run_case(tmp, items, data['tables'], case)
            facts = facts_of(w, sorted(all_ids))
            if write:
                case['expect'] = lines
                if case.get('houses') is not None:
                    case['expect_houses'] = hl
                data['facts'] = facts
            else:
                check(lines == case['expect'], '%s: the tile audit found %s, the file says %s' % (case['name'], lines, case['expect']))
                check(hl == case.get('expect_houses', []), '%s: the house audit found %s, the file says %s'
                      % (case['name'], hl, case.get('expect_houses')))
                check(facts == data['facts'], '%s: the item facts of the audit differ from the file' % case['name'])
            total += len(lines) + len(hl)
        # every code of both audits is covered by some case
        codes = {l.split()[0] for c in data['cases'] for l in c.get('expect', []) + c.get('expect_houses', [])}
        check(set(A.CODES) | set(H.CODES) <= codes, 'every code is in a case: missing %s' % sorted(set(A.CODES) | set(H.CODES) - codes))
        clean = [c for c in data['cases'] if c['name'] == 'clean']
        check(clean and not clean[0]['expect'], 'the clean case finds nothing')
    finally:
        shutil.rmtree(tmp)
    if write and not fails:
        open(VECTORS, 'w', encoding='utf-8').write(dump(data))
        print('wrote %s (%d findings)' % (VECTORS, total))
    print('map_lint_vectors_test: %s' % ('ok' if not fails else '%d FAILED' % fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
