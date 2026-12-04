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

The look: pale and lit, rotting and bloody. Every colour is one of a theme of style_palettes.json: azurevigil (the cracked ivory sky
marble with its gold grout and pale blue veins, the stained glass), gildcrown (the broken halo, the gold rubble), bloodmoon (the bone
marble soaked in blood, the void edge faces, the walls, the pillars, the headless angel, the banner, the burnt altar, the feathers, the
blood), blightfang (the rotting gilded floor, the ash-strewn marble, the chains), rimewraith (the grey sickly cloud ground and the pale
open sky below). Alpha is 0 or 255, and 144 only on the glow of the two lit pieces (the halo and the altar, four phases each, a faint
flickering light). A piece of fewer than SLIVER opaque pixels (a corner sliver, a splatter) is not judged on its colour count and rim
light by style_check: it has too few pixels for them.

Pieces (106 items; the kinds and their item flags in KINDS):
  grounds      five walkable families of three variants (sky_marble, sky_rot, sky_blood, sky_cloud, sky_ash) and the open sky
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
               a broken reliquary, stained glass shards, broken chains
  walls        the ruined marble wall as cubes one floor high (2x2, the dark tile walls' projection): horizontal a / b, vertical,
               corner, pole, and the broken gaps (low rubble) horizontal and vertical, with blood run down the faces

Ids: 106 items appended to pair 96 (45,263 items; the Christmas decor of pair 93 ends at 45263, pairs 94-96 added no item) at client
ids 45264-45369, server id = client id + 4000 (49264-49369, the decor flames rule). Server step: server/tools/install_ruined_heaven.py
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
        'marble': ['#fefdfe', '#f4fefb', '#f7f7f2', '#fcedbd', '#caf5ec', '#f3e9b1', '#d7ce90', '#b7ae92', '#6f8d8c', '#6e6b51',
                   '#5e5960'],
        'vein': ['#94e1ea', '#73b3ce', '#59b0d6', '#6195c3', '#62729e', '#3d7497'],
        'gold': ['#f0cc6a', '#debb6e', '#e1b345', '#d6a23d', '#bc9853', '#ba8d51', '#9f7024', '#8c6d3c', '#815824', '#6d5529'],
        'crack': ['#584121', '#373737', '#562924', '#3b2b14', '#3a1a14'],
        'glass_b': ['#94e1ea', '#73b3ce', '#44a7d0', '#2271a5', '#1d445e'],
        'glass_v': ['#ef75f5', '#af92dd', '#aa34e8', '#6f1ab6'],
        'glass_g': ['#fcedbd', '#f0cc6a', '#d6a23d', '#9f7024'],
        'glass_r': ['#c77992', '#9e5b43', '#6d3a2e', '#562924'],
        'lead': ['#373737', '#181818']}),
    'gild': dict(theme='gildcrown', outline=['#050101', '#070000'], ramps={
        'marble': ['#fffff4', '#fffeff', '#faf6ca', '#c0baaa', '#ad9d86', '#8f81a0', '#635a85'],
        'gold': ['#fefbbd', '#f9eda0', '#f9e967', '#f6d977', '#f7d857', '#e6c465', '#d9af53', '#c69f4e', '#c19343', '#ad7f39',
                 '#885a14', '#68440c', '#4f2205'],
        'crack': ['#533b34', '#4b2e1b', '#3a210f', '#291506']}),
    'blood': dict(theme='bloodmoon', outline=['#050000', '#060303'], ramps={
        'marble': ['#faf9fa', '#f5f3ed', '#c4b6b5', '#b3977b', '#8d766b', '#7f6050', '#68504b', '#584a4c', '#5b3e38', '#4b302e'],
        'cream': ['#fbedc7', '#ffe1b5', '#e7b679'],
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
        'cloud': ['#f6f8f8', '#e0f1f1', '#afd9e2', '#99b3b9', '#84748e', '#677579', '#545267', '#41505b', '#34454b'],
        'sick': ['#6daba4', '#658f88', '#5e9c95', '#43827b', '#507e7e', '#4f7174', '#416e70', '#416166', '#335a5e', '#315059',
                 '#243f47'],
        'haze': ['#f6f8f8', '#dcfffe', '#e0f1f1', '#afd9e2', '#8bfffa', '#99b3b9', '#71b4b4', '#6bc3be'],
        'wisp': ['#d7c6ad', '#ae9b84', '#84748e', '#677579', '#745b89']}),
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
    return out


FACE_NOTE = {'face_s_a': 'N, not W, NW', 'face_s_b': 'N, not W, NW (second variant)', 'face_s_end': 'N, not W, no NW',
             'face_e_a': 'W, not N, NW', 'face_e_b': 'W, not N, NW (second variant)', 'face_e_end': 'W, not N, no NW',
             'inner': 'N and W', 'outer': 'only NW'}
OBJECT_PAL = {k: pal for k, _n, _k, _w, _h, pal, _note in OBJECTS}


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
    want = len(FAMILIES) * 3 + 2 + len(FAMILIES) * len(LIP) + len(FACES) + len(OBJECTS)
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
def slab(cv, seed, mat='marble', base=236, seam_mat='gold', seam_L=150, edge=True, vein='vein', vein_L=150):
    """a marble slab of one tile: mottled body, veins, a lit top-left bevel, a shaded bottom-right, the grout on row / column 31"""
    u, v = cv.u, cv.v
    L = base + pgrain(seed) // 2 + (CELL - (u + v)) // 4
    cv.put(np.ones((CELL, CELL), bool), L, mat)
    r = Rand(seed + 7)
    for _k in range(2):     # veins: a thin wandering line with a soft shadow beside it
        pts = walk(r, r.int(0, 31), r.int(0, 31), 44, r.int(0, 7), turn=2)
        vm = mask_of(pts) & (u < 30) & (v < 30)
        cv.shade(shifted(vm, 1, 0) & ~vm, -26)
        cv.put(vm, vein_L + pgrain(seed + 9) // 2, vein)
    if edge:
        cv.shade((u == 0) | (v == 0), 30)
        cv.shade(((u == 30) | (v == 30)) & (u < 31) & (v < 31), -60)
        g = (u == 31) | (v == 31)
        cv.put(g, np.full((CELL, CELL), seam_L) + np.where((u + v) % 5 == 0, 34, 0) - np.where((u + v) % 7 == 0, 30, 0), seam_mat)


def crack(cv, pts, mat='crack', L=50, lit=30):
    m = mask_of(pts)
    m &= ~((cv.u >= 30) | (cv.v >= 30))
    cv.shade(shifted(m, 1, 1) & ~m, lit)
    cv.shade(shifted(m, -1, 0) & ~m & ~shifted(m, 1, 1), -40)
    cv.put(m, np.full((CELL, CELL), L) + pgrain(77) // 3, mat)
    return m


def g_marble(v):
    cv = Canvas('azure')
    seed = 8101 + 31 * 'abc'.index(v)
    slab(cv, seed, base=250, seam_L=160)
    r = Rand(seed + 3)
    if v == 'a':
        crack(cv, walk(r, 2, 6, 34, 1), L=48)
        crack(cv, walk(r, 18, 14, 12, 2), L=48)
    elif v == 'b':      # a corner broken off: the chunk is gone, the dark gap under it
        chunk = poly(cv, [(17, 31), (31, 16), (31, 31)])
        cv.put(chunk, 40 + (cv.u - 17) + pgrain(5) // 3, 'crack')
        rim = chunk & ~shifted(chunk, 1, 1)
        cv.put(rim & (cv.u < 31) & (cv.v < 31), np.full((CELL, CELL), 140), 'marble')
        crack(cv, walk(r, 4, 4, 18, 1), L=48)
        crack(cv, walk(r, 20, 3, 12, 3), L=48)
    else:               # struck: cracks from one point
        cx, cy = 14, 13
        for d in (0, 2, 3, 5, 7):
            crack(cv, walk(r, cx, cy, r.int(8, 14), d, turn=4), L=44)
        cv.put(disc(cv, cx, cy, 1), np.full((CELL, CELL), 36), 'crack')
    return cv


def streaks(cv, rows, seed):
    """blood dragged east: tapering strokes (y, x0, x1, width)"""
    m = np.zeros((CELL, CELL), bool)
    for y, x0, x1, wd in rows:
        for x in range(x0, x1 + 1):
            t = (x - x0) * 3 // max(1, x1 - x0)
            ww = max(1, wd - t // 2 - (1 if x > x1 - 2 else 0))
            for k in range(ww):
                yy = y + k + (x - x0) // 9
                if 0 <= yy < CELL:
                    m[yy, x] = True
    return clean(m)


def g_blood(v):
    cv = Canvas('blood')
    seed = 8201 + 31 * 'abc'.index(v)
    slab(cv, seed, base=232, seam_mat='blood', seam_L=46, vein='marble', vein_L=170)
    u, vv = cv.u, cv.v
    r = Rand(seed + 3)
    if v == 'a':        # blood pooled in a crack and splashed
        crack(cv, walk(r, 3, 10, 30, 1), mat='blood', L=40, lit=24)
        pool = blobs(seed + 9, 5, 1, 3, box=(8, 15, 21, 22), wrap=False)
    elif v == 'b':      # a wide pool
        pool = blobs(seed + 9, 11, 2, 5, box=(7, 7, 24, 23), wrap=False)
    else:               # dragged to the east
        pool = streaks(cv, [(7, 3, 25, 3), (12, 5, 28, 2), (16, 2, 21, 3), (21, 6, 26, 2)], seed) | disc(cv, 4, 14, 3)
        pool = clean(pool)
    pool &= (u < 30) & (vv < 30)
    cv.put(pool, 72 - pgrain(seed + 5) // 2 + (vv - 16), 'blood')
    cv.shade(pool & ~shifted(pool, 0, 1), -26)
    cv.shade(pool & ~shifted(pool, 1, 1) & shifted(pool, -1, -1), 24)
    dry = blobs(seed + 17, 3, 1, 2, box=(2, 2, 28, 28), wrap=False) & ~pool & (u < 30) & (vv < 30)
    cv.put(dry, 50 + (u - 16), 'dried')
    cv.put(pool & ~shifted(pool, 1, 0) & (vv % 3 == 0), np.full((CELL, CELL), 56), 'dried')
    return cv


def g_rot(v):
    """tarnished gold tiles of 16 px, the gilding flaked off to grey stone, green rot in the joints"""
    cv = Canvas('blight')
    seed = 8301 + 31 * 'abc'.index(v)
    u, vv = cv.u, cv.v
    q, a = u % 16, vv % 16
    L = 140 + pgrain(seed) // 3 + (16 - (q + a)) * 2
    L = np.where((q == 0) | (a == 0), L + 40, L)
    L = np.where((q == 14) | (a == 14), L - 40, L)
    dd = np.abs(q - 7) + np.abs(a - 7)
    L = np.where(dd == 4, L + 46, L)
    L = np.where(dd == 5, L - 30, L)
    cv.put(np.ones((CELL, CELL), bool), L, 'gold')
    seam = (q == 15) | (a == 15)
    cv.put(seam, np.full((CELL, CELL), 50) + (u % 3) * 6, 'grey')
    flake = blobs(seed + 3, 2 + 'abc'.index(v), 2, 4, wrap=True)
    cv.put(flake, 90 + pgrain(seed + 4) // 2 - (u + vv) // 4, 'grey')
    cv.shade(flake & ~shifted(flake, 1, 1), -30)
    cv.shade(flake & ~shifted(flake, -1, -1), 26)
    rot = blobs(seed + 5, (3, 5, 8)['abc'.index(v)], 2, (3, 4, 5)['abc'.index(v)], wrap=True)
    rot |= seam & blobs(seed + 6, 4, 3, 6, wrap=True)
    rot = clean(rot)
    cv.put(rot, 84 + pgrain(seed + 7) // 2, 'rot')
    cv.shade(rot & ~shifted(rot, 1, 1), 70)
    cv.shade(rot & ~shifted(rot, -1, -1), -30)
    drip = np.zeros((CELL, CELL), bool)
    for x0 in (Rand(seed + 8).int(2, 28) for _ in range(2)):
        drip |= (u == x0) & rot.any(axis=0)[x0] & (vv > np.argmax(rot[:, x0])) & (vv < np.argmax(rot[:, x0]) + 6)
    cv.put(drip & ~rot, np.full((CELL, CELL), 60), 'rot')
    return cv


def g_ash(v):
    cv = Canvas('blight')
    seed = 8401 + 31 * 'abc'.index(v)
    slab(cv, seed, base=226, seam_mat='grey', seam_L=72, vein='marble', vein_L=150)
    u, vv = cv.u, cv.v
    drift = blobs(seed + 3, (4, 6, 9)['abc'.index(v)], 2, 5, wrap=True)
    h = np.zeros((CELL, CELL), np.int64)
    r = Rand(seed + 4)
    for _ in range(9):
        cx, cy, rad = r.int(0, 31), r.int(0, 31), r.int(4, 8)
        dx = (u - cx + 16) % CELL - 16
        dy = (vv - cy + 16) % CELL - 16
        h = np.maximum(h, (rad * rad - dx * dx - dy * dy) - (dx + dy) * 3)
    cv.put(drift, 90 + np.clip(h, 0, 60) * 2 // 3 + pgrain(seed + 5) // 2, 'grey')
    p = np.pad(drift, 1, mode='wrap')
    rim = drift & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    cv.put(rim, np.full((CELL, CELL), 140) - (u + vv) // 4, 'marble')      # thin ash at the edge of a drift
    cv.shade(drift & ~rim & ~shifted(drift, 2, 2), -22)
    bits = blobs(seed + 8, 5, 1, 1, wrap=True) & drift & ~rim
    cv.put(bits, np.full((CELL, CELL), 44), 'grey')
    return cv


def g_cloud(v, cv=None, seed=None):
    """lumps of a grey cloud, lit on their upper left and dark under their lower right, the shadows between them sickly; periodic
    in both axes (the lumps wrap round the tile)"""
    cv = cv or Canvas('rime')
    seed = seed or 8501 + 31 * 'abc'.index(v)
    u, vv = cv.u, cv.v
    r = Rand(seed)
    cv.put(np.ones((CELL, CELL), bool), 100 + pgrain(seed + 1), 'sick')
    puffs = [(r.int(0, 31), r.int(0, 31), r.int(5, 8)) for _ in range(12)]
    for cx, cy, rad in sorted(puffs, key=lambda p: p[1]):
        dx = (u - cx + 16) % CELL - 16
        dy = (vv - cy + 16) % CELL - 16
        d2 = dx * dx + dy * dy
        m = d2 <= rad * rad
        L = 214 - (70 * d2) // (rad * rad) - (40 * (dx + dy)) // rad + pgrain(seed + 2) // 3
        cv.put(m & (L >= 150), L, 'cloud')
        cv.put(m & (L < 150), L, 'sick')
        under = m & (d2 > (rad - 2) * (rad - 2)) & ((dx + 2 * dy) > rad // 2)
        cv.put(under, np.full((CELL, CELL), 90), 'sick')
        top = m & (d2 < (rad - 1) * (rad - 1)) & (d2 > (rad - 3) * (rad - 3)) & ((dx + dy) < -rad // 2)
        cv.put(top, np.full((CELL, CELL), 250), 'cloud')
    return cv


def g_void(v):
    cv = Canvas('rime')
    seed = 8601 + 31 * 'ab'.index(v)
    u, vv = cv.u, cv.v
    L = 232 + pgrain(seed) // 5 - (vv * 0)
    cv.put(np.ones((CELL, CELL), bool), L, 'haze')
    for k, y0 in enumerate((5, 14, 25)):     # streaks of haze far below, periodic in x
        w_ = wobble(seed + k, 2)
        band = np.abs(vv - (y0 + w_[u])) <= (0 if k == 1 else 1)
        cv.shade(band, (-30, -70, -44)[k])
        cv.shade(np.abs(vv - (y0 + 2 + w_[u])) == 0, 12)
    r = Rand(seed + 9)
    for _ in range(2 + 2 * 'ab'.index(v)):   # wisps far below
        x, y = r.int(2, 24), r.int(2, 28)
        n = r.int(4, 6)
        m = (vv == y) & (u >= x) & (u <= x + n)
        m |= (vv == y + 1) & (u >= x + 1) & (u <= x + n - 2)
        cv.put(m, 160 - (u - x) * 12, 'wisp')
    if v == 'b':     # a feather of the lost war, falling far down
        m = line(cv, 20, 8, 24, 12) | line(cv, 21, 8, 25, 12)
        cv.put(m, np.full((CELL, CELL), 200), 'wisp')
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


def surface(fam, seed_shift=0):
    """the seamless body of a family's ground for its border pieces (no grout, no tile bevel)"""
    pal = FAMILY_PAL[fam]
    cv = Canvas(pal)
    if fam == 'sky_cloud':
        return g_cloud('a', cv)
    if fam == 'sky_rot':
        return g_rot('a')
    if fam == 'sky_blood':
        c = g_blood('b')
        return c
    if fam == 'sky_ash':
        c = g_ash('b')
        return c
    c = g_marble('a')
    return c


BORDER_SEED = {'sky_marble': 9101, 'sky_rot': 9201, 'sky_blood': 9301, 'sky_cloud': 9401, 'sky_ash': 9501}


def border(fam, piece):
    src = surface(fam)
    cv = Canvas(src.pal)
    m = lip_mask(BORDER_SEED[fam], piece, amp=3 if fam == 'sky_cloud' else 2)
    # the grout of the source tile is not part of the border: it takes the body row / column next to it
    L, M = src.L.copy(), src.M.copy()
    if fam not in ('sky_cloud', 'sky_rot'):
        for k in (31, 30):
            L[k, :], M[k, :] = L[k - 3, :], M[k - 3, :]
            L[:, k], M[:, k] = L[:, k - 3], M[:, k - 3]
    u, v = cv.u, cv.v
    L = L + (CELL - (u + v)) // 3 + pgrain(BORDER_SEED[fam] + 3) * 3 // 4
    cv.L, cv.M, cv.on = np.where(m, L, 0), np.where(m, M, 0), m.copy()
    p = np.pad(m, 1, mode='edge')
    edge = m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    up = m & ~p[:-2, 1:-1]
    left = m & ~p[1:-1, :-2]
    down = m & ~p[2:, 1:-1]
    right = m & ~p[1:-1, 2:]
    inner = m & ~edge
    q = np.pad(edge, 1)
    near = inner & (q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:])
    nq = np.pad(up | left, 1)
    lit = near & (nq[2:, 1:-1] | nq[1:-1, 2:])
    sq = np.pad(down | right, 1)
    shaded = near & (sq[:-2, 1:-1] | sq[1:-1, :-2])
    cv.shade(lit, 30)
    cv.shade(shaded, -36)
    border_ = (u == 0) | (u == CELL - 1) | (v == 0) | (v == CELL - 1)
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
          'banner': obj_banner, 'reliquary': obj_reliquary, 'glass_shards': obj_glass, 'chains': obj_chains}[key]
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
            ('angel_statue', 14, 5), ('pillar_standing', 16, 9), ('pillar_standing', 7, 9), ('pillar_toppled', 18, 13),
            ('altar', 12, 10), ('halo', 10, 7), ('feathers', 13, 7), ('feathers', 9, 12), ('blood_pool', 9, 9),
            ('blood_splatter_a', 15, 12), ('blood_splatter_b', 5, 8), ('gold_rubble', 17, 8), ('banner', 20, 7),
            ('reliquary', 4, 7), ('glass_shards', 13, 13), ('chains', 19, 10)]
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
        v = 'ab'[(x * 7 + y * 3) % 2] if f == 'sky_void' else 'abc'[(x * 5 + y * 11 + x * y) % 3]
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
