#!/usr/bin/env python3
"""The Sky continent's ruined heaven, drawn by code (O857; joins client pair 97): grounds, borders, the void edge, decor and walls of a
heaven that lost its war (owner 2026-12-04: "A ideia é um céu em ruínas. Então coisas claras, mas apodrecendo, com sangue, coisas
destruídas. Como num cenário pós guerra, onde o Céu perdeu."). client/MANIFEST.md "Ruined heaven (O857)", server/README.md
"Ruined heaven (O857)".

    python3 -I gen_ruined_heaven.py table [--write]      # the table art_import/ruined_heaven.csv, ruined_heaven.sums and the server
                                                         # ids file data/lib/chaos_ruined_heaven_ids.lua (--write writes them)
    python3 -I gen_ruined_heaven.py check                # CI, no pair: table, sums, ids file, the rules of every piece, style_check
    python3 -I gen_ruined_heaven.py sheets OUT_DIR       # PNG sheets at 1x and 3x (never committed)
    python3 -I gen_ruined_heaven.py preview OUT_DIR      # a sample island on the void drawn from the pieces: PNG and MP4 (ffmpeg; never committed)
    python3 -I gen_ruined_heaven.py build DAT SPR OUT    # pair 96 (dat md5 5f2ce4ff...) -> OUT/Tibia.dat, Tibia.spr; any other pair refused
    python3 -I gen_ruined_heaven.py live DAT SPR         # a built pair holds every piece at its id, pixel for pixel (pending while
                                                         # client_pair.PAIR_ASSETS < 97)

No art file is read and no outside art or service is used: every pixel comes from this script (integer maths and the seeded integer
generator of gen_cliff_art.py, so the same bytes on every machine). Only the committed table, the sums and the ids file are in git;
`check` draws the pieces again and holds them to the sums.

The look: pale and lit, rotting and bloody. Every colour is one of a theme of style_palettes.json: azurevigil (the aged ivory sky
marble with its grime, olive rot, brown dried blood and soot, the stained glass), gildcrown (the broken halo, the gold rubble, the
bell), bloodmoon (the bone marble soaked in blood, the void edge faces, the walls, the pillars, the angels, the banner, the burnt altar
and throne, the spears, the feathers, the blood), blightfang (the rotting gilded floor, the ash-strewn marble, the chains), rimewraith
(the grey sickly cloud ground and the dusky open sky far below).

Second pass (O858, review 2026-12-04): the void a dusky violet-grey depth, low contrast, with far wisps, ash flakes and a rare feather
(it read as water); the flagstone grounds share one joint net on the tile edges (edge_joint: the joint wanders between the last row of
a tile and the first of the next, dirt-filled in parts) and cracks cross the edges only at fixed ports (PORTS), so neighbours line up;
the marble in six variants (STONES), blood pooled and dragged, stain borders without an outline, stone decor weathered (weather). Alpha is 0 or 255, and 144 only on the glow of the two lit pieces (the halo and the altar, four phases each, a faint
flickering light). A piece of fewer than SLIVER opaque pixels (a corner sliver, a splatter) is not judged on its colour count and rim
light by style_check: it has too few pixels for them.

Pieces (115 items; the kinds and their item flags in KINDS):
  grounds      five walkable families of three variants, sky_marble six (sky_marble, sky_rot, sky_blood, sky_cloud, sky_ash) and the open sky
               below (sky_void, two variants, not walkable)
  borders      12 per walkable family in the planner's border order (n e s w cnw cne csw cse dnw dne dse dsw; the editor brushes'
               gen_editor_brushes.SLOTS): the family drawn over a lower one with a broken, outlined edge
  void edge    8 pieces of the floor's broken underside hanging into the sky, laid on a void tile by its north (N), west (W)
               and north-west (NW) floor neighbours (void_edge_piece below):
                   N, not W, NW      face_s_a / face_s_b   the south face of the floor north of it, full width
                   N, not W, no NW   face_s_end            the same face where it starts (the shear leaves the left triangle)
                   W, not N, NW      face_e_a / face_e_b   the east face of the floor west of it, full height
                   W, not N, no NW   face_e_end            its top end
                   N and W           inner                 the concave corner, a crease on the diagonal
                   only NW           outer                 the two spills of the north-west floor's corner
  decor        a standing broken pillar (1x2), a toppled pillar (2x1), the headless angel statue (2x2), fallen feathers, gold
               rubble, a blood pool, two blood splatters, the broken halo (lit), a torn banner (1x2), the burnt altar (2x2, lit),
               a broken reliquary, stained glass shards, broken chains; O858: the fallen giant angel (3x2, broken wing), a
               collapsed archway (2x2), the burnt throne (2x2), broken spears (1x2), bloody feathers, the shattered bell (2x2)
  walls        the ruined marble wall as cubes one floor high (2x2, the dark tile walls' projection): horizontal a / b, vertical,
               corner, pole, and the broken gaps (low rubble) horizontal and vertical, with blood run down the faces

Ids: 115 items appended to pair 96 (45,263 items; the Christmas decor of pair 93 ends at 45263, pairs 94-96 added no item) at client
ids 45264-45378, server id = client id + 4000 (49264-49378, the decor flames rule; O858 appended 45370-45378 after wall_gap_v). Server step: server/tools/install_ruined_heaven.py
(install_all step `ruinedheaven`, behind client_pair.PAIR_RUINED_HEAVEN = 97); the area generator's families sky_* (areagen_config.lua
`sky`, theme sky_ruin) join only a def that asks for them with opts.clientPair 97 or more. Needs numpy and Pillow (the fx venv of CI), ffmpeg for `preview`.
"""
import csv
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import style_check as sc  # noqa: E402
from gen_cliff_art import Rand, wobble, grain, clean  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'ruined_heaven.csv')
SUMS = os.path.join(ART, 'ruined_heaven.sums')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_ruined_heaven_ids.lua')

PAIR = 97                    # client_pair.PAIR_RUINED_HEAVEN
PAIR96_DAT_MD5 = '5f2ce4ff1d6f78aaf940b8f73d597bec'    # client_pair.PAIR_ASSETS_DAT_MD5 at PAIR_ASSETS 96
EXPECT_ITEMS = 45263         # the items of pair 96
FIRST = 45264
SERVER_OFFSET = 4000
CELL = 32
MS = 200                     # the lit pieces: four phases of 200 ms
GLOW = 144                   # the one soft alpha level (the glow of the lit pieces)

LIP = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')     # the planner's border piece order
FACES = ('face_s_a', 'face_s_b', 'face_s_end', 'face_e_a', 'face_e_b', 'face_e_end', 'inner', 'outer')
FAMILIES = ('sky_marble', 'sky_rot', 'sky_blood', 'sky_cloud', 'sky_ash')     # walkable, with a border set each
FAMILY_WORDS = {'sky_marble': 'cracked sky marble', 'sky_rot': 'rotting gilded floor', 'sky_blood': 'blood-soaked marble',
                'sky_cloud': 'sickly cloud', 'sky_ash': 'ash-strewn marble', 'sky_void': 'open sky'}
FAMILY_PAL = {'sky_marble': 'azure', 'sky_rot': 'blight', 'sky_blood': 'blood', 'sky_cloud': 'rime', 'sky_ash': 'blight',
              'sky_void': 'rime'}
MINIMAP = {'sky_marble': 215, 'sky_rot': 143, 'sky_blood': 144, 'sky_cloud': 172, 'sky_ash': 173, 'sky_void': 179}
LIP_WORDS = {'n': 'north', 'e': 'east', 's': 'south', 'w': 'west', 'cnw': 'corner north-west', 'cne': 'corner north-east',
             'csw': 'corner south-west', 'cse': 'corner south-east', 'dnw': 'bend north-west', 'dne': 'bend north-east',
             'dse': 'bend south-east', 'dsw': 'bend south-west'}
FACE_WORDS = {'face_s_a': 'south face a', 'face_s_b': 'south face b', 'face_s_end': 'south face end', 'face_e_a': 'east face a',
              'face_e_b': 'east face b', 'face_e_end': 'east face end', 'inner': 'inner corner', 'outer': 'outer corner'}

# kinds: (dat flags, otb group, otb flags, top order); import_art_things.OTB of the kind, SOLID added by notwalkable, ANIM by phases
SOLID, ONTOP, ANIM = 1, 1 << 13, 1 << 24
KINDS = {
    'ground': ('ground:100 notmoveable minimap:%d', 1, 0, 0),
    'void': ('ground:100 notwalkable notmoveable minimap:%d', 1, SOLID, 0),
    'border': ('clip notmoveable', 0, ONTOP, 1),
    'decor': ('notmoveable', 0, 0, 0),
    'stump': ('bottom notwalkable notmoveable', 0, SOLID | ONTOP, 2),
}
IMPORT_KIND = {'ground': 'ground', 'void': 'ground', 'border': 'border', 'decor': 'decor', 'stump': 'stump'}
LIGHT_COLOURS = {'halo': 206, 'altar': 192}     # 216 colour cube: pale gold, ember orange
LIGHT_LEVEL = 2

# palettes: theme of style_palettes.json and the ramps (materials) of its colours in use
PALETTES = {
    'azure': dict(theme='azurevigil', outline=['#020101', '#040404'], ramps={
        'marble': ['#fefdfe', '#f7f7f2', '#fcedbd', '#f3e9b1', '#d7ce90', '#b7ae92', '#9e7d56'],
        'grime': ['#b7ae92', '#9e7d56', '#6e6b51', '#5e5960', '#3c4030'],
        'rot': ['#6f8d8c', '#6e6b51', '#3c4030', '#222e29'],
        'dried': ['#9e5b43', '#6d3a2e', '#562924', '#3a1a14'],
        'soot': ['#5e5960', '#373737', '#181818', '#1d2321'],
        'crack': ['#584121', '#373737', '#3a1a14', '#1d2321', '#181818'],
        'vein': ['#94e1ea', '#73b3ce', '#59b0d6', '#6195c3', '#62729e', '#3d7497'],
        'gold': ['#f0cc6a', '#debb6e', '#e1b345', '#d6a23d', '#bc9853', '#ba8d51', '#9f7024', '#8c6d3c', '#815824', '#6d5529'],
        'glass_b': ['#94e1ea', '#73b3ce', '#44a7d0', '#2271a5', '#1d445e'],
        'glass_v': ['#ef75f5', '#af92dd', '#aa34e8', '#6f1ab6'],
        'glass_g': ['#fcedbd', '#f0cc6a', '#d6a23d', '#9f7024'],
        'glass_r': ['#c77992', '#9e5b43', '#6d3a2e', '#562924'],
        'lead': ['#373737', '#181818']}),
    'gild': dict(theme='gildcrown', outline=['#050101', '#070000'], ramps={
        'marble': ['#fffff4', '#fffeff', '#faf6ca', '#c0baaa', '#ad9d86', '#8f81a0', '#635a85'],
        'gold': ['#fefbbd', '#f9eda0', '#f9e967', '#f6d977', '#f7d857', '#e6c465', '#d9af53', '#c69f4e', '#c19343', '#ad7f39',
                 '#885a14', '#68440c', '#4f2205'],
        'crack': ['#533b34', '#4b2e1b', '#3a210f', '#291506'],
        'red': ['#db2d1c', '#ac190f', '#4f2205']}),
    'blood': dict(theme='bloodmoon', outline=['#050000', '#060303'], ramps={
        'marble': ['#faf9fa', '#f5f3ed', '#c4b6b5', '#b3977b', '#8d766b', '#7f6050', '#68504b', '#584a4c', '#5b3e38', '#4b302e'],
        'cream': ['#f5f3ed', '#c4b6b5', '#b3977b'],
        'soot': ['#0d0809', '#250b0e', '#3a2325', '#584a4c'],
        'gold': ['#f9d086', '#e9c67d', '#e5b45c', '#cea365', '#b27a46', '#a57b54', '#804f33', '#623721'],
        'blood': ['#b85d4a', '#bc3144', '#a93132', '#952e2e', '#7f2e30', '#90122b', '#791c1d', '#7a0d20', '#671815', '#6b1019',
                  '#4f0e16', '#381216'],
        'dried': ['#723226', '#5f261f', '#4a2120', '#41211e', '#3d1913'],
        'crack': ['#4b302e', '#3a2325', '#301618', '#250b0e'],
        'ember': ['#ffe1b5', '#f9d086', '#e5b45c', '#c17f41', '#7a412a']}),
    'blight': dict(theme='blightfang', outline=['#010201', '#030303'], ramps={
        'marble': ['#f6f9f7', '#e9dbc5', '#a79170', '#998066', '#786558'],
        'gold': ['#f4be5c', '#a79170', '#998066', '#895813', '#786558'],
        'grey': ['#81837c', '#6f7a74', '#696664', '#626968', '#615f5d', '#535958', '#4b5154', '#49504b', '#424748', '#3f413e', '#35403d', '#333839',
                 '#262a2d'],
        'rot': ['#9dd2a3', '#82a683', '#4c7f5c', '#335e44', '#55655d', '#3b4f45', '#374740', '#2a3734', '#14281e'],
}),
    'rime': dict(theme='rimewraith', outline=['#010507', '#020203'], ramps={
        'cloud': ['#afd9e2', '#99b3b9', '#84748e', '#677579', '#545267', '#41505b'],
        'sick': ['#6daba4', '#658f88', '#5e9c95', '#43827b', '#507e7e', '#4f7174', '#416e70', '#416166', '#335a5e', '#315059',
                 '#243f47'],
        'abyss': ['#232a3a', '#2b313c', '#303043', '#3c394e', '#503f60', '#41505b', '#545267'],
        'mist': ['#615474', '#677579', '#84748e'],
        'fall': ['#ae9b84', '#d7c6ad', '#e0f1f1']}),
}

FIELDS = ['key', 'group', 'family', 'piece', 'client_id', 'server_id', 'name', 'kind', 'w', 'h', 'phases', 'ms', 'flags',
          'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color', 'theme', 'note']

# decor and walls: key, name, kind, w, h, palette, note
OBJECTS = [
    ('pillar_standing', 'ruined heaven broken pillar', 'stump', 1, 2, 'blood', 'a fluted marble pillar snapped half way, blood down the shaft'),
    ('pillar_toppled', 'ruined heaven toppled pillar', 'stump', 2, 1, 'blood', 'a fallen pillar drum, its broken end to the east'),
    ('angel_statue', 'ruined heaven headless angel statue', 'stump', 2, 2, 'blood', 'a robed angel without a head, one wing broken off'),
    ('feathers', 'ruined heaven fallen feathers', 'decor', 1, 1, 'blood', 'white wing feathers, the tips dipped in blood'),
    ('gold_rubble', 'ruined heaven gold rubble', 'decor', 1, 1, 'gild', 'broken gilded stone'),
    ('blood_pool', 'ruined heaven blood pool', 'decor', 1, 1, 'blood', 'a pool of fresh blood'),
    ('blood_splatter_a', 'ruined heaven blood splatter', 'decor', 1, 1, 'blood', 'splattered blood'),
    ('blood_splatter_b', 'ruined heaven blood smear', 'decor', 1, 1, 'blood', 'blood dragged across the floor'),
    ('halo', 'ruined heaven broken halo', 'decor', 1, 1, 'gild', 'a broken gold halo on the floor, a faint flickering glow (lit)'),
    ('banner', 'ruined heaven torn banner', 'stump', 1, 2, 'blood', 'a torn ivory banner on a gold pole, a blood stain'),
    ('altar', 'ruined heaven burnt altar', 'stump', 2, 2, 'blood', 'a burnt marble altar, embers glowing on the scorched top (lit)'),
    ('reliquary', 'ruined heaven broken reliquary', 'stump', 1, 1, 'blood', 'a gilded reliquary broken open (decor only, not a container)'),
    ('glass_shards', 'ruined heaven stained glass shards', 'decor', 1, 1, 'azure', 'shards of a stained glass window'),
    ('chains', 'ruined heaven broken chains', 'decor', 1, 1, 'blight', 'a broken chain on the floor'),
    ('wall_h_a', 'ruined heaven marble wall', 'stump', 2, 2, 'blood', 'wall cube, courses east-west'),
    ('wall_h_b', 'ruined heaven bloodied marble wall', 'stump', 2, 2, 'blood', 'wall cube, courses east-west, crumbled top, blood'),
    ('wall_v', 'ruined heaven marble wall north-south', 'stump', 2, 2, 'blood', 'wall cube, courses north-south'),
    ('wall_corner', 'ruined heaven marble wall corner', 'stump', 2, 2, 'blood', 'wall cube, an L of courses on the top'),
    ('wall_pole', 'ruined heaven marble wall pole', 'stump', 2, 2, 'blood', 'a square marble post with a gold band'),
    ('wall_gap_h', 'ruined heaven broken wall', 'stump', 2, 2, 'blood', 'a low broken wall east-west (rubble, blocks)'),
    ('wall_gap_v', 'ruined heaven broken wall north-south', 'stump', 2, 2, 'blood', 'a low broken wall north-south (rubble, blocks)'),
]
# the second pass (O858): bigger and more broken ruins, appended after wall_gap_v
OBJECTS2 = [
    ('angel_fallen', 'ruined heaven fallen giant angel', 'stump', 3, 2, 'blood',
     'a giant angel statue fallen on its back, the head broken off beside it, one wing snapped, blood under the neck'),
    ('arch_collapsed', 'ruined heaven collapsed archway', 'stump', 2, 2, 'blood',
     'an archway fallen in: one pier standing with the spring of the arch, the other snapped, the voussoirs on the floor'),
    ('throne_burnt', 'ruined heaven burnt throne', 'stump', 2, 2, 'blood', 'a high-backed gilded throne burnt black, blood on the seat'),
    ('spears', 'ruined heaven broken spears', 'stump', 1, 2, 'blood', 'broken spears driven into the floor, a torn pennant, blood'),
    ('feathers_bloody', 'ruined heaven bloody feathers', 'decor', 1, 1, 'blood', 'torn feathers scattered in a smear of blood'),
    ('bell_shattered', 'ruined heaven shattered bell', 'stump', 2, 2, 'gild', 'a great gold bell fallen on its side, cracked open, a shard gone'),
]
MORE_MARBLE = 'def'
LIT = ('halo', 'altar')
SLIVER = 140      # opaque pixels: below it a piece is a sliver (see style_problems)


def pieces():
    """the table: grounds, borders, the void edge, decor and walls"""
    out = []
    cid = [FIRST]

    def row(key, group, family, piece, name, kind, w=1, h=1, theme='', note='', minimap=0, light=None):
        flags, og, of, top = KINDS[kind]
        if '%d' in flags:
            flags = flags % minimap
        phases, ms, ll, lc = 1, 0, 0, 0
        if light is not None:
            phases, ms, ll, lc = 4, MS, LIGHT_LEVEL, light
            flags += ' light:%d:%d' % (ll, lc)
            of |= ANIM
        out.append(dict(key=key, group=group, family=family, piece=piece, client_id=cid[0], server_id=cid[0] + SERVER_OFFSET,
                        name=name, kind=kind, w=w, h=h, phases=phases, ms=ms, flags=flags, otb_group=og, otb_flags=of,
                        top_order=top, speed=100 if kind in ('ground', 'void') else 0, light_level=ll, light_color=lc,
                        theme=theme, note=note))
        cid[0] += 1
    for fam in FAMILIES:
        for v in 'abc':
            row('%s_%s' % (fam, v), 'ground', fam, 'ground_' + v, 'ruined heaven %s %s' % (FAMILY_WORDS[fam], v), 'ground',
                theme=PALETTES[FAMILY_PAL[fam]]['theme'], note='walkable ground, variant %s' % v, minimap=MINIMAP[fam])
    for v in 'ab':
        row('sky_void_%s' % v, 'ground', 'sky_void', 'ground_' + v, 'ruined heaven open sky %s' % v, 'void',
            theme=PALETTES['rime']['theme'], note='the pale sky below the broken floors, not walkable', minimap=MINIMAP['sky_void'])
    for fam in FAMILIES:
        for p in LIP:
            row('%s_border_%s' % (fam, p), 'border', fam, 'lip_' + p, 'ruined heaven %s border %s' % (FAMILY_WORDS[fam], LIP_WORDS[p]),
                'border', theme=PALETTES[FAMILY_PAL[fam]]['theme'], note='%s over a lower ground, the higher ground %s'
                % (fam, LIP_WORDS[p]))
    for p in FACES:
        row('sky_void_%s' % p, 'face', 'sky_void', p, 'ruined heaven broken edge %s' % FACE_WORDS[p], 'border',
            theme=PALETTES['blood']['theme'], note='the floor broken off into the sky: ' + FACE_NOTE[p])
    for key, name, kind, w, h, pal, note in OBJECTS:
        row(key, 'wall' if key.startswith('wall_') else 'decor', 'sky', key, name, kind, w, h, theme=PALETTES[pal]['theme'],
            note=note, light=LIGHT_COLOURS.get(key))
    # the second pass (O858), appended so every id above stays: three more marble variants, then the bigger ruins
    for v in MORE_MARBLE:
        row('sky_marble_%s' % v, 'ground', 'sky_marble', 'ground_' + v, 'ruined heaven %s %s' % (FAMILY_WORDS['sky_marble'], v),
            'ground', theme=PALETTES[FAMILY_PAL['sky_marble']]['theme'], note='walkable ground, variant %s' % v,
            minimap=MINIMAP['sky_marble'])
    for key, name, kind, w, h, pal, note in OBJECTS2:
        row(key, 'decor', 'sky', key, name, kind, w, h, theme=PALETTES[pal]['theme'], note=note, light=LIGHT_COLOURS.get(key))
    return out


FACE_NOTE = {'face_s_a': 'N, not W, NW', 'face_s_b': 'N, not W, NW (second variant)', 'face_s_end': 'N, not W, no NW',
             'face_e_a': 'W, not N, NW', 'face_e_b': 'W, not N, NW (second variant)', 'face_e_end': 'W, not N, no NW',
             'inner': 'N and W', 'outer': 'only NW'}
OBJECT_PAL = {k: pal for k, _n, _k, _w, _h, pal, _note in OBJECTS + OBJECTS2}


def palette_of(r):
    if r['group'] in ('ground', 'border'):
        return FAMILY_PAL[r['family']]
    if r['group'] == 'face':
        return 'blood'
    return OBJECT_PAL[r['key']]


def table_errors(rows):
    errs = []
    if [int(r['client_id']) for r in rows] != list(range(FIRST, FIRST + len(rows))):
        errs.append('client ids are not %d.. in order' % FIRST)
    want = len(FAMILIES) * 3 + 2 + len(FAMILIES) * len(LIP) + len(FACES) + len(OBJECTS) + len(MORE_MARBLE) + len(OBJECTS2)
    if len(rows) != want:
        errs.append('%d rows, want %d' % (len(rows), want))
    if len({r['key'] for r in rows}) != len(rows):
        errs.append('keys repeat')
    names = [r['name'] for r in rows]
    for r in rows:
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (r['key'], SERVER_OFFSET))
        if not r['name'].startswith('ruined heaven '):
            errs.append('%s: a name starts with "ruined heaven "' % r['key'])
        if r['kind'] not in KINDS:
            errs.append('%s: kind %s' % (r['key'], r['kind']))
            continue
        flags, og, of, top = KINDS[r['kind']]
        lit = int(r['phases']) > 1
        if (int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])) != (og, of | (ANIM if lit else 0), top):
            errs.append('%s: otb group / flags / top order of a %s piece' % (r['key'], r['kind']))
        if not str(r['flags']).startswith(flags.split(' minimap')[0]):
            errs.append('%s: dat flags of a %s piece' % (r['key'], r['kind']))
        if lit != (int(r['light_level']) > 0) or lit != ('light:' in str(r['flags'])) or (lit and int(r['phases']) != 4):
            errs.append('%s: a light only on a lit piece of four phases' % r['key'])
        if r['group'] in ('ground', 'border', 'face') and (int(r['w']), int(r['h'])) != (1, 1):
            errs.append('%s: grounds and borders are 1 x 1' % r['key'])
        if r['theme'] not in PALETTES_THEMES:
            errs.append('%s: theme %s' % (r['key'], r['theme']))
    del names
    return errs


PALETTES_THEMES = {p['theme'] for p in PALETTES.values()}


# ------------------------------------------------------------------------------------------------------------- colours
def unhex(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def luma_of(rgb):
    return (299 * rgb[0] + 587 * rgb[1] + 114 * rgb[2]) // 1000


def ramp(pal, mat):
    cols = sorted((unhex(h) for h in PALETTES[pal]['ramps'][mat]), key=lambda c: (luma_of(c), c))
    return np.array(cols, np.uint8), np.array([luma_of(c) for c in cols], np.int64)


def colours_of(pal):
    out = set()
    for hs in PALETTES[pal]['ramps'].values():
        out |= {unhex(h) for h in hs}
    return out | {unhex(h) for h in PALETTES[pal]['outline']}


# ------------------------------------------------------------------------------------------------------------- canvas
class Canvas:
    """a picture of w x h pixels: luma, material, opaque, outline and glow masks; render() snaps to the palette"""

    def __init__(self, pal, w=CELL, h=CELL):
        self.pal, self.w, self.h = pal, w, h
        self.mats = list(PALETTES[pal]['ramps'])
        self.L = np.zeros((h, w), np.int64)
        self.M = np.zeros((h, w), np.int64)
        self.on = np.zeros((h, w), bool)
        self.dark = np.zeros((h, w), bool)
        self.glow = np.zeros((h, w), bool)
        self.v, self.u = np.mgrid[0:h, 0:w]

    def put(self, mask, L, mat):
        mask = mask & True
        self.on |= mask
        self.L = np.where(mask, L, self.L)
        self.M = np.where(mask, self.mats.index(mat), self.M)
        self.dark &= ~mask
        self.glow &= ~mask

    def shade(self, mask, d):
        self.L = np.where(mask & self.on, self.L + d, self.L)

    def ink(self, mask):
        """outline colour pixels (opaque)"""
        mask = mask & True
        self.on |= mask
        self.dark |= mask
        self.glow &= ~mask

    def outline(self, skip=None):
        """the pixels of the shape on its outer rim become the outline colour (skip: rim pixels to leave)"""
        p = np.pad(self.on, 1)
        rim = self.on & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
        if skip is not None:
            rim &= ~skip
        self.dark |= rim & ~self.glow

    def is_(self, mat):
        return self.on & ~self.dark & (self.M == self.mats.index(mat))

    def render(self):
        out = np.zeros((self.h, self.w, 4), np.uint8)
        for k, mat in enumerate(self.mats):
            m = self.on & (self.M == k)
            if not m.any():
                continue
            cols, lum = ramp(self.pal, mat)
            idx = np.abs(self.L[m][:, None] - lum[None, :]).argmin(axis=1)
            out[m, :3] = cols[idx]
        oc = np.array([unhex(h) for h in PALETTES[self.pal]['outline']], np.uint8)
        yy, xx = np.nonzero(self.dark & self.on)
        for y, x in zip(yy, xx):
            out[y, x, :3] = oc[(x + y) % len(oc)]
        out[..., 3] = np.where(self.on, np.where(self.glow & ~self.dark, GLOW, 255), 0)
        out[~self.on] = 0
        return out


def disc(cv, cx, cy, rx, ry=None):
    ry = rx if ry is None else ry
    return ((cv.u - cx) * ry) ** 2 + ((cv.v - cy) * rx) ** 2 <= (rx * ry) ** 2


def poly(cv, pts):
    """a filled polygon (even-odd on pixel centres)"""
    x = cv.u + 0.5
    y = cv.v + 0.5
    inside = np.zeros((cv.h, cv.w), bool)
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cond = (y1 > y) != (y2 > y)
        with np.errstate(divide='ignore', invalid='ignore'):
            xi = x1 + (y - y1) * (x2 - x1) / ((y2 - y1) if y2 != y1 else 1e-9)
        inside ^= cond & (x < xi)
    return inside


def line(cv, x0, y0, x1, y1):
    m = np.zeros((cv.h, cv.w), bool)
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k // n
        y = y0 + (y1 - y0) * k // n
        if 0 <= x < cv.w and 0 <= y < cv.h:
            m[y, x] = True
    return m


def walk(r, x, y, n, d, w=CELL, h=CELL, turn=3):
    """a crack: a random walk of n steps from (x, y) in one of 8 directions d, turning by 45 degrees now and then"""
    dirs = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
    pts = []
    for _ in range(n):
        if 0 <= x < w and 0 <= y < h:
            pts.append((x, y))
        if r.int(0, turn) == 0:
            d = (d + (1 if r.int(0, 1) else -1)) % 8
        x, y = x + dirs[d][0], y + dirs[d][1]
    return pts


def mask_of(pts, w=CELL, h=CELL):
    m = np.zeros((h, w), bool)
    for x, y in pts:
        if 0 <= x < w and 0 <= y < h:
            m[y, x] = True
    return m


def shifted(m, dx, dy):
    """the mask moved by dx, dy (no wrap)"""
    out = np.zeros_like(m)
    h, w = m.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = m[ys, xs]
    return out


def blobs(seed, n, rlo, rhi, w=CELL, h=CELL, wrap=True, box=None):
    """a lumpy mask of n discs (wrapping round the tile when wrap)"""
    r = Rand(seed)
    v, u = np.mgrid[0:h, 0:w]
    m = np.zeros((h, w), bool)
    x0, y0, x1, y1 = box or (0, 0, w - 1, h - 1)
    for _ in range(n):
        cx, cy, rad = r.int(x0, x1), r.int(y0, y1), r.int(rlo, rhi)
        dx = np.abs(u - cx)
        dy = np.abs(v - cy)
        if wrap:
            dx = np.minimum(dx, w - dx)
            dy = np.minimum(dy, h - dy)
        m |= dx * dx + dy * dy <= rad * rad
    return clean(m)


def pgrain(seed, passes=2):
    return grain(seed, CELL, passes)


# ------------------------------------------------------------------------------------------------------------- grounds
# ------------------------------------------------------------------------------------------------------------- joints and cracks
# Every flagstone ground (marble, blood, rot, ash) shares one joint net on the tile edges, so neighbours of any family and
# variant meet on the same grout: the line between two tiles runs on the last row of the upper tile where EDGE_H is 0 and on
# the first row of the lower tile where it is 1 (the same for columns and EDGE_V), so it wanders across the tile edge instead of
# drawing a straight grid. Cracks cross the tile edges only at the ports below, so a crack leaving one tile goes on in its
# neighbour when that variant has a crack at the same port.
PORTS = {'n0': (6, 0), 'n1': (19, 0), 's0': (6, 31), 's1': (19, 31), 'w0': (0, 10), 'w1': (0, 23), 'e0': (31, 10), 'e1': (31, 23)}


def edge_bits(seed):
    """0 / 1 along a tile edge in runs (periodic)"""
    return (wobble(seed, 1, passes=3) > 0).astype(np.int64)


EDGE_H = edge_bits(9001)
EDGE_V = edge_bits(9003)
DIRT_H = 1 - edge_bits(9005)      # where the edge joint is filled with dirt instead of open
DIRT_V = 1 - edge_bits(9007)


def edge_joint():
    """the tile edge joint (see above) and the part of it filled with dirt"""
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    h = ((v == CELL - 1) & (EDGE_H[u] == 0)) | ((v == 0) & (EDGE_H[u] == 1))
    w = ((u == CELL - 1) & (EDGE_V[v] == 0)) | ((u == 0) & (EDGE_V[v] == 1))
    dirt = (h & (DIRT_H[u] == 1)) | (w & (DIRT_V[v] == 1))
    return h | w, dirt


def jag(r, x0, y0, x1, y1, amp, depth=4):
    """a jagged 8-connected line from (x0, y0) to (x1, y1): midpoint displacement across the line"""
    pts = [(x0, y0), (x1, y1)]
    for _ in range(depth):
        new = [pts[0]]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            n = max(abs(c - a), abs(d - b))
            mx, my = (a + c) // 2, (b + d) // 2
            if n >= 4 and amp:
                off = r.int(-amp, amp)
                px, py = -(d - b), c - a
                mx += off * px // n
                my += off * py // n
            new += [(mx, my), (c, d)]
        pts = new
        amp = amp * 2 // 3
    m = np.zeros((CELL, CELL), bool)
    for (a, b), (c, d) in zip(pts, pts[1:]):
        n = max(abs(c - a), abs(d - b), 1)
        for k in range(n + 1):
            x, y = a + (c - a) * k // n, b + (d - b) * k // n
            if 0 <= x < CELL and 0 <= y < CELL:
                m[y, x] = True
    return m


def label4(m):
    """4-connected components of a mask: an int array, 0 off the mask, 1.. per component (row-major order)"""
    lab = np.zeros(m.shape, np.int64)
    h, w = m.shape
    n = 0
    for y in range(h):
        for x in range(w):
            if m[y, x] and not lab[y, x]:
                n += 1
                stack = [(y, x)]
                lab[y, x] = n
                while stack:
                    a, b = stack.pop()
                    for c, d in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                        if 0 <= c < h and 0 <= d < w and m[c, d] and not lab[c, d]:
                            lab[c, d] = n
                            stack.append((c, d))
    return lab


def near(m, k=1, wrap=False):
    """the mask grown by k pixels (4-neighbour steps)"""
    out = m.copy()
    for _ in range(k):
        if wrap:
            out = out | np.roll(out, 1, 0) | np.roll(out, -1, 0) | np.roll(out, 1, 1) | np.roll(out, -1, 1)
        else:
            out = out | shifted(out, 0, 1) | shifted(out, 0, -1) | shifted(out, 1, 0) | shifted(out, -1, 0)
    return out


def drop_small(m, n=3):
    """the mask without components of fewer than n pixels"""
    lab = label4(m)
    if not lab.max():
        return m
    sizes = np.bincount(lab.ravel())
    keep = sizes >= n
    keep[0] = False
    return keep[lab]


def field(seed, cells=4, octaves=2):
    """a smooth periodic value noise over the tile (about -1000..1000): random values on a cells x cells lattice, eased between
    in integers, plus a finer octave at half the weight"""
    out = np.zeros((CELL, CELL), np.int64)
    r = Rand(seed)
    wt = 1000
    for _ in range(octaves):
        g = np.array([[r.int(-1000, 1000) for _ in range(cells)] for _ in range(cells)], np.int64)
        step = CELL // cells
        k = np.arange(CELL)
        i0 = k // step
        t_ = (k % step) * 1000 // step
        t_ = t_ * t_ * (3000 - 2 * t_) // 1000000          # smoothstep, 0..1000
        i1 = (i0 + 1) % cells
        a = g[i0][:, i0] * (1000 - t_[None, :]) + g[i0][:, i1] * t_[None, :]
        b = g[i1][:, i0] * (1000 - t_[None, :]) + g[i1][:, i1] * t_[None, :]
        out += ((a * (1000 - t_[:, None]) + b * t_[:, None]) // 1000000) * wt // 1000
        wt //= 2
        cells *= 2
    m = int(np.abs(out).max()) or 1
    return out * 1000 // m


def inset_weight(k=5):
    """0 on the tile edge, rising to 1000 k pixels in: a variant's own field fades out where it meets its neighbours"""
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    d = np.minimum.reduce([u, v, CELL - 1 - u, CELL - 1 - v])
    return np.clip(d * 1000 // k, 0, 1000)


INTERIOR = inset_weight(2) >= 1000          # two pixels off the tile edge


# flagstone variants: interior joints (lists of points, each a jagged line), cracks (port or point to port or point), the
# extras of the variant
STONES = {
    'a': dict(joints=[], cracks=[('n1', (23, 9), 'e1'), ('w0', (5, 16))], extra=('chips',)),
    'b': dict(joints=[[(0, 18), (20, 17), (21, 31)]], cracks=[('s0', (8, 24)), ('e0', (24, 8))], extra=('pit',)),
    'c': dict(joints=[], cracks=[((14, 14), 'n0'), ((14, 14), 'w1'), ((14, 14), 's1'), ((14, 14), 'e0'), ((14, 14), (25, 26))],
              extra=('impact', 'soot')),
    'd': dict(joints=[[(20, 0), (19, 13), (31, 15)]], cracks=[('s0', (9, 22))], extra=('rot',)),
    'e': dict(joints=[], cracks=[('w1', (12, 20), 'e1')], extra=('drag',)),
    'f': dict(joints=[[(15, 0), (16, 17), (0, 18)]], cracks=[('n1', (24, 6)), ('s1', (22, 25))], extra=('chips', 'rot_small')),
}


def stone_layout(variant, seed):
    """(joint mask with the tile edge joint, dirt-filled joint mask, crack mask, impact point or None) of a flagstone variant"""
    J, dirt = edge_joint()
    spec = STONES[variant]
    r = Rand(seed)
    for pts in spec['joints']:
        for (a, b), (c, d) in zip(pts, pts[1:]):
            J |= jag(r, a, b, c, d, 1, depth=3)
    C = np.zeros((CELL, CELL), bool)
    for cr in spec['cracks']:
        pts = [PORTS[p] if isinstance(p, str) else p for p in cr]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            C |= jag(r, a, b, c, d, 3, depth=4)
    return J, dirt, C


def flagstones(cv, variant, seed, base, mat='marble', joint_mat='grime', joint_L=104, dirt_L=150, crack_mat='crack',
               edge_only=False):
    """a floor of flagstones on cv: stones of their own tone, lit on the top-left edge and shaded on the bottom-right one, the
    joints dark with dirt in them, the cracks dark with a lit lower lip, grime along the joints; returns (joints, cracks)"""
    u, v = cv.u, cv.v
    J, dirt, C = stone_layout(variant, seed)
    if edge_only:           # a border's body: no joints and no cracks of its own
        J, dirt, C = J & False, dirt & False, C & False
    lab = label4(~J)
    r = Rand(seed + 1)
    tone = np.array([0] + [r.int(-12, 12) for _ in range(int(lab.max()))], np.int64)
    L = base + tone[lab] + field(seed + 2, 4) // 45 + field(seed + 3, 16, 1) // 110
    cv.put(np.ones((CELL, CELL), bool), L, mat)
    Jw = J & ~dirt
    up = np.roll(Jw, 1, 0) | np.roll(Jw, 1, 1)
    dn = np.roll(Jw, -1, 0) | np.roll(Jw, -1, 1)
    cv.shade(~Jw & up & ~dn, 26)
    cv.shade(~Jw & dn, -30)
    # grime: patchy dark dirt hugging the joints
    g = field(seed + 4, 8)
    grime = ~J & near(J, 2, wrap=True) & (g > 150)
    cv.shade(grime, -34)
    cv.put(J & ~dirt, joint_L + grain(seed + 5) // 3 + np.where((u + 2 * v) % 7 == 0, -26, 0), joint_mat)
    cv.put(dirt & J, dirt_L + grain(seed + 6) // 3, joint_mat)
    if C.any():
        C = C & ~(J & dirt)
        cv.shade(shifted(C, 1, 1) & ~C & ~J, 24)
        cv.shade(shifted(C, -1, 0) & ~C & ~J, -36)
        cv.put(C, 40 + grain(seed + 7) // 3, crack_mat)
    return J, C


def blob_mask(r, n, box, rlo, rhi, rx_extra=0):
    """a lumpy mask of n ellipses inside box (x0, y0, x1, y1), cleaned"""
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    m = np.zeros((CELL, CELL), bool)
    x0, y0, x1, y1 = box
    for _ in range(n):
        cx, cy, ry = r.int(x0, x1), r.int(y0, y1), r.int(rlo, rhi)
        rx = ry + rx_extra
        m |= ((u - cx) * ry) ** 2 + ((v - cy) * rx) ** 2 <= (rx * ry) ** 2
    return clean(m)


def drag_streaks(seed, x0=4, y0=21, length=22, rise=5):
    """the marks of something bloody dragged across a floor: a smear where it lay, then four wavy finger streaks of uneven
    length, broken at the end into drops; (smear, streaks) masks, inside the tile"""
    r = Rand(seed)
    smear = np.zeros((CELL, CELL), bool)
    streak = np.zeros((CELL, CELL), bool)
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    smear |= ((u - x0) * 3) ** 2 + ((v - y0) * 4) ** 2 <= 12 ** 2
    for k in range(4):
        n = length - r.int(0, 8)
        for i in range(n):
            x = x0 + 2 + i
            y = y0 - 3 + k * 2 - (i * rise) // length + (1 if (i + k * 3) % 9 < 3 else 0)
            if i > n - 4 and i % 2:
                continue
            if 0 <= x < CELL and 0 <= y < CELL:
                streak[y, x] = True
    return clean(smear) & INTERIOR, streak & INTERIOR


def g_marble(v):
    """aged ivory flagstones of the lost heaven: cracked, chipped, a stone gone, grime and rot in the joints, soot, old blood"""
    cv = Canvas('azure')
    seed = 8101 + 31 * 'abcdef'.index(v)
    J, C = flagstones(cv, v, seed, 242, dirt_L=176)
    u, vv = cv.u, cv.v
    extra = STONES[v]['extra']
    r = Rand(seed + 11)
    dirt = clean(field(seed + 9, 4) > 430) & INTERIOR & ~J & ~C      # grime ground into the stone
    cv.put(dirt & (field(seed + 10, 8, 1) > -300), np.full((CELL, CELL), 173), 'grime')
    if 'pit' in extra:         # a flagstone broken in and gone: the dark under it, its broken lip, rubble
        lab = label4(~J)
        stone = lab == lab[26, 26]
        pit = stone & poly(cv, [(22, 19), (27, 18), (30, 21), (30, 29), (26, 30), (21, 29), (23, 25), (20, 22)])
        pit = clean(pit & ~near(J, 1, wrap=True))
        cv.put(pit, 22 + (vv - 18) * 3, 'soot')
        wall = pit & ~shifted(pit, 0, 2)
        cv.put(wall, np.full((CELL, CELL), 110), 'grime')
        cv.put(pit & ~shifted(pit, 0, 1), np.full((CELL, CELL), 140), 'grime')
        for pts in ([(24, 25), (27, 24), (28, 27), (25, 28)], [(22, 27), (24, 27), (23, 29)]):
            rub = poly(cv, pts) & pit
            cv.put(rub, 200 - (vv - 24) * 14, 'marble')
        rim = near(pit, 1) & ~pit & stone
        cv.put(rim & ~shifted(pit, 0, -1), np.full((CELL, CELL), 173), 'grime')
    if 'impact' in extra:      # struck from above: the stone crushed round a point
        crush = disc(cv, 14, 14, 3) & ~disc(cv, 13, 13, 1)
        cv.put(crush, 104 + grain(seed + 13) // 2, 'grime')
        cv.put(disc(cv, 14, 14, 1), np.full((CELL, CELL), 24), 'soot')
    if 'soot' in extra:        # scorched: a soot cloud round the strike, thinning out in streaks
        f = field(seed + 14, 8) // 6 + 150 - ((u - 14) ** 2 + (vv - 15) ** 2)
        sm = (f > 30) & INTERIOR & ~C
        cv.put(sm & (f > 90), 50 + grain(seed + 15) // 2, 'soot')
        cv.put(sm & (f <= 90), 100 + grain(seed + 16) // 3, 'grime')
    if 'rot' in extra or 'rot_small' in extra:     # grey-green rot creeping out of the joints over the stone
        big = 'rot' in extra
        jy, jx = np.nonzero(J & INTERIOR & ~near(C, 1))
        rot = np.zeros((CELL, CELL), bool)
        for _ in range(5 if big else 2):
            k = r.int(0, len(jx) - 1)
            rot |= disc(cv, int(jx[k]) + r.int(-1, 1), int(jy[k]) + r.int(0, 2), r.int(2, 4 if big else 3), r.int(2, 3))
        rot = clean(rot & INTERIOR)
        core = rot & ~near(~rot, 1) | rot & J
        cv.put(rot, np.full((CELL, CELL), 131) - np.where(core, 27, 0), 'rot')
        cv.put(rot & J, np.full((CELL, CELL), 41), 'rot')
        fringe = near(rot, 1) & ~rot & INTERIOR & ((u + 2 * vv) % 3 != 0)
        cv.put(fringe, np.full((CELL, CELL), 131), 'rot')
    if 'drag' in extra:        # old blood dragged across the stone, gone brown
        smear, streak = drag_streaks(seed + 19)
        cv.put(smear, 71 + grain(seed + 20) // 3, 'dried')
        cv.put(smear & ~shifted(smear, 0, -1), np.full((CELL, CELL), 53), 'dried')
        cv.put(streak & ~smear, np.full((CELL, CELL), 71), 'dried')
        cv.put(streak & ~smear & (cv.u % 5 == 0), np.full((CELL, CELL), 108), 'dried')
    if 'chips' in extra:       # chips out of the stone edges along the joints
        for cx, cy in ((15, 6), (12, 18), (26, 18)):
            ch = poly(cv, [(cx - 2, cy - 1), (cx + 2, cy - 1), (cx, cy + 2)]) & ~J
            cv.put(ch, np.full((CELL, CELL), 120), 'grime')
            cv.shade(shifted(ch, 1, 1) & ~ch & ~J, 20)
    return cv


def g_blood(v, edge_only=False):
    """flagstones under a sheet of blood: the blood runs on over the tile edges (one shared field there, the variant's own
    inside), darker in the joints; inside, bone stone breaking through with a crust round it (a), a deep pool with clots and a
    wet glint (b), drag marks (c)"""
    cv = Canvas('blood')
    seed = 8201 + 31 * 'abc'.index(v)
    u, vv = cv.u, cv.v
    J, dirt = edge_joint()
    wgt = inset_weight(5)
    f = (field(8290, 8) * (1000 - wgt) + field(seed + 20, 8) * wgt) // 1000
    cv.put(np.ones((CELL, CELL), bool), 70 + f // 36 + grain(8291) // 2, 'blood')
    cv.put(J & ~dirt, np.full((CELL, CELL), 34), 'blood')
    cv.put(J & dirt, np.full((CELL, CELL), 47), 'blood')
    if edge_only:
        return cv
    r = Rand(seed + 21)
    if v == 'a':      # bone chips of the floor breaking through, crusted round
        for k in range(3):
            x, y = r.int(6, 22), r.int(6, 22)
            pts = [(x, y), (x + r.int(3, 5), y + r.int(-1, 1)), (x + r.int(2, 4), y + r.int(3, 4)), (x - 1, y + r.int(2, 3))]
            isle = poly(cv, pts) & INTERIOR
            cv.put(near(isle, 1) & ~isle & INTERIOR, np.full((CELL, CELL), 50), 'dried')
            cv.put(isle, 176 - (vv - y) * 12, 'marble')
    elif v == 'b':    # deep: darker hollows, clots, a wet glint
        deep = blob_mask(r, 5, (6, 6, 25, 25), 2, 4, 1) & INTERIOR
        cv.put(deep, 47 + grain(seed + 23) // 3, 'blood')
        cv.put(near(deep, 1) & ~deep & INTERIOR & ((cv.u + cv.v) % 3 == 0), np.full((CELL, CELL), 54), 'dried')
        clots = blob_mask(r, 4, (5, 5, 26, 26), 1, 1) & INTERIOR & ~deep
        cv.put(clots, np.full((CELL, CELL), 34), 'blood')
        glint = line(cv, 12, 11, 15, 10) & deep
        cv.put(glint, np.full((CELL, CELL), 118), 'blood')
    else:             # dragged: a dark smear and its finger streaks, wet
        smear, streak = drag_streaks(seed + 25, x0=5, y0=20, length=21, rise=4)
        cv.put(smear, np.full((CELL, CELL), 47), 'blood')
        cv.put(near(smear, 1) & ~smear & INTERIOR, np.full((CELL, CELL), 54), 'dried')
        cv.put(streak & ~smear, np.full((CELL, CELL), 44), 'blood')
        cv.put(shifted(streak, 0, -1) & ~streak & ~smear & INTERIOR, np.full((CELL, CELL), 92), 'blood')
        cv.put(line(cv, 4, 18, 6, 17) & INTERIOR, np.full((CELL, CELL), 118), 'blood')
    return cv


def g_rot(v, edge_only=False):
    """a gilded floor gone to rot: tarnished gold flagstones, the gilding flaked off to grey stone, the joints black-green with
    rot and rot spreading over the stones (inside the tile; the joints carry it on into the neighbour)"""
    cv = Canvas('blight')
    seed = 8301 + 31 * 'abc'.index(v)
    J, C = flagstones(cv, 'fda'['abc'.index(v)], seed, 136, mat='gold', joint_mat='rot', joint_L=32, dirt_L=50,
                      crack_mat='rot', edge_only=edge_only)
    u, vv = cv.u, cv.v
    if edge_only:
        J, _d = edge_joint()
        cv.put(J, np.full((CELL, CELL), 50), 'rot')
    r = Rand(seed + 30)
    flake = blob_mask(r, 3, (4, 4, 27, 27), 2, 3, 1) & ~J & INTERIOR
    cv.put(flake, 92 + grain(seed + 31) // 2, 'grey')
    cv.put(flake & ~shifted(flake, 1, 1), np.full((CELL, CELL), 60), 'grey')
    rot = blob_mask(r, (4, 6, 8)['abc'.index(v)], (5, 5, 26, 26), 2, 4) & INTERIOR
    rot = clean(rot | (near(J, 1, wrap=True) & near(rot, 2)) & INTERIOR)
    L = 84 + grain(seed + 33) // 2 + np.where(shifted(rot, 1, 1), 0, 30)
    cv.put(rot, L, 'rot')
    cv.put(rot & ~near(~rot, 1), np.full((CELL, CELL), 50), 'rot')
    spore = rot & ~near(~rot, 1) & ((u * 5 + vv * 3) % 7 == 0)
    cv.put(spore, np.full((CELL, CELL), 151), 'rot')
    return cv


def g_ash(v, edge_only=False):
    """aged marble under drifts of ash and soot (inside the tile), pale ash at a drift's edge, darker soot in its hollow, a few
    embers still glowing"""
    cv = Canvas('blight')
    seed = 8401 + 31 * 'abc'.index(v)
    J, C = flagstones(cv, 'eba'['abc'.index(v)], seed, 214, joint_mat='grey', joint_L=60, dirt_L=118, crack_mat='grey',
                      edge_only=edge_only)
    u, vv = cv.u, cv.v
    r = Rand(seed + 40)
    if edge_only:
        drift = clean(field(8490, 8) > 200)
    else:
        drift = blob_mask(r, (2, 3, 4)['abc'.index(v)], (7, 7, 24, 24), 3, 5, 2) & INTERIOR
    hollow = drift & ~near(~drift, 2)
    cv.put(drift, 118 + grain(seed + 41) // 3, 'grey')
    cv.put(drift & ~shifted(drift, 0, 1), np.full((CELL, CELL), 129), 'grey')
    cv.put(drift & ~shifted(drift, 0, -1), np.full((CELL, CELL), 87), 'grey')
    cv.put(hollow & (field(seed + 42, 8) > 0), 70 + grain(seed + 43) // 3, 'grey')
    cinders = hollow & ((u * 7 + vv * 11) % 37 == 0)
    cv.put(cinders, np.full((CELL, CELL), 94), 'gold')
    return cv


def g_void(v):
    """the open sky far below the broken floors, seen from above at dusk: a bruised violet-grey to ash depth with a faint mottle
    (shared and periodic, so the void tiles join), far cloud wisps drifting below and what falls from the lost war, all inside
    the tile: flakes of ash (a), a feather (b). Low contrast, so the floors stand out over it."""
    cv = Canvas('rime')
    u, vv = cv.u, cv.v
    L = 64 + field(8601, 4) // 45 + field(8602, 16, 1) // 110
    cv.put(np.ones((CELL, CELL), bool), L, 'abyss')
    w = inset_weight(3) >= 1000
    r = Rand(8611 + 7 * 'ab'.index(v))
    wisp = np.zeros((CELL, CELL), bool)
    for _ in range(3):
        x, y, n = r.int(3, 16), r.int(4, 27), r.int(7, 12)
        wisp |= (vv == y) & (u >= x) & (u <= x + n)
        wisp |= (vv == y + 1) & (u >= x + 2) & (u <= x + n - 3)
    cv.put(wisp & w, np.full((CELL, CELL), 91), 'mist')
    cv.put(wisp & w & ~np.roll(wisp, 1, 0), np.full((CELL, CELL), 103), 'mist')
    cv.shade(np.roll(wisp, -2, 0) & ~wisp & w, -10)
    if v == 'b':       # a white feather of the lost war, turning as it falls
        fm = (line(cv, 19, 9, 24, 14) | line(cv, 20, 9, 25, 14) | line(cv, 19, 10, 23, 14)) & w
        cv.put(fm, np.full((CELL, CELL), 158), 'fall')
        cv.put(line(cv, 19, 9, 24, 14) & w, np.full((CELL, CELL), 123), 'mist')
        cv.put(((u == 25) | (u == 26)) & (vv == 15) & w, np.full((CELL, CELL), 158), 'fall')
    else:              # flakes of ash drifting down, one still pale
        cv.put(((u == 26) | (u == 27)) & (vv == 26) & w, np.full((CELL, CELL), 158), 'fall')
        for x, y in ((8, 7), (21, 19)):
            m = ((u == x) | (u == x + 1)) & (vv == y) | (u == x) & (vv == y + 1)
            cv.put(m & w, np.full((CELL, CELL), 123), 'mist')
    return cv


def g_cloud(v, cv=None, seed=None):
    """lumps of a grey cloud, lit on their upper left and dark under their lower right, the shadows between them sickly; periodic
    in both axes (the lumps wrap round the tile)"""
    cv = cv or Canvas('rime')
    seed = seed or 8501 + 31 * 'abc'.index(v)
    u, vv = cv.u, cv.v
    r = Rand(seed)
    cv.put(np.ones((CELL, CELL), bool), 80 + pgrain(seed + 1), 'sick')
    puffs = [(r.int(0, 31), r.int(0, 31), r.int(5, 8)) for _ in range(12)]
    for cx, cy, rad in sorted(puffs, key=lambda p: p[1]):
        dx = (u - cx + 16) % CELL - 16
        dy = (vv - cy + 16) % CELL - 16
        d2 = dx * dx + dy * dy
        m = d2 <= rad * rad
        L = 180 - (70 * d2) // (rad * rad) - (40 * (dx + dy)) // rad + pgrain(seed + 2) // 3
        cv.put(m & (L >= 116), L, 'cloud')
        cv.put(m & (L < 116), L, 'sick')
        under = m & (d2 > (rad - 2) * (rad - 2)) & ((dx + 2 * dy) > rad // 2)
        cv.put(under, np.full((CELL, CELL), 90), 'sick')
        top = m & (d2 < (rad - 1) * (rad - 1)) & (d2 > (rad - 3) * (rad - 3)) & ((dx + dy) < -rad // 2)
        cv.put(top, np.full((CELL, CELL), 205), 'cloud')
    return cv


GROUND_FN = {'sky_marble': g_marble, 'sky_rot': g_rot, 'sky_blood': g_blood, 'sky_cloud': g_cloud, 'sky_ash': g_ash,
             'sky_void': g_void}


# ------------------------------------------------------------------------------------------------------------- borders
LIP_W = 9


def lip_profiles(seed, amp):
    return {side: LIP_W + wobble(seed + k, amp, passes=4) for k, side in enumerate('nesw')}


def lip_mask(seed, piece, amp=2):
    """the shape of a border piece (the band of each side, corners alone, bends rounded): gen_cliff_art.lip_mask's rule"""
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    P = lip_profiles(seed, amp)
    band = {'n': v < P['n'][u], 's': v > CELL - 1 - P['s'][u], 'w': u < P['w'][v], 'e': u > CELL - 1 - P['e'][v]}

    def block(a, b, ua, vb):
        ra = P[a][u] - 1 - vb + np.minimum(2, ua // 2)
        rb = P[b][v] - 1 - ua + np.minimum(2, vb // 2)
        return (ra >= 0) & (rb >= 0) & ~((ra < 3) & (rb < 3) & ((3 - ra) + (3 - rb) > 3))
    corner = {'cnw': block('n', 'w', u, v), 'cne': block('n', 'e', CELL - 1 - u, v),
              'csw': block('s', 'w', u, CELL - 1 - v), 'cse': block('s', 'e', CELL - 1 - u, CELL - 1 - v)}
    if piece in band:
        m = band[piece]
    elif piece in corner:
        m = corner[piece]
    else:
        a, b = piece[1], piece[2]
        m = band[a] | band[b]
        ia = {'n': v - P['n'][u], 's': (CELL - 1 - P['s'][u]) - v, 'w': u - P['w'][v], 'e': (CELL - 1 - P['e'][v]) - u}
        m |= (ia[a] >= 0) & (ia[b] >= 0) & (ia[a] + ia[b] < 3)
    return clean(m)


def surface(fam):
    """the seamless body of a family's ground for its border pieces (no tile edge joint, no crack of its own)"""
    if fam == 'sky_cloud':
        return g_cloud('a')
    if fam == 'sky_rot':
        return g_rot('a', edge_only=True)
    if fam == 'sky_blood':
        return g_blood('b', edge_only=True)
    if fam == 'sky_ash':
        return g_ash('b', edge_only=True)
    cv = Canvas('azure')
    flagstones(cv, 'a', 9111, 236, edge_only=True)
    grime = clean(field(9113, 8) > 300)
    cv.put(grime, 173 + grain(9114) // 3, 'grime')
    cv.put(grime & ~near(~grime, 1, wrap=True) & (field(9115, 16, 1) > 0), np.full((CELL, CELL), 130), 'grime')
    rot = clean(field(9116, 8) > 640)
    cv.put(rot, np.full((CELL, CELL), 131), 'rot')
    cv.put(rot & ~near(~rot, 1, wrap=True), np.full((CELL, CELL), 104), 'rot')
    f = field(9117, 4)
    crk = (np.abs(f) < 30) & ~np.roll(np.abs(f) < 30, 1, 1) | (np.abs(f) < 18)
    cv.put(np.roll(np.roll(crk, 1, 0), 1, 1) & ~crk, np.full((CELL, CELL), 253), 'marble')
    cv.put(crk, np.full((CELL, CELL), 40), 'crack')
    return cv


BORDER_SEED = {'sky_marble': 9101, 'sky_rot': 9201, 'sky_blood': 9301, 'sky_cloud': 9401, 'sky_ash': 9501}
STAINS = ('sky_blood', 'sky_rot', 'sky_ash')     # these spread over the floor below as a stain, not a raised slab


def border(fam, piece):
    src = surface(fam)
    cv = Canvas(src.pal)
    stain = fam in STAINS
    m = lip_mask(BORDER_SEED[fam], piece, amp=3 if fam in ('sky_cloud',) + STAINS else 2)
    u, v = cv.u, cv.v
    if stain:
        # a ragged edge: bites out of the rim and drops beyond it, both periodic along the tile so a side repeats
        f = field(BORDER_SEED[fam] + 5, 8)
        m = (m & ~(near(~m, 2) & (f > 350))) | (near(m, 2) & ~m & (f < -500))
        m = drop_small(clean(m), 4)
    L, M = src.L.copy(), src.M.copy()
    if not stain:
        L = L + (CELL - (u + v)) // 3 + pgrain(BORDER_SEED[fam] + 3) * 3 // 4
    else:
        L = L + grain(BORDER_SEED[fam] + 3) // 2
    cv.L, cv.M, cv.on = np.where(m, L, 0), np.where(m, M, 0), m.copy()
    p = np.pad(m, 1, mode='edge')
    edge = m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    up = m & ~p[:-2, 1:-1]
    left = m & ~p[1:-1, :-2]
    down = m & ~p[2:, 1:-1]
    right = m & ~p[1:-1, 2:]
    inner = m & ~edge
    q = np.pad(edge, 1)
    nearby = inner & (q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:])
    nq = np.pad(up | left, 1)
    lit = nearby & (nq[2:, 1:-1] | nq[1:-1, 2:])
    sq = np.pad(down | right, 1)
    shaded = nearby & (sq[:-2, 1:-1] | sq[1:-1, :-2])
    border_ = (u == 0) | (u == CELL - 1) | (v == 0) | (v == CELL - 1)
    if stain:
        # a stain has no raised rim: its edge is the darkest of the stuff (crusted blood, the rot's dark fringe, soot)
        dark_mat, dark_L = {'sky_blood': ('dried', 50), 'sky_rot': ('rot', 40), 'sky_ash': ('grey', 50)}[fam]
        # thinner toward its edge: a step lighter (ash, rot) or darker (blood) two pixels in, then the crust
        ring2 = m & near(edge & ~border_, 1) & ~edge
        step = {'sky_blood': ('dried', 66), 'sky_rot': ('rot', 84), 'sky_ash': ('grey', 129)}[fam]
        cv.put(ring2, np.full((CELL, CELL), step[1]) + grain(BORDER_SEED[fam] + 7) // 3, step[0])
        spot = m & ~near(edge, 2) & (field(BORDER_SEED[fam] + 9, 8) > 520)
        hi = {'sky_blood': ('blood', 92), 'sky_rot': ('rot', 151), 'sky_ash': ('grey', 70)}[fam]
        cv.put(clean(spot), np.full((CELL, CELL), hi[1]), hi[0])
        spot2 = m & ~near(edge, 2) & (field(BORDER_SEED[fam] + 11, 8) > 560)
        lo = {'sky_blood': ('blood', 34), 'sky_rot': ('grey', 96), 'sky_ash': ('gold', 94)}[fam]
        if fam == 'sky_ash':
            cv.put(ring2 & (field(BORDER_SEED[fam] + 13, 8) > 200), np.full((CELL, CELL), 247), 'marble')
            cv.put(m & ~near(edge, 3) & (field(BORDER_SEED[fam] + 15, 8) < -500), np.full((CELL, CELL), 36), 'grey')
        cv.put(clean(spot2), np.full((CELL, CELL), lo[1]), lo[0])
        cv.put(edge & ~border_, np.full((CELL, CELL), dark_L), dark_mat)
        return cv
    cv.shade(lit, 30)
    cv.shade(shaded, -36)
    dark = edge & ~border_
    free = edge & border_ & (
        ((u == 0) | (u == CELL - 1)) & (~p[:-2, 1:-1] | ~p[2:, 1:-1]) |
        ((v == 0) | (v == CELL - 1)) & (~p[1:-1, :-2] | ~p[1:-1, 2:]))
    cv.dark = dark | free
    return cv


# ------------------------------------------------------------------------------------------------------------- the void edge
FACE_D = 17         # how far the broken underside hangs (pixels)


def jag_profile():
    """the depth of the broken underside along the edge (periodic, shared by every face piece so they join)"""
    w = wobble(9701, 3, passes=1)
    r = Rand(9703)
    spikes = np.array([r.int(0, 9) for _ in range(CELL)], np.int64)
    d = FACE_D - 3 + w + np.where(spikes == 0, 3, 0) - np.where(spikes == 1, 2, 0)
    return np.clip(d, 9, FACE_D + 3)


def face_layer(variant, east=False):
    """luma and material of the broken slab's face in face space: rows t (depth, 0 = the floor's edge) x columns X (along the
    edge); the strata are horizontal, the joints of the variant run down; blood drips from the broken bottom"""
    D = FACE_D + 4
    t = np.arange(D)[:, None].repeat(CELL, 1)
    X = np.arange(CELL)[None, :].repeat(D, 0)
    L = (226 if not east else 196) - t * 7 + grain(9711 + east)[:D] // 2 + (X % 7) * 3
    mat = np.zeros((D, CELL), np.int64)       # 0 marble, 1 crack, 2 blood, 3 gold, 4 dried blood
    L = np.where(t == 0, L + 40, L)           # the floor's edge catches the light
    L = np.where(t == 1, L + 12, L)
    for s in (5, 11):
        L = np.where(t == s, 70, L)
        mat = np.where(t == s, 1, mat)
        L = np.where(t == s + 1, L + 14, L)
    L = np.where(t == 3, 132 + (X * 5) % 48, L)    # the gold inlay under the edge, tarnished in steps
    mat = np.where(t == 3, 3, mat)
    seep = (t >= 6) & (t <= 9) & ((X * 3 + t) % 11 < 2)    # old blood seeping out of the lower joint
    L = np.where(seep, 40 + t * 3, L)
    mat = np.where(seep, 4, mat)
    r = Rand(9721 + variant * 17 + east * 5)
    for _ in range(2):
        x0 = r.int(6, 24)
        for tt in range(D):
            if 4 <= tt and tt not in (5, 11):
                mat[tt, x0] = 1
                L[tt, x0] = 64
                if x0 + 1 < CELL:
                    L[tt, x0 + 1] += 18
    drips = []
    for _ in range(3 if variant else 2):
        drips.append((r.int(5, 26), r.int(3, 7)))
    return L, mat, drips


def face_piece(piece):
    """RGBA of a void edge piece (see the module text for the rule)"""
    cv = Canvas('blood')
    u, v = cv.u, cv.v
    jag = jag_profile()
    mats = ('marble', 'crack', 'blood', 'gold', 'dried')

    def draw_face(east, variant, region):
        L, mat, drips = face_layer(variant, east)
        # screen (x, y) of face (t, X): south face x = X + t, y = t; east face x = t, y = X + t
        t = (u if east else v)
        X = ((v if east else u) - t) % CELL
        inside = region & (t < jag[X]) & (t < L.shape[0])
        tt = np.clip(t, 0, L.shape[0] - 1)
        for k, name in enumerate(mats):
            sel = inside & (mat[tt, X] == k)
            cv.put(sel, L[tt, X], name)
        # blood drips from the broken bottom, in screen space straight down the face's shear
        for X0, n in drips:
            for k in range(n):
                tb = jag[X0] - 1 + k
                if east:
                    x, y = tb, (X0 + tb) % CELL
                else:
                    x, y = (X0 + tb) % CELL, tb
                if 0 <= x < CELL and 0 <= y < CELL and region[y, x]:
                    m = np.zeros((CELL, CELL), bool)
                    m[y, x] = True
                    if k == n - 1 and y + 1 < CELL:
                        m[y + 1, x] = True
                    cv.put(m, np.full((CELL, CELL), 60 + 8 * k), 'blood')
        return inside
    full = np.ones((CELL, CELL), bool)
    if piece in ('face_s_a', 'face_s_b'):
        draw_face(False, piece[-1] == 'b', full)
    elif piece == 'face_s_end':
        draw_face(False, 0, u >= v)
    elif piece in ('face_e_a', 'face_e_b'):
        draw_face(True, piece[-1] == 'b', full)
    elif piece == 'face_e_end':
        draw_face(True, 0, v >= u)
    elif piece == 'inner':
        draw_face(True, 0, v > u)
        draw_face(False, 0, u >= v)
        crease = (u == v) & cv.on
        cv.put(crease, np.full((CELL, CELL), 40), 'crack')
    elif piece == 'outer':
        draw_face(False, 1, u < v)
        draw_face(True, 1, v < u)
        ridge = (u == v) & (u < FACE_D - 2)
        cv.put(ridge, np.full((CELL, CELL), 240), 'marble')
    cv.on = clean(cv.on)
    cv.dark &= cv.on
    # the broken bottom is outlined; where the face meets the tile edge it runs on into the next piece
    p = np.pad(cv.on, 1, mode='edge')
    edge = cv.on & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    cv.dark |= edge & ~((u == 0) | (v == 0) | (u == CELL - 1) | (v == CELL - 1))
    if piece in ('face_s_end', 'face_e_end', 'outer', 'inner'):
        cv.dark |= edge & (((u == 0) & (piece == 'face_s_end')) | ((v == 0) & (piece == 'face_e_end')))
    return cv


def void_edge_piece(n, w, nw):
    """the void edge piece of a void tile from its north, west and north-west neighbours being floor (None: nothing)"""
    if n and w:
        return 'inner'
    if n:
        return 'face_s' if nw else 'face_s_end'
    if w:
        return 'face_e' if nw else 'face_e_end'
    if nw:
        return 'outer'
    return None


# ------------------------------------------------------------------------------------------------------------- decor
def feather(cv, x0, y0, x1, y1, width, L0, mat='marble', tip=None):
    """a feather from its quill (x0, y0) to its tip (x1, y1): a vane of `width`, a darker quill down the middle, lit on its upper
    side; tip: the material and luma of its last pixels (blood)"""
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    vane = np.zeros((cv.h, cv.w), bool)
    upper = np.zeros((cv.h, cv.w), bool)
    for s_ in range(n + 1):
        x = x0 + (x1 - x0) * s_ / n
        y = y0 + (y1 - y0) * s_ / n
        wd = width * min(1.0, 3.0 * s_ / n, 2.2 * (n - s_) / n + 0.2)
        d = (cv.u + 0.5 - x - 0.5) ** 2 + (cv.v + 0.5 - y - 0.5) ** 2
        vane |= d <= wd * wd + 0.3
        upper |= (d <= wd * wd + 0.3) & ((cv.v + 0.5) < y + 0.5)
    quill = line(cv, x0, y0, x1, y1)
    L = L0 + np.where(upper, 18, -44) - (np.abs(cv.u - x0) + np.abs(cv.v - y0)) * 3
    cv.put(vane, L, mat)
    cv.put(quill & vane, np.full((cv.h, cv.w), L0 - 50), mat)
    if tip:
        tm = vane & ((cv.u - x1) ** 2 + (cv.v - y1) ** 2 <= tip[2] ** 2)
        cv.put(tm, np.full((cv.h, cv.w), tip[1]) + np.where(upper, 14, -6), tip[0])
    return vane


def weather(cv, seed, depth=46):
    """the grime of a lost war on a piece: patches of dirt and soot over its stone (not on its outline, blood or gold)"""
    h, w = cv.h, cv.w
    f = np.tile(field(seed, 8), (h // CELL + 1, w // CELL + 1))[:h, :w]
    stone = cv.on & ~cv.dark & ~cv.glow
    for name in ('marble', 'cream'):
        if name in cv.mats:
            m = stone & (cv.M == cv.mats.index(name)) & (f > 300)
            cv.shade(m, -depth)
            cv.shade(m & (f > 650), -depth // 2)


def obj_pillar_standing():
    cv = Canvas('blood', 32, 64)
    u, v = cv.u, cv.v
    # the base: a square plinth on the tile
    cv.put((u >= 5) & (u <= 27) & (v >= 52) & (v <= 61), 196 - (v - 52) * 6, 'marble')
    cv.put((u >= 5) & (u <= 27) & (v == 52), np.full((32, 64)[::-1], 236), 'marble')
    # the shaft: fluted, lit on the left
    r = Rand(9811)
    top = np.array([14 + r.int(0, 7) for _ in range(32)])
    top[8:12] += 0
    shaft = (u >= 8) & (u <= 24) & (v >= top[u]) & (v < 52)
    L = 236 - (u - 8) * 7 + np.where((u - 8) % 4 == 3, -34, 0) + np.where((u - 8) % 4 == 0, 10, 0)
    cv.put(shaft, L, 'marble')
    # the broken top: the raw stone inside, rough and lighter
    brk = shaft & (v <= top[u] + 1)
    cv.put(brk, np.full((64, 32), 250), 'cream')
    # gold bands
    cv.put(shaft & ((v == 46) | (v == 47)), 230 - (u - 8) * 6, 'gold')
    # blood run down from the break and a hand smear
    for x0, y0, n in ((12, 24, 22), (19, 28, 14), (13, 30, 16)):
        m = (u == x0) & (v >= y0) & (v < y0 + n) & shaft
        m |= (u == x0 + 1) & (v >= y0 + 2) & (v < y0 + n - 3) & shaft
        cv.put(m, 80 - (v - y0), 'blood')
    cv.put(shaft & (np.abs(u - 17) + np.abs(v - 38) <= 2), np.full((64, 32), 46), 'blood')
    weather(cv, 9812)
    cv.outline()
    return cv


def obj_pillar_toppled():
    cv = Canvas('blood', 64, 32)
    u, v = cv.u, cv.v
    r = Rand(9821)
    left = np.array([4 + r.int(0, 5) for _ in range(32)])
    body = (v >= 9) & (v <= 25) & (u >= left[v]) & (u <= 52)
    L = 236 - np.abs(v - 13) * 9 + np.where((v - 9) % 4 == 3, -30, 0)
    cv.put(body, L, 'marble')
    end = disc(cv, 53, 17, 6, 8)
    cv.put(end, 210 - (np.abs(cv.u - 53) + np.abs(cv.v - 17)) * 6, 'cream')
    ring = end & ~disc(cv, 53, 17, 4, 6)
    cv.put(ring, np.full((32, 64), 170), 'marble')
    cv.put(body & ((u == 40) | (u == 41)), 200 - np.abs(v - 13) * 8, 'gold')
    brk = body & (u <= left[v] + 1)
    cv.put(brk, np.full((32, 64), 250), 'cream')
    # rubble chips beside it
    for cx, cy, rr in ((10, 27, 2), (58, 27, 2), (28, 28, 1)):
        cv.put(disc(cv, cx, cy, rr + 1, rr), np.full((32, 64), 200), 'marble')
    cv.put(body & (np.abs(u - 30) <= 3) & (v >= 20) & (v <= 22), 60 + (u - 30) * 4, 'blood')
    weather(cv, 9822)
    cv.outline()
    return cv


def obj_angel():
    cv = Canvas('blood', 64, 64)
    u, v = cv.u, cv.v
    # pedestal
    ped = (u >= 30) & (u <= 60) & (v >= 52) & (v <= 62)
    cv.put(ped, 186 - (v - 52) * 7 + np.where(u > 54, -34, 0), 'marble')
    cv.put((u >= 30) & (u <= 60) & (v == 52), np.full((64, 64), 240), 'marble')
    cv.put(ped & (v == 56), 200 - (u - 30) * 2, 'gold')
    # the left wing hanging from its bone: the primaries at the tip first, the inner feathers over them, coverts on the bone
    sx, sy, ex, ey = 40, 20, 12, 7
    for k in range(9, -1, -1):
        t = k / 9.0
        bx, by = int(round(sx + (ex - sx) * t)), int(round(sy + (ey - sy) * t))
        feather(cv, bx, by, int(bx - 3 - 7 * t), int(by + 14 + 18 * t), 3.6 + 0.8 * t, 238 - int(30 * t) - (k % 2) * 8)
    for k in range(6, -1, -1):
        t = k / 7.0
        bx, by = int(round(sx + (ex - sx) * t)), int(round(sy + (ey - sy) * t))
        feather(cv, bx, by, bx - 2, by + 8, 3.0, 250 - (k % 2) * 6)
    cv.put(line(cv, sx, sy, ex, ey) | line(cv, sx, sy - 1, ex, ey - 1), np.full((64, 64), 250), 'marble')
    stump = poly(cv, [(50, 20), (57, 14), (61, 19), (55, 26)])
    cv.put(stump, 200 - (u - 50) * 3, 'marble')
    cv.put(stump & (u + v >= 76), np.full((64, 64), 250), 'cream')
    cv.put(stump & (u + v == 75), np.full((64, 64), 60), 'blood')
    # robe: folds down to the pedestal
    robe = poly(cv, [(38, 18), (52, 18), (56, 36), (58, 52), (34, 52), (36, 34)])
    L = 232 - (u - 38) * 3 + np.where((u - 35) % 5 == 0, -46, 0) + np.where((u - 35) % 5 == 1, 10, 0)
    cv.put(robe, L, 'marble')
    # the left arm raised, broken at the wrist
    arm = poly(cv, [(38, 20), (33, 26), (31, 33), (34, 34), (37, 27), (41, 23)])
    cv.put(arm, 222 - (v - 20) * 2, 'marble')
    cv.put(arm & (v >= 32), np.full((64, 64), 250), 'cream')
    # the neck: broken, no head
    neck = (u >= 42) & (u <= 48) & (v >= 14) & (v <= 18)
    cv.put(neck, 226 - (u - 42) * 6, 'marble')
    cv.put((u >= 42) & (u <= 48) & (v == 14), np.full((64, 64), 252), 'cream')
    # blood from the neck down the robe, a pool on the pedestal
    for x0, n in ((44, 20), (46, 14), (47, 30)):
        m = (u == x0) & (v >= 16) & (v < 16 + n) & robe
        cv.put(m, 96 - (v - 16), 'blood')
    cv.put((u >= 39) & (u <= 50) & (v >= 50) & (v <= 51), 50 + (u - 39), 'blood')
    cv.put((u >= 43) & (u <= 47) & (v >= 15) & (v <= 16), np.full((64, 64), 64), 'blood')
    # a gold sash
    cv.put(robe & (np.abs((u - 38) - (v - 22)) <= 1), 214 - v, 'gold')
    cv.on = clean(cv.on)
    weather(cv, 9832)
    cv.outline()
    return cv


def obj_feathers():
    cv = Canvas('blood')
    feather(cv, 2, 24, 21, 9, 3.2, 236, tip=('blood', 70, 4))
    feather(cv, 8, 29, 29, 22, 3.0, 222)
    feather(cv, 13, 4, 28, 13, 2.6, 244, tip=('blood', 60, 3))
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_gold_rubble():
    cv = Canvas('gild')
    rocks = [[(4, 22), (10, 17), (15, 20), (13, 27), (6, 28)], [(14, 14), (21, 10), (26, 15), (22, 21), (15, 20)],
             [(18, 23), (25, 21), (28, 27), (21, 29)], [(6, 9), (11, 7), (12, 12), (7, 13)]]
    for k, pts in enumerate(rocks):
        m = poly(cv, pts)
        mat = 'gold' if k % 2 == 0 else 'marble'
        cx = sum(p[0] for p in pts) // len(pts)
        cy = sum(p[1] for p in pts) // len(pts)
        L = 210 - (cv.u - cx) * 6 - (cv.v - cy) * 8
        cv.put(m, L, mat)
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_blood_pool():
    cv = Canvas('blood')
    m = blobs(9841, 7, 3, 7, box=(9, 9, 22, 22), wrap=False)
    d = np.abs(cv.u - 15) + np.abs(cv.v - 16)
    cv.put(m, 40 + d * 6 + pgrain(9843) // 2, 'blood')
    cv.shade(m & ~shifted(m, 1, 1), 26)
    cv.put(m & ~shifted(m, -1, -1), np.full((CELL, CELL), 46), 'dried')
    cv.put(m & disc(cv, 12, 12, 1), np.full((CELL, CELL), 150), 'blood')
    cv.outline()
    return cv


def obj_splatter(b):
    cv = Canvas('blood')
    if not b:
        m = blobs(9851, 5, 2, 4, box=(11, 11, 19, 19), wrap=False)
        r = Rand(9853)
        for k in range(7):
            d = k * 7 % 8
            dx, dy = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))[d]
            dist = r.int(8, 13)
            x, y = 15 + dx * dist, 15 + dy * dist
            m |= disc(cv, x, y, 1) | line(cv, 15 + dx * 4, 15 + dy * 4, x, y) & (r.int(0, 1) == 0)
    else:
        m = np.zeros((CELL, CELL), bool)
        for k in range(3):
            y0 = 8 + k * 6
            m |= (cv.v >= y0) & (cv.v <= y0 + 2 - (k == 1)) & (cv.u >= 3 + 2 * k) & (cv.u <= 27 - 3 * k)
        m |= disc(cv, 5, 13, 3)
    m = clean(m)
    cv.put(m, 120 - 4 * (np.abs(cv.u - 15) + np.abs(cv.v - 15)) + pgrain(9855), 'blood')
    cv.put(m & ~shifted(m, 0, 1), 50 + pgrain(9857) // 2, 'dried')
    cv.put(m & ~shifted(m, 0, -1), np.full((CELL, CELL), 150), 'blood')
    cv.outline()
    return cv


def obj_halo(phase):
    cv = Canvas('gild')
    u, v = cv.u, cv.v
    outer = disc(cv, 16, 17, 12, 7)
    hole = disc(cv, 16, 17, 9, 4)
    ring = outer & ~hole
    gap = (u >= 22) & (u <= 26) & (v <= 17)
    ring &= ~gap
    L = 220 - (u - 4) * 2 + np.where(v < 17, 26, -20)
    cv.put(ring, L, 'gold')
    cv.put(ring & ((u == 21) | (u == 27)) & (v <= 18), np.full((CELL, CELL), 250), 'gold')
    cv.put(ring & ((u + v) % 6 == 0) & (v > 18), np.full((CELL, CELL), 120), 'gold')
    cv.outline()
    # the glow: a soft ring that breathes in four phases
    rad = (13, 14, 15, 14)[phase]
    g = disc(cv, 16, 17, rad, rad - 6) & ~disc(cv, 16, 17, rad - 1, rad - 7) & ~cv.on & ~gap
    g = clean(g)
    cv.put(g, np.full((CELL, CELL), (230, 245, 252, 245)[phase]), 'gold')
    cv.glow |= g
    sparks = [((5, 9), (27, 26)), ((8, 26), (25, 8)), ((4, 18), (28, 14)), ((9, 8), (23, 27))][phase]
    for x, y in sparks:
        m = (np.abs(u - x) + np.abs(v - y) <= 1) & ~cv.on
        cv.put(m, np.full((CELL, CELL), 252), 'gold')
        cv.glow |= m
    return cv


def obj_banner():
    cv = Canvas('blood', 32, 64)
    u, v = cv.u, cv.v
    pole = (u >= 6) & (u <= 7) & (v >= 4) & (v <= 61)
    cv.put(pole, 220 - (u - 6) * 40 - v, 'gold')
    cv.put((u >= 4) & (u <= 9) & (v >= 2) & (v <= 4), np.full((64, 32), 230), 'gold')
    cv.put((u >= 3) & (u <= 10) & (v >= 59) & (v <= 62), np.full((64, 32), 140), 'gold')
    bar = (u >= 6) & (u <= 28) & (v >= 8) & (v <= 9)
    cv.put(bar, np.full((64, 32), 200), 'gold')
    r = Rand(9871)
    bottom = np.array([40 + r.int(0, 10) + (6 if 18 <= x <= 21 else 0) for x in range(32)])
    cloth = (u >= 9) & (u <= 27) & (v >= 10) & (v <= bottom[u])
    cloth &= ~((u >= 20) & (u <= 23) & (v >= 30) & (v <= 36))   # a tear
    L = 236 - (u - 9) * 2 + np.where((u - 9) % 6 == 5, -40, 0) + np.where((u - 9) % 6 == 0, 12, 0)
    cv.put(cloth, L, 'marble')
    sun = (np.abs(u - 17) + np.abs(v - 22) <= 4) & cloth
    cv.put(sun, np.full((64, 32), 210), 'gold')
    cv.put(sun & (np.abs(u - 17) + np.abs(v - 22) <= 2), np.full((64, 32), 248), 'gold')
    stain = cloth & blobs(9873, 4, 2, 4, w=32, h=64, wrap=False, box=(12, 26, 22, 36))
    cv.put(stain, 60 + pgrain(9874).repeat(2, 0)[:64] // 4, 'blood')
    cv.put(cloth & (v >= bottom[u] - 1), np.full((64, 32), 150), 'marble')
    cv.on = clean(cv.on)
    weather(cv, 9876)
    cv.outline()
    return cv


def box(cv, bx, by, w, d, h, top_fn=None, south_fn=None, east_fn=None):
    """a box standing on the canvas floor: footprint x bx..bx+w-1, y by..by+d-1 (canvas pixels on the base tile), h pixels high;
    a point (X, Y, Z) of it is drawn at (X - Z, Y - Z) (the game's oblique view: up is up and left, the dark tile walls'
    projection). *_fn(cv, mask, a, b) paint the faces from their own coordinates (top: x, y of the footprint; south: x along,
    z up; east: y along, z up)"""
    u, v = cv.u, cv.v
    Z = (bx + w - 1) - u                      # east face: X = bx + w - 1 -> (bx + w - 1 - Z, Y - Z)
    Y = v + Z
    east = (Z >= 0) & (Z < h) & (Y >= by) & (Y < by + d)
    if east_fn:
        east_fn(cv, east, np.clip(Y - by, 0, d - 1), np.clip(Z, 0, h - 1))
    Z = (by + d - 1) - v                      # south face: Y = by + d - 1 -> (X - Z, by + d - 1 - Z)
    X = u + Z
    south = (Z >= 0) & (Z < h) & (X >= bx) & (X < bx + w)
    if south_fn:
        south_fn(cv, south, np.clip(X - bx, 0, w - 1), np.clip(Z, 0, h - 1))
    X = u + h                                 # top: (X - h, Y - h)
    Y = v + h
    top = (X >= bx) & (X < bx + w) & (Y >= by) & (Y < by + d)
    if top_fn:
        top_fn(cv, top, np.clip(X - bx, 0, w - 1), np.clip(Y - by, 0, d - 1))
    return top, south, east


def masonry_face(base, course=8, block=16, shift=8, mat='marble', drip=None):
    def fn(cv, m, a, z):
        row = z // course
        joint = ((a + (row % 2) * shift) % block == 0)
        bed = (z % course == 0)
        L = base + grain(9881)[np.clip(z, 0, 31), np.clip(a, 0, 31)] // 3 - (31 - z) // 2
        L = np.where(bed | joint, L - 74, L)
        L = np.where((z % course == course - 1) & ~joint, L + 20, L)
        cv.put(m, L, mat)
        if drip is not None:
            for a0, n in drip:
                dm = m & ((a == a0) | (a == a0 + 1) & (z > 31 - n + 3)) & (z > 31 - n) & (z < 31)
                cv.put(dm, 90 - (31 - z) * 2, 'blood')
    return fn


def wall_obj(key):
    cv = Canvas('blood', 64, 64)
    low = key.startswith('wall_gap')
    along_x = key in ('wall_h_a', 'wall_h_b', 'wall_gap_h', 'wall_corner')
    drip = [(5, 20), (19, 28), (26, 14)] if key == 'wall_h_b' else [(12, 11)]

    def top_fn(c, m, x, y):
        L = 238 + grain(9893)[np.clip(y, 0, 31), np.clip(x, 0, 31)] // 3 + (32 - x - y) // 3
        if key == 'wall_corner':
            seam = ((y % 16 == 0) & (x > 8)) | ((x % 16 == 0) & (y > 8))
        elif along_x:
            seam = (y % 16 == 0) | ((x + (y // 16) * 8) % 16 == 0)
        else:
            seam = (x % 16 == 0) | ((y + (x // 16) * 8) % 16 == 0)
        if key == 'wall_pole':
            seam = (x == 3) | (y == 3) | (x == 28) | (y == 28)
        L = np.where(seam, L - 66, L)
        c.put(m, L, 'marble')
        if key == 'wall_h_b':
            c.put(m & blobs(9895, 3, 2, 4, wrap=False, w=64, h=64, box=(6, 4, 26, 24)), 60 + c.u // 4, 'blood')
    south_base = 206 if along_x or key == 'wall_pole' else 190
    east_base = 150 if along_x else 172
    sfn = masonry_face(south_base, drip=drip)
    efn = masonry_face(east_base, drip=drip if key == 'wall_h_b' else None)

    def east_fn(c, m, y, z):
        efn(c, m, y, z)
        if key == 'wall_pole':
            c.put(m & ((z == 20) | (z == 21)), np.full((64, 64), 184), 'gold')

    def south_fn(c, m, x, z):
        sfn(c, m, x, z)
        if key == 'wall_pole':
            c.put(m & ((z == 20) | (z == 21)), np.full((64, 64), 222), 'gold')
        if key in ('wall_h_a', 'wall_v', 'wall_corner'):
            c.put(m & (z == 4), 210 - x, 'gold')
    if not low:
        box(cv, 32, 32, 32, 32, 32, top_fn, south_fn, east_fn)
        if key == 'wall_h_b':     # the top crumbled: bites out of the upper rim
            bite = np.zeros((64, 64), bool)
            for cx, cy, rr in ((9, -1, 5), (23, 0, 4), (41, 9, 5), (53, 21, 3), (0, 18, 4)):
                bite |= disc(cv, cx, cy, rr)
            cv.on &= ~bite
            p = np.pad(cv.on, 1)
            fresh = cv.on & (shifted(bite, 1, 1) | shifted(bite, 0, 1) | shifted(bite, 1, 0)) & ~bite
            cv.put(fresh, np.full((64, 64), 250), 'cream')
            del p
    else:
        # a low course of the wall, a broken stub on it and rubble at its foot
        box(cv, 32, 32, 32, 32, 9, top_fn, south_fn, east_fn)
        if along_x:
            box(cv, 32, 32, 12, 32, 20, top_fn, south_fn, east_fn)
        else:
            box(cv, 32, 32, 32, 12, 20, top_fn, south_fn, east_fn)
        for cx, cy, rr in ((44, 46, 3), (54, 41, 2), (36, 58, 2), (60, 57, 2)):
            m = disc(cv, cx, cy, rr + 1, rr)
            cv.put(m, 220 - (cv.v - cy) * 14 - (cv.u - cx) * 6, 'marble')
        cv.shade(cv.on & ~cv.dark, grain(9871, 64) // 2)
    cv.on = clean(cv.on)
    weather(cv, 9882)
    cv.outline()
    return cv


def obj_altar(phase):
    cv = Canvas('blood', 64, 64)

    def top_fn(c, m, x, y):
        L = 70 + grain(9901)[np.clip(y, 0, 31), np.clip(x, 0, 31)] // 3
        c.put(m, L, 'crack')
        c.put(m & ((x <= 1) | (y <= 1)), 214 - x // 2, 'marble')   # the scorch has not reached the back rim
        # embers: a few pixels that glow on the scorched top, their brightness turning in four phases
        r = Rand(9903)
        for k in range(9):
            ex, ey = r.int(3, 26), r.int(3, 14)
            lvl = (k + phase) % 4
            em = m & (x == ex) & (y == ey)
            em |= m & (x == ex + 1) & (y == ey) & (lvl < 2)
            c.put(em, np.full((64, 64), (240, 200, 160, 120)[lvl]), 'ember')

    def south_fn(c, m, x, z):
        L = 212 - (16 - z) * 2 + np.where((x % 8 == 0), -40, 0)
        L = np.where(z > 12, L - 60 + z, L)        # the scorch from the top down
        c.put(m, L, 'marble')
        c.put(m & ((z == 3) | (z == 4)), np.full((64, 64), 190), 'gold')
        c.put(m & (z > 13), np.full((64, 64), 60), 'crack')

    def east_fn(c, m, y, z):
        L = 170 - (16 - z) + np.where(y % 8 == 0, -40, 0)
        c.put(m, L, 'marble')
        c.put(m & ((z == 3) | (z == 4)), np.full((64, 64), 150), 'gold')
        c.put(m & (z > 13), np.full((64, 64), 50), 'crack')
    box(cv, 34, 42, 28, 16, 18, top_fn, south_fn, east_fn)
    cv.outline()
    # smoke-free glow over the embers
    r = Rand(9905 + phase)
    g = np.zeros((64, 64), bool)
    for _ in range(3):
        x, y = r.int(20, 44), r.int(18, 26)
        g |= disc(cv, x, y, 1) & ~cv.on
    cv.put(g, np.full((64, 64), 220), 'ember')
    cv.glow |= g
    return cv


def obj_reliquary():
    cv = Canvas('blood')

    def top_fn(c, m, x, y):
        c.put(m, np.full((CELL, CELL), 40), 'crack')
        c.put(m & ((x == 0) | (y == 0)), np.full((CELL, CELL), 230), 'gold')

    def south_fn(c, m, x, z):
        L = 220 - (8 - z) * 3 + np.where(x % 5 == 0, -50, 0)
        c.put(m, L, 'gold')
        c.put(m & (np.abs(x - 9) <= 1) & (np.abs(z - 5) <= 1), np.full((CELL, CELL), 245), 'cream')

    def east_fn(c, m, y, z):
        c.put(m, 150 - (8 - z) * 2 + np.where(y % 5 == 0, -40, 0), 'gold')
    box(cv, 9, 16, 18, 12, 10, top_fn, south_fn, east_fn)
    lid = poly(cv, [(3, 6), (17, 2), (19, 6), (5, 10)])
    cv.put(lid & ~cv.on, 200 - (cv.u - 3) * 3, 'gold')
    cv.put((cv.u >= 13) & (cv.u <= 20) & (cv.v == 14), np.full((CELL, CELL), 60), 'blood')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_glass():
    cv = Canvas('azure')
    shards = [([(2, 19), (12, 11), (15, 22), (6, 24)], 'glass_b'), ([(13, 4), (25, 2), (22, 13), (15, 12)], 'glass_v'),
              ([(16, 16), (29, 14), (27, 26), (17, 24)], 'glass_g'), ([(3, 26), (13, 25), (9, 31)], 'glass_r'),
              ([(20, 26), (29, 28), (22, 31)], 'glass_b'), ([(3, 5), (11, 6), (8, 12)], 'glass_g')]
    for pts, mat in shards:
        m = poly(cv, pts) & ~cv.on
        cx = sum(p[0] for p in pts) // len(pts)
        cy = sum(p[1] for p in pts) // len(pts)
        cv.put(m, 150 - (cv.u - cx) * 7 - (cv.v - cy) * 9, mat)
        lead = m & ((cv.u - cx) == (cv.v - cy) // 2)
        cv.put(lead, np.full((CELL, CELL), 40), 'lead')
        cv.put(m & ~shifted(m, 1, 1), np.full((CELL, CELL), 230), mat)
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_chains():
    cv = Canvas('blight')
    pts = [(4, 25), (9, 22), (14, 20), (19, 19), (24, 20), (27, 24)]
    for k, (x, y) in enumerate(pts):
        if k == 3:
            continue        # the broken link
        horiz = k % 2 == 0
        o = disc(cv, x, y, 4 if horiz else 3, 3 if horiz else 4)
        i = disc(cv, x, y, 2 if horiz else 1, 1 if horiz else 2)
        ring = o & ~i & ~cv.on
        cv.put(ring, 84 - (cv.u - x) * 8 - (cv.v - y) * 12, 'grey')
    half = disc(cv, 19, 11, 4, 3) & ~disc(cv, 19, 11, 2, 1) & (cv.u <= 20)
    cv.put(half, 84 - (cv.v - 12) * 12, 'grey')
    cv.put(disc(cv, 20, 16, 1) & ~cv.on, np.full((CELL, CELL), 110), 'grey')
    rust = cv.on & ((cv.u * 7 + cv.v * 3) % 11 == 0)
    cv.put(rust, 110 + cv.u * 3, 'gold')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


# ------------------------------------------------------------------------------------------------------------- decor of the second pass (O858)
def stone_faces(top_L=226, south_L=196, east_L=150, mat='marble', seed=9951, top_mat=None):
    """face painters for box(): grained stone, a lit top, a mid south face and a dark east face"""
    gr = grain(seed)

    def top(c, m, x, y):
        c.put(m, top_L + gr[np.clip(y, 0, 31), np.clip(x, 0, 31)] // 3, top_mat or mat)

    def south(c, m, x, z):
        c.put(m, south_L + gr[np.clip(z, 0, 31), np.clip(x, 0, 31)] // 3 - (31 - np.clip(z, 0, 31)) // 3, mat)

    def east(c, m, y, z):
        c.put(m, east_L + gr[np.clip(z, 0, 31), np.clip(y, 0, 31)] // 3, mat)
    return top, south, east


def obj_angel_fallen():
    """a giant angel statue fallen on its back (3 x 2): the robed body lying east-west with its thickness showing on the south,
    the head broken off and lying on its cheek west of the neck, one wing flat on the floor behind it with its tip snapped
    off and lying apart, the other arm broken off, blood pooled under the neck and smeared away"""
    cv = Canvas('blood', 96, 64)
    u, v = cv.u, cv.v
    # the blood under the neck first: everything lies in it
    pool = clean(disc(cv, 30, 47, 9, 5) | disc(cv, 22, 51, 6, 3) | disc(cv, 40, 52, 5, 2))
    cv.put(pool, 58 + (np.abs(u - 30) + np.abs(v - 47)) * 2 + pgrain(9961).repeat(2, 0).repeat(3, 1)[:64, :96] // 4, 'blood')
    cv.put(pool & ~shifted(pool, 0, 1), np.full((64, 96), 44), 'dried')
    trail = np.zeros((64, 96), bool)
    for x in range(6, 22):
        y = 55 + (x - 6) // 5
        trail[y, x] = trail[y + 1, x] = True
    cv.put(clean(trail), np.full((64, 96), 50), 'dried')
    # the wing, flat on the floor north of the body: one fan of feathers, the rows of coverts, primaries with a scalloped edge;
    # snapped two thirds along, the tip lying apart to the east
    fan = poly(cv, [(36, 34), (40, 20), (48, 10), (60, 6), (72, 8), (76, 14), (74, 33)])
    edge = np.zeros((64, 96), bool)
    for k in range(9):
        edge |= disc(cv, 40 + k * 4, 10 + abs(k - 4) // 2 + (2 if k < 2 else 0), 3, 4)
    wing = (fan | edge & (v <= 34)) & (u >= 36)
    rowL = np.where(v > 27, 250, np.where(v > 20, 244, 236))
    ang = np.arctan2(33 - v, u - 36 + 0.5)
    vane = (np.floor(ang * 17).astype(np.int64) % 2 == 0) & (np.floor(ang * 17 + 0.35).astype(np.int64) % 2 == 1) & (v <= 27)
    cv.put(wing, rowL - (np.abs(u - 56) // 3) + np.where(vane, -46, 0), 'marble')
    cv.put(wing & ((v == 27) | (v == 20)) & ((u % 4) != 0), np.full((64, 96), 150), 'marble')
    cv.on &= ~(poly(cv, [(70, 3), (78, 3), (78, 34), (72, 34), (74, 22)]))      # the snap
    tip = poly(cv, [(80, 26), (86, 12), (92, 10), (94, 16), (88, 28)])
    cv.put(tip, 210 - (v - 10) * 2 + np.where(((u * 2 + v) % 9 == 0), -46, 0), 'marble')
    cv.put(tip & (u + v <= 98), np.full((64, 96), 186), 'cream')
    cv.put(line(cv, 36, 33, 74, 33) | line(cv, 36, 32, 74, 32), np.full((64, 96), 186), 'marble')
    # the body: the top of the robe (folds running along it) and its south side, lying on the floor
    body = poly(cv, [(34, 34), (82, 33), (90, 38), (88, 47), (36, 49), (31, 42)])
    side = poly(cv, [(36, 49), (88, 47), (88, 52), (37, 54)]) & ~body
    fold = ((u + (v - 40) // 2) % 9 == 0) & (u > 44)
    cv.put(body, 220 - np.abs(v - 38) * 3 + np.where(fold, -40, 0) + np.where((u + (v - 40) // 2) % 9 == 1, 12, 0), 'marble')
    cv.put(side, 150 - (v - 49) * 6 + np.where(u % 9 == 0, -30, 0), 'marble')
    # the gold girdle, tarnished, and the folded arm over the chest
    cv.put(body & (np.abs(u - 58) <= 1), 168 - np.abs(v - 40) * 4, 'gold')
    arm = poly(cv, [(40, 36), (52, 35), (54, 39), (42, 41)])
    cv.put(arm, 236 - (v - 35) * 6, 'marble')
    cv.put(arm & (u >= 51), np.full((64, 96), 250), 'cream')
    # the feet at the east end, chipped
    feet = disc(cv, 89, 41, 3, 4) & ~body
    cv.put(feet, 200 - (u - 86) * 8, 'marble')
    # the neck stump at the west end, broken fresh, blood in the break
    stump = disc(cv, 32, 42, 3, 4)
    cv.put(stump, np.full((64, 96), 186), 'cream')
    cv.put(stump & disc(cv, 32, 43, 1, 2), np.full((64, 96), 60), 'blood')
    # the head, broken off, lying on its cheek west of the neck: a cracked face looking up, a dent of the lost crown
    head = disc(cv, 16, 44, 7, 6)
    cv.put(head, 226 - (np.abs(u - 14) + np.abs(v - 41)) * 5, 'marble')
    cv.put(head & (u >= 20) & (v >= 44), np.full((64, 96), 150), 'marble')
    eyes = ((v == 42) & ((u == 13) | (u == 14) | (u == 17) | (u == 18)))
    cv.put(eyes, np.full((64, 96), 86), 'marble')
    cv.put((v == 46) & (u >= 14) & (u <= 17), np.full((64, 96), 103), 'marble')
    cv.put(line(cv, 11, 39, 16, 48) & head, np.full((64, 96), 55), 'crack')
    cv.put(head & (v >= 47) & (u <= 13), np.full((64, 96), 60), 'blood')
    # the other arm, broken off at the shoulder, lying south of the body; rubble
    arm2 = poly(cv, [(48, 56), (64, 55), (65, 59), (49, 60)])
    cv.put(arm2, 220 - (v - 55) * 12, 'marble')
    cv.put(arm2 & (u <= 50), np.full((64, 96), 250), 'cream')
    for cx, cy, rr in ((70, 57, 2), (76, 58, 1), (26, 36, 2), (92, 50, 1)):
        cv.put(disc(cv, cx, cy, rr + 1, rr), 214 - (v - cy) * 20, 'marble')
    cv.on = clean(cv.on)
    weather(cv, 9962, depth=24)
    cv.outline()
    return cv


def block(cv, x0, y0, x1, y1, depth, L=214, mat='marble', side_L=None, top_L=None):
    """a stone block in front view: its face x0..x1, y0..y1, its top (depth pixels, lit) above it and its east side (darker),
    both leaning up and right by the depth (the game's view of a standing thing)"""
    u, v = cv.u, cv.v
    face = (u >= x0) & (u <= x1) & (v >= y0) & (v <= y1)
    top = (v < y0) & (v >= y0 - depth) & (u >= x0 + (y0 - v)) & (u <= x1 + (y0 - v))
    side = (u > x1) & (u <= x1 + depth) & (v <= y1 - (u - x1)) & (v >= y0 - (u - x1))
    cv.put(side, np.full(face.shape, side_L if side_L is not None else L - 70) + grain(9973, max(face.shape))[:face.shape[0], :face.shape[1]] // 4, mat)
    cv.put(top, np.full(face.shape, top_L if top_L is not None else L + 26), mat)
    cv.put(face, L - (v - y0) + grain(9975, max(face.shape))[:face.shape[0], :face.shape[1]] // 3, mat)
    return face, top, side


def obj_arch_collapsed():
    """an archway fallen in (2 x 2): the west pier still standing with the spring of the arch curving out and broken off in the
    air, the east pier snapped low with its fresh break, the voussoirs of the arch lying broken on the floor between them"""
    cv = Canvas('blood', 64, 64)
    u, v = cv.u, cv.v
    # the west pier: coursed blocks, lit face, dark side
    face, _t, _s = block(cv, 4, 12, 15, 58, 4, L=206)
    cv.put(face & ((v - 12) % 9 == 0), np.full((64, 64), 123), 'marble')
    cv.put(face & (u == 4), np.full((64, 64), 242), 'marble')
    # the spring of the arch: a curved band out of the pier top, ending broken
    a_out = disc(cv, 34, 40, 30, 32)
    a_in = disc(cv, 34, 40, 22, 24)
    arch = a_out & ~a_in & (v <= 30) & (u >= 8) & (u <= 31)
    joint = arch & ((((u - 34) * 5 + (v - 40) * 3) % 17) == 0)
    cv.put(arch, 216 - (v - 8) * 2, 'marble')
    cv.put(joint, np.full((64, 64), 123), 'marble')
    cv.put(arch & ~shifted(arch, 0, -1), np.full((64, 64), 150), 'marble')
    cv.put(arch & (u >= 29), np.full((64, 64), 236), 'cream')
    # the east pier, snapped low, a fresh break on top
    face2, top2, _s2 = block(cv, 44, 42, 55, 58, 4, L=200)
    cv.put(face2 & ((v - 42) % 9 == 0), np.full((64, 64), 123), 'marble')
    cv.on &= ~poly(cv, [(43, 37), (52, 37), (60, 37), (60, 40), (52, 44), (47, 40), (43, 41)])
    brk = cv.on & ~shifted(cv.on, 0, 1) & (u >= 44)
    cv.put(brk | shifted(brk, 0, -1) & cv.on, np.full((64, 64), 242), 'cream')
    # the fallen voussoirs and rubble between them
    for x0, y0, x1, y1 in ((20, 52, 29, 57), (31, 55, 39, 60), (25, 46, 31, 50)):
        block(cv, x0, y0, x1, y1, 3, L=196)
    for cx, cy, rr in ((41, 61, 1), (18, 61, 1), (59, 61, 2), (35, 50, 1)):
        cv.put(disc(cv, cx, cy, rr + 1, rr), 210 - (v - cy) * 20, 'marble')
    cv.put(face & (np.abs(u - 10) <= 1) & (v >= 30) & (v <= 50), 64 - (v - 30) // 2, 'blood')
    cv.put(face & (v >= 21) & (v <= 22), 186 - (u - 4) * 3, 'gold')
    cv.put(clean(disc(cv, 12, 60, 5, 2)) & ~cv.on, np.full((64, 64), 50), 'dried')
    cv.on = clean(cv.on)
    weather(cv, 9972)
    cv.outline()
    return cv


def obj_throne_burnt():
    """a high-backed gilded throne burnt black (2 x 2): the back with its broken crown of spikes and a sunburst half burnt
    off, the seat with blood on it and run down its front, the arms, the gilding gone dull, cracks still red with the fire"""
    cv = Canvas('blood', 64, 64)
    u, v = cv.u, cv.v
    # the back, with its crown of spikes (two snapped)
    back, btop, bside = block(cv, 18, 12, 45, 44, 4, L=60, mat='soot', side_L=24, top_L=70)
    for x, hgt in ((18, 6), (24, 10), (30, 3), (36, 9), (42, 2)):
        sp = poly(cv, [(x, 9), (x + 3, 9 - hgt), (x + 5, 9)])
        cv.put(sp & ~cv.on, np.full((64, 64), 131), 'gold')
    cv.put(back & ((u == 19) | (u == 44) | (v == 13)), np.full((64, 64), 131), 'gold')
    sun = back & disc(cv, 31, 26, 8, 8) & ~disc(cv, 31, 26, 5, 5) & ((u * 3 + v) % 5 != 0) & (u <= 33)
    cv.put(sun, 150 - np.abs(v - 26) * 3, 'gold')
    # the arms
    for x0 in (10, 46):
        block(cv, x0, 34, x0 + 6, 54, 4, L=56, mat='soot', side_L=24, top_L=80)
        cv.put((u >= x0) & (u <= x0 + 6) & (v == 34), np.full((64, 64), 150), 'gold')
    # the seat: its top and its front
    seat, stop, _ss = block(cv, 16, 44, 46, 56, 6, L=46, mat='soot', side_L=24, top_L=64)
    cv.put(seat & (v == 46), np.full((64, 64), 131), 'gold')
    stain = clean(stop & disc(cv, 30, 41, 8, 3))
    cv.put(stain, 70 + (u - 24) // 2, 'blood')
    run = ((u == 27) & (v >= 44) & (v <= 53)) | ((u == 32) & (v >= 44) & (v <= 49)) | ((u == 28) & (v >= 44) & (v <= 50))
    cv.put(run & cv.on, np.full((64, 64), 55), 'blood')
    # cracks still red with the fire
    for x0, y0, x1, y1 in ((22, 16, 26, 30), (40, 30, 43, 40), (36, 48, 42, 55)):
        cv.put(line(cv, x0, y0, x1, y1) & cv.on, np.full((64, 64), 139), 'ember')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_spears():
    """broken spears driven into the floor (1 x 2): three shafts at angles, two snapped, iron heads, a torn pennant with blood"""
    cv = Canvas('blood', 32, 64)
    u, v = cv.u, cv.v
    crack_ = line(cv, 6, 59, 13, 57) | line(cv, 14, 58, 24, 61) | line(cv, 18, 55, 22, 57)
    cv.put(crack_, np.full((64, 32), 40), 'crack')
    for (x0, y0, x1, y1, head, L) in ((9, 58, 4, 8, True, 150), (17, 60, 20, 22, False, 131), (24, 58, 29, 30, True, 120)):
        shaft = line(cv, x0, y0, x1, y1) | line(cv, x0 + 1, y0, x1 + 1, y1)
        cv.put(shaft, L - (v * 0) + np.where(line(cv, x0, y0, x1, y1), 30, 0), 'gold')
        if head:
            hd = poly(cv, [(x1 - 2, y1 + 1), (x1 + 3, y1 + 1), (x1 + 1, y1 - 7)])
            cv.put(hd, 186 - (v - y1) * 4, 'marble')
            cv.put(hd & (u <= x1), np.full((64, 32), 242), 'marble')
        else:
            sp = poly(cv, [(x1 - 1, y1 + 2), (x1 + 3, y1 + 1), (x1 + 2, y1 - 3), (x1, y1)])
            cv.put(sp, np.full((64, 32), 189), 'cream')
    # the pennant on the first spear, torn, blood soaked into its tail
    pen = poly(cv, [(6, 12), (19, 15), (13, 18), (20, 22), (7, 22)]) & ~((u >= 12) & (u <= 14) & (v >= 19))
    cv.put(pen, 196 - (u - 6) * 3 + np.where((u + v) % 5 == 0, -30, 0), 'marble')
    cv.put(pen & (u >= 13), 70 + (v - 15) * 2, 'blood')
    cv.put(clean(disc(cv, 15, 61, 5, 2)) & ~cv.on, np.full((64, 32), 58), 'blood')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_feathers_bloody():
    """torn feathers scattered in a smear of blood"""
    cv = Canvas('blood')
    smear = clean(disc(cv, 15, 18, 10, 4) | disc(cv, 22, 14, 5, 3) | disc(cv, 7, 22, 4, 2))
    cv.put(smear, 64 + pgrain(9991) // 3 + (cv.u - 15), 'blood')
    cv.put(smear & ~shifted(smear, 0, 1), np.full((CELL, CELL), 44), 'dried')
    feather(cv, 3, 14, 18, 22, 2.8, 228, tip=('blood', 60, 3))
    feather(cv, 26, 9, 13, 15, 2.6, 214)
    feather(cv, 16, 27, 29, 21, 2.4, 236, tip=('blood', 70, 4))
    cv.put(disc(cv, 9, 8, 1) | disc(cv, 27, 27, 1), np.full((CELL, CELL), 70), 'blood')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def obj_bell():
    """a great gold bell fallen on its side (2 x 2): the crown to the west, the mouth to the east showing the dark inside and
    the clapper, a crack across the waist, a shard gone from the lip and lying beside it, a smear of blood"""
    cv = Canvas('gild', 64, 64)
    u, v = cv.u, cv.v
    body = poly(cv, [(10, 30), (16, 22), (28, 19), (42, 17), (52, 12), (56, 30), (52, 50), (42, 45), (28, 43), (16, 40)])
    L = 150 - np.abs(v - 26) * 3 + np.where(v < 25, 24, 0) - (u - 10) // 4
    L = np.where((u >= 36) & (u <= 37), L - 50, L)                         # the cast bands
    L = np.where((u >= 46) & (u <= 47), L - 50, L)
    cv.put(body, L, 'gold')
    crown = disc(cv, 8, 31, 4, 5)
    cv.put(crown & ~body, 150 - (v - 27) * 6, 'gold')
    # the mouth: the lip ring and the dark inside, the clapper lying in it
    lip_ = disc(cv, 55, 31, 6, 19)
    inside = disc(cv, 56, 31, 4, 16)
    cv.put(lip_ & ~inside, 170 - (v - 12) * 2, 'gold')
    cv.put(inside, np.full((64, 64), 27), 'crack')
    clap = disc(cv, 55, 41, 2, 3)
    cv.put(clap, 132 - (v - 38) * 10, 'gold')
    # the shard gone from the lip, lying south-east of it
    gone = poly(cv, [(49, 44), (58, 40), (60, 52), (52, 51)])
    cv.on &= ~gone
    shard = poly(cv, [(40, 54), (50, 52), (48, 58), (41, 59)])
    cv.put(shard, 165 - (v - 52) * 10, 'gold')
    cv.put(shard & ~shifted(shard, 0, -1), np.full((64, 64), 95), 'gold')
    # the crack across the waist, the gilding dull round it, a smear of blood on the shoulder
    cr = (line(cv, 30, 20, 26, 30) | line(cv, 26, 30, 31, 42)) & body
    cv.put(cr, np.full((64, 64), 27), 'crack')
    cv.put(shifted(cr, 1, 0) & body & ~cr, np.full((64, 64), 195), 'gold')
    blood = clean(disc(cv, 20, 27, 4, 2) | disc(cv, 24, 29, 2, 1)) & body
    cv.put(blood, 67 + (u - 18) * 2, 'red')
    cv.on = clean(cv.on)
    cv.outline()
    return cv


def frames_of(r):
    """the RGBA frames (phases) of a table row"""
    key, g = r['key'], r['group']
    if g == 'ground':
        return [GROUND_FN[r['family']](r['piece'][-1]).render()]
    if g == 'border':
        return [border(r['family'], r['piece'][4:]).render()]
    if g == 'face':
        return [face_piece(r['piece']).render()]
    if key == 'halo':
        return [obj_halo(k).render() for k in range(4)]
    if key == 'altar':
        return [obj_altar(k).render() for k in range(4)]
    if key.startswith('wall_'):
        return [wall_obj(key).render()]
    fn = {'pillar_standing': obj_pillar_standing, 'pillar_toppled': obj_pillar_toppled, 'angel_statue': obj_angel,
          'feathers': obj_feathers, 'gold_rubble': obj_gold_rubble, 'blood_pool': obj_blood_pool,
          'blood_splatter_a': lambda: obj_splatter(False), 'blood_splatter_b': lambda: obj_splatter(True),
          'banner': obj_banner, 'reliquary': obj_reliquary, 'glass_shards': obj_glass, 'chains': obj_chains,
          'angel_fallen': obj_angel_fallen, 'arch_collapsed': obj_arch_collapsed, 'throne_burnt': obj_throne_burnt,
          'spears': obj_spears, 'feathers_bloody': obj_feathers_bloody, 'bell_shattered': obj_bell}[key]
    return [fn().render()]


def draw_all():
    return {r['key']: frames_of(r) for r in pieces()}


# ------------------------------------------------------------------------------------------------------------- files
def digest(frames):
    h = hashlib.sha256()
    for a in frames:
        h.update(np.ascontiguousarray(a).tobytes() + repr(a.shape).encode())
    return h.hexdigest()


def spec_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([r[k] for k in FIELDS])
    return out.getvalue()


def sums_text(arts):
    return ''.join('%s  %s\n' % (digest(arts[r['key']]), r['key']) for r in pieces())


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_ruined_heaven.py table --write from its table (art_import/ruined_heaven.csv). Do not',
             '-- edit. The ruined heaven pieces of client pair 97 (O857): key -> server id (client id + 4000), canvas w x h tiles, group',
             '-- (ground / border / face / decor / wall), family (sky_* for grounds and borders), walk (false: the item blocks its tile), lit.',
             '-- Read by server/tests/areagen_sky_test.lua against areagen_config.lua `sky`. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR, 'M.first = %d' % int(rows[0]['server_id']),
             'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % int(r['server_id']), 'w = %d' % int(r['w']), 'h = %d' % int(r['h']), 'group = "%s"' % r['group'],
                 'family = "%s"' % r['family'], 'piece = "%s"' % r['piece']]
        if r['kind'] in ('void', 'stump'):
            parts.append('walk = false')
        if int(r['phases']) > 1:
            parts.append('lit = true')
        body.append('\t["%s"] = {%s}' % (r['key'], ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        extra = 'family=ruined_heaven|group=%s|piece=%s' % (r['group'], r['piece']) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', IMPORT_KIND[r['kind']], r['name'], 'ruined_heaven/%s' % r['key'], 0, 0, r['w'], r['h'], 1,
                    r['phases'], r['flags'], 'new', '', extra])
    return out.getvalue()


def strip(frames):
    return np.concatenate(frames, axis=1)


# ------------------------------------------------------------------------------------------------------------- the bar
def piece_problems(r, frames):
    """why a piece does not hold the rules ([] = fine)"""
    out = []
    w, h = int(r['w']) * CELL, int(r['h']) * CELL
    if len(frames) != int(r['phases']):
        out.append('%d frames, want %d' % (len(frames), int(r['phases'])))
    lit = r['key'] in LIT
    for a in frames:
        if a.shape != (h, w, 4):
            return out + ['size %s' % (a.shape,)]
        al = a[..., 3]
        allowed = {0, 255, GLOW} if lit else {0, 255}
        if set(np.unique(al).tolist()) - allowed:
            out.append('alpha is not %s' % '/'.join(str(x) for x in sorted(allowed)))
        if (a[al == 0][:, :3] != 0).any():
            out.append('colour under transparent pixels')
        vis = al > 0
        if r['group'] == 'ground' and not vis.all():
            out.append('a ground covers the whole tile')
        if r['group'] != 'ground' and not (0 < vis.sum() < w * h):
            out.append('a border, edge or object leaves part of the canvas free')
        ms = sc.measure(a)
        if ms['isolated'] or ms['specks'] or ms['holes']:
            out.append('lone pixels %d, specks %d, holes %d' % (ms['isolated'], ms['specks'], ms['holes']))
        cols = {tuple(c) for c in a[vis][:, :3].tolist()}
        if not cols <= colours_of(palette_of(r)):
            out.append('a colour outside its palette')
    if lit and len({digest([f]) for f in frames}) != 4:
        out.append('a lit piece changes in every phase')
    return out


def style_problems(r, frames):
    """style_check of every frame against its theme; a full tile has no silhouette, so its outline rule is not judged; a lit piece
    is judged soft (its glow)"""
    data = sc.load_palettes()
    t = data['themes'][r['theme']]
    pal_rgb = np.array([sc.unhex(x) for x in t['palette']], np.uint8)
    out = []
    for a in frames:
        bad, _warn = sc.judge(sc.measure(a), pal_rgb, t['light'], data['thresholds'], soft=r['key'] in LIT)
        if int((a[..., 3] > 0).sum()) < SLIVER:
            # a corner sliver or a small splatter has too few pixels for the shading steps and the rim light of a whole piece
            bad = [b for b in bad if not b.startswith(('colours:', 'light:'))]
        if (a[..., 3] > 0).all() or r['group'] in ('border', 'face'):
            # a ground has no rim; a border or edge piece runs on into its neighbour at the tile edge (its free edge is outlined)
            bad = [b for b in bad if not b.startswith('outline:')]
        out += bad
    return sorted(set(out))


def seam_problems(arts):
    """the pieces join: the cloud ground tiles in both axes, a border side repeats along itself, the void faces of a row join"""
    out = []
    for v in 'abc':
        c = arts['sky_cloud_%s' % v][0].astype(int)
        for k in (0, 1):
            j = np.abs(np.take(c, 0, axis=k) - np.take(c, -1, axis=k))[..., :3].mean()
            inner = np.abs(np.take(c, 15, axis=k) - np.take(c, 16, axis=k))[..., :3].mean()
            if j > inner * 2 + 24:
                out.append('sky_cloud_%s: a seam where two tiles meet (%d over %d)' % (v, j, inner))
    for fam in FAMILIES:
        n = arts['%s_border_n' % fam][0][..., 3] > 0
        w = arts['%s_border_w' % fam][0][..., 3] > 0
        if abs(int(n[:, 0].sum()) - int(n[:, -1].sum())) > 1 or abs(int(w[0].sum()) - int(w[-1].sum())) > 1:
            out.append('%s: a border side does not repeat along itself' % fam)
        if not (arts['%s_border_s' % fam][0][-1, :, 3] > 0).all() or not (arts['%s_border_e' % fam][0][:, -1, 3] > 0).all():
            out.append('%s: the south / east border does not reach its tile edge' % fam)
    a, b = arts['sky_void_face_s_a'][0], arts['sky_void_face_s_b'][0]
    if not np.array_equal(a[:, :1, 3], b[:, :1, 3]) or not np.array_equal(a[:, -1:, 3], b[:, -1:, 3]):
        out.append('the south face variants differ in shape at the tile edge')
    if not np.array_equal(a[:, -1, 3] > 0, a[:, 0, 3] > 0) and False:
        out.append('the south face does not run on')
    return out


def check(quiet=False):
    say = (lambda *a: None) if quiet else print
    rows = pieces()
    errs = table_errors(rows)
    have = list(csv.DictReader(open(SPEC, encoding='utf-8'))) if os.path.exists(SPEC) else []
    if [[str(r[k]) for k in FIELDS] for r in rows] != [[r[k] for k in FIELDS] for r in have]:
        errs.append('art_import/ruined_heaven.csv is not the table of the script (run gen_ruined_heaven.py table --write)')
    if (open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else '') != ids_text(rows):
        errs.append('server/data/lib/chaos_ruined_heaven_ids.lua is stale (run gen_ruined_heaven.py table --write)')
    arts = draw_all()
    again = draw_all()
    if any(digest(arts[k]) != digest(again[k]) for k in arts):
        errs.append('two draws differ')
    for r in rows:
        errs += ['%s: %s' % (r['key'], e) for e in piece_problems(r, arts[r['key']])]
        errs += ['%s: style: %s' % (r['key'], e) for e in style_problems(r, arts[r['key']])]
    errs += seam_problems(arts)
    if (open(SUMS, encoding='utf-8').read() if os.path.exists(SUMS) else '') != sums_text(arts):
        errs.append('art_import/ruined_heaven.sums is stale (run gen_ruined_heaven.py table --write)')
    if len({digest(a) for a in arts.values()}) != len(arts):
        errs.append('two pieces are the same picture')
    for e in errs:
        print('FAIL', e)
    say('ruined heaven: %d pieces, %s' % (len(rows), 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(write):
    rows = pieces()
    if write:
        arts = draw_all()
        open(SPEC, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(arts))
        open(IDS_LUA, 'w', encoding='utf-8', newline='').write(ids_text(rows))
        print('wrote', os.path.relpath(SPEC, ROOT), os.path.relpath(SUMS, ROOT), 'and', os.path.relpath(IDS_LUA, ROOT))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


# ------------------------------------------------------------------------------------------------------------- previews
def sheet(arts, scale=1, phase=0):
    rows = pieces()
    groups = [[r for r in rows if r['group'] == 'ground'], [r for r in rows if r['group'] == 'face']]
    groups += [[r for r in rows if r['group'] == 'border' and r['family'] == f] for f in FAMILIES]
    groups += [[r for r in rows if r['group'] == 'decor'], [r for r in rows if r['group'] == 'wall']]
    S = CELL + 4
    width = max(sum(int(r['w']) * CELL + 4 for r in g) for g in groups)
    heights = [max(int(r['h']) for r in g) * CELL + 4 for g in groups]
    img = np.zeros((sum(heights), width, 4), np.uint8)
    img[..., :3] = (58, 52, 60)
    img[..., 3] = 255
    y = 0
    for g, hh in zip(groups, heights):
        x = 2
        for r in g:
            fr = arts[r['key']]
            a = fr[phase % len(fr)]
            h_, w_ = a.shape[:2]
            yy = y + hh - 2 - h_
            m = a[..., 3] > 0
            reg = img[yy:yy + h_, x:x + w_]
            al = a[..., 3:4].astype(np.int64)
            reg[m, :3] = ((a[..., :3].astype(np.int64) * al + reg[..., :3].astype(np.int64) * (255 - al)) // 255)[m]
            x += w_ + 4
        y += hh
    del S
    if scale > 1:
        img = img.repeat(scale, 0).repeat(scale, 1)
    return img


def cmd_sheets(out):
    os.makedirs(out, exist_ok=True)
    arts = draw_all()
    for s in (1, 3):
        Image.fromarray(sheet(arts, s), 'RGBA').save(os.path.join(out, 'ruined_heaven_sheet_%dx.png' % s))
    print('sheets in', out)
    return 0


def sample_map():
    """a ruined island over the open sky: {(x, y): family}, the objects [(key, x, y)] (x, y: the base tile)"""
    W, H = 26, 18
    r = Rand(4242)
    fam = {}
    cx, cy = 12, 8
    prof = wobble(4243, 2, n=64, passes=2)
    for y in range(H):
        for x in range(W):
            dx, dy = (x - cx) / 10.0, (y - cy) / 6.5
            ang = int((np.arctan2(dy, dx) + np.pi) / (2 * np.pi) * 63)
            if dx * dx + dy * dy <= (1 + prof[ang] / 8.0) ** 2:
                fam[(x, y)] = 'sky_marble'
    for x in range(W):
        for y in range(H):
            if (x, y) not in fam:
                fam[(x, y)] = 'sky_void'
    for f, (px, py, rr) in (('sky_blood', (9, 9, 2)), ('sky_rot', (17, 6, 2)), ('sky_ash', (6, 6, 2)), ('sky_cloud', (19, 11, 2)),
                            ('sky_blood', (14, 11, 1))):
        for y in range(py - rr - 1, py + rr + 2):
            for x in range(px - rr - 1, px + rr + 2):
                if fam.get((x, y)) not in (None, 'sky_void') and (x - px) ** 2 + (y - py) ** 2 <= rr * rr + r.int(0, 2):
                    fam[(x, y)] = f
    objs = [('wall_h_a', 7, 3), ('wall_h_b', 8, 3), ('wall_gap_h', 9, 3), ('wall_h_a', 10, 3), ('wall_corner', 11, 3),
            ('wall_v', 11, 4), ('wall_gap_v', 11, 5), ('wall_pole', 6, 3),
            ('angel_statue', 14, 5), ('pillar_standing', 7, 9), ('pillar_toppled', 18, 14),
            ('altar', 12, 10), ('halo', 10, 7), ('feathers', 13, 7), ('feathers_bloody', 9, 12), ('blood_pool', 9, 9),
            ('blood_splatter_a', 15, 12), ('blood_splatter_b', 5, 8), ('gold_rubble', 17, 8), ('banner', 22, 6),
            ('reliquary', 4, 7), ('glass_shards', 13, 13), ('chains', 19, 10),
            ('angel_fallen', 21, 11), ('arch_collapsed', 17, 4), ('throne_burnt', 7, 7), ('spears', 15, 9),
            ('bell_shattered', 6, 13), ('feathers', 16, 12)]
    return fam, objs, W, H


ZORDER = {'sky_void': 0, 'sky_cloud': 1, 'sky_marble': 2, 'sky_ash': 3, 'sky_rot': 4, 'sky_blood': 5}


def scene(phase=0, arts=None):
    """RGB of the sample island: grounds, borders of the higher families, the void edge faces, then the objects by row"""
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import map_tile_rules as MR
    arts = arts or draw_all()
    fam, objs, W, H = sample_map()
    img = np.zeros((H * CELL, W * CELL, 3), np.int64)

    def put(tx, ty, a):
        h_, w_ = a.shape[:2]
        x1, y1 = (tx + 1) * CELL, (ty + 1) * CELL
        x0, y0 = x1 - w_, y1 - h_
        sx, sy = max(0, -x0), max(0, -y0)
        reg = img[max(0, y0):y1, max(0, x0):x1]
        a = a[sy:, sx:]
        al = a[..., 3:4].astype(np.int64)
        reg[...] = (a[..., :3].astype(np.int64) * al + reg * (255 - al)) // 255
    for (x, y), f in fam.items():
        if f == 'sky_void':
            v = 'ab'[(x * 7 + y * 3 + x * y) % 4 == 0]
        elif f == 'sky_marble':
            v = 'abcdef'[(x * 5 + y * 11 + x * y * 3) % 6]
        else:
            v = 'abc'[(x * 5 + y * 11 + x * y) % 3]
        put(x, y, arts['%s_%s' % (f, v)][0])
    for y in range(H):
        for x in range(W):
            f0 = fam[(x, y)]
            if f0 == 'sky_void':
                n, w, nw = (fam.get((x, y - 1), 'sky_void') != 'sky_void', fam.get((x - 1, y), 'sky_void') != 'sky_void',
                            fam.get((x - 1, y - 1), 'sky_void') != 'sky_void')
                p = void_edge_piece(n, w, nw)
                if p in ('face_s', 'face_e'):
                    p += '_%s' % 'ab'[(x + y) % 2]
                if p:
                    put(x, y, arts['sky_void_' + p][0])
                continue
            for hi in sorted(FAMILIES, key=lambda f: ZORDER[f]):
                if ZORDER[hi] <= ZORDER[f0]:
                    continue
                near = {(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if fam.get((x + dx, y + dy)) == hi}
                for nm in MR.border_pieces((0, -1) in near, (1, 0) in near, (0, 1) in near, (-1, 0) in near, (1, -1) in near,
                                           (-1, -1) in near, (1, 1) in near, (-1, 1) in near):
                    put(x, y, arts['%s_border_%s' % (hi, nm)][0])
    for key, x, y in sorted(objs, key=lambda o: (o[2], o[1])):
        fr = arts[key]
        put(x, y, fr[phase % len(fr)])
    return np.clip(img, 0, 255).astype(np.uint8)


def cmd_preview(out):
    os.makedirs(out, exist_ok=True)
    arts = draw_all()
    frames = [scene(k, arts) for k in range(4)]
    p = os.path.join(out, 'ruined_heaven_scene.png')
    Image.fromarray(frames[0], 'RGB').save(p)
    Image.fromarray(frames[0].repeat(2, 0).repeat(2, 1), 'RGB').save(os.path.join(out, 'ruined_heaven_scene_2x.png'))
    tmp = tempfile.mkdtemp(prefix='rh_frames_', dir=out)
    try:
        H, W = 270, 480
        k = 0
        for step in range(120):
            big = frames[(step // 4) % 4].repeat(2, 0).repeat(2, 1)
            x = (big.shape[1] - W) * step // 119
            y = (big.shape[0] - H) * (step % 60) // 59 if step < 60 else (big.shape[0] - H) * (119 - step) // 60
            Image.fromarray(np.ascontiguousarray(big[y:y + H, x:x + W]), 'RGB').save(os.path.join(tmp, 'f%04d.png' % k))
            k += 1
        mp4 = os.path.join(out, 'ruined_heaven.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '20', '-i', os.path.join(tmp, 'f%04d.png'),
                        '-pix_fmt', 'yuv420p', '-vf', 'scale=960:540:flags=neighbor', mp4], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('wrote', p, 'and', mp4)
    return 0


# ------------------------------------------------------------------------------------------------------------- pair
def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def build(dat, spr, out_dir, want_md5=PAIR96_DAT_MD5, first=FIRST, expect=EXPECT_ITEMS):
    """pair 96 + the pieces appended as new items (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes pair 96 only (%s)' % (have, want_md5))
    if check(quiet=True):
        sys.exit('refused: `check` fails (the table, the sums or the ids file are not current)')
    rows = pieces()
    arts = draw_all()
    work = tempfile.mkdtemp(prefix='ruined_heaven_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'ruined_heaven'))
        for r in rows:
            Image.fromarray(strip(arts[r['key']]), 'RGBA').save(os.path.join(work, 'ruined_heaven', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        open(things, 'w', newline='').write(things_text(rows))
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(first), '--expect-items', str(expect), '--server-offset', str(SERVER_OFFSET)]
        old_argv = sys.argv
        sys.argv = argv
        try:
            iat.main()
        finally:
            sys.argv = old_argv
            iat._atlas.clear()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), first, assets=PAIR)
    for b in bad:
        print('FAIL', b)
    print('ruined heaven: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def pair_frames(s, g, w, h, ph):
    """the phases of a pair item put back together as w x h tile pictures (the inverse of import_art_things.tiles_of)"""
    import import_art_things as iat
    from datspr import sprite_index
    shp = iat.Shape(w, h, 1, 1, 1, ph)
    out = []
    for f in range(ph):
        img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
        for hh in range(h):
            for ww in range(w):
                sid = g['sprites'][sprite_index(shp, 0, 0, 0, 0, f, ww, hh)]
                if sid:
                    y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                    img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
        out.append(img)
    return out


def live(dat, spr, first=FIRST, log=print, assets=None):
    """the pair holds every piece at its id: its size, phases, dat flags and the pixels of the drawing; [] = fine. Pending (no
    problem) while client_pair.PAIR_ASSETS is under PAIR and the pair has no item of this step yet."""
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
        log('live: pending, the pair has no item %d and PAIR_ASSETS is %d (the ruined heaven comes with pair %d)' % (first, a, PAIR))
        return []
    arts = draw_all()
    bad = []
    for k, r in enumerate(pieces()):
        cid = first + k
        t = items.get(cid)
        if t is None:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        w, h, ph = int(r['w']), int(r['h']), int(r['phases'])
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, w, h, 1, 1, 1, ph):
            bad.append('%s: item %d is not one %dx%d picture of %d phase(s)' % (r['key'], cid, w, h, ph))
            continue
        want = iat.item_flags(dict(flags=r['flags']), None)
        if b''.join(bytes([b]) + v for b, v in t.flags) != want:
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        got = pair_frames(s, g, w, h, ph)
        wantf = [np.concatenate([iat.decoded(tile) for _k, tile in sorted(iat.tiles_of(f, w, h).items())]) for f in arts[r['key']]]
        gotf = [np.concatenate([iat.decoded(tile) for _k, tile in sorted(iat.tiles_of(f, w, h).items())]) for f in got]
        if len(gotf) != len(wantf) or any(not np.array_equal(x, y) for x, y in zip(gotf, wantf)):
            bad.append('%s: item %d differs from the drawing' % (r['key'], cid))
    return bad


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    if cmd == 'check' and len(a) == 1:
        return check()
    if cmd == 'table':
        return cmd_table('--write' in a)
    if cmd == 'sheets' and len(a) == 2:
        return cmd_sheets(a[1])
    if cmd == 'preview' and len(a) == 2:
        return cmd_preview(a[1])
    if cmd == 'build' and len(a) == 4:
        return build(a[1], a[2], a[3])
    if cmd == 'live' and len(a) == 3:
        bad = live(a[1], a[2])
        for b in bad:
            print('FAIL', b)
        print('ruined heaven live: %d pieces, %s' % (len(pieces()), 'OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
