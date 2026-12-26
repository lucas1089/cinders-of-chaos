#!/usr/bin/env python3
"""Two rotten places of our own for the map, the land of rot and the blighted crypt (O1170, owner 2026-12-26 "Tente reproduzir esses
mapas"). Every pixel is drawn by realms_rot.py; no art file is read. client/MANIFEST.md "Land of rot and blighted crypt (O1170)".

    python3 -I gen_rot_realms.py make [--write]      # draw every piece; --write puts the sheets and the rows in the Forge's lot for pair PAIR
    python3 -I gen_rot_realms.py check               # CI: every piece is in the lot in this order, the committed sheets keep the rules
    python3 -I gen_rot_realms.py scene rot|crypt OUT.mp4|OUT.png [--fresh]    # a sample map with the game's light (ffmpeg; never committed)

The rules of a sheet, the lot and the pieces' rows are gen_two_realms.py's; this file only has its own pieces, borders and scenes.

land of rot      rl_meat, rl_ash (grey rock), rl_blood (a sea, not walkable); borders of meat and ash; walls rl_rock (boulders), rl_gorerock
                 (boulders and raw meat), rl_root (a low hedge of roots)
blighted crypt   tc_flags (slabs), tc_cobble, tc_moss, tc_acid (not walkable); borders of cobble, moss and acid; the floor's edge over acid
                 (tc_edge_*); runnels of acid (tc_rill_*); walls tc_wall
"""
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realms_grounds as G  # noqa: E402
import realms_rot as R  # noqa: E402

# a copy of gen_two_realms.py of its own: its rules read the plan, the mark and the scenes from its globals, set below
_spec = importlib.util.spec_from_file_location('gen_two_realms_rot', os.path.join(HERE, 'gen_two_realms.py'))
Z = sys.modules[_spec.name] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(Z)
F = Z.F

PAIR = 125
Z.FROM = 'desenhado por código: client/tools/sprites/gen_rot_realms.py'
Z.OWNER = '2026-12-26 dono: Tente reproduzir esses mapas'
# key: (picture, moves, kind, speed, minimap, light, name, pt-BR name)
GROUNDS = {
    'rl_meat': ('meat', False, 'ground', 130, 108, None, 'dead meat', 'carne morta'),
    'rl_ash': ('ash', False, 'ground', 110, 86, None, 'bare grey rock', 'rocha cinza nua'),
    'rl_blood': ('blood', True, 'void', 100, 180, (1, 180), 'sea of blood', 'mar de sangue'),
    'tc_flags': ('flags', False, 'ground', 100, 86, None, 'blighted crypt slabs', 'lajes da cripta infestada'),
    'tc_cobble': ('cobble', False, 'ground', 110, 43, None, 'blighted crypt paving', 'calçamento da cripta infestada'),
    'tc_moss': ('moss', False, 'ground', 130, 24, None, 'dark leaf mat', 'tapete de folhas escuras'),
    'tc_acid': ('acid', True, 'void', 100, 30, (3, 30), 'seething acid', 'ácido fervente'),
}
EDGED = {'rl_meat': ('meat', 'dead meat', 'carne morta'), 'rl_ash': ('ash', 'grey rock', 'rocha cinza'), 'tc_cobble': ('cobble', 'crypt paving', 'calçamento da cripta'),
         'tc_moss': ('moss', 'leaf mat', 'tapete de folhas'), 'tc_acid': ('acid', 'acid', 'ácido')}
RILL = {'h': ('', ''), 'v': (' to the south', ' para o sul'), 'nw': (', bend north-west', ', curva noroeste'), 'ne': (', bend north-east', ', curva nordeste'),
        'sw': (', bend south-west', ', curva sudoeste'), 'se': (', bend south-east', ', curva sudeste')}
WALLS = {'rl_rock': ('rock', 'boulder cliff', 'penhasco de pedregulhos'), 'rl_gorerock': ('gorerock', 'cliff of rock and meat', 'penhasco de pedra e carne'),
         'rl_root': ('root', 'hedge of roots', 'cerca de raízes'), 'tc_wall': ('crypt', 'blighted crypt wall', 'parede da cripta infestada')}


def plan():
    """[(object without its digest, how to draw it)] in the order of the ids"""
    out, row = [], Z.row
    for key, (pic, moves, kind, speed, mini, light, name, pt) in GROUNDS.items():
        n = G.PHASES if moves else 1
        out.append((row(key, kind, name, pt, frames=n, patterns=(4, 4), light=light, speed=speed, minimap=mini), ('ground', pic)))
        if key in EDGED:
            fam, en, br = EDGED[key]
            for p in G.LIP:
                out.append((row('%s_%s' % (key, p), 'border', '%s edge, %s' % (en, Z.SIDES[p][0]), 'borda de %s, %s' % (br, Z.SIDES[p][1]), frames=n, patterns=(4, 4)),
                            ('border', pic, fam, p)))
    for p, (en, br) in Z.FACES.items():
        out.append((row('tc_edge_%s' % p, 'border', 'crypt floor edge, %s' % en, 'beira do chão da cripta, %s' % br, patterns=(4, 4)), ('face', p)))
    for k, (en, br) in RILL.items():
        out.append((row('tc_rill_%s' % k, 'decor', 'runnel of acid' + en, 'fio de ácido' + br, frames=G.PHASES, light=(1, 30)), ('rill', k)))
    for key, (fam, name, pt) in WALLS.items():
        for s, (pat, en, br) in Z.SHAPES.items():
            out.append((row('%s_%s' % (key, s), 'solid' if fam == 'root' else 'tall', name + en, pt + br, 2, 2, 1, pat), ('wall', fam, s)))
    for key, (_f, w, h, moves, kind, light, name, pt) in R.DECOR.items():
        out.append((row(key, kind, name, pt, w, h, G.PHASES if moves else 1, light=light), ('decor', key)))
    return out


def pictures(how, t, patterns):
    """the pictures of one phase: [RGBA] in the order of the patterns"""
    if how[0] == 'wall':
        return [R.WALLS[how[1]](how[2], t, x, y) for y in range(patterns[1]) for x in range(patterns[0])]
    if how[0] == 'decor':
        fn, w, h = R.DECOR[how[1]][:3]
        return [fn(t)[-32 * h:, -32 * w:]]  # the canvas may have an empty margin up and left
    if how[0] == 'rill':
        return [R.rill(how[1], t)]
    if how[0] == 'ground':
        a = R.GROUNDS[how[1]](t)
        a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
    elif how[0] == 'border':
        a = R.border(how[2], how[3], R.GROUNDS[how[1]](t), t)
    else:
        a = R.pool_face(how[1])
    return [a[y * 32:y * 32 + 32, x * 32:x * 32 + 32] for y in range(4) for x in range(4)]


Z.plan, Z.pictures = plan, pictures


def lot_of(data):
    """the lot of pair PAIR, opened when the list has none"""
    lot = next((q for q in data['lots'] if q['pair'] == PAIR), None)
    if lot is None:
        firsts = ('first_item', 'first_outfit', 'first_effect', 'first_missile')
        lot = {'pair': PAIR, **{k: n + 1 for k, n in zip(firsts, F.ends(data['lots'][-1]))}, 'objects': []}
        data['lots'].append(lot)
    return lot


Z.lot_of = lot_of


# ----------------------------------------------------------------------------------------------------------------- two sample maps
SCENES = {
    'rot': ("""
aaaaaaaaaaaaaaaaaaaaaaaaaaa
aaaaaaaaaaaaaaaaaaaaaaaaaaa
aaaaaaaaaaaaaaaaaaaabbbbbbb
aaaaaaaaaaaaaaaaaaaabbbbbbb
mmmmmmmmmmmmmmmmmmmbbbbbbbb
mmmmmmmmmmmmmmmmmmmbbbbbbbb
mmmmmmmmmmmmmmmmmmaaabbbbbb
mmmmmmmmmmmmmmmmmaaaaabbbbb
mmmmmmmmmmmmmmmmmaaaaabbbbb
mmmmmmmmmmmmmmmmmmaabbbbbbb
mmmmmmmmmmmmmmmmmmmmbbbbbbb
mmmmmmmmmmmmmmmmmmmbbbbbbbb
mmmmmmmmmmmmmmmmmmbbbbbbbbb
mmmmmmmmmmmmmmmmmmbbbbbbbbb
aammmmmmmmmmmmmmmmmbbbbbbbb
aaaammmmmmmmmmmmmmmmbbbbbbb
aaaaammmmmmmmmmmmmmmbbbbbbb
aaaaammmmmmmmmmmmmmbbbbbbbb
aaaammmmmmmmmmmmmmmbbbbbbbb
aaaaaammmmmmmmmmmmbbbbbbbbb
""", {'m': 'rl_meat', 'a': 'rl_ash', 'b': 'rl_blood'},
            [('rl_rock_h', x, 3) for x in (0, 1, 2, 9, 10, 11, 12, 13, 14, 15)] + [('rl_rock_corner', 16, 3), ('rl_rock_v', 16, 2), ('rl_rock_v', 16, 1), ('rl_rock_v', 16, 0), ('rl_rock_pole', 3, 3)]
            + [('rl_cave', 8, 4), ('rl_fall', 14, 4)] + [('rl_gorerock_h', x, 19) for x in range(7, 13)] + [('rl_gorerock_corner', 13, 19), ('rl_gorerock_v', 13, 18), ('rl_gorerock_v', 13, 17), ('rl_gorerock_pole', 13, 16)]
            + [('rl_root_h', x, 11) for x in range(1, 6)] + [('rl_root_corner', 6, 11), ('rl_root_v', 6, 12), ('rl_root_v', 6, 13), ('rl_root_pole', 6, 14), ('rl_root_pole', 0, 11)]
            + [('rl_root_h', x, 15) for x in (16, 17, 18)] + [('rl_root_pole', 15, 15)]
            + [('rl_ribs', 12, 7), ('rl_ribs', 3, 14), ('rl_ribs', 17, 12), ('rl_husk', 16, 7), ('rl_husk', 10, 15), ('rl_boils', 19, 7), ('rl_boils', 14, 11), ('rl_maw_wide', 11, 11),
               ('rl_maw_small', 2, 9), ('rl_maw_small', 17, 14), ('rl_gullet', 5, 9), ('rl_eye', 9, 8), ('rl_eye', 16, 18), ('rl_tree', 18, 6), ('rl_tree_bent', 3, 18),
               ('rl_sore_rock', 11, 14), ('rl_sore_rock', 1, 7), ('rl_boulder', 17, 17), ('rl_boulder', 20, 8), ('rl_knot', 8, 12), ('rl_knot', 13, 13), ('rl_tusks', 14, 9), ('rl_tusks', 6, 17),
               ('rl_boils_small', 9, 10), ('rl_boils_small', 2, 12)]
            + [('rl_drops_%s' % 'abc'[i % 3], x, y) for i, (x, y) in enumerate(((9, 7), (12, 9), (14, 12), (4, 12), (7, 15), (16, 13), (11, 17), (3, 16), (15, 17), (13, 10), (8, 9), (3, 6), (17, 10), (10, 12)))]),
    'crypt': ("""
fffffffffffffffffffffffffff
fffffffffffffffffffffffffff
fffffffffffffffffffffffffff
ffffccaaaaaaaaacfffffffffff
ffffccaaaaaaaaacffffffffmmf
ffmmccaaaaaaaaacfffffffmmmf
ffmmccaaaaaaaaaccffffffmmff
fmmfccaaaaaaaaaaccccccccccc
fffcccaaaaaaaaaaacccccccccc
fffcccaaaaaaaaaaacccccccccc
fffccccaaaaaaaaaaccccaaaaaa
ffffcccaaaaaaaaaaccccaaaaaa
ffffcccaaaaaaaaaaccccaaaaaa
fmmmfccccaaaaaaaaccccaaaaaa
mmmmffccccaaaaaacccccaaaaaa
fmmmfffcccccccccccccccccccc
ffmfffffcccccccccccccmmcccc
fffffffffffcccccccccmmmmccc
""", {'f': 'tc_flags', 'c': 'tc_cobble', 'm': 'tc_moss', 'a': 'tc_acid'},
              [('tc_wall_h', x, 2) for x in range(0, 17) if x != 3] + [('tc_wall_pole', x, 2) for x in (3, 17)] + [('tc_wall_v', 17, 3), ('tc_wall_pole', 17, 4)]
              + [('tc_wall_h', x, 9) for x in range(21, 27)] + [('tc_wall_pole', 20, 9)]
              + [('tc_outfall', 8, 3), ('tc_outfall', 12, 3), ('tc_fall', 22, 10), ('tc_fall', 24, 10), ('tc_fall', 26, 10), ('tc_matron', 12, 12)]
              + [('tc_stud', 18, y) for y in (6, 8, 10, 12, 14)] + [('tc_column', 3, 8), ('tc_column_low', 4, 12), ('tc_column', 22, 6), ('tc_column_low', 25, 7), ('tc_column', 8, 17), ('tc_stump', 14, 17), ('tc_stump', 2, 11)]
              + [('tc_bloom', 3, 4), ('tc_bloom', 23, 4), ('tc_bloom', 3, 15), ('tc_bloom', 22, 17), ('tc_bloom_small', 25, 5), ('tc_bloom_small', 1, 7), ('tc_blooms', 4, 6), ('tc_blooms', 20, 7), ('tc_blooms', 1, 14),
                 ('tc_bud', 26, 4), ('tc_bud', 4, 16), ('tc_bud', 15, 16), ('tc_snapper', 23, 16), ('tc_snapper', 6, 15), ('tc_rubble', 25, 3), ('tc_rubble', 17, 16), ('tc_rubble', 5, 9), ('tc_rubble', 1, 10)]
              + [('tc_rill_h', 18, 5), ('tc_rill_h', 19, 5), ('tc_rill_nw', 20, 5), ('tc_rill_se', 20, 4), ('tc_rill_h', 21, 4), ('tc_rill_h', 22, 4)]),
}
OVER = {'rl_meat': 2, 'rl_ash': 1, 'tc_moss': 4, 'tc_cobble': 2}


def scene(name, t, art):
    """RGB of a sample map at the phase t, drawn as the client draws it, with the light of its pieces"""
    text, ground, things = SCENES[name]
    grid = Z._rows(text)
    H, W = len(grid), len(grid[0])
    objs = {o['key']: o for o, _h in plan()}
    img = np.zeros((H * 32, W * 32, 3), np.uint8)
    lamps = []

    def put(key, x, y):
        o = objs[key]
        px, py = o['patterns']
        r, f, w, h = (y % py) * px + x % px, t % o['frames'][0], o['w'] * 32, o['h'] * 32
        a = art[key][r * h:r * h + h, f * w:f * w + w]
        x0, y0 = (x + 1) * 32 - w, (y + 1) * 32 - h
        cx, cy = max(0, -x0), max(0, -y0)
        a = a[cy:, cx:]
        m = a[..., 3] > 0
        img[y0 + cy:y0 + h, x0 + cx:x0 + w][m] = a[..., :3][m]
        if o['light']:
            lamps.append((x * 32 + 16, y * 32 + 16, *o['light']))
    at = [[ground[c] for c in r] for r in grid]
    for y in range(H):
        for x in range(W):
            put(at[y][x], x, y)
    for fam in sorted((k for k in OVER if k in ground.values()), key=OVER.get):
        m = [[k == fam for k in r] for r in at]
        for y in range(H):
            for x in range(W):
                if at[y][x] != fam and at[y][x] != 'tc_acid' and OVER.get(at[y][x], 0) < OVER[fam]:
                    for p in Z.lips(m, x, y):
                        put('%s_%s' % (fam, p), x, y)
    if 'tc_acid' in ground.values():
        m = [[k != 'tc_acid' for k in r] for r in at]
        for y in range(1, H):
            for x in range(1, W):
                if not m[y][x]:
                    for p in Z.lips(m, x, y):
                        put('tc_edge_' + (p + '_end' if p in 'nw' and not m[y - 1][x - 1] else p), x, y)
    flat = lambda q: objs[q[0]]['kind'] == 'decor' and objs[q[0]]['w'] == 1
    for key, x, y in sorted(things, key=lambda q: (not flat(q), q[1] + q[2], q[2], '_fall' in q[0] or '_out' in q[0])):
        put(key, x, y)
    v, u = np.mgrid[0:H * 32:4, 0:W * 32:4] + 2
    glow = np.full((*u.shape, 3), .58 if name == 'crypt' else .84)
    for x, y, power, c in lamps:
        near = np.clip(1.15 - np.hypot(u - x, v - y) / (power * 32), 0, 1)[..., None]
        glow = np.maximum(glow, near * (np.array([c // 36, c // 6 % 6, c % 6]) / 5 * .50 + .62))
    glow = np.asarray(Image.fromarray((np.clip(glow, 0, 1.2) / 1.2 * 255).astype(np.uint8)).resize((W * 32, H * 32), Image.BILINEAR)) / 255 * 1.2
    return np.clip(img * glow, 0, 255).astype(np.uint8)


def cmd_scene(name, out, scale=2, loops=5, fresh=False):
    used = set(SCENES[name][1].values()) | {k for k, _x, _y in SCENES[name][2]}
    want = [(o, h) for o, h in plan() if o['key'] in used or any(o['key'].startswith(k + '_') for k in used) or o['key'].startswith('tc_edge_')]
    if fresh:
        with Z.mp.get_context('fork').Pool(4) as pool:
            art = dict(pool.map(Z.sheet, want, 1))
    else:
        art = {o['key']: Z.load(o) for o, _h in want}
    if out.endswith('.png'):
        Image.fromarray(scene(name, 1, art)).save(out)
        return
    frames = [scene(name, t, art) for t in range(G.PHASES)]
    h, w = frames[0].shape[:2]
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-r', '1000/%d' % Z.MS, '-i', '-', '-vf',
           'scale=%d:%d:flags=neighbor' % (w * scale, h * scale), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.run(cmd, input=b''.join(f.tobytes() for f in frames) * loops, check=True)


def main(argv):
    if argv[1:2] == ['make']:
        return Z.make('--write' in argv)
    if argv[1:2] == ['check']:
        bad = Z.check()
        print('\n'.join(bad) or 'land of rot and blighted crypt: %d pieces, OK' % len(plan()))
        return 1 if bad else 0
    if argv[1:2] == ['scene'] and len(argv) >= 4 and argv[2] in SCENES:
        cmd_scene(argv[2], argv[3], fresh='--fresh' in argv)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
