#!/usr/bin/env python3
"""The cave, swamp, seabed, winter and desert decoration of five purchased 16 px tile packs as client items of pair 112 (O912;
client/MANIFEST.md "Pair 112", server/README.md "Cave, swamp, seabed, winter and desert decor of pair 112 (O912)").

    python3 -I gen_pack_decor3.py table --src DIR ... [--write]       # the table art_import/pack_decor3.csv and pack_decor3.sums
    python3 -I gen_pack_decor3.py check [--src DIR ...]               # CI, no pack: table rules, names, sums, ids file; with
                                                                      #   --src also every picture against the packs
    python3 -I gen_pack_decor3.py ids [--check]                       # -> server/data/lib/chaos_pack_decor3_ids.lua
    python3 -I gen_pack_decor3.py build DAT SPR OUT --src DIR ... [--expect-md5 MD5] [--expect-items N]
                                                                      # pair 111 -> pair 112: blank items up to FIRST - 1, then
                                                                      #   every row (the input's items must end below FIRST)
    python3 -I gen_pack_decor3.py live DAT SPR                        # the pair holds every row at its id, pixel for pixel;
                                                                      #   pending while client_pair.PAIR_ASSETS < 112
    python3 -I gen_pack_decor3.py sheet OUT.png --src DIR ...         # contact sheet of every piece at 1x and 2x (never committed)

Owner 2026-12-07 (O912): the rest of the owner's tile packs of one vendor that scored well, after O911: a cave, a swamp, a seabed,
a winter and a desert pack (docs/CREDITS.md names them; this file does not). Licence: use and edits in a commercial game allowed;
the source files may not be passed on, shipped so a player can save the art, or used with any AI. So no picture of the packs is
committed or sent to any service, nothing of them feeds a style or rule learner, and the script names every source by `src`, the
first 12 hex of the sha256 of its file (no file or pack name). Read by this local script only; nothing in the packs is run. The
shipped client carries the art in the encrypted pair (O827, O904).

The packs draw on a 16 px grid at one art pixel per pixel. The game tile is 32 px and nothing is resampled
(docs/SPRITE_STYLE.md "Draw at 1:1"): a piece keeps its own pixels on the smallest canvas of whole tiles that holds it.

Pieces (DECOR): `src` one picture file (a separate object: the first of its shadow tints), or a tuple of files, one a frame (the
cave's animated objects: six frame files each); `cut` None (the whole picture) or a box (x0, y0, x1, y1) of a sheet, with a fifth
item 'blob' when the box also holds bits of a neighbour (main_blob: only the largest blob of the box, joined across 1 px, stays; a sixth item, a box of the sheet, is cleared first;
for an animated piece decided on the union of its frames); `anim` None or (dx, dy): six frames, frame k the box moved by
(k dx, k dy) (the swamp and seabed animated sheets, the swamp's water lilies and duckweed). ANIM_MS a phase (the packs give no
timing; 150 ms as O911, one row off the bar's 100 ms, inside ALLOW). Every piece is trimmed to the opaque union of its frames.
The canvas is the smallest w x h tiles that hold the art, centred, standing 1 px over the bottom (the dat draws a large item up and
left of its tile). A piece wider or taller than MAX_TILES tiles is split into parts of at most MAX_TILES a side (split()): part a,
b, ... each its own item, `ox`, `oy` the tile offset of the part's tile from the whole piece's tile (the bottom-right one; 0 or
less), so a mapper lays them side by side (the giant spider, the demon skull altar, the ice tree spirit, the sea serpent skeleton,
the giant octopus, the giant moss tree). Kinds: solid (notwalkable, blockpath: trees, skeletons, crystals, stalagmites, totems,
ruins, big corals), flat (walkable: webs, small mushrooms, duckweed and lilies, small skulls). A glowing piece carries a light
(level, colour of the 216 colour cube). An animated piece is a synchronised loop of its frames; its items.otb node has
FLAG_ANIMATION.

Every picture, in order: alpha cut at 128 (0 / 255, no colour under a clear pixel; the packs' soft shadows go); the colours of a
piece in LIFT scaled; a picture lit from the right (craft_check lit_x above its kind's band) is mirrored; one above the band's
sat_mean is pulled toward its luma (gen_loot_icons.desaturate); then the O887 craft rules by code (craft_fix.py: tone brings the
bright colours low-key), the first of FORMS whose result passes craft_check with at most ALLOW rows off (full = tone, outline,
despeck, clumps; soft = tone, despeck, clumps; light = tone, despeck; bare = despeck). The frames of an animated piece go through
every step side by side, so they stay one look. A piece no form brings inside the bar is left out (an `out` row with the rows off).

Not taken: every ground of the five packs (the cave's lava and water and the swamp's and desert's water are coasts of a raised
ground over the liquid, the seabed sand and the winter ice are plain fills: none gives a set of the planner's 12 border pieces,
ChaosAreaGenCore.borderPieces), the second and third shadow tints of every object, the winter snowmen and decorated fir tree
(owner: no Christmas look), the desert palms, cacti, pyramids and gates (owner pick: skeletons, dead trees and skulls only), the
swamp witch house. The seabed octopus is still in the pack (no animated octopus is drawn); it is taken as a still piece.

Ids: client FIRST = 47300.. (room after the O911 block of pair 111, which ends at client 46989; build pads blank items from the
input's last item up to 47299), server id = client id + 4000. Server step server/tools/install_pack_decor3.py (install_all step
`packdecor3`, behind client_pair.PAIR_PACK_DECOR3 = 112). Needs numpy and Pillow (the fx venv of CI).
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

TABLE = os.path.join(HERE, 'art_import', 'pack_decor3.csv')
SUMS = os.path.join(HERE, 'art_import', 'pack_decor3.sums')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_pack_decor3_ids.lua')

PAIR = 112                                           # client_pair.PAIR_PACK_DECOR3
FIRST = 47300                                        # room after O911 (pair 111 ends at client 46989)
SERVER_OFFSET = 4000
CELL = 32
ALLOW = 3
MAX_TILES = 4
ANIM_FRAMES, ANIM_MS = 6, 150
FORMS = ('full', 'soft', 'light', 'bare')
KINDS = ('solid', 'flat')
FAMILIES = ('cave', 'swamp', 'seabed', 'winter', 'desert')
SOLID, MISSILE, PATH, ANIM = 1, 2, 4, 1 << 24
# lights: colours of the 216 colour cube (r * 36 + g * 6 + b, each 0..5)
FIRE = 192                                           # lava orange (5, 2, 0)
DOOR = 205                                           # the gate's yellow glow (5, 4, 1)
CANDLE = 199                                         # candle orange (5, 3, 1)
ICE = 101                                            # ice blue (2, 4, 5)
SLIME = 28                                           # slime teal (0, 4, 4)
COLUMNS = ('n', 'key', 'kind', 'family', 'part', 'ox', 'oy', 'client_id', 'server_id', 'name', 'name_pt', 'w', 'h', 'phases',
           'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'light_level', 'light_color', 'src', 'cut', 'lift', 'mirror',
           'desat', 'form', 'rows_off')
OUT_COLUMNS = ('key', 'src', 'why')

# the colours of a piece scaled by LIFT[key] / 100 before the craft
LIFT = {}


def frames6(*srcs):
    return tuple(srcs)


# the source files and sheets by src (12 hex of the sha256 of the file)
C_DHEAD = frames6('000e037f74a4', '09a1b62fa1a1', '3e5034f8aa74', 'b55a4dde5123', '44c80b61ca5f', '225f41a775b3')
C_DHAND = frames6('1e4280f69efb', 'd80ffbc9eb4f', 'e9ec103136cb', '94a24a268f80', 'ea5eb1e9c5e6', '7d89c8146a13')
C_DTAIL = frames6('86e821fb4c28', 'aa816afc3153', '33075b84ec15', '6629167ee2ac', '1546aa3ea042', 'b2d71874ce8c')
C_VENT1 = frames6('b5dd12cd09ba', '48133345a0d4', '40e609ae7c84', 'cc8f1c1dfec5', '2f4f55036e5d', '09f306f204ba')
C_VENT2 = frames6('9b914b885c0a', '9e91c1d300eb', 'c2241412d124', 'c810c14066c6', '8722dd8a6063', '46482056f538')
C_VENT3 = frames6('8a6c54e551e1', 'ef944b95de4e', '6953df1ea23f', '5d9cd02ac401', '3833e26f9d67', '21118195a131')
C_VENT4 = frames6('f790c8ad2472', '708d2190547e', '80dcfe138027', '082b523c392d', 'f349bbb5fdcd', 'f5f805768a92')
S_OBJ = '9ad360eae7ac'                               # the swamp object sheet
S_ANIM = '0bb6106a5816'                              # the swamp animated sheet (frames 368 px apart down)
S_DUCK = '897038445d6a'                              # the swamp duckweed sheet (frames 112 px apart down)
S_LILY = 'aeffc846a453'                              # the swamp water lily sheet (frames 96 px apart down)
B_OBJ = 'db04a621ca56'                               # the seabed object sheet
B_ANEMONE = '604e74b726c7'                           # the seabed anemone sheet (frames 96 px apart across)
B_WEED = 'cd06e9d90dc6'                              # the seabed sea weed sheet (frames 64 px apart across)
B_KELP = '40610c2cd87a'                              # the seabed kelp sheet (frames 48 px apart across)

# (key, English, pt-BR, family, kind, src, cut, anim (dx, dy) or None, light (level, colour) or None)
DECOR = [
    # the cave
    ('demon_skull_gate', 'demon skull gate', 'portal da caveira demoníaca', 'cave', 'solid', '0ce167817c2b', None, None,
     (4, DOOR)),
    ('demon_skull_altar', 'horned demon altar', 'altar do demônio chifrudo', 'cave', 'solid', C_DHEAD, None, None, (3, CANDLE)),
    ('demon_hand', 'clawing demon hand', 'mão demoníaca que arranha', 'cave', 'solid', C_DHAND, None, None, (2, CANDLE)),
    ('demon_tail', 'burning demon tail', 'cauda demoníaca ardente', 'cave', 'solid', C_DTAIL, None, None, (2, CANDLE)),
    ('giant_cave_spider', 'giant cave spider', 'aranha gigante da caverna', 'cave', 'solid', 'b02f89baef9d', None, None, None),
    ('spider_legs', 'giant spider legs', 'patas de aranha gigante', 'cave', 'solid', 'd130a1552c0e', None, None, None),
    ('spider_leg_bent', 'bent spider leg', 'pata de aranha dobrada', 'cave', 'solid', '6371c6fbc3b6', None, None, None),
    ('spider_leg', 'spider leg', 'pata de aranha', 'cave', 'solid', '2f19939d1011', None, None, None),
    ('cave_web', 'cave web', 'teia da caverna', 'cave', 'flat', '6a6e64bc2b8a', None, None, None),
    ('wide_cave_web', 'wide cave web', 'teia larga da caverna', 'cave', 'flat', '42a1c1b5c862', None, None, None),
    ('amber_crystals', 'amber crystal cluster', 'grupo de cristais âmbar', 'cave', 'solid', '7f8b3c7e6f89', None, None,
     (2, DOOR)),
    ('amber_crystals_small', 'small amber crystals', 'cristais âmbar pequenos', 'cave', 'solid', 'ee7648202945', None, None,
     (1, DOOR)),
    ('amber_shard', 'amber crystal shard', 'lasca de cristal âmbar', 'cave', 'flat', '3178995bc445', None, None, None),
    ('blood_crystals', 'blood crystal cluster', 'grupo de cristais de sangue', 'cave', 'solid', '52eb32c1f3c8', None, None,
     None),
    ('blood_crystals_small', 'small blood crystals', 'cristais de sangue pequenos', 'cave', 'solid', '427256e19580', None,
     None, None),
    ('azure_crystals', 'azure crystal boulder', 'pedregulho de cristal azul', 'cave', 'solid', '4233f832b5f2', None, None,
     None),
    ('azure_crystals_small', 'small azure crystals', 'cristais azuis pequenos', 'cave', 'solid', '9589c03dabb1', None, None,
     None),
    ('jade_crystals', 'jade crystal mound', 'monte de cristal de jade', 'cave', 'solid', '75b5efc786cf', None, None, None),
    ('black_stalagmites', 'black stalagmites', 'estalagmites negras', 'cave', 'solid', 'c4d2d160aa16', None, None, None),
    ('black_stalagmite_pair', 'pair of black stalagmites', 'par de estalagmites negras', 'cave', 'solid', '17666d760840',
     None, None, None),
    ('black_stalagmite', 'black stalagmite', 'estalagmite negra', 'cave', 'solid', '7e1957da76ca', None, None, None),
    ('grey_stalagmites', 'grey stalagmites', 'estalagmites cinzentas', 'cave', 'solid', '7557bca180af', None, None, None),
    ('grey_stalagmite', 'grey stalagmite', 'estalagmite cinzenta', 'cave', 'solid', '8541debc83a2', None, None, None),
    ('grey_stalagmite_spires', 'grey stalagmite spires', 'agulhas de estalagmite cinzenta', 'cave', 'solid', 'ed0ad6be08fd',
     None, None, None),
    ('grey_stalagmite_stub', 'grey stalagmite stub', 'toco de estalagmite cinzenta', 'cave', 'solid', '3d1b6ed27717', None,
     None, None),
    ('tendril_mushrooms', 'tendril mushrooms', 'cogumelos de gavinhas', 'cave', 'solid', '37451e2c26a4', None, None, None),
    ('tendril_mushroom', 'tendril mushroom', 'cogumelo de gavinhas', 'cave', 'solid', '66cc0895a4dc', None, None, None),
    ('slime_mushrooms', 'slime mushrooms', 'cogumelos de lodo', 'cave', 'solid', '2f3565ce3eb3', None, None, (1, SLIME)),
    ('slime_mushroom', 'slime mushroom', 'cogumelo de lodo', 'cave', 'solid', 'dcae844d196a', None, None, (1, SLIME)),
    ('glowcap_patch', 'glowcap patch', 'tufo de cogumelos luminosos', 'cave', 'flat', '509df97cc74b', None, None, (1, SLIME)),
    ('grey_cave_caps', 'grey cave caps', 'chapéus cinzentos da caverna', 'cave', 'flat', '71c68c040ee5', None, None, None),
    ('pale_cave_caps', 'pale cave caps', 'chapéus pálidos da caverna', 'cave', 'flat', 'e20972678ba2', None, None, None),
    ('lava_vent_field', 'lava vent field', 'campo de fendas de lava', 'cave', 'solid', C_VENT1, None, None, (3, FIRE)),
    ('lava_vent_cluster', 'lava vent cluster', 'grupo de fendas de lava', 'cave', 'solid', C_VENT2, None, None, (3, FIRE)),
    ('lava_vent', 'lava vent', 'fenda de lava', 'cave', 'solid', C_VENT3, None, None, (2, FIRE)),
    ('small_lava_vent', 'small lava vent', 'fenda de lava pequena', 'cave', 'flat', C_VENT4, None, None, (2, FIRE)),
    # the swamp
    ('giant_moss_tree', 'giant moss tree', 'árvore gigante de musgo', 'swamp', 'solid', S_OBJ, (0, 0, 112, 128), None, None),
    ('skull_face_tree', 'skull-faced swamp tree', 'árvore do pântano de rosto caveira', 'swamp', 'solid', S_ANIM,
     (0, 2, 126, 118), (0, 368), None),
    ('weeping_swamp_tree', 'weeping swamp tree', 'árvore chorona do pântano', 'swamp', 'solid', S_ANIM, (0, 116, 128, 244),
     (0, 368), None),
    ('swaying_bog_vine', 'swaying bog vine', 'cipó oscilante do brejo', 'swamp', 'solid', S_ANIM, (432, 112, 520, 240),
     (0, 368), None),
    ('swaying_bog_sprout', 'swaying bog sprout', 'broto oscilante do brejo', 'swamp', 'solid', S_ANIM, (0, 246, 72, 366),
     (0, 368), None),
    ('twisted_swamp_tree', 'twisted swamp tree', 'árvore retorcida do pântano', 'swamp', 'solid', 'c9d89a4135c1', None, None,
     None),
    ('bent_swamp_tree', 'bent swamp tree', 'árvore curvada do pântano', 'swamp', 'solid', '72bf6cb0b6b2', None, None, None),
    ('mossy_oak', 'mossy oak', 'carvalho musgoso', 'swamp', 'solid', '74c0dab61f7e', None, None, None),
    ('mossy_oak_young', 'young mossy oak', 'carvalho musgoso jovem', 'swamp', 'solid', '0ae26de0481a', None, None, None),
    ('moss_crown_tree', 'moss crown tree', 'árvore de copa de musgo', 'swamp', 'solid', '73b89a745bcb', None, None, None),
    ('moss_crown_bush', 'moss crown bush', 'arbusto de copa de musgo', 'swamp', 'solid', '96a50144fe89', None, None, None),
    ('deer_skull_totem', 'deer skull totem', 'totem de crânio de cervo', 'swamp', 'solid', 'dc8e9244ccd9', None, None, None),
    ('antler_skull_totem', 'antlered skull totem', 'totem de crânio com galhada', 'swamp', 'solid', 'f5eab5d44f63', None,
     None, None),
    ('skull_stake', 'stake of skulls', 'estaca de crânios', 'swamp', 'solid', 'e128d5f3d2c1', None, None, None),
    ('skull_pole', 'skull pole', 'poste de crânio', 'swamp', 'solid', '799e5526feaf', None, None, None),
    ('tall_pitcher_plant', 'tall pitcher plant', 'planta-jarro alta', 'swamp', 'solid', 'd748c280d4fe', None, None, None),
    ('pitcher_plant', 'pitcher plant', 'planta-jarro', 'swamp', 'solid', '5a850e57b2b7', None, None, None),
    ('pitcher_sprout', 'pitcher sprout', 'broto de planta-jarro', 'swamp', 'flat', '6c721f5e4b02', None, None, None),
    ('mossy_toadstool', 'mossy toadstool', 'cogumelo musgoso', 'swamp', 'solid', '7b41ade62756', None, None, None),
    ('mossy_toadstool_small', 'small mossy toadstool', 'cogumelo musgoso pequeno', 'swamp', 'solid', '0679e2d97f00', None,
     None, None),
    ('pale_bog_toadstool', 'pale bog toadstool', 'cogumelo pálido do brejo', 'swamp', 'solid', '8e0b387fc051', None, None,
     None),
    ('rotting_log', 'mossy rotting log', 'tronco podre musgoso', 'swamp', 'solid', 'eb2d7bd75757', None, None, None),
    ('duckweed_mat', 'duckweed mat', 'tapete de lentilha-d\'água', 'swamp', 'flat', S_DUCK, (0, 36, 150, 84), (0, 112),
     None),
    ('duckweed_patch', 'duckweed patch', 'mancha de lentilha-d\'água', 'swamp', 'flat', S_DUCK, (0, 84, 62, 106), (0, 112),
     None),
    ('flowering_lilies', 'flowering water lilies', 'nenúfares floridos', 'swamp', 'flat', S_LILY, (6, 40, 36, 92), (0, 96),
     None),
    # the seabed
    ('sea_serpent_skeleton', 'giant sea serpent skeleton', 'esqueleto de serpente marinha gigante', 'seabed', 'solid', B_OBJ,
     (0, 0, 200, 240, 'blob', (0, 140, 16, 176)), None, None),
    ('giant_octopus', 'giant octopus', 'polvo gigante', 'seabed', 'solid', B_OBJ, (0, 236, 220, 420, 'blob'), None, None),
    ('serpent_jaw', 'sea serpent skull and jaw', 'crânio e mandíbula de serpente marinha', 'seabed', 'solid', B_OBJ, (118, 140, 184, 212, 'blob'),
     None, None),
    ('fish_skeleton', 'fish skeleton', 'esqueleto de peixe', 'seabed', 'flat', B_OBJ, (52, 200, 130, 236, 'blob'), None,
     None),
    ('great_sea_urchin', 'great sea urchin', 'grande ouriço-do-mar', 'seabed', 'solid', B_OBJ, (4, 468, 60, 527, 'blob'),
     None, None),
    ('sea_urchin', 'sea urchin', 'ouriço-do-mar', 'seabed', 'solid', B_OBJ, (148, 530, 189, 573, 'blob'), None, None),
    ('violet_coral', 'violet coral', 'coral violeta', 'seabed', 'solid', B_OBJ, (196, 466, 254, 526, 'blob'), None, None),
    ('azure_coral', 'azure coral', 'coral azul', 'seabed', 'solid', B_OBJ, (388, 470, 442, 526, 'blob'), None, None),
    ('tube_coral', 'red tube coral', 'coral-tubo vermelho', 'seabed', 'solid', B_OBJ, (0, 578, 34, 624, 'blob'), None, None),
    ('fan_coral', 'rust fan coral', 'coral-leque ferrugem', 'seabed', 'solid', B_OBJ, (434, 529, 477, 572, 'blob'), None,
     None),
    ('brain_coral', 'brain coral', 'coral-cérebro', 'seabed', 'flat', B_OBJ, (482, 609, 509, 638, 'blob'), None, None),
    ('swaying_anemone', 'swaying sea anemone', 'anêmona-do-mar oscilante', 'seabed', 'solid', B_ANEMONE, (0, 0, 96, 96),
     (96, 0), None),
    ('swaying_sea_weed', 'swaying sea weed', 'alga oscilante', 'seabed', 'solid', B_WEED, (0, 0, 64, 96), (64, 0), None),
    ('swaying_kelp', 'swaying kelp', 'laminária oscilante', 'seabed', 'solid', B_KELP, (0, 0, 48, 96), (48, 0), None),
    # the winter
    ('ice_tree_spirit', 'ice tree spirit', 'espírito da árvore de gelo', 'winter', 'solid', 'cd8c69d355b7', None, None,
     (3, ICE)),
    ('frozen_tree', 'frozen tree', 'árvore congelada', 'winter', 'solid', '813d05d6f099', None, None, (1, ICE)),
    ('frozen_sapling', 'frozen sapling', 'muda congelada', 'winter', 'solid', '98f87f244f1d', None, None, (1, ICE)),
    ('snowbound_tree', 'snowbound tree', 'árvore coberta de neve', 'winter', 'solid', '0604e61fb0b2', None, None, None),
    ('frost_oak', 'rimefrost oak', 'carvalho gelado', 'winter', 'solid', '4c84df30b785', None, None, None),
    ('frost_fir_bush', 'frost fir bush', 'arbusto de abeto gelado', 'winter', 'solid', 'e136f640a2c0', None, None, None),
    ('snowy_pine', 'snowy pine', 'pinheiro nevado', 'winter', 'solid', '706ee8f1824a', None, None, None),
    ('great_ice_crystal', 'great ice crystal', 'grande cristal de gelo', 'winter', 'solid', '29b70d334d1b', None, None,
     (3, ICE)),
    ('ice_crystal_spike', 'ice crystal spike', 'espigão de cristal de gelo', 'winter', 'solid', '601d703e7196', None, None,
     (2, ICE)),
    ('ice_crystal_sprig', 'ice crystal sprig', 'raminho de cristal de gelo', 'winter', 'solid', '42916beee1f6', None, None,
     (1, ICE)),
    ('ice_blocks', 'ice blocks', 'blocos de gelo', 'winter', 'solid', '90249544ed9a', None, None, (1, ICE)),
    ('ice_block_heap', 'ice block heap', 'monte de blocos de gelo', 'winter', 'solid', '0cf71923cd64', None, None, (1, ICE)),
    ('snowy_stone_circle', 'snowy stone circle', 'círculo de pedras nevado', 'winter', 'solid', '89a317a0cc6b', None, None,
     None),
    ('snowy_ruined_wall', 'snowy ruined wall', 'muro arruinado nevado', 'winter', 'solid', 'd3fd7e065a3b', None, None, None),
    ('snowy_ruined_arch', 'snowy ruined arch', 'arco arruinado nevado', 'winter', 'solid', 'ced438fb55ad', None, None, None),
    ('bear_totem', 'bear totem', 'totem do urso', 'winter', 'solid', 'cb10d3596e86', None, None, None),
    ('owl_totem', 'owl totem', 'totem da coruja', 'winter', 'solid', '5b685dd25f39', None, None, None),
    ('frostcap_tree', 'frostcap mushroom', 'cogumelo de geada', 'winter', 'solid', '3cf522351df7', None, None, None),
    ('ice_flowers', 'ice flowers', 'flores de gelo', 'winter', 'flat', 'd6f450cdcc81', None, None, None),
    # the desert
    ('serpent_skeleton_pair', 'twin serpent skeletons', 'esqueletos de serpentes gêmeas', 'desert', 'solid', '9893b44ae866',
     None, None, None),
    ('great_serpent_skeleton', 'great serpent skeleton', 'grande esqueleto de serpente', 'desert', 'solid', 'aaebfc775694',
     None, None, None),
    ('coiled_serpent_skeleton', 'coiled serpent skeleton', 'esqueleto de serpente enrolada', 'desert', 'solid', '98873cf4e0ed',
     None, None, None),
    ('giant_sand_skull', 'giant skull in the sand', 'crânio gigante na areia', 'desert', 'solid', 'e02c94d48573', None, None,
     None),
    ('beast_skull', 'beast skull', 'crânio de fera', 'desert', 'flat', '1a319759a10d', None, None, None),
    ('horned_skull', 'horned animal skull', 'crânio de animal chifrudo', 'desert', 'flat', '3cc1715d8e8e', None, None, None),
    ('small_skull', 'small animal skull', 'crânio de animal pequeno', 'desert', 'flat', '5706ac6f4a63', None, None, None),
    ('gnarled_dead_tree', 'gnarled dead tree', 'árvore morta nodosa', 'desert', 'solid', 'a48c219bb00a', None, None, None),
    ('curled_dead_tree', 'curled dead tree', 'árvore morta enrolada', 'desert', 'solid', 'c60dc8d07e4e', None, None, None),
    ('forked_dead_tree', 'forked dead tree', 'árvore morta bifurcada', 'desert', 'solid', '0f84d736b173', None, None, None),
    ('squat_dead_tree', 'squat dead tree', 'árvore morta atarracada', 'desert', 'solid', '536535beeadb', None, None, None),
    ('striding_dead_tree', 'striding dead tree', 'árvore morta andante', 'desert', 'solid', 'cbd587a6a28f', None, None, None),
    ('twisted_dead_tree', 'twisted dead tree', 'árvore morta torcida', 'desert', 'solid', '940cf953febb', None, None, None),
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


def dilate(m, r=1):
    """the mask grown by r px (8 neighbours)"""
    m = np.asarray(m, bool)
    for _ in range(r):
        p = np.pad(m, 1)
        g = np.zeros_like(m)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                g |= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
        m = g
    return m


def main_blob(m, join=1):
    """the largest blob of the mask (by its own pixels; blobs joined across `join` px of gap)"""
    m = np.asarray(m, bool)
    if not m.any():
        return m
    g = dilate(m, join)
    h, w = g.shape
    lab = np.where(g, np.arange(1, h * w + 1).reshape(h, w), 0)
    while True:
        p = np.pad(lab, 1)
        best = lab.copy()
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                best = np.maximum(best, p[dy:dy + h, dx:dx + w])
        best = np.where(g, best, 0)
        if (best == lab).all():
            break
        lab = best
    ids, counts = np.unique(lab[m], return_counts=True)
    return m & (lab == ids[int(np.argmax(counts))])


def frames_of(found, src, cut, anim, cache):
    """the frames of a piece: one picture, the frame files of a tuple of src, or the six boxes of an animated sheet"""
    if isinstance(src, tuple):
        frames = [sheet_of(found, s, cache) for s in src]
    else:
        sheet = sheet_of(found, src, cache)
        if cut is None:
            frames = [sheet]
        else:
            x0, y0, x1, y1 = cut[:4]
            dx, dy = anim or (0, 0)
            n = ANIM_FRAMES if anim else 1
            if y1 + (n - 1) * dy > sheet.shape[0] or x1 + (n - 1) * dx > sheet.shape[1]:
                raise PackError('the box %s is off the sheet %s' % (cut[:4], src))
            frames = [sheet[y0 + k * dy:y1 + k * dy, x0 + k * dx:x1 + k * dx] for k in range(n)]
    if len({f.shape for f in frames}) != 1:
        raise PackError('the frames of %s differ in size' % (src,))
    if cut is not None and len(cut) > 4 and cut[4] == 'blob':
        frames = [prepare(f) for f in frames]
        if len(cut) > 5:
            cx0, cy0, cx1, cy1 = cut[5]
            for f in frames:
                f[max(0, cy0 - cut[1]):max(0, cy1 - cut[1]), max(0, cx0 - cut[0]):max(0, cx1 - cut[0])] = 0
        u = np.zeros(frames[0].shape[:2], bool)
        for f in frames:
            u |= f[..., 3] > 0
        keep = main_blob(u)
        out = []
        for f in frames:
            f = f.copy()
            f[~keep] = 0
            out.append(f)
        frames = out
    return frames


def src_text(src):
    return '|'.join(src) if isinstance(src, tuple) else src


def cut_text(cut, anim):
    if cut is None:
        return ''
    t = ' '.join(str(v) for v in cut[:5]) + (' clear %d %d %d %d' % cut[5] if len(cut) > 5 else '')
    return t + (' step %d %d' % anim if anim else '')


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
    for key, en, pt, fam, kind, src, cut, anim, light in DECOR:
        lift = LIFT.get(key, 100)
        frames, W, H = canvas_of(lifted(cut_frames(frames_of(found, src, cut, anim, cache)), lift))
        ck = craft_kind(W, H, len(frames))
        pics, mirror, desat, f, off = craft(frames, ck, bar)
        if not f:
            outs.append(dict(key=key, src=src_text(src), why='craft %d rows off' % off))
            continue
        parts = split(pics, W, H)
        for letter, ox, oy, w, h, fr in parts:
            mm = minimap_of(fr[0]) if kind == 'solid' else None
            k = key + ('_' + letter if letter else '')
            rows.append(dict(key=k, kind=kind, family=fam, part=letter, ox=ox, oy=oy,
                             name=en + (' (part %s)' % letter if letter else ''),
                             name_pt=pt + (' (parte %s)' % letter if letter else ''), w=w, h=h, phases=len(fr),
                             ms=ANIM_MS if len(fr) > 1 else 0, flags=dat_flags(kind, light, mm),
                             light_level=light[0] if light else 0, light_color=light[1] if light else 0, src=src_text(src),
                             cut=cut_text(cut, anim), lift=lift, mirror=mirror, desat=desat, form=f, rows_off=off))
            drawn[k] = fr
    for i, r in enumerate(rows):
        r['n'] = i + 1
        r['client_id'] = FIRST + i
        r['server_id'] = FIRST + i + SERVER_OFFSET
        r['otb_group'], r['otb_flags'], r['top_order'] = otb_of(r['kind'], r['flags'], r['phases'])
    if log:
        log('pack decor 3: %d items (%s; %d animated), %d out' % (
            len(rows), ', '.join('%d %s' % (sum(1 for r in rows if r['family'] == fam), fam) for fam in FAMILIES),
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
    head = ('# cave, swamp, seabed, winter and desert decor of pair %d (O912, gen_pack_decor3.py table --write): sha256 of the phases side by side '
            'as imported (gen_pack_decor3.strip_digest)\n' % PAIR)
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
        srcs = r['src'].split('|')
        if len(srcs) not in (1, ANIM_FRAMES) or not all(len(s) == 12 and all(ch in '0123456789abcdef' for ch in s)
                                                         for s in srcs):
            bad.append('%s: src %r (12 hex of the sha256 of a file, or six of them)' % (k, r['src']))
        animated = len(srcs) == ANIM_FRAMES or ' step ' in r['cut']
        if (r['phases'] > 1) != animated or r['phases'] not in (1, ANIM_FRAMES) or \
                r['ms'] != (ANIM_MS if r['phases'] > 1 else 0):
            bad.append('%s: phases, ms, frame files and step' % k)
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
    lines = ['-- Generated by client/tools/sprites/gen_pack_decor3.py ids from client/tools/sprites/art_import/pack_decor3.csv. Do not edit.',
             '-- The cave, swamp, seabed, winter and desert decoration of client pair %d (O912): key -> server id (client' % PAIR,
             '-- id + 4000), kind (solid, flat), family (cave, swamp, seabed, winter, desert), part and ox / oy (a piece split into parts: lay part P at the whole',
             '-- piece\'s tile + ox, oy), w x h tiles, walk (false: it blocks its tile), lit, phases (an animated loop), the English',
             '-- name and its pt-BR name. The items exist in items.otb / items.xml only from chaosClientPair %d (install step' % PAIR,
             '-- `packdecor3`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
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
PACK_WORDS = ('craft' + 'pix', 'top down' + ' tileset', 'top-down' + ' tileset', 'top down' + ' pixel',
              'top-down' + ' pixel', 'pixel art' + ' tileset', 'objects' + '_separ', 'tiled' + '_files')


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
            bad.append('%s is stale (run gen_pack_decor3.py ids)' % os.path.basename(ids))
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
            bad.append('the table is not the table of the packs (run gen_pack_decor3.py table --src ... --write)')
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
        w.writerow([r['key'], 'item', 'decor', r['name'], 'packdecor3/%s' % r['key'], 0, 0, r['w'], r['h'], 1, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, expect_md5=None, table=TABLE, sums=SUMS, expect=None, log=print):
    """blank items up to FIRST - 1, then every row as a new item (import_art_things.py --first-item); every other byte
    stays. `expect`: the input's last item must be this one (pair 111: the last O911 item)"""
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
    last = ours['item'][-1].id
    if expect is not None and last != expect:
        raise SystemExit('refused: the input has %d items, want %d (pair 111)' % (last, expect))
    if last >= FIRST:
        raise SystemExit('refused: the input has %d items, already at or past %d (pair 112 or later?)' % (last, FIRST))
    drawn = pictures(rows, srcs, read_sums(sums))
    work = tempfile.mkdtemp(prefix='pack_decor3_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'packdecor3'))
        for r in rows:
            Image.fromarray(strip(drawn[r['key']]), 'RGBA').save(os.path.join(work, 'packdecor3', r['key'] + '.png'))
        things = os.path.join(work, 'things.csv')
        with open(things, 'w', newline='') as f:
            f.write(things_text(rows))
        argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out_dir, '--things', things,
                '--first-item', str(FIRST), '--expect-items', str(last), '--server-offset', str(SERVER_OFFSET)]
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
    log('pack decor 3: %d items %d..%d appended%s' % (len(rows), FIRST, FIRST + len(rows) - 1,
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
        return ['the pair ends at item %d: the cave, swamp, seabed, winter and desert decor (%d..) is not in it' % (last, rows[0]['client_id'])], []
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
    dr.text((10, 6), 'pair %d cave, swamp, seabed, winter and desert decor: %d items at 1x and 2x' % (PAIR, len(rows)), fill=(230, 220, 200))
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
    expect = None
    if '--expect-items' in a:
        i = a.index('--expect-items')
        expect = int(a[i + 1])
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
            print('pack decor 3 check: %d items, %d out%s, %s' % (len(rows), len(outs), ' (packs read)' if srcs else '',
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
                print('pack decor 3 ids: %s' % ('current' if cur == text else 'stale (run gen_pack_decor3.py ids)'))
                return 0 if cur == text else 1
            with open(IDS_LUA, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
            print('wrote', os.path.relpath(IDS_LUA, REPO))
            return 0
        if cmd == 'build' and len(a) == 4 and srcs:
            return build(a[1], a[2], a[3], srcs, md5, expect=expect)
        if cmd == 'live' and len(a) == 3:
            bad, pend = live(a[1], a[2])
            for b in bad:
                print('FAIL', b)
            n = len(read_table())
            if pend and not bad:
                print('live: the pair has none of the %d items: pending (client_pair.PAIR_ASSETS < %d)' % (n, PAIR))
            print('pack decor 3 live: %d items, %d problems' % (n, len(bad)))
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
