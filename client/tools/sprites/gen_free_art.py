#!/usr/bin/env python3
"""Freely licensed community art for the map, the bags and the spells of pair 128 (O1357, owner 2027-01-02 "Pode"). Who drew it, the
licences and the credit: docs/CREDITS.md. client/MANIFEST.md "Free community art (O1357)".

    python3 -I gen_free_art.py make --src DIR [--write]   # cut every piece; --write puts the sheets and rows in the Forge's lot of pair PAIR
    python3 -I gen_free_art.py check                      # CI: every piece is in the lot in this order, the committed sheets keep the rules

art_import/free_art_cuts.csv names each cut: key, src (12 hex of the sha256 of the source picture, found in DIR by its digest), x, y, w, h;
the lines of one key are its pictures, pattern after pattern, frame after frame. A source's magenta background is clear, alpha is 0 or 255,
and a family of grounds (or a piece) is brought to at most COLOURS colours, or FEWER (pixel_grid.reduce_colours), nothing else is redrawn.
The pieces named in EDGED have no edges in the source: their 12 are the floor's own tiles inside a shape of realms_rot.py, the rim darkened.

Left out because the pair already holds the same pictures: the swamp moss and red soil floors with their edges, the grey brick and the black
capped wall, the thorn trees, the ferns, the whirlwind, two dark pines and two round trees (the grass edges are there too, without their
floor: kept here so that the family is whole). Left out because it follows a set of the base game too closely: the blood soil rim.
Every piece was measured against every sprite of pair 127.
The rules of a sheet and the lot are gen_two_realms.py's.
"""
import csv
import functools
import hashlib
import importlib.util
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixel_grid  # noqa: E402
import realms_grounds as G  # noqa: E402
import realms_rot  # noqa: E402,F401 (its shapes join G.EDGES)

# a copy of gen_two_realms.py of its own: its rules read the plan, the mark and the scenes from its globals, set below
_spec = importlib.util.spec_from_file_location('gen_two_realms_free', os.path.join(HERE, 'gen_two_realms.py'))
Z = sys.modules[_spec.name] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(Z)
F = Z.F

PAIR = 128
CUTS = os.path.join(HERE, 'art_import', 'free_art_cuts.csv')
COLOURS = 48
FEWER = {'plaster': 16, 'log': 24, 'keep': 24, 'fr_tree_dark_02': 16, 'fr_flame_sword': 24, 'fr_winged_axe': 12}   # a painted piece whose 48 shades read as noise (craft_check.py)
Z.FROM = 'arte livre da comunidade (docs/CREDITS.md), recortada por client/tools/sprites/gen_free_art.py'
Z.OWNER = '2027-01-02 dono: Pode'
SRC = None
# family: (tiles, speed, minimap, shape of edges made by code or None, name, pt-BR name)
GROUNDS = {
    'grass': (15, 130, 24, None, 'withered grass', 'grama murcha'),
    'clay': (10, 120, 120, None, 'cracked canyon clay', 'argila rachada do cânion'),
    'scree': (8, 120, 86, 'ash', 'dark stony soil', 'solo pedregoso escuro'),
    'obsidian': (9, 110, 86, 'ash', 'shattered obsidian', 'obsidiana estilhaçada'),
    'hex': (10, 100, 129, None, 'hexagon paving', 'calçada de hexágonos'),
    'cobble': (9, 100, 121, 'cobble', 'old brown cobble', 'calçamento marrom antigo'),
    'boulder': (4, 120, 129, 'cobble', 'slate boulder floor', 'chão de pedras de ardósia'),
    'dry': (4, 120, 121, 'cobble', 'dry cracked earth', 'terra seca rachada'),
    'root': (1, 130, 24, None, 'tangled root floor', 'chão de raízes'),
}
WALL = {'v': ('facing east', 'de norte a sul'), 'h': ('facing south', 'de leste a oeste'), 'pole': ('pillar', 'pilar'), 'corner': ('corner', 'canto'),
        'window_v': ('window facing east', 'janela, de norte a sul'), 'window_h': ('window facing south', 'janela, de leste a oeste'),
        'arch_v': ('archway facing east', 'arco, de norte a sul'), 'arch_h': ('archway facing south', 'arco, de leste a oeste'),
        'low_v': ('low, facing east', 'baixa, de norte a sul'), 'low_h': ('low, facing south', 'baixa, de leste a oeste'),
        'low_pole': ('low pillar', 'pilar baixo'), 'low_corner': ('low corner', 'canto baixo'),
        'slit_v': ('arrow slit facing east', 'seteira, de norte a sul'), 'slit_h': ('arrow slit facing south', 'seteira, de leste a oeste'),
        'cracked_v': ('cracked, facing east', 'rachada, de norte a sul'), 'cracked_h': ('cracked, facing south', 'rachada, de leste a oeste'),
        'hole_v': ('hole facing east', 'buraco, de norte a sul'), 'hole_h': ('hole facing south', 'buraco, de leste a oeste'),
        'breach_v': ('breach facing east', 'brecha, de norte a sul')}
WALL.update({'ruin_%d' % n: ('ruined end %d' % n, 'ponta em ruínas %d' % n) for n in range(1, 8)})
BASE = ('v', 'h', 'pole', 'corner')
WALLS = {
    'rubble': (BASE + ('window_v', 'window_h', 'arch_v', 'arch_h') + tuple('ruin_%d' % n for n in range(1, 8)), 'rough cobble wall', 'parede de pedra bruta'),
    'keep': (BASE + ('low_v', 'low_h', 'low_pole', 'low_corner', 'window_v', 'window_h'), 'round block wall', 'parede de blocos arredondados'),
    'slab': (BASE + ('slit_v', 'slit_h'), 'pale slab wall', 'parede de lajes claras'),
    'ice': (BASE, 'ice crystal wall', 'parede de cristal de gelo'),
    'plaster': (BASE + ('cracked_v', 'cracked_h', 'window_v', 'window_h', 'hole_v', 'hole_h', 'breach_v'), 'grey plaster wall', 'parede de reboco cinza'),
    'log': (BASE, 'log wall', 'parede de troncos'),
}
RED, BLUE = (4, 180), (4, 23)
# set: (pictures, kind, w, h, light, name, pt-BR name); more than one picture: numbered pieces
PIECES = {
    'vinecliff': (10, 'tall', 2, 2, None, 'overgrown sand cliff', 'penhasco de areia com vinhas'),
    'redcliff': (5, 'tall', 2, 2, None, 'red cobble cliff', 'penhasco de pedra vermelha'),
    'tree_dark': (4, 'tall', 2, 2, None, 'dark forest tree', 'árvore da mata escura'),
    'tree_leaf': (4, 'tall', 2, 2, None, 'round leaf tree', 'árvore de copa redonda'),
    'weeds': (7, 'decor', 1, 1, None, 'dark water weeds', 'plantas de água escura'),
    'shrooms': (5, 'decor', 1, 1, None, 'forest floor growth', 'cogumelos e flores da mata'),
    'stone': (11, 'solid', 1, 1, None, 'mossy stone', 'pedra com musgo'),
    'rock': (5, 'solid', 1, 1, None, 'dark stone', 'pedra escura'),
    'runestone': (2, 'solid', 1, 1, (2, 23), 'blue rune stone', 'pedra rúnica azul'),
    'boneangel': (2, 'tall', 2, 2, None, 'winged skeleton statue', 'estátua de esqueleto alado'),
    'knight': (2, 'tall', 3, 3, None, 'fallen knight statue', 'estátua de cavaleiro'),
    'pillar_red_stub': (1, 'solid', 2, 2, None, 'broken red crystal pillar', 'pilar de cristal vermelho partido'),
    'pillar_red_cut': (1, 'tall', 2, 2, (2, 180), 'chipped red crystal pillar', 'pilar de cristal vermelho lascado'),
    'pillar_red': (3, 'tall', 2, 3, RED, 'red crystal pillar', 'pilar de cristal vermelho'),
    'pillar_blue_stub': (1, 'solid', 2, 3, None, 'broken blue crystal pillar', 'pilar de cristal azul partido'),
    'pillar_blue': (4, 'tall', 2, 3, BLUE, 'blue crystal pillar', 'pilar de cristal azul'),
    'cradle_red': (1, 'solid', 2, 3, RED, 'red crystal cradle', 'berço de cristal vermelho'),
    'cradle_blue': (1, 'solid', 2, 3, BLUE, 'blue crystal cradle', 'berço de cristal azul'),
    'gem_red': (1, 'solid', 3, 3, (5, 180), 'great red gem', 'grande gema vermelha'),
    'gem_blue': (1, 'solid', 3, 3, (5, 23), 'great blue gem', 'grande gema azul'),
    'barrel': (7, 'solid', 1, 1, None, 'alchemy barrel', 'barril de alquimia'),
    'rockpile': (2, 'solid', 2, 2, None, 'heap of round rocks', 'monte de pedras redondas'),
    'bigrock': (2, 'solid', 2, 2, None, 'great boulder', 'rochedo'),
    'deadtrunk': (1, 'solid', 2, 2, None, 'dead trunk', 'tronco morto'),
    'cask': (4, 'solid', 1, 1, None, 'steel cask', 'tonel de aço'),
}
# key: (frames, ms, weight, name, pt-BR name)
GEAR = {
    'spined_sword': (1, 100, 4200, 'spined sword', 'espada de espinhos'), 'wave_blade': (1, 100, 2400, 'wave blade', 'lâmina ondulada'),
    'thorn_sword': (1, 100, 3800, 'thorn sword', 'espada de espinheiro'), 'pulse_sword': (8, 120, 4500, 'blood pulse sword', 'espada do pulso de sangue'),
    'spark_sword': (8, 100, 4500, 'blue spark sword', 'espada da faísca azul'), 'flame_sword': (1, 100, 4000, 'flame tongue sword', 'espada língua de fogo'),
    'winged_axe': (1, 100, 6200, 'winged axe', 'machado alado'), 'twin_axe': (1, 100, 7000, 'dark twin axe', 'machado duplo sombrio'),
    'hooked_axe': (1, 100, 5600, 'hooked black axe', 'machado negro de gancho'), 'violet_mace': (1, 100, 5200, 'violet mace', 'maça violeta'),
    'flame_wand': (2, 200, 1900, 'blue flame wand', 'varinha da chama azul'), 'bone_bow': (1, 100, 3100, 'wrapped bone bow', 'arco de osso enfaixado'),
    'fire_shield': (3, 150, 6000, 'living fire shield', 'escudo de fogo vivo'), 'ram_helm': (1, 100, 4600, 'ram horn helm', 'elmo de chifres de carneiro'),
    'bone_cuirass': (1, 100, 11000, 'bone cuirass', 'couraça de ossos'), 'black_robe': (1, 100, 2600, 'black night robe', 'manto da noite negra'),
    'bat_potion': (1, 100, 180, 'bat wing potion', 'poção de asa de morcego'), 'serpent_red': (1, 100, 210, 'red serpent flask', 'frasco da serpente vermelha'),
    'serpent_violet': (1, 100, 210, 'violet serpent flask', 'frasco da serpente violeta'), 'tablet_earth': (1, 100, 300, 'earth tablet', 'tábua da terra'),
    'tablet_fire': (1, 100, 300, 'fire tablet', 'tábua do fogo'), 'tablet_ice': (1, 100, 300, 'ice tablet', 'tábua do gelo'),
    'tablet_energy': (1, 100, 300, 'energy tablet', 'tábua da energia'),
}
# key: (side in tiles, frames, ms, element, name, pt-BR name); the art's ground tile is the target
EFFECTS = {
    'fire_burst': (1, 13, 60, 'fire', 'small fire burst', 'pequena explosão de fogo'),
    'star_burst': (1, 9, 70, 'ice', 'blue star burst', 'estouro de estrela azul'),
    'pyre_blast': (2, 10, 70, 'fire', 'pyre blast', 'explosão da pira'),
}


def plan():
    """[(object without its digest, how to draw it)] in the order of the ids"""
    out, row = [], Z.row
    for fam, (n, speed, mini, shape, name, pt) in GROUNDS.items():
        for k in range(1, n + 1):
            num = ' %d' % k if n > 1 else ''
            out.append((row('fr_%s_%02d' % (fam, k), 'ground', name + num, pt + num, speed=speed, minimap=mini), ('cut', fam)))
        if fam == 'root':
            for k in range(1, 13):
                out.append((row('fr_root_rim_%02d' % k, 'border', 'root floor rim %d' % k, 'beira do chão de raízes %d' % k), ('cut', fam)))
            continue
        for p in G.LIP:
            pat = (1, 1) if fam != 'clay' or len(p) > 1 else (2, 1) if p in 'ns' else (1, 2)
            out.append((row('fr_%s_%s' % (fam, p), 'border', '%s edge, %s' % (name, Z.SIDES[p][0]), 'borda de %s, %s' % (pt, Z.SIDES[p][1]),
                            patterns=(4, 4) if shape else pat), ('edge', fam, shape, p) if shape else ('cut', fam)))
    for wall, (parts, name, pt) in WALLS.items():
        for s in parts:
            kind = 'top' if s.startswith('arch') else 'solid' if s.startswith('low') else 'tall'
            out.append((row('fr_%s_%s' % (wall, s), kind, '%s, %s' % (name, WALL[s][0]), '%s, %s' % (pt, WALL[s][1]), 2, 2), ('cut', wall)))
    for key, (n, kind, w, h, light, name, pt) in PIECES.items():
        for k in range(1, n + 1):
            num = ' %d' % k if n > 1 else ''
            out.append((row('fr_%s' % key + ('_%02d' % k if n > 1 else ''), kind, name + num, pt + num, w, h, light=light), ('cut', None)))
    for key, (n, ms, weight, name, pt) in GEAR.items():
        o = row('fr_' + key, 'pickup', name, pt, frames=n)
        out.append((dict(o, ms=[ms], weight=weight), ('cut', None)))
    for key, (side, n, ms, el, name, pt) in EFFECTS.items():
        out.append(({'key': 'fr_' + key, 'cat': 'effect', 'name': name, 'name_pt': pt, 'w': side, 'h': side, 'frames': [n], 'ms': [ms], 'headings': 1,
                     'dx': 0, 'dy': 0, 'element': el, 'from': Z.FROM, 'owner': Z.OWNER}, ('cut', None)))
    return out


@functools.lru_cache(None)
def cuts():
    """{key: [(src, x, y, w, h)]}"""
    out = {}
    with open(CUTS, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            out.setdefault(r['key'], []).append((r['src'], *(int(r[k]) for k in 'xywh')))
    return out


def backdrop(a):
    """the magenta of a source sheet and its blended rim; no piece has a colour like it (the violet flask and the weeds' blossoms are outside)"""
    r, g, b = (a[..., n].astype(int) for n in range(3))
    return (np.minimum(r, b) >= 200) & (g <= 7) & (abs(r - b) < 20)


@functools.lru_cache(None)
def sources(folder):
    """{12 hex of the sha256: the picture as RGBA, its background clear}"""
    want, out = {c[0] for cs in cuts().values() for c in cs}, {}
    for top, _dirs, names in os.walk(folder):
        for name in names:
            if name.lower().endswith('.png'):
                with open(os.path.join(top, name), 'rb') as f:
                    d = hashlib.sha256(f.read()).hexdigest()[:12]
                if d in want and d not in out:
                    a = np.array(Image.open(os.path.join(top, name)).convert('RGBA'))
                    a[backdrop(a)] = 0
                    a[a[..., 3] < 128] = 0
                    a[a[..., 3] > 0, 3] = 255
                    out[d] = a
    if want - set(out):
        raise SystemExit('the source pictures %s are not under %s' % (', '.join(sorted(want - set(out))), folder))
    return out


def raw(key):
    """the pictures of a piece as the source has them"""
    return [sources(SRC)[src][y:y + h, x:x + w] for src, x, y, w, h in cuts()[key]]


@functools.lru_cache(None)
def palette(group):
    """(rgb, Lab) of a family or of one piece"""
    keys = [o['key'] for o, how in PLAN if how == ('cut', group)] if group in GROUNDS or group in WALLS else [group]
    px = np.vstack([a[a[..., 3] > 0][:, :3] for k in keys for a in raw(k)])
    most = FEWER.get(group, COLOURS)
    if len(np.unique(px, axis=0)) <= most:
        return None
    step = max(1, len(px) // 40000)
    return pixel_grid.reduce_colours(px[::step], most, merge=1.0)


def reduced(a, group):
    p = palette(group)
    if p is None:
        return a
    out, m = a.copy(), a[..., 3] > 0
    lab = pixel_grid.to_lab(a[m][:, :3])
    out[m, :3] = p[0][((lab[:, None] - p[1][None]) ** 2).sum(-1).argmin(1)]
    return out


def edge(fam, shape, piece):
    """RGBA 128 x 128: the floor's tiles inside the piece's shape, the rim darkened to the south and east"""
    n = GROUNDS[fam][0]
    tiles = [reduced(raw('fr_%s_%02d' % (fam, k))[0], fam) for k in range(1, min(n, 4) + 1)]
    pic = np.vstack([np.hstack([tiles[(x + 2 * y + y // 2) % len(tiles)] for x in range(4)]) for y in range(4)])
    m = G.edge_mask(shape, piece)
    inside = lambda dx, dy: G.inside_tiles(m, dx, dy)
    rim = m & ~(inside(0, 1) & inside(1, 0) & inside(0, -1) & inside(-1, 0))
    low = m & ~rim & ~(inside(0, 2) & inside(2, 0))
    rgb = pic[..., :3].astype(float)
    rgb[rim] *= .38
    rgb[low] *= .68
    out = np.dstack([rgb.astype(np.uint8), np.where(m, 255, 0).astype(np.uint8)])
    out[~m] = 0
    return reduced(out, fam)


def fitted(a, o):
    """the picture on the object's canvas, its bottom right corner kept"""
    out = np.zeros((o['h'] * 32, o['w'] * 32, 4), np.uint8)
    out[out.shape[0] - a.shape[0]:, out.shape[1] - a.shape[1]:] = a
    return out


def sheet(job):
    """(key, the sheet: one row a pattern, one column a phase)"""
    o, how = job
    if how[0] == 'edge':
        a = edge(*how[1:])
        a = np.vstack([a[y * 32:y * 32 + 32, x * 32:x * 32 + 32] for y in range(4) for x in range(4)])
    else:
        pics, n = [fitted(reduced(p, how[1] or o['key']), o) for p in raw(o['key'])], o['frames'][0]
        a = np.vstack([np.hstack(pics[k:k + n]) for k in range(0, len(pics), n)])
    assert (a.shape[1], a.shape[0]) == F.sheet_size(o), (o['key'], a.shape)
    return o['key'], a


def lot_of(data):
    """the lot of pair PAIR, opened when the list has none; pair 127 took two effects outside the Forge's lots (gen_ground_fix_fx.py)"""
    lot = next((q for q in data['lots'] if q['pair'] == PAIR), None)
    if lot is None:
        firsts = ('first_item', 'first_outfit', 'first_effect', 'first_missile')
        lot = {'pair': PAIR, **{k: n + 1 for k, n in zip(firsts, F.ends(data['lots'][-1]))}, 'objects': []}
        lot['first_effect'] = FIRST_EFFECT
        data['lots'].append(lot)
    return lot


def art_errors(o, a):
    if o['cat'] == 'effect':
        o = dict(o, kind='effect', patterns=[1, 1])
        bad = Z_ERRORS(o, a)
        return [e for e in bad if 'the loop jumps' not in e]  # a burst plays once
    return Z_ERRORS(o, a)


FIRST_EFFECT = 10445
PLAN = plan()
Z_ERRORS = Z.art_errors
Z.plan, Z.sheet, Z.lot_of, Z.art_errors = (lambda: PLAN), sheet, lot_of, art_errors


def main(argv):
    global SRC
    if argv[1:2] == ['make'] and '--src' in argv:
        SRC = argv[argv.index('--src') + 1]
        return Z.make('--write' in argv)
    if argv[1:2] == ['check']:
        bad = Z.check()
        have = {o['key'] for o, how in PLAN if how[0] == 'cut'}
        bad += ['%s: a cut of no piece, or a piece without a cut' % k for k in sorted(have ^ set(cuts()))]
        print('\n'.join(bad) or 'free art: %d pieces, OK' % len(PLAN))
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
