#!/usr/bin/env python3
"""Brushes of our own grounds for our map editor, so it borders them by itself (O514).

    python3 -I server/tools/gen_editor_brushes.py [--out DIR] [--check]

Writes three files into mapeditor/data/1098/cinders/ (or DIR):

  cinders_brushes.json     the "borders" and "grounds" objects in the schema of the upstream editor's brushes.json
  cinders_tilesets.json    the palettes, in the schema of its tilesets.json
  cinders_waterfalls.json  the waterfall sets of areagen_config.lua `waterfalls` (O943, schema "cinders-waterfalls/1"):
                           the pieces of each set by heading, its pool and the heights, read by the editor's Waterfall
                           tool (mapeditor patches 0270-0271, editor/core/cinderswaterfall.h); merge_brushes.py copies
                           it to data/1098/cinders/ as it is

mapeditor/tools/merge_brushes.py merges them into the editor's own data/1098 files (the build workflow and the
Windows package run it). --check fails when the committed files differ from what this script writes (CI).

The data comes from our tables, never from a hand list:
  server/data/items/art_items.csv   the 12 pack grounds (kind ground), their 12 border pieces each (kind border, extra
                                    piece=...), the water, shores, lake objects, dock props, trees and stumps
  server/data/scripts/chaos/areaplan_build.lua   `local PACK = {...}`: the z order of six grounds in the area
                                    planner; the editor uses the same numbers, so a hand-bordered map and a planned
                                    area agree on which ground draws over which
  client/tools/sprites/art_import/library_nature.csv   the swamp, water and lava grounds of client pair 103 chosen
                                    from the owner's sprite library (O880): one brush a nat_* family with every ground
                                    of it, its 12 piece edge set (the moss's roots on the bog first), the decoration
                                    and the edge pieces in palettes "Cinders nature ..."
  server/data/scripts/chaos/areagen_config.lua   `nature`: z order and ground weights of the nat_* families (the
                                    area generator's numbers, so the editor and a generated area agree again)
  client/tools/sprites/art_import/sky_kit.csv   the sky island kit of client pair 104 (O885): a brush a kit_* family
                                    (marble, meander path, grass, olive floor, cloud, the dusk void), the cloud rim and
                                    the grass and olive edges (12 of each set's pieces; the 7 extra pieces of a set are
                                    in the palette only), and the kit cliff as the marble's inner edge over the void
                                    (below); z order and edge rules from areagen_config.lua `skykit`; palettes
                                    "Cinders sky kit ..."

  client/tools/sprites/art_import/ruined_heaven.csv   the ruined heaven of pair 97 (O857): a brush a sky floor family
                                    (cracked marble, rotting gilded floor, blood-soaked marble, sickly cloud, ash) with
                                    every variant, its 12 lip pieces (piece=lip_<slot>, in the editor's slot names) as the
                                    border over every lower ground, and the open sky void (a brush with no border);
                                    z order and variant weights from areagen_config.lua `sky`; the O857 void faces (6 of
                                    12 slots) are in the palette only: over the void a floor takes its void lip (below)
  client/tools/sprites/art_import/void_lip.csv   the void lips of pair 107 (O906): a border set of 12 pieces a sky floor
                                    set; a ruined heaven or heaven floor lays it over the open sky and over the kit
                                    void, as areagen_config.lua `voidlip` does from pair 107 (it replaces the face)
  client/tools/sprites/art_import/library_realms.csv   the nine heaven floors of pair 98 (O863, role sky): a brush a
                                    heaven_* family, no lip of its own, the heaven void lip over the voids; z order and
                                    weights from areagen_config.lua `realms`; palettes "Cinders ruined heaven ...",
                                    "Cinders heaven ...", "Cinders sky void lips" (the hell floors stay out: no sky)

  client/tools/sprites/art_import/crypt_kit.csv   the crypt kit of pair 105 (O886): four ground families in three
                                    variants, their 12 lip pieces each (piece=lip_<slot>, already in the editor's slot
                                    names), and the walls, doors, decor and lit pieces for a palette of their own; z
                                    order CRYPT_Z, the numbers of areagen_config.lua `cryptkit` (the test holds them)
  client/tools/sprites/art_import/pack_tiles.csv   the pack tiles of pair 110 (O910): four ground families in three
                                    variants (a plain, b and c with a small detail), their 12 edge pieces each
                                    (piece=edge_<slot>, in the editor's slot names), and the decoration (solid and
                                    flat) for a palette of their own; z order PACK_TILES_Z (editor only: the area
                                    generator does not lay them)
  client/tools/sprites/art_import/pack_decor3.csv   the cave, swamp, seabed, winter and desert decor of pair 112
                                    (O912): no ground, so no brush; every piece (solid and flat, the parts of a split
                                    piece side by side) in a palette of its family, "Cinders cave decor" and so on
  client/tools/sprites/art_import/pack_decor4.csv   the decor of seven object packs of pair 114 (O915): no ground, so no
                                    brush; every piece in a palette of its family, "Cinders cursed objects", "Cinders
                                    treasure objects" and so on (the cave and swamp of pair 112 keep their names)
  client/tools/sprites/art_import/library_waterfalls.csv   the six waterfall sets of the owner's sprite library, pair 116
                                    (O942): falls, lips, foam, rocks and pool water; no brush (a fall is laid by hand), every
                                    piece in the raw palette "Cinders waterfalls" in the table's order

The kit cliff (O885): raised block pieces drawn on the high tile itself, a south and an east face and their corners,
not ground. The editor has no wall brush in our files, so the cliff is the inner border of the kit marble brush toward
the kit void: where marble meets the void the marble tile takes the face of that side (s, e), the corners (dse the outer
corner, cse the inner one, dsw the south face's west end, dne the east face's north end) and a top piece on the sides an
oblique view does not show (n, w and their corners). Over it the void tile gets the cloud rim, so a painted isle reads
as a cliff falling into the clouds.

What the editor reads (schema, facts from the upstream tree at the pin, editor/core/brushstore.cpp):
  border set  "borders": {KEY: [0, n, e, s, w, cnw, cne, csw, cse, dnw, dne, dse, dsw]}: 13 slots, slot 0 unused, a
              slot is an item id or {"variants": [[id, chance], ...]}
  ground      "grounds": {NAME: {"zorder", "lookid", "items": [[id, chance]], "borders": [{"align": "outer"|"inner",
              "border": KEY, "to": NAME | "*" | ""}], "friends": [...], "hate_friends", "optional", "solo_optional"}}
  The ground with the higher zorder owns an "outer" border and the editor puts its pieces on the lower neighbour
  tile, the way our borders work. "to": "*" is every lower ground, stock grounds included.

The 12 slots take our 12 pieces as the area planner already does (server/tools/areaplan_build.lua packPiece): the
editor's n, e, s, w are our n, e, s, w; its outer corners (cnw, cne, csw, cse: only that diagonal neighbour is the
higher ground) are our nw, ne, sw, se; its inner corners (dnw, dne, dse, dsw: two sides) are our in_nw, in_ne, in_se,
in_sw. The proof is in gen_editor_brushes_test.py and server/README.md "Editor brushes (O514)".

Shores are not brushes: a shore set has 19 pieces named after the land sides in 4-neighbour combinations (in_ew,
in_nsw, ...), animated, and drawn on the water tile; the editor's rule has 12 slots chosen from 8 neighbours. They are
in the palette only."""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ART_ITEMS = os.path.join(ROOT, 'server', 'data', 'items', 'art_items.csv')
CRYPT_KIT = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'crypt_kit.csv')
PLANNER = os.path.join(ROOT, 'server', 'tools', 'areaplan_build.lua')
OUT_DIR = os.path.join(ROOT, 'mapeditor', 'data', '1098', 'cinders')
NATURE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_nature.csv')
AREAGEN = os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua')
SKYKIT = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'sky_kit.csv')
HEAVEN = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'ruined_heaven.csv')
VOID_LIP = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'void_lip.csv')
REALMS = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_realms.csv')
TWO_REALMS = os.path.join(ROOT, 'server', 'data', 'items', 'forge_objects.csv')   # O1121: its ab_* and as_* rows, O1170: rl_* and tc_*
REALM_PALETTES = {'ab': 'Cinders abyss', 'as': 'Cinders astral heaven', 'rl': 'Cinders land of rot', 'tc': 'Cinders blighted crypt', 'fr': 'Cinders open lands'}
FREE_Z = {'dry': 1560, 'clay': 1570, 'scree': 1580, 'obsidian': 1590, 'cobble': 3340, 'boulder': 3350, 'hex': 3360, 'grass': 3540}   # O1357: fr_*, pair 128
FREE_WORN = {'grass': 9, 'clay': 7, 'hex': 2, 'cobble': 5}   # from this tile on a floor is worn or cracked: rarer in its brush
HEAVEN_PALETTE = 'Cinders ruined heaven'
REALMS_PALETTE = 'Cinders heaven'
VOID_LIP_PALETTE = 'Cinders sky void lips'

# the editor's 13 border slots (slot 0 unused) and our piece names (see the docstring)
SLOTS = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
PIECE_OF = {'n': 'n', 'e': 'e', 's': 's', 'w': 'w', 'cnw': 'nw', 'cne': 'ne', 'csw': 'sw', 'cse': 'se',
            'dnw': 'in_nw', 'dne': 'in_ne', 'dse': 'in_se', 'dsw': 'in_sw'}

# z order of the grounds the planner does not list (editor only). The stock grounds of the editor: dirt 1000,
# sand 3000, grass 3500, earth 10500. Ours draw their border over stock dirt and sand; grass draws over our floors,
# clay and sand; our grass and loam sit at or above stock grass (the planner's numbers).
EDITOR_Z = {'fine_sand': 3050, 'flagstone_floor': 3300, 'jade_tile_floor': 3310, 'slate_floor': 3320,
            'red_clay': 3480, 'bright_grass': 3640}

# the crypt kit grounds (O886), the z of areagen_config.lua `cryptkit`: over stock dirt, under stock sand and earth
CRYPT_Z = {'crypt_bone': 1505, 'crypt_cobble': 1510, 'crypt_flag': 1520, 'crypt_blood': 1530}
CRYPT_WEIGHT = {'a': 50, 'b': 30, 'c': 20}   # the three variants of a crypt ground in its brush
CRYPT_WEIGHT_SIX = {'a': 20, 'b': 20, 'c': 15, 'd': 15, 'e': 15, 'f': 15}   # the blood and earth floors' six (O886 follow-up)
CRYPT_SIX = ('crypt_blood', 'crypt_bone')
CRYPT_PALETTE = 'Cinders crypt'

# the pack tile grounds (O910): slate under the earth, the earth over stock dirt, the grass and the moss just over stock
# grass, so a grass or moss patch borders onto the earth and the earth onto the slate
PACK_TILES = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_tiles.csv')
PACK_TILES_Z = {'shadow_slate': 1480, 'wild_dirt': 1540, 'wild_grass': 3520, 'deep_moss': 3530}
PACK_TILES_WEIGHT = {'a': 60, 'b': 20, 'c': 20}
PACK_TILES_PALETTE = 'Cinders wildwood'
# the decor of pair 112 (O912): one raw palette a family, in the table's order
PACK_DECOR3 = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_decor3.csv')
DECOR3_FAMILIES = ('cave', 'swamp', 'seabed', 'winter', 'desert')
DECOR3_PALETTE = 'Cinders %s decor'
# the decor of pair 114 (O915): one raw palette a family, in the table's order
PACK_DECOR4 = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'pack_decor4.csv')
DECOR4_FAMILIES = ('cursed', 'undead', 'swamp', 'cave', 'treasure', 'cauldron', 'chapel')
DECOR4_PALETTE = 'Cinders %s objects'
WATERFALLS = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'library_waterfalls.csv')
WATERFALLS_PALETTE = 'Cinders waterfalls'

NAME_PREFIX = 'cinders '
BORDER_PREFIX = 'cinders_'
PALETTE = 'Cinders'


def read_items(path=ART_ITEMS):
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            extra = {}
            for part in re.split(r'[|]', r.get('extra') or ''):
                if '=' in part:
                    k, v = part.split('=', 1)
                    extra[k] = v
            rows.append({'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'name': r['name'],
                         'extra': extra})
    return rows


def read_crypt(path=CRYPT_KIT):
    """the rows of the crypt kit table: key, id (server), group, family, piece, name"""
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'group': r['group'], 'family': r['family'], 'piece': r['piece'],
                 'name': r['name']} for r in csv.DictReader(f)]


def read_decor3(path=PACK_DECOR3):
    """the item rows of a pack decor table (pair 112; read_decor4: pair 114; its out section after the blank line left
    out): key, id, kind, family"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        head = f.read().split('\n\n', 1)[0]
    return [{'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'family': r['family']}
            for r in csv.DictReader(head.splitlines())]


def read_decor4(path=PACK_DECOR4):
    return read_decor3(path)


def read_waterfalls(path=WATERFALLS):
    """the rows of the library waterfalls table of pair 116 (O942): key, id (server), kind, family"""
    return read_decor3(path)


def crypt_families(crows):
    """[(family, [ground rows a, b, c (blood and earth also d, e, f)], {slot: id})] in the kit's order"""
    out = []
    for fam in CRYPT_Z:
        grounds = [r for r in crows if r['group'] == 'ground' and r['family'] == fam]
        pieces = {r['piece'][len('lip_'):]: r['id'] for r in crows if r['group'] == 'border' and r['family'] == fam}
        if len(grounds) != (6 if fam in CRYPT_SIX else 3) or sorted(pieces) != sorted(SLOTS):
            raise SystemExit('crypt family %s: want 3 grounds and the 12 lip pieces' % fam)
        out.append((fam, grounds, pieces))
    return out


def read_pack_tiles(path=PACK_TILES):
    """the item rows of the pack tiles table (the out section after the blank line left out): key, id, kind, family,
    piece, name"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        head = f.read().split('\n\n', 1)[0]
    return [{'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'family': r['family'], 'piece': r['piece'],
             'name': r['name']} for r in csv.DictReader(head.splitlines())]


def pack_tile_families(prows):
    """[(family, [ground rows a, b, c], {slot: id})] in PACK_TILES_Z order"""
    out = []
    for fam in PACK_TILES_Z:
        grounds = [r for r in prows if r['kind'] == 'ground' and r['family'] == fam]
        pieces = {r['piece'][len('edge_'):]: r['id'] for r in prows if r['kind'] == 'border' and r['family'] == fam}
        if [g['piece'] for g in grounds] != list(PACK_TILES_WEIGHT) or sorted(pieces) != sorted(SLOTS):
            raise SystemExit('pack tile family %s: want the grounds a, b, c and the 12 edge pieces' % fam)
        out.append((fam, grounds, pieces))
    return out


def planner_z(path=PLANNER):
    """z orders of `local PACK = {name = z, ...}` in the area planner"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    m = re.search(r'local PACK = \{([^}]*)\}', text)
    if not m:
        raise SystemExit('%s: no "local PACK = {...}" table' % path)
    z = {k: int(v) for k, v in re.findall(r'([a-z_]+)\s*=\s*(\d+)', m.group(1))}
    if not z:
        raise SystemExit('%s: empty PACK table' % path)
    return z


def families(rows):
    """[(short name, ground row, {piece: id})] for every ground, in id order"""
    out = []
    for g in sorted((r for r in rows if r['kind'] == 'ground'), key=lambda r: r['id']):
        short = g['key'][len('ground_'):]
        pieces = {}
        for r in rows:
            if r['kind'] == 'border' and r['key'].startswith('border_' + short + '_'):
                if r['key'][len('border_' + short + '_'):] != r['extra'].get('piece'):
                    raise SystemExit('%s: key and piece= disagree' % r['key'])
                pieces[r['extra']['piece']] = r['id']
        out.append((short, g, pieces))
    return out


def zorder(short, planner):
    if short in planner:
        return planner[short]
    if short in EDITOR_Z:
        return EDITOR_Z[short]
    raise SystemExit('ground %s has no z order: add it to EDITOR_Z (or to PACK of areaplan_build.lua)' % short)


def read_nature(path=NATURE):
    """the rows of the library nature table (O880): key, id (server), kind, family, piece, name"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'family': r['family'], 'piece': r['piece'],
                 'name': r['name']} for r in csv.DictReader(f)]


def nature_config(path=AREAGEN):
    """({family: z}, {family: [[id, weight], ...]}, {family: {under or '*': set}}) of areagen_config.lua `nature`"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    at = text.find('\n\tnature = {')
    if at < 0:
        return {}, {}, {}
    block = text[at:text.find('\n\t},', at)]
    z, weights, borders = {}, {}, {}
    for m in re.finditer(r'(nat_[a-z]+) = \{z = (\d+), grounds = \{(.*?\})\}', block, re.S):
        z[m.group(1)] = int(m.group(2))
        weights[m.group(1)] = [[int(a), int(b)] for a, b in re.findall(r'\{(\d+), (\d+)\}', m.group(3))]
    bstart = block.find('borders = {')
    for m in re.finditer(r'(nat_[a-z]+) = \{([^{}]*= "nat_[a-z_]+"[^{}]*)\}', block[bstart:block.find('pieces = {', bstart)]):
        borders[m.group(1)] = {k.strip('[]" '): v for k, v in re.findall(r'(\S+) = "(nat_[a-z_]+)"', m.group(2))}
    return z, weights, borders


def nature_families(nrows):
    """[(family, words, [ground rows], {set: {slot: id}})] in table order"""
    out, seen = [], {}
    for r in nrows:
        if r['kind'] in ('ground', 'void'):
            if r['family'] not in seen:
                seen[r['family']] = (r['family'], r['name'].rsplit(' ', 1)[0], [], {})
                out.append(seen[r['family']])
            seen[r['family']][2].append(r)
    for r in nrows:
        if r['kind'] == 'border':
            bset, slot = r['piece'].rsplit('_', 1)
            seen[r['family']][3].setdefault('%s_%s' % (r['family'], bset), {})[slot] = r['id']
    return out


def build_nature(nrows, ncfg, borders, grounds):
    """the nature brushes added to borders and grounds (in place)"""
    z, weights, rules = ncfg
    name_of = {}
    for fam, words, rows, sets in nature_families(nrows):
        name_of[fam] = NAME_PREFIX + words
        for bset, slots in sets.items():
            if sorted(slots) != sorted(SLOTS):
                raise SystemExit('nature edge set %s lacks pieces %s' % (bset, sorted(set(SLOTS) - set(slots))))
            borders[BORDER_PREFIX + bset] = [0] + [slots[s] for s in SLOTS]
    for fam, words, rows, sets in nature_families(nrows):
        if fam not in z:
            raise SystemExit('nature family %s has no z order in areagen_config.lua nature' % fam)
        ids = [r['id'] for r in rows]
        if sorted(i for i, _w in weights[fam]) != sorted(ids):
            raise SystemExit('nature family %s: the config grounds are not the table grounds' % fam)
        rule = rules.get(fam, {})
        blks = [{'align': 'outer', 'border': BORDER_PREFIX + v, 'to': name_of[k]} for k, v in sorted(rule.items()) if k != '*']
        if '*' in rule:
            blks.append({'align': 'outer', 'border': BORDER_PREFIX + rule['*'], 'to': '*'})
        grounds[NAME_PREFIX + words] = {
            'borders': blks,
            'friends': [],
            'hate_friends': False,
            'items': [[i, 100 * w] for i, w in weights[fam]],
            'lookid': ids[0],
            'optional': '',
            'solo_optional': False,
            'zorder': z[fam],
        }


def read_skykit(path=SKYKIT):
    """the rows of the sky island kit table (O885): key, id (server), kind, family, piece, name"""
    return read_nature(path)


def skykit_config(path=AREAGEN):
    """({family: z}, {family: [[id, weight], ...]}, {family: {under or '*': set}}) of areagen_config.lua `skykit`"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    at = text.find('\n\tskykit = {')
    if at < 0:
        return {}, {}, {}
    block = text[at:text.find('\n\t},', at)]
    z, weights, borders = {}, {}, {}
    fstart = block.find('families = {')
    for m in re.finditer(r'(kit_[a-z]+) = \{z = (\d+), grounds = \{(.*?\})\}', block[fstart:block.find('borders = {')]):
        z[m.group(1)] = int(m.group(2))
        weights[m.group(1)] = [[int(a), int(b)] for a, b in re.findall(r'\{(\d+), (\d+)\}', m.group(3))]
    bstart = block.find('borders = {')
    for m in re.finditer(r'(kit_[a-z]+) = \{([^{}]*= "kit_[a-z_]+"[^{}]*)\}', block[bstart:block.find('borderAdds = {', bstart)]):
        borders[m.group(1)] = {k.strip('[]" '): v for k, v in re.findall(r'(\S+) = "(kit_[a-z_]+)"', m.group(2))}
    return z, weights, borders


# the kit cliff as an inner border (see the docstring): editor slot -> cliff pieces, the first of a list the most often
CLIFF_SET = 'kit_cliff'
CLIFF_SLOTS = {'n': ('top', 'top_2', 'top_3'), 'e': ('e', 'e_1', 'e_2', 'e_3'), 's': ('s', 's_1', 's_2', 's_3'),
               'w': ('top', 'top_2', 'top_3'), 'cnw': ('top',), 'cne': ('top_2',), 'csw': ('top_3',), 'cse': ('in_se',),
               'dnw': ('top',), 'dne': ('e_end_n',), 'dse': ('se', 'se_1', 'se_2', 'se_round'), 'dsw': ('s_end_w',)}
CLIFF_OVER = ('kit_marble', 'kit_void')   # the brush that carries it, the ground it faces


def cliff_border(krows):
    """the 13 slots of the kit cliff border set"""
    ids = {r['piece']: r['id'] for r in krows if r['family'] == CLIFF_SET}
    out = [0]
    for s in SLOTS:
        pick = [ids[p] for p in CLIFF_SLOTS[s]]
        if len(pick) == 1:
            out.append(pick[0])
        else:
            first = 100 - 10 * (len(pick) - 1)
            out.append({'variants': [[pick[0], first]] + [[i, 10] for i in pick[1:]]})
    return out


def build_skykit(krows, kcfg, borders, grounds):
    """the sky kit brushes added to borders and grounds (in place)"""
    z, weights, rules = kcfg
    name_of, sets = {}, {}
    fams = []
    for r in krows:
        if r['kind'] in ('ground', 'void'):
            fams.append(r)
            name_of[r['family']] = NAME_PREFIX + r['name']
    for r in krows:
        if r['kind'] == 'border':
            bset, slot = r['piece'].rsplit('_', 1)
            if slot in SLOTS:
                sets.setdefault('%s_%s' % (r['family'], bset), {})[slot] = r['id']
    for bset, slots in sets.items():
        if sorted(slots) != sorted(SLOTS):
            raise SystemExit('sky kit edge set %s lacks pieces %s' % (bset, sorted(set(SLOTS) - set(slots))))
        borders[BORDER_PREFIX + bset] = [0] + [slots[s] for s in SLOTS]
    borders[BORDER_PREFIX + CLIFF_SET] = cliff_border(krows)
    for r in fams:
        fam = r['family']
        if fam not in z:
            raise SystemExit('sky kit family %s has no z order in areagen_config.lua skykit' % fam)
        if [i for i, _w in weights[fam]] != [r['id']]:
            raise SystemExit('sky kit family %s: the config grounds are not the table ground' % fam)
        rule = rules.get(fam, {})
        blks = [{'align': 'outer', 'border': BORDER_PREFIX + v, 'to': name_of[k]} for k, v in sorted(rule.items()) if k != '*']
        if '*' in rule:
            blks.append({'align': 'outer', 'border': BORDER_PREFIX + rule['*'], 'to': '*'})
        if fam == CLIFF_OVER[0]:
            blks.append({'align': 'inner', 'border': BORDER_PREFIX + CLIFF_SET, 'to': name_of[CLIFF_OVER[1]]})
        grounds[NAME_PREFIX + r['name']] = {
            'borders': blks,
            'friends': [],
            'hate_friends': False,
            'items': [[i, 100 * w] for i, w in weights[fam]],
            'lookid': r['id'],
            'optional': '',
            'solo_optional': False,
            'zorder': z[fam],
        }


def read_heaven(path=HEAVEN):
    """the rows of the ruined heaven table (O857): key, id (server), group, family, piece, name, kind"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'group': r['group'], 'family': r['family'], 'piece': r['piece'],
                 'name': r['name'], 'kind': r['kind']} for r in csv.DictReader(f)]


def read_void_lip(path=VOID_LIP):
    """the rows of the void lip table (O906): key, id (server), set, piece (editor slot), name"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'set': r['set'], 'piece': r['piece'], 'name': r['name']}
                for r in csv.DictReader(f)]


def read_realms(path=REALMS):
    """the sky rows of the library realms table (O863, role sky): key, id (server), kind, family, piece, name"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'family': r['family'], 'piece': r['piece'],
                 'name': r['name']} for r in csv.DictReader(f) if r['role'] == 'sky']


def sky_config(path=AREAGEN):
    """({family: z}, {family: [[id, weight], ...]}, {family: void lip set}, [void families]) of areagen_config.lua `sky`,
    `realms` (the heaven_* families) and `voidlip`"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    z, weights, lips, under = {}, {}, {}, []
    for name, pat in (('sky', 'sky_[a-z]+'), ('realms', 'heaven_[a-z]+')):
        at = text.find('\n\t%s = {' % name)
        if at < 0:
            continue
        block = text[at:text.find('\n\t},', at)]
        fam = block[block.find('families = {'):block.find('borders = {')]
        for m in re.finditer(r'(%s) = \{z = (\d+), grounds = \{(.*?\})\}' % pat, fam, re.S):
            z[m.group(1)] = int(m.group(2))
            weights[m.group(1)] = [[int(a), int(b)] for a, b in re.findall(r'\{(\d+), (\d+)\}', m.group(3))]
    at = text.find('\n\tvoidlip = {')
    if at >= 0:
        block = text[at:text.find('\n\t},', at)]
        bl = block[block.find('borders = {'):block.find('pieces = {')]
        lips = dict(re.findall(r'([a-z_]+) = "([a-z_]+)_voidedge"', bl))
        m = re.search(r'under = \{([^}]*)\}', block)
        under = re.findall(r'([a-z_]+) = true', m.group(1)) if m else []
    return z, weights, lips, under


def build_sky(hrows, lrows, rrows, scfg, krows, borders, grounds):
    """the ruined heaven, heaven and void lip brushes added to borders and grounds (in place)"""
    z, weights, lips, under = scfg
    sets = {}
    for r in lrows:
        sets.setdefault(r['set'], {})[r['piece']] = r['id']
    for bset, slots in sets.items():
        if sorted(slots) != sorted(SLOTS):
            raise SystemExit('void lip set %s lacks pieces %s' % (bset, sorted(set(SLOTS) - set(slots))))
        borders[BORDER_PREFIX + bset + '_voidedge'] = [0] + [slots[s] for s in SLOTS]
    lipsets = {}
    for r in hrows:
        if r['group'] == 'border':
            lipsets.setdefault(r['family'], {})[r['piece'][len('lip_'):]] = r['id']
    for fam, slots in lipsets.items():
        if sorted(slots) != sorted(SLOTS):
            raise SystemExit('ruined heaven family %s lacks lip pieces %s' % (fam, sorted(set(SLOTS) - set(slots))))
        borders[BORDER_PREFIX + fam + '_lip'] = [0] + [slots[s] for s in SLOTS]
    # the void brushes a lip faces, in the order of `voidlip.under`: the open sky of this table, the kit void of O885
    void_name = {}
    for r in hrows:
        if r['kind'] == 'void':
            void_name.setdefault(r['family'], NAME_PREFIX + r['name'][:-2])
    for r in krows or ():
        if r['kind'] == 'void':
            void_name.setdefault(r['family'], NAME_PREFIX + r['name'])
    voids = [void_name[u] for u in under if u in void_name]
    fams = []
    for rows, col in ((hrows, 'group'), (rrows, 'kind')):
        for r in rows:
            if r[col] == 'ground' and r['family'] not in [f for f, _ in fams]:
                fams.append((r['family'], [x for x in rows if x[col] == 'ground' and x['family'] == r['family']]))
    for fam, gs in fams:
        if fam not in z:
            raise SystemExit('sky family %s has no z order in areagen_config.lua sky / realms' % fam)
        if sorted(i for i, _w in weights[fam]) != sorted(g['id'] for g in gs):
            raise SystemExit('sky family %s: the config grounds are not the table grounds' % fam)
        blks = []
        if fam in lips:
            if lips[fam] not in sets:
                raise SystemExit('sky family %s: void lip set %s is not in void_lip.csv' % (fam, lips[fam]))
            blks += [{'align': 'outer', 'border': BORDER_PREFIX + lips[fam] + '_voidedge', 'to': v} for v in voids]
        if fam in lipsets:
            blks.append({'align': 'outer', 'border': BORDER_PREFIX + fam + '_lip', 'to': '*'})
        grounds[NAME_PREFIX + gs[0]['name'][:-2]] = {
            'borders': blks,
            'friends': [],
            'hate_friends': False,
            'items': [[i, 100 * w] for i, w in weights[fam]],
            'lookid': weights[fam][0][0],
            'optional': '',
            'solo_optional': False,
            'zorder': z[fam],
        }


def read_two_realms(path=TWO_REALMS):
    """the abyss, the astral heaven (O1121), the land of rot and the blighted crypt (O1170), the community
    art (O1357) in the Forge's object table: key, id (server), kind, name"""
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as f:
        return [{'key': r['key'], 'id': int(r['server_id']), 'kind': r['kind'], 'name': r['name']} for r in csv.DictReader(f)
                if r['key'][:2] in REALM_PALETTES and r['key'][2:3] == '_']


def two_realms_config(path=AREAGEN):
    """areagen_config.lua `tworealms` and `rotrealms` together: the three tables of realms_config()"""
    out = {}, {}, {}
    for name in ('tworealms', 'rotrealms'):
        for whole, part in zip(out, realms_config(name, path)):
            whole.update(part)
    return out


def realms_config(name, path=AREAGEN):
    """a block of realms of areagen_config.lua: ({family: (z, ground id)}, {family: {under or '*': set}}, {set: {slot: id}})"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    at = text.find('\n\t%s = {' % name)
    if at < 0:
        return {}, {}, {}
    block = text[at:text.find('\n\t},', at)]
    part = {k: block[block.find('\t\t%s = {' % k):block.find('\t\t%s = {' % after)]
            for k, after in (('families', 'borders'), ('borders', 'pieces'), ('pieces', 'walls'))}
    fams = {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r'(\w+) = \{z = (\d+), grounds = \{\{(\d+), 1\}\}', part['families'])}
    rules = {m[0]: {k.strip('[]"'): v for k, v in re.findall(r'(\S+) = "(\w+)"', m[1])}
             for m in re.findall(r'(\w+) = \{([^{}]*"\w+")\}', part['borders'])}
    pieces = {m[0]: {k: int(v) for k, v in re.findall(r'(\w+) = (\d+)', m[1])} for m in re.findall(r'(\w+) = \{(n = [^{}]*)\}', part['pieces'])}
    return fams, rules, pieces


def build_two_realms(trows, cfg, borders, grounds):
    """one brush a ground of the realms with the edges the area generator lays (in place)"""
    fams, rules, pieces = cfg
    name = {r['id']: NAME_PREFIX + r['name'] for r in trows}
    for bset, slots in pieces.items():
        borders[BORDER_PREFIX + bset] = [0] + [slots[s] for s in SLOTS]
    for fam, (z, gid) in fams.items():
        rule = rules.get(fam, {})
        blks = [{'align': 'outer', 'border': BORDER_PREFIX + v, 'to': name[fams[k][1]]} for k, v in sorted(rule.items()) if k != '*']
        if '*' in rule:
            blks.append({'align': 'outer', 'border': BORDER_PREFIX + rule['*'], 'to': '*'})
        grounds[name[gid]] = {'borders': blks, 'friends': [], 'hate_friends': False, 'items': [[gid, 100]], 'lookid': gid, 'optional': '',
                              'solo_optional': False, 'zorder': z}


def free_floors(trows):
    """{family: [its floor rows]} of the community art (O1357)"""
    out = {}
    for r in trows:
        m = re.fullmatch(r'fr_(\w+)_\d\d', r['key'])
        if m and r['kind'] == 'ground':
            out.setdefault(m[1], []).append(r)
    return out


def build_free(trows, borders, grounds):
    """one brush a floor of the community art, its tiles mixed, with its 12 edges; the root floor has rims of its own (raw palette)"""
    by = {r['key']: r['id'] for r in trows}
    for fam, tiles in free_floors(trows).items():
        blks = []
        if fam in FREE_Z:
            borders[BORDER_PREFIX + 'fr_' + fam] = [0] + [by['fr_%s_%s' % (fam, s)] for s in SLOTS]
            blks = [{'align': 'outer', 'border': BORDER_PREFIX + 'fr_' + fam, 'to': '*'}]
        worn = FREE_WORN.get(fam, 99)
        grounds[NAME_PREFIX + re.sub(r' \d+$', '', tiles[0]['name'])] = {
            'borders': blks, 'friends': [], 'hate_friends': False, 'items': [[r['id'], 20 if n < worn else 4] for n, r in enumerate(tiles, 1)],
            'lookid': tiles[0]['id'], 'optional': '', 'solo_optional': False, 'zorder': FREE_Z.get(fam, 1550)}


def build_brushes(rows, planner, nrows=None, ncfg=None, krows=None, kcfg=None, crows=(), prows=(), hrows=(), lrows=(),
                  rrows=(), scfg=None, trows=(), tcfg=None):
    borders, grounds = {}, {}
    for short, g, pieces in families(rows):
        missing = [p for p in PIECE_OF.values() if p not in pieces]
        if missing:
            raise SystemExit('ground %s lacks border pieces %s' % (short, missing))
        key = BORDER_PREFIX + short
        borders[key] = [0] + [pieces[PIECE_OF[s]] for s in SLOTS]
        grounds[NAME_PREFIX + g['name']] = {
            'borders': [{'align': 'outer', 'border': key, 'to': '*'}],
            'friends': [],
            'hate_friends': False,
            'items': [[g['id'], 100]],
            'lookid': g['id'],
            'optional': '',
            'solo_optional': False,
            'zorder': zorder(short, planner),
        }
    if nrows:
        build_nature(nrows, ncfg, borders, grounds)
    if krows:
        build_skykit(krows, kcfg, borders, grounds)
    if hrows:
        build_sky(hrows, lrows, rrows, scfg or sky_config(), krows, borders, grounds)
    if trows:
        build_two_realms(trows, tcfg or two_realms_config(), borders, grounds)
        build_free(trows, borders, grounds)
    for fam, gs, pieces in (crypt_families(crows) if crows else ()):
        key = BORDER_PREFIX + fam
        borders[key] = [0] + [pieces[s] for s in SLOTS]
        grounds[NAME_PREFIX + gs[0]['name'][:-2]] = {
            'borders': [{'align': 'outer', 'border': key, 'to': '*'}],
            'friends': [],
            'hate_friends': False,
            'items': [[g['id'], (CRYPT_WEIGHT_SIX if fam in CRYPT_SIX else CRYPT_WEIGHT)[g['piece'][-1]]] for g in gs],
            'lookid': gs[0]['id'],
            'optional': '',
            'solo_optional': False,
            'zorder': CRYPT_Z[fam],
        }
    for fam, gs, pieces in (pack_tile_families(prows) if prows else ()):
        key = BORDER_PREFIX + fam
        borders[key] = [0] + [pieces[s] for s in SLOTS]
        grounds[NAME_PREFIX + gs[0]['name'][:-2]] = {
            'borders': [{'align': 'outer', 'border': key, 'to': '*'}],
            'friends': [],
            'hate_friends': False,
            'items': [[g['id'], PACK_TILES_WEIGHT[g['piece']]] for g in gs],
            'lookid': gs[0]['id'],
            'optional': '',
            'solo_optional': False,
            'zorder': PACK_TILES_Z[fam],
        }
    return {'borders': borders, 'grounds': grounds}


def build_tilesets(rows, nrows=None, krows=None, crows=(), prows=(), drows=(), d4rows=(), wrows=(), hrows=(), lrows=(),
                   rrows=(), trows=()):
    def ids(kind):
        return sorted(r['id'] for r in rows if r['kind'] == kind)
    grounds = [g['id'] for _, g, _ in families(rows)]
    out = {
        'terrain': {PALETTE: grounds + ids('water') + ids('shore')},
        'raw': {PALETTE + ' objects': ids('lake') + ids('dock') + ids('tree') + ids('stump'),
                PALETTE + ' border pieces': ids('border')},
    }
    if nrows:
        out['terrain'][PALETTE + ' nature'] = [r['id'] for r in nrows if r['kind'] in ('ground', 'void')]
        out['raw'][PALETTE + ' nature objects'] = [r['id'] for r in nrows if r['kind'] in ('solid', 'flat')]
        out['raw'][PALETTE + ' nature border pieces'] = [r['id'] for r in nrows if r['kind'] == 'border']
    if krows:
        out['terrain'][PALETTE + ' sky kit'] = [r['id'] for r in krows if r['kind'] in ('ground', 'void')]
        out['raw'][PALETTE + ' sky kit objects'] = [r['id'] for r in krows if r['kind'] in ('solid', 'flat')
                                                     and r['family'] != CLIFF_SET]
        out['raw'][PALETTE + ' sky kit cliff'] = [r['id'] for r in krows if r['family'] == CLIFF_SET]
        out['raw'][PALETTE + ' sky kit border pieces'] = [r['id'] for r in krows if r['kind'] == 'border']
    if hrows:
        out['terrain'][HEAVEN_PALETTE] = [r['id'] for r in hrows if r['group'] == 'ground']
        out['raw'][HEAVEN_PALETTE + ' objects'] = [r['id'] for r in hrows if r['group'] in ('decor', 'wall')]
        out['raw'][HEAVEN_PALETTE + ' border pieces'] = [r['id'] for r in hrows if r['group'] in ('border', 'face')]
    if rrows:
        out['terrain'][REALMS_PALETTE] = [r['id'] for r in rrows if r['kind'] == 'ground']
        out['raw'][REALMS_PALETTE + ' objects'] = [r['id'] for r in rrows if r['kind'] in ('solid', 'flat')]
    if lrows:
        out['raw'][VOID_LIP_PALETTE] = [r['id'] for r in lrows]
    if crows:
        def cids(*groups):
            return [r['id'] for r in crows if r['group'] in groups]
        out['terrain'][CRYPT_PALETTE] = cids('ground')
        out['raw'][CRYPT_PALETTE] = cids('wall', 'door', 'decor', 'lit')
        out['raw'][CRYPT_PALETTE + ' border pieces'] = cids('border')
    if prows:
        def pids(*kinds):
            return [r['id'] for r in prows if r['kind'] in kinds]
        out['terrain'][PACK_TILES_PALETTE] = pids('ground')
        out['raw'][PACK_TILES_PALETTE] = pids('solid', 'flat')
        out['raw'][PACK_TILES_PALETTE + ' border pieces'] = pids('border')
    for fam in (DECOR3_FAMILIES if drows else ()):
        out['raw'][DECOR3_PALETTE % fam] = [r['id'] for r in drows if r['family'] == fam]
    for fam in (DECOR4_FAMILIES if d4rows else ()):
        out['raw'][DECOR4_PALETTE % fam] = [r['id'] for r in d4rows if r['family'] == fam]
    if wrows:
        out['raw'][WATERFALLS_PALETTE] = [r['id'] for r in wrows]
    if trows:
        floors = {gid for _z, gid in two_realms_config()[0].values()} | {r['id'] for rs in free_floors(trows).values() for r in rs}
        for side, palette in REALM_PALETTES.items():
            mine = [r for r in trows if r['key'].startswith(side + '_')]
            out['terrain'][palette] = [r['id'] for r in mine if r['id'] in floors]
            out['raw'][palette + ' objects'] = [r['id'] for r in mine if r['id'] not in floors and r['kind'] != 'border']
            out['raw'][palette + ' border pieces'] = [r['id'] for r in mine if r['kind'] == 'border']
    return out


def render(obj):
    return json.dumps(obj, indent=1, ensure_ascii=True) + '\n'


def build_waterfalls(wcfg):
    """cinders_waterfalls.json (O943): areagen_config.lua `waterfalls` as the editor's Waterfall tool reads it; a set's
    names in English and pt-BR for the tool's list"""
    names = {'classic': ('Classic blue', 'Azul clássica'), 'curtain': ('Curtain (front-on)', 'Cortina (de frente)'),
             'glacial': ('Glacial', 'Glacial'), 'jade': ('Jade', 'Jade'), 'night': ('Night', 'Noturna'),
             'nightglow': ('Night glow', 'Brilho noturno'), 'swamp': ('Swamp green', 'Verde do pântano')}
    sets = []
    for key in sorted(wcfg['sets']):
        S = wcfg['sets'][key]
        en, pt = names.get(key, (key, key))
        entry = {'key': key, 'en': en, 'pt': pt, 'pool': S['pool'], 'poolWalk': bool(S['poolWalk'])}
        for h in ('s', 'e'):
            if h in S:
                H = S[h]
                entry[h] = {'width': H['width'], 'falls': [H['fall']] if H.get('fall') else list(H['falls']),
                            'wide': bool(H.get('fall')), 'lips': list(H['lips']),
                            'foams': [H['foam']] if H.get('foam') else list(H['foams']), 'foamWide': bool(H.get('foam'))}
        sets.append(entry)
    return {'schema': 'cinders-waterfalls/1', 'pair': wcfg['pair'], 'default': wcfg['default'],
            'heights': list(wcfg['heights']), 'sets': sets}


def outputs(rows=None, planner=None, nrows=None, ncfg=None, krows=None, kcfg=None, crows=None, prows=None, drows=None,
            d4rows=None, wrows=None, wcfg=None, hrows=None, lrows=None, rrows=None, scfg=None, trows=None):
    rows = rows if rows is not None else read_items()
    planner = planner if planner is not None else planner_z()
    nrows = nrows if nrows is not None else read_nature()
    ncfg = ncfg if ncfg is not None else nature_config()
    krows = krows if krows is not None else read_skykit()
    kcfg = kcfg if kcfg is not None else skykit_config()
    crows = crows if crows is not None else read_crypt()
    prows = prows if prows is not None else read_pack_tiles()
    drows = drows if drows is not None else read_decor3()
    d4rows = d4rows if d4rows is not None else read_decor4()
    wrows = wrows if wrows is not None else read_waterfalls()
    hrows = hrows if hrows is not None else read_heaven()
    lrows = lrows if lrows is not None else read_void_lip()
    rrows = rrows if rrows is not None else read_realms()
    scfg = scfg if scfg is not None else sky_config()
    trows = trows if trows is not None else read_two_realms()
    if wcfg is None:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import area_plan_waterfall
        wcfg = area_plan_waterfall.config()
    return {'cinders_waterfalls.json': render(build_waterfalls(wcfg)),
            'cinders_brushes.json': render(build_brushes(rows, planner, nrows, ncfg, krows, kcfg, crows, prows, hrows,
                                                                    lrows, rrows, scfg, trows)),
            'cinders_tilesets.json': render(build_tilesets(rows, nrows, krows, crows, prows, drows, d4rows, wrows, hrows,
                                                                      lrows, rrows, trows))}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DIR)
    ap.add_argument('--check', action='store_true', help='fail when the files in --out are not what this writes')
    a = ap.parse_args(argv)
    want = outputs()
    if a.check:
        bad = []
        for name, text in want.items():
            path = os.path.join(a.out, name)
            have = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else None
            if have != text:
                bad.append(path)
        if bad:
            print('out of date (run python3 -I server/tools/gen_editor_brushes.py): ' + ', '.join(bad))
            return 1
        print('editor brushes up to date (%d files)' % len(want))
        return 0
    os.makedirs(a.out, exist_ok=True)
    for name, text in want.items():
        with open(os.path.join(a.out, name), 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('wrote', os.path.join(a.out, name))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
