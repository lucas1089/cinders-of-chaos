#!/usr/bin/env python3
"""Dead references in the map editor palette and brushes of our own grounds (O514).

    python3 -I tools/ci/check_editor_palette.py [--dat Tibia.dat]

Reads the committed mapeditor/data/1098/cinders/cinders_brushes.json and cinders_tilesets.json (written by
server/tools/gen_editor_brushes.py), the item table server/data/items/art_items.csv and the library nature table
client/tools/sprites/art_import/library_nature.csv (O880), and fails when:
  - an id of a border set, a ground or a palette is not a server id of that table (a dead reference), or has the
    wrong kind (a border slot that is not a border piece, a ground brush on a non-ground)
  - a ground family of the table (kind ground) has no brush, no border set, or a border set that lacks one of its
    12 pieces
  - a ground, water, shore, lake, dock, tree or stump of the table is in no palette
  - a ground names a border set that is not defined, or a palette lists an id twice
  - a nature family has no brush or one without every ground of it, an edge set of the nature table is not a border
    set of its 12 pieces, or a nature piece is in no palette
  - with --dat (a client pair's Tibia.dat, O879): an id whose client item draws nothing in that pair (every sprite id 0,
    as pair 51 left the 502 art_items pieces until pair 102 put them back). Blank ids are pending, not a failure, while
    server/tools/client_pair.py PAIR_ASSETS < PAIR_ART_RESTORE (the live pair before 102).
  - with --dat, a library nature id (O880) that is not a client thing of that pair or draws nothing: pending, not a
    failure, while PAIR_ASSETS < PAIR_LIBRARY_NATURE (the live pair before 103, which holds no nature piece yet).
The sky island kit table client/tools/sprites/art_import/sky_kit.csv (O885) is read like the nature table: its families,
its three edge sets (12 pieces each; the 7 extra pieces of a set are in a palette only) and every piece in a palette.
Its cliff pieces (family kit_cliff) are of kind cliff: they may fill the slots of the border set cinders_kit_cliff
only (the kit marble's inner edge over the void), a slot may be {"variants": [[id, chance], ...]} of one kind.
The pack tiles table client/tools/sprites/art_import/pack_tiles.csv (O910, pair 110) is read like the crypt kit: every
piece in a palette, every ground family one brush with its three grounds and a border set of its 12 edge pieces; with --dat
its ids are pending while PAIR_ASSETS < PAIR_PACK_TILES.
The decor table client/tools/sprites/art_import/pack_decor3.csv (O912, pair 112) has no ground: every piece must be
in a palette (kind decor3, never a border slot or a ground); with --dat its ids are pending while PAIR_ASSETS <
PAIR_PACK_DECOR3. The decor table pack_decor4.csv (O915, pair 114) the same: every piece in a palette (kind decor4),
pending while PAIR_ASSETS < PAIR_PACK_DECOR4. The library waterfalls table library_waterfalls.csv (O942, pair 116) the same:
every piece in a palette (kind waterfall, the raw palette "Cinders waterfalls"), pending while PAIR_ASSETS < PAIR_WATERFALLS.
The sky tables (O857, O863, O906): the ruined heaven client/tools/sprites/art_import/ruined_heaven.csv, the sky rows
(role sky) of library_realms.csv and the void lips void_lip.csv: every piece in a palette (kind sky_ground, border or
sky_decor), every ground family one brush with exactly its grounds (the open sky void too), every ruined heaven floor a
border set of its 12 lip pieces, every void lip set a border set of its 12 pieces; with --dat their ids are pending
while PAIR_ASSETS < PAIR_RUINED_HEAVEN, PAIR_LIBRARY_REALMS, PAIR_VOID_LIP.
The abyss and the astral heaven (O1121): the ab_* and as_* rows of server/data/items/forge_objects.csv, every piece in a palette
(kind realm, realm_ground or border); a border set takes the border pieces of one key only; with --dat their ids are pending
while PAIR_ASSETS < PAIR_FORGE_OBJECTS. The land of rot and the blighted crypt (O1170): the same for the rl_* and tc_* rows
(PAIR_ROT), and for the fr_* rows of the community art (O1357, PAIR_FREE_ART).
With --dat every id the files name must be a client thing of that pair that draws a picture (a sprite that is not 0):
an id of a later pair, or a blank one, is a dead reference in the editor (run it on the pair the editor ships).
Exit 0 and one line when all is well."""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'client', 'tools', 'sprites'))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
CINDERS = os.path.join(ROOT, 'mapeditor', 'data', '1098', 'cinders')
ART_ITEMS = os.path.join(ROOT, 'server', 'data', 'items', 'art_items.csv')
NATURE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_nature.csv')
NATURE_KIND = {'ground': 'ground', 'void': 'ground', 'border': 'border', 'solid': 'decor', 'flat': 'decor'}
SKYKIT = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'sky_kit.csv')
EDGE_SLOTS = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
CLIFF_SET = 'cinders_kit_cliff'   # the kit cliff pieces (kind cliff) may fill the slots of this set only (O885)
CRYPT_KIT = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'crypt_kit.csv')
CRYPT_KIND = {'ground': 'crypt_ground', 'border': 'border'}   # the crypt kit rows (O886) as kinds of this check
PACK_TILES = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_tiles.csv')
TWO_REALMS = os.path.join(ROOT, 'server', 'data', 'items', 'forge_objects.csv')   # O1121, O1170
REALM_KEYS = ('ab_', 'as_', 'rl_', 'tc_', 'fr_')
PACK_KIND = {'ground': 'pack_ground', 'border': 'border', 'solid': 'pack_decor', 'flat': 'pack_decor'}   # O910
PACK_DECOR3 = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_decor3.csv')   # O912
PACK_DECOR4 = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_decor4.csv')   # O915
WATERFALLS = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_waterfalls.csv')   # O942
HEAVEN = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'ruined_heaven.csv')   # O857
VOID_LIP = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'void_lip.csv')   # O906
REALMS = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_realms.csv')   # O863, role sky
SKY_KIND = {'ground': 'sky_ground', 'void': 'sky_ground', 'border': 'border', 'face': 'border', 'decor': 'sky_decor',
            'wall': 'sky_decor', 'solid': 'sky_decor', 'flat': 'sky_decor'}
PIECES = ('n', 'e', 's', 'w', 'nw', 'ne', 'sw', 'se', 'in_nw', 'in_ne', 'in_sw', 'in_se')
IN_PALETTE = ('ground', 'water', 'shore', 'lake', 'dock', 'tree', 'stump', 'border')


def load_json(path, problems):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        problems.append('%s: %s' % (os.path.relpath(path, ROOT), e))
        return None


def read_pack_tiles(path=PACK_TILES):
    """the item rows of the pack tiles table (its out section after the blank line left out)"""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f.read().split('\n\n', 1)[0].splitlines()))


def read_decor3(path=PACK_DECOR3):
    """the item rows of the pair 112 decor table (its out section after the blank line left out)"""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f.read().split('\n\n', 1)[0].splitlines()))


def read_two_realms(path=TWO_REALMS):
    """{id: row} of the realms drawn by code (O1121, O1170), the REALM_KEYS rows of the Forge's object table"""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8', newline='') as f:
        return {int(r['server_id']): dict(r, kind={'border': 'border', 'ground': 'realm_ground', 'void': 'realm_ground'}.get(r['kind'], 'realm'))
                for r in csv.DictReader(f) if r['key'][:3] in REALM_KEYS}


def read_sky(heaven=HEAVEN, void_lip=VOID_LIP, realms=REALMS):
    """{server id: row} of the sky tables (O857 ruined heaven, O906 void lips, O863 heaven rows of role sky), each row
    with kind (SKY_KIND), family (the void lip set for a lip), group (ground, lip, voidlip or other), piece (an editor slot
    for a lip) and key"""
    out = {}
    for path, table in ((heaven, 'heaven'), (void_lip, 'voidlip'), (realms, 'realms')):
        if not path or not os.path.exists(path):
            continue
        with open(path, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                if table == 'heaven':
                    group = {'ground': 'ground', 'border': 'lip'}.get(r['group'], 'other')
                    row = dict(r, kind=SKY_KIND[r['group'] if r['group'] != 'ground' else r['kind']], group=group,
                               piece=r['piece'][len('lip_'):] if group == 'lip' else r['piece'])
                elif table == 'voidlip':
                    row = dict(r, kind='border', family=r['set'], group='voidlip')
                elif r['role'] == 'sky':
                    row = dict(r, kind=SKY_KIND[r['kind']], group='ground' if r['kind'] == 'ground' else 'other')
                else:
                    continue
                out[int(r['server_id'])] = dict(row, key='sky_' + r['key'])
    return out


def check(cinders=CINDERS, art_items=ART_ITEMS, nature=NATURE, dat=None, skykit=SKYKIT, crypt_kit=CRYPT_KIT,
          pack_tiles=PACK_TILES, pack_decor3=PACK_DECOR3, pack_decor4=PACK_DECOR4, waterfalls=WATERFALLS, heaven=HEAVEN,
          void_lip=VOID_LIP, realms=REALMS, two_realms=TWO_REALMS):
    problems = []
    items = {}
    with open(art_items, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            items[int(r['server_id'])] = r
    nat = {}
    if nature and os.path.exists(nature):
        with open(nature, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                nat[int(r['server_id'])] = r
                items[int(r['server_id'])] = dict(r, kind=NATURE_KIND[r['kind']], key='nature_' + r['key'])
    if skykit and os.path.exists(skykit):
        with open(skykit, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                nat[int(r['server_id'])] = r
                k = 'cliff' if r['family'] == 'kit_cliff' else NATURE_KIND[r['kind']]
                items[int(r['server_id'])] = dict(r, kind=k, key='skykit_' + r['key'])
    crypt = {}
    if crypt_kit and os.path.exists(crypt_kit):
        with open(crypt_kit, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                crypt[int(r['server_id'])] = r
                items[int(r['server_id'])] = dict(r, kind=CRYPT_KIND.get(r['group'], 'crypt_' + r['group']))
    packs = {}
    for r in read_pack_tiles(pack_tiles):
        packs[int(r['server_id'])] = r
        items[int(r['server_id'])] = dict(r, kind=PACK_KIND[r['kind']])
    decor3 = {}
    for r in read_decor3(pack_decor3):
        decor3[int(r['server_id'])] = r
        items[int(r['server_id'])] = dict(r, kind='decor3')
    for r in read_decor3(pack_decor4):
        decor3[int(r['server_id'])] = r
        items[int(r['server_id'])] = dict(r, kind='decor4')
    for r in read_decor3(waterfalls):
        decor3[int(r['server_id'])] = r
        items[int(r['server_id'])] = dict(r, kind='waterfall')
    sky = read_sky(heaven, void_lip, realms)
    items.update(sky)
    two = read_two_realms(two_realms)
    items.update(two)
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems

    def kind(i):
        r = items.get(i)
        return r['kind'] if r else None

    nat_borders = {}
    for i, r in nat.items():
        if r['kind'] == 'border':
            bset, slot = r['piece'].rsplit('_', 1)
            if slot not in EDGE_SLOTS:
                continue
            nat_borders.setdefault('cinders_%s_%s' % (r['family'], bset), set()).add(i)

    borders = brushes.get('borders', {})
    grounds = brushes.get('grounds', {})
    for key, arr in borders.items():
        if len(arr) != 13 or arr[0] != 0:
            problems.append('border set %s: want 13 slots with slot 0 = 0' % key)
            continue
        for slot, i in enumerate(arr[1:], 1):
            if isinstance(i, dict):
                vs = [v[0] for v in i.get('variants', [])]
                if not vs:
                    problems.append('border set %s slot %d: empty variants' % (key, slot))
                    continue
                i = vs[0]
                rest = [v for v in vs[1:] if kind(v) != kind(i)]
                if rest:
                    problems.append('border set %s slot %d: variants of different kinds' % (key, slot))
            if kind(i) == 'cliff' and key == CLIFF_SET:
                continue
            if kind(i) is None:
                problems.append('border set %s slot %d: id %s is not in art_items.csv' % (key, slot, i))
            elif kind(i) != 'border':
                problems.append('border set %s slot %d: id %s is a %s, not a border piece' % (key, slot, i, kind(i)))
    ground_ids = set()
    for name, g in grounds.items():
        ids = [int(x[0]) for x in g.get('items', [])] + [int(g.get('lookid', 0))]
        for i in ids:
            ground_ids.add(i)
            if kind(i) not in ('ground', 'crypt_ground', 'pack_ground', 'sky_ground', 'realm_ground'):
                problems.append('ground %s: id %s is %s' % (name, i, kind(i) or 'not in art_items.csv'))
        for b in g.get('borders', []):
            if b.get('border') not in borders:
                problems.append('ground %s: border set %s is not defined' % (name, b.get('border')))
    for key, want in sorted(nat_borders.items()):
        have = {x for x in borders.get(key, [0])[1:] if not isinstance(x, dict)}
        if have != want:
            problems.append('nature edge set %s: the border set has %d of its 12 pieces' % (key, len(have & want)))
    fams = {}
    for i, r in nat.items():
        if r['kind'] in ('ground', 'void'):
            fams.setdefault(r['family'], set()).add(i)
    for fam, ids in sorted(fams.items()):
        owners = [g for g in grounds.values() if int(g.get('lookid', 0)) in ids]
        if len(owners) != 1 or {int(x[0]) for x in owners[0].get('items', [])} != ids:
            problems.append('nature family %s: want one brush with its %d grounds' % (fam, len(ids)))
    for i, r in sorted(items.items()):
        if r['kind'] != 'ground' or i in nat:
            continue
        short = r['key'][len('ground_'):]
        if i not in ground_ids:
            problems.append('ground family %s (id %d) has no ground brush' % (short, i))
        owners = [n for n, g in grounds.items() if g.get('lookid') == i]
        sets = {b['border'] for n in owners for b in grounds[n].get('borders', [])}
        if not sets:
            problems.append('ground family %s has no border set' % short)
        want = {p: items[j]['server_id'] for j, p in
                ((j, items[j]['key'][len('border_%s_' % short):]) for j in items
                 if items[j]['kind'] == 'border' and items[j]['key'].startswith('border_%s_' % short))}
        if sorted(want) != sorted(PIECES):
            problems.append('ground family %s: the table has pieces %s, want %s' % (short, sorted(want), sorted(PIECES)))
        for s in sets:
            have = {int(x) for x in borders.get(s, [])[1:]}
            lacking = [p for p in want if int(want[p]) not in have]
            if lacking:
                problems.append('border set %s lacks the pieces %s of %s' % (s, lacking, short))
    seen = {}
    for cat, palettes in tilesets.items():
        for name, ids in palettes.items():
            if len(ids) != len(set(ids)):
                problems.append('palette %s lists an id twice' % name)
            for i in ids:
                seen.setdefault(i, []).append(name)
                if i not in items:
                    problems.append('palette %s: id %s is not in art_items.csv' % (name, i))
    for i, r in sorted(items.items()):
        if (r['kind'] in IN_PALETTE or i in nat) and i not in seen:
            problems.append('%s %s (id %d) is in no palette' % (r['kind'], r['key'], i))
    # the crypt kit (O886): every piece in a palette, every family a brush with its three grounds and its 12 lip pieces
    for i, r in sorted(crypt.items()):
        if i not in seen:
            problems.append('crypt kit %s (id %d) is in no palette' % (r['key'], i))
    for fam in sorted({r['family'] for r in crypt.values() if r['group'] == 'ground'}):
        gids = {i for i, r in crypt.items() if r['group'] == 'ground' and r['family'] == fam}
        lips = {i for i, r in crypt.items() if r['group'] == 'border' and r['family'] == fam}
        owners = [g for g in grounds.values() if {int(x[0]) for x in g.get('items', [])} == gids]
        if len(owners) != 1:
            problems.append('crypt family %s: want one ground brush with its %d grounds' % (fam, len(gids)))
            continue
        sets = [b['border'] for b in owners[0].get('borders', [])]
        if not sets or {int(x) for x in borders.get(sets[0], [])[1:]} != lips:
            problems.append('crypt family %s: its border set is not its 12 lip pieces' % fam)
    # the pack tiles (O910): the same rules as the crypt kit
    for i, r in sorted(packs.items()):
        if i not in seen:
            problems.append('pack tile %s (id %d) is in no palette' % (r['key'], i))
    for fam in sorted({r['family'] for r in packs.values() if r['kind'] == 'ground'}):
        gids = {i for i, r in packs.items() if r['kind'] == 'ground' and r['family'] == fam}
        edges = {i for i, r in packs.items() if r['kind'] == 'border' and r['family'] == fam}
        owners = [g for g in grounds.values() if {int(x[0]) for x in g.get('items', [])} == gids]
        if len(owners) != 1:
            problems.append('pack tile family %s: want one ground brush with its %d grounds' % (fam, len(gids)))
            continue
        sets = [b['border'] for b in owners[0].get('borders', [])]
        if not sets or {int(x) for x in borders.get(sets[0], [])[1:]} != edges or len(edges) != 12:
            problems.append('pack tile family %s: its border set is not its 12 edge pieces' % fam)
    # the decor of pair 112 (O912), pair 114 (O915) and the waterfalls of pair 116 (O942): every piece in a palette
    for i, r in sorted(decor3.items()):
        if i not in seen:
            problems.append('pack decor %s (id %d) is in no palette' % (r['key'], i))
    # the sky tables (O857, O863, O906): every piece in a palette, a brush a family with exactly its grounds, the lips
    for i, r in sorted(sky.items()):
        if i not in seen:
            problems.append('sky %s (id %d) is in no palette' % (r['key'], i))
    sets = {k: {int(x) for x in v[1:] if not isinstance(x, dict)} for k, v in borders.items()}
    for fam in sorted({r['family'] for r in sky.values() if r['group'] == 'ground'}):
        gids = {i for i, r in sky.items() if r['group'] == 'ground' and r['family'] == fam}
        owners = [g for g in grounds.values() if {int(x[0]) for x in g.get('items', [])} == gids]
        if len(owners) != 1:
            problems.append('sky family %s: want one ground brush with its %d grounds' % (fam, len(gids)))
            continue
        lips = {i for i, r in sky.items() if r['group'] == 'lip' and r['family'] == fam}
        if lips and not any(sets.get(b['border']) == lips for b in owners[0].get('borders', [])):
            problems.append('sky family %s: no border set of the brush is its 12 lip pieces' % fam)
    for fam in sorted({r['family'] for r in sky.values() if r['group'] == 'voidlip'}):
        want = {i for i, r in sky.items() if r['group'] == 'voidlip' and r['family'] == fam}
        if len(want) != 12 or want not in sets.values():
            problems.append('void lip set %s: no border set is its 12 pieces' % fam)
    # the abyss and the astral heaven (O1121): every piece in a palette, every edge set of one key in its slots
    for i, r in sorted(two.items()):
        if i not in seen:
            problems.append('realm %s (id %d) is in no palette' % (r['key'], i))
    for key in sorted({r['key'].rsplit('_', 1)[0] for r in two.values() if r['kind'] == 'border' and not r['key'].endswith('_end')
                       and '_rim_' not in r['key']}):
        want = [next((i for i, r in two.items() if r['key'] == key + '_' + s), None) for s in EDGE_SLOTS]
        if want not in [v[1:] for v in borders.values()]:
            problems.append('realm edge set %s: no border set is its 12 pieces in order' % key)
    if dat:
        problems += dat_problems(dat, items, borders, grounds, tilesets)
    return problems


def dat_problems(dat, items, borders, grounds, tilesets):
    """every id of the files is a client thing of the pair that draws a picture"""
    sys.path.insert(0, os.path.join(ROOT, 'client', 'tools', 'sprites'))
    from check_pair import parse_dat
    _sig, _counts, things, _end = parse_dat(open(dat, 'rb').read())
    draws = {}
    for t in things['item']:
        draws[t.id] = any(any(g.sprites) for g in t.groups)
    ids = set()
    for arr in borders.values():
        for x in arr[1:]:
            ids.update([int(v[0]) for v in x['variants']] if isinstance(x, dict) else [int(x)])
    for g in grounds.values():
        ids.update(int(x[0]) for x in g.get('items', []))
        ids.add(int(g.get('lookid', 0)))
    for palettes in tilesets.values():
        for lst in palettes.values():
            ids.update(int(x) for x in lst)
    out = []
    for i in sorted(ids):
        r = items.get(i)
        if not r:
            continue
        cid = int(r['client_id'])
        if cid not in draws:
            out.append('id %d (client %d, %s): not in %s' % (i, cid, r['key'], os.path.basename(dat)))
        elif not draws[cid]:
            out.append('id %d (client %d, %s): draws nothing in that pair' % (i, cid, r['key']))
    return out


def editor_ids(brushes, tilesets):
    """every server id the brush and palette files name"""
    out = set()
    for arr in brushes.get('borders', {}).values():
        for i in arr[1:]:
            if isinstance(i, dict):   # a slot of variants (O885)
                out.update(int(v[0]) for v in i.get('variants', []))
            elif i:
                out.add(int(i))
    for g in brushes.get('grounds', {}).values():
        out.update(int(x[0]) for x in g.get('items', []))
        if g.get('lookid'):
            out.add(int(g['lookid']))
    for palettes in tilesets.values():
        for ids in palettes.values():
            out.update(int(i) for i in ids)
    return out


def blank_ids(dat, ids, items):
    """the server ids of `ids` whose client item (art_items.csv client_id) draws nothing in the pair's Tibia.dat"""
    import check_pair as cp
    _, _, things, _ = cp.parse_dat(open(dat, 'rb').read())
    lst = things['item']
    out = []
    for i in sorted(ids):
        r = items.get(i)
        if not r:
            continue
        k = int(r['client_id']) - cp.FIRST['item']
        if not 0 <= k < len(lst) or not any(s for g in lst[k].groups for s in g.sprites):
            out.append(i)
    return out


def check_dat(dat, cinders=CINDERS, art_items=ART_ITEMS, pending_ok=None):
    """(problems, pending): the ids of the brush and palette files that draw nothing in the pair; they are pending,
    not problems, while pending_ok (default: client_pair.PAIR_ASSETS < client_pair.PAIR_ART_RESTORE)"""
    problems = []
    items = {}
    with open(art_items, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            items[int(r['server_id'])] = r
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems, []
    ids = [i for i in editor_ids(brushes, tilesets) if i in items]
    blank = blank_ids(dat, ids, items)
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < client_pair.PAIR_ART_RESTORE
    if blank and pending_ok:
        return [], blank
    return ['%s %s (id %d, client id %s) draws nothing in %s' % (items[i]['kind'], items[i]['key'], i, items[i]['client_id'],
                                                                  os.path.basename(dat)) for i in blank], []


def kit_dat(dat, table, kind_of, prefix, cinders=CINDERS):
    """dat_problems for the ids of one appended kit table of the brush and palette files only (O880 nature, O885 sky
    kit, O886 crypt kit)"""
    if not table or not os.path.exists(table):
        return []
    items = {}
    with open(table, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            items[int(r['server_id'])] = dict(r, kind=kind_of(r), key=prefix + r['key'])
    problems = []
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems
    return dat_problems(dat, items, brushes.get('borders', {}), brushes.get('grounds', {}), tilesets)


def nature_dat(dat, cinders=CINDERS, nature=NATURE):
    """dat_problems for the library nature ids of the brush and palette files only (O880)"""
    return kit_dat(dat, nature, lambda r: NATURE_KIND[r['kind']], 'nature_', cinders)


def skykit_dat(dat, cinders=CINDERS, skykit=SKYKIT):
    """the same for the sky island kit ids (O885)"""
    return kit_dat(dat, skykit, lambda r: 'cliff' if r['family'] == 'kit_cliff' else NATURE_KIND[r['kind']], 'skykit_', cinders)


def crypt_dat(dat, cinders=CINDERS, crypt_kit=CRYPT_KIT):
    """the same for the crypt kit ids (O886)"""
    return kit_dat(dat, crypt_kit, lambda r: CRYPT_KIND.get(r['group'], 'crypt_' + r['group']), 'crypt_', cinders)


def pack_tiles_dat(dat, cinders=CINDERS, pack_tiles=PACK_TILES):
    """the same for the pack tile ids (O910)"""
    rows = read_pack_tiles(pack_tiles)
    if not rows:
        return []
    items = {int(r['server_id']): dict(r, kind=PACK_KIND[r['kind']]) for r in rows}
    problems = []
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems
    return dat_problems(dat, items, brushes.get('borders', {}), brushes.get('grounds', {}), tilesets)


def decor3_dat(dat, cinders=CINDERS, pack_decor3=PACK_DECOR3):
    """the same for the pair 112 decor ids (O912)"""
    rows = read_decor3(pack_decor3)
    if not rows:
        return []
    items = {int(r['server_id']): dict(r, kind='decor3') for r in rows}
    problems = []
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems
    return dat_problems(dat, items, brushes.get('borders', {}), brushes.get('grounds', {}), tilesets)


def sky_dat(dat, cinders=CINDERS, tables=None):
    """the same for the ids of one sky table (O857 heaven, O906 voidlip or O863 realms; tables: the read_sky arguments)"""
    items = read_sky(**(tables or {}))
    if not items:
        return []
    problems = []
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems:
        return problems
    return dat_problems(dat, items, brushes.get('borders', {}), brushes.get('grounds', {}), tilesets)


def realms_dat(dat, pair, cinders=CINDERS, two_realms=TWO_REALMS):
    """the same for the ids of the realms drawn by code (O1121, O1170) that joined at `pair`"""
    items = {i: r for i, r in read_two_realms(two_realms).items() if int(r['pair']) == pair}
    problems = []
    brushes = load_json(os.path.join(cinders, 'cinders_brushes.json'), problems)
    tilesets = load_json(os.path.join(cinders, 'cinders_tilesets.json'), problems)
    if problems or not items:
        return problems
    return dat_problems(dat, items, brushes.get('borders', {}), brushes.get('grounds', {}), tilesets)


def decor4_dat(dat, cinders=CINDERS, pack_decor4=PACK_DECOR4):
    """the same for the pair 114 decor ids (O915)"""
    return decor3_dat(dat, cinders, pack_decor4)


def waterfalls_dat(dat, cinders=CINDERS, waterfalls=WATERFALLS):
    """the same for the pair 116 library waterfall ids (O942)"""
    return decor3_dat(dat, cinders, waterfalls)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    dat = None
    if argv[:1] == ['--dat'] and len(argv) == 2:
        dat = argv[1]
    elif argv:
        print(__doc__)
        return 2
    problems = check()
    pending = []
    nat_pending = []
    if dat and not problems:
        problems, pending = check_dat(dat)
        import client_pair
        for fn, gate in ((nature_dat, client_pair.PAIR_LIBRARY_NATURE), (skykit_dat, client_pair.PAIR_SKY_KIT),
                         (crypt_dat, client_pair.PAIR_CRYPT_KIT), (pack_tiles_dat, client_pair.PAIR_PACK_TILES),
                         (decor3_dat, client_pair.PAIR_PACK_DECOR3), (decor4_dat, client_pair.PAIR_PACK_DECOR4),
                         (waterfalls_dat, client_pair.PAIR_WATERFALLS), (lambda d: realms_dat(d, client_pair.PAIR_FORGE_OBJECTS), client_pair.PAIR_FORGE_OBJECTS),
                         (lambda d: realms_dat(d, client_pair.PAIR_ROT), client_pair.PAIR_ROT),
                         (lambda d: realms_dat(d, client_pair.PAIR_FREE_ART), client_pair.PAIR_FREE_ART),
                         (lambda d: sky_dat(d, tables={'void_lip': None, 'realms': None}), client_pair.PAIR_RUINED_HEAVEN),
                         (lambda d: sky_dat(d, tables={'heaven': None, 'void_lip': None}), client_pair.PAIR_LIBRARY_REALMS),
                         (lambda d: sky_dat(d, tables={'heaven': None, 'realms': None}), client_pair.PAIR_VOID_LIP)):
            found = fn(dat)
            if client_pair.PAIR_ASSETS < gate:
                nat_pending += found
            else:
                problems += found
    if pending:
        print('PENDING: %d ids of the brush and palette files draw nothing in %s (client_pair.PAIR_ASSETS < '
              'PAIR_ART_RESTORE: the live pair before pair 102)' % (len(pending), os.path.basename(dat)))
    if nat_pending:
        print('PENDING: %d library nature, sky kit, crypt kit, pack tile or pack decor ids are not drawn in %s (client_pair.PAIR_ASSETS '
              'under the pair of their kit: 97, 98, 103, 104, 105, 107, 110, 112, 114, 116, 123, 125, 128)' % (len(nat_pending), os.path.basename(dat)))
    if problems:
        for p in problems:
            print('FAIL', p)
        print('%d problem(s) in the map editor palette' % len(problems))
        return 1
    print('map editor palette ok: every id is a pack, library nature, sky kit, crypt kit, pack tile or pack decor item, every ground family has a brush and its 12 pieces'
          + (', every id draws in the pair' if dat and not pending and not nat_pending else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
