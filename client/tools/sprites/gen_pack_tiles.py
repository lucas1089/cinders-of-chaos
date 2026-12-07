#!/usr/bin/env python3
"""The best of the owner's 16 px tile packs as client items of pair 110: four grounds with their 12 border pieces each
and the decoration of forests, caves, ruins and dungeons (O910; client/MANIFEST.md "Pair 110", server/README.md "Pack tiles
of pair 110 (O910)").

    python3 -I gen_pack_tiles.py table --src DIR ... [--write]       # the table art_import/pack_tiles.csv and pack_tiles.sums
    python3 -I gen_pack_tiles.py check [--src DIR ...]               # CI, no pack: table rules, names, sums, ids file; with
                                                                     #   --src also every picture against the packs
    python3 -I gen_pack_tiles.py ids [--check]                       # -> server/data/lib/chaos_pack_tiles_ids.lua
    python3 -I gen_pack_tiles.py build DAT SPR OUT --src DIR ... [--expect-md5 MD5]   # a pair whose items end at 46769
                                                                     #   (pair 109: pair 108 plus two monsters) -> OUT
    python3 -I gen_pack_tiles.py live DAT SPR [--src DIR ...]        # the pair holds every row at its id, pixel for pixel;
                                                                     #   pending while client_pair.PAIR_ASSETS < 110
    python3 -I gen_pack_tiles.py sheet OUT.png --src DIR ...         # contact sheet of every piece at 1x and 3x (never committed)

Owner 2026-12-07 ("E os tiles novos?"): 16 px tile packs of one vendor (docs/CREDITS.md names it; this file does not).
Licence: use and edits in a commercial game allowed; the source files may not be passed on, shipped so a player can save the
art, or used to train or build any AI. So no picture of the packs is committed or sent to any service, nothing of them feeds a
style or rule learner, and the script names every source by `src`, the first 12 hex of the sha256 of its file (no file or pack
name). Read by this local script only; nothing in the packs is run. The shipped client carries the art in the encrypted pair
(O827, O904).

The packs draw on a 16 px grid at one art pixel per pixel (pixel_grid.py finds scale 1). The game tile is 32 px, so nothing is
resampled: a ground tile is 2 x 2 pack cells and a decoration keeps its own pixels (a 64 px tree is a 2 x 2 item, as our trees).

Grounds (GROUNDS): each pack ground is a flat colour with a 3 x 3 patch (corners, edges, fill) and, for three of them, a 2 x 2
hole (inner corners). The plain tile a is the fill cell four times with seeded 2 x 1 and 2 x 2 clumps of the patch's own
darker and lighter shades (texture(): a flat colour cannot pass the bar, and the clumps wrap at 32 px so the ground tiles);
the variants b and c paste a small 32 px detail of the pack (pebbles, sprouts, flowers) over it.
The 12 border pieces of the planner's order (ChaosAreaGenCore.borderPieces: the piece lies on the lower tile, `n` = the
ground is on its north) are put together from half-tile cells, so a border is half a tile deep:
  n  top half: the patch's bottom edge cell twice     s  bottom half: its top edge cell twice
  w  left half: its right edge cell twice             e  right half: its left edge cell twice
  cnw top-left quarter: the patch's bottom-right corner (cne bottom-left, csw top-right, cse top-left)
  dnw top-left quarter: the hole's top-left cell (ground on its north and west), with n's top-right and w's bottom-left
      (dne, dse, dsw the same turned); a ground with no hole takes the union of the two edge cells for that quarter
The test (gen_pack_tiles_test.py) measures every piece against the edge band of its name.

Decoration (DECOR): a picture file trimmed to its opaque pixels, or one connected part of a sheet (a point inside it); the
canvas is the smallest w x h tiles that hold it, the art centred and standing 1 px over the bottom (the dat draws a large item
up and left of its tile). Kinds: solid (notwalkable, blockpath: trees, rocks, crystals, ruins, statues), flat (walkable:
mushrooms, reeds, ferns). A glowing piece carries a light (level, colour of the 216 colour cube).

Every picture, in order: alpha cut at 128 (0 / 255, no colour under a clear pixel); a picture lit from the right (craft_check
lit_x above its kind's band) is mirrored; one above the band's sat_mean is pulled toward its luma (gen_loot_icons.desaturate);
then the O887 craft rules by code (craft_fix.py), the first of FORMS whose result passes craft_check with at most ALLOW rows off
(full = tone, outline, despeck, clumps; soft = tone, despeck, clumps; light = tone, despeck; bare = despeck). A ground family
takes the form of its plain tile for all its pieces (wrap on, so a ground still tiles; a ground the forms cannot bring inside
the bar is left out with its borders). A decoration no form brings inside the bar is left out (an `out` row).

Ids: client 46770.. after the 46,769 items of pair 109 (pair 108's items; pair 109 adds outfits only), server id = client id +
4000. Server step server/tools/install_pack_tiles.py (install_all step `packtiles`, behind client_pair.PAIR_PACK_TILES = 110);
editor brushes from the table (server/tools/gen_editor_brushes.py). Needs numpy and Pillow (the fx venv of CI).
"""
import csv
import glob
import hashlib
import io
import os
import shutil
import struct
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

TABLE = os.path.join(HERE, 'art_import', 'pack_tiles.csv')
SUMS = os.path.join(HERE, 'art_import', 'pack_tiles.sums')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_pack_tiles_ids.lua')

PAIR = 110                                           # client_pair.PAIR_PACK_TILES
EXPECT_ITEMS = 46769                                 # the last item of pair 109 (= pair 108: the loot icons end at 46769)
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL, HALF = 32, 16
ALLOW = 3
FORMS = ('full', 'soft', 'light', 'bare')
KINDS = ('ground', 'border', 'solid', 'flat')
BORDER_NAMES = ('n', 'e', 's', 'w', 'cnw', 'cne', 'csw', 'cse', 'dnw', 'dne', 'dse', 'dsw')
SOLID, MISSILE, PATH, ONTOP = 1, 2, 4, 1 << 13
COLUMNS = ('n', 'key', 'kind', 'family', 'piece', 'client_id', 'server_id', 'name', 'name_pt', 'w', 'h', 'flags', 'otb_group',
           'otb_flags', 'top_order', 'speed', 'light_level', 'light_color', 'src', 'detail', 'mirror', 'desat', 'form',
           'rows_off')
OUT_COLUMNS = ('key', 'src', 'why')

# (family, English, pt-BR, ground speed, lift (the colours scaled by it before the craft: the slate is darker than the bar's
#  luma_p95), ground sheet src, patch (col, row) of its 3 x 3 in 16 px cells, hole (col, row) of its 2 x 2 or None,
#  [the details of each tile: (src, x, y) of 32 px squares pasted over the fill])
GROUNDS = [
    ('wild_grass', 'wildwood grass', 'relva da mata', 150, 1.0, '85f8b3e3be96', (0, 0), (3, 1),
     [(), (('1c9e8f2823f8', 224, 304),), (('1c9e8f2823f8', 128, 304),)]),
    ('wild_dirt', 'trampled earth', 'terra batida', 160, 1.0, '85f8b3e3be96', (0, 3), (3, 4),
     [(), (('1c9e8f2823f8', 128, 480),), (('2868b98a0f28', 32, 464),)]),
    ('deep_moss', 'deep moss', 'musgo profundo', 170, 1.0, 'db3683be6d75', (0, 11), (3, 11),
     [(), (('1c9e8f2823f8', 80, 240),), (('1c9e8f2823f8', 160, 384),)]),
    ('shadow_slate', 'shadow slate', 'ardósia sombria', 130, 1.15, 'a53c999de6a0', (1, 0), None,
     [(), (('2868b98a0f28', 32, 480),), (('2868b98a0f28', 112, 448),)]),
]

# (key, English, pt-BR, kind, src, point in a sheet or None for the whole file, light (level, colour) or None)
DECOR = [
    # the forest
    ('dark_fir', 'dark fir', 'abeto escuro', 'solid', '7ce19c6b78f5', None, None),
    ('old_fir', 'old fir', 'abeto velho', 'solid', '37f76998334b', None, None),
    ('young_fir', 'young fir', 'abeto jovem', 'solid', '2eb7e1eda69d', None, None),
    ('old_oak', 'gnarled oak', 'carvalho velho', 'solid', 'ac12140ef5b6', None, None),
    ('wild_oak', 'wild oak', 'carvalho bravo', 'solid', '9d6e0b1d71ba', None, None),
    ('cut_stump', 'cut stump', 'toco cortado', 'solid', '65ca8d108c03', None, None),
    ('fallen_log', 'fallen log', 'tronco caído', 'solid', 'c2e701fb7397', None, None),
    ('split_trunk', 'split trunk', 'tronco partido', 'solid', '6103fa64a2d0', None, None),
    ('mossy_boulder', 'mossy boulder', 'pedregulho musgoso', 'solid', 'ec6e137675be', None, None),
    ('field_stones', 'field stones', 'pedras do campo', 'solid', '857956b65658', None, None),
    ('thicket', 'thicket', 'moita', 'solid', '40725ec70dac', None, None),
    ('brown_toadstools', 'brown toadstools', 'cogumelos pardos', 'flat', 'd344624ef629', None, None),
    ('blood_toadstools', 'blood toadstools', 'cogumelos sangrentos', 'flat', '00e46bb2d165', None, None),
    ('marsh_reeds', 'bog reeds', 'juncos do brejo', 'flat', 'a430fcaac065', None, None),
    # the rocky highland
    ('giant_glowcap', 'giant glowcap', 'cogumelo-lume gigante', 'solid', '201e1ec7c14f', None, (3, 29)),
    ('glowcap_cluster', 'glowcap cluster', 'tufo de cogumelos-lume', 'solid', 'f778d43c899b', None, (2, 29)),
    ('frost_shoots', 'frost shoots', 'brotos de geada', 'flat', '5a7ae93275d9', None, (2, 59)),
    ('broken_tower', 'broken tower', 'torre partida', 'solid', 'b73db779714e', None, None),
    ('tower_stump', 'tower stump', 'base de torre', 'solid', '294bf823fcc1', None, None),
    ('highland_pine', 'highland pine', 'pinheiro da serra', 'solid', '10e876a2f496', None, None),
    ('crooked_pine', 'crooked pine', 'pinheiro torto', 'solid', 'f7eac6cbd94e', None, None),
    # the cave growths
    ('dusk_crystal', 'dusk crystal', 'cristal do crepúsculo', 'solid', '80fe7db3d306', None, (3, 119)),
    ('verdigris_ore', 'verdigris ore', 'minério de azinhavre', 'solid', '96f98d3c53de', None, (2, 29)),
    ('rose_quartz_rock', 'rose quartz rock', 'rocha de quartzo rosa', 'solid', 'acef8a760c87', None, None),
    ('gold_vein_rock', 'gold vein rock', 'rocha de veio de ouro', 'solid', 'f5d0d4e98664', None, None),
    ('weeping_shroom', 'weeping shroom', 'cogumelo chorão', 'solid', 'c1fc0aeb9e5d', None, (2, 119)),
    ('lantern_jelly', 'lantern jelly', 'geleia-lanterna', 'flat', '7c862179c6e2', None, (2, 215)),
    ('amber_caps', 'amber caps', 'chapéus de âmbar', 'flat', 'd724343afa83', None, None),
    ('pale_stalk_shroom', 'pale stalk shroom', 'cogumelo de caule pálido', 'solid', '4be4f528cf7f', None, None),
    ('ember_bulbs', 'ember bulbs', 'bulbos de brasa', 'flat', '084242ed401c', None, (2, 198)),
    ('night_leaf', 'night leaf', 'folha noturna', 'flat', 'd76862487412', None, None),
    ('rune_crystal_rock', 'rune crystal rock', 'rocha de cristal rúnico', 'solid', '59813811bf0b', None, (2, 198)),
    ('cave_stalagmite', 'cave stalagmite', 'estalagmite', 'solid', '2868b98a0f28', (24, 50), None),
    ('starlit_stalagmite', 'starlit stalagmite', 'estalagmite estrelada', 'solid', '2868b98a0f28', (104, 50), (2, 29)),
    ('starlit_spire', 'starlit spire', 'agulha estrelada', 'solid', '2868b98a0f28', (111, 130), (2, 29)),
    # the crystals
    ('obsidian_crystals', 'obsidian crystals', 'cristais de obsidiana', 'solid', '8b6612d9384b', None, None),
    ('sky_crystals', 'sky crystals', 'cristais celestes', 'solid', '734a7cda1247', None, (3, 59)),
    ('blood_crystals', 'bloodstone crystals', 'cristais de sangue', 'solid', 'fbc5d96ffc1d', None, (3, 180)),
    ('violet_crystals', 'violet crystals', 'cristais violeta', 'solid', 'a83ff63bbe9d', None, (3, 119)),
    ('frost_crystals', 'frost crystals', 'cristais de gelo', 'solid', '473b79aae446', None, (3, 215)),
    # the bushes
    ('rust_bush', 'rust bush', 'arbusto ferrugem', 'solid', '731722313104', None, None),
    ('bloodbloom_bush', 'bloodbloom bush', 'arbusto de flor-sangue', 'solid', '559a1a2a94fd', None, None),
    ('charred_tree', 'burnt dead tree', 'árvore carbonizada', 'solid', '1d636089451d', None, None),
    ('charred_sapling', 'charred sapling', 'muda carbonizada', 'solid', '2f149f97bf21', None, None),
    ('wild_fern', 'wild fern', 'samambaia brava', 'flat', '76cf4e45d458', None, None),
    # the ruins
    ('overgrown_shrine', 'overgrown shrine', 'santuário tomado', 'solid', '78d19f49fe63', None, None),
    ('weathered_idol', 'weathered idol', 'ídolo gasto', 'solid', 'd58d505b1bc3', None, None),
    ('standing_stones', 'standing stones', 'círculo de pedras', 'solid', '93ba9976bfe5', None, None),
    ('crumbled_arch', 'crumbled arch', 'arco desabado', 'solid', '7c15af6a78ab', None, None),
    ('ivy_pillars', 'ivy pillars', 'pilares de hera', 'solid', '7a14ab8e1ddd', None, None),
    ('pale_colonnade', 'pale colonnade', 'colunata pálida', 'solid', '1df6b49f17ac', None, None),
    ('fallen_columns', 'fallen columns', 'colunas tombadas', 'solid', '2996131c92c0', None, None),
    # boulders and spires
    ('grey_boulders', 'grey boulders', 'pedregulhos cinzentos', 'solid', '1808bc8745b5', None, None),
    ('grey_stone', 'grey stone', 'pedra cinzenta', 'solid', 'a1c7005b760e', None, None),
    ('magma_boulders', 'magma boulders', 'pedregulhos de magma', 'solid', '15e3b4490a83', None, (2, 192)),
    ('magma_stone', 'magma stone', 'pedra de magma', 'solid', 'bdd069f8c68e', None, (1, 192)),
    ('rust_spires', 'rust spires', 'agulhas de ferrugem', 'solid', '8020e0d87355', None, None),
    # the dungeon
    ('dragon_skull', 'dragon skull', 'crânio de dragão', 'solid', 'cc85ba73c3ba', (20, 25), None),
    ('knight_statue', 'knight statue', 'estátua de cavaleiro', 'solid', 'cc85ba73c3ba', (80, 72), None),
    ('crimson_banner', 'crimson banner', 'estandarte carmesim', 'solid', 'cc85ba73c3ba', (175, 78), None),
    ('rotroot_husk', 'rotroot husk', 'casulo de raiz podre', 'solid', '750ca75c37e5', (40, 40), None),
    ('specimen_jar', 'specimen jar', 'jarro de espécime', 'solid', '750ca75c37e5', (248, 30), (2, 119)),
    ('alchemy_flask', 'alchemy flask', 'frasco alquímico', 'solid', '750ca75c37e5', (320, 42), (1, 119)),
]


class PackError(Exception):
    pass


# -------------------------------------------------------------------------------------------------------- pictures
def file_src(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def load_png(path):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert('RGBA'))


def prepare(a):
    """hard alpha: cut at 128 (0 / 255), no colour under a clear pixel"""
    a = np.array(a, dtype=np.uint8, copy=True)
    on = a[..., 3] >= 128
    a[..., 3] = np.where(on, 255, 0)
    a[~on] = 0
    return a


def digest(a):
    a = np.ascontiguousarray(a, np.uint8)
    return hashlib.sha256(('%dx%d;' % (a.shape[1], a.shape[0])).encode() + a.tobytes()).hexdigest()


def cell(sheet, c, r, n=HALF):
    return np.array(sheet[r * n:(r + 1) * n, c * n:(c + 1) * n], copy=True)


def over(dst, src):
    """src drawn over dst where src is opaque (same size)"""
    out = np.array(dst, copy=True)
    m = src[..., 3] > 0
    out[m] = src[m]
    return out


def quad(tl=None, tr=None, bl=None, br=None):
    out = np.zeros((CELL, CELL, 4), np.uint8)
    for q, (y, x) in ((tl, (0, 0)), (tr, (0, HALF)), (bl, (HALF, 0)), (br, (HALF, HALF))):
        if q is not None:
            out[y:y + HALF, x:x + HALF] = q
    return out


def union(first, second):
    """first where it is opaque, else second: an inner corner from two edge cells"""
    return over(second, first)


def lifted(sheet, k):
    if k == 1.0:
        return sheet
    out = np.array(sheet, np.float64)
    out[..., :3] = np.clip(np.rint(out[..., :3] * k), 0, 255)
    return out.astype(np.uint8)


def _seed(x, y, k):
    return ((x * 73856093) ^ (y * 19349663) ^ (k * 83492791)) % 97


def texture(fill, cells):
    """the flat pack fill given 2 x 1 / 2 x 2 clumps of the nearest darker and lighter shade of its own hue found in the
    patch's edge cells (else one step down / up its ramp), at seeded places of a 32 px wrap, so the ground still tiles"""
    import craft_check as cc
    import craft_fix as F
    f = fill[0, 0, :3].astype(np.int64)
    pal = np.concatenate([c[c[..., 3] == 255][:, :3] for c in cells])
    pal = np.unique(pal, axis=0).astype(np.int64)
    fl = float(F.luma(f))
    dark = light = None
    if len(pal):
        pl = F.luma(pal)
        h, sat, _v = cc.hsv(pal.astype(np.uint8))
        fh, fs, _fv = cc.hsv(f[None].astype(np.uint8))
        grey = sat < 0.12
        same = (grey & bool(fs[0] < 0.12)) | (~grey & bool(fs[0] >= 0.12) & (np.abs(cc.hue_delta(h, fh[0])) < 25))
        dl = pl - fl
        for want in ('dark', 'light'):
            ok = same & (((dl <= -5) & (dl >= -40)) if want == 'dark' else ((dl >= 5) & (dl <= 40)))
            if ok.any():
                j = int(np.argmin(np.where(ok, np.abs(dl), 1e9)))
                if want == 'dark':
                    dark = pal[j]
                else:
                    light = pal[j]
    if dark is None:
        dark = F.tone_colour(np.clip(f[None] * 0.88, 0, 255))[0].astype(np.int64)
    if light is None:
        light = np.clip(np.rint(f * 1.08), 0, 255).astype(np.int64)
    out = np.array(fill, copy=True)
    H, W = out.shape[:2]
    for y in range(H):
        for x in range(W):
            v = _seed(x % CELL, y % CELL, 1)
            if v < 5:
                c, cl = dark, (((0, 0), (0, 1), (1, 0), (1, 1)) if v < 2 else ((0, 0), (0, 1)))
            elif v < 8:
                c, cl = light, ((0, 0), (0, 1))
            else:
                continue
            for dy, dx in cl:
                yy, xx = (y + dy) % H, (x + dx) % W
                if (out[yy, xx, :3] == f).all():
                    out[yy, xx, :3] = c
    return out


def ground_parts(sheet, patch, hole):
    """{piece: 32 x 32 picture} of a 3 x 3 patch (and its 2 x 2 hole): 'fill' and the 12 border pieces"""
    c0, r0 = patch
    s = prepare(sheet)
    et, eb = cell(s, c0 + 1, r0), cell(s, c0 + 1, r0 + 2)
    el, er = cell(s, c0, r0 + 1), cell(s, c0 + 2, r0 + 1)
    ctl, ctr = cell(s, c0, r0), cell(s, c0 + 2, r0)
    cbl, cbr = cell(s, c0, r0 + 2), cell(s, c0 + 2, r0 + 2)
    fill = cell(s, c0 + 1, r0 + 1)
    if hole is not None:
        hc, hr = hole
        hnw, hne, hsw, hse = cell(s, hc, hr), cell(s, hc + 1, hr), cell(s, hc, hr + 1), cell(s, hc + 1, hr + 1)
    else:
        hnw, hne, hsw, hse = union(eb, er), union(eb, el), union(et, er), union(et, el)
    return {
        'fill': texture(quad(fill, fill, fill, fill), [et, eb, el, er, ctl, ctr, cbl, cbr]),
        'n': quad(eb, eb), 's': quad(None, None, et, et), 'w': quad(er, None, er), 'e': quad(None, el, None, el),
        'cnw': quad(cbr), 'cne': quad(None, cbl), 'csw': quad(None, None, ctr), 'cse': quad(None, None, None, ctl),
        'dnw': quad(hnw, eb, er), 'dne': quad(eb, hne, None, el), 'dse': quad(None, el, et, hse), 'dsw': quad(er, None, hsw, et),
    }


def label(mask):
    """connected parts of a boolean mask (8 neighbours): (labels, count)"""
    H, W = mask.shape
    lab = np.zeros((H, W), np.int32)
    n = 0
    for y, x in zip(*np.nonzero(mask)):
        if lab[y, x]:
            continue
        n += 1
        st = [(y, x)]
        lab[y, x] = n
        while st:
            cy, cx = st.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = cy + dy, cx + dx
                    if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        st.append((yy, xx))
    return lab, n


def cut_object(pic, point=None):
    """the opaque pixels of a picture (or of the part of a sheet that holds `point`), trimmed"""
    a = prepare(pic)
    m = a[..., 3] > 0
    if point is not None:
        x, y = point
        if not m[y, x]:                              # the nearest opaque pixel within 8 px
            ys, xs = np.nonzero(m[max(0, y - 8):y + 9, max(0, x - 8):x + 9])
            if not len(ys):
                raise PackError('point %s is not near an opaque pixel' % (point,))
            k = int(np.argmin((ys + max(0, y - 8) - y) ** 2 + (xs + max(0, x - 8) - x) ** 2))
            y, x = int(ys[k]) + max(0, y - 8), int(xs[k]) + max(0, x - 8)
        lab, _n = label(m)
        m = lab == lab[y, x]
        a = np.where(m[..., None], a, 0).astype(np.uint8)
    ys, xs = np.nonzero(m)
    if not len(ys):
        raise PackError('an empty picture')
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def canvas_of(obj):
    """the smallest w x h tiles that hold the art, centred, standing 1 px over the bottom"""
    h, w = obj.shape[:2]
    W, H = max(1, -(-w // CELL)), max(1, -(-(h + 1) // CELL))
    out = np.zeros((H * CELL, W * CELL, 4), np.uint8)
    x0 = (W * CELL - w) // 2
    y0 = H * CELL - 1 - h
    out[y0:y0 + h, x0:x0 + w] = obj
    return out, W, H


# -------------------------------------------------------------------------------------------------------- craft
def form(a, name, wrap=False):
    import craft_fix as F
    if name == 'full':
        return F.clumps(F.despeck(F.outline(F.tone(a)), wrap), wrap)
    if name == 'soft':
        return F.clumps(F.despeck(F.tone(a), wrap), wrap)
    if name == 'light':
        return F.despeck(F.tone(a), wrap)
    return F.despeck(a, wrap)


def band_of(a, kind, bar):
    import craft_check as cc
    res = cc.frame_metrics(a, ground=kind == 'ground')
    if res is None:
        return None, None
    k = bar['kinds'][kind]
    return res, k.get('styles', {}).get(cc.style_of(res), {}).get('check') or k['check']


def pre_craft(a, kind, bar, mirror_ok=True):
    """(picture, mirror, desat): the mirror and saturation steps of the docstring"""
    import gen_loot_icons as L
    res, band = band_of(a, kind, bar)
    if res is None:
        return a, 0, 0
    mirror = int(mirror_ok and res.get('lit_x') is not None and band.get('lit_x', {}).get('hi') is not None
                 and res['lit_x'] > band['lit_x']['hi'])
    if mirror:
        a = np.ascontiguousarray(a[:, ::-1])
    top = band.get('sat_mean', {}).get('hi')
    desat = 0
    if top is not None:
        a, desat = L.desaturate(a, top)
    return a, mirror, desat


def rows_off(a, kind, bar):
    import craft_fix as F
    return len(F.rows_off([a], kind, bar))


def craft_decor(a, kind, bar):
    """-> (picture, mirror, desat, form or '', rows off)"""
    a, mirror, desat = pre_craft(a, kind, bar)
    best = None
    for f in FORMS:
        b = form(a, f)
        off = rows_off(b, kind, bar)
        if best is None or off < best[2]:
            best = (b, f, off)
        if off <= ALLOW:
            return b, mirror, desat, f, off
    return best[0], mirror, desat, '', best[2]


def decor_kind(w, h):
    import craft_fix as F
    return F.kind_of('decor', 'decor', w, h)


# -------------------------------------------------------------------------------------------------------- the packs
def scan(srcs):
    """{src: path} of every PNG under the --src folders"""
    found = {}
    for d in srcs:
        for p in sorted(glob.glob(os.path.join(d, '**', '*.png'), recursive=True)):
            found.setdefault(file_src(p), p)
    return found


def sheet_of(found, src, cache):
    if src not in cache:
        p = found.get(src)
        if p is None:
            raise PackError('no file with src %s in the --src folders' % src)
        cache[src] = load_png(p)
    return cache[src]


def minimap_of(a):
    """the 216 colour cube index of the mean opaque colour"""
    m = a[..., 3] > 0
    if not m.any():
        return 0
    r, g, b = (int(round(v / 51.0)) for v in a[m][:, :3].mean(0))
    return r * 36 + g * 6 + b


def dat_flags(kind, speed=0, light=None, minimap=None):
    out = []
    if kind == 'ground':
        out.append('ground:%d' % speed)
    elif kind == 'border':
        out += ['clip', 'notmoveable']
    elif kind == 'solid':
        out += ['notwalkable', 'notmoveable', 'blockpath']
    else:
        out.append('notmoveable')
    if light:
        out.append('light:%d:%d' % tuple(light))
    if minimap is not None:
        out.append('minimap:%d' % minimap)
    return ' '.join(out)


def otb_of(kind, flags_text):
    toks = {t.split(':')[0] for t in flags_text.split()}
    group = 1 if kind == 'ground' else 0
    f, top = 0, 0
    if kind == 'border':
        f, top = ONTOP, 1
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    if 'blockmissile' in toks:
        f |= MISSILE
    return group, f, top


def collect(srcs, log=None):
    """(rows, outs, {key: picture}) of every chosen piece, in table order"""
    import craft_check as cc
    bar = cc.load_bar()
    found = scan(srcs)
    cache = {}
    rows, outs, drawn = [], [], {}

    def add(row, pic):
        rows.append(row)
        drawn[row['key']] = pic
    for fam, en, pt, speed, lift, src, patch, hole, variants in GROUNDS:
        parts = ground_parts(lifted(sheet_of(found, src, cache), lift), patch, hole)
        tiles = []
        for k, v in enumerate(variants):
            t = parts['fill']
            for dsrc, x, y in v:
                d = prepare(sheet_of(found, dsrc, cache))[y:y + CELL, x:x + CELL]
                if d.shape[:2] != (CELL, CELL) or not (d[..., 3] > 0).any():
                    raise PackError('%s: the detail at %s is empty or off the sheet' % (fam, (dsrc, x, y)))
                t = over(t, d)
            tiles.append((t, '+'.join(sorted({d[0] for d in v}))))
        # the family form: the first form that brings every tile inside the bar
        chosen = None
        for f in FORMS:
            if all(rows_off(form(t, f, True), 'ground', bar) <= ALLOW for t, _d in tiles):
                chosen = f
                break
        if chosen is None:
            outs.append(dict(key=fam, src=src, why='craft: a tile stays outside the bar'))
            continue
        for k, (t, det) in enumerate(tiles):
            pic = form(t, chosen, True)
            piece = 'abcdefgh'[k]
            add(dict(key='%s_%s' % (fam, piece), kind='ground', family=fam, piece=piece, name='%s %s' % (en, piece),
                     name_pt='%s %s' % (pt, piece), w=1, h=1, flags=dat_flags('ground', speed, None, minimap_of(pic)),
                     speed=speed, light_level=0, light_color=0, src=src, detail=det, mirror=0, desat=0, form=chosen,
                     rows_off=rows_off(pic, 'ground', bar)), pic)
        for nm in BORDER_NAMES:
            pic = form(parts[nm], chosen, False)
            add(dict(key='%s_edge_%s' % (fam, nm), kind='border', family=fam, piece='edge_' + nm,
                     name='%s edge %s' % (en, nm), name_pt='borda de %s %s' % (pt, nm), w=1, h=1,
                     flags=dat_flags('border'), speed=0, light_level=0, light_color=0, src=src, detail='', mirror=0, desat=0,
                     form=chosen, rows_off=rows_off(pic, 'border', bar)), pic)
    for key, en, pt, kind, src, point, light in DECOR:
        obj = cut_object(sheet_of(found, src, cache), point)
        canvas, W, H = canvas_of(obj)
        ck = decor_kind(W, H)
        pic, mirror, desat, f, off = craft_decor(canvas, ck, bar)
        if not f:
            outs.append(dict(key=key, src=src, why='craft %d rows off' % off))
            continue
        mm = minimap_of(pic) if kind == 'solid' else None
        add(dict(key=key, kind=kind, family='decor', piece='', name=en, name_pt=pt, w=W, h=H,
                 flags=dat_flags(kind, 0, light, mm), speed=0, light_level=light[0] if light else 0,
                 light_color=light[1] if light else 0, src=src, detail='', mirror=mirror, desat=desat, form=f,
                 rows_off=off), pic)
    for i, r in enumerate(rows):
        r['n'] = i + 1
        r['client_id'] = FIRST + i
        r['server_id'] = FIRST + i + SERVER_OFFSET
        r['otb_group'], r['otb_flags'], r['top_order'] = otb_of(r['kind'], r['flags'])
    if log:
        log('pack tiles: %d grounds and border pieces, %d decoration, %d out' % (
            sum(1 for r in rows if r['kind'] in ('ground', 'border')), sum(1 for r in rows if r['family'] == 'decor'),
            len(outs)))
    return rows, outs, drawn


# -------------------------------------------------------------------------------------------------------- the table
INT_COLS = ('n', 'client_id', 'server_id', 'w', 'h', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level',
            'light_color', 'mirror', 'desat', 'rows_off')


def read_all(path=TABLE):
    with open(path, newline='', encoding='utf-8') as fh:
        text = fh.read()
    head, _sep, tail = text.partition('\n\n')
    rows = list(csv.DictReader(io.StringIO(head)))
    for r in rows:
        for k in INT_COLS:
            r[k] = int(r[k])
    outs = list(csv.DictReader(io.StringIO(tail))) if tail.strip() else []
    return rows, outs


def read_table(path=TABLE):
    return read_all(path)[0]


def table_text(rows, outs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    buf.write('\n')
    w = csv.DictWriter(buf, OUT_COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(outs)
    return buf.getvalue()


def read_sums(path=SUMS):
    out = {}
    with open(path, encoding='utf-8') as f:
        for ln in f:
            if ln.startswith('#') or not ln.strip():
                continue
            h, k = ln.split()
            out[k] = h
    return out


def sums_text(rows, drawn):
    head = ('# pack tiles of pair %d (O910, gen_pack_tiles.py table --write): sha256 of the picture as imported '
            '(gen_pack_tiles.digest)\n' % PAIR)
    return head + ''.join('%s  %s\n' % (digest(drawn[r['key']]), r['key']) for r in rows)


def choice_keys():
    """the keys the script can write, in order, by family (a ground family: its tiles, then its 12 border pieces)"""
    out = []
    for fam, _en, _pt, _sp, _lift, _src, _p, _h, variants in GROUNDS:
        out.append((fam, ['%s_%s' % (fam, 'abcdefgh'[k]) for k in range(len(variants))] +
                    ['%s_edge_%s' % (fam, nm) for nm in BORDER_NAMES]))
    for d in DECOR:
        out.append((d[0], [d[0]]))
    return out


def table_errors(rows, outs=()):
    bad = []
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    if [r['client_id'] for r in rows] != list(range(FIRST, FIRST + len(rows))):
        bad.append('client ids are not %d.. in order' % FIRST)
    out_keys = [o['key'] for o in outs]
    want = []
    for unit, keys in choice_keys():
        if unit not in out_keys:
            want += keys
    if [r['key'] for r in rows] != want:
        bad.append('the rows are not the choice of the script in its order (minus the out rows)')
    names = [r['name'].lower() for r in rows]
    if len(set(names)) != len(names) or len({r['name_pt'] for r in rows}) != len(rows):
        bad.append('a name or a pt-BR name repeats')
    fams = {}
    for r in rows:
        k = r['key']
        if r['server_id'] != r['client_id'] + SERVER_OFFSET:
            bad.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS:
            bad.append('%s: kind %r' % (k, r['kind']))
            continue
        if r['name'] != r['name'].lower() or not r['name_pt'] or '"' in r['name'] + r['name_pt']:
            bad.append('%s: a lower case English name and a pt-BR name' % k)
        toks = r['flags'].split()
        nm = [t.split(':')[0] for t in toks]
        if (r['kind'] == 'ground') != (toks[:1] == ['ground:%d' % r['speed']] and r['speed'] > 0):
            bad.append('%s: a ground and only a ground starts with ground:speed' % k)
        if ('notwalkable' in nm) != (r['kind'] == 'solid') or (r['kind'] == 'solid' and 'blockpath' not in nm):
            bad.append('%s: only solid decor blocks (notwalkable, blockpath)' % k)
        if otb_of(r['kind'], r['flags']) != (r['otb_group'], r['otb_flags'], r['top_order']):
            bad.append('%s: otb group, flags and top order do not follow the kind' % k)
        lt = [t for t in toks if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%d:%d' % (r['light_level'], r['light_color']) if r['light_level'] else ''):
            bad.append('%s: the light columns are the light flag' % k)
        if r['kind'] in ('ground', 'border') and (r['w'], r['h']) != (1, 1):
            bad.append('%s: a ground or border piece is one tile' % k)
        if not (1 <= r['w'] <= 4 and 1 <= r['h'] <= 4):
            bad.append('%s: size %dx%d' % (k, r['w'], r['h']))
        for c in ('src', 'detail'):
            for h in (r[c].split('+') if r[c] else ([] if c == 'detail' else [''])):
                if not (len(h) == 12 and all(ch in '0123456789abcdef' for ch in h)):
                    bad.append('%s: %s %r (12 hex of the sha256 of a file)' % (k, c, r[c]))
        if r['form'] not in FORMS or r['mirror'] not in (0, 1) or r['desat'] not in (0, 1):
            bad.append('%s: form %r' % (k, r['form']))
        if r['family'] != 'decor':
            fams.setdefault(r['family'], []).append(r)
        elif r['rows_off'] > ALLOW:
            bad.append('%s: %d rows off (at most %d)' % (k, r['rows_off'], ALLOW))
    for fam, rs in fams.items():
        if sorted(r['piece'] for r in rs if r['kind'] == 'border') != sorted('edge_' + n for n in BORDER_NAMES):
            bad.append('%s: a ground family has its 12 border pieces' % fam)
        if len({r['form'] for r in rs}) != 1:
            bad.append('%s: one form for the family' % fam)
        if rs[0]['rows_off'] > ALLOW:
            bad.append('%s: the plain tile has %d rows off (at most %d)' % (fam, rs[0]['rows_off'], ALLOW))
    for o in outs:
        if not o['why'].startswith('craft'):
            bad.append('%s: an out row has its reason' % o['key'])
    return bad


# -------------------------------------------------------------------------------------------------------- ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_pack_tiles.py ids from client/tools/sprites/art_import/pack_tiles.csv. Do not edit.',
             '-- The pack tiles of client pair %d (O910): key -> server id (client id + 4000), kind (ground, border, solid,' % PAIR,
             '-- flat), family (a ground family or "decor"), piece, w x h tiles, walk (false: it blocks its tile), lit, the',
             '-- English name and its pt-BR name. The items exist in items.otb / items.xml only from chaosClientPair %d' % PAIR,
             '-- (install step `packtiles`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % rows[0]['server_id'], 'M.last = %d' % rows[-1]['server_id'], '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % r['server_id'], 'kind = "%s"' % r['kind'], 'family = "%s"' % r['family']]
        if r['piece']:
            parts.append('piece = "%s"' % r['piece'])
        parts += ['w = %d' % r['w'], 'h = %d' % r['h']]
        if r['kind'] == 'solid':
            parts.append('walk = false')
        if r['light_level']:
            parts.append('lit = true')
        parts += ['name = %s' % lua_str(r['name']), 'namePt = %s' % lua_str(r['name_pt'])]
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', '-- ground family -> {grounds = {server ids}, borders = {n = id, e = id, ...}} (the planner\'s 12 names)',
              'M.families = {']
    fams = []
    order = []
    for r in rows:
        if r['family'] != 'decor' and r['family'] not in order:
            order.append(r['family'])
    for fam in order:
        g = ', '.join(str(r['server_id']) for r in rows if r['family'] == fam and r['kind'] == 'ground')
        b = ', '.join('%s = %d' % (r['piece'][5:], r['server_id']) for r in rows if r['family'] == fam and r['kind'] == 'border')
        fams.append('\t%s = {grounds = {%s}, borders = {%s}}' % (fam, g, b))
    lines.append(',\n'.join(fams))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


# -------------------------------------------------------------------------------------------------------- check
# the vendor's name and words of the packs' titles, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ('craft' + 'pix', 'top-down' + ' tileset', 'top down' + ' tileset', 'flying' + ' islands', 'glowing' + ' cave',
              'dungeon' + ' asset pack', 'rocks and' + ' stones')


def names_pack(text):
    t = text.lower()
    return any(w in t for w in PACK_WORDS)


def check(srcs=None, table=TABLE, sums=SUMS, ids=IDS_LUA):
    rows, outs = read_all(table)
    bad = table_errors(rows, outs)
    have = read_sums(sums) if os.path.exists(sums) else {}
    if list(have) != [r['key'] for r in rows]:
        bad.append('%s names the keys of the table in its order' % os.path.basename(sums))
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            bad.append('%s is stale (run gen_pack_tiles.py ids)' % os.path.basename(ids))
    for p in (table, sums, ids, os.path.abspath(__file__)):
        text = open(p, encoding='utf-8').read() if p and os.path.exists(p) else ''
        if names_pack(text):
            bad.append('%s names the packs' % os.path.basename(p))
        if '.png' in text.lower() and p != os.path.abspath(__file__):
            bad.append('%s names a picture file' % os.path.basename(p))
    if srcs:
        try:
            want, wouts, drawn = collect(srcs)
        except PackError as e:
            return bad + [str(e)]
        if table_text(want, wouts) != table_text(rows, outs):
            bad.append('the table is not the table of the packs (run gen_pack_tiles.py table --src ... --write)')
        for r in want:
            if have.get(r['key']) != digest(drawn[r['key']]):
                bad.append('%s: the pictures differ from the sums' % r['key'])
    return bad


# -------------------------------------------------------------------------------------------------------- the pair
def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pictures(rows, srcs, sums):
    """{key: picture} rebuilt from the packs, each held to the sums"""
    want, _outs, drawn = collect(srcs)
    if [r['key'] for r in want] != [r['key'] for r in rows]:
        raise PackError('the packs give other rows than the table (run table --src ... --write)')
    for r in rows:
        if digest(drawn[r['key']]) != sums.get(r['key']):
            raise PackError('%s: the pack picture differs from the table / sums' % r['key'])
    return drawn


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id',
                'extra'])
    for r in rows:
        w.writerow([r['key'], 'item', 'decor', r['name'], 'packtiles/%s' % r['key'], 0, 0, r['w'], r['h'], 1, 1, r['flags'],
                    'new', '', 'family=%s' % r['family']])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, expect_md5=None, table=TABLE, sums=SUMS, expect=EXPECT_ITEMS, log=print):
    """every row appended as a new item after item `expect` (import_art_things.py); every other byte stays"""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat
    from PIL import Image
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    if expect_md5:
        have = md5_of(dat)
        if have != expect_md5:
            raise SystemExit('refused: the input dat has md5 %s, want %s' % (have, expect_md5))
    rows, outs = read_all(table)
    bad = table_errors(rows, outs) if table == TABLE else []
    if bad:
        raise SystemExit('refused: the table breaks its rules:\n' + '\n'.join(bad))
    ours = idt.parse_dat(Dat(dat).data, idt.OUR_KINDS)
    if ours['item'][-1].id != expect:
        raise SystemExit('refused: the input has %d items, want %d (pair 109)' % (ours['item'][-1].id, expect))
    drawn = pictures(rows, srcs, read_sums(sums))
    work = tempfile.mkdtemp(prefix='pack_tiles_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'packtiles'))
        for r in rows:
            Image.fromarray(drawn[r['key']], 'RGBA').save(os.path.join(work, 'packtiles', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        with open(things, 'w', newline='') as f:
            f.write(things_text(rows))
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(FIRST), '--expect-items', str(expect), '--server-offset', str(SERVER_OFFSET)]
        old_argv = sys.argv
        sys.argv = argv
        try:
            iat.main()
        finally:
            sys.argv = old_argv
            iat._atlas.clear()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    probs, _pend = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), table, sums, pending_ok=False)
    for p in probs:
        log('FAIL ' + p)
    log('pack tiles: %d items %d..%d appended%s' % (len(rows), FIRST, FIRST + len(rows) - 1,
                                                    '' if not probs else '; live check FAILS'))
    return 1 if probs else 0


def pair_canvas(s, g, w, h):
    from import_donor_things import sprite_index
    img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
    for hh in range(h):
        for ww in range(w):
            sid = g['sprites'][sprite_index(g, 0, 0, 0, 0, 0, ww, hh)]
            if sid:
                y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
    img[img[..., 3] == 0] = 0
    return img


def live(dat, spr, table=TABLE, sums=SUMS, pending_ok=None):
    """(problems, pending): every row's item at its id with its size, one phase, its flags and the picture of the sums; a pair
    that ends before the first row is pending while pending_ok (default: client_pair.PAIR_ASSETS < PAIR)"""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    items = {t.id: t for t in ours['item']}
    rows = read_table(table)
    want = read_sums(sums)
    last = ours['item'][-1].id
    if last < rows[0]['client_id']:
        if pending_ok:
            return [], [r['client_id'] for r in rows]
        return ['the pair ends at item %d: the pack tiles (%d..) are not in it' % (last, rows[0]['client_id'])], []
    bad = []
    for r in rows:
        cid = r['client_id']
        t = items.get(cid)
        if t is None:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, r['w'], r['h'], 1, 1, 1, 1):
            bad.append('%s: item %d is not one %dx%d picture of one phase' % (r['key'], cid, r['w'], r['h']))
            continue
        if b''.join(bytes([b]) + v for b, v in t.flags) != iat.item_flags(dict(flags=r['flags']), None):
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        if digest(pair_canvas(s, g, r['w'], r['h'])) != want.get(r['key']):
            bad.append('%s: item %d picture differs from the sums' % (r['key'], cid))
    return bad, []


# -------------------------------------------------------------------------------------------------------- sheet
def sheet(out, srcs):
    """every piece at 1x and beside it at 3x with its name, on a dark backdrop (never committed)"""
    from PIL import Image, ImageDraw
    rows, _outs, drawn = collect(srcs)
    cols, sc = 6, 3
    mw = max(r['w'] for r in rows) * CELL
    cw = mw * (1 + sc) + 24
    ch = max(r['h'] for r in rows) * CELL * sc + 20
    nrow = (len(rows) + cols - 1) // cols
    img = Image.new('RGB', (cols * cw + 20, nrow * ch + 30), (22, 20, 24))
    dr = ImageDraw.Draw(img)
    dr.text((10, 6), 'pair %d pack tiles: %d pieces at 1x and 3x' % (PAIR, len(rows)), fill=(230, 220, 200))
    for j, r in enumerate(rows):
        x0, y0 = 10 + (j % cols) * cw, 24 + (j // cols) * ch
        pic = Image.fromarray(drawn[r['key']], 'RGBA')
        big = pic.resize((pic.width * sc, pic.height * sc), Image.NEAREST)
        img.paste(pic, (x0, y0 + big.height - pic.height), pic)
        img.paste(big, (x0 + pic.width + 6, y0), big)
        dr.text((x0, y0 + big.height + 2), r['key'][:34], fill=(255, 250, 230))
    img.save(out)
    print('wrote', out)


# -------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    srcs = []
    while '--src' in a:
        i = a.index('--src')
        j = i + 1
        while j < len(a) and not a[j].startswith('--'):
            srcs.append(a[j])
            j += 1
        del a[i:j]
    md5 = None
    if '--expect-md5' in a:
        i = a.index('--expect-md5')
        md5 = a[i + 1]
        del a[i:i + 2]
    if not a:
        print(__doc__)
        return 1
    cmd = a[0]
    try:
        if cmd == 'check' and len(a) == 1:
            bad = check(srcs or None)
            for b in bad:
                print('FAIL', b)
            rows, outs = read_all()
            print('pack tiles check: %d items, %d out%s, %s' % (len(rows), len(outs), ' (packs read)' if srcs else '',
                                                               'OK' if not bad else '%d problems' % len(bad)))
            return 1 if bad else 0
        if cmd == 'table' and srcs:
            rows, outs, drawn = collect(srcs, log=print)
            bad = table_errors(rows, outs)
            for b in bad:
                print('FAIL', b)
            if bad:
                return 1
            if '--write' in a:
                with open(TABLE, 'w', encoding='utf-8', newline='') as f:
                    f.write(table_text(rows, outs))
                with open(SUMS, 'w', encoding='utf-8', newline='') as f:
                    f.write(sums_text(rows, drawn))
                print('wrote %s and %s (%d items, %d out)' % (os.path.relpath(TABLE, REPO), os.path.relpath(SUMS, REPO),
                                                              len(rows), len(outs)))
            else:
                sys.stdout.write(table_text(rows, outs))
            return 0
        if cmd == 'ids':
            text = ids_text(read_table())
            if '--check' in a:
                cur = open(IDS_LUA, encoding='utf-8').read() if os.path.exists(IDS_LUA) else ''
                print('pack tiles ids: %s' % ('current' if cur == text else 'stale (run gen_pack_tiles.py ids)'))
                return 0 if cur == text else 1
            with open(IDS_LUA, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
            print('wrote', os.path.relpath(IDS_LUA, REPO))
            return 0
        if cmd == 'build' and len(a) == 4 and srcs:
            return build(a[1], a[2], a[3], srcs, md5)
        if cmd == 'live' and len(a) == 3:
            bad, pend = live(a[1], a[2])
            for b in bad:
                print('FAIL', b)
            n = len(read_table())
            if pend and not bad:
                print('live: the pair has none of the %d items: pending (client_pair.PAIR_ASSETS < %d)' % (n, PAIR))
            print('pack tiles live: %d items, %d problems' % (n, len(bad)))
            return 1 if bad else 0
        if cmd == 'sheet' and len(a) == 2 and srcs:
            sheet(a[1], srcs)
            return 0
    except PackError as e:
        print('refused:', e)
        return 1
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
