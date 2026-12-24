#!/usr/bin/env python3
"""Two places of our own for the map, the abyss and the astral heaven (O1121, owner 2026-12-24: "Se conseguir, replique esses titles e
decorações. Faça novos se preciso. Esse ambiente ficaria lindo no jogo"). Every pixel is drawn by realms_grounds.py and realms_solids.py;
no art file is read. client/MANIFEST.md "Abyss and astral heaven (O1121)".

    python3 -I gen_two_realms.py make [--write]      # draw every piece; --write puts the sheets and the rows in the open lot of the Forge's
                                                     # objects (art_import/forge_objects, forge_objects.py) and its server table
    python3 -I gen_two_realms.py check               # CI: every piece is in the lot in this order, the committed sheets keep the rules
    python3 -I gen_two_realms.py scene abyss|astral OUT.mp4    # a sample map drawn from the committed sheets (ffmpeg; never committed)

The pieces are ordinary objects of the Forge: forge_objects.py builds them into the pair, install step forgeobjects gives the server its
items, gen_editor_brushes.py makes the map editors' brushes from the same rows. They wait for the lot's pair.

abyss    ab_floor, ab_floor_hot (basalt, dark or cracked by fire), ab_magma (not walkable), ab_flesh, ab_souls (ice over the drowned),
         ab_grate; borders of magma, flesh and souls; chain bridges over magma; walls ab_wall (black glass) and ab_ribwall
astral   as_marble, as_cloud, as_stars (the night below, not walkable); the cloud's border; the marble's edge over the night (as_edge_*, the
         12 places of a border and two starts); ivory and rainbow bridges over the night; walls as_wall
Grounds, borders, bridges and edges have 4 x 4 patterns cut from one picture (realms_grounds.py), a wall 4 along its run.
"""
import json
import multiprocessing as mp
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import forge_objects as F  # noqa: E402
import realms_grounds as G  # noqa: E402
import realms_solids as S  # noqa: E402

FROM = 'desenhado por código: client/tools/sprites/gen_two_realms.py'
OWNER = '2026-12-24 dono: Faça novos se preciso'
MS, STILL = 100, 100
SIDES = {'n': ('north', 'norte'), 'e': ('east', 'leste'), 's': ('south', 'sul'), 'w': ('west', 'oeste'),
         'cnw': ('outer north-west', 'ponta noroeste'), 'cne': ('outer north-east', 'ponta nordeste'), 'csw': ('outer south-west', 'ponta sudoeste'),
         'cse': ('outer south-east', 'ponta sudeste'), 'dnw': ('inner north-west', 'canto noroeste'), 'dne': ('inner north-east', 'canto nordeste'),
         'dse': ('inner south-east', 'canto sudeste'), 'dsw': ('inner south-west', 'canto sudoeste')}
# key: (picture, moves, kind, speed, minimap, light, name, pt-BR name)
GROUNDS = {
    'ab_floor': ('basalt', True, 'ground', 110, 86, None, 'abyssal basalt', 'basalto do abismo'),
    'ab_floor_hot': ('basalt_hot', True, 'ground', 110, 78, (2, 193), 'smouldering basalt', 'basalto em brasa'),
    'ab_magma': ('magma', True, 'void', 100, 192, (4, 193), 'drifting magma', 'magma à deriva'),
    'ab_flesh': ('flesh', True, 'ground', 130, 144, None, 'living flesh', 'carne viva'),
    'ab_souls': ('souls', True, 'ground', 120, 45, (2, 107), 'ice of the drowned souls', 'gelo das almas afogadas'),
    'ab_grate': ('grate', True, 'ground', 100, 114, (2, 193), 'furnace grate', 'grade da fornalha'),
    'as_marble': ('marble', False, 'ground', 90, 129, None, 'astral marble', 'mármore astral'),
    'as_cloud': ('cloud', False, 'ground', 110, 215, None, 'heaped cloud', 'nuvem densa'),
    'as_stars': ('stars', True, 'void', 100, 6, None, 'starry night below', 'noite estrelada abaixo'),
}
EDGED = {'ab_magma': ('magma', 'magma', 'magma'), 'ab_flesh': ('flesh', 'living flesh', 'carne viva'), 'ab_souls': ('souls', 'soul ice', 'gelo das almas'),
         'as_cloud': ('cloud', 'cloud', 'nuvem')}
BRIDGES = {
    'ab_bridge_h': ('chain', 'h', 'magma', 'chain bridge', 'ponte de correntes'),
    'ab_bridge_v': ('chain', 'v', 'magma', 'chain bridge to the south', 'ponte de correntes para o sul'),
    'as_bridge_h': ('ivory', 'h', 'stars', 'ivory bridge', 'ponte de marfim'),
    'as_bridge_v': ('ivory', 'v', 'stars', 'ivory bridge to the south', 'ponte de marfim para o sul'),
    'as_bridge_h_end': ('broken', 'h', 'stars', 'broken ivory bridge', 'ponte de marfim quebrada'),
    'as_bridge_v_end': ('broken', 'v', 'stars', 'broken ivory bridge to the south', 'ponte de marfim quebrada para o sul'),
    'as_rainbow_h': ('rainbow', 'h', 'stars', 'rainbow bridge', 'ponte de arco-íris'),
    'as_rainbow_v': ('rainbow', 'v', 'stars', 'rainbow bridge to the south', 'ponte de arco-íris para o sul'),
}
FACES = {p: SIDES[p] for p in G.LIP}
FACES.update(n_end=('start of the north side', 'começo do lado norte'), w_end=('start of the west side', 'começo do lado oeste'))
WALLS = {'ab_wall': ('obsidian', True, 'black glass wall', 'parede de vidro negro'), 'ab_ribwall': ('rib', True, 'rib wall', 'parede de costelas'),
         'as_wall': ('astral', False, 'astral wall', 'parede astral')}
SHAPES = {'h': ([4, 1], '', ''), 'v': ([1, 4], ' to the south', ' para o sul'), 'corner': ([1, 1], ' corner', ', canto'), 'pole': ([1, 1], ' pillar', ', pilar')}


def row(key, kind, name, pt, w=1, h=1, frames=1, patterns=(1, 1), light=None, speed=None, minimap=None):
    o = {'key': key, 'cat': 'item', 'name': name, 'name_pt': pt, 'kind': kind, 'w': w, 'h': h, 'frames': [frames], 'ms': [MS if frames > 1 else STILL],
         'patterns': list(patterns), 'light': list(light) if light else None, 'minimap': minimap, 'offset': [0, 0], 'from': FROM, 'owner': OWNER}
    if speed:
        o['speed'] = speed
    return o


def plan():
    """[(object without its digest, how to draw it)] in the order of the ids"""
    out = []
    for key, (pic, moves, kind, speed, mini, light, name, pt) in GROUNDS.items():
        out.append((row(key, kind, name, pt, frames=G.PHASES if moves else 1, patterns=(4, 4), light=light, speed=speed, minimap=mini), ('ground', pic)))
        if key in EDGED:
            fam, en, br = EDGED[key]
            for p in G.LIP:
                out.append((row('%s_%s' % (key, p), 'border', '%s edge, %s' % (en, SIDES[p][0]), 'borda de %s, %s' % (br, SIDES[p][1]),
                                frames=G.PHASES if moves else 1, patterns=(4, 4)), ('border', pic, fam, p)))
    for p, (en, br) in FACES.items():
        out.append((row('as_edge_%s' % p, 'border', 'astral marble edge, %s' % en, 'beira do mármore astral, %s' % br, patterns=(4, 4)), ('face', p)))
    for key, (kind, axis, under, name, pt) in BRIDGES.items():
        mini = {'chain': 121, 'rainbow': 210}.get(kind, 129)
        out.append((row(key, 'void' if kind == 'broken' else 'ground', name, pt, frames=G.PHASES, patterns=(4, 4), speed=100, minimap=mini,
                        light=(4, 193) if under == 'magma' else None), ('bridge', kind, axis, under)))
    for key, (fam, moves, name, pt) in WALLS.items():
        for s, (pat, en, br) in SHAPES.items():
            out.append((row('%s_%s' % (key, s), 'tall', name + en, pt + br, 2, 2, G.PHASES if moves else 1, pat), ('wall', fam, s)))
    for key, (_f, w, h, moves, kind, light, name, pt) in S.DECOR.items():
        out.append((row(key, kind, name, pt, w, h, G.PHASES if moves else 1, light=light), ('decor', key)))
    return out


def pictures(how, t, patterns):
    """the pictures of one phase: [RGBA] in the order of the patterns"""
    solid = lambda a: np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
    if how[0] == 'wall':
        return [S.WALLS[how[1]](how[2], t, x, y) for y in range(patterns[1]) for x in range(patterns[0])]
    if how[0] == 'decor':
        return [S.DECOR[how[1]][0](t)]
    if how[0] == 'ground':
        a = solid(G.GROUNDS[how[1]](t))
    elif how[0] == 'border':
        a = G.border(how[2], how[3], G.GROUNDS[how[1]](t), t)
    elif how[0] == 'face':
        a = G.face(how[1])
    else:
        under = G.GROUNDS[how[3]](t)
        if how[1] == 'rainbow':
            a = G.rainbow(how[2], under, t)
        else:
            a = G.bridge('ivory' if how[1] == 'broken' else how[1], how[2], under)
            a = G.broken(a, how[2], under) if how[1] == 'broken' else a
        a = solid(a)
    return [a[y * 32:y * 32 + 32, x * 32:x * 32 + 32] for y in range(4) for x in range(4)]


def sheet(job):
    """(key, the sheet: one row a pattern, one column a phase)"""
    o, how = job
    cols = [np.vstack(pictures(how, t, o['patterns'])) for t in range(o['frames'][0])]
    a = np.hstack(cols)
    a[a[..., 3] == 0] = 0
    assert (a.shape[1], a.shape[0]) == F.sheet_size(o), o['key']
    return o['key'], a


def sheets():
    with mp.get_context('fork').Pool(min(4, os.cpu_count() or 1)) as pool:
        return dict(pool.map(sheet, plan(), 1))


def art_errors(o, a):
    """the rules of a sheet"""
    out, key = [], o['key']
    alpha = set(np.unique(a[..., 3]).tolist())
    if not alpha <= {0, 255}:
        out.append('%s: soft alpha %s' % (key, sorted(alpha)))
    W, H, n, rows = o['w'] * 32, o['h'] * 32, o['frames'][0], o['patterns'][0] * o['patterns'][1]
    cells = a.reshape(rows, H, n, W, 4).swapaxes(1, 2)
    if o['kind'] in ('ground', 'void') and not (a[..., 3] == 255).all():
        out.append('%s: a ground has a hole' % key)
    if not cells[..., 3].any(axis=(2, 3)).all():
        out.append('%s: an empty picture' % key)
    if n > 1:
        for r in range(rows):
            if all((cells[r, 0] == cells[r, t]).all() for t in range(1, n)) and rows == 1:
                out.append('%s: it does not move' % key)
        step = [float((cells[:, t] != cells[:, (t + 1) % n]).any(-1).mean()) for t in range(n)]
        if step[-1] > 2.2 * max(np.median(step), .004):
            out.append('%s: the loop jumps at its end (%.3f against %.3f)' % (key, step[-1], float(np.median(step))))
    for r in range(rows):
        c = len(np.unique(cells[r, 0][cells[r, 0][..., 3] > 0], axis=0))
        if c > 64:
            out.append('%s: %d colours in one picture' % (key, c))
            break
    return out


def load(o, root=F.ROOT):
    return np.asarray(Image.open(os.path.join(root, o['key'] + '.png')).convert('RGBA'))


def lot_of(data):
    want = {o['key'] for o, _h in plan()}
    return next((lot for lot in data['lots'] if any(o['key'] in want for o in lot['objects'])), data['lots'][-1])


def check(root=F.ROOT):
    data = F.read(root)
    have = {o['key']: o for o in lot_of(data)['objects']}
    order = [o['key'] for o in lot_of(data)['objects']]
    out, last = [], -1
    for o, _how in plan():
        got = have.get(o['key'])
        if got is None:
            out.append('%s is not in the lot' % o['key'])
            continue
        if {k: v for k, v in got.items() if k != 'sha256'} != json.loads(json.dumps(o)):
            out.append('%s: its row is not what this script writes (make --write)' % o['key'])
        if order.index(o['key']) <= last:
            out.append('%s: out of order' % o['key'])
        last = order.index(o['key'])
        out += art_errors(o, load(o, root))
    return out


def make(write):
    art = sheets()
    bad = [e for o, _h in plan() for e in art_errors(o, art[o['key']])]
    print('%d pieces, %d sprites; %s' % (len(art), sum(a.shape[0] * a.shape[1] // 1024 for a in art.values()), '; '.join(bad) or 'rules OK'))
    if bad or not write:
        return 1 if bad else 0
    data = F.read()
    lot = lot_of(data)
    if lot['pair'] <= F.pair_assets():
        raise SystemExit('refused: pair %d is published, its lot never changes' % lot['pair'])
    mine = []
    for o, _how in plan():
        path = os.path.join(F.ROOT, o['key'] + '.png')
        Image.fromarray(art[o['key']]).save(path, optimize=True)
        mine.append(dict(o, sha256=F.hashlib.sha256(F.read_bytes(path)).hexdigest()))
    keys = {o['key'] for o in mine}
    for o in lot['objects']:                  # a piece this plan no longer has goes with its sheet; everybody else's objects stay
        if o['from'] == FROM and o['key'] not in keys:
            os.remove(os.path.join(F.ROOT, o['key'] + '.png'))
    lot['objects'] = mine + [o for o in lot['objects'] if o['from'] != FROM]
    with open(os.path.join(F.ROOT, 'objects.json'), 'w', encoding='utf-8') as f:
        f.write(F.text_of(data))
    print('written; run forge_objects.py table --write and server/tools/gen_editor_brushes.py')
    return 0


# ----------------------------------------------------------------------------------------------------------------- a sample map
def _rows(text):
    return [r for r in text.strip('\n').split('\n')]


# one letter a tile: the ground; then the walls and decoration as (key, x, y)
SCENES = {
    'abyss': ("""
............mmm.............
...hh.......mmm......fff....
...hh.......mm.....ffffffff.
..gggggggg.mmm.....fffffffff
..gggggggg.mmm....ffffffffff
..gggggggg.mmm....ffffffffff
..gggggggg.mmmm....fffffffff
..gggggggg..mmm....fffffffff
..gggggggg..mmmm....fffffff.
..gggggggg..mmmm.....fffff..
.............mmm......ff....
............bbbbbb..........
..ss..........mmmm..........
sssss....hhh...mmmm.........
ssssssss.hhhh..mmmm....hhh..
sssssssss.hhh...mmmm...hhhh.
ssssssssss.......mmmm...hh..
sssssssss.........mmm.......
ssssssss..........mmmm......
""", {'.': 'ab_floor', 'h': 'ab_floor_hot', 'm': 'ab_magma', 'f': 'ab_flesh', 's': 'ab_souls', 'g': 'ab_grate', 'b': 'ab_bridge_h'},
              [('ab_wall_corner', 2, 3), ('ab_wall_corner', 9, 3), ('ab_wall_pole', 2, 9), ('ab_wall_pole', 9, 9)]
              + [('ab_wall_h', x, 3) for x in range(3, 9)] + [('ab_wall_h', x, 9) for x in (3, 4, 7, 8)] + [('ab_wall_v', x, y) for x in (2, 9) for y in range(4, 9)]
              + [('ab_ribwall_pole', 20, 4)] + [('ab_ribwall_h', x, 4) for x in range(21, 25)] + [('ab_ribwall_v', 20, y) for y in (5, 6, 7)]
              + [('ab_gate', 7, 9), ('ab_brazier', 4, 5), ('ab_brazier', 8, 5), ('ab_anvil', 6, 6), ('ab_claws', 10, 2), ('ab_gibbet', 17, 3), ('ab_gibbet', 13, 17),
                 ('ab_eggs', 23, 8), ('ab_eggs', 25, 6), ('ab_maw', 22, 9), ('ab_maw', 26, 7), ('ab_idol', 22, 6), ('ab_vent', 9, 12), ('ab_ribs', 25, 17),
                 ('ab_skull', 9, 13), ('ab_skull_heap', 26, 12), ('ab_spikes', 11, 16), ('ab_spikes_rust', 23, 16), ('ab_posts_h', 11, 11), ('ab_posts_h', 17, 11)]),
    'astral': ("""
********************************
*MMMMMMMMMM*******ccccc*********
*MMMMMMMMMM******cccccccc*******
*MMMMMMMMMM*****cccccccccc******
*MMMMMMMMMM*****ccccccccccc*****
*MMMMMMMMMMhhhhhccccccccccc*****
*MMMMMMMMMM*****ccccccccccc*****
*MMMMMMMMMM******ccccccccc******
*MMMMMMMMMM*******ccccccc*******
*MMMMMMMMMM********crccc********
*****v**************r***********
*****v**************r***********
*****v**************r***********
*****e**************r***********
***********MMMMMMMMMMM**********
***********MMMMMMMMMMM**********
***********MMMMMMMMMMM**********
***********MMMMMMMMMMM**********
***********MMMMMMMMMMM**********
********************************
""", {'*': 'as_stars', 'M': 'as_marble', 'c': 'as_cloud', 'h': 'as_bridge_h', 'v': 'as_bridge_v', 'e': 'as_bridge_v_end', 'r': 'as_rainbow_v'},
               [('as_wall_pole', 1, 1), ('as_wall_pole', 10, 1)] + [('as_wall_h', x, 1) for x in range(2, 10)] + [('as_wall_v', 1, y) for y in (2, 3, 4)]
               + [('as_throne', 6, 4), ('as_column', 3, 4), ('as_column', 8, 4), ('as_brazier', 2, 6), ('as_brazier', 9, 6), ('as_bench_h', 4, 8), ('as_bench_h', 7, 8),
                  ('as_lectern', 9, 8), ('as_column_broken', 10, 9), ('as_fountain', 17, 17), ('as_harp', 20, 16), ('as_bench_v', 13, 16), ('as_lilies', 12, 18),
                  ('as_lilies', 21, 18), ('as_angel', 21, 5), ('as_crystal', 19, 3), ('as_crystal', 24, 6), ('as_feathers', 18, 7), ('as_feathers', 2, 9),
                  ('as_posts_h', 10, 5), ('as_posts_h', 16, 5), ('as_posts_v', 5, 9), ('as_gate', 21, 14)]),
}
OVER = {'ab_magma': 3, 'ab_flesh': 2, 'ab_souls': 1, 'as_cloud': 1}


def lips(m, x, y):
    """the border pieces of the family mask m on the tile (x, y) beside it"""
    at = lambda a, b: 0 <= b < len(m) and 0 <= a < len(m[0]) and m[b][a]
    n, s, e, w = at(x, y - 1), at(x, y + 1), at(x + 1, y), at(x - 1, y)
    out, used = [], set()
    for a, b, on in (('n', 'w', n and w), ('n', 'e', n and e), ('s', 'e', s and e), ('s', 'w', s and w)):
        if on:
            out.append('d' + a + b)
            used |= {a, b}
    out += [k for k, on in (('n', n), ('s', s), ('e', e), ('w', w)) if on and k not in used]
    for a, b, dx, dy in (('n', 'w', -1, -1), ('n', 'e', 1, -1), ('s', 'w', -1, 1), ('s', 'e', 1, 1)):
        if at(x + dx, y + dy) and not at(x + dx, y) and not at(x, y + dy):
            out.append('c' + a + b)
    return out


def scene(name, t, art=None):
    """RGB of a sample map at the phase t, drawn as the client draws it"""
    text, ground, things = SCENES[name]
    grid = _rows(text)
    H, W = len(grid), max(map(len, grid))
    grid = [r.ljust(W, '.') for r in grid]
    objs = {o['key']: o for o, _h in plan()}
    art = art if art is not None else {}
    img = np.zeros((H * 32, W * 32, 3), np.uint8)

    def put(key, x, y):
        o = objs[key]
        if key not in art:
            art[key] = load(o)
        px, py = o['patterns']
        r, f, w, h = (y % py) * px + x % px, t % o['frames'][0], o['w'] * 32, o['h'] * 32
        a = art[key][r * h:r * h + h, f * w:f * w + w]
        x0, y0 = (x + 1) * 32 - w, (y + 1) * 32 - h
        cx, cy = max(0, -x0), max(0, -y0)
        a = a[cy:, cx:]
        m = a[..., 3] > 0
        img[y0 + cy:y0 + h, x0 + cx:x0 + w][m] = a[..., :3][m]
    key_at = [[ground[c] for c in r] for r in grid]
    for y in range(H):
        for x in range(W):
            put(key_at[y][x], x, y)
    for fam in sorted((k for k in OVER if k in ground.values()), key=OVER.get):
        m = [[k == fam for k in r] for r in key_at]
        for y in range(H):
            for x in range(W):
                k = key_at[y][x]
                if k != fam and 'bridge' not in k and 'rainbow' not in k and k not in ('ab_grate', 'as_marble') and OVER.get(k, 0) < OVER[fam]:
                    for p in lips(m, x, y):
                        put('%s_%s' % (fam, p), x, y)
    if 'as_marble' in ground.values():
        m = [[k == 'as_marble' for k in r] for r in key_at]
        for y in range(1, H):
            for x in range(1, W):
                if key_at[y][x] == 'as_stars':
                    for p in lips(m, x, y):
                        put('as_edge_' + (p + '_end' if p in 'nw' and not m[y - 1][x - 1] else p), x, y)
    for top in (False, True):
        for key, x, y in sorted((q for q in things if (objs[q[0]]['kind'] == 'top') == top), key=lambda q: (q[1] + q[2], q[2])):
            put(key, x, y)
    return img


def cmd_scene(name, out, scale=2, loops=4):
    art = {}
    frames = [scene(name, t, art) for t in range(G.PHASES)]
    h, w = frames[0].shape[:2]
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-r', '1000/%d' % MS, '-i', '-', '-vf',
           'scale=%d:%d:flags=neighbor' % (w * scale, h * scale), '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.run(cmd, input=b''.join(f.tobytes() for f in frames) * loops, check=True)
    print(out)


def main(argv):
    if argv[1:2] == ['make']:
        return make('--write' in argv)
    if argv[1:2] == ['check']:
        bad = check()
        print('\n'.join(bad) or 'two realms: %d pieces, OK' % len(plan()))
        return 1 if bad else 0
    if argv[1:2] == ['scene'] and len(argv) == 4 and argv[2] in SCENES:
        cmd_scene(argv[2], argv[3])
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
