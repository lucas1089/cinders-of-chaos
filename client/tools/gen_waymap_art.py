#!/usr/bin/env python3
"""World map of the waypoint window (client module game_campaign, O1210): the continents of the campaign drawn by code, and
the place of every zone and city on them. Run: python3 -I client/tools/gen_waymap_art.py [--check]

The land follows server/tools/areaplan/world/examples/campaign_world.json: each continent is a path (PATHS) and its zones
and cities stand on it at even steps, in the order of the campaign, so a zone added in the Forge gets its place and its
land when this runs again. The ground round a zone is the zone's biome (forest, marsh, cave, crypt, waste, ice, lava,
abyss, hall, sky, hell). The map is a drawing of the journey, not a copy of the .otbm.

Writes  client/overlay/data/images/waymap/
  world.png     the map, 2048 x 1280, 255 colours
  icons.png     the zone icons at 48 px, one row of 16 a line; icons32.png the same at 32 px (rows and pins)
  pins.png      the pin plates, cells of 56 px: normal, hover, selected, city, city hover, locked
  here.png      the player's marker
  sea.png       the colour of the picture's edge, behind the map where the picture does not reach
and     client/overlay/modules/game_campaign/waymap_data.lua   the places (zone id -> x, y, icon), cities, continents

The icons are client/tools/waymap/icons_src.png (64 cells of 48 px, drawn by PixelLab from our words only:
client/tools/waymap/icons_words.csv, docs/CREDITS.md). ICONS names the cell of each zone; a zone with none takes the cell
of its biome. --check draws all of it again and compares pixels (CI). Needs numpy and Pillow. Only + - * / and sqrt on
floats and integer noise tables, so every machine draws the same picture."""
import csv
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORLD = os.path.join(ROOT, 'server/tools/areaplan/world/examples/campaign_world.json')
OUT = os.path.join(ROOT, 'client/overlay/data/images/waymap')
DATA = os.path.join(ROOT, 'client/overlay/modules/game_campaign/waymap_data.lua')
SRC = os.path.join(HERE, 'waymap/icons_src.png')
WORDS = os.path.join(HERE, 'waymap/icons_words.csv')

W, H = 2048, 1280
CELL = 48
REACH = 80          # half the width of the land along a path

# the path of each continent; a continent the world has and this table has not stops the tool
PATHS = {
    'terra': [(150, 175), (330, 130), (520, 175), (585, 320), (410, 345), (215, 325), (135, 455), (290, 545), (470, 505), (610, 560)],
    'ceu': [(810, 235), (960, 135), (1140, 150), (1275, 245), (1200, 385), (1030, 375), (900, 460)],
    'inferno': [(1500, 480), (1500, 300), (1640, 165), (1820, 170), (1925, 310), (1810, 420), (1690, 530)],
    'confins': [(190, 850), (430, 775), (690, 850), (960, 775), (1240, 835), (1500, 760), (1760, 800), (1920, 900),
                (1780, 1000), (1560, 950), (1300, 1010), (1040, 945), (780, 1015), (540, 945), (300, 1015), (130, 1000),
                (190, 1140), (450, 1165), (720, 1180), (1000, 1120), (1260, 1175), (1540, 1130), (1800, 1175)],
}

# cell of icons_src.png by zone id (the words of each cell: icons_words.csv)
ICONS = {
    'brenmoor_em_chamas': 0, 'estrada_das_cinzas': 1, 'poco_de_brenmoor': 2, 'campos_de_varn': 3, 'minas_rachadas': 4,
    'vilas_dizimadas': 5, 'fortaleza_do_dizimo': 6, 'suburbios_de_ostenvale': 7, 'catacumbas_da_brasa_negra': 8,
    'catedral_de_ostenvale': 9, 'escadaria_partida': 10, 'jardins_do_firmamento': 11, 'casas_dos_servos': 12,
    'muralhas_da_cidadela': 13, 'saloes_do_coro': 14, 'salao_do_coro': 15,
    'a_ferida': 16, 'rios_de_lava': 17, 'fundo_das_fornalhas': 18, 'lago_de_fogo': 19, 'catedral_invertida': 20,
    'trono_sem_rosto': 21, 'costa_do_sal': 22, 'covas_da_engrenagem': 23, 'emaranhado_de_musgo': 24, 'bosque_afundado': 25,
    'galerias_da_serpe': 26, 'viuvamar': 27, 'ossuario_cinzento': 28, 'fenda_das_brasas': 29, 'marmore_negro': 30,
    'mata_das_bruxas': 31,
    'cripta_do_pranto': 32, 'enseada_dos_corsarios': 33, 'brejo_das_presas': 34, 'ilha_do_vento_branco': 35,
    'fundicao_de_escoria': 36, 'charneca_escaldada': 37, 'relicario_oco': 38, 'saloes_do_crepusculo': 39,
    'covas_do_verme': 40, 'lodo_da_forca': 41, 'serra_dos_calafrios': 42, 'ermo_da_bigorna': 43, 'bosque_da_carnica': 44,
    'cofres_do_pavor': 45, 'santuario_palido': 46, 'cicatriz_do_mundo': 47,
    'cratera_da_meia_noite': 48, 'atoleiro_sombrio': 49, 'estepe_da_ira': 50, 'travessia_da_magoa': 51,
    'vilarejo_das_cinzas': 52, 'veios_de_brasa': 53, 'necropole_da_lanterna': 54, 'goela_umbral': 55,
}
ICON_LOCK, ICON_CITY = 56, 57
KIND_ICON = {'cave': 58, 'crypt': 59, 'forest': 60, 'hall': 61, 'sky': 62, 'hell': 63, 'lava': 53, 'marsh': 25, 'ice': 35,
             'waste': 37, 'abyss': 47}

# ground kind by the first word of a biome that fits
KINDS = [('sky', 'sky'), ('hell', 'hell'), ('lava', 'lava'), ('swamp', 'marsh'), ('marsh', 'marsh'), ('ice', 'ice'),
         ('waste', 'waste'), ('abyss', 'abyss'), ('crypt', 'crypt'), ('catacomb', 'crypt'), ('vault', 'hall'),
         ('hall', 'hall'), ('sanctum', 'hall'), ('cave', 'cave'), ('forest', 'forest')]
# dark -> light ramp of each ground
RAMPS = {
    'forest': ['#141d14', '#1b2819', '#23331e', '#2c3f24', '#384c2a', '#475a31'],
    'marsh': ['#10191a', '#162322', '#1d2e2a', '#263a32', '#33483a', '#435743'],
    'cave': ['#1a1715', '#24201c', '#2f2a24', '#3b352d', '#4a4338', '#5b5345'],
    'crypt': ['#16161a', '#1f1f24', '#292a30', '#35363c', '#43444a', '#54555a'],
    'waste': ['#211610', '#2e1f16', '#3c291c', '#4b3424', '#5d422d', '#715238'],
    'ice': ['#26333f', '#344552', '#465a68', '#5d7381', '#7b919c', '#a0b3ba'],
    'lava': ['#170f0e', '#211413', '#2d1a17', '#3a211b', '#492a20', '#5b3527'],
    'abyss': ['#110e19', '#191425', '#231b32', '#2e2340', '#3b2d50', '#4b3a62'],
    'hall': ['#1b1819', '#272324', '#342f2f', '#423c3a', '#524a46', '#655c55'],
    'sky': ['#2a3444', '#384558', '#4a596d', '#5f7084', '#7c8c9c', '#a1aeb8'],
    'hell': ['#1a0b0c', '#270f10', '#361414', '#471a18', '#5a221d', '#702d24'],
}
SEA = ['#070f14', '#09141a', '#0b1a21', '#0e2129', '#122a32', '#17343c']


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float64)


def kind_of(biomes):
    for b in biomes or ['forest']:
        for word, kind in KINDS:
            if word in b:
                return kind
    return 'forest'


# ---------------------------------------------------------------- places
def along(path, n):
    """n points at even steps along a polyline."""
    seg = []
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        seg.append(((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5)
    total, out = sum(seg), []
    for i in range(n):
        d = total * i / max(1, n - 1)
        for k, s in enumerate(seg):
            if d <= s or k == len(seg) - 1:
                t = min(1.0, d / s)
                (ax, ay), (bx, by) = path[k], path[k + 1]
                out.append((int(ax + (bx - ax) * t + 0.5), int(ay + (by - ay) * t + 0.5)))
                break
            d -= s
    return out


def places(world):
    """-> continents [{id, stops: [{id, kind, x, y, icon, city}]}] in the order of the campaign"""
    out = []
    for c in world['campaign']['continents']:
        if c['id'] not in PATHS:
            sys.exit('gen_waymap_art: continent %s has no path (PATHS)' % c['id'])
        stops = []
        for a in c['acts']:
            if a.get('city'):
                stops.append({'id': a['city']['id'], 'kind': kind_of(a['city'].get('biome')), 'city': True, 'icon': ICON_CITY})
            for z in a['zones']:
                kind = kind_of(z.get('biome'))
                stops.append({'id': z['id'], 'kind': kind, 'city': False, 'icon': ICONS.get(z['id'], KIND_ICON[kind])})
        for s, (x, y) in zip(stops, along(PATHS[c['id']], len(stops))):
            s['x'], s['y'] = x, y
        out.append({'id': c['id'], 'stops': stops})
    return out


# ---------------------------------------------------------------- noise and fields
def noise(seed, step, w=W, h=H):
    """value noise in -1..1, one lattice point every step pixels"""
    r = np.random.RandomState(seed)
    g = r.randint(0, 65536, (h // step + 2, w // step + 2)).astype(np.float64) / 32767.5 - 1
    ys, xs = np.arange(h), np.arange(w)
    yi, xi = ys // step, xs // step
    ty, tx = (ys % step) / step, (xs % step) / step
    ty, tx = (ty * ty * (3 - 2 * ty))[:, None], (tx * tx * (3 - 2 * tx))[None, :]
    a, b = g[yi][:, xi], g[yi][:, xi + 1]
    c, d = g[yi + 1][:, xi], g[yi + 1][:, xi + 1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(seed, step, octaves):
    out, amp, total = 0, 1.0, 0
    for o in range(octaves):
        out = out + noise(seed + o * 17, max(2, step >> o)) * amp
        total += amp
        amp *= 0.5
    return out / total


def land_field(conts):
    """above 0 on land, about the distance to the coast in pixels"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    best = np.full((H, W), 1e9)
    for c in conts:
        p = PATHS[c['id']]
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            dx, dy = bx - ax, by - ay
            t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / (dx * dx + dy * dy), 0, 1)
            best = np.minimum(best, np.sqrt((xx - ax - dx * t) ** 2 + (yy - ay - dy * t) ** 2))
    f = REACH - best + fbm(11, 96, 5) * 62
    # every pin stands on land; the frame of the picture is sea
    for c in conts:
        for s in c['stops']:
            f = np.maximum(f, 40 - np.sqrt((xx - s['x']) ** 2 + (yy - s['y']) ** 2) + noise(5, 16) * 7)
    edge = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy))
    return np.minimum(f, edge - 14)


def kinds_field(conts):
    """the ground of every pixel: the kind of the nearest stop (borders broken by noise), the nearest other kind, and the
    share of that one, half on the border and none 34 px from it"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    xx, yy = xx + fbm(31, 64, 4) * 70, yy + fbm(47, 64, 4) * 70
    names = sorted(RAMPS)
    dist = np.full((len(names), H, W), 1e18)
    for c in conts:
        for s in c['stops']:
            k = names.index(s['kind'])
            dist[k] = np.minimum(dist[k], (xx - s['x']) ** 2 + (yy - s['y']) ** 2)
    kind = dist.argmin(0)
    d1 = np.sqrt(dist.min(0))
    np.put_along_axis(dist, kind[None], 1e18, 0)
    other, d2 = dist.argmin(0), np.sqrt(dist.min(0))
    return names, kind, other, np.clip(0.5 - (d2 - d1) / 68, 0, 0.5)


def ramp_paint(level, colours):
    """level 0..1 -> the ramp's flat steps with a soft tenth between two of them"""
    n = len(colours) - 1
    v = np.clip(level, 0, 1) * n
    i = np.minimum(v.astype(np.int64), n - 1)
    t = np.clip((v - i - 0.5) * 2.5 + 0.5, 0, 1)[..., None]
    c = np.array([rgb(x) for x in colours])
    return c[i] * (1 - t) + c[i + 1] * t


# ---------------------------------------------------------------- small things on the land
def stamp(img, x, y, rows, pal):
    h, w = len(rows), len(rows[0])
    x0, y0 = x - w // 2, y - h + 1
    if x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H:
        return
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch in pal:
                img[y0 + j, x0 + i] = pal[ch]
            elif ch == ':':
                img[y0 + j, x0 + i] = img[y0 + j, x0 + i] * 0.55


PINE = ['....o....', '...oao...', '...obc...', '..oabco..', '..obbco..', '.oabbcco.', '..obbcc..', '.oabbccco', 'oabbbccco',
        '.oobccoo:', '...oto:::', '...oto::.']
ROUND = ['..oooo...', '.oaabbo..', 'oaabbbco.', 'oabbbcco.', 'obbbccco:', '.obccco::', '..oooo::.', '...to::..']
DEAD = ['.a...b...', '.aa.bb..b', '..abb..bb', 'a..ab.bb.', 'aa.abbb..', '.aaab....', '...ab:...', '...ab::..', '..aabb::.']
PEAK = ['.......a.......', '......aab......', '......aabo.....', '.....aabbo.....', '....aaabbbo....', '....aaabbboo...',
        '...aaabbbboo...', '..aaaabbbbooo..', '..aaabbbbbooo:.', '.aaaabbbbboooo:', 'aaaabbbbbbooooo', '.::::::::::::::']
STONE = ['..aab..', '.aabbo.', 'aabbboo', '.bbooo:', '..::::.']
TOMB = ['.aab.', 'aabbo', 'aabbo', 'aabbo', 'aabbo', '.::::']
COLUMN = ['aaabbb', '.aabb.', '.aabb.', '.aabb.', '.aabb.', '.aabb.', '.aabb.', 'aaabbb', '.:::::']
SPIKE = ['...a...', '...a...', '..aab..', '..aab..', '..abb..', '.aabbo.', '.aabbo.', 'aabbboo', '.::::::']


def pal(o, a, b, c=None, t=None):
    out = {'o': rgb(o), 'a': rgb(a), 'b': rgb(b)}
    out['c'] = rgb(c or b)
    out['t'] = rgb(t or o)
    return out


DRESS = {  # kind: [(share, art, palette)]
    'forest': [(0.80, PINE, pal('#0d140d', '#4b6a35', '#31492a', '#22341e', '#3a2a1a')),
               (0.95, ROUND, pal('#0e150d', '#58733a', '#3d5530', '#293c22', '#3a2a1a'))],
    'marsh': [(0.45, DEAD, pal('#0b1211', '#6a7159', '#3e4638')), (0.62, ROUND, pal('#0b1312', '#4c6350', '#34493d', '#23342c', '#2c241a'))],
    'cave': [(0.30, PEAK, pal('#1c1814', '#7c705d', '#4d4438')), (0.55, STONE, pal('#1c1814', '#796d5a', '#4b4337'))],
    'crypt': [(0.38, TOMB, pal('#17171b', '#7a7b80', '#4b4c53')), (0.60, DEAD, pal('#121216', '#6b6a70', '#3b3b42'))],
    'waste': [(0.20, PEAK, pal('#21150e', '#94704c', '#5d412c')), (0.45, STONE, pal('#21150e', '#8a6846', '#573c29')),
              (0.55, DEAD, pal('#21150e', '#6e5238', '#3b2a1c'))],
    'ice': [(0.38, PEAK, pal('#33475a', '#dfe9ec', '#8299a8')), (0.72, PINE, pal('#1c2932', '#d5e2e6', '#5e7a86', '#38505c', '#2a2622'))],
    'lava': [(0.24, PEAK, pal('#140c0b', '#6e4231', '#35201a')), (0.45, SPIKE, pal('#140c0b', '#6a4032', '#331f1a'))],
    'abyss': [(0.45, SPIKE, pal('#0e0b15', '#7a62a0', '#3c2e54')), (0.60, STONE, pal('#0e0b15', '#64507f', '#342848'))],
    'hall': [(0.42, COLUMN, pal('#1c191a', '#a3968a', '#5a514c')), (0.55, STONE, pal('#1c191a', '#7f746b', '#4b4340'))],
    'sky': [(0.24, COLUMN, pal('#3b4656', '#e6e2d2', '#96a1ac')), (0.36, ROUND, pal('#2c3a4c', '#c7d3dc', '#8fa1b2', '#667a8e', '#6a6250')),
            (0.44, PEAK, pal('#3a485b', '#d9dfe2', '#7e8fa0'))],
    'hell': [(0.40, SPIKE, pal('#150809', '#8b3b2d', '#421a18')), (0.55, PEAK, pal('#150809', '#7e3528', '#3c1715'))],
}
CRACK = {'lava': ('#ff8a2a', '#b8380f'), 'hell': ('#f0502a', '#8e1a14'), 'sky': ('#d9b765', '#8f8a72'), 'abyss': ('#a06aff', '#4a2c86')}


def draw_world(conts):
    f = land_field(conts)
    land = f > 0
    names, kind, other, share2 = kinds_field(conts)
    relief = fbm(71, 48, 5)
    light = np.zeros((H, W))
    light[1:-1, 1:-1] = (relief[:-2, :-2] - relief[2:, 2:])
    level = 0.42 + relief * 0.42 - light * 2.2 + np.clip(f, 0, 60) / 60 * 0.10
    # sea: lighter toward the coast, long swells, a faint chart grid
    sea = ramp_paint(0.30 + np.clip(f + 170, 0, 170) / 170 * 0.42 + fbm(91, 128, 3) * 0.16, SEA)
    swell = noise(97, 24) + noise(98, 6) * 0.5
    sea = sea + ((np.abs(swell) < 0.03) & (f < -8))[..., None] * 7.0
    grid = np.zeros((H, W), bool)
    grid[::128, :] = grid[:, ::128] = True
    sea = sea + grid[..., None] * np.array([5.0, 9.0, 10.0])
    ring = ((f > -26) & (f <= -24)) | ((f > -44) & (f <= -43))
    sea = sea + ring[..., None] * np.array([9.0, 17.0, 18.0])
    img = sea
    ground = np.zeros((H, W, 3))
    for i, n in enumerate(names):
        paint, a, b = ramp_paint(level, RAMPS[n]), kind == i, other == i
        ground[a] += (paint * (1 - share2)[..., None])[a]
        ground[b] += (paint * share2[..., None])[b]
    # cracks: thin lines where a noise crosses zero
    vein = np.abs(fbm(131, 56, 3))
    gate = noise(151, 90) > -0.15
    for n, (hot, dark) in CRACK.items():
        m = (kind == names.index(n)) & gate
        ground[m & (vein < 0.030)] = rgb(dark)
        ground[m & (vein < 0.012)] = rgb(hot)
    pool = fbm(171, 40, 3)
    m = (kind == names.index('marsh')) & (f > 10)
    ground[m & (pool > 0.26)] = rgb('#2c4a44')
    ground[m & (pool > 0.30)] = rgb('#15302f')
    # the cliff under the south coast, then the land with a lit rim
    for k in range(1, 13):
        side = np.zeros((H, W), bool)
        side[k:, :] = land[:-k, :]
        side &= ~land
        fresh = side & (img.sum(2) >= 0)
        if k == 1:
            depth = np.zeros((H, W), np.int64)
        depth[fresh & (depth == 0)] = k
    cliff = depth > 0
    shade = np.array([rgb('#3a2f26') * (1 - 0.055 * k) for k in range(13)])
    streak = (noise(191, 4) * 0.5 + 0.5)[..., None] * 9
    img[cliff] = (shade[depth] + streak)[cliff]
    img[land] = ground[land]
    rim = land & (f < 3.0)
    img[rim] = img[rim] * 0.45
    lit = land & (f >= 3.0) & (f < 6.0)
    img[lit] = np.minimum(255, img[lit] * 1.35 + 10)
    # the road from stop to stop
    r = np.random.RandomState(211)
    for c in conts:
        s = c['stops']
        for a, b in zip(s, s[1:]):
            n = int(((a['x'] - b['x']) ** 2 + (a['y'] - b['y']) ** 2) ** 0.5) // 9
            for k in range(1, n):
                x = int(a['x'] + (b['x'] - a['x']) * k / n + 0.5) + int(r.randint(-1, 2))
                y = int(a['y'] + (b['y'] - a['y']) * k / n + 0.5) + int(r.randint(-1, 2))
                img[y:y + 3, x:x + 4] = img[y:y + 3, x:x + 4] * 0.4 + rgb('#c9ab74') * 0.6
    # trees, peaks, tombs: a loose grid, back to front, none under a pin
    spots = []
    for gy in range(12, H - 8, 13):
        for gx in range(10, W - 10, 13):
            spots.append((gy + int(r.randint(-6, 7)), gx + int(r.randint(-6, 7)), int(r.randint(0, 1000)) / 1000))
    stops = np.array([(s['x'], s['y']) for c in conts for s in c['stops']], np.float64)
    clump = noise(231, 60)
    for y, x, roll in sorted(spots):
        if not (0 <= y < H and 0 <= x < W) or f[y, x] < 14 or clump[y, x] < -0.25:
            continue
        if (((stops[:, 0] - x) ** 2 + (stops[:, 1] + 6 - y) ** 2) < 30 * 30).any():
            continue
        for share, art, p in DRESS[names[kind[y, x]]]:
            if roll < share:
                stamp(img, x, y, art, p)
                break
    # the picture darkens to its frame
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    dx, dy = (xx / W - 0.5) * 2, (yy / H - 0.5) * 2
    img = img * (1 - 0.30 * np.clip(dx * dx * dx * dx + dy * dy * dy * dy, 0, 1))[..., None]
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def reduce(img):
    """at most 255 colours: 5 bits a channel, then the most used ones and the nearest of them for the rest"""
    q = (img >> 3).astype(np.int64)
    key = (q[..., 0] << 10) | (q[..., 1] << 5) | q[..., 2]
    vals, inv, cnt = np.unique(key.ravel(), return_inverse=True, return_counts=True)
    col = np.stack([(vals >> 10) & 31, (vals >> 5) & 31, vals & 31], 1)
    order = np.lexsort((vals, -cnt))
    keep = [order[0]]
    # the brightest and most saturated ones have few pixels and matter: a colour far from the kept ones comes first
    far = ((col - col[order[0]]) ** 2).sum(1)
    weight = np.sqrt(cnt.astype(np.float64))
    for _ in range(min(255, len(vals)) - 1):
        i = int(np.argmax(np.minimum(far, 40) * weight))
        if far[i] == 0:
            break
        keep.append(i)
        far = np.minimum(far, ((col - col[i]) ** 2).sum(1))
    pal_ = col[keep]
    near = ((col[:, None, :] - pal_[None]) ** 2).sum(2).argmin(1)
    # each kept colour is the mean of the pixels it stands for
    idx = near[inv.ravel()]
    total = np.bincount(idx, minlength=len(keep))
    out = np.stack([np.bincount(idx, img[..., k].ravel().astype(np.float64), len(keep)) for k in range(3)], 1)
    out = (out / np.maximum(1, total)[:, None] + 0.5).astype(np.uint8)
    return idx.reshape(img.shape[:2]).astype(np.uint8), out


# ---------------------------------------------------------------- icons and pins
def icon_sheets():
    src = np.asarray(Image.open(SRC).convert('RGBA')).astype(np.int64)
    if src.shape != (4 * CELL, 16 * CELL, 4):
        sys.exit('gen_waymap_art: icons_src.png is not 16 x 4 cells of 48 px')
    # 48 -> 32: each pixel is a 1.5 px square of the source (weights 2 and 1), colour weighted by alpha
    h, w = src.shape[0] * 2 // 3, src.shape[1] * 2 // 3
    acc, alpha, weight = np.zeros((h, w, 3)), np.zeros((h, w)), np.zeros((h, w))
    pairs = {0: ((0, 2), (1, 1)), 1: ((1, 1), (2, 2))}
    for py in (0, 1):
        for sy, wy in pairs[py]:
            for px in (0, 1):
                for sx, wx in pairs[px]:
                    s = src[sy::3, sx::3]
                    a = s[..., 3] / 255.0 * wy * wx
                    acc[py::2, px::2] += s[..., :3] * a[..., None]
                    alpha[py::2, px::2] += a
                    weight[py::2, px::2] += wy * wx
    small = np.zeros((h, w, 4), np.uint8)
    small[..., :3] = (acc / np.maximum(alpha, 1e-9)[..., None] + 0.5).astype(np.uint8)
    small[..., 3] = (alpha / weight * 255 + 0.5).astype(np.uint8)
    small[small[..., 3] == 0] = 0
    return src.astype(np.uint8), small


def disc(size, radius, layers):
    """rings of a round plate, 4 samples a side; layers: [(inner share of the radius, dark, lit)] outside in"""
    k = 4
    yy, xx = (np.mgrid[0:size * k, 0:size * k] + 0.5) / k - size / 2
    d = np.sqrt(xx * xx + yy * yy)
    lit = np.clip(0.5 - (xx + yy) / (2.6 * radius), 0, 1)[..., None]
    out = np.zeros((size * k, size * k, 4))
    for r, dark, bright, a in layers:
        m = d <= r
        c = rgb(dark) * (1 - lit) + rgb(bright) * lit
        out[m] = np.concatenate([c, np.full(c.shape[:2] + (1,), a)], 2)[m]
    al = out[..., 3:]
    s = (out[..., :3] * al).reshape(size, k, size, k, 3).sum((1, 3))
    a = al.reshape(size, k, size, k).sum((1, 3))
    res = np.zeros((size, size, 4), np.uint8)
    res[..., :3] = (s / np.maximum(a, 1e-9)[..., None] + 0.5).astype(np.uint8)
    res[..., 3] = (a / (k * k) + 0.5).astype(np.uint8)
    res[res[..., 3] == 0] = 0
    return res


def pins():
    p = 56
    cells = [
        disc(p, 21, [(22, '#050403', '#050403', 255), (20.5, '#4a3a26', '#a08457', 255), (18.5, '#0c0a08', '#2a231d', 255)]),
        disc(p, 21, [(23, '#050403', '#050403', 255), (21.5, '#8a5a24', '#f0c878', 255), (18.5, '#16110d', '#3a2f26', 255)]),
        disc(p, 25, [(27.5, '#ec8233', '#ec8233', 90), (25.5, '#050403', '#050403', 255), (24.5, '#a86a1c', '#ffe09a', 255),
                     (21, '#3a1d0e', '#6a3416', 255)]),
        disc(p, 21, [(22, '#050403', '#050403', 255), (20.5, '#6e5320', '#e6c27a', 255), (18, '#120e0a', '#342818', 255)]),
        disc(p, 21, [(23, '#050403', '#050403', 255), (21.5, '#a86a1c', '#ffe09a', 255), (18, '#1c150e', '#46361f', 255)]),
        disc(p, 21, [(18, '#050403', '#050403', 235), (16.5, '#2f2821', '#5e5348', 235), (15, '#0c0a08', '#1a1714', 235)]),
    ]
    return np.concatenate(cells, 1)


def here():
    """a teal arrow head that points down at the zone, dark outline"""
    k, w, h = 4, 24, 20
    yy, xx = (np.mgrid[0:h * k, 0:w * k] + 0.5) / k
    def tri(m):
        return (yy >= 1 + m) & (np.abs(xx - w / 2) <= (h - 1 - m * 1.9 - yy) * 0.62)
    out = np.zeros((h * k, w * k, 4))
    out[tri(0)] = np.append(rgb('#04100f'), 255)
    a, b = np.append(rgb('#7ff0dc'), 255), np.append(rgb('#2aa696'), 255)
    out[tri(1.6) & (xx < w / 2)] = a
    out[tri(1.6) & (xx >= w / 2)] = b
    al = out[..., 3:]
    s = (out[..., :3] * al).reshape(h, k, w, k, 3).sum((1, 3))
    t = al.reshape(h, k, w, k).sum((1, 3))
    res = np.zeros((h, w, 4), np.uint8)
    res[..., :3] = (s / np.maximum(t, 1e-9)[..., None] + 0.5).astype(np.uint8)
    res[..., 3] = (t / (k * k) + 0.5).astype(np.uint8)
    return res


def sea():
    out = np.zeros((8, 8, 4), np.uint8)
    out[:] = (9, 22, 27, 255)
    return out


def data_text(conts):
    out = ['-- Generated by client/tools/gen_waymap_art.py: do not edit (python3 -I client/tools/gen_waymap_art.py).',
           '-- The world map of the waypoint window: where every zone and city of the campaign stands on',
           '-- /images/waymap/world.png and the cell of its icon (icons.png 48 px, icons32.png 32 px, 16 a row).',
           'CampaignWaymap = {', '  w = %d, h = %d, lock = %d, city = %d,' % (W, H, ICON_LOCK, ICON_CITY), '  continents = {']
    for c in conts:
        xs, ys = [s['x'] for s in c['stops']], [s['y'] for s in c['stops']]
        out.append("    { id = '%s', x = %d, y = %d, x1 = %d, y1 = %d, x2 = %d, y2 = %d }," % (
            c['id'], (min(xs) + max(xs)) // 2, max(26, min(ys) - REACH - 14), max(0, min(xs) - REACH), max(0, min(ys) - REACH),
            min(W, max(xs) + REACH), min(H, max(ys) + REACH)))
    out += ['  },', '  places = {']
    for c in conts:
        for s in c['stops']:
            out.append("    ['%s'] = { x = %d, y = %d, i = %d, c = '%s'%s }," % (
                s['id'], s['x'], s['y'], s['icon'], c['id'], ', city = true' if s['city'] else ''))
    out += ['  },', '}', 'return CampaignWaymap', '']
    return '\n'.join(out)


def build():
    with open(WORLD, encoding='utf-8') as fh:
        conts = places(json.load(fh))
    with open(WORDS, encoding='utf-8', newline='') as fh:
        cells = [int(r['cell']) for r in csv.DictReader(fh)]
    if cells != list(range(64)):
        sys.exit('gen_waymap_art: icons_words.csv has not one row for each of the 64 cells')
    big, small = icon_sheets()
    return conts, {'world.png': reduce(draw_world(conts)), 'icons.png': big, 'icons32.png': small, 'pins.png': pins(),
                   'here.png': here(), 'sea.png': sea()}, data_text(conts)


def main(argv):
    conts, pics, text = build()
    if '--check' in argv:
        bad = []
        for name, want in pics.items():
            path = os.path.join(OUT, name)
            if not os.path.exists(path):
                bad.append(name + ': missing')
                continue
            if isinstance(want, tuple):
                got, exp = np.asarray(Image.open(path).convert('RGB')), want[1][want[0]]
            else:
                got, exp = np.asarray(Image.open(path).convert('RGBA')), want
            if got.shape != exp.shape or (got != exp).any():
                bad.append(name + ': not what the script draws')
        extra = set(os.listdir(OUT)) - set(pics) if os.path.isdir(OUT) else set()
        bad += [n + ': not drawn by the script' for n in sorted(extra)]
        if not os.path.exists(DATA) or open(DATA, encoding='utf-8').read() != text:
            bad.append('waymap_data.lua: out of date')
        if bad:
            print('gen_waymap_art: run python3 -I client/tools/gen_waymap_art.py\n  ' + '\n  '.join(bad))
            return 1
        print('gen_waymap_art: %d places on %d continents, up to date' % (sum(len(c['stops']) for c in conts), len(conts)))
        return 0
    os.makedirs(OUT, exist_ok=True)
    for name, pic in pics.items():
        path = os.path.join(OUT, name)
        if isinstance(pic, tuple):
            im = Image.fromarray(pic[0], 'P')
            im.putpalette(pic[1].tobytes())
        else:
            im = Image.fromarray(pic, 'RGBA')
        im.save(path, optimize=True)
        print('wrote', os.path.relpath(path, ROOT), os.path.getsize(path))
    with open(DATA, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
