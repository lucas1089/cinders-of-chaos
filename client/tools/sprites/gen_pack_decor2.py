#!/usr/bin/env python3
"""The undead and cursed land decoration of two purchased 16 px tile packs as client items of pair 111 (O911; client/MANIFEST.md
"Pair 111", server/README.md "Undead and cursed decor of pair 111 (O911)").

    python3 -I gen_pack_decor2.py table --src DIR ... [--write]       # the table art_import/pack_decor2.csv and pack_decor2.sums
    python3 -I gen_pack_decor2.py check [--src DIR ...]               # CI, no pack: table rules, names, sums, ids file; with
                                                                      #   --src also every picture against the packs
    python3 -I gen_pack_decor2.py ids [--check]                       # -> server/data/lib/chaos_pack_decor2_ids.lua
    python3 -I gen_pack_decor2.py build DAT SPR OUT --src DIR ... [--expect-md5 MD5]   # a pair whose items end at 46892
                                                                      #   (pair 110, or pair 110 with the O911 smoke effects)
    python3 -I gen_pack_decor2.py live DAT SPR                        # the pair holds every row at its id, pixel for pixel;
                                                                      #   pending while client_pair.PAIR_ASSETS < 111
    python3 -I gen_pack_decor2.py sheet OUT.png --src DIR ...         # contact sheet of every piece at 1x and 2x (never committed)

Owner 2026-12-07 (O911): the undead land and the cursed land tile packs of one vendor (docs/CREDITS.md names it; this file does
not). Licence: use and edits in a commercial game allowed; the source files may not be passed on, shipped so a player can save
the art, or used with any AI. So no picture of the packs is committed or sent to any service, nothing of them feeds a style or
rule learner, and the script names every source by `src`, the first 12 hex of the sha256 of its file (no file or pack name).
Read by this local script only; nothing in the packs is run. The shipped client carries the art in the encrypted pair (O827,
O904).

The packs draw on a 16 px grid at one art pixel per pixel. The game tile is 32 px and nothing is resampled
(docs/SPRITE_STYLE.md "Draw at 1:1"): a piece keeps its own pixels on the smallest canvas of whole tiles that holds it.

Pieces (DECOR): one picture file of the packs' separate objects (the first of their three shadow tints), trimmed to its
opaque pixels; or an animated object of the undead pack's animated object sheet: the rows `band` (y0, y1) of the sheet, six
frames side by side ANIM_STRIDE px apart, ANIM_MS ms a phase (the pack's own timing, 150 ms: the bar's 100 ms is one row
off, inside ALLOW), trimmed to the opaque union of the
frames. The canvas is the smallest w x h tiles that hold the art, centred, standing 1 px over the bottom (the dat draws a large
item up and left of its tile). A piece wider or taller than MAX_TILES tiles is split into parts of at most MAX_TILES a side
(split()): part a, b, ... each its own item, `ox`, `oy` the tile offset of the part's tile from the whole piece's tile (the
bottom-right one; 0 or less), so a mapper lays them side by side. Kinds: solid (notwalkable, blockpath: skeletons, trees,
gravestones, ruins, rocks, pods), flat (walkable: small bones, thorns, roots, low plants). A glowing piece carries a light
(level, colour of the 216 colour cube). An animated piece is a synchronised loop of its frames; its items.otb node has
FLAG_ANIMATION.

Every picture, in order: alpha cut at 128 (0 / 255, no colour under a clear pixel; the packs' soft shadows go); the colours of a
piece in LIFT scaled up (the great weeping oak: x1.2, else it stays under the bar's luma_p95); a picture lit from
the right (craft_check lit_x above its kind's band) is mirrored; one above the band's sat_mean is pulled toward its luma
(gen_loot_icons.desaturate); then the O887 craft rules by code (craft_fix.py), the first of FORMS whose result passes
craft_check with at most ALLOW rows off (full = tone, outline, despeck, clumps; soft = tone, despeck, clumps; light = tone,
despeck; bare = despeck). The frames of an animated piece go through every step side by side, so they stay one look. A piece
no form brings inside the bar is left out (an `out` row with the rows off).

Not taken: the cursed land ground (a raised plateau whose edges are root cliffs, not a flat ground with an edge patch: it gives
no set of the planner's 12 border pieces, ChaosAreaGenCore.borderPieces), the water coasts, the bridges, the undead ground
rocks (no flat ground), the second and third shadow tints of every object; the undead pack draws no iron fence.

Ids: client 46893.. after the 46,892 items of pair 110 (the O910 pack tiles end at 46892), server id = client id + 4000. Server
step server/tools/install_pack_decor2.py (install_all step `packdecor2`, behind client_pair.PAIR_PACK_DECOR2 = 111). Needs numpy
and Pillow (the fx venv of CI).
"""
import csv
import glob
import hashlib
import io
import os
import shutil
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

TABLE = os.path.join(HERE, 'art_import', 'pack_decor2.csv')
SUMS = os.path.join(HERE, 'art_import', 'pack_decor2.sums')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_pack_decor2_ids.lua')

PAIR = 111                                           # client_pair.PAIR_PACK_DECOR2
EXPECT_ITEMS = 46892                                 # the last item of pair 110 (the O910 pack tiles end at 46892)
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL = 32
ALLOW = 3
MAX_TILES = 4
ANIM_STRIDE, ANIM_FRAMES, ANIM_MS = 112, 6, 150
FORMS = ('full', 'soft', 'light', 'bare')
KINDS = ('solid', 'flat')
FAMILIES = ('undead', 'cursed')
SOLID, MISSILE, PATH, ANIM = 1, 2, 4, 1 << 24
GREEN = 104                                          # a sickly green of the 216 colour cube (r 2, g 5, b 2)
COLUMNS = ('n', 'key', 'kind', 'family', 'part', 'ox', 'oy', 'client_id', 'server_id', 'name', 'name_pt', 'w', 'h', 'phases',
           'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'light_level', 'light_color', 'src', 'band', 'lift', 'mirror',
           'desat', 'form', 'rows_off')
OUT_COLUMNS = ('key', 'src', 'why')

# the colours of a piece scaled by LIFT[key] / 100 before the craft (the great weeping oak is darker than the bar's luma_p95)
LIFT = {'weeping_dead_oak': 120}
U_ANIM = 'b87c53b01f7d'                              # the undead pack's animated object sheet
# (key, English, pt-BR, family, kind, src, band (y0, y1) of the animated sheet or None, light (level, colour) or None)
DECOR = [
    # the undead land: the great dead
    ('bone_colossus', 'crowned bone colossus', 'colosso de ossos coroado', 'undead', 'solid', 'fc8dc5cf4211', None, None),
    ('skull_heap', 'heap of skulls', 'monte de crânios', 'undead', 'solid', '20297440aae6', None, None),
    ('gaping_skull_rock', 'gaping skull rock', 'rocha de crânio escancarado', 'undead', 'solid', '817576a6cbd3', None, None),
    ('tall_ribcage', 'tall ribcage', 'caixa torácica alta', 'undead', 'solid', '1e7d2e03abf0', None, None),
    ('broken_ribcage', 'broken ribcage', 'caixa torácica partida', 'undead', 'solid', '85aaa6c92ecf', None, None),
    ('horned_beast_skull', 'horned beast skull', 'crânio de fera chifruda', 'undead', 'solid', '9902f3a5184a', None, None),
    ('beaked_remains', 'beaked remains', 'restos de bico', 'undead', 'solid', '9c4b897daf54', None, None),
    ('bone_tangle', 'bone tangle', 'emaranhado de ossos', 'undead', 'flat', 'e88ab704f047', None, None),
    ('bent_femur', 'bent femur', 'fêmur torto', 'undead', 'flat', '7884618b49e0', None, None),
    ('long_bone', 'long bone', 'osso comprido', 'undead', 'flat', '495abb37ce68', None, None),
    ('curved_tusk', 'bleached curved tusk', 'presa curva', 'undead', 'flat', '00b4f7a1e236', None, None),
    ('rib_claws', 'rib claws', 'garras de costela', 'undead', 'flat', '1a8e2291063b', None, None),
    ('skull_trio', 'three skulls', 'três crânios', 'undead', 'flat', '112dee5c4910', None, None),
    ('bird_skull', 'bird skull', 'crânio de ave', 'undead', 'flat', 'cf560a395393', None, None),
    ('scattered_spine', 'scattered spine', 'espinha espalhada', 'undead', 'flat', 'c7de2a26aae9', None, None),
    # hands from the grave
    ('grave_hand_flesh', 'rotting grave hand', 'mão podre da cova', 'undead', 'solid', 'fc942a94a21b', None, None),
    ('grave_hand_frost', 'frostbitten grave hand', 'mão gelada da cova', 'undead', 'solid', 'ea2463497123', None, None),
    ('grave_hand_ghoul', 'ghoul grave hand', 'mão de carniçal da cova', 'undead', 'solid', '101ea55e8821', None, None),
    ('grave_hand_bone', 'bony grave hand', 'mão ossuda da cova', 'undead', 'solid', 'fd85afc86305', None, None),
    # gravestones
    ('grave_rounded', 'rounded gravestone', 'lápide arredondada', 'undead', 'solid', '30d458bcf699', None, None),
    ('grave_leaning', 'leaning gravestone', 'lápide inclinada', 'undead', 'solid', 'ce870098777f', None, None),
    ('grave_toppled', 'toppled gravestone', 'lápide tombada', 'undead', 'solid', 'e1bce065d746', None, None),
    ('grave_slab', 'grave slab', 'laje de túmulo', 'undead', 'solid', 'c3f05423a5a1', None, None),
    ('grave_cracked', 'cracked gravestone', 'lápide rachada', 'undead', 'solid', '4e1ef800bc48', None, None),
    ('grave_pointed', 'pointed gravestone', 'lápide pontuda', 'undead', 'solid', '070c38281149', None, None),
    ('grave_tall', 'tall gravestone', 'lápide alta', 'undead', 'solid', 'c2913fea0177', None, None),
    ('grave_sunken', 'sunken gravestone', 'lápide afundada', 'undead', 'solid', 'b3ee40cef501', None, None),
    # ruins
    ('ruined_colonnade', 'ruined colonnade', 'colunata arruinada', 'undead', 'solid', 'f6e85e55b86b', None, None),
    ('ruined_arch', 'ruined stone arch', 'arco de pedra arruinado', 'undead', 'solid', '26c4565f8c00', None, None),
    ('broken_pillars', 'broken pillars', 'pilares partidos', 'undead', 'solid', '074a2152b19b', None, None),
    ('fallen_wall', 'fallen wall', 'muro caído', 'undead', 'solid', '176f3acfa969', None, None),
    ('dark_rubble', 'ashen rubble', 'entulho escuro', 'undead', 'flat', 'c18830ce9b4f', None, None),
    # the dead wood
    ('pale_thorn_tree', 'pale thorn tree', 'árvore pálida de espinhos', 'undead', 'solid', '2b5eaf8be9b5', None, None),
    ('pale_thorn_sapling', 'pale thorn sapling', 'muda pálida de espinhos', 'undead', 'solid', '67c9c65afe0c', None, None),
    ('pale_thorn_stump', 'pale thorn stump', 'toco pálido de espinhos', 'undead', 'solid', '8100372e024e', None, None),
    ('withered_tree', 'withered tree', 'árvore murcha', 'undead', 'solid', '4d0e59e03c41', None, None),
    ('withered_shrub', 'withered shrub', 'arbusto murcho', 'undead', 'solid', '010865061860', None, None),
    ('withered_sprig', 'withered sprig', 'raminho murcho', 'undead', 'solid', '0b905406d455', None, None),
    ('rotten_log', 'rotten log', 'tronco podre', 'undead', 'solid', '0819386f2b54', None, None),
    ('grave_stump', 'grave stump', 'toco do cemitério', 'undead', 'solid', 'fa957801a042', None, None),
    ('bone_boulder', 'bone boulder', 'pedregulho de osso', 'undead', 'solid', 'b92e70e2fd08', None, None),
    ('bone_rocks', 'bone rocks', 'rochas de osso', 'undead', 'solid', '4eca7cff35de', None, None),
    ('bone_stone', 'bone stone', 'pedra de osso', 'undead', 'solid', 'e55db09def35', None, None),
    ('blood_brambles', 'blood brambles', 'sarças de sangue', 'undead', 'flat', 'a3afe669e995', None, None),
    ('blood_thorns', 'blood thorns', 'espinhos de sangue', 'undead', 'flat', 'd99d21bedb02', None, None),
    ('thorn_tuft', 'thorn tuft', 'tufo de espinhos', 'undead', 'flat', '05e99b802384', None, None),
    ('dry_tumbleweed', 'dry tumbleweed', 'capim seco', 'undead', 'flat', '0898e414cfb5', None, None),
    ('grave_fern', 'grave fern', 'samambaia do cemitério', 'undead', 'flat', '345ea65bbb1e', None, None),
    # the animated dead
    ('weeping_dead_oak', 'weeping dead oak', 'carvalho morto chorão', 'undead', 'solid', U_ANIM, (18, 142), (1, GREEN)),
    ('weeping_dead_tree', 'weeping dead tree', 'árvore morta chorona', 'undead', 'solid', U_ANIM, (148, 237), (1, GREEN)),
    ('weeping_dead_sapling', 'weeping dead sapling', 'muda morta chorona', 'undead', 'solid', U_ANIM, (246, 302), None),
    ('lich_throne_gate', 'lich throne gate', 'portal do trono do lich', 'undead', 'solid', U_ANIM, (316, 416), (3, GREEN)),
    ('soulfire_shrine', 'soulfire shrine', 'santuário de fogo das almas', 'undead', 'solid', U_ANIM, (421, 522), (3, GREEN)),
    ('lich_totem', 'lich totem', 'totem do lich', 'undead', 'solid', U_ANIM, (534, 605), (2, GREEN)),
    # the cursed land
    ('root_eye', 'great root eye', 'grande olho de raízes', 'cursed', 'solid', 'fd3d0c3fb379', None, None),
    ('fanged_maw_wall', 'fanged maw wall', 'muro de bocarra', 'cursed', 'solid', 'ff6de97be12c', None, None),
    ('tentacle_tree', 'tentacle tree', 'árvore de tentáculos', 'cursed', 'solid', '2aa7e126042b', None, None),
    ('tentacle_bush', 'tentacle bush', 'arbusto de tentáculos', 'cursed', 'solid', 'a08479be38e6', None, None),
    ('tentacle_sprout', 'tentacle sprout', 'broto de tentáculos', 'cursed', 'solid', '66c3646b67f3', None, None),
    ('vein_roots', 'vein roots', 'raízes de veias', 'cursed', 'flat', 'cae44cd2f363', None, None),
    ('vein_tangle', 'vein tangle', 'emaranhado de veias', 'cursed', 'flat', '24bc9384059b', None, None),
    ('pustule_mound', 'pustule mound', 'monte de pústulas', 'cursed', 'solid', '70bdfad55141', None, None),
    ('pustule_cluster', 'pustule cluster', 'tufo de pústulas', 'cursed', 'flat', 'a2547c552948', None, None),
    ('watching_flesh_rock', 'watching flesh rock', 'rocha de carne vigilante', 'cursed', 'solid', '33b50a7a50ce', None, None),
    ('watching_flesh_stone', 'watching flesh stone', 'pedra de carne vigilante', 'cursed', 'solid', '8c91fc5a7a4f', None, None),
    ('veined_crag', 'veined crag', 'penhasco venoso', 'cursed', 'solid', '6535ac8ec201', None, None),
    ('veined_rock', 'veined rock', 'rocha venosa', 'cursed', 'solid', '977a5953e6d2', None, None),
    ('veined_stone', 'veined stone', 'pedra venosa', 'cursed', 'solid', '30a8dbfdd51b', None, None),
    ('spined_husk', 'spined husk', 'casca espinhosa', 'cursed', 'solid', 'e53d288d9555', None, None),
    ('flesh_boulder', 'flesh boulder', 'pedregulho de carne', 'cursed', 'solid', '44bbdbb89d5f', None, None),
    ('womb_pods', 'womb pods', 'casulos-útero', 'cursed', 'solid', 'd78248e800fb', None, None),
    ('womb_pod', 'womb pod', 'casulo-útero', 'cursed', 'solid', '473387f1d13f', None, None),
    ('heart_bloom', 'heart bloom', 'flor-coração', 'cursed', 'solid', 'a185576e7672', None, None),
    ('heart_bud', 'heart bud', 'botão-coração', 'cursed', 'solid', 'd7ccd07fbf96', None, None),
    ('heart_sprout', 'heart sprout', 'broto-coração', 'cursed', 'flat', '05e7d696636e', None, None),
    ('fanged_frond', 'fanged frond', 'fronde dentada', 'cursed', 'solid', 'acfbb2aadd1b', None, None),
    ('fanged_shoot', 'fanged shoot', 'rebento dentado', 'cursed', 'solid', '700f4da3ea3f', None, None),
    ('fanged_sprig', 'fanged sprig', 'raminho dentado', 'cursed', 'solid', '26c91a8ee094', None, None),
    ('coral_flesh', 'flesh coral', 'coral de carne', 'cursed', 'flat', 'd61ce8d18545', None, None),
    ('eye_stalk', 'eye stalk', 'talo de olho', 'cursed', 'solid', 'cc2543da6b43', None, None),
    ('eye_stem', 'eye stem', 'haste de olho', 'cursed', 'solid', '054d4f544e27', None, None),
    ('eye_bud', 'eye bud', 'botão de olho', 'cursed', 'flat', '462b40bb8f9b', None, None),
    ('many_eyed_pod', 'many-eyed pod', 'vagem de muitos olhos', 'cursed', 'solid', '65c29b75f575', None, None),
    ('many_eyed_stalk', 'many-eyed stalk', 'talo de muitos olhos', 'cursed', 'solid', '130f09b6ad62', None, None),
    ('many_eyed_bud', 'many-eyed bud', 'botão de muitos olhos', 'cursed', 'flat', 'b601e19afe19', None, None),
    ('gazing_thornweed', 'gazing thornweed', 'erva-espinho vigilante', 'cursed', 'solid', 'f46e447812a7', None, None),
    ('gazing_thornbush', 'gazing thornbush', 'arbusto-espinho vigilante', 'cursed', 'solid', '805b57ccf9f2', None, None),
    ('gazing_thornshoot', 'gazing thornshoot', 'rebento-espinho vigilante', 'cursed', 'flat', '1d9f100afa25', None, None),
    ('veined_ruin', 'veined ruin', 'ruína venosa', 'cursed', 'solid', 'b5464f823deb', None, None),
    ('veined_ruin_corner', 'veined ruin corner', 'canto de ruína venosa', 'cursed', 'solid', '8bb6ee94ae6d', None, None),
    ('gnawed_bones', 'gnawed bones', 'ossos roídos', 'cursed', 'flat', '159f1ed521a5', None, None),
    ('cursed_horn', 'cursed horn', 'chifre maldito', 'cursed', 'flat', 'b1531698734d', None, None),
    ('flesh_spines', 'flesh spines', 'espinhos de carne', 'cursed', 'flat', '71339345cd23', None, None),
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


def cut_frames(frames):
    """the frames (hard alpha) trimmed to the opaque union of all of them, one box for all"""
    fr = [prepare(f) for f in frames]
    m = np.zeros(fr[0].shape[:2], bool)
    for f in fr:
        m |= f[..., 3] > 0
    ys, xs = np.nonzero(m)
    if not len(ys):
        raise PackError('an empty picture')
    return [f[ys.min():ys.max() + 1, xs.min():xs.max() + 1] for f in fr]


def lifted(frames, pct):
    if pct == 100:
        return frames
    out = []
    for f in frames:
        a = np.array(f, np.float64)
        a[..., :3] = np.clip(np.rint(a[..., :3] * pct / 100.0), 0, 255)
        a = a.astype(np.uint8)
        a[a[..., 3] == 0] = 0
        out.append(a)
    return out


def canvas_of(frames):
    """the smallest w x h tiles that hold the art, centred, standing 1 px over the bottom; -> (canvases, W, H)"""
    h, w = frames[0].shape[:2]
    W, H = max(1, -(-w // CELL)), max(1, -(-(h + 1) // CELL))
    x0, y0 = (W * CELL - w) // 2, H * CELL - 1 - h
    out = []
    for f in frames:
        c = np.zeros((H * CELL, W * CELL, 4), np.uint8)
        c[y0:y0 + h, x0:x0 + w] = f
        out.append(c)
    return out, W, H


def strip(frames):
    return np.concatenate(frames, axis=1)


def unstrip(a, n):
    w = a.shape[1] // n
    return [np.ascontiguousarray(a[:, k * w:(k + 1) * w]) for k in range(n)]


def spans(n, most=MAX_TILES):
    """n tiles in ceil(n / most) runs as even as can be, the larger first: [(start, end)]"""
    k = -(-n // most)
    out, s = [], 0
    for i in range(k):
        size = n // k + (1 if i < n % k else 0)
        out.append((s, s + size))
        s += size
    return out


def split(frames, W, H):
    """[(part letter, ox, oy, w, h, frames)] of a W x H canvas cut into parts of at most MAX_TILES a side; a part with no art
    is dropped. One part (letter '') when the piece fits"""
    if W <= MAX_TILES and H <= MAX_TILES:
        return [('', 0, 0, W, H, frames)]
    out = []
    for r0, r1 in spans(H):
        for c0, c1 in spans(W):
            fr = [np.ascontiguousarray(f[r0 * CELL:r1 * CELL, c0 * CELL:c1 * CELL]) for f in frames]
            if any((f[..., 3] > 0).any() for f in fr):
                out.append(('abcdefghij'[len(out)], c1 - W, r1 - H, c1 - c0, r1 - r0, fr))
    return out


# -------------------------------------------------------------------------------------------------------- craft
def form(a, name):
    import craft_fix as F
    if name == 'full':
        return F.clumps(F.despeck(F.outline(F.tone(a))))
    if name == 'soft':
        return F.clumps(F.despeck(F.tone(a)))
    if name == 'light':
        return F.despeck(F.tone(a))
    return F.despeck(a)


def band_of(a, kind, bar):
    import craft_check as cc
    res = cc.frame_metrics(a)
    if res is None:
        return None, None
    k = bar['kinds'][kind]
    return res, k.get('styles', {}).get(cc.style_of(res), {}).get('check') or k['check']


def pre_craft(frames, kind, bar):
    """(frames, mirror, desat): the mirror and saturation steps of the docstring, decided on the first frame and done on all"""
    import gen_loot_icons as L
    res, band = band_of(frames[0], kind, bar)
    if res is None:
        return frames, 0, 0
    mirror = int(res.get('lit_x') is not None and band.get('lit_x', {}).get('hi') is not None
                 and res['lit_x'] > band['lit_x']['hi'])
    if mirror:
        frames = [np.ascontiguousarray(f[:, ::-1]) for f in frames]
    top = band.get('sat_mean', {}).get('hi')
    desat = 0
    if top is not None:
        s, desat = L.desaturate(strip(frames), top)
        frames = unstrip(s, len(frames))
    return frames, mirror, desat


def rows_off(frames, kind, bar):
    import craft_fix as F
    return len(F.rows_off(frames, kind, bar, ms=ANIM_MS if len(frames) > 1 else None))


def craft(frames, kind, bar):
    """-> (frames, mirror, desat, form or '', rows off)"""
    frames, mirror, desat = pre_craft(frames, kind, bar)
    best = None
    for f in FORMS:
        b = unstrip(form(strip(frames), f), len(frames))
        off = rows_off(b, kind, bar)
        if best is None or off < best[2]:
            best = (b, f, off)
        if off <= ALLOW:
            return b, mirror, desat, f, off
    return best[0], mirror, desat, '', best[2]


def craft_kind(w, h, phases):
    import craft_fix as F
    return F.kind_of('decor', 'decor', w, h, phases)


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


def frames_of(sheet, band):
    """the frames of a piece: the whole picture, or the six frames of an animated sheet's band"""
    if band is None:
        return [sheet]
    y0, y1 = band
    if y1 > sheet.shape[0] or sheet.shape[1] < ANIM_STRIDE * ANIM_FRAMES:
        raise PackError('the band %s is off the animated sheet' % (band,))
    return [sheet[y0:y1, k * ANIM_STRIDE:(k + 1) * ANIM_STRIDE] for k in range(ANIM_FRAMES)]


def minimap_of(a):
    """the 216 colour cube index of the mean opaque colour"""
    m = a[..., 3] > 0
    if not m.any():
        return 0
    r, g, b = (int(round(v / 51.0)) for v in a[m][:, :3].mean(0))
    return r * 36 + g * 6 + b


def dat_flags(kind, light=None, minimap=None):
    out = ['notwalkable', 'notmoveable', 'blockpath'] if kind == 'solid' else ['notmoveable']
    if light:
        out.append('light:%d:%d' % tuple(light))
    if minimap is not None:
        out.append('minimap:%d' % minimap)
    return ' '.join(out)


def otb_of(kind, flags_text, phases=1):
    toks = {t.split(':')[0] for t in flags_text.split()}
    f = 0
    if 'notwalkable' in toks:
        f |= SOLID
    if 'blockpath' in toks:
        f |= PATH
    if 'blockmissile' in toks:
        f |= MISSILE
    if phases > 1:
        f |= ANIM
    return 0, f, 0


def collect(srcs, log=None):
    """(rows, outs, {key: [frames]}) of every chosen piece, in table order"""
    import craft_check as cc
    bar = cc.load_bar()
    found = scan(srcs)
    cache = {}
    rows, outs, drawn = [], [], {}
    for key, en, pt, fam, kind, src, band, light in DECOR:
        lift = LIFT.get(key, 100)
        frames, W, H = canvas_of(lifted(cut_frames(frames_of(sheet_of(found, src, cache), band)), lift))
        ck = craft_kind(W, H, len(frames))
        pics, mirror, desat, f, off = craft(frames, ck, bar)
        if not f:
            outs.append(dict(key=key, src=src, why='craft %d rows off' % off))
            continue
        parts = split(pics, W, H)
        for letter, ox, oy, w, h, fr in parts:
            mm = minimap_of(fr[0]) if kind == 'solid' else None
            k = key + ('_' + letter if letter else '')
            rows.append(dict(key=k, kind=kind, family=fam, part=letter, ox=ox, oy=oy,
                             name=en + (' (part %s)' % letter if letter else ''),
                             name_pt=pt + (' (parte %s)' % letter if letter else ''), w=w, h=h, phases=len(fr),
                             ms=ANIM_MS if len(fr) > 1 else 0, flags=dat_flags(kind, light, mm),
                             light_level=light[0] if light else 0, light_color=light[1] if light else 0, src=src,
                             band='%d-%d' % band if band else '', lift=lift, mirror=mirror, desat=desat, form=f, rows_off=off))
            drawn[k] = fr
    for i, r in enumerate(rows):
        r['n'] = i + 1
        r['client_id'] = FIRST + i
        r['server_id'] = FIRST + i + SERVER_OFFSET
        r['otb_group'], r['otb_flags'], r['top_order'] = otb_of(r['kind'], r['flags'], r['phases'])
    if log:
        log('pack decor 2: %d items (%d undead, %d cursed, %d animated), %d out' % (
            len(rows), sum(1 for r in rows if r['family'] == 'undead'), sum(1 for r in rows if r['family'] == 'cursed'),
            sum(1 for r in rows if r['phases'] > 1), len(outs)))
    return rows, outs, drawn


# -------------------------------------------------------------------------------------------------------- the table
INT_COLS = ('n', 'ox', 'oy', 'client_id', 'server_id', 'w', 'h', 'phases', 'ms', 'otb_group', 'otb_flags', 'top_order',
            'light_level', 'light_color', 'lift', 'mirror', 'desat', 'rows_off')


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


def strip_digest(frames):
    return digest(strip(frames))


def sums_text(rows, drawn):
    head = ('# undead and cursed decor of pair %d (O911, gen_pack_decor2.py table --write): sha256 of the phases side by side '
            'as imported (gen_pack_decor2.strip_digest)\n' % PAIR)
    return head + ''.join('%s  %s\n' % (strip_digest(drawn[r['key']]), r['key']) for r in rows)


def table_errors(rows, outs=()):
    bad = []
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    if [r['client_id'] for r in rows] != list(range(FIRST, FIRST + len(rows))):
        bad.append('client ids are not %d.. in order' % FIRST)
    out_keys = [o['key'] for o in outs]
    want = [d[0] for d in DECOR if d[0] not in out_keys]
    have = []
    for r in rows:
        base = r['key'][:-2] if r['part'] else r['key']
        if not have or have[-1] != base:
            have.append(base)
    if have != want:
        bad.append('the rows are not the choice of the script in its order (minus the out rows)')
    names = [r['name'].lower() for r in rows]
    if len(set(names)) != len(names) or len({r['name_pt'] for r in rows}) != len(rows):
        bad.append('a name or a pt-BR name repeats')
    if len({r['key'] for r in rows}) != len(rows):
        bad.append('a key repeats')
    for r in rows:
        k = r['key']
        if r['server_id'] != r['client_id'] + SERVER_OFFSET:
            bad.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if r['kind'] not in KINDS or r['family'] not in FAMILIES:
            bad.append('%s: kind %r, family %r' % (k, r['kind'], r['family']))
            continue
        if r['name'] != r['name'].lower() or not r['name_pt'] or '"' in r['name'] + r['name_pt']:
            bad.append('%s: a lower case English name and a pt-BR name' % k)
        nm = [t.split(':')[0] for t in r['flags'].split()]
        if ('notwalkable' in nm) != (r['kind'] == 'solid') or (r['kind'] == 'solid' and 'blockpath' not in nm):
            bad.append('%s: only solid decor blocks (notwalkable, blockpath)' % k)
        if otb_of(r['kind'], r['flags'], r['phases']) != (r['otb_group'], r['otb_flags'], r['top_order']):
            bad.append('%s: otb group, flags and top order do not follow the kind' % k)
        lt = [t for t in r['flags'].split() if t.startswith('light:')]
        if (lt[0] if lt else '') != ('light:%d:%d' % (r['light_level'], r['light_color']) if r['light_level'] else ''):
            bad.append('%s: the light columns are the light flag' % k)
        if not (1 <= r['w'] <= MAX_TILES and 1 <= r['h'] <= MAX_TILES):
            bad.append('%s: size %dx%d' % (k, r['w'], r['h']))
        if r['part'] == '' and (r['ox'], r['oy']) != (0, 0):
            bad.append('%s: a whole piece sits on its tile' % k)
        if not (-8 <= r['ox'] <= 0 and -8 <= r['oy'] <= 0) or (r['part'] and not k.endswith('_' + r['part'])):
            bad.append('%s: part offset' % k)
        if not (len(r['src']) == 12 and all(ch in '0123456789abcdef' for ch in r['src'])):
            bad.append('%s: src %r (12 hex of the sha256 of a file)' % (k, r['src']))
        if (r['phases'] > 1) != bool(r['band']) or r['phases'] not in (1, ANIM_FRAMES) or \
                r['ms'] != (ANIM_MS if r['phases'] > 1 else 0):
            bad.append('%s: phases, ms and band' % k)
        if r['lift'] != LIFT.get(r['key'][:-2] if r['part'] else r['key'], 100):
            bad.append('%s: lift %d is not the script\'s' % (k, r['lift']))
        if r['form'] not in FORMS or r['mirror'] not in (0, 1) or r['desat'] not in (0, 1):
            bad.append('%s: form %r' % (k, r['form']))
        if r['rows_off'] > ALLOW:
            bad.append('%s: %d rows off (at most %d)' % (k, r['rows_off'], ALLOW))
    for o in outs:
        if not o['why'].startswith('craft'):
            bad.append('%s: an out row has its reason' % o['key'])
    return bad


# -------------------------------------------------------------------------------------------------------- ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_pack_decor2.py ids from client/tools/sprites/art_import/pack_decor2.csv. Do not edit.',
             '-- The undead and cursed land decoration of client pair %d (O911): key -> server id (client id + 4000), kind' % PAIR,
             '-- (solid, flat), family (undead, cursed), part and ox / oy (a piece split into parts: lay part P at the whole',
             '-- piece\'s tile + ox, oy), w x h tiles, walk (false: it blocks its tile), lit, phases (an animated loop), the English',
             '-- name and its pt-BR name. The items exist in items.otb / items.xml only from chaosClientPair %d (install step' % PAIR,
             '-- `packdecor2`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % rows[0]['server_id'], 'M.last = %d' % rows[-1]['server_id'], '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % r['server_id'], 'kind = "%s"' % r['kind'], 'family = "%s"' % r['family']]
        if r['part']:
            parts += ['part = "%s"' % r['part'], 'ox = %d' % r['ox'], 'oy = %d' % r['oy']]
        parts += ['w = %d' % r['w'], 'h = %d' % r['h']]
        if r['kind'] == 'solid':
            parts.append('walk = false')
        if r['light_level']:
            parts.append('lit = true')
        if r['phases'] > 1:
            parts.append('phases = %d' % r['phases'])
        parts += ['name = %s' % lua_str(r['name']), 'namePt = %s' % lua_str(r['name_pt'])]
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


# -------------------------------------------------------------------------------------------------------- check
# the vendor's name and words of the packs' titles, split so this file does not name them (docs/CREDITS.md does)
PACK_WORDS = ('craft' + 'pix', 'undead' + ' tileset', 'cursed' + ' land tileset', 'top-down' + ' tileset',
              'top down' + ' tileset', 'objects' + '_separ')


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
            bad.append('%s is stale (run gen_pack_decor2.py ids)' % os.path.basename(ids))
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
            bad.append('the table is not the table of the packs (run gen_pack_decor2.py table --src ... --write)')
        for r in want:
            if have.get(r['key']) != strip_digest(drawn[r['key']]):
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
    """{key: frames} rebuilt from the packs, each held to the sums"""
    want, _outs, drawn = collect(srcs)
    if [r['key'] for r in want] != [r['key'] for r in rows]:
        raise PackError('the packs give other rows than the table (run table --src ... --write)')
    for r in rows:
        if strip_digest(drawn[r['key']]) != sums.get(r['key']):
            raise PackError('%s: the pack picture differs from the table / sums' % r['key'])
    return drawn


def things_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'name', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'mode', 'server_id',
                'extra'])
    for r in rows:
        extra = 'family=%s' % r['family'] + ('|ms=%d' % r['ms'] if r['phases'] > 1 else '')
        w.writerow([r['key'], 'item', 'decor', r['name'], 'packdecor2/%s' % r['key'], 0, 0, r['w'], r['h'], 1, r['phases'],
                    r['flags'], 'new', '', extra])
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
        raise SystemExit('refused: the input has %d items, want %d (pair 110)' % (ours['item'][-1].id, expect))
    drawn = pictures(rows, srcs, read_sums(sums))
    work = tempfile.mkdtemp(prefix='pack_decor2_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'packdecor2'))
        for r in rows:
            Image.fromarray(strip(drawn[r['key']]), 'RGBA').save(os.path.join(work, 'packdecor2', r['key'] + '.png'))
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
    log('pack decor 2: %d items %d..%d appended%s' % (len(rows), FIRST, FIRST + len(rows) - 1,
                                                      '' if not probs else '; live check FAILS'))
    return 1 if probs else 0


def pair_frames(s, g, w, h, phases):
    from import_donor_things import sprite_index
    out = []
    for ph in range(phases):
        img = np.zeros((h * CELL, w * CELL, 4), np.uint8)
        for hh in range(h):
            for ww in range(w):
                sid = g['sprites'][sprite_index(g, 0, 0, 0, 0, ph, ww, hh)]
                if sid:
                    y0, x0 = (h - 1 - hh) * CELL, (w - 1 - ww) * CELL
                    img[y0:y0 + CELL, x0:x0 + CELL] = s.sprite(sid)
        img[img[..., 3] == 0] = 0
        out.append(img)
    return out


def live(dat, spr, table=TABLE, sums=SUMS, pending_ok=None):
    """(problems, pending): every row's item at its id with its size, phases, timing, flags and the pictures of the sums; a pair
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
        return ['the pair ends at item %d: the undead and cursed decor (%d..) is not in it' % (last, rows[0]['client_id'])], []
    bad = []
    for r in rows:
        cid = r['client_id']
        t = items.get(cid)
        if t is None:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        g = t.groups[0]
        if (len(t.groups), g['w'], g['h'], g['layers'], g['px'], g['py'], g['phases']) != (1, r['w'], r['h'], 1, 1, 1,
                                                                                            r['phases']):
            bad.append('%s: item %d is not one %dx%d picture of %d phases' % (r['key'], cid, r['w'], r['h'], r['phases']))
            continue
        if r['phases'] > 1:
            anim = g.get('anim')
            durs = tuple(anim[1]) if anim else ()
            if not durs or set(durs) != {r['ms']}:
                bad.append('%s: item %d does not play %d ms a phase' % (r['key'], cid, r['ms']))
        if b''.join(bytes([b]) + v for b, v in t.flags) != iat.item_flags(dict(flags=r['flags']), None):
            bad.append('%s: item %d has other dat flags than %r' % (r['key'], cid, r['flags']))
        if strip_digest(pair_frames(s, g, r['w'], r['h'], r['phases'])) != want.get(r['key']):
            bad.append('%s: item %d picture differs from the sums' % (r['key'], cid))
    return bad, []


# -------------------------------------------------------------------------------------------------------- sheet
def sheet(out, srcs):
    """every piece (its first phase) at 1x and beside it at 2x with its name, on a dark backdrop (never committed)"""
    from PIL import Image, ImageDraw
    rows, _outs, drawn = collect(srcs)
    cols, sc = 6, 2
    mw = max(r['w'] for r in rows) * CELL
    cw = mw * (1 + sc) + 24
    ch = max(r['h'] for r in rows) * CELL * sc + 20
    nrow = (len(rows) + cols - 1) // cols
    img = Image.new('RGB', (cols * cw + 20, nrow * ch + 30), (22, 20, 24))
    dr = ImageDraw.Draw(img)
    dr.text((10, 6), 'pair %d undead and cursed decor: %d items at 1x and 2x' % (PAIR, len(rows)), fill=(230, 220, 200))
    for j, r in enumerate(rows):
        x0, y0 = 10 + (j % cols) * cw, 24 + (j // cols) * ch
        pic = Image.fromarray(drawn[r['key']][0], 'RGBA')
        big = pic.resize((pic.width * sc, pic.height * sc), Image.NEAREST)
        img.paste(pic, (x0, y0 + big.height - pic.height), pic)
        img.paste(big, (x0 + pic.width + 6, y0), big)
        dr.text((x0, y0 + big.height + 2), ('%s%s' % (r['key'], ' *' if r['phases'] > 1 else ''))[:34], fill=(255, 250, 230))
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
            print('pack decor 2 check: %d items, %d out%s, %s' % (len(rows), len(outs), ' (packs read)' if srcs else '',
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
                print('pack decor 2 ids: %s' % ('current' if cur == text else 'stale (run gen_pack_decor2.py ids)'))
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
            print('pack decor 2 live: %d items, %d problems' % (n, len(bad)))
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
