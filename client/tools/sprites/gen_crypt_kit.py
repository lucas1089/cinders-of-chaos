#!/usr/bin/env python3
"""The crypt tile kit of our own (O886; joins client pair 105): grounds, borders, walls, doors, decor and lit pieces of a crypt,
redrawn after the horror reference sheets in our words (the owner approved the sample, all but the hooded skeleton statue: "a
estátua de esqueleto ficou ruim, o resto ficou bom"). client/MANIFEST.md "Crypt kit (O886)", server/README.md "Crypt kit (O886)".

    python3 -I gen_crypt_kit.py table [--write]      # the table art_import/crypt_kit.csv, crypt_kit.sums and the server ids file
                                                     # data/lib/chaos_crypt_kit_ids.lua (--write writes them)
    python3 -I gen_crypt_kit.py check                # CI, no pair: table, sums, ids file, the words file, the rules of every piece
    python3 -I gen_crypt_kit.py sheets OUT_DIR       # PNG sheets at 1x and 3x (never committed)
    python3 -I gen_crypt_kit.py preview OUT_DIR [--dat D --spr S]   # a crypt room drawn from the pieces: PNG and MP4 (ffmpeg;
                                                     # never committed); with a pair, two citizen looks stand in it
    python3 -I gen_crypt_kit.py statues OUT_DIR --dat D --spr S     # the statue candidates beside a pair look (never committed)
    python3 -I gen_crypt_kit.py build DAT SPR OUT    # the pair of BASE_DAT_MD5 (EXPECT_ITEMS items) -> OUT/Tibia.dat, Tibia.spr
    python3 -I gen_crypt_kit.py live DAT SPR         # a built pair holds every piece at its id, pixel for pixel (pending while
                                                     # client_pair.PAIR_ASSETS < PAIR)

Two ways of drawing, one rule (the O886 sample, notes of 2026-12-06): code draws everything that tiles or joins, PixelLab draws
figures and organic props from our words.
  code      the four grounds and their 12 border pieces each, both wall sets in the game's projection (the thin stock wall shape,
            gen_ruined_heaven.box: a strip 8 px deep and 32 px high drawn up and to the left), the doors, the ritual circle and
            the small sigils, cobwebs and chains, the wall sconces and the floor candle; integer maths and the seeded generator
            of gen_cliff_art.py, the same bytes on every machine
  pixellab  the statue, sarcophagi, the altar, the ossuary shelf, the coffin, columns, bones and skulls, urns, the gravestone,
            the slumped skeleton, the lectern, blood, candles, the candelabrum and the brazier. The drops are our art, made
            from our own words only (art_import/crypt_kit_words.csv; no reference picture went to PixelLab or anywhere) and
            committed as delivered in art_import/crypt_kit/ (the source of this generator, like drive_redraw); every step after
            the drop is code here: hard alpha, the crypt palette, the speck pass (no 1 px hole, speck or lone pixel), the
            statue's clean 2x reduction, outline and lean (oblique_lean.shear, k 0.25: a thing may be sheared, its lean held in
            the O728 band 9-26 px), the flicker of the lit pieces
The look: one crypt palette (PALETTE: violet-grey stone with blue-violet shadows and warm grey lights, the hue shift; a greyer
cobble, grave earth, bone, wood, iron, wax, brass, cobweb grey) and one accent, blood red, on edges: the sigils, the threshold,
the drips, the eyes. Alpha is 0 or 255, and 144 only on the glow of the lit pieces (four phases of 100 ms, a light).

Pieces (KINDS: the dat flags, items.otb group, flags and top order of each kind):
  grounds   four walkable families of three variants, blood and earth six (d e f appended): crypt_bone (packed grave earth
            with bone chips), crypt_cobble (dark cobble), crypt_flag (violet flagstone), crypt_blood (flagstone soaked in
            old blood). Every variant of a family
            shares its tile edge: the flagstone joints run on row 0 and column 0 of every tile, the cobble's edge stones are
            the same stones in every variant, earth and stain fields are periodic and the variant marks stay off the edge
  borders   12 per family in the planner's order (n e s w cnw cne csw cse dnw dne dse dsw), the family laid over a lower one
  walls     two sets, crypt stone (courses) and the ossuary (skull niches): horizontal, vertical, corner, pole and the broken
            ends east and south; 2x2 canvases, blocking
  doors     an iron-bound door horizontal and vertical and a barred gate horizontal, each closed (blocks) and open (walkable);
            server/data/scripts/chaos/crypt_doors.lua turns them
  decor     flat on the floor (walkable) or standing in the way (blocking), 1x1 to 2x2
  lit       candles, the candelabrum, the brazier, two wall sconces (hangable on the horizontal / vertical wall) and the floor
            candle: four phases, a light

Ids: appended after the EXPECT_ITEMS items of the base pair (client_pair.PAIR_CRYPT_KIT - 1) at client ids FIRST.., server id =
client id + 4000. Server step: server/tools/install_crypt_kit.py (install_all step `cryptkit`, behind client_pair.PAIR_CRYPT_KIT);
the area generator's crypt_kit theme (areagen_config.lua `cryptkit`) takes the crypt hunts (marrow, rift_crypt) only with
opts.clientPair at least the pair. Needs numpy and Pillow (the fx venv of CI), ffmpeg for `preview`.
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
import oblique_lean as OL  # noqa: E402
import gen_ruined_heaven as RH  # noqa: E402
from gen_cliff_art import Rand, wobble, grain, clean  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ART = os.path.join(HERE, 'art_import')
SPEC = os.path.join(ART, 'crypt_kit.csv')
SUMS = os.path.join(ART, 'crypt_kit.sums')
WORDS = os.path.join(ART, 'crypt_kit_words.csv')
DROPS = os.path.join(ART, 'crypt_kit')
IDS_LUA = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_crypt_kit_ids.lua')
WIRE = os.path.join(ROOT, 'server', 'data', 'items', 'item_wire_crypt.csv')

PAIR = 105                   # client_pair.PAIR_CRYPT_KIT
BASE_DAT_MD5 = '61eb1a1d92e7334a7ef7d5fa34440f58'    # the pair this step takes (pair 104, the sky kit of O885 with its plateau lips)
EXPECT_ITEMS = 46386         # its items
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL = 32
MS = 100        # every phase 100 ms, the house craft rule (docs/SPRITE_CRAFT.md, O887)
GLOW = 144

LIP = RH.LIP
LIP_WORDS = RH.LIP_WORDS
FAMILIES = ('crypt_bone', 'crypt_cobble', 'crypt_flag', 'crypt_blood')     # low to high: the higher draws its lip over the lower
FAMILY_WORDS = {'crypt_bone': 'grave earth', 'crypt_cobble': 'crypt cobble', 'crypt_flag': 'crypt flagstone',
                'crypt_blood': 'bloodied flagstone'}
MINIMAP = {'crypt_bone': 86, 'crypt_cobble': 129, 'crypt_flag': 172, 'crypt_blood': 144}
ZORDER = {f: k for k, f in enumerate(FAMILIES)}
SOFT = ('crypt_bone', 'crypt_blood')        # their border has a soft broken edge, no outline

SOLID, MISSILE, PATH, ONTOP, HANG, ANIM = 1, 2, 4, 1 << 13, 1 << 16, 1 << 24
# kind: (dat flags, otb group, otb flags, top order)
KINDS = {
    'ground': ('ground:100 notmoveable minimap:%d', 1, 0, 0),
    'border': ('clip notmoveable', 0, ONTOP, 1),
    'decor': ('notmoveable', 0, 0, 0),
    'stump': ('bottom notwalkable notmoveable', 0, SOLID | ONTOP, 2),
    'wall': ('bottom notwalkable notmoveable blockmissile blockpath', 0, SOLID | MISSILE | PATH | ONTOP, 2),
    'door_closed': ('bottom notwalkable notmoveable blockmissile', 0, SOLID | MISSILE | ONTOP, 2),
    'door_open': ('bottom notmoveable', 0, ONTOP, 2),
    'hang_s': ('notmoveable hangable hookS', 0, HANG, 0),
    'hang_e': ('notmoveable hangable hookE', 0, HANG, 0),
}
IMPORT_KIND = {'ground': 'ground', 'border': 'border', 'decor': 'decor', 'stump': 'stump', 'wall': 'stump',
               'door_closed': 'stump', 'door_open': 'stump', 'hang_s': 'decor', 'hang_e': 'decor'}
CANDLE, EMBER = 206, 192      # light colours of the 216 colour cube: pale gold, ember orange

# one crypt palette: ramps (materials) of hex colours; the shadows lean blue-violet, the lights warm grey
PALETTE = dict(theme='crypt', outline=['#07050a', '#0a0709'], ramps={
    'stone': ['#14111c', '#1f1a2a', '#2b2538', '#3a3347', '#4a4257', '#5c5466', '#706775', '#857b84', '#9a8f96'],
    'cob': ['#15161b', '#22232b', '#30313a', '#403f48', '#524f57', '#66616a', '#7a7479'],
    'earth': ['#17110f', '#251b19', '#352723', '#46352e', '#584439', '#6b5446'],
    'bone': ['#5c5466', '#857b84', '#a89d96', '#c9bfb0', '#e2d9c6'],
    'blood': ['#1e0508', '#3a080d', '#5c0c14', '#84141c', '#ad2026'],
    'wood': ['#1a0f0e', '#2b1a16', '#3d261e', '#523427', '#6a4532'],
    'iron': ['#121318', '#2a2b33', '#474852', '#6b6c75', '#8e8f98'],
    'wax': ['#6e6250', '#9c8f78', '#c9bfa6', '#e6dfcb'],
    'flame': ['#7a1d0a', '#c2410f', '#f08a24', '#ffd36b', '#fff3c4'],
    'brass': ['#2e2210', '#54401c', '#806128', '#a8873c'],
    'web': ['#4a4651', '#6e6a74', '#959099', '#bdb8bf'],
})
RH.PALETTES['crypt'] = PALETTE

FIELDS = ['key', 'group', 'family', 'piece', 'client_id', 'server_id', 'name', 'kind', 'w', 'h', 'phases', 'ms', 'flags',
          'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level', 'light_color', 'source', 'note']

WALLS = (('stone', 'crypt stone wall'), ('ossuary', 'ossuary wall'))
WALL_PIECES = (('h', 'horizontal'), ('v', 'vertical'), ('corner', 'corner'), ('pole', 'pole'), ('end_h', 'broken end east'),
               ('end_v', 'broken end south'))
DOORS = (('door_h_closed', 'crypt door', 'door_closed', 'an iron-bound oak door in the horizontal wall, closed'),
         ('door_h_open', 'open crypt door', 'door_open', 'the door swung in, the dark passage through the arch'),
         ('door_v_closed', 'crypt door', 'door_closed', 'the iron-bound door in the vertical wall, closed'),
         ('door_v_open', 'open crypt door', 'door_open', 'the vertical door swung in'),
         ('gate_h_closed', 'crypt gate', 'door_closed', 'an iron portcullis gate in the horizontal wall, down'),
         ('gate_h_open', 'open crypt gate', 'door_open', 'the portcullis drawn up, only its teeth show under the arch'))
DOOR_PAIRS = (('door_h_closed', 'door_h_open'), ('door_v_closed', 'door_v_open'), ('gate_h_closed', 'gate_h_open'))
# decor: key, name, kind, w, h, source ('code' or the drop file), note
DECOR = [
    ('statue', 'hooded skeleton statue', 'stump', 2, 2, 'statue_scythe.png',
     'a reaper of grey stone on a plinth: skull under a deep hood, bony hands on an upright scythe, the ribs bare'),
    ('sarcophagus', 'sarcophagus', 'stump', 2, 2, 'sarcophagus.png', 'a closed stone sarcophagus, skull and bones on the lid, old blood'),
    ('sarcophagus_open', 'broken sarcophagus', 'stump', 2, 2, 'sarcophagus_open.png',
     'the back half of the broken lid lying on the rims, the coffin open, a shroud over the front'),
    ('altar', 'blood altar', 'stump', 2, 2, 'altar.png', 'a slab on skull pillars, blood pooled on top and run down the front'),
    ('ossuary_shelf', 'ossuary shelf', 'stump', 2, 2, 'ossuary_shelf.png', 'three rows of niches full of skulls and bones'),
    ('coffin', 'open coffin', 'stump', 2, 1, 'coffin.png', 'a rotten wooden coffin, open, a skull inside'),
    ('column_broken', 'broken column', 'stump', 1, 2, 'column_broken.png', 'a fluted column snapped half way'),
    ('column_fallen', 'fallen column', 'stump', 2, 1, 'column_fallen.png', 'two fallen drums of a column'),
    ('gravestone', 'cracked gravestone', 'stump', 1, 1, 'gravestone2.png', 'a cracked headstone with a worn skull'),
    ('urn', 'funeral urn', 'stump', 1, 1, 'urn.png', 'a tall cracked urn with a bone rim'),
    ('lectern', 'grimoire lectern', 'stump', 1, 1, 'lectern.png', 'a lectern with an open black grimoire, red runes'),
    ('skull_pile', 'heap of skulls', 'stump', 1, 1, 'skull_pile.png', 'skulls stacked in a mound'),
    ('bone_pile', 'pile of bones', 'decor', 1, 1, 'bone_pile.png', 'a small pile of bones, a skull on top'),
    ('bones_scattered', 'scattered bones', 'decor', 1, 1, 'bones_scattered2.png', 'loose bones on the floor'),
    ('urn_toppled', 'toppled urn', 'decor', 1, 1, 'urn_toppled.png', 'an urn on its side, ash spilt'),
    ('skeleton_slumped', 'slumped skeleton', 'decor', 1, 1, 'skeleton_slumped2.png', 'a skeleton sitting slumped against the wall'),
    ('blood_splatter', 'blood splatter', 'decor', 1, 1, 'blood_splatter.png', 'splattered blood'),
    ('blood_smear', 'blood smear', 'decor', 1, 1, 'blood_smear.png', 'blood dragged across the floor'),
    ('ritual_circle', 'ritual circle', 'decor', 2, 2, 'code', 'a blood circle: double ring, hexagram, rune ticks, worn gaps'),
    ('sigil_pentagram', 'blood pentagram', 'decor', 1, 1, 'code', 'a small pentagram in a ring, in blood'),
    ('sigil_eye', 'blood eye sigil', 'decor', 1, 1, 'code', 'an eye in a triangle, in blood'),
    ('sigil_runes', 'blood runes', 'decor', 1, 1, 'code', 'three rune strokes scratched in blood'),
    ('chains', 'rusted chains', 'decor', 1, 1, 'code', 'a rusted chain coiled on the floor, an open shackle'),
    ('cobweb_nw', 'cobweb', 'decor', 1, 1, 'code', 'a cobweb across the north-west corner'),
    ('cobweb_ne', 'cobweb', 'decor', 1, 1, 'code', 'a cobweb across the north-east corner'),
]
# lit: key, name, kind, w, h, source, light colour, light level, note
LIT = [
    ('candles', 'crypt candles', 'decor', 1, 1, 'candles.png', CANDLE, 3, 'three candles on a brass dish'),
    ('candelabrum', 'iron candelabrum', 'stump', 1, 2, 'candelabrum.png', CANDLE, 4, 'a tall iron candelabrum, five candles'),
    ('brazier', 'iron brazier', 'stump', 1, 1, 'brazier.png', EMBER, 4, 'an iron brazier of glowing coals'),
    ('sconce_h', 'wall sconce', 'hang_s', 2, 2, 'code', CANDLE, 3, 'an iron sconce with a candle on the horizontal wall'),
    ('sconce_v', 'wall sconce', 'hang_e', 2, 2, 'code', CANDLE, 3, 'an iron sconce with a candle on the vertical wall'),
    ('floor_candle', 'floor candle', 'decor', 1, 1, 'code', CANDLE, 2, 'a thick candle in a pool of wax'),
]
LIT_KEYS = tuple(k for k, *_ in LIT)
STATUE_CANDIDATES = ('statue_scythe.png', 'statue_sword.png', 'statue_sword64.png')


SIX = ('crypt_blood', 'crypt_bone')     # six variants each (O886 follow-up: three repeated in the hunt), in append order


def variants(fam):
    return 'abcdef' if fam in SIX else 'abc'


def pieces():
    out = []
    cid = [FIRST]

    def row(key, group, family, piece, name, kind, w=1, h=1, source='code', note='', minimap=0, light=None):
        flags, og, of, top = KINDS[kind]
        if '%d' in flags:
            flags = flags % minimap
        phases, ms, ll, lc = 1, 0, 0, 0
        if light is not None:
            lc, ll = light
            phases, ms = 4, MS
            flags += ' light:%d:%d' % (ll, lc)
            of |= ANIM
        out.append(dict(key=key, group=group, family=family, piece=piece, client_id=cid[0], server_id=cid[0] + SERVER_OFFSET,
                        name='crypt ' + name if not name.startswith('crypt ') else name, kind=kind, w=w, h=h, phases=phases,
                        ms=ms, flags=flags, otb_group=og, otb_flags=of, top_order=top, speed=100 if kind == 'ground' else 0,
                        light_level=ll, light_color=lc, source=source, note=note))
        cid[0] += 1
    for fam in FAMILIES:
        for v in variants(fam)[:3]:
            row('%s_%s' % (fam, v), 'ground', fam, 'ground_' + v, '%s %s' % (FAMILY_WORDS[fam], v), 'ground',
                note='walkable ground, variant %s' % v, minimap=MINIMAP[fam])
    for fam in FAMILIES:
        for p in LIP:
            row('%s_border_%s' % (fam, p), 'border', fam, 'lip_' + p, '%s border %s' % (FAMILY_WORDS[fam], LIP_WORDS[p]), 'border',
                note='%s over a lower ground, the higher ground %s' % (fam, LIP_WORDS[p]))
    for ws, wname in WALLS:
        for p, pw in WALL_PIECES:
            row('wall_%s_%s' % (ws, p), 'wall', 'crypt_' + ws, p, '%s %s' % (wname, pw), 'wall', 2, 2,
                note='%s, %s piece' % (wname, pw))
    for key, name, kind, note in DOORS:
        row(key, 'door', 'crypt_stone', key, name + (' horizontal' if '_h_' in key else ' vertical'), kind, 2, 2, note=note)
    for key, name, kind, w, h, src, note in DECOR:
        row(key, 'decor', 'crypt', key, name + (' north-west' if key == 'cobweb_nw' else ' north-east' if key == 'cobweb_ne'
                                                  else ''), kind, w, h, source=src if src == 'code' else 'pixellab:' + src,
            note=note)
    for key, name, kind, w, h, src, lc, ll, note in LIT:
        row(key, 'lit', 'crypt', key, name + (' horizontal' if key == 'sconce_h' else ' vertical' if key == 'sconce_v' else ''),
            kind, w, h, source=src if src == 'code' else 'pixellab:' + src, note=note, light=(lc, ll))
    for fam in SIX:              # variants d, e, f of the blood and the earth floor, appended so no id above moves (no repeat)
        for v in variants(fam)[3:]:
            row('%s_%s' % (fam, v), 'ground', fam, 'ground_' + v, '%s %s' % (FAMILY_WORDS[fam], v), 'ground',
                note='walkable ground, variant %s' % v, minimap=MINIMAP[fam])
    return out


def table_errors(rows):
    errs = []
    if [int(r['client_id']) for r in rows] != list(range(FIRST, FIRST + len(rows))):
        errs.append('client ids are not %d.. in order' % FIRST)
    want = len(FAMILIES) * (3 + len(LIP)) + len(WALLS) * len(WALL_PIECES) + len(DOORS) + len(DECOR) + len(LIT) + 3 * len(SIX)
    if len(rows) != want:
        errs.append('%d rows, want %d' % (len(rows), want))
    if len({r['key'] for r in rows}) != len(rows) or len({r['name'] for r in rows}) != len(rows):
        errs.append('keys or names repeat')
    for r in rows:
        if int(r['server_id']) != int(r['client_id']) + SERVER_OFFSET:
            errs.append('%s: server id is client id + %d' % (r['key'], SERVER_OFFSET))
        if not r['name'].startswith('crypt '):
            errs.append('%s: a name starts with "crypt "' % r['key'])
        flags, og, of, top = KINDS[r['kind']]
        lit = int(r['phases']) > 1
        if (int(r['otb_group']), int(r['otb_flags']), int(r['top_order'])) != (og, of | (ANIM if lit else 0), top):
            errs.append('%s: otb group / flags / top order of a %s piece' % (r['key'], r['kind']))
        if lit != (int(r['light_level']) > 0) or (lit and int(r['phases']) != 4):
            errs.append('%s: a light only on a lit piece of four phases' % r['key'])
        src = r['source']
        if src != 'code' and not (src.startswith('pixellab:') and os.path.exists(os.path.join(DROPS, src[9:]))):
            errs.append('%s: source %s is not code or a committed drop' % (r['key'], src))
    return errs


# ------------------------------------------------------------------------------------------------------------- canvas
Canvas = RH.Canvas
disc, poly, line, walk, mask_of, shifted = RH.disc, RH.poly, RH.line, RH.walk, RH.mask_of, RH.shifted
field, lip_mask, box = RH.field, RH.lip_mask, RH.box
FULL = np.ones((CELL, CELL), bool)


def cv_(w=CELL, h=CELL):
    return Canvas('crypt', w, h)


def colours():
    out = set()
    for hs in PALETTE['ramps'].values():
        out |= {RH.unhex(h) for h in hs}
    return out | {RH.unhex(h) for h in PALETTE['outline']}


PAL_RGB = np.array(sorted(colours()), np.int64)


def inset(k):
    u = np.arange(CELL)[None, :].repeat(CELL, 0)
    v = np.arange(CELL)[:, None].repeat(CELL, 1)
    return np.minimum.reduce([u, v, CELL - 1 - u, CELL - 1 - v]) >= k


# ------------------------------------------------------------------------------------------------------------- grounds
# flagstone rows: (top, bottom) of the three rows of each variant and the cut of each row (a column inside the tile; every row
# also has its joint on column 0, every tile its joint on row 0, so any two flagstone tiles meet on one joint)
FLAG_ROWS = {'a': ((0, 11), (11, 21), (21, 32)), 'b': ((0, 9), (9, 20), (20, 32)), 'c': ((0, 12), (12, 22), (22, 32))}
FLAG_CUTS = {'a': (17, 11, 21), 'b': (13, 22, 15), 'c': (20, 14, 18)}


def flag_layout(v):
    """slab id, joint, lit bevel and shaded bevel masks of a flagstone variant"""
    u, vv = np.mgrid[0:CELL, 0:CELL][1], np.mgrid[0:CELL, 0:CELL][0]
    sid = np.zeros((CELL, CELL), np.int64)
    joint = np.zeros((CELL, CELL), bool)
    hi = np.zeros((CELL, CELL), bool)
    lo = np.zeros((CELL, CELL), bool)
    k = 0
    for (y0, y1), cut in zip(FLAG_ROWS[v], FLAG_CUTS[v]):
        for x0, x1 in ((0, cut), (cut, CELL)):
            m = (vv >= y0) & (vv < y1) & (u >= x0) & (u < x1)
            sid[m] = k
            joint |= m & ((vv == y0) | (u == x0))
            hi |= m & ((vv == y0 + 1) | (u == x0 + 1))
            lo |= m & ((vv == y1 - 1) | (u == x1 - 1))
            k += 1
    return sid, joint, hi & ~joint, lo & ~joint & ~hi


def g_flag(v, cv=None):
    cv = cv or cv_()
    r = Rand(8100 + ord(v))
    sid, joint, hi, lo = flag_layout(v)
    base = np.array([r.int(-12, 12) for _ in range(int(sid.max()) + 1)])
    L = 84 + base[sid] + grain(8200 + ord(v)) // 2
    L = np.where(hi, L + 16, L)
    L = np.where(lo, L - 15, L)
    L = np.where(joint, 22, L)
    cv.put(FULL, L, 'stone')
    marks = inset(3)
    if v in 'bc':     # a hairline crack, a chipped slab corner in c
        pts = walk(r, r.int(8, 22), r.int(8, 22), r.int(6, 10), r.int(0, 7), turn=2)
        cv.shade(mask_of(pts) & ~joint & marks, -38)
    if v == 'c':
        chip = disc(cv, 24, 14, 3, 2) & ~joint & marks
        cv.shade(chip, -24)
        cv.shade(chip & shifted(chip, 1, 1) & ~shifted(chip, -1, -1), 12)
    return cv


# the cobble: a wrapping Voronoi; the edge stones (centres on the tile edge, shared by every variant) own every pixel near the
# edge, the variant's own stones stay 8 px or more inside, so a cobble tile meets any other on the same stones
EDGE_STONES = [(0, 0), (8, 0), (16, 0), (24, 0), (0, 8), (0, 16), (0, 24)]
INNER_STONES = {'a': [(13, 12), (21, 10), (11, 20), (20, 20), (16, 16)], 'b': [(12, 11), (20, 13), (14, 21), (22, 22)],
                'c': [(10, 14), (17, 9), (22, 17), (15, 22), (11, 9)]}


def cobble_cells(v):
    pts = EDGE_STONES + INNER_STONES[v]
    vv, u = np.mgrid[0:CELL, 0:CELL]
    d = []
    for px, py in pts:
        dx = np.abs(u - px)
        dx = np.minimum(dx, CELL - dx)
        dy = np.abs(vv - py)
        dy = np.minimum(dy, CELL - dy)
        d.append(dx * dx * 100 + dy * dy * 115)
    d = np.array(d)
    order = np.argsort(d, axis=0, kind='stable')
    d1 = np.take_along_axis(d, order[:1], 0)[0]
    d2 = np.take_along_axis(d, order[1:2], 0)[0]
    return pts, order[0], np.sqrt(d1 / 100.0), np.sqrt(d2 / 100.0)


def g_cobble(v, cv=None):
    cv = cv or cv_()
    pts, owner, d1, d2 = cobble_cells(v)
    vv, u = np.mgrid[0:CELL, 0:CELL]
    gap = (d2 - d1) < 1.5
    cx = np.array([p[0] for p in pts])[owner]
    cy = np.array([p[1] for p in pts])[owner]
    ox = (u - cx + 16) % 32 - 16
    oy = (vv - cy + 16) % 32 - 16
    r = Rand(8300)
    base = np.array([r.int(-10, 10) for _ in pts])[owner]
    L = 92 + base - ((ox + oy) * 3 // 2) - (d1 * 4).astype(np.int64) + grain(8400) // 3
    L = np.where(gap, 20, L)
    cv.put(FULL, L, 'cob')
    if v != 'a':      # moss-black grime in the gaps of one stone group, off the edge
        grime = RH.blobs(8450 + ord(v), 2, 2, 4, wrap=False) & inset(5)
        cv.shade(grime & ~gap, -18)
        cv.shade(grime & gap, -6)
    return cv


BONE_CHIPS = {'a': 1, 'b': 2, 'c': 0, 'd': 1, 'e': 0, 'f': 1}     # few: a chip on every tile read as a grid


def edge_mix(shared, own, k=4):
    """a field that is `shared` (the same on every variant) in a band k px wide at the tile edge and the variant's own inside"""
    w = RH.inset_weight(k)
    return (shared * (1000 - w) + own * w) // 1000


def g_bone(v, cv=None):
    """packed grave earth: a fine field and the pebbles shared by the variants only in a band 4 px at the tile edge, the
    variant's own field and pebbles inside, bone chips of the variant away from the edge. One coarse field and one pebble
    field shared by three variants repeated tile by tile in the O886 hunt preview"""
    cv = cv or cv_()
    s = 7 * ord(v)
    f = edge_mix(field(8500, 8), field(8503 + s, 8))
    g = grain(8501)
    L = 66 + f // 45 + g // 2
    cv.put(FULL, L, 'earth')
    peb = clean(edge_mix(field(8502, 8), field(8504 + s, 8)) > 620)
    cv.put(peb, 100 + g, 'cob')
    cv.put(peb & ~shifted(peb, 0, 1), np.full((CELL, CELL), 48), 'cob')
    r = Rand(8510 + ord(v))
    keep = inset(4)
    for _ in range(BONE_CHIPS[v]):
        x, y = r.int(6, 25), r.int(6, 25)
        d = r.int(0, 3)
        dx, dy = ((1, 0), (1, 1), (0, 1), (1, -1))[d]
        ln = r.int(3, 6)
        m = np.zeros((CELL, CELL), bool)
        for t in range(ln):
            m[y + dy * t, x + dx * t] = True
        m |= disc(cv, x, y, 1) | disc(cv, x + dx * (ln - 1), y + dy * (ln - 1), 1)
        m &= keep
        cv.put(m, np.full((CELL, CELL), 170), 'bone')
        cv.put(m & ~shifted(m, 0, -1) & shifted(m, 0, 1), np.full((CELL, CELL), 120), 'bone')
    if v == 'c':      # a small skull half sunk in the earth
        sx, sy = 20, 12
        sk = disc(cv, sx, sy, 3, 2) & keep
        cv.put(sk, 190 - (cv.v - sy) * 12, 'bone')
        cv.ink(sk & ((cv.v == sy) & ((cv.u == sx - 1) | (cv.u == sx + 1))))
    return cv


BLOOD_VARIANTS = variants('crypt_blood')
# each variant's pools: (x, y, rx, ry) of a few small wet pools, off the 4 px edge band, at no common place
BLOOD_POOLS = {'a': ((10, 20, 5, 3), (23, 9, 3, 2)), 'b': ((20, 21, 4, 3),), 'c': ((24, 24, 2, 2),),
               'd': ((14, 10, 5, 3), (24, 23, 3, 2)), 'e': ((8, 8, 3, 2), (19, 16, 4, 3)),
               'f': ((25, 14, 3, 4), (10, 25, 4, 2), (13, 7, 2, 2))}


def blood_slabs(v):
    """the flagstone layout under a blood variant: d, e, f lie on the slabs of a, b, c"""
    return 'abc'[BLOOD_VARIANTS.index(v) % 3]


def blood_field(v):
    """the old stain of the bloodied flagstone: a fine mottle, shared by the variants in a band 4 px wide at the tile edge
    (any variant meets any other) and the variant's own inside. Fine and low in contrast, so the floor does not show a
    stamp per tile; the O886 hunt preview showed the same big blot on every blood tile while one coarse field was shared"""
    w = RH.inset_weight(4)
    return (field(8600, 8) * (1000 - w) + field(8613 + 7 * ord(v), 8) * w) // 1000


def g_blood(v, cv=None):
    """flagstone with old blood soaked into every joint and a dark mottle on the slabs, and the variant's few fresh pools
    at their own places"""
    cv = cv or cv_()
    lay = blood_slabs(v)
    g_flag(lay, cv)
    sid, joint, hi, lo = flag_layout(lay)
    stone = cv.L.copy()
    g = grain(8620 + ord(v))
    near = np.zeros((CELL, CELL), bool)          # joints wrap: every tile has its joint on row 0 and column 0
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        near |= np.roll(np.roll(joint, dy, 0), dx, 1)
    f = blood_field(v)
    soak = (near & ~joint & (f > -350)) | (~joint & clean(f > 260))
    cv.put(joint, np.full((CELL, CELL), 10), 'blood')
    cv.put(soak, stone * 2 // 5 + 6 + g // 4, 'blood')
    wet = np.zeros((CELL, CELL), bool)
    for x, y, rx, ry in BLOOD_POOLS[v]:
        wet |= disc(cv, x, y, rx + 1, ry + 1)
    wet = clean(wet & inset(4))                 # a fresh pool runs over the joints too
    cv.put(wet, 12 + g // 6, 'blood')                                            # the dark wet core
    rim = wet & (~shifted(wet, 0, 1) | ~shifted(wet, 1, 0))
    cv.put(rim, np.full((CELL, CELL), 58), 'blood')                              # the rim lit from the top left
    for x, y, rx, ry in BLOOD_POOLS[v]:     # one small hard highlight a pool, up and left of its middle
        hx, hy = x - max(1, rx // 2), y - max(1, ry // 2) + 1
        hl = (cv.u >= hx) & (cv.u <= hx + (1 if rx > 2 else 0)) & (cv.v == hy) & wet & ~rim
        cv.put(hl, np.full((CELL, CELL), 150), 'blood')
    return cv


GROUND_FN = {'crypt_flag': g_flag, 'crypt_cobble': g_cobble, 'crypt_bone': g_bone, 'crypt_blood': g_blood}
BORDER_SEED = {'crypt_bone': 8703, 'crypt_cobble': 8711, 'crypt_flag': 8721, 'crypt_blood': 8731}


def border(fam, piece):
    """the family's variant a laid in the lip band (the tile grid of its joints and stones runs on, so the lip joins its ground);
    flag and cobble a raised edge with an outline, earth and blood a soft broken edge with a few crumbs beyond it"""
    src = GROUND_FN[fam]('a')
    cv = cv_()
    soft = fam in SOFT
    m = lip_mask(BORDER_SEED[fam], piece, amp=3 if soft else 2)
    cv.L, cv.M, cv.on = np.where(m, src.L, 0), np.where(m, src.M, 0), m.copy()
    cv.dark = src.dark & m
    p = np.pad(m, 1, mode='edge')
    edge = m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    u, v = cv.u, cv.v
    border_ = (u == 0) | (u == CELL - 1) | (v == 0) | (v == CELL - 1)
    free = edge & ~border_
    if soft:
        cv.shade(free, -22)
        r = Rand(BORDER_SEED[fam] + 7)
        ring = RH.near(m, 3) & ~m & inset(3)
        crumbs = np.zeros((CELL, CELL), bool)
        ys, xs = np.nonzero(ring)
        for k in range(len(ys)):
            if r.int(0, 23) == 0:
                crumbs |= disc(cv, xs[k], ys[k], 1) & ~border_
        crumbs = clean(crumbs) & ~m
        crumbs = RH.drop_small(crumbs, 3)
        cv.put(crumbs, np.where(crumbs, src.L, 0), 'earth' if fam == 'crypt_bone' else 'blood')
        cv.shade(crumbs, -14)
    else:
        q = np.pad(free, 1)
        near_edge = m & ~edge & (q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:])
        cv.shade(near_edge, 18)
        cv.dark = cv.dark | free
    return cv


# ------------------------------------------------------------------------------------------------------------- walls and doors
def masonry(base, seed=8801, mat='stone', east=False):
    """a wall face of blocks 16 px long in courses 16 px high, every course set off by half a block, painted from the face's
    world coordinate (a: 0..31 along the face, the same on every tile; z: up), so the joints run on from tile to tile and
    from a run into a corner piece. The head joints stand upright on the screen (a - z constant), not along the face's
    slant: a slanted joint in every block read as a diagonal hatch. Each block its own tone, lit on its top and left edge and shaded on its right and
    bottom one (light from the top left), the mortar a dark shade of the stone, texture in 2 px clusters"""
    r = Rand(seed)
    tone = [r.int(-9, 9) for _ in range(16)]

    def fn(cv, m, a, z):
        a = a.astype(np.int64) % CELL
        z = z.astype(np.int64)
        row = z // 16
        k = (a - z + (row % 2) * 8) % 16                  # head joints upright on the screen: the blocks read as blocks
        bid = (((a - z + (row % 2) * 8) % CELL) // 16 + row * 5) % 16
        # the texture sampled at the screen place of the pixel (the south face: column a - z, row -z; the east face: column
        # -z, row a - z), so its 2 px clusters stand square on the screen and never streak along the slant
        sr, sc = ((a - z) // 2) % CELL, (-z // 2) % CELL
        if not east:
            sr, sc = sc, sr
        g = grain(seed)[sr, sc]
        L = base + np.array(tone)[bid] + g // 3 - (31 - z) // 4
        g2 = grain(seed + 1)[sr, sc]                        # texture in 2 px clusters, one ramp step up or down
        L = L + np.where(g2 > 11, 12, np.where(g2 < -13, -12, 0))
        L = np.where(z % 16 == 15, L + 18, L)               # the lit top edge of a course: the courses read first
        L = np.where(z % 16 == 14, L + 6, L)
        L = np.where(k == 1, L + 6, L)
        L = np.where(k == 15, L - 8, L)
        L = np.where(z % 16 == 1, L - 10, L)
        L = np.where(k == 0, L - 34, L)                      # the head joints lighter than the bed joints
        L = np.where(z % 16 == 0, 24 + g // 6, L)
        cv.put(m, L, mat)
    return fn


def cap_fn(lit_n=False, lit_w=False, until=None, seam='x'):
    """the wall's top: one light band, cross seams every 16 px in world coordinates (`seam` along x or y), lit on its north
    or west rim where that rim is the wall's free edge (`until`: the rim stops where another strip of the piece joins)"""
    def fn(c, m, x, y):
        g = grain(8811)[(y // 2) % CELL, (x // 2) % CELL]
        L = 118 + g // 5 + np.where(g > 12, 12, np.where(g < -14, -12, 0))
        L = np.where(((x % 16 == 0) if seam == 'x' else (y % 16 == 0)) & m, L - 30, L)
        if lit_n:
            L = np.where((y == lit_n - 1) & ((x < until) if until else True), L + 22, L)
        if lit_w:
            L = np.where((x == lit_w - 1) & ((y < until) if until else True), L + 22, L)
        c.put(m, L, 'stone')
    return fn


def top_fn(c, m, x, y):
    cap_fn()(c, m, x, y)


def ossuary_face(base, seed=8821):
    """the blocks with two rows of round niches, a skull in each (the niche's dark mouth, the bone face, two eye pits); the
    niches sit at world places too, none across a tile edge"""
    mason = masonry(base, seed=seed)

    def fn(cv, m, a, z):
        mason(cv, m, a, z)
        a = a.astype(np.int64) % CELL
        for zc, acs in ((7, (4, 12, 20, 27)), (23, (8, 16, 24))):
            for ac in acs:
                sx = (a - z) - (ac - zc)              # across the niche on the screen: round, not sheared along the slant
                d2 = sx ** 2 * 4 + (z - zc) ** 2 * 3
                hole = m & (d2 <= 36)
                cv.put(hole, np.full(m.shape, 14), 'stone')
                skull = m & (sx ** 2 * 5 + (z - zc + 1) ** 2 * 5 <= 20)
                cv.put(skull, 150 - (zc - z) * 4 - sx * 6, 'bone')
                eyes = skull & (z == zc) & ((sx == -1) | (sx == 1))
                cv.put(eyes, np.full(m.shape, 20), 'stone')
                jaw = skull & (z == zc - 2) & (sx == 0)
                cv.put(jaw, np.full(m.shape, 60), 'bone')
    return fn


def wall_faces(ws):
    if ws == 'ossuary':
        return ossuary_face(84), masonry(56, seed=8831, east=True)
    return masonry(82), masonry(56, seed=8841, east=True)


def wbox(cv, bx, by, w, d, h, top, sfn, efn, east_last=False):
    """box() with every face painted from world coordinates: the south face by x, the east face by y, the top by x and y,
    each taken modulo the tile, so the pieces of a wall join without a step in the courses or the cap. The edge where the
    east face meets the south face is drawn by the face painted last: the south face for a run east (box()'s order), the
    east face for a run south (east_last), so no line of the end face is left where the next piece of the run joins"""
    ox, oy = bx - CELL, by - CELL
    t = lambda c, m, x, y: top(c, m, (x + ox) % CELL, (y + oy) % CELL)  # noqa: E731
    s = lambda c, m, a, z: sfn(c, m, (a + ox) % CELL, z)  # noqa: E731
    e = lambda c, m, a, z: efn(c, m, (a + oy) % CELL, z)  # noqa: E731
    if east_last:
        box(cv, bx, by, w, d, h, None, s, None)
        box(cv, bx, by, w, d, h, t, None, e)
    else:
        box(cv, bx, by, w, d, h, t, s, e)


def join_ends(cv, h=False, v=False):
    """the rim pixels of a wall piece where it joins the piece before it (the west end of an h strip, the north end of a v
    strip: drawn after that neighbour, on top of it). No outline there, so the courses and the cap run on across the joint
    instead of a dark line at every tile; a west or north end is never seen face on in this view"""
    u, w = cv.u, cv.v
    skip = np.zeros(cv.on.shape, bool)
    if h:
        skip |= ((u == 0) & (w >= 24) & (w <= 31)) | ((u - w == -31) & (w >= 32))
    if v:
        skip |= ((w == 0) & (u >= 24) & (u <= 31)) | ((u - w == 31) & (w <= 32))
    return skip


def wall(ws, p):
    """a wall piece of the stock layout (the area planner's A.wallPiece): h a strip 8 px deep on the south edge of the tile,
    v a strip on the east edge, corner both, pole the 8 x 8 post where a run east meets a run south, the ends a broken
    stump; all 32 px high, drawn up and to the left (the game's oblique view)"""
    cv = cv_(64, 64)
    sfn, efn = wall_faces(ws)
    if p in ('h', 'corner', 'end_h'):
        wbox(cv, 32, 56, 32 if p != 'end_h' else 18, 8, 32, cap_fn(lit_n=25, seam='x'), sfn, efn)
    if p in ('v', 'corner', 'end_v'):
        until = 24 if p == 'corner' else None
        wbox(cv, 56, 32, 8, 32 if p != 'end_v' else 18, 32, cap_fn(lit_w=25, until=until, seam='y'), sfn, efn, east_last=True)
    if p == 'pole':
        wbox(cv, 56, 56, 8, 8, 32, cap_fn(lit_n=25, lit_w=25, seam='none'), sfn, efn)
    if p == 'end_h':          # the wall runs out east in a broken stump and a fallen block
        wbox(cv, 50, 56, 9, 8, 17, cap_fn(seam='none'), sfn, efn)
        wbox(cv, 58, 57, 6, 6, 5, cap_fn(seam='none'), sfn, efn)
    if p == 'end_v':
        wbox(cv, 56, 50, 8, 9, 17, cap_fn(seam='none'), sfn, efn)
        wbox(cv, 57, 58, 6, 6, 5, cap_fn(seam='none'), sfn, efn)
    if p.startswith('end'):    # the broken top: bites out of the upper rim of the stump
        bite = np.zeros((64, 64), bool)
        for cx, cy, rr in ((44, 24, 3), (27, 36, 2)) if p == 'end_h' else ((29, 39, 3), (24, 21, 2)):
            bite |= disc(cv, cx, cy, rr)
        cv.on &= ~bite
    cv.on = clean(cv.on)
    cv.outline(skip=join_ends(cv, h=p in ('h', 'corner', 'end_h'), v=p in ('v', 'corner', 'end_v')))
    return cv


def arch_hole(x, z, ax=15.5, az=14, rr=9.0):
    d = np.sqrt((x - ax) ** 2 + np.maximum(z - az, 0) ** 2)
    hole = (d <= rr - 2) & (z < 30)
    ring = (d <= rr + 1) & ~hole & (z < 30) & ((z >= az) | (np.abs(x - ax) <= rr + 1))
    return hole, ring, d


def door_face(kind, state, mason):
    """the face painter of a door piece: the stone arch, then the leaf (closed), the swung leaf and the dark passage (open), or
    the portcullis bars (down, or drawn up showing their teeth); a smear of blood on the threshold, the accent"""
    def fn(c, m, a, z):
        mason(c, m, a, z)
        hole, ring, d = arch_hole(a, z)
        ax = 15.5
        c.put(m & ring, 104 - (a - 15).astype(np.int64) * 2 + (z - 14) // 2, 'stone')
        key = m & ring & (z >= 22) & (np.abs(a - ax) <= 1)
        c.put(key, np.full(m.shape, 126), 'stone')
        if state == 'open' or kind == 'gate':
            c.put(m & hole, np.full(m.shape, 8), 'stone')        # the dark passage
        if kind == 'door' and state == 'closed':
            plank = (a.astype(np.int64) % 4 == 0)
            c.put(m & hole, np.where(plank, 22, 62 - (z // 6)), 'wood')
            band = hole & ((z == 4) | (z == 5) | (z == 16) | (z == 17))
            c.put(m & band, np.full(m.shape, 72), 'iron')
            stud = hole & (z == 11) & ((a == 10) | (a == 21))
            c.put(m & stud, np.full(m.shape, 92), 'iron')
            ring_h = hole & (np.abs(a - 19) <= 1) & (np.abs(z - 9) <= 1) & ~((a == 19) & (z == 9))
            c.put(m & ring_h, np.full(m.shape, 88), 'iron')
        if kind == 'door' and state == 'open':        # the leaf swung in against the west jamb, seen on edge
            leaf = hole & (a >= 8) & (a <= 10)
            c.put(m & leaf, np.where(a == 10, 34, 58), 'wood')
            c.put(m & leaf & ((z == 5) | (z == 16)), np.full(m.shape, 72), 'iron')
        if kind == 'gate':
            low = 0 if state == 'closed' else 21
            bars = hole & (z >= low) & ((a.astype(np.int64) - 8) % 3 == 0)
            cross = hole & (z >= low) & ((z == 9) | (z == 19)) if state == 'closed' else hole & (z == 25)
            c.put(m & (bars | cross), np.where(bars, 86, 62), 'iron')
            teeth = bars & (z == low) if state == 'open' else bars & (z == 0)
            c.put(m & teeth, np.full(m.shape, 110), 'iron')
        sm = m & (z <= 1) & (np.abs(a - 13) < 4) & (hole | ring)
        c.put(sm, 64 + z * 10, 'blood')
    return fn


def door(key):
    cv = cv_(64, 64)
    kind = 'gate' if key.startswith('gate') else 'door'
    state = 'open' if key.endswith('_open') else 'closed'
    sfn, efn = wall_faces('stone')
    if '_h_' in key:
        wbox(cv, 32, 56, 32, 8, 32, cap_fn(lit_n=25, seam='x'), door_face(kind, state, sfn), efn)
    else:
        wbox(cv, 56, 32, 8, 32, 32, cap_fn(lit_w=25, seam='y'), sfn, door_face(kind, state, efn), east_last=True)
    cv.on = clean(cv.on)
    cv.outline(skip=join_ends(cv, h='_h_' in key, v='_v_' in key))
    return cv


# ------------------------------------------------------------------------------------------------------------- decor by code
def ritual_circle():
    cv = cv_(64, 64)
    u, v = cv.u - 31.5, cv.v - 31.5
    rr = np.sqrt(u * u + v * v)
    ring = (np.abs(rr - 28) < 0.9) | (np.abs(rr - 23) < 0.7)
    star = np.zeros((64, 64), bool)
    for t0 in (np.pi / 2, -np.pi / 2):
        P = [(31.5 + 23 * np.cos(t0 + j * 2 * np.pi / 3), 31.5 - 23 * np.sin(t0 + j * 2 * np.pi / 3)) for j in range(3)]
        for j in range(3):
            star |= line(cv, int(round(P[j][0])), int(round(P[j][1])), int(round(P[(j + 1) % 3][0])),
                         int(round(P[(j + 1) % 3][1])))
    ang = np.arctan2(v, u)
    ticks = (rr > 24) & (rr < 27) & (np.abs(((ang / (2 * np.pi) * 18) % 1) - 0.5) < 0.05)
    eye = (np.abs(rr - 4) < 0.8) | (rr < 1.5)
    m = ring | star | ticks | eye
    r = Rand(8901)
    gaps = np.zeros((64, 64), bool)
    for _ in range(9):
        gaps |= disc(cv, r.int(4, 59), r.int(4, 59), 1)
    drops = np.zeros((64, 64), bool)
    for _ in range(7):
        drops |= disc(cv, r.int(6, 57), r.int(6, 57), 1, 1)
    m = (m & ~gaps) | (drops & (rr < 30))
    p = np.pad(m, 1)
    m |= ~m & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    g = np.tile(grain(8902), (2, 2))
    cv.put(m, 70 + g + np.where(rr < 23, 10, 0), 'blood')
    return cv


def small_sigil(kind):
    cv = cv_()
    u, v = cv.u - 15.5, cv.v - 16.5
    rr = np.sqrt(u * u + v * v)
    m = np.zeros((CELL, CELL), bool)
    if kind == 'pentagram':
        m |= np.abs(rr - 11) < 0.8
        P = [(15.5 + 10 * np.sin(j * 4 * np.pi / 5), 16.5 - 10 * np.cos(j * 4 * np.pi / 5)) for j in range(5)]
        for j in range(5):
            m |= line(cv, int(round(P[j][0])), int(round(P[j][1])), int(round(P[(j + 1) % 5][0])), int(round(P[(j + 1) % 5][1])))
    elif kind == 'eye':
        T = [(15.5, 5), (27, 26), (4, 26)]
        for j in range(3):
            m |= line(cv, int(T[j][0]), int(T[j][1]), int(T[(j + 1) % 3][0]), int(T[(j + 1) % 3][1]))
        lid = ((u * u) / 36 + ((v - 1.5) ** 2) / 9 <= 1) & ~((u * u) / 20 + ((v - 1.5) ** 2) / 4 < 1)
        m |= lid | ((u * u + (v - 1.5) ** 2) <= 2.2)
        for k in range(5):
            m |= line(cv, 6 + k * 5, 28, 6 + k * 5, 30)
    else:
        for x0, pts in ((5, ((0, 0), (0, 12), (5, 6), (0, 6))), (13, ((0, 12), (3, 0), (6, 12), (1, 7), (5, 7))),
                        (22, ((0, 0), (5, 12), (0, 12), (5, 0)))):
            for (a, b), (c, d) in zip(pts, pts[1:]):
                m |= line(cv, x0 + a, 10 + b, x0 + c, 10 + d)
    r = Rand(8910 + len(kind))
    gaps = np.zeros((CELL, CELL), bool)
    for _ in range(3):
        gaps |= (cv.u == r.int(4, 27)) & (np.abs(cv.v - r.int(4, 27)) <= 0)
    m &= ~gaps
    m = RH.drop_small(m, 3)
    cv.put(m, 64 + grain(8915), 'blood')
    return cv


def chains():
    cv = cv_()
    m = np.zeros((CELL, CELL), bool)
    lit = np.zeros((CELL, CELL), bool)
    cx, cy = 15.5, 18.5
    for k in range(9):        # links round a loose coil, alternately seen flat and on edge
        t = k * 0.72
        x = cx + (4 + k * 0.9) * np.cos(t)
        y = cy + (3 + k * 0.6) * np.sin(t) * 0.7
        if k % 2 == 0:
            ring = (np.abs(np.sqrt((cv.u - x) ** 2 + ((cv.v - y) * 1.4) ** 2) - 2.0) < 0.75)
        else:
            ring = (np.abs(cv.u - x) <= 1.2) & (np.abs(cv.v - y) <= 0.6)
        m |= ring
        lit |= ring & (cv.v < y)
    sh = (np.abs(np.sqrt((cv.u - 26) ** 2 + ((cv.v - 9) * 1.2) ** 2) - 3.4) < 0.8) & ~((cv.u > 26) & (cv.v > 9))
    m |= sh
    m = clean(m) | m
    m = RH.drop_small(m, 3)
    cv.put(m, np.where(lit, 96, 60) + grain(8920) // 2, 'iron')
    rust = m & (grain(8921) > 8)
    cv.put(rust, np.full((CELL, CELL), 40), 'wood')
    cv.outline()
    return cv


def cobweb(corner):
    cv = cv_()
    u, v = cv.u.astype(float), cv.v.astype(float)
    if corner == 'ne':
        u = CELL - 1 - u
    rr = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)
    m = np.zeros((CELL, CELL), bool)
    for t in (0.06, 0.42, 0.78, 1.14, 1.5):
        m |= (np.abs(ang - t) * rr < 0.6) & (rr < 30)
    for R in (7, 13, 19, 25):
        sag = R + 1.4 * np.sin((ang - 0.06) / 0.36 * np.pi) ** 2
        m |= (np.abs(rr - sag) < 0.55) & (ang > 0.0) & (ang < 1.57) & (rr < 30)
    m = RH.drop_small(m, 4)
    cv.put(m, 140 - (rr * 2).astype(np.int64), 'web')
    cv.put(m & (rr < 4), np.full((CELL, CELL), 190), 'web')
    return cv


# ------------------------------------------------------------------------------------------------------------- lit by code
SWAY = [(0, 0), (1, 1), (0, -1), (-1, 0)]


def flame(cv, x, top, phase, size=4):
    """a candle flame standing on (x, top) and its glow ring (alpha GLOW) for one phase"""
    ddx, ddh = SWAY[phase % 4]
    xx, fh = x + ddx, size + ddh
    mid = top - fh // 2
    wide = (cv.v >= mid) & (cv.v < top)
    fl = (cv.v < top) & (cv.v >= top - fh) & (np.abs(cv.u - xx) <= np.where(wide, 1, 0))
    cv.put(fl, np.full(cv.L.shape, 165), 'flame')
    cv.put(fl & (cv.u == xx) & wide, np.full(cv.L.shape, 245), 'flame')
    cv.put(fl & (cv.v == top - 1), np.full(cv.L.shape, 120), 'flame')
    gr = (2, 3, 2, 2)[phase % 4]
    return disc(cv, xx, mid, gr + 1, gr + 2)


def sconce(along_x, phase):
    """an iron bracket on the wall face with a candle, at the face point (X, Y, Z) of the horizontal / vertical wall"""
    cv = cv_(64, 64)
    if along_x:
        sx, sy = 47 - 18, 63 - 18          # south face: X 47, Z 18 -> (X - Z, 63 - Z)
    else:
        sx, sy = 63 - 18, 47 - 18          # east face: Y 47, Z 18 -> (63 - Z, Y - Z)
    u, v = cv.u, cv.v
    plate = (np.abs(u - sx) <= 1) & (v >= sy - 3) & (v <= sy + 3)
    arm = (v == sy + 1) & (u >= sx - 3) & (u <= sx) if along_x else (v == sy + 1) & (u >= sx) & (u <= sx + 3)
    cx = sx - 3 if along_x else sx + 3
    cup = (np.abs(u - cx) <= 2) & (v >= sy - 1) & (v <= sy + 1)
    cv.put(plate | arm | cup, np.where(v < sy, 96, 64), 'iron')
    cv.put(cup & (v == sy - 1), np.full((64, 64), 110), 'iron')
    cand = (np.abs(u - cx) <= 1) & (v >= sy - 7) & (v <= sy - 2)
    cv.put(cand, np.where(u < cx, 200, np.where(u == cx, 160, 118)), 'wax')
    drip = (u == cx + 1) & (v >= sy - 4) & (v <= sy - 2)
    cv.put(drip, np.full((64, 64), 214), 'wax')
    cv.on = clean(cv.on)
    cv.outline()
    glow = flame(cv, cx, sy - 7, phase)
    glow &= ~cv.on
    cv.put(glow, np.full((64, 64), 215), 'flame')
    cv.glow |= glow
    return cv


def floor_candle(phase):
    cv = cv_()
    u, v = cv.u, cv.v
    pool = ((u - 15) ** 2 / 64.0 + (v - 26) ** 2 / 9.0 <= 1)
    cv.put(pool, 150 - (v - 26) * 10 - (u - 15) * 2, 'wax')
    body = (u >= 13) & (u <= 18) & (v >= 14) & (v <= 25)
    cv.put(body, np.where(u <= 14, 210, np.where(u <= 16, 172, 128)), 'wax')
    cv.put(body & (v == 14), np.full((CELL, CELL), 226), 'wax')
    drips = ((u == 18) & (v >= 15) & (v <= 19)) | ((u == 13) & (v >= 15) & (v <= 21))
    cv.put(drips, np.full((CELL, CELL), 220), 'wax')
    cv.ink((u == 15) & (v == 13))
    cv.on = clean(cv.on)
    cv.outline()
    glow = flame(cv, 15, 13, phase, size=5)
    glow &= ~cv.on
    cv.put(glow, np.full((CELL, CELL), 215), 'flame')
    cv.glow |= glow
    return cv


# ------------------------------------------------------------------------------------------------------------- the drops
def load_drop(name):
    return np.array(Image.open(os.path.join(DROPS, name)).convert('RGBA'))


WARM = ('flame', 'brass')      # only the lit pieces and the lectern's candle may snap to these (bone stays bone, not gold)


def pal_of(mats=None):
    cols = {RH.unhex(h) for h in PALETTE['outline']}
    for m, hs in PALETTE['ramps'].items():
        if mats is None or m in mats:
            cols |= {RH.unhex(h) for h in hs}
    return np.array(sorted(cols), np.int64)


def snap(a, warm=False):
    """hard alpha, every opaque pixel the nearest colour of the crypt palette (weighted RGB; without warm, not the flame and
    brass ramps)"""
    pal = pal_of(None if warm else [m for m in PALETTE['ramps'] if m not in WARM])
    b = OL.hard(a)
    op = b[..., 3] == 255
    px = b[op][:, :3].astype(np.int64)
    w = np.array([3, 4, 2])
    d = (((px[:, None, :] - pal[None, :, :]) ** 2) * w).sum(-1)
    b[op, :3] = pal[d.argmin(1)].astype(np.uint8)
    return b


def components_of(m):
    """label of the 8-connected parts of a mask (0 = none) and their sizes"""
    lab = np.zeros(m.shape, np.int64)
    sizes = [0]
    h, w = m.shape
    for y0, x0 in zip(*np.nonzero(m)):
        if lab[y0, x0]:
            continue
        k = len(sizes)
        lab[y0, x0] = k
        stack, n = [(y0, x0)], 0
        while stack:
            y, x = stack.pop()
            n += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = k
                        stack.append((yy, xx))
        sizes.append(n)
    return lab, sizes


def tidy(a, keep=None):
    """the speck pass: parts of 3 opaque pixels or fewer go (keep: a mask whose parts stay), a clear pixel walled in on all four
    sides takes the most common colour of its neighbours; repeated until nothing changes"""
    b = a.copy()
    for _ in range(6):
        changed = False
        op = b[..., 3] > 0
        lab, sizes = components_of(op)
        for k, n in enumerate(sizes):
            if k and n <= 3:
                m = lab == k
                if keep is not None and (m & keep).any():
                    continue
                b[m] = 0
                changed = True
        op = b[..., 3] > 0
        p = np.pad(op, 1)
        hole = ~op & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        for y, x in zip(*np.nonzero(hole)):
            nb = [tuple(b[yy, xx]) for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))]
            nb.sort()
            best = max(set(nb), key=lambda c: (nb.count(c), c))
            b[y, x] = best
            changed = True
        if not changed:
            break
    return b


def outline_rgba(a):
    """the outer rim of the opaque shape in the outline colour (the reduction blurs the drop's own outline)"""
    op = a[..., 3] > 0
    p = np.pad(op, 1)
    rim = op & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    b = a.copy()
    oc = np.array([RH.unhex(h) for h in PALETTE['outline']], np.uint8)
    ys, xs = np.nonzero(rim)
    for y, x in zip(ys, xs):
        b[y, x, :3] = oc[(x + y) % 2]
    return b


def halve(a):
    """a clean 2x reduction: a 2x2 block is opaque when two or more of its pixels are, and takes the most common of their colours
    (ties: the darker, so lines and the outline hold)"""
    h, w = a.shape[0] // 2, a.shape[1] // 2
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            blk = a[2 * y:2 * y + 2, 2 * x:2 * x + 2].reshape(4, 4)
            px = [tuple(int(c) for c in p[:3]) for p in blk if p[3] > 0]
            if len(px) >= 2:
                best = max(set(px), key=lambda c: (px.count(c), -sum(c), c))
                out[y, x] = best + (255,)
    return out


def fit(a, w, h, foot_x=None):
    """the drop's opaque box on a w x h canvas, bottom on the last row, centred (or its middle on foot_x)"""
    ys, xs = np.nonzero(a[..., 3] > 0)
    c = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    out = np.zeros((h, w, 4), np.uint8)
    ch, cw = c.shape[:2]
    assert ch <= h and cw <= w, 'a drop of %dx%d does not fit %dx%d' % (cw, ch, w, h)
    x0 = (w - cw) // 2 if foot_x is None else int(np.clip(foot_x - cw // 2, 0, w - cw))
    out[h - ch:, x0:x0 + cw] = c
    return out


def statue_from(name):
    """a statue drop: the 128 px drops reduced 2x, re-outlined, sheared to the game's angle (k 0.25, a thing), the speck pass, its
    plinth centred on the base tile of the 2x2 canvas"""
    a = snap(load_drop(name))[:, ::-1].copy()     # mirrored: the scythe in the left hand, so the figure leans the game's way
    if a.shape[0] > 64:
        a = halve(a)
    a = tidy(a)
    a = outline_rgba(a)
    a = fit(a, 64, 64, foot_x=46)
    ln = OL.lean(a)
    if ln is None or ln < OL.LEANING:
        a = OL.shear(OL.pad(a, 16)[:, :64 + 16], OL.K)
        a = fit(a, 64, 64, foot_x=46 + 6)
    return tidy(a)


RAMP_OF = {}
for _m, _hs in PALETTE['ramps'].items():
    for _i, _h in enumerate(_hs):
        RAMP_OF.setdefault(RH.unhex(_h), (_m, _i))
OUTLINE_RGB = {RH.unhex(h) for h in PALETTE['outline']}


def craft(a):
    """the house craft rules of the owner's sprite library (docs/SPRITE_CRAFT.md, O887) on a wall, door or object: a pixel
    that differs from all 8 opaque neighbours takes their most common colour (no stray specks), and the black rim becomes a
    selective outline, the darkest shade of the inner colour's ramp on the shaded side and the next shade on an edge that faces
    the light from the top left (up or left); black inner lines stay"""
    b = a.copy()
    h, w = b.shape[:2]
    op = b[..., 3] == 255
    rgb = b[..., :3]
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if not op[y - 1:y + 2, x - 1:x + 2].all():
                continue
            c = tuple(int(v) for v in rgb[y, x])
            if c in OUTLINE_RGB:
                continue
            nb = [tuple(int(v) for v in rgb[y + dy, x + dx]) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
            if c not in nb:
                nb.sort()
                b[y, x, :3] = max(set(nb), key=lambda q: (nb.count(q), q))
    out = b.copy()
    for y, x in zip(*np.nonzero(op)):
        if tuple(int(v) for v in b[y, x, :3]) not in OUTLINE_RGB:
            continue
        clear = [(dy, dx) for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
                 if not (0 <= y + dy < h and 0 <= x + dx < w) or b[y + dy, x + dx, 3] == 0]
        if not clear:
            continue
        inner = [tuple(int(v) for v in b[y + dy, x + dx, :3]) for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))
                 if 0 <= y + dy < h and 0 <= x + dx < w and b[y + dy, x + dx, 3] == 255
                 and tuple(int(v) for v in b[y + dy, x + dx, :3]) in RAMP_OF]
        if not inner:
            continue
        inner.sort()
        mat, _i = RAMP_OF[max(set(inner), key=lambda q: (inner.count(q), q))]
        ramp = PALETTE['ramps'][mat]
        lit = any(d in ((-1, 0), (0, -1)) for d in clear)
        out[y, x, :3] = RH.unhex(ramp[1 if lit else 0])
    return out


def shade_edges(a):
    """a flat stain lit from the top left: an edge pixel facing up or left one shade lighter in its ramp, one facing down or
    right one shade darker, and every third pixel of a long flat run inside a shade darker (the craft bar: a highlight, a
    shadow, no flat run of 6 px or more)"""
    b = a.copy()
    h, w = b.shape[:2]
    op = a[..., 3] == 255
    def step(y, x, d):
        c = tuple(int(v) for v in a[y, x, :3])
        if c not in RAMP_OF:
            return
        mat, i = RAMP_OF[c]
        ramp = PALETTE['ramps'][mat]
        b[y, x, :3] = RH.unhex(ramp[int(np.clip(i + d, 0, len(ramp) - 1))])
    for y, x in zip(*np.nonzero(op)):
        def clear(dy, dx):
            return not (0 <= y + dy < h and 0 <= x + dx < w) or not op[y + dy, x + dx]
        if clear(-1, 0) or clear(0, -1):
            step(y, x, 1)
        elif clear(1, 0) or clear(0, 1):
            step(y, x, -1)
        elif (x + 2 * y) % 5 == 0 and all(tuple(a[y, x + d, :3]) == tuple(a[y, x, :3]) for d in (-1, 1)):
            step(y, x, -1)
    return b


def rest_lid(a):
    """the broken sarcophagus (owner 2026-12-06: its lid read as floating): the drop's raised lid comes off and the top is
    drawn again in the drop's own view, the rim round the dark hollow and the back half of the broken lid lying flat on the
    rims (3 px thick, a jagged front edge, one crack); the shroud over the front corner hard-edged in three bone tones,
    outlined with the darkest one. The rim is the parallelogram FL + s * FV + t * RV of the drop (0 <= s, t <= 1)"""
    a = a.copy()
    hh, ww = a.shape[:2]
    v, u = np.mgrid[0:hh, 0:ww]
    FL, FV, RV = (3.0, 36.0), (30.0, 7.0), (25.0, -20.0)
    det = FV[0] * RV[1] - FV[1] * RV[0]

    def st(x, y):
        px, py = x - FL[0], y - FL[1]
        return (px * RV[1] - py * RV[0]) / det, (FV[0] * py - FV[1] * px) / det

    stone = [np.array(RH.unhex(c), np.uint8) for c in PALETTE['ramps']['stone']]
    bone = [np.array(RH.unhex(c), np.uint8) for c in PALETTE['ramps']['bone']]
    g = grain(8851)[v % CELL, u % CELL]
    op = a[..., 3] > 0
    lum = a[..., :3].astype(np.int64).sum(-1)
    sat = a[..., :3].astype(np.int64).max(-1) - a[..., :3].astype(np.int64).min(-1)
    cloth = op & (lum > 480) & (sat < 60)                  # the drop's shroud: pale and grey
    s, t = st(u, v)
    a[op & ((t > 1.06) | (s < -0.04)) & (v < 40)] = 0      # the raised lid
    top = (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)

    def paint(m, col):
        a[m, :3] = col
        a[m, 3] = 255

    rim = top & ((s < 0.1) | (s > 0.9) | (t < 0.13) | (t > 0.87))
    paint(top & ~rim, stone[0])
    paint(top & ~rim & (g > 40) & ((u + v) % 3 == 0), stone[1])
    paint(top & ~rim & (t > 0.7), stone[2])                 # the inner back wall catches the light
    paint(top & ~rim & (t > 0.7) & (s < 0.18), stone[3])
    paint(rim, stone[6])
    paint(rim & (g > 48), stone[5])
    paint(top & ((s < 0.04) | (t > 0.96)), stone[7])        # the rim's free edges facing the light
    inner = rim & ~(np.roll(rim, 1, 0) & np.roll(rim, -1, 0) & np.roll(rim, 1, 1) & np.roll(rim, -1, 1)) & top
    inner &= (s > 0.05) & (s < 0.95) & (t > 0.06) & (t < 0.94)
    paint(inner & ((s > 0.5) | (t < 0.5)), stone[4])
    # the lid's back half on the rims: lid top over (s, t) of the pixel 3 px lower, its broken face between
    jag = np.array([0, 2, 1, 3, 1, 0, 2, 4, 2, 1, 0, 1, 3, 2, 0, 1])

    def lid_at(dy):
        s2, t2 = st(u, v + dy)
        edge = 0.46 + 0.035 * jag[np.clip((s2 * 15.99).astype(np.int64), 0, 15)]
        return (s2 >= -0.03) & (s2 <= 1.03) & (t2 >= edge) & (t2 <= 1.03)

    ltop = lid_at(3)
    lbody = ltop | lid_at(2) | lid_at(1) | lid_at(0)
    s3, t3 = st(u, v + 3)
    paint(lbody & ~ltop, stone[4])
    paint(lbody & ~ltop & ~lid_at(1) & lid_at(0), stone[3])
    paint(ltop, stone[7])
    paint(ltop & (g > 44), stone[6])
    paint(ltop & ((s3 < 0.0) | (t3 > 0.99)), stone[8])
    crack = ltop & (np.abs(s3 - 0.58 - (t3 - 0.6) * 0.5) < 0.03) & (t3 > 0.62)
    paint(crack, stone[2])
    # the lid's shadow on the hollow under its broken edge
    shade = top & ~rim & ~lbody & lid_at(-2)
    paint(shade, stone[0])
    # the shroud: the drop's cloth in three flat bone tones, a lump on the corner of the rim, the darkest tone round it
    s0, t0 = st(u, v)
    lump = top & (s0 > 0.84) & (t0 < 0.16) & ~lbody
    cl = (cloth & ~lbody) | lump
    tone = np.where(lum > 640, 4, np.where(lum > 560, 3, 2))
    a[cl, :3] = np.array(bone)[np.where(lump, 4, tone)][cl]
    pc = np.pad(cl, 1)
    edge = cl & ~(pc[:-2, 1:-1] & pc[2:, 1:-1] & pc[1:-1, :-2] & pc[1:-1, 2:])
    a[edge, :3] = bone[0]
    # one outline round the whole piece (craft() turns it into the selective outline)
    op = a[..., 3] > 0
    po = np.pad(op, 1)
    out = op & ~(po[:-2, 1:-1] & po[2:, 1:-1] & po[1:-1, :-2] & po[1:-1, 2:])
    a[out, :3] = RH.unhex(PALETTE['outline'][0])
    return a


def drop_piece(key, name, w, h):
    if key == 'statue':
        return craft(statue_from(name))
    a = tidy(snap(load_drop(name), warm=key in LIT_KEYS or key == 'lectern'))
    a = fit(a, w * CELL, h * CELL)
    a = craft(rest_lid(a) if key == 'sarcophagus_open' else a)
    return shade_edges(a) if key in ('blood_splatter', 'blood_smear') else a


FLAME_RGB = {RH.unhex(x) for x in PALETTE['ramps']['flame']}


def flicker(a, coal=False):
    """four phases of a lit drop: the flame pixels (colours of the flame ramp) lift and recolour, a glow ring (alpha GLOW) round
    them; the coals of the brazier pulse in place"""
    rgb = [tuple(p) for p in a[..., :3].reshape(-1, 3)]
    hot = (a[..., 3] == 255) & np.array([c in FLAME_RGB for c in rgb]).reshape(a.shape[:2])
    hot &= a[..., :3].astype(np.int64).sum(-1) > 300 if not coal else hot
    ramp = [np.array(RH.unhex(x), np.uint8) for x in PALETTE['ramps']['flame']]
    frames = []
    for p in range(4):
        f = a.copy()
        lift = (0, 1, 0, 0)[p] if not coal else 0
        moved = np.zeros_like(hot)
        if lift:
            moved[:-lift] = hot[lift:]
        else:
            moved = hot.copy()
        idx = (2, 3, 2, 1)[p]
        add = moved & (f[..., 3] == 0)
        f[add, :3] = ramp[idx]
        f[add, 3] = 255
        tips = moved & ~np.roll(moved, 1, 0)
        f[moved, :3] = ramp[idx]
        f[tips, :3] = ramp[min(4, idx + 1)]
        rr = (1, 2, 2, 1)[p]
        ring = np.zeros_like(hot)
        for dy in range(-rr - 1, rr + 1):
            for dx in range(-rr, rr + 1):
                ring |= np.roll(np.roll(moved, dy, 0), dx, 1)
        ring &= f[..., 3] == 0
        f[ring, :3] = ramp[3]
        f[ring, 3] = GLOW
        frames.append(f)
    return frames


# ------------------------------------------------------------------------------------------------------------- all pieces
def frames_of(r):
    key, g = r['key'], r['group']
    w, h = int(r['w']), int(r['h'])
    if g == 'ground':
        return [GROUND_FN[r['family']](r['piece'][-1]).render()]
    if g == 'border':
        return [border(r['family'], r['piece'][4:]).render()]
    if g == 'wall':
        return [craft(wall(r['family'][6:], r['piece']).render())]
    if g == 'door':
        return [craft(door(key).render())]
    src = r['source']
    if g == 'lit':
        if key == 'sconce_h':
            return [craft(sconce(True, k).render()) for k in range(4)]
        if key == 'sconce_v':
            return [craft(sconce(False, k).render()) for k in range(4)]
        if key == 'floor_candle':
            return [craft(floor_candle(k).render()) for k in range(4)]
        return flicker(drop_piece(key, src[9:], w, h), coal=key == 'brazier')
    if src != 'code':
        return [drop_piece(key, src[9:], w, h)]
    fn = {'ritual_circle': ritual_circle, 'sigil_pentagram': lambda: small_sigil('pentagram'),
          'sigil_eye': lambda: small_sigil('eye'), 'sigil_runes': lambda: small_sigil('runes'), 'chains': chains,
          'cobweb_nw': lambda: cobweb('nw'), 'cobweb_ne': lambda: cobweb('ne')}[key]
    return [craft(fn().render())]


_DRAWN = {}


def draw_all():
    if 'all' not in _DRAWN:
        _DRAWN['all'] = {r['key']: frames_of(r) for r in pieces()}
    return {k: [f.copy() for f in v] for k, v in _DRAWN['all'].items()}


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
    lines = ['-- Generated by client/tools/sprites/gen_crypt_kit.py table --write from its table (art_import/crypt_kit.csv). Do not edit.',
             '-- The crypt kit of client pair %d (O886): key -> server id (client id + 4000), canvas w x h tiles, group' % PAIR,
             '-- (ground / border / wall / door / decor / lit), family, walk (false: the item blocks its tile), lit, door (the other',
             '-- state of a door). Read by crypt_doors.lua and server/tests/areagen_cryptkit_test.lua. Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR, 'M.first = %d' % int(rows[0]['server_id']),
             'M.last = %d' % int(rows[-1]['server_id']), '', 'M.items = {']
    sid = {r['key']: int(r['server_id']) for r in rows}
    other = {}
    for a, b in DOOR_PAIRS:
        other[a], other[b] = b, a
    body = []
    for r in rows:
        parts = ['id = %d' % int(r['server_id']), 'w = %d' % int(r['w']), 'h = %d' % int(r['h']), 'group = "%s"' % r['group'],
                 'family = "%s"' % r['family'], 'piece = "%s"' % r['piece']]
        if KINDS[r['kind']][2] & SOLID:
            parts.append('walk = false')
        if int(r['phases']) > 1:
            parts.append('lit = true')
        if r['key'] in other:
            parts.append('door = %d' % sid[other[r['key']]])
            parts.append('open = %s' % ('true' if r['key'].endswith('_open') else 'false'))
        body.append('\t["%s"] = {%s}' % (r['key'], ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


def wire_text(rows):
    out = ['server,client,animation,group']
    out += ['%d,%d,1,' % (int(r['server_id']), int(r['client_id'])) for r in rows if int(r['phases']) > 1]
    return '\n'.join(out) + '\n'


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id', 'extra'])
    for r in rows:
        extra = 'family=crypt_kit|group=%s|piece=%s' % (r['group'], r['piece']) + ('|ms=%d' % int(r['ms']) if int(r['phases']) > 1 else '')
        w.writerow([r['key'], 'item', IMPORT_KIND[r['kind']], r['name'], 'crypt_kit/%s' % r['key'], 0, 0, r['w'], r['h'], 1,
                    r['phases'], r['flags'], 'new', '', extra])
    return out.getvalue()


def strip(frames):
    return np.concatenate(frames, axis=1)


def words_errors(rows):
    """every committed drop has its words (our own text, the tool, size and view); every drop a row reads is in it"""
    errs = []
    have = {}
    if os.path.exists(WORDS):
        for w in csv.DictReader(open(WORDS, encoding='utf-8')):
            have[w['file']] = w
    files = sorted(f for f in os.listdir(DROPS) if f.endswith('.png')) if os.path.isdir(DROPS) else []
    for f in files:
        if f not in have or not have[f].get('words'):
            errs.append('art_import/crypt_kit/%s has no words in crypt_kit_words.csv' % f)
    for f in have:
        if f not in files:
            errs.append('crypt_kit_words.csv names %s, not committed' % f)
    for r in rows:
        if r['source'].startswith('pixellab:') and r['source'][9:] not in have:
            errs.append('%s: its drop has no words' % r['key'])
    return errs


# ------------------------------------------------------------------------------------------------------------- the bar
def piece_problems(r, frames):
    out = []
    w, h = int(r['w']) * CELL, int(r['h']) * CELL
    if len(frames) != int(r['phases']):
        out.append('%d frames, want %d' % (len(frames), int(r['phases'])))
    lit = r['group'] == 'lit'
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
            out.append('a border or object leaves part of the canvas free')
        ms = sc.measure(a)
        if ms['isolated'] or ms['specks'] or ms['holes']:
            out.append('lone pixels %d, specks %d, holes %d' % (ms['isolated'], ms['specks'], ms['holes']))
        cols = {tuple(c) for c in a[vis][:, :3].tolist()}
        if not cols <= colours():
            out.append('a colour outside the crypt palette')
    if lit and len({digest([f]) for f in frames}) != 4:
        out.append('a lit piece changes in every phase')
    if r['key'] == 'statue':
        ln = OL.lean(frames[0])
        if ln is None or not OL.LEAN[0] <= ln <= OL.LEAN[1]:
            out.append('lean %s outside the O728 band %s' % (ln, OL.LEAN))
    return out


def seam_problems(arts):
    """the grounds join: every variant pair of a family meets on its edges as the variant meets itself (no jump bigger than
    inside the tile); a border side repeats along itself; the south / east border reaches its tile edge"""
    out = []
    for fam in FAMILIES:
        vs = variants(fam)
        for a in vs:
            for b in vs:
                A = arts['%s_%s' % (fam, a)][0][..., :3].astype(int)
                B = arts['%s_%s' % (fam, b)][0][..., :3].astype(int)
                def jump(P, Q):
                    return np.abs(P[:, -1] - Q[:, 0]).mean() + np.abs(P[-1] - Q[0]).mean()
                j, own = jump(A, B), (jump(A, A) + jump(B, B)) / 2
                if j > own * 1.3 + 12:
                    out.append('%s: %s next to %s jumps at the edge (%d, each with itself %d)' % (fam, a, b, j, own))
        n = arts['%s_border_n' % fam][0][..., 3] > 0
        w = arts['%s_border_w' % fam][0][..., 3] > 0
        if abs(int(n[:, 0].sum()) - int(n[:, -1].sum())) > 1 or abs(int(w[0].sum()) - int(w[-1].sum())) > 1:
            out.append('%s: a border side does not repeat along itself' % fam)
        if not (arts['%s_border_s' % fam][0][-1, :, 3] > 0).all() or not (arts['%s_border_e' % fam][0][:, -1, 3] > 0).all():
            out.append('%s: the south / east border does not reach its tile edge' % fam)
        g = arts['%s_a' % fam][0]
        nb = arts['%s_border_n' % fam][0]
        m = nb[0, :, 3] > 0
        if (np.abs(nb[0, m, :3].astype(int) - g[0, m, :3].astype(int)).sum(-1) > 90).mean() > 0.25:
            out.append('%s: the north border is not its ground at the edge' % fam)
    return out


def check(quiet=False):
    say = (lambda *a: None) if quiet else print
    rows = pieces()
    errs = table_errors(rows) + words_errors(rows)
    have = list(csv.DictReader(open(SPEC, encoding='utf-8'))) if os.path.exists(SPEC) else []
    if [[str(r[k]) for k in FIELDS] for r in rows] != [[r[k] for k in FIELDS] for r in have]:
        errs.append('art_import/crypt_kit.csv is not the table of the script (run gen_crypt_kit.py table --write)')
    if (open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else '') != ids_text(rows):
        errs.append('server/data/lib/chaos_crypt_kit_ids.lua is stale (run gen_crypt_kit.py table --write)')
    if (open(WIRE, encoding='utf-8').read() if os.path.exists(WIRE) else '') != wire_text(rows):
        errs.append('server/data/items/item_wire_crypt.csv is stale (run gen_crypt_kit.py table --write)')
    arts = draw_all()
    _DRAWN.clear()
    again = draw_all()
    if any(digest(arts[k]) != digest(again[k]) for k in arts):
        errs.append('two draws differ')
    for r in rows:
        errs += ['%s: %s' % (r['key'], e) for e in piece_problems(r, arts[r['key']])]
    errs += seam_problems(arts)
    if (open(SUMS, encoding='utf-8').read() if os.path.exists(SUMS) else '') != sums_text(arts):
        errs.append('art_import/crypt_kit.sums is stale (run gen_crypt_kit.py table --write)')
    if len({digest(a) for a in arts.values()}) != len(arts):
        errs.append('two pieces are the same picture')
    for e in errs:
        print('FAIL', e)
    say('crypt kit: %d pieces, %s' % (len(rows), 'OK' if not errs else '%d problems' % len(errs)))
    return 1 if errs else 0


def cmd_table(write):
    rows = pieces()
    if write:
        arts = draw_all()
        open(SPEC, 'w', encoding='utf-8', newline='').write(spec_text(rows))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(arts))
        open(IDS_LUA, 'w', encoding='utf-8', newline='').write(ids_text(rows))
        open(WIRE, 'w', encoding='utf-8', newline='').write(wire_text(rows))
        print('wrote', ', '.join(os.path.relpath(p, ROOT) for p in (SPEC, SUMS, IDS_LUA, WIRE)))
    else:
        sys.stdout.write(spec_text(rows))
    return 0


# ------------------------------------------------------------------------------------------------------------- previews
def sheet(arts, scale=1, phase=0):
    rows = pieces()
    groups = [[r for r in rows if r['group'] == 'ground']]
    groups += [[r for r in rows if r['group'] == 'border' and r['family'] == f] for f in FAMILIES]
    groups += [[r for r in rows if r['group'] == g] for g in ('wall', 'door', 'decor', 'lit')]
    width = 1100
    lines, cur, cw = [], [], 2
    for g in groups:
        for r in g:
            ww = int(r['w']) * CELL + 4
            if cw + ww > width:
                lines.append(cur)
                cur, cw = [], 2
            cur.append(r)
            cw += ww
        lines.append(cur)
        cur, cw = [], 2
    lines = [ln for ln in lines if ln]
    heights = [max(int(r['h']) for r in ln) * CELL + 4 for ln in lines]
    img = np.zeros((sum(heights), width, 4), np.uint8)
    img[..., :3] = (40, 36, 46)
    img[..., 3] = 255
    y = 0
    for ln, hh in zip(lines, heights):
        x = 2
        for r in ln:
            fr = arts[r['key']]
            a = fr[phase % len(fr)]
            h_, w_ = a.shape[:2]
            yy = y + hh - 2 - h_
            reg = img[yy:yy + h_, x:x + w_]
            al = a[..., 3:4].astype(np.int64)
            reg[..., :3] = (a[..., :3].astype(np.int64) * al + reg[..., :3].astype(np.int64) * (255 - al)) // 255
            x += w_ + 4
        y += hh
    if scale > 1:
        img = img.repeat(scale, 0).repeat(scale, 1)
    return img


def cmd_sheets(out):
    os.makedirs(out, exist_ok=True)
    arts = draw_all()
    for s in (1, 3):
        Image.fromarray(sheet(arts, s), 'RGBA').save(os.path.join(out, 'crypt_kit_sheet_%dx.png' % s))
    print('sheets in', out)
    return 0


def sample_room():
    """a crypt room: {(x, y): family}, objects [(key, x, y)] (base tile)"""
    W, H = 20, 15
    fam = {(x, y): 'crypt_bone' for x in range(W) for y in range(H)}
    for y in range(2, 13):
        for x in range(2, 18):
            fam[(x, y)] = 'crypt_flag'
    for y in range(2, 13):
        for x in (9, 10):
            fam[(x, y)] = 'crypt_cobble'
    for x, y in ((5, 9), (6, 9), (5, 10), (6, 10), (7, 10), (13, 5), (14, 5), (14, 6)):
        fam[(x, y)] = 'crypt_blood'
    for x, y in ((3, 11), (4, 12), (16, 3), (17, 4)):
        fam[(x, y)] = 'crypt_bone'
    objs = [('wall_stone_corner', 1, 1)] + [('wall_stone_h', x, 1) for x in range(2, 9)] + [('door_h_closed', 9, 1),
            ('gate_h_open', 10, 1)] + [('wall_ossuary_h', x, 1) for x in range(11, 18)] + [('wall_stone_end_h', 18, 1)]
    objs += [('wall_stone_v', 1, y) for y in range(2, 8)] + [('door_v_open', 1, 8)] + [('wall_ossuary_v', 1, y) for y in range(9, 13)]
    objs += [('wall_stone_end_v', 1, 13), ('wall_stone_pole', 18, 13)]
    objs += [('sconce_h', 4, 1), ('sconce_h', 14, 1), ('sconce_v', 1, 5),
             ('statue', 4, 3), ('statue', 16, 3), ('sarcophagus', 6, 6), ('sarcophagus_open', 15, 8), ('altar', 10, 11),
             ('ritual_circle', 10, 7), ('candles', 8, 10), ('candles', 12, 10), ('candelabrum', 7, 4), ('brazier', 13, 4),
             ('floor_candle', 11, 4), ('ossuary_shelf', 17, 12), ('coffin', 4, 12), ('column_broken', 3, 7),
             ('column_fallen', 16, 11), ('gravestone', 12, 13), ('urn', 2, 2), ('urn_toppled', 3, 2), ('lectern', 13, 9),
             ('skull_pile', 17, 6), ('bone_pile', 5, 4), ('bones_scattered', 8, 8), ('skeleton_slumped', 2, 10),
             ('blood_splatter', 12, 6), ('blood_smear', 6, 11), ('sigil_pentagram', 14, 11), ('sigil_eye', 3, 5),
             ('sigil_runes', 15, 5), ('chains', 2, 6), ('cobweb_nw', 2, 2), ('cobweb_ne', 17, 2)]
    return fam, objs, W, H


def put(img, tx, ty, a):
    h_, w_ = a.shape[:2]
    x1, y1 = (tx + 1) * CELL, (ty + 1) * CELL
    x0, y0 = x1 - w_, y1 - h_
    sx, sy = max(0, -x0), max(0, -y0)
    reg = img[max(0, y0):y1, max(0, x0):x1]
    a = a[sy:, sx:]
    al = a[..., 3:4].astype(np.int64)
    reg[...] = (a[..., :3].astype(np.int64) * al + reg * (255 - al)) // 255


def scene(phase=0, arts=None, extra=None):
    """RGB of the sample room: grounds, borders of the higher families, then the objects by row (extra: more [(rgba, x, y)])"""
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import map_tile_rules as MR
    arts = arts or draw_all()
    fam, objs, W, H = sample_room()
    img = np.zeros((H * CELL, W * CELL, 3), np.int64)
    for (x, y), f in fam.items():
        vs = variants(f)
        v = vs[RH.mix(x, y) % len(vs)]
        put(img, x, y, arts['%s_%s' % (f, v)][0])
    for y in range(H):
        for x in range(W):
            f0 = fam[(x, y)]
            for hi in FAMILIES:
                if ZORDER[hi] <= ZORDER[f0]:
                    continue
                near = {(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if fam.get((x + dx, y + dy)) == hi}
                for nm in MR.border_pieces((0, -1) in near, (1, 0) in near, (0, 1) in near, (-1, 0) in near, (1, -1) in near,
                                           (-1, -1) in near, (1, 1) in near, (-1, 1) in near):
                    put(img, x, y, arts['%s_border_%s' % (hi, nm)][0])
    items = [(arts[k][phase % len(arts[k])], x, y) for k, x, y in objs] + list(extra or [])
    for a, x, y in sorted(items, key=lambda o: (o[2], o[1])):
        put(img, x, y, a)
    return np.clip(img, 0, 255).astype(np.uint8)


def mp4(frames, path, scale, fps=5, size=None):
    tmp = tempfile.mkdtemp(prefix='ck_frames_', dir=os.path.dirname(os.path.abspath(path)))
    try:
        for k, f in enumerate(frames):
            Image.fromarray(np.ascontiguousarray(f.repeat(scale, 0).repeat(scale, 1)), 'RGB').save(os.path.join(tmp, 'f%04d.png' % k))
        vf = 'pad=ceil(iw/2)*2:ceil(ih/2)*2' if size is None else 'scale=%s:flags=neighbor' % size
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(tmp, 'f%04d.png'),
                        '-pix_fmt', 'yuv420p', '-vf', vf, path], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_preview(out, extra=None):
    os.makedirs(out, exist_ok=True)
    arts = draw_all()
    frames = [scene(k, arts, extra) for k in range(4)]
    p = os.path.join(out, 'crypt_kit_scene.png')
    Image.fromarray(frames[0], 'RGB').save(p)
    Image.fromarray(frames[0].repeat(2, 0).repeat(2, 1), 'RGB').save(os.path.join(out, 'crypt_kit_scene_2x.png'))
    loop = [frames[k % 4] for k in range(40)]
    mp4(loop, os.path.join(out, 'crypt_kit_1x.mp4'), 1)
    mp4(loop, os.path.join(out, 'crypt_kit_2x.mp4'), 2)
    print('wrote', p, 'and the 1x / 2x MP4s')
    return 0


PREVIEW_LOOKS = (128, 136)       # a plain male and female citizen look of the pair, standing beside the pieces for scale


LOOK_COLOURS = {(255, 255, 0): (150, 110, 70), (255, 0, 0): (120, 50, 50), (0, 255, 0): (70, 70, 100), (0, 0, 255): (70, 55, 40)}


def outfit_rgba(dat, spr, look, direction='south'):
    """the look's first frame, its template layer coloured with plain dark colours (head, body, legs, feet)"""
    from datspr import render_thing
    t = dat.outfit(look)
    if t is None:
        return None
    base = np.asarray(render_thing(t, spr, direction=direction)).astype(np.int64)
    if t.layers > 1:
        only = np.asarray(_template(t, spr, direction)).astype(np.int64)
        for key, col in LOOK_COLOURS.items():
            m = (only[..., 3] > 0) & (np.abs(only[..., :3] - np.array(key)).sum(-1) < 60)
            base[m, :3] = base[m, :3] * np.array(col) // 255
    return base.astype(np.uint8)


def _template(t, spr, direction):
    from datspr import sprite_index
    from PIL import Image as Im
    x = {'north': 0, 'east': 1, 'south': 2, 'west': 3}[direction] if t.px >= 4 else 0
    canvas = Im.new('RGBA', (t.w * 32, t.h * 32), (0, 0, 0, 0))
    for hh in range(t.h):
        for ww in range(t.w):
            a = spr.sprite(t.sprites[sprite_index(t, x, 0, 0, 1, 0, ww, hh)])
            if a is not None:
                canvas.alpha_composite(Im.fromarray(a, 'RGBA'), ((t.w - 1 - ww) * 32, (t.h - 1 - hh) * 32))
    return canvas


def outfits(dat_path, spr_path):
    """[(rgba, x, y)] the preview looks of a pair, standing in the sample room"""
    from datspr import Dat, Spr
    d, s = Dat(dat_path), Spr(spr_path)
    spots = ((6, 3), (11, 9))
    return [(outfit_rgba(d, s, lk), x, y) for lk, (x, y) in zip(PREVIEW_LOOKS, spots) if outfit_rgba(d, s, lk) is not None]


STATUE_CANDIDATES = ('statue_scythe.png', 'statue_sword.png', 'statue_sword64.png')


def cmd_statues(out, dat_path, spr_path):
    """the statue candidates side by side with a pair look on a real crypt floor, 1x and 3x (never committed)"""
    from datspr import Dat, Spr
    d, s = Dat(dat_path), Spr(spr_path)
    arts = draw_all()
    look = outfit_rgba(d, s, PREVIEW_LOOKS[0])
    cols = len(STATUE_CANDIDATES)
    W, H = cols * 4 + 1, 4
    img = np.zeros((H * CELL, W * CELL, 3), np.int64)
    for y in range(H):
        for x in range(W):
            put(img, x, y, arts['crypt_flag_%s' % 'abc'[RH.mix(x, y) % 3]][0])
    for k, name in enumerate(STATUE_CANDIDATES):
        a = statue_from(name)
        put(img, k * 4 + 2, 2, a)
        if look is not None:
            put(img, k * 4 + 3, 2, look)
        print('%s: lean %s, %d x %d' % (name, OL.lean(a), a.shape[1], a.shape[0]))
    os.makedirs(out, exist_ok=True)
    rgb = np.clip(img, 0, 255).astype(np.uint8)
    for sc in (1, 3):
        Image.fromarray(rgb.repeat(sc, 0).repeat(sc, 1), 'RGB').save(os.path.join(out, 'crypt_statues_%dx.png' % sc))
    print('statue candidates in', out)
    return 0


# ------------------------------------------------------------------------------------------------------------- pair
def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def build(dat, spr, out_dir, want_md5=BASE_DAT_MD5, first=FIRST, expect=EXPECT_ITEMS):
    """the base pair + the pieces appended as new items (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    if os.path.abspath(os.path.dirname(dat)) == os.path.abspath(out_dir):
        sys.exit('out-dir must differ from the input dir')
    have = md5_of(dat)
    if have != want_md5:
        sys.exit('refused: the input dat has md5 %s, this step takes the pair of %s only' % (have, want_md5))
    if check(quiet=True):
        sys.exit('refused: `check` fails (the table, the sums or the ids file are not current)')
    rows = pieces()
    arts = draw_all()
    work = tempfile.mkdtemp(prefix='crypt_kit_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'crypt_kit'))
        for r in rows:
            Image.fromarray(strip(arts[r['key']]), 'RGBA').save(os.path.join(work, 'crypt_kit', r['key'] + '.png'))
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
    print('crypt kit: %d items %d..%d appended%s' % (len(rows), first, first + len(rows) - 1, '' if not bad else '; live check FAILS'))
    return 1 if bad else 0


def live(dat, spr, first=FIRST, log=print, assets=None):
    """the pair holds every piece at its id: size, phases, dat flags and the pixels; [] = fine. Pending while
    client_pair.PAIR_ASSETS is under PAIR and the pair has no item of this step yet."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
    import client_pair
    a = client_pair.PAIR_ASSETS if assets is None else assets
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    if a < PAIR and (first not in items or max(items) < first + len(pieces()) - 1):
        log('live: pending, the pair has not the crypt kit and PAIR_ASSETS is %d (it comes with pair %d)' % (a, PAIR))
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
        got = RH.pair_frames(s, g, w, h, ph)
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
    if cmd == 'preview' and len(a) in (2, 6) and (len(a) == 2 or (a[2] == '--dat' and a[4] == '--spr')):
        return cmd_preview(a[1], outfits(a[3], a[5]) if len(a) == 6 else None)
    if cmd == 'statues' and len(a) == 6 and a[2] == '--dat' and a[4] == '--spr':
        return cmd_statues(a[1], a[3], a[5])
    if cmd == 'build' and len(a) == 4:
        return build(a[1], a[2], a[3])
    if cmd == 'live' and len(a) == 3:
        bad = live(a[1], a[2])
        for b in bad:
            print('FAIL', b)
        print('crypt kit live: %d pieces, %s' % (len(pieces()), 'OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
