#!/usr/bin/env python3
"""A purchased 32 px sky island kit, recoloured to our ruined heaven, as client items of pair 104 (O885; client/MANIFEST.md
"Sky island kit (O885)", server/README.md "Sky island kit (O885)").

    python3 -I gen_sky_kit.py check [--src DIR]           # CI, no kit: the table rules, the recolour recipes, the sums, the ids
                                                          #   file and the wire table; with --src also every picture of the kit
    python3 -I gen_sky_kit.py table --src DIR [--write] [--pick FILE]   # the table art_import/sky_kit.csv and sky_kit.sums
                                                          #   from the kit (--pick: a local key,kit_ids file, first import)
    python3 -I gen_sky_kit.py ids [--check]               # -> server/data/lib/chaos_sky_kit_ids.lua
    python3 -I gen_sky_kit.py wire [--check]              # -> server/data/items/item_wire_skykit.csv (the animated rows)
    python3 -I gen_sky_kit.py build DAT SPR OUT --src DIR # pair 103 (dat md5 PAIR103_DAT_MD5) -> OUT; any other refused
    python3 -I gen_sky_kit.py live DAT SPR [--src DIR]    # a built pair holds every row at its id (with --src: pixel for pixel;
                                                          #   pending while client_pair.PAIR_ASSETS < 104)
    python3 -I gen_sky_kit.py sheet OUT.png --src DIR [--before]   # a contact sheet of the items as imported (or as bought)
    python3 -I gen_sky_kit.py style --src DIR [--pair DIR]         # the style report: alpha, specks, palette, brightness
                                                                   #   against the pair's sky items 45264.. and 45379..

The kit is bought (its licence allows commercial games, forbids resale, redistribution of the files and machine-learning
training): it is never in git, never sent to a web service or a generator; this script reads it from DIR (catalog.json and the
PNG files it names) on the machine that builds the pair. The repository keeps the table (one row per item: the choice, src_ids
= the kit sprites it takes as digests (the first 12 hex of the sha256 of each sprite's picture files, joined by +; the script
finds a sprite by its digest, so no kit sprite name or file name is in git), size, patterns, phases, flags, the recolour recipe,
src = the first 12 hex of the sha256 of the row's source files in order, no pack name) and the sums (the sha256 of the pictures as
imported). The first import names the kit sprites in a local pick file (key,kit_ids; `table --pick FILE`), never committed.

The choice: five grounds as one item each with 3 x 3 position patterns (the kit's own variant rule (y % 3) * 3 + (x % 3) + 1, so
the nine variants keep their seamless arrangement on the map: the marble terrace, the gold meander path, the golden grass, the
olive floor, the cloud), the sky void as one item of 16 x 16 position patterns (its 256 tiles tile a 512 px block, row by row),
the three 19 piece edge sets (the cloud rim over the void, the golden grass and the olive floor over a lower ground: the planner's
12 pieces and the 7 extra ones), the 20 marble cliff pieces (2 x 2: a raised top one tile north-west of the item's tile and its
faces), and 34 props (altar, columns, statues, temple steps, four trees, lantern, urn, cloud platform, the fountain, two banners,
the light bridges and the marble bridge deck, the sun thread and its pylon, the eight sky ferrymen and the four dock bells), 12
ruined props made by code from them (RUINS: cracked, snapped and scorched columns, toppled and cracked statues, ruined temple steps,
burnt trees) and two cloud rafts put together from the kit's modular raft pieces (RAFTS: 3 x 2 and 2 x 2 cells, each one still
item of W + 2 x H + 2 tiles, since the pieces' 80 px canvases start a cell up and left of the raft and end 16 px past it). Left
out: the sky horizon (a backdrop band three rows high, not a tile), the temple (a 10 x 8 tile canvas) and the colossus (951 x 764
px, off the 32 px grid).

What is kept: every picture as drawn, the canvas anchored at its bottom right like the engine, the 8 frames of the 18 animated
sprites (the kit plays them at 140 ms, we at 100 ms a phase, the house timing of the O887 craft bar). The house rules: alpha 0, 144 or 255 only (the kit's soft levels: under 64 cleared, under 192 to 144, the rest
255; the colour of a cleared pixel cleared), a lone opaque pixel inside the canvas dropped, no mesh, loops close.

The recolour (the kit is bright gold and cream, the marble's mean brightness 224 of 255; our sky is the ruined heaven of O857): per
row a recipe, kept in the table, of up to three pixel classes and a ramp each. A pixel is `gold` when its hue is 25-65 degrees,
saturation 0.30+ and value 0.25+, `hue` when its saturation is 0.30+ otherwise, else `base`. A class's ramp is the colours of
named ramps of gen_ruined_heaven.PALETTES (the themes of style_palettes.json), sorted by luma; the pixel's source luma in the
window lo-hi maps to the ramp position olo-ohi, and the pixel takes that colour. So the shading structure stays (luminance remap)
and the ramps carry the hue shift (cool dark steps, warmer light steps); every colour is a colour of our palettes. A class the
recipe does not name falls to `base`. RECIPES below; `check` holds the table to them.

The craft bar of O887 (docs/SPRITE_CRAFT.md, craft_check.py): the stone ramp runs from cool saturated shadows (rime.abyss) to warm
lights (blood.marble), and the grounds, edges, cliffs and rafts get the treatment grain (texture in 2 px clumps of the next shade,
GRAIN below), since the kit's smooth floors read flat after a recolour. Every row passes craft_check by its kind (ground, border,
wall for the cliffs, light for the altar and the lantern, decor_multi for the rest).

Kinds: ground (group 1, walkable), void (a ground that blocks), border (ONTOP, top order 1), solid (notwalkable, blockpath: the
cliffs and the standing props) and flat (walkable: the bridges, the sun thread).
Ids: the rows appended to pair 103 (46,231 items) at client ids 46232.., server id = client id + 4000. The table's otb flags carry
no FLAG_ANIMATION: the animated rows are listed in server/data/items/item_wire_skykit.csv (`wire`), which the installer applies and
the install step `skykitwire` (install_idle_loops.py --gate PAIR_SKY_KIT) follows; check_item_wire.py --skykit holds it.
Server step: server/tools/install_sky_kit.py (install_all step `skykit`, behind client_pair.PAIR_SKY_KIT = 104); the area
generator: areagen_config.lua `skykit` (theme sky_isle); the map editor brushes: gen_editor_brushes.py. Needs numpy and Pillow.
"""
import colorsys
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'sky_kit.csv')
SUMS = os.path.join(ART, 'sky_kit.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_sky_kit_ids.lua')
WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_skykit.csv')

PAIR = 104                    # client_pair.PAIR_SKY_KIT
PAIR103_DAT_MD5 = '68d1875ac8441436e7c5dea75e26ac1c'   # pair 103: pair 102 + the library nature (O880)
EXPECT_ITEMS = 46231          # the items of pair 103
FIRST = 46232
SERVER_OFFSET = 4000
CELL = 32
KIT_MS = 140                  # the kit's own animation timing
MS = 100                      # the house timing of a phase (O887 craft bar: 100 ms for nearly every kind)
LIGHT_LEVEL = 2
LOOP_SLACK = 1.5

SOLID, MISSILE, PATH, ONTOP, ANIM = 1, 2, 4, 1 << 13, 1 << 24
KINDS = ('ground', 'void', 'border', 'solid', 'flat')
GROUPS = ('ground', 'border', 'cliff', 'decor')
LIP = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
# the border pieces past the planner's 12: the higher ground on two, three or four sides (in_ns = north and south)
EXTRA = ('in_ns', 'in_ew', 'in_new', 'in_sew', 'in_nse', 'in_nsw', 'in_nsew')
FIELDS = ['key', 'group', 'kind', 'family', 'piece', 'src_ids', 'client_id', 'server_id', 'name', 'w', 'h', 'px', 'py',
          'phases', 'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color', 'recolour',
          'treat', 'src']

# ------------------------------------------------------------------------------------------------------------- recipes
# class=ramp+ramp@lo-hi>olo-ohi; ramps are theme.material of gen_ruined_heaven.PALETTES
ASH = 'wyrm.grey+wyrm.stone@0.30-1.00>0.05-0.62'
TARNISH = 'wyrm.gold+blood.gold@0.25-1.00>0.00-0.55'
# the stone of the cliffs and the marble props (O887 craft bar): cool saturated shadows (rime.abyss), warm lights (blood.marble)
STONE = 'rime.abyss+blood.marble@0.30-1.00>0.05-0.80'
RECIPES = {
    'marble': 'base=%s;gold=%s;hue=blood.dried@0.10-0.90' % (STONE, TARNISH),
    'terrace': 'base=rime.abyss+blood.marble@0.62-1.00>0.10-0.90;gold=%s;hue=blood.dried@0.10-0.90' % TARNISH,
    'goldpath': 'base=%s;gold=wyrm.gold+blood.gold@0.30-1.00>0.05-0.62;hue=blood.dried@0.10-0.90' % ASH,
    'grass': 'base=wyrm.grey+blight.gold@0.10-0.90>0.10-0.80;gold=blight.gold+wyrm.dirt+wyrm.grey@0.15-0.95>0.05-0.62;'
             'hue=blight.rot@0.10-0.90>0.05-0.70',
    'olive': 'base=blight.rot+wyrm.grey@0.10-0.70>0.12-0.80;gold=%s;hue=blight.rot@0.10-0.70>0.10-0.85' % TARNISH,
    'cloud': 'base=rime.cloud+rime.mist+rime.abyss@0.30-1.00>0.20-0.85;gold=%s;hue=rime.mist@0.20-1.00' % TARNISH,
    'void': 'base=rime.abyss+rime.mist@0.15-0.85>0.00-0.80;gold=rime.abyss@0.15-0.85;hue=rime.abyss+rime.mist@0.15-0.85>0.00-0.80',
    'tree': 'base=wyrm.grey+blight.grey@0.05-0.90>0.00-0.70;gold=%s;hue=blight.rot@0.05-0.90>0.00-0.75' % TARNISH,
    'golden_tree': 'base=wyrm.grey+blight.grey@0.05-0.90>0.00-0.70;gold=blight.gold+wyrm.dirt+wyrm.grey@0.15-0.95>0.05-0.70;'
                   'hue=blight.rot@0.05-0.90>0.00-0.75',
    'figure': 'base=%s;gold=%s;hue=blood.blood@0.10-0.90>0.30-1.00' % (ASH, TARNISH),
    'banner': 'base=rime.abyss+blood.marble@0.30-1.00>0.05-0.70;gold=%s;hue=blood.blood@0.10-0.90>0.40-0.70' % TARNISH,
    'light': 'base=%s;gold=wyrm.gold+blood.gold@0.25-1.00>0.10-0.80;hue=rime.mist+rime.cloud@0.10-1.00' % ASH,
}

# ------------------------------------------------------------------------------------------------------------- the choice
# grounds: (family, words, recipe); one item of 3 x 3 patterns each, the void 16 x 16
GROUNDS = [('kit_marble', 'ashen marble terrace', 'terrace'),
           ('kit_goldpath', 'tarnished meander path', 'goldpath'),
           ('kit_grass', 'withered gold grass', 'grass'),
           ('kit_olive', 'dead olive floor', 'olive'),
           ('kit_cloud', 'dusk cloud', 'cloud')]
VOID = ('kit_void', 'dusk sky void', 'void')
# edge sets: (family, set name, words, recipe)
EDGES = [('kit_cloud', 'rim', 'dusk cloud rim', 'cloud'),
         ('kit_grass', 'edge', 'withered grass edge', 'grass'),
         ('kit_olive', 'edge', 'dead olive edge', 'olive')]
CLIFFS = ['top', 'top_2', 'top_3', 's', 's_1', 's_2', 's_3', 'e', 'e_1', 'e_2', 'e_3', 'se', 'se_1', 'se_2', 'se_round',
          'in_se', 's_end_w', 'e_end_n', 'slope_s', 'slope_e']
CLIFF_WORDS = {'top': 'top a', 'top_2': 'top b', 'top_3': 'top c', 's': 'south face a', 's_1': 'south face b',
               's_2': 'south face c', 's_3': 'south face d', 'e': 'east face a', 'e_1': 'east face b', 'e_2': 'east face c',
               'e_3': 'east face d', 'se': 'outer corner a', 'se_1': 'outer corner b', 'se_2': 'outer corner c',
               'se_round': 'round corner', 'in_se': 'inner corner', 's_end_w': 'south face west end',
               'e_end_n': 'east face north end', 'slope_s': 'south slope', 'slope_e': 'east slope'}
# props: (our piece name, kind, recipe, words, light colour or 0)
PROPS = [('altar', 'solid', 'marble', 'ashen altar', 192),
         ('column_whole', 'solid', 'marble', 'ashen column', 0),
         ('column_broken', 'solid', 'marble', 'broken ashen column', 0),
         ('statue_hero', 'solid', 'figure', 'statue of a fallen hero', 0),
         ('statue_deity', 'solid', 'figure', 'statue of a forgotten deity', 0),
         ('temple_steps_h', 'solid', 'marble', 'temple steps east-west', 0),
         ('temple_steps_v', 'solid', 'marble', 'temple steps north-south', 0),
         ('olive_tree', 'solid', 'tree', 'dead olive tree', 0),
         ('laurel_tree', 'solid', 'tree', 'withered laurel', 0),
         ('cypress', 'solid', 'tree', 'withered cypress', 0),
         ('sacred_tree', 'solid', 'golden_tree', 'tarnished sacred tree', 0),
         ('lantern', 'solid', 'light', 'dusk lantern', 206),
         ('urn', 'solid', 'marble', 'tarnished urn', 0),
         ('cloud_platform', 'solid', 'cloud', 'cloud platform', 0),
         ('fountain', 'solid', 'marble', 'tarnished fountain', 0),
         ('banner_s', 'solid', 'banner', 'blood banner south', 0),
         ('banner_e', 'solid', 'banner', 'blood banner east', 0),
         ('light_bridge_h', 'flat', 'light', 'bridge of dusk light east-west', 206),
         ('light_bridge_v', 'flat', 'light', 'bridge of dusk light north-south', 206),
         ('bridge_deck_h', 'flat', 'marble', 'ashen bridge deck', 0),
         ('dusk_thread_h', 'flat', 'light', 'dusk thread', 206),
         ('thread_pylon_h', 'solid', 'marble', 'thread pylon', 0)] + \
        [('ferryman_%s_%s' % ({'pull': 'haul', 'oar': 'row'}[m], f), 'solid', 'figure', 'sky ferryman %s %s' % ({'pull': 'hauling', 'oar': 'rowing'}[m],
                                                                                 {'e': 'east', 'w': 'west', 's': 'south',
                                                                                  'n': 'north'}[f]), 0)
         for m in ('pull', 'oar') for f in ('e', 'w', 's', 'n')] + \
        [('dock_bell_%s' % f, 'solid', 'marble', 'dock bell %s' % {'e': 'east', 's': 'south', 'w': 'west', 'n': 'north'}[f], 0)
         for f in ('e', 's', 'w', 'n')]

# ruined variants of props, made by code after the recolour: (key, source prop, kind, recipe, words, treatment). Treatments, applied in
# order: crack:SEED:N (N dark crack lines, random walks on the solid pixels, in the darkest colour of the base ramp), cut:F:SEED
# (the top F of the figure broken off along a jagged line, the new edge shaded), topple (the figure turned a quarter clockwise,
# lying on its side, anchored at the bottom right again), scorch:SEED:P (a share P of the picture under soot: a smooth seeded
# noise field, the pixels under it in the soot ramp SOOT by their brightness)
RUINS = [('column_cracked', 'column_whole', 'solid', 'marble', 'cracked ashen column', 'crack:11:5'),
         ('column_snapped', 'column_whole', 'solid', 'marble', 'snapped ashen column', 'cut:0.50:3;crack:12:3'),
         ('column_scorched', 'column_broken', 'solid', 'marble', 'scorched column stump', 'scorch:13:0.45;crack:14:2'),
         ('statue_hero_toppled', 'statue_hero', 'solid', 'figure', 'toppled hero statue', 'topple;crack:15:4'),
         ('statue_deity_toppled', 'statue_deity', 'solid', 'figure', 'toppled deity statue', 'topple;crack:16:4;scorch:17:0.25'),
         ('statue_deity_cracked', 'statue_deity', 'solid', 'figure', 'cracked deity statue', 'crack:18:6;scorch:19:0.20'),
         ('temple_steps_h_ruin', 'temple_steps_h', 'solid', 'marble', 'ruined temple steps east-west', 'crack:20:7;scorch:21:0.30'),
         ('temple_steps_v_ruin', 'temple_steps_v', 'solid', 'marble', 'ruined temple steps north-south',
          'crack:22:7;scorch:23:0.30'),
         ('olive_tree_burnt', 'olive_tree', 'solid', 'tree', 'burnt olive tree', 'scorch:24:0.70'),
         ('laurel_tree_burnt', 'laurel_tree', 'solid', 'tree', 'burnt laurel', 'scorch:25:0.45'),
         ('cypress_burnt', 'cypress', 'solid', 'tree', 'burnt cypress', 'scorch:26:0.65'),
         ('sacred_tree_burnt', 'sacred_tree', 'solid', 'golden_tree', 'charred sacred tree', 'scorch:27:0.60')]
SOOT = 'wyrm.grey+blight.grey@0.00-1.00>0.00-0.40'
# texture in 2 px clumps on the grounds, edges and cliffs (O887 craft bar: the kit's smooth floors read flat after the recolour):
# grain:SEED:P, a share P of the base ramp's pixels in 2 x 2 cells one shade down or up, on a torus so a ground still wraps
GRAIN = 'grain:%d:%.2f'
# cloud rafts put together from the kit's modular pieces (class by the raft neighbours, variant by the env rule): (key, cells W,
# cells H, words). One still item of (W + 2) x (H + 2) tiles: the pieces' 80 px canvases start one cell up and left of the raft
# and end 16 px past it, so the item stands on the tile one step south-east of the raft's last cell (W, H from its first cell).
RAFTS = [('cloud_raft_3x2', 3, 2, 'drifting cloud raft'), ('cloud_raft_2x2', 2, 2, 'small cloud raft')]
# lips for the two kit grounds that have no edge set in the kit (owner 2026-12-06: every ground contact carries a set, in the
# colour of its ground): (family, the O857 border whose shapes it takes, words). The 12 pieces keep gen_ruined_heaven.border's
# shape (its alpha mask, edge wobble and light / shade), each pixel recoloured by its brightness rank to a ramp of LIP_STEPS
# colours taken from the kit ground's own recoloured tile (its brightness histogram: shadow to light, the O887 hue-shifted ramp
# of the ground's recipe), the outline pixels the darkest step. The ground's 9 kit sprites are the row's src_ids (it reads
# them through --src like the ground), treatment lip:SHAPE:PIECE. Appended after the rafts, so every earlier id stays.
SHAPED = [('kit_cloud', 'sky_cloud', 'dusk cloud lip'), ('kit_goldpath', 'sky_marble', 'tarnished path lip')]
LIP_STEPS = 6
LIP_DELTA_E = 6.0     # a lip piece's mean colour (opaque pixels) against its ground tile's mean, CIE76


def choices():
    """the chosen items in table order: dicts of key, group, kind, family, piece, name, recipe, light, treat, px, py, cells (the
    kit sprites a row needs: 9 for a ground, 256 for the void, W x H for a raft, else 1). Which kit sprites a row takes is not
    here: the table's src_ids hold their digests (sprite_digest), filled from a local pick file at the first import."""
    out = []

    def add(**k):
        out.append(dict(k, recolour=RECIPES[k.pop('recipe_name')], light=k.get('light', 0), treat=k.get('treat', ''),
                        cells=k.get('cells', 1)))
    for k, (fam, words, rec) in enumerate(GROUNDS):
        add(key=fam, group='ground', kind='ground', family=fam, piece='ground', cells=9,
            name='sky isle %s' % words, recipe_name=rec, px=3, py=3, treat=GRAIN % (31 + k, 0.40))
    fam, words, rec = VOID
    add(key=fam, group='ground', kind='void', family=fam, piece='ground', cells=256,
        name='sky isle %s' % words, recipe_name=rec, px=16, py=16, treat=GRAIN % (37, 0.40))
    for k, (fam, bset, words, rec) in enumerate(EDGES):
        tr = GRAIN % (38 + k, 0.40)
        for nm in LIP:
            add(key='%s_%s_%s' % (fam, bset, nm), group='border', kind='border', family=fam, piece='%s_%s' % (bset, nm),
                name='sky isle %s %s' % (words, nm), recipe_name=rec, px=1, py=1, treat=tr)
        for nm in EXTRA:
            add(key='%s_%s_x%s' % (fam, bset, nm[3:]), group='border', kind='border', family=fam,
                piece='%s_x%s' % (bset, nm[3:]),
                name='sky isle %s %s' % (words, nm.replace('_', ' ')), recipe_name=rec, px=1, py=1, treat=tr)
    for c in CLIFFS:
        add(key='kit_cliff_%s' % c, group='cliff', kind='solid', family='kit_cliff', piece=c,
            name='sky isle ashen cliff %s' % CLIFF_WORDS[c], recipe_name='marble', px=1, py=1, treat=GRAIN % (41, 0.40))
    for kid, kind, rec, words, light in PROPS:
        add(key='kit_%s' % kid, group='decor', kind=kind, family='kit_decor', piece=kid,
            name='sky isle %s' % words, recipe_name=rec, px=1, py=1, light=light)
    for key, kid, kind, rec, words, tr in RUINS:
        add(key='kit_%s' % key, group='decor', kind=kind, family='kit_ruin', piece=key, source='kit_%s' % kid,
            name='sky isle %s' % words, recipe_name=rec, px=1, py=1, treat=tr)
    for key, w, h, words in RAFTS:
        add(key='kit_%s' % key, group='decor', kind='solid', family='kit_raft', piece=key, cells=w * h,
            name='sky isle %s' % words, recipe_name='cloud', px=1, py=1, treat=GRAIN % (43, 0.40))
    for fam, shape, words in SHAPED:
        rec = next(r for f, _w, r in GROUNDS if f == fam)
        for nm in LIP:
            add(key='%s_lip_%s' % (fam, nm), group='border', kind='border', family=fam, piece='lip_%s' % nm, source=fam,
                cells=9, name='sky isle %s %s' % (words, nm), recipe_name=rec, px=1, py=1, treat='lip:%s:%s' % (shape, nm))
    return out


def expand(src_ids):
    return src_ids.split('+')


class PackError(Exception):
    pass


# ------------------------------------------------------------------------------------------------------------- the kit
def load_catalog(src):
    path = os.path.join(src, 'catalog.json')
    if not os.path.isfile(path):
        raise PackError('no catalog.json in %s' % src)
    with open(path, encoding='utf-8') as f:
        cat = json.load(f)
    out = {}
    for s in cat['sprites']:
        out.setdefault(sprite_digest(src, s), s)
        out['id:' + s['id']] = s
    return out


def sprite_files(sp):
    """the picture files of a kit sprite in phase order"""
    return list(sp['anim_files']) if sp.get('anim_files') else [sp['file']]


def sprite_digest(src, sp):
    """a kit sprite's name in the table: the first 12 hex of the sha256 of its picture files in phase order (no kit name)"""
    return files_src(src, [sprite_files(sp)])


def read_pick(path, cat, src):
    """{key: src_ids} from a local pick file (key,kit_ids with the kit's own sprite ids joined by +; never committed): the
    first import, before the table holds the digests"""
    out = {}
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            ds = []
            for sid in r['kit_ids'].split('+'):
                sp = cat.get('id:' + sid)
                if sp is None:
                    raise PackError('%s: kit sprite %s is not in the catalog' % (r['key'], sid))
                ds.append(sprite_digest(src, sp))
            out[r['key']] = '+'.join(ds)
    return out


def row_files(cat, row):
    """[[files of phase 0..] per source sprite] of a row"""
    out = []
    for sid in expand(row['src_ids']):
        if sid not in cat:
            raise PackError('%s: no kit sprite has the digest %s' % (row['key'], sid))
        out.append(sprite_files(cat[sid]))
    return out


def files_src(src, files):
    h = hashlib.sha256()
    for group in files:
        for rel in group:
            with open(os.path.join(src, rel), 'rb') as f:
                h.update(f.read())
    return h.hexdigest()[:12]


def snap_alpha(a):
    """alpha 0 / 144 / 255 (under 64 cleared, under 192 to 144), no colour under a cleared pixel, a lone opaque pixel inside
    the canvas (no neighbour of 8, not on the canvas edge) dropped"""
    a = np.array(a, dtype=np.uint8, copy=True)
    al = a[..., 3]
    out = np.where(al < 64, 0, np.where(al < 192, 144, 255)).astype(np.uint8)
    a[..., 3] = out
    a[out == 0] = 0
    on = out > 0
    p = np.pad(on, 1)
    nb = sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
             for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0))
    lone = on & (nb == 0)
    lone[0, :] = lone[-1, :] = False
    lone[:, 0] = lone[:, -1] = False
    a[lone] = 0
    return a


# ------------------------------------------------------------------------------------------------------------- recolour
_PAL = None


def palettes():
    global _PAL
    if _PAL is None:
        import gen_ruined_heaven as RH
        _PAL = RH.PALETTES
    return _PAL


def unhex(s):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def luma(rgb):
    rgb = np.asarray(rgb, dtype=np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def parse_recipe(text):
    """{class: (ramp colours sorted by luma (n, 3), lo, hi, olo, ohi)}; raises PackError on a bad recipe"""
    out = {}
    for part in text.split(';'):
        m = re.match(r'^(base|gold|hue)=([a-z]+\.[a-z_]+(?:\+[a-z]+\.[a-z_]+)*)@([0-9.]+)-([0-9.]+)(?:>([0-9.]+)-([0-9.]+))?$',
                     part)
        if not m:
            raise PackError('recipe part %r' % part)
        cols = set()
        for name in m.group(2).split('+'):
            theme, mat = name.split('.')
            pal = palettes().get(theme)
            if pal is None or mat not in pal['ramps']:
                raise PackError('recipe ramp %r is not a ramp of gen_ruined_heaven.PALETTES' % name)
            cols.update(unhex(h) for h in pal['ramps'][mat])
        ramp = np.array(sorted(cols, key=lambda c: (luma(c), c)), np.uint8)
        lo, hi = float(m.group(3)), float(m.group(4))
        olo, ohi = (float(m.group(5)), float(m.group(6))) if m.group(5) else (0.0, 1.0)
        if not (0 <= lo < hi <= 1 and 0 <= olo < ohi <= 1):
            raise PackError('recipe part %r: windows within 0-1, low under high' % part)
        if m.group(1) in out:
            raise PackError('recipe class %s twice' % m.group(1))
        out[m.group(1)] = (ramp, lo, hi, olo, ohi)
    if 'base' not in out:
        raise PackError('a recipe needs a base class')
    return out


def classes(rgb):
    """0 base, 1 gold, 2 hue for every pixel of rgb (..., 3)"""
    c = rgb.astype(np.float64) / 255.0
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    sat = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    dd = np.maximum(d, 1e-9)
    h = np.where(mx == r, (60 * (g - b) / dd) % 360, np.where(mx == g, 60 * (b - r) / dd + 120, 60 * (r - g) / dd + 240))
    sat_ok = sat >= 0.30
    gold = sat_ok & (h >= 25) & (h < 65) & (mx >= 0.25)
    return np.where(gold, 1, np.where(sat_ok, 2, 0))


def recolour(a, recipe):
    """the RGBA picture a (alpha already snapped) in the colours of the recipe"""
    rec = parse_recipe(recipe) if isinstance(recipe, str) else recipe
    out = a.copy()
    on = a[..., 3] > 0
    if not on.any():
        return out
    rgb = a[..., :3]
    cls = classes(rgb)
    Y = luma(rgb) / 255.0
    for k, name in enumerate(('base', 'gold', 'hue')):
        m = on & (cls == k)
        if not m.any():
            continue
        ramp, lo, hi, olo, ohi = rec.get(name, rec['base'])
        t = np.clip((Y[m] - lo) / (hi - lo), 0, 1)
        n = len(ramp)
        idx = np.rint((olo + t * (ohi - olo)) * (n - 1)).astype(np.int64)
        out[..., :3][m] = ramp[idx]
    return out


# ------------------------------------------------------------------------------------------------------------- pictures
def read_png(src, rel):
    with Image.open(os.path.join(src, rel)) as im:
        return np.asarray(im.convert('RGBA'))


def place(img, w, h):
    """the kit picture on a canvas of w x h tiles, anchored at its bottom right (the engine's anchor)"""
    out = np.zeros((h * CELL, w * CELL, 4), np.uint8)
    ih, iw = img.shape[:2]
    out[h * CELL - ih:, w * CELL - iw:] = img
    return out


def row_frames(src, cat, row, before=False):
    """{(pattern x, pattern y, phase): picture} of a row as imported (before: alpha snapped, not recoloured)"""
    if (row.get('treat') or '').startswith('lip:'):
        return lip_frames(src, cat, row, before)
    files = row_files(cat, row)
    px, py = int(row['px']), int(row['py'])
    w, h = int(row['w']), int(row['h'])
    rec = None if before else parse_recipe(row['recolour'])
    raft = raft_size(row)
    if raft:
        a = np.zeros((h * CELL, w * CELL, 4), np.uint8)
        for k, group in enumerate(files):
            x, y = k % raft[0], k // raft[0]
            img = read_png(src, group[0])
            reg = a[y * CELL:y * CELL + img.shape[0], x * CELL:x * CELL + img.shape[1]]
            reg[img[..., 3] > 0] = img[img[..., 3] > 0]
        a = snap_alpha(a)
        return {(0, 0, 0): a if before else treat(recolour(a, rec), row.get('treat', ''), rec)}
    out = {}
    for k, group in enumerate(files):
        x, y = k % px, k // px
        for f, rel in enumerate(group):
            a = snap_alpha(place(read_png(src, rel), w, h))
            out[(x, y, f)] = a if before else treat(recolour(a, rec), row.get('treat', ''), rec)
    return out


def lip_of(row):
    """(O857 shape family, piece) of a lip row, else None"""
    t = row.get('treat') or ''
    return tuple(t.split(':')[1:3]) if t.startswith('lip:') else None


def ground_frames(src, cat, row):
    """the recoloured frames of the kit ground a lip row borders (its src_ids are the ground's)"""
    g = next(c for c in choices() if c['key'] == row['family'])
    return row_frames(src, cat, dict(row, px=3, py=3, w=1, h=1, recolour=g['recolour'], treat=g['treat']))


def lip_ramp(frames):
    """LIP_STEPS colours of the ground, shadow to light: the colour at the middle of each brightness band of its pixels"""
    px = np.concatenate([a[a[..., 3] == 255][:, :3] for a in frames.values()])
    order = np.argsort(luma(px), kind='stable')
    n = len(order)
    return np.array([px[order[min(n - 1, int((k + 0.5) * n / LIP_STEPS))]] for k in range(LIP_STEPS)], np.uint8)


def lip_picture(shape, piece, ramp):
    """an O857 border piece's shape in the ramp: brightness rank (the outline lowest) -> step, so the piece holds the
    ground's own brightness share per step and its mean; hard alpha"""
    import gen_ruined_heaven as RH
    cv = RH.border(shape, piece)
    img = cv.render()
    on = img[..., 3] > 0
    Y = np.where(cv.dark, -1.0, luma(img[..., :3]))[on]      # the outline ranks darkest
    rank = np.argsort(np.argsort(Y, kind='stable'), kind='stable')
    out = np.zeros_like(img)
    out[..., :3][on] = ramp[np.minimum(LIP_STEPS - 1, rank * LIP_STEPS // max(1, len(Y)))]
    out[..., 3] = np.where(on, 255, 0)
    return snap_alpha(out)


def lip_frames(src, cat, row, before=False):
    shape, piece = lip_of(row)
    gf = ground_frames(src, cat, row)
    return {(0, 0, 0): lip_picture(shape, piece, lip_ramp(gf))}


def lab_mean(pics):
    """the CIE Lab of the mean colour of the opaque pixels of some pictures"""
    px = np.concatenate([a[a[..., 3] == 255][:, :3] for a in pics]).astype(np.float64) / 255.0
    c = np.where(px > 0.04045, ((px + 0.055) / 1.055) ** 2.4, px / 12.92).mean(0)
    xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]) @ c
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116.0)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def lip_delta_e(lip, ground):
    """CIE76 distance of a lip piece's mean colour from its ground tile's mean"""
    return float(np.linalg.norm(lab_mean(list(lip.values())) - lab_mean(list(ground.values()))))


def raft_size(row):
    m = re.match(r'^cloud_raft_(\d)x(\d)$', row['piece']) if row.get('family') == 'kit_raft' else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_treat(text):
    """[(op, args)] of a treatment text; PackError on a bad one"""
    out = []
    for part in [p for p in text.split(';') if p]:
        op, *args = part.split(':')
        if op == 'lip':
            if len(args) != 2 or args[0] not in [sh for _f, sh, _w in SHAPED] or args[1] not in LIP:
                raise PackError('treatment %r' % part)
            out.append((op, args))
            continue
        want = {'crack': 2, 'cut': 2, 'topple': 0, 'scorch': 2, 'grain': 2}.get(op)
        if want is None or len(args) != want:
            raise PackError('treatment %r' % part)
        try:
            vals = [float(v) for v in args]
        except ValueError:
            raise PackError('treatment %r' % part)
        if (op == 'cut' and not 0.1 <= vals[0] <= 0.8) or (op == 'scorch' and not 0.05 <= vals[1] <= 0.9) or \
                (op == 'crack' and not 1 <= vals[1] <= 12) or (op == 'grain' and not 0.05 <= vals[1] <= 0.6):
            raise PackError('treatment %r out of range' % part)
        out.append((op, vals))
    return out


def _ramp_colour(rec, name, pos):
    ramp = rec.get(name, rec['base'])[0]
    return ramp[int(round(pos * (len(ramp) - 1)))]


def treat(a, text, rec):
    """the ruin treatments of a recoloured picture (alpha 0 / 144 / 255 kept, every colour a palette colour)"""
    if not text:
        return a
    a = a.copy()
    for op, v in parse_treat(text):
        if op == 'lip':
            continue
        solid = a[..., 3] == 255
        if op == 'crack':
            rng = np.random.RandomState(int(v[0]))
            dark = _ramp_colour(rec, 'base', 0.0)
            ys, xs = np.nonzero(solid)
            if not len(ys):
                continue
            for _n in range(int(v[1])):
                i = rng.randint(len(ys))
                y, x = int(ys[i]), int(xs[i])
                for _s in range(rng.randint(6, 15)):
                    if 0 <= y < a.shape[0] and 0 <= x < a.shape[1] and solid[y, x]:
                        a[y, x, :3] = dark
                    y += (0, 1, 1)[rng.randint(3)]
                    x += rng.randint(-1, 2)
        elif op == 'cut':
            rng = np.random.RandomState(int(v[1]))
            rows = np.nonzero((a[..., 3] > 0).any(axis=1))[0]
            if not len(rows):
                continue
            top, bot = int(rows[0]), int(rows[-1])
            line = top + int(round(v[0] * (bot - top)))
            jag = np.cumsum(rng.randint(-1, 2, a.shape[1])).clip(-3, 3)
            edge = _ramp_colour(rec, 'base', 0.15)
            for x in range(a.shape[1]):
                a[:max(0, line + int(jag[x])), x] = 0
                col = np.nonzero(a[:, x, 3] == 255)[0]
                if len(col):
                    a[col[0], x, :3] = edge
        elif op == 'topple':
            ys, xs = np.nonzero(a[..., 3] > 0)
            if not len(ys):
                continue
            rot = np.rot90(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], k=-1)
            if rot.shape[0] > a.shape[0] or rot.shape[1] > a.shape[1]:
                raise PackError('topple: the turned figure does not fit its canvas')
            a = np.zeros_like(a)
            a[a.shape[0] - rot.shape[0]:, a.shape[1] - rot.shape[1]:] = rot
        elif op == 'grain':
            # texture in 2 px clumps (O887 craft bar): a share P of the base ramp's pixels, in 2 x 2 cells of a seeded field,
            # takes the next shade down (cells of the lower half) or up (the upper half); the field is per tile and pixel-sized
            # (no frame at the edge), so a ground still wraps; its seed also reads the picture, so the variants of a ground
            # do not repeat one field
            rng = np.random.RandomState(int(v[0]) * 1000 + int(a[..., :3].astype(np.int64).sum() % 997))
            ramp = rec['base'][0]
            pos = {tuple(int(x) for x in c): k for k, c in enumerate(ramp)}
            h, w = a.shape[:2]
            cells = rng.rand((h + 1) // 2, (w + 1) // 2)
            pick = np.kron(cells, np.ones((2, 2)))[:h, :w]
            ys, xs = np.nonzero((a[..., 3] == 255) & (pick < v[1]))
            for y, x in zip(ys.tolist(), xs.tolist()):
                k = pos.get(tuple(int(c) for c in a[y, x, :3]))
                if k is None:
                    continue
                k2 = k - 1 if pick[y, x] < v[1] / 2 else k + 1
                if 0 <= k2 < len(ramp):
                    a[y, x, :3] = ramp[k2]
        elif op == 'scorch':
            rng = np.random.RandomState(int(v[0]))
            h, w = a.shape[:2]
            n = np.kron(rng.rand(h // 4 + 2, w // 4 + 2), np.ones((4, 4)))[:h, :w]
            k = np.ones(5) / 5.0
            n = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 1, n)
            n = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 0, n)
            on = a[..., 3] > 0
            if not on.any():
                continue
            m = on & (n >= np.quantile(n[on], 1.0 - v[1]))
            ramp, lo, hi, olo, ohi = parse_recipe('base=' + SOOT)['base']
            t = np.clip((luma(a[..., :3])[m] / 255.0 - lo) / (hi - lo), 0, 1)
            a[..., :3][m] = ramp[np.rint((olo + t * (ohi - olo)) * (len(ramp) - 1)).astype(np.int64)]
    return snap_alpha(a)


def digest(frames):
    keys = sorted(frames, key=lambda k: (k[2], k[1], k[0]))
    a = np.ascontiguousarray(np.stack([frames[k] for k in keys]))
    return hashlib.sha256(a.tobytes() + repr(a.shape).encode()).hexdigest()


def mesh(a):
    rows = (a[..., 3] > 0).any(axis=1)
    idx = np.nonzero(rows)[0]
    if len(idx) < 5:
        return False
    r = rows[idx[0]:idx[-1] + 1]
    gaps = sum(1 for i in range(1, len(r) - 1) if not r[i] and r[i - 1] and r[i + 1])
    return gaps >= max(3, 0.3 * len(r))


def loop_jump(frames, px, py, ph):
    def d(a, b):
        return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
    if ph < 2:
        return 0.0, 0.0
    steps, jump = [], 0.0
    for y in range(py):
        for x in range(px):
            for f in range(ph - 1):
                steps.append(d(frames[(x, y, f)], frames[(x, y, f + 1)]))
            jump = max(jump, d(frames[(x, y, ph - 1)], frames[(x, y, 0)]))
    return jump, max(steps)


def picture_problems(frames, row):
    out = []
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    px, py, ph = int(row['px']), int(row['py']), int(row['phases'])
    if len(frames) != px * py * ph:
        return ['%d pictures, want %d' % (len(frames), px * py * ph)]
    for k, a in sorted(frames.items()):
        if a.shape != (h, w, 4):
            out.append('picture %s is %s, want %dx%d' % (k, a.shape[:2], w, h))
        elif not (a[..., 3] > 0).any():
            out.append('picture %s is empty' % (k,))
        elif not set(np.unique(a[..., 3]).tolist()) <= {0, 144, 255}:
            out.append('picture %s has an alpha other than 0 / 144 / 255' % (k,))
        elif mesh(a):
            out.append('picture %s is drawn with every second row empty' % (k,))
        elif row['kind'] in ('ground', 'void') and not (a[..., 3] == 255).all():
            out.append('picture %s: a ground is opaque' % (k,))
    if not out:
        jump, step = loop_jump(frames, px, py, ph)
        if jump > LOOP_SLACK * step + 4:
            out.append('the loop does not close (last to first %.1f, biggest step %.1f)' % (jump, step))
    return out


# ------------------------------------------------------------------------------------------------------------- rows
def cube(rgb):
    """the 216 colour cube index of a colour (minimap and light colours)"""
    r, g, b = (int(round(v / 51.0)) for v in rgb)
    return r * 36 + g * 6 + b


def dat_flags(kind, light, minimap):
    out = []
    if kind in ('ground', 'void'):
        out.append('ground:100')
    if kind == 'border':
        out.append('clip')
    if kind == 'void':
        out.append('notwalkable')
    out.append('notmoveable')
    if kind == 'solid':
        out += ['notwalkable', 'blockpath']
    if light:
        out.append('light:%d:%d' % (LIGHT_LEVEL, light))
    if minimap is not None:
        out.append('minimap:%d' % minimap)
    return ' '.join(out)


def otb_of(kind, flags_text):
    """(group, otb flags, top order) of a row from its kind and its dat flags; FLAG_ANIMATION comes from the wire table"""
    toks = {t.split(':')[0] for t in flags_text.split()}
    group = 1 if kind in ('ground', 'void') else 0
    f, top = 0, 0
    if kind == 'border':
        f, top = ONTOP, 1
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    return group, f, top


def rows_from_kit(src, cat, first=FIRST, src_map=None):
    rows = []
    src_map = dict(src_map or {})
    for c in choices():     # a lip row reads its ground's kit sprites
        if lip_of(c) and c['key'] not in src_map and c['source'] in src_map:
            src_map[c['key']] = src_map[c['source']]
    for k, c in enumerate(choices()):
        if c['key'] not in src_map:
            raise PackError('%s: no kit sprites named for it (the table or a --pick file)' % c['key'])
        c = dict(c, src_ids=src_map[c['key']])
        files = row_files(cat, c)
        sps = [cat[s] for s in expand(c['src_ids'])]
        sizes = {(s['w'], s['h']) for s in sps}
        if len(sizes) != 1:
            raise PackError('%s: the kit sprites differ in size' % c['key'])
        sw, sh = sizes.pop()
        w, h = -(-sw // CELL), -(-sh // CELL)
        raft = raft_size(c)
        if raft:
            w, h = raft[0] + 2, raft[1] + 2
        phases = {len(g) for g in files}
        if len(phases) != 1:
            raise PackError('%s: the kit sprites differ in phases' % c['key'])
        ph = phases.pop()
        if len(files) != c['cells']:
            raise PackError('%s: %d kit sprites, want %d' % (c['key'], len(files), c['cells']))
        if not raft and not lip_of(c) and len(files) != c['px'] * c['py']:
            raise PackError('%s: %d kit sprites for %dx%d patterns' % (c['key'], len(files), c['px'], c['py']))
        if ph > 1 and any(int(s.get('frame_ms') or KIT_MS) != KIT_MS for s in sps):
            raise PackError('%s: an animation not at the kit\'s %d ms' % (c['key'], KIT_MS))
        row = dict(c, w=w, h=h, phases=ph)
        minimap = None
        if c['kind'] in ('ground', 'void'):
            fr = row_frames(src, cat, dict(row, recolour=c['recolour']))
            mean = np.mean([a[..., :3].reshape(-1, 3).mean(0) for a in fr.values()], axis=0)
            minimap = cube(mean)
        fl = dat_flags(c['kind'], c['light'], minimap)
        grp, of, top = otb_of(c['kind'], fl)
        cid = first + k
        rows.append(dict(key=c['key'], group=c['group'], kind=c['kind'], family=c['family'], piece=c['piece'],
                         src_ids=c['src_ids'], client_id=cid, server_id=cid + SERVER_OFFSET, name=c['name'], w=w, h=h,
                         px=c['px'], py=c['py'], phases=ph, ms=MS if ph > 1 else 0, flags=fl, otb_group=grp, otb_flags=of,
                         top_order=top, speed=100 if c['kind'] in ('ground', 'void') else 0,
                         light_level=LIGHT_LEVEL if c['light'] else 0, light_color=c['light'], recolour=c['recolour'],
                         treat=c['treat'], src=files_src(src, files)))
    return rows


# ------------------------------------------------------------------------------------------------------------- the table
def read_table(path=SPEC):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def read_sums(path=SUMS):
    out = []
    with open(path, encoding='utf-8') as f:
        for ln in f:
            h, k = ln.split()
            out.append((k, h))
    return out


def spec_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([r[k] for k in FIELDS])
    return out.getvalue()


def table_errors(rows, first=FIRST, expect=None):
    errs = []
    cs = choices()
    if expect is None:
        expect = len(cs)
    if len(rows) != expect:
        errs.append('%d rows, want %d' % (len(rows), expect))
    if [int(r['client_id']) for r in rows] != list(range(first, first + len(rows))):
        errs.append('client ids are not %d.. in order' % first)
    want = [(c['key'], c['group'], c['kind'], c['family'], c['piece'], c['name'], c['recolour'], str(c['px']),
             str(c['py']), str(c['light']), c['treat']) for c in cs]
    have = [(r['key'], r['group'], r['kind'], r['family'], r['piece'], r['name'], r['recolour'], r['px'],
             r['py'], r['light_color'], r.get('treat')) for r in rows]
    by_key = {r['key']: r for r in rows}
    for c in cs:
        r = by_key.get(c['key'])
        if r is None:
            continue
        parts = r['src_ids'].split('+')
        if len(parts) != c['cells'] or not all(re.match(r'^[0-9a-f]{12}$', p) for p in parts):
            errs.append('%s: src_ids are %d digests of 12 hex joined by + (kit sprite digests, no kit name)' % (c['key'], c['cells']))
        if c.get('source') and by_key.get(c['source'], {}).get('src_ids') != r['src_ids']:
            errs.append('%s: a ruin takes the kit sprite of its prop %s' % (c['key'], c['source']))
    if have != want:
        errs.append('the rows are not the choice and recipes of the script in its order (run table --src DIR --write)')
    if len({r['name'] for r in rows}) != len(rows) or len({r['key'] for r in rows}) != len(rows):
        errs.append('a key or a name repeats')
    for r in rows:
        k = r['key']
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS or r['group'] not in GROUPS:
            errs.append('%s: kind %r, group %r' % (k, r['kind'], r['group']))
            continue
        try:
            parse_recipe(r['recolour'])
            parse_treat(r.get('treat') or '')
        except PackError as e:
            errs.append('%s: %s' % (k, e))
        ph = int(r['phases'])
        if ph not in (1, 8) or (int(r['ms']) == MS) != (ph > 1) or (ph == 1 and int(r['ms'])):
            errs.append('%s: one phase, or eight at %d ms' % (k, MS))
        names = [t.split(':')[0] for t in r['flags'].split()]
        if len(set(names)) != len(names):
            errs.append('%s: a flag twice' % k)
        ground = r['kind'] in ('ground', 'void')
        if ground != (names[:1] == ['ground']) or ground != ('minimap' in names) or ground != (int(r['speed']) == 100):
            errs.append('%s: a ground and only a ground has ground:100, speed 100 and a minimap colour' % k)
        if ('notwalkable' in names) != (r['kind'] in ('void', 'solid')):
            errs.append('%s: only the void and solid pieces block' % k)
        if otb_of(r['kind'], r['flags']) != (int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])):
            errs.append('%s: otb group, flags and top order do not follow the kind and the flags' % k)
        if int(r['otb_flags']) & ANIM:
            errs.append('%s: FLAG_ANIMATION comes from item_wire_skykit.csv, not from the table' % k)
        lt = [t for t in r['flags'].split() if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%s:%s' % (r['light_level'], r['light_color']) if int(r['light_level']) else ''):
            errs.append('%s: the light columns are the light flag' % k)
        w, h, px, py = (int(r[x]) for x in ('w', 'h', 'px', 'py'))
        raft = raft_size(r)
        if (raft and (w, h) != (raft[0] + 2, raft[1] + 2)) or (not raft and not (1 <= w <= 4 and 1 <= h <= 4)):
            errs.append('%s: size %dx%d (a raft of W x H cells is W + 2 x H + 2, else 1-4 tiles)' % (k, w, h))
        if raft and int(r['phases']) != 1:
            errs.append('%s: a raft is one still picture' % k)
        if (ground or r['kind'] == 'border') and (w, h) != (1, 1):
            errs.append('%s: a floor or border piece is one tile' % k)
        if (px, py) != ((16, 16) if r['kind'] == 'void' else (3, 3) if ground else (1, 1)):
            errs.append('%s: patterns %dx%d (grounds 3x3, the void 16x16, else 1x1)' % (k, px, py))
        if r['group'] == 'cliff' and (w, h) != (2, 2):
            errs.append('%s: a cliff piece is 2x2' % k)
        if not r['name'].startswith('sky isle ') or r['name'] != r['name'].lower() or '"' in r['name']:
            errs.append('%s: the name starts with "sky isle ", lower case' % k)
        if not re.match(r'^[0-9a-f]{12}$', r['src']):
            errs.append('%s: src is 12 hex' % k)
    return errs


# ------------------------------------------------------------------------------------------------------------- generated files
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_sky_kit.py ids from client/tools/sprites/art_import/sky_kit.csv. Do not',
             '-- edit. The sky island kit recoloured to the ruined heaven, client pair 104 (O885): key -> server id (client id +',
             '-- 4000), canvas w x h tiles, group (ground / border / cliff / decor), family (kit_*), piece, walk (false: the item',
             '-- blocks its tile), lit (it carries a light), phases. Read by server/tests/areagen_skykit_test.lua against',
             '-- areagen_config.lua `skykit`. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % int(rows[0]['server_id']), 'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % int(r['server_id']), 'w = %d' % int(r['w']), 'h = %d' % int(r['h']), 'group = "%s"' % r['group'],
                 'family = "%s"' % r['family'], 'piece = "%s"' % r['piece']]
        if r['kind'] in ('void', 'solid'):
            parts.append('walk = false')
        if int(r['light_level']):
            parts.append('lit = true')
        if int(r['phases']) > 1:
            parts.append('phases = %d' % int(r['phases']))
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def wire_text(rows):
    """server/data/items/item_wire_skykit.csv: server, client, animation 1, no group, for every row of more than one phase"""
    lines = ['server,client,animation,group']
    for r in rows:
        if int(r['phases']) > 1:
            lines.append('%d,%d,1,' % (int(r['server_id']), int(r['client_id'])))
    return '\n'.join(lines) + '\n'


def _stale(path, text):
    cur = open(path, encoding='utf-8', newline='').read() if os.path.exists(path) else ''
    return cur != text


# ------------------------------------------------------------------------------------------------------------- commands
def kit_rows_problems(src, rows, sums, first=FIRST):
    errs = []
    cat = load_catalog(src)
    want = rows_from_kit(src, cat, first, {r['key']: r['src_ids'] for r in rows})
    if [[str(r[k]) for k in FIELDS] for r in want] != [[r[k] for k in FIELDS] for r in rows]:
        errs.append('the table is not the table of the kit (run gen_sky_kit.py table --src DIR --write)')
    hs = dict(sums)
    for r in rows:
        fr = row_frames(src, cat, r)
        errs += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
        if lip_of(r):
            de = lip_delta_e(fr, ground_frames(src, cat, r))
            if de > LIP_DELTA_E:
                errs.append('%s: mean colour %.1f delta E from its ground (at most %.1f)' % (r['key'], de, LIP_DELTA_E))
        if hs.get(r['key']) != digest(fr):
            errs.append('%s: the pictures differ from the sums' % r['key'])
    return errs


def check(src=None, quiet=False, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE, first=FIRST, expect=None):
    say = (lambda *a: None) if quiet else print
    errs = []
    rows = read_table(spec) if os.path.exists(spec) else []
    errs += table_errors(rows, first, expect)
    have = read_sums(sums) if os.path.exists(sums) else []
    if [k for k, _h in have] != [r['key'] for r in rows]:
        errs.append('sky_kit.sums names the keys of the table in its order')
    if ids is not None and rows and _stale(ids, ids_text(rows)):
        errs.append('%s is stale (run gen_sky_kit.py ids)' % os.path.relpath(ids, ROOT))
    if wire is not None and rows and _stale(wire, wire_text(rows)):
        errs.append('%s is stale (run gen_sky_kit.py wire)' % os.path.relpath(wire, ROOT))
    if src and rows:
        try:
            errs += kit_rows_problems(src, rows, have, first)
        except PackError as e:
            errs.append(str(e))
    for e in errs:
        print('FAIL', e)
    say('sky kit: %d items%s, %s' % (len(rows), ' (kit read)' if src else '', 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(src, write, spec=SPEC, sums=SUMS, first=FIRST, pick=None):
    cat = load_catalog(src)
    if pick:
        src_map = read_pick(pick, cat, src)
    else:
        src_map = {r['key']: r['src_ids'] for r in read_table(spec)} if os.path.exists(spec) else {}
    rows = rows_from_kit(src, cat, first, src_map)
    bad, lines = [], []
    for r in rows:
        fr = row_frames(src, cat, r)
        bad += ['%s: %s' % (r['key'], e) for e in picture_problems(fr, r)]
        lines.append('%s  %s\n' % (digest(fr), r['key']))
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if write:
        open(spec, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(sums, 'w', encoding='utf-8', newline='').write(''.join(lines))
        print('wrote %s and %s (%d items)' % (os.path.relpath(spec, ROOT), os.path.relpath(sums, ROOT), len(rows)))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


def cmd_gen(do_check, path, text, what):
    if do_check:
        if _stale(path, text):
            print('FAIL %s is stale (run gen_sky_kit.py %s)' % (os.path.relpath(path, ROOT), what))
            return 1
        print('sky kit %s: current' % what)
        return 0
    open(path, 'w', encoding='utf-8', newline='').write(text)
    print('wrote', os.path.relpath(path, ROOT))
    return 0


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def atlas_of(frames, row):
    """one row of pictures per pattern (x first), one column per phase: the layout import_art_things.item_frames reads"""
    w, h = int(row['w']) * CELL, int(row['h']) * CELL
    px, py, ph = int(row['px']), int(row['py']), int(row['phases'])
    a = np.zeros((px * py * h, ph * w, 4), np.uint8)
    for p in range(px * py):
        for f in range(ph):
            a[p * h:(p + 1) * h, f * w:(f + 1) * w] = frames[(p % px, p // px, f)]
    return a


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        px, py = int(r['px']), int(r['py'])
        extra = 'family=%s|px=%d|py=%d' % (r['family'], px, py) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'skykit/%s' % r['key'], 0, 0, r['w'], r['h'], px * py, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, src, want_md5=None, first=FIRST, expect=EXPECT_ITEMS, spec=SPEC, sums=SUMS, ids=IDS_LUA, wire=WIRE,
          expect_rows=None):
    """pair 103 + every row appended as a new item (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    want_md5 = PAIR103_DAT_MD5 if want_md5 is None else want_md5
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 103 only (%s)' % (have, want_md5))
    if check(src, quiet=True, spec=spec, sums=sums, ids=ids, wire=wire, first=first, expect=expect_rows):
        sys.exit('refused: `check --src` fails (the table, the sums or the kit are not current)')
    rows = read_table(spec)
    cat = load_catalog(src)
    work = tempfile.mkdtemp(prefix='sky_kit_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'skykit'))
        for r in rows:
            Image.fromarray(atlas_of(row_frames(src, cat, r), r), 'RGBA').save(os.path.join(work, 'skykit', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        open(things, 'w', newline='').write(things_text(rows))
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(first), '--expect-items', str(expect), '--server-offset', str(SERVER_OFFSET)]
        old_argv, old_cwd = sys.argv, os.getcwd()
        sys.argv = argv
        try:
            os.chdir(work)
            iat.main()
        finally:
            os.chdir(old_cwd)
            sys.argv = old_argv
            iat._atlas.clear()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), src, spec=spec, first=first, sums=sums)
    for b in bad:
        print('FAIL', b)
    print('sky kit: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def pair_frames(s, g, w, h, px, py, ph):
    """the pictures of a pair item put back together per (pattern x, pattern y, phase)"""
    from import_donor_things import sprite_index
    out = {}
    for f in range(ph):
        for y in range(py):
            for x in range(px):
                img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
                for hh in range(h):
                    for ww in range(w):
                        sid = g['sprites'][sprite_index(g, x, y, 0, 0, f, ww, hh)]
                        if sid:
                            y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                            img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
                out[(x, y, f)] = img
    return out


def live(dat, spr, src=None, spec=SPEC, first=FIRST, sums=SUMS, log=print, assets=None):
    """the pair holds every row at its id with its size, patterns, phases and flags, and its pictures are the ones of the sums
    file; with src also the pixels against the kit; [] = fine. Pending (no problem) while client_pair.PAIR_ASSETS is under PAIR
    and the pair has no item of this step yet."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    a = client_pair.PAIR_ASSETS if assets is None else assets
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    if a < PAIR and first not in items:
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the sky kit comes with pair %d)' % (first, a, PAIR))
        return []
    rows = read_table(spec)
    cat = load_catalog(src) if src else None
    want_sum = dict(read_sums(sums))
    bad = []
    for k, r in enumerate(rows):
        cid = first + k
        t = items.get(cid)
        if t is None or int(r['client_id']) != cid:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        w, h, px, py, ph = (int(r[x]) for x in ('w', 'h', 'px', 'py', 'phases'))
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, w, h, 1, px, py, ph):
            bad.append('%s: item %d is not one %dx%d picture of %dx%d patterns and %d phase(s)' % (r['key'], cid, w, h, px, py, ph))
            continue
        want = iat.item_flags(dict(flags=r['flags']), None)
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        got = pair_frames(s, g, w, h, px, py, ph)
        if digest(got) != want_sum.get(r['key']):
            bad.append('%s: item %d pictures differ from %s' % (r['key'], cid, os.path.basename(sums)))
        if cat is None:
            continue
        fr = row_frames(src, cat, r)
        if any(not bool((got[key] == iat.decoded(fr[key])).all()) for key in fr):
            bad.append('%s: item %d differs from the kit' % (r['key'], cid))
    return bad


def sheet(out, src, before=False, spec=SPEC, scale=2):
    """a contact sheet of every row (pattern 0, phase 0; the grounds as their 3 x 3 arrangement, the void 4 x 4 of its block) on a
    dark checker, for the eye; never committed"""
    cat = load_catalog(src)
    rows = read_table(spec)
    tiles = []
    for r in rows:
        fr = row_frames(src, cat, r, before)
        px, py = int(r['px']), int(r['py'])
        if px > 1:
            n = min(px, 4)
            a = np.zeros((n * CELL, n * CELL, 4), np.uint8)
            for y in range(n):
                for x in range(n):
                    a[y * CELL:(y + 1) * CELL, x * CELL:(x + 1) * CELL] = fr[(x, y, 0)]
        else:
            a = fr[(0, 0, 0)]
        tiles.append(a)
    cw = 4 * CELL + 8
    per = 12
    nrow = -(-len(tiles) // per)
    img = np.zeros((nrow * cw, per * cw, 3), np.uint8)
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    img[...] = np.where((((yy // 8) + (xx // 8)) % 2 == 0)[..., None], 34, 44)
    for k, a in enumerate(tiles):
        oy, ox = (k // per) * cw + 4 + (4 * CELL - a.shape[0]), (k % per) * cw + 4 + (4 * CELL - a.shape[1])
        reg = img[oy:oy + a.shape[0], ox:ox + a.shape[1]].astype(np.float64)
        al = a[..., 3:4] / 255.0
        img[oy:oy + a.shape[0], ox:ox + a.shape[1]] = (reg * (1 - al) + a[..., :3] * al).astype(np.uint8)
    Image.fromarray(img).resize((img.shape[1] * scale, img.shape[0] * scale), Image.NEAREST).save(out)
    print('wrote', out)
    return 0


def style_report(src, pair_dir=None, spec=SPEC):
    """the style report of every row as imported: alpha levels, lone pixels and specks (style_check.measure), the palette
    distance to the ruined heaven themes, the mean luma per group, and with --pair the mean luma of the pair's sky items"""
    import style_check as sc
    cat = load_catalog(src)
    rows = read_table(spec)
    pal = np.array(sorted({unhex(h) for p in palettes().values() for r in p['ramps'].values() for h in r}), np.uint8)
    by = {}
    worst = []
    for r in rows:
        fr = row_frames(src, cat, r)
        a = fr[(0, 0, 0)]
        ms = sc.measure(a)
        de, far = sc.palette_fit(a[a[..., 3] > 0][:, :3], pal)
        L = luma(a[..., :3])[a[..., 3] > 0].mean()
        bef = row_frames(src, cat, r, before=True)[(0, 0, 0)]
        Lb = luma(bef[..., :3])[bef[..., 3] > 0].mean()
        key = r['group'] if r['group'] != 'ground' else r['family']
        by.setdefault(key, []).append((Lb, L))
        worst.append((ms['isolated'] + ms['specks'], r['key'], ms['semi'], ms['isolated'], ms['specks'], de, far))
    print('%-14s %6s %6s  %s' % ('group', 'before', 'after', 'n'))
    for k, v in by.items():
        v = np.array(v)
        print('%-14s %6.0f %6.0f  %d' % (k, v[:, 0].mean(), v[:, 1].mean(), len(v)))
    worst.sort(reverse=True)
    print('palette distance (CIE76) to the ruined heaven themes: max %.2f' % max(w[5] for w in worst))
    print('most lone pixels / specks:', ', '.join('%s %d/%d' % (w[1], w[3], w[4]) for w in worst[:6]))
    if pair_dir:
        from datspr import Dat, Spr
        import import_donor_things as idt
        d, s = Dat(os.path.join(pair_dir, 'Tibia.dat')), Spr(os.path.join(pair_dir, 'Tibia.spr'))
        items = {t.id: t for t in idt.parse_dat(d.data, idt.OUR_KINDS)['item']}
        for name, ids in (('ruined heaven grounds 45264..45279', range(45264, 45280)),
                          ('library heaven grounds 45379..45394', range(45379, 45395))):
            Ls = []
            for cid in ids:
                g = items[cid].groups[0]
                fr = pair_frames(s, g, g['w'], g['h'], g['px'], g['py'], g['phases'])
                a = fr[(0, 0, 0)]
                Ls.append(luma(a[..., :3])[a[..., 3] > 0].mean())
            print('pair %s: mean luma %.0f (%.0f-%.0f)' % (name, np.mean(Ls), min(Ls), max(Ls)))
    return 0


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    src = None
    if '--src' in a:
        i = a.index('--src')
        src = a[i + 1]
        del a[i:i + 2]
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    try:
        if cmd == 'check' and len(a) == 1:
            return check(src)
        if cmd == 'table' and src:
            return cmd_table(src, '--write' in a, pick=a[a.index('--pick') + 1] if '--pick' in a else None)
        if cmd == 'ids':
            return cmd_gen('--check' in a, IDS_LUA, ids_text(read_table()), 'ids')
        if cmd == 'wire':
            return cmd_gen('--check' in a, WIRE, wire_text(read_table()), 'wire')
        if cmd == 'build' and len(a) == 4 and src:
            return build(a[1], a[2], a[3], src)
        if cmd == 'live' and len(a) == 3:
            bad = live(a[1], a[2], src)
            for b in bad:
                print('FAIL', b)
            print('sky kit live: %d items%s, %s' % (len(read_table()), ' (kit read)' if src else '',
                                                    'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
        if cmd == 'sheet' and len(a) >= 2 and src:
            return sheet(a[1], src, '--before' in a)
        if cmd == 'style' and src:
            pd = a[a.index('--pair') + 1] if '--pair' in a else None
            return style_report(src, pd)
    except PackError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
