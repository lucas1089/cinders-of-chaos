#!/usr/bin/env python3
"""Flesh horrors, undead, swamp, glowing cave, treasure chest, cauldron and chapel decoration of seven purchased 32 px object packs as
client items of pair 114 (O915; client/MANIFEST.md "Pair 114", server/README.md "Decor of seven object packs of pair 114 (O915)").

    python3 -I gen_pack_decor4.py table --src DIR ... [--write]       # the table art_import/pack_decor4.csv and pack_decor4.sums
    python3 -I gen_pack_decor4.py check [--src DIR ...]               # CI, no pack: table rules, names, sums, ids file; with
                                                                      #   --src also every picture against the packs
    python3 -I gen_pack_decor4.py ids [--check]                       # -> server/data/lib/chaos_pack_decor4_ids.lua
    python3 -I gen_pack_decor4.py build DAT SPR OUT --src DIR ... [--expect-md5 MD5] [--expect-items N]
                                                                      # pair 113 -> pair 114: blank items up to FIRST - 1, then
                                                                      #   every row (the input's items must end below FIRST)
    python3 -I gen_pack_decor4.py live DAT SPR                        # the pair holds every row at its id, pixel for pixel;
                                                                      #   pending while client_pair.PAIR_ASSETS < 114
    python3 -I gen_pack_decor4.py sheet OUT.png --src DIR ...         # contact sheet of every piece at 1x and 2x (never committed)

Owner 2026-12-07 (O915): seven more object packs of the vendor of O911 to O914 (docs/CREDITS.md names them; this file does not):
the flesh horrors of a cursed land, the bones, graves and trees of an undead land, the huts, totems and plants of a swamp, the
crystals, glowing flowers, geysers and pentacles of a glowing cave, ten treasure chests in four fill states, ten bubbling
cauldrons and the furniture, stained glass and candles of a chapel. Licence: use and edits in a commercial game allowed; the
source files may not be passed on, shipped so a player can save the art, or used with any AI. So no picture of the packs is
committed or sent to any service, nothing of them feeds a style or rule learner, and the script names every source by `src`,
the first 12 hex of the sha256 of its file (no file or pack name). Read by this local script only; nothing in the packs is run.
The shipped client carries the art in the encrypted pair (O827, O904).

The packs draw at the game's scale, one art pixel per pixel on a 32 px grid. Nothing is resampled (docs/SPRITE_STYLE.md "Draw at
1:1"): a piece keeps its own pixels on the smallest canvas of whole tiles that holds it.

Pieces (DECOR): `src` one picture file (the cursed and undead pieces: the first of the packs' two shadow tints, whose ground rim is
part of the drawing; the swamp pieces: the pack's pictures without a shadow), or a sheet with `cut` a box (x0, y0, x1, y1), with a
fifth item 'blob' when the box also holds bits of a neighbour (main_blob: only the largest blob of the box, joined across 1 px,
stays; for an animated piece decided on the union of its frames); `anim` None or (dx, dy, n): n frames, frame k the box moved by
(k dx, k dy) (the cauldrons: twelve frames; the chapel's statues, candles, candelabra and altar: three). The packs give no timing;
ANIM_MS a phase as O911 and O912 (150 ms, one row off the bar's 100 ms, inside ALLOW). Every piece is trimmed to the opaque union
of its frames. The canvas is the smallest w x h tiles that hold the art, centred, standing 1 px over the bottom (the dat draws a
large item up and left of its tile). A piece wider or taller than MAX_TILES tiles is split into parts of at most MAX_TILES a side
(split()): part a, b, ... each its own item, `ox`, `oy` the tile offset of the part's tile from the whole piece's tile (the
bottom-right one; 0 or less), so a mapper lays them side by side (the winged flesh horror, the great claw growth, the lich throne,
the bone dragon skeleton, the giant bone centipede, the vine-wrapped beast skeleton, the great skull tree). Kinds: solid
(notwalkable, blockpath: growths, spires, graves, trees, huts, statues, crystals, chests, cauldrons, pews), flat (walkable: eggs,
eye pods, maws in the ground, small bones and plants, pentacles, candles, stained glass laid on a wall). A glowing piece carries a
light (level, colour of the 216 colour cube). An animated piece is a synchronised loop of its frames; its items.otb node has
FLAG_ANIMATION. The chests are decoration, not containers (the reward and boss chests of the server pick their looks by id; a
container needs its own items.xml type, which no chest of this block has yet).

Every picture, in order: alpha cut at 128 (0 / 255, no colour under a clear pixel; the packs' soft glows go); a picture lit from
the right (craft_check lit_x above its kind's band) is mirrored; one above the band's sat_mean is pulled toward its luma
(gen_loot_icons.desaturate); then the O887 craft rules by code (craft_fix.py: tone brings the bright colours low-key), the first of
FORMS whose result passes craft_check with at most ALLOW rows off (full = tone, outline, despeck, clumps; soft = tone, despeck,
clumps; light = tone, despeck; bare = despeck). The frames of an animated piece go through every step side by side, so they stay
one look. A piece no form brings inside the bar is left out (an `out` row with the rows off).

Not taken: the second shadow tint of every cursed and undead piece, the cursed land's yellow mushrooms, near twins (the second
tentacle maw, the second great tooth pit, the smallest tentacle and tooth snare, the smallest undead sprouts, the sixth grave),
the glowing cave's sleeping dragon, castle, tower and nest (owner: no whimsical pieces), the chapel's walls, facade, floors and
cracks, the chapel's plain statues (the animated ones are taken), the big living dragon of the chapel (eight by eight tiles with
a detached tail; not a statue), the chapel's monks, priest and parishioners (people, not decor: an NPC outfit needs four facings
and a walk the outfit importer of this pair does not take), and every icon sheet of the treasure and magic packs.

Ids: client FIRST = 48200.. (room after the O914 icons of pair 113, which end at client 47998, and past the server-only tier 2
gear of server ids 52000..52194; build pads blank items from the input's last item up to 48199), server id = client id + 4000.
Server step server/tools/install_pack_decor4.py (install_all step `packdecor4`, behind client_pair.PAIR_PACK_DECOR4 = 114).
Needs numpy and Pillow (the fx venv of CI).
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

TABLE = os.path.join(HERE, 'art_import', 'pack_decor4.csv')
SUMS = os.path.join(HERE, 'art_import', 'pack_decor4.sums')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_pack_decor4_ids.lua')

PAIR = 114                                           # client_pair.PAIR_PACK_DECOR4
FIRST = 48200                                        # pair 113 ends at client 47998; server 52000..52194 is tier 2 gear
PREV_LAST = 47998                                    # the last item of pair 113 (the O914 icons)
SERVER_OFFSET = 4000
CELL = 32
ALLOW = 3
MAX_TILES = 4
ANIM_MS = 150
FORMS = ('full', 'soft', 'light', 'bare')
KINDS = ('solid', 'flat')
FAMILIES = ('cursed', 'undead', 'swamp', 'cave', 'treasure', 'cauldron', 'chapel')
SOLID, MISSILE, PATH, ANIM = 1, 2, 4, 1 << 24
# lights: colours of the 216 colour cube (r * 36 + g * 6 + b, each 0..5)
FIRE = 192                                           # ember orange (5, 2, 0)
CANDLE = 199                                         # candle orange (5, 3, 1)
ICE = 101                                            # ice blue (2, 4, 5)
SLIME = 28                                           # slime teal (0, 4, 4)
GREEN = 104                                          # sickly green (2, 5, 2)
RED = 180                                            # blood red (5, 0, 0)
PINK = 196                                           # brew pink (5, 2, 4)
VIOLET = 113                                         # brew violet (3, 0, 5)
COLUMNS = ('n', 'key', 'kind', 'family', 'part', 'ox', 'oy', 'client_id', 'server_id', 'name', 'name_pt', 'w', 'h', 'phases',
           'ms', 'flags', 'otb_group', 'otb_flags', 'top_order', 'light_level', 'light_color', 'src', 'cut', 'lift', 'mirror',
           'desat', 'form', 'rows_off')
OUT_COLUMNS = ('key', 'src', 'why')

# the colours of a piece scaled by LIFT[key] / 100 before the craft
LIFT = {}


# the sheets by src (12 hex of the sha256 of the file)
T_CHESTS = 'a6d30eb881a2'            # the chest sheet (ten designs across, four fill states down, 32 px cells)
M_BOIL = '1f5c73cf2c2e'              # the cauldron sheet (five across, two rows, twelve frames 64 px apart down)
H_INT = '98f91d6d7eec'               # the chapel object sheet
H_WALL = '7b2618fca219'              # the chapel wall sheet (only its stained glass is taken)
H_STAT = '77e1256bbef1'              # the chapel statue sheet (two statues, three frames 112 px apart across)
H_CAND = '2f840ca2d39e'              # the chapel candle sheet (three kinds across, three frames 32 px apart down)
H_CDL = 'd4f024ad9f70'               # the chapel candelabra sheet (three frames 32 px apart across)
H_ALT = '80d2dc22c206'               # the chapel altar sheet (three frames 64 px apart across)

# (key, English, pt-BR, family, kind, src, cut, anim (dx, dy, frames) or None, light (level, colour) or None)
DECOR = [
    # the cursed
    ('clawed_egg_mound', 'clawed egg mound', 'monte de ovos com garras', 'cursed', 'solid', '942e097f5f6e', None, None, None),
    ('clawed_egg_cluster', 'clawed egg cluster', 'grupo de ovos com garras', 'cursed', 'solid', 'dc777308a927', None, None, None),
    ('clawed_egg_clutch', 'clawed egg clutch', 'ninhada de ovos com garras', 'cursed', 'solid', '1fc34d2332f6', None, None, None),
    ('clawed_egg', 'clawed egg', 'ovo com garras', 'cursed', 'solid', 'c7b095ea3ce9', None, None, None),
    ('great_claw_growth', 'great horned claw growth', 'grande crescimento de garras chifrudo', 'cursed', 'solid', '494795720aeb', None, None, None),
    ('claw_growth', 'horned claw growth', 'crescimento de garras chifrudo', 'cursed', 'solid', '7889c4084558', None, None, None),
    ('small_claw_growth', 'small horned claw growth', 'pequeno crescimento de garras chifrudo', 'cursed', 'solid', 'fe68224992bd', None, None, None),
    ('vein_egg_clutch', 'vein egg clutch', 'ninhada de ovos venosos', 'cursed', 'flat', '30ebf01d184a', None, None, None),
    ('vein_eggs', 'vein eggs', 'ovos venosos', 'cursed', 'flat', 'e5918a9ef8b9', None, None, None),
    ('small_vein_eggs', 'small vein eggs', 'ovos venosos pequenos', 'cursed', 'flat', '7ae175d5ea03', None, None, None),
    ('eye_pod_trio', 'eye pod trio', 'trio de vagens-olho', 'cursed', 'flat', 'be9f1d8bddaa', None, None, None),
    ('eye_pod', 'staring eye pod', 'vagem-olho', 'cursed', 'flat', '26c4f4e2cfa5', None, None, None),
    ('nerve_stalk', 'nerve stalk', 'talo nervoso', 'cursed', 'solid', '8ac3fe62fcad', None, None, None),
    ('small_nerve_stalk', 'small nerve stalk', 'talo nervoso pequeno', 'cursed', 'solid', 'a4faa9b23c58', None, None, None),
    ('great_blood_rune_stone', 'great blood rune stone', 'grande pedra rúnica de sangue', 'cursed', 'solid', '3dbbbff79f8d', None, None, (2, RED)),
    ('blood_rune_stone', 'blood rune stone', 'pedra rúnica de sangue', 'cursed', 'solid', '8f5189a357e1', None, None, (2, RED)),
    ('small_blood_rune_stone', 'small blood rune stone', 'pequena pedra rúnica de sangue', 'cursed', 'solid', '3d63e5e35892', None, None, (1, RED)),
    ('blood_rune_shard', 'blood rune shard', 'lasca rúnica de sangue', 'cursed', 'flat', 'ea04b194b2d1', None, None, (1, RED)),
    ('toothed_star_maw', 'toothed star maw', 'bocarra-estrela dentada', 'cursed', 'flat', '1af78114fdcb', None, None, None),
    ('toothed_cross_maw', 'toothed cross maw', 'bocarra-cruz dentada', 'cursed', 'flat', '117bfbee04ab', None, None, None),
    ('toothed_tri_maw', 'toothed three-point maw', 'bocarra tripla dentada', 'cursed', 'flat', 'f9880d28a90d', None, None, None),
    ('tentacle_maw', 'tentacle maw', 'bocarra de tentáculos', 'cursed', 'solid', 'bed0e57a6e42', None, None, None),
    ('tentacle_curl', 'tentacle curl', 'tentáculo enrolado', 'cursed', 'flat', 'e99912460f36', None, None, None),
    ('tentacle_tangle', 'tentacle tangle', 'emaranhado de tentáculos', 'cursed', 'flat', '4552a0e7d2fb', None, None, None),
    ('tentacle_nest', 'tentacle nest', 'ninho de tentáculos', 'cursed', 'solid', '404071aaa6b0', None, None, None),
    ('great_tooth_spire', 'great tooth spire', 'grande torre de dentes', 'cursed', 'solid', '41765e7cf1f7', None, None, None),
    ('tooth_spire', 'tooth spire', 'torre de dentes', 'cursed', 'solid', 'e8992821aa7f', None, None, None),
    ('small_tooth_spire', 'small tooth spire', 'pequena torre de dentes', 'cursed', 'solid', '1683be99160d', None, None, None),
    ('great_tooth_pit', 'great tooth pit', 'grande fosso de dentes', 'cursed', 'solid', 'a4624c6cfa50', None, None, None),
    ('small_tooth_pit', 'small tooth pit', 'pequeno fosso de dentes', 'cursed', 'solid', '3a405c1f221c', None, None, None),
    ('wide_tooth_pit', 'wide tooth pit', 'fosso de dentes largo', 'cursed', 'solid', 'dbb3c60b476c', None, None, None),
    ('shallow_tooth_pit', 'shallow tooth pit', 'fosso de dentes raso', 'cursed', 'solid', 'c40dfa02c51c', None, None, None),
    ('tooth_snare', 'tooth snare', 'armadilha de dentes', 'cursed', 'flat', 'd826ef29343c', None, None, None),
    ('large_tooth_snare', 'large tooth snare', 'armadilha de dentes grande', 'cursed', 'flat', '7c8f475ced50', None, None, None),
    ('winged_flesh_horror', 'winged flesh horror', 'horror de carne alado', 'cursed', 'solid', '9fae9d43a836', None, None, None),
    # the undead
    ('bone_sword_arm', 'skeletal arm with a sword', 'braço esquelético com espada', 'undead', 'solid', '9356d6e0a50e', None, None, None),
    ('giant_ribcage', 'giant ribcage', 'caixa torácica gigante', 'undead', 'solid', '59b282d657ac', None, None, None),
    ('bone_claws', 'bone claw spikes', 'garras de osso', 'undead', 'solid', 'eaf50eb2d236', None, None, None),
    ('bone_dragon_skeleton', 'bone dragon skeleton', 'esqueleto de dragão de ossos', 'undead', 'solid', '6b726b10e5f0', None, None, None),
    ('bone_dragon_remains', 'bone dragon remains', 'restos de dragão de ossos', 'undead', 'solid', 'b032d25ae43b', None, None, None),
    ('bone_dragon_skull', 'bone dragon skull', 'crânio de dragão de ossos', 'undead', 'solid', 'cdb69f84c7f5', None, None, None),
    ('bone_dragon_claw', 'bone dragon claw', 'garra de dragão de ossos', 'undead', 'flat', '4332ae540d7e', None, None, None),
    ('bone_pelvis', 'bone pelvis', 'pélvis de ossos', 'undead', 'flat', '10712aca7895', None, None, None),
    ('wooden_coffin', 'rotting coffin', 'caixão de madeira', 'undead', 'solid', '7e0a0fb63079', None, None, None),
    ('iron_coffin', 'iron coffin', 'caixão de ferro', 'undead', 'solid', 'a279ecbc16b1', None, None, None),
    ('skull_coffin', 'skull coffin', 'caixão de caveira', 'undead', 'solid', 'e7632c444606', None, None, None),
    ('opened_frost_grave', 'opened frost grave', 'cova aberta de gelo', 'undead', 'solid', 'aa7e9ec4a1ac', None, None, None),
    ('opened_slate_grave', 'opened slate grave', 'cova aberta de ardósia', 'undead', 'solid', 'e0f04a45ff62', None, None, None),
    ('opened_black_grave', 'opened black grave', 'cova aberta negra', 'undead', 'solid', 'b52f11b09b7a', None, None, None),
    ('opened_marble_grave', 'opened marble grave', 'cova aberta de mármore', 'undead', 'solid', '1f5e42bba57a', None, None, None),
    ('opened_sandstone_grave', 'opened sandstone grave', 'cova aberta de arenito', 'undead', 'solid', '6b7505e11e63', None, None, None),
    ('frost_headstone', 'frost headstone', 'lápide de gelo', 'undead', 'solid', 'ec7446afcb17', None, None, None),
    ('slate_headstone', 'slate headstone', 'lápide de ardósia', 'undead', 'solid', 'e841c8f48e0f', None, None, None),
    ('black_headstone', 'black headstone', 'lápide negra', 'undead', 'solid', '42145bea839c', None, None, None),
    ('marble_headstone', 'marble headstone', 'lápide de mármore', 'undead', 'solid', 'a613098bfa60', None, None, None),
    ('sandstone_headstone', 'sandstone headstone', 'lápide de arenito', 'undead', 'solid', '163c93e3b74e', None, None, None),
    ('lich_throne', 'lich throne', 'trono do lich', 'undead', 'solid', '0440c82ed448', None, None, (2, GREEN)),
    ('great_screaming_tree', 'great screaming tree', 'grande árvore que grita', 'undead', 'solid', '8d21dfa8a8db', None, None, None),
    ('screaming_tree', 'screaming tree', 'árvore que grita', 'undead', 'solid', 'dbf3b7bda85b', None, None, None),
    ('screaming_sapling', 'screaming sapling', 'muda que grita', 'undead', 'solid', '839443f4a8f8', None, None, None),
    ('large_frost_fungus', 'large frost fungus', 'fungo gélido grande', 'undead', 'solid', 'ba2e9206a0be', None, None, None),
    ('frost_fungus', 'frost fungus', 'fungo gélido', 'undead', 'solid', '575854e05b0e', None, None, None),
    ('small_frost_fungus', 'small frost fungus', 'fungo gélido pequeno', 'undead', 'flat', 'b3e0a29a78e3', None, None, None),
    ('spore_pod', 'spore pod', 'vagem de esporos', 'undead', 'flat', 'ee080f041ce1', None, None, (1, SLIME)),
    ('spore_cluster', 'spore cluster', 'tufo de esporos', 'undead', 'flat', '469975d31285', None, None, (1, SLIME)),
    ('giant_bone_centipede', 'giant bone centipede', 'centopeia gigante de ossos', 'undead', 'solid', 'a016baef0579', None, None, None),
    ('bone_centipede_tail', 'bone centipede tail', 'cauda de centopeia de ossos', 'undead', 'solid', 'c3e82f43de51', None, None, None),
    ('skull_chasm', 'skull chasm', 'abismo de caveiras', 'undead', 'solid', 'aaeca2268303', None, None, None),
    ('skull_pile', 'heaped skull pile', 'pilha de caveiras', 'undead', 'solid', 'e70adf14330a', None, None, None),
    ('grave_lily', 'grave lily', 'lírio de cova', 'undead', 'flat', '3f8e12b9efbb', None, None, None),
    ('small_grave_lily', 'small grave lily', 'lírio de cova pequeno', 'undead', 'flat', '47fc5c1b04ff', None, None, None),
    ('webbed_spire_rock', 'webbed spire rock', 'rocha pontuda com teias', 'undead', 'solid', 'f205c7483db7', None, None, None),
    ('webbed_spire', 'webbed spire', 'agulha com teias', 'undead', 'solid', '2aad063c728e', None, None, None),
    ('small_webbed_spire', 'small webbed spire', 'agulha pequena com teias', 'undead', 'solid', 'c386199d8cc0', None, None, None),
    ('great_web_tree', 'great web tree', 'grande árvore de teias', 'undead', 'solid', 'fd7477f0d64d', None, None, None),
    ('web_tree', 'web tree', 'árvore de teias', 'undead', 'solid', '19cfbbf46897', None, None, None),
    ('small_web_tree', 'small web tree', 'pequena árvore de teias', 'undead', 'solid', '0f948523c351', None, None, None),
    # the swamp
    ('mushroom_witch_hut', 'mushroom witch hut', 'cabana de bruxa cogumelo', 'swamp', 'solid', 'e25377f06316', None, None, None),
    ('hide_witch_tent', 'hide witch tent', 'tenda de couro da bruxa', 'swamp', 'solid', 'e33d550289b2', None, None, None),
    ('tree_witch_hut', 'tree witch hut', 'cabana de bruxa na árvore', 'swamp', 'solid', '425c7286ada8', None, None, None),
    ('witch_skull_totem', 'witch skull totem', 'totem de caveira da bruxa', 'swamp', 'solid', '96d4a3db7a45', None, None, None),
    ('witch_branch_totem', 'witch branch totem', 'totem de galhos da bruxa', 'swamp', 'solid', '3f70fd6025e9', None, None, None),
    ('witch_horn_totem', 'witch horn totem', 'totem de chifre da bruxa', 'swamp', 'solid', '0a5a45d7a17b', None, None, None),
    ('hanging_cauldron_tree', 'hanging cauldron tree', 'árvore do caldeirão suspenso', 'swamp', 'solid', '3953f54fccb3', None, None, None),
    ('witch_cauldron', 'bubbling witch cauldron', 'caldeirão da bruxa', 'swamp', 'solid', 'e73b216c0b8e', None, None, (2, SLIME)),
    ('spilled_brew', 'spilled brew', 'poção derramada', 'swamp', 'flat', '83a792c867ec', None, None, None),
    ('great_skull_tree', 'great skull tree', 'grande árvore de caveiras', 'swamp', 'solid', '630b48cb4171', None, None, None),
    ('skull_tree', 'skull tree', 'árvore de caveiras', 'swamp', 'solid', '73ef6a77c509', None, None, None),
    ('small_skull_tree', 'small skull tree', 'pequena árvore de caveiras', 'swamp', 'solid', '3811af289da5', None, None, None),
    ('skull_sapling', 'skull sapling', 'muda de caveiras', 'swamp', 'solid', '110a0c3561bd', None, None, None),
    ('creeping_snapvine', 'creeping snapvine', 'trepadeira mordedora', 'swamp', 'solid', 'bb55cc62794e', None, None, None),
    ('snapjaw_plant', 'snapjaw plant', 'planta mandíbula', 'swamp', 'solid', '80518c6037ee', None, None, None),
    ('snapjaw_bud', 'snapjaw bud', 'botão mandíbula', 'swamp', 'solid', 'af5cb579aee3', None, None, None),
    ('mossy_spear_statue', 'mossy spear statue', 'estátua musgosa da lança', 'swamp', 'solid', '926e3a58ab25', None, None, None),
    ('mossy_hooded_statue', 'mossy hooded statue', 'estátua musgosa encapuzada', 'swamp', 'solid', '6822ead45d24', None, None, None),
    ('mossy_hand_statue', 'mossy hand statue', 'estátua musgosa da mão', 'swamp', 'solid', '527c370894bd', None, None, None),
    ('vine_beast_skeleton', 'vine-wrapped beast skeleton', 'esqueleto de fera envolto em cipós', 'swamp', 'solid', '868401baf1d3', None, None, None),
    ('vine_skull', 'vine-wrapped skull', 'crânio envolto em cipós', 'swamp', 'solid', '67aa7c6c0187', None, None, None),
    ('vine_spine', 'vine-wrapped spine', 'espinha envolta em cipós', 'swamp', 'flat', '629afad2f714', None, None, None),
    ('crooked_moss_tree', 'crooked mossball tree', 'árvore torta de musgo', 'swamp', 'solid', 'bfcffac80106', None, None, None),
    ('twin_moss_tree', 'twin mossball tree', 'árvore dupla de musgo', 'swamp', 'solid', 'f6c9593c4297', None, None, None),
    ('black_toadstool_bed', 'black toadstool bed', 'canteiro de cogumelos negros', 'swamp', 'flat', '4f140eda225f', None, None, None),
    ('red_toadstool_cluster', 'red toadstool cluster', 'grupo de cogumelos vermelhos', 'swamp', 'solid', '0f9ce79470de', None, None, None),
    ('pink_coral_weed', 'pink coral weed', 'erva-coral rosa', 'swamp', 'solid', '7dbeacfb5b63', None, None, None),
    ('swamp_fern', 'swamp fern', 'samambaia do pântano', 'swamp', 'flat', '1b24c894b902', None, None, None),
    # the cave
    ('great_glowing_sapphire', 'great glowing sapphire', 'grande safira luminosa', 'cave', 'solid', 'aaa81d928fa0', None, None, (3, ICE)),
    ('glowing_sapphire_cluster', 'glowing sapphire cluster', 'grupo de safiras luminosas', 'cave', 'solid', 'd8504a947cd3', None, None, (2, ICE)),
    ('small_glowing_sapphire', 'small glowing sapphire', 'pequena safira luminosa', 'cave', 'solid', 'a412ca6fc3af', None, None, (1, ICE)),
    ('glowing_emerald_cluster', 'glowing emerald cluster', 'grupo de esmeraldas luminosas', 'cave', 'solid', '2a9bf5b28ebc', None, None, (2, GREEN)),
    ('small_glowing_emerald', 'small glowing emerald', 'pequena esmeralda luminosa', 'cave', 'solid', '4ed24e1d2811', None, None, (1, GREEN)),
    ('great_ember_bud_flower', 'great ember bud flower', 'grande flor de brotos em brasa', 'cave', 'solid', '8837b68d009e', None, None, (2, RED)),
    ('ember_bud_flower', 'ember bud flower', 'flor de brotos em brasa', 'cave', 'solid', 'ac2f98bd74e5', None, None, (1, RED)),
    ('ember_bud_sprig', 'ember bud sprig', 'raminho de brotos em brasa', 'cave', 'solid', '28ae2ccbe9cd', None, None, (1, RED)),
    ('great_lantern_flower', 'great lantern flower', 'grande flor-lanterna', 'cave', 'solid', 'aae66b7f06cd', None, None, (3, CANDLE)),
    ('lantern_flower', 'lantern flower', 'flor-lanterna', 'cave', 'solid', '53c2ffac2b2a', None, None, (2, CANDLE)),
    ('small_lantern_flower', 'small lantern flower', 'pequena flor-lanterna', 'cave', 'solid', '8993cbbe767c', None, None, (1, CANDLE)),
    ('frost_blossom_twig', 'frost blossom twig', 'galho de flores gélidas', 'cave', 'solid', '793f1ed03f54', None, None, None),
    ('glowing_lily', 'glowing lily', 'lírio luminoso', 'cave', 'solid', '298c7ebef256', None, None, (1, PINK)),
    ('small_glowing_lily', 'small glowing lily', 'pequeno lírio luminoso', 'cave', 'flat', 'a8c50168b719', None, None, (1, PINK)),
    ('frost_geyser_vents', 'frost geyser vents', 'fontes de gêiser gélido', 'cave', 'solid', '2caedb4db04f', None, None, (1, ICE)),
    ('frost_geyser', 'frost geyser', 'gêiser gélido', 'cave', 'solid', '79a9b2f2d04d', None, None, (1, ICE)),
    ('small_frost_geyser', 'small frost geyser', 'pequeno gêiser gélido', 'cave', 'solid', 'ebdd7a09f248', None, None, (1, ICE)),
    ('tome_pentacle', 'tome pentacle', 'pentáculo do tomo', 'cave', 'flat', '4d510d34cb8d', None, None, (2, FIRE)),
    ('rune_hexagram', 'rune hexagram', 'hexagrama rúnico', 'cave', 'flat', '2f93fada4f02', None, None, (2, FIRE)),
    ('rune_trigon', 'rune trigon', 'trígono rúnico', 'cave', 'flat', 'eb5d89c50eaf', None, None, (2, FIRE)),
    ('great_starcap_mushrooms', 'great starcap mushrooms', 'grandes cogumelos estrelados', 'cave', 'solid', '663245bd0da7', None, None, None),
    ('starcap_mushrooms', 'starcap mushrooms', 'cogumelos estrelados', 'cave', 'solid', '9daa2194eba8', None, None, None),
    ('rune_bear_statue', 'rune bear statue', 'estátua rúnica do urso', 'cave', 'solid', '5d8fff168403', None, None, (1, ICE)),
    ('rune_cat_statue', 'rune cat statue', 'estátua rúnica do felino', 'cave', 'solid', '8d6826e7a0b9', None, None, (1, ICE)),
    ('rune_wolf_statue', 'rune wolf statue', 'estátua rúnica do lobo', 'cave', 'solid', 'cea68bcc0d31', None, None, (1, ICE)),
    ('rune_stone_idol', 'rune stone idol', 'ídolo rúnico de pedra', 'cave', 'solid', '030f3fb5ce13', None, None, (1, ICE)),
    ('glowing_skull', 'glowing skull', 'caveira luminosa', 'cave', 'flat', '381725d6b525', None, None, (1, ICE)),
    ('great_glowing_skull', 'great glowing skull', 'grande caveira luminosa', 'cave', 'solid', '3158848b6a04', None, None, (1, ICE)),
    ('glowing_beast_skull', 'glowing beast skull', 'crânio de fera luminoso', 'cave', 'solid', '1d88e75ef9b9', None, None, (1, ICE)),
    ('ember_veined_rocks', 'ember-veined rocks', 'rochas com veios em brasa', 'cave', 'solid', 'f6deac4ec26b', None, None, (1, FIRE)),
    # the treasure
    ('oak_chest_closed', 'closed oak chest', 'arca de carvalho fechada', 'treasure', 'solid', T_CHESTS, (0, 0, 32, 32), None, None),
    ('ruby_eye_chest_closed', 'closed ruby-eyed chest', 'arca de olho de rubi fechada', 'treasure', 'solid', T_CHESTS, (32, 0, 64, 32), None, None),
    ('small_oak_chest_closed', 'closed small oak chest', 'arca pequena de carvalho fechada', 'treasure', 'solid', T_CHESTS, (64, 0, 96, 32), None, None),
    ('crimson_chest_closed', 'closed crimson chest', 'arca carmesim fechada', 'treasure', 'solid', T_CHESTS, (96, 0, 128, 32), None, None),
    ('frost_chest_closed', 'closed frost chest', 'arca gélida fechada', 'treasure', 'solid', T_CHESTS, (128, 0, 160, 32), None, None),
    ('banded_chest_closed', 'closed banded chest', 'arca cintada fechada', 'treasure', 'solid', T_CHESTS, (160, 0, 192, 32), None, None),
    ('bronze_tub_chest_closed', 'closed bronze tub chest', 'arca de tina de bronze fechada', 'treasure', 'solid', T_CHESTS, (192, 0, 224, 32), None, None),
    ('sapphire_chest_closed', 'closed sapphire chest', 'arca de safira fechada', 'treasure', 'solid', T_CHESTS, (224, 0, 256, 32), None, None),
    ('emerald_chest_closed', 'closed emerald chest', 'arca de esmeralda fechada', 'treasure', 'solid', T_CHESTS, (256, 0, 288, 32), None, None),
    ('obsidian_chest_closed', 'closed obsidian chest', 'arca de obsidiana fechada', 'treasure', 'solid', T_CHESTS, (288, 0, 320, 32), None, None),
    ('oak_chest_ajar', 'ajar oak chest', 'arca de carvalho entreaberta', 'treasure', 'solid', T_CHESTS, (0, 32, 32, 64), None, None),
    ('ruby_eye_chest_ajar', 'ajar ruby-eyed chest', 'arca de olho de rubi entreaberta', 'treasure', 'solid', T_CHESTS, (32, 32, 64, 64), None, None),
    ('small_oak_chest_ajar', 'ajar small oak chest', 'arca pequena de carvalho entreaberta', 'treasure', 'solid', T_CHESTS, (64, 32, 96, 64), None, None),
    ('crimson_chest_ajar', 'ajar crimson chest', 'arca carmesim entreaberta', 'treasure', 'solid', T_CHESTS, (96, 32, 128, 64), None, None),
    ('frost_chest_ajar', 'ajar frost chest', 'arca gélida entreaberta', 'treasure', 'solid', T_CHESTS, (128, 32, 160, 64), None, None),
    ('banded_chest_ajar', 'ajar banded chest', 'arca cintada entreaberta', 'treasure', 'solid', T_CHESTS, (160, 32, 192, 64), None, None),
    ('bronze_tub_chest_ajar', 'ajar bronze tub chest', 'arca de tina de bronze entreaberta', 'treasure', 'solid', T_CHESTS, (192, 32, 224, 64), None, None),
    ('sapphire_chest_ajar', 'ajar sapphire chest', 'arca de safira entreaberta', 'treasure', 'solid', T_CHESTS, (224, 32, 256, 64), None, None),
    ('emerald_chest_ajar', 'ajar emerald chest', 'arca de esmeralda entreaberta', 'treasure', 'solid', T_CHESTS, (256, 32, 288, 64), None, None),
    ('obsidian_chest_ajar', 'ajar obsidian chest', 'arca de obsidiana entreaberta', 'treasure', 'solid', T_CHESTS, (288, 32, 320, 64), None, None),
    ('oak_chest_gold', 'oak chest with gold', 'arca de carvalho com ouro', 'treasure', 'solid', T_CHESTS, (0, 64, 32, 96), None, None),
    ('ruby_eye_chest_gold', 'ruby-eyed chest with gold', 'arca de olho de rubi com ouro', 'treasure', 'solid', T_CHESTS, (32, 64, 64, 96), None, None),
    ('small_oak_chest_gold', 'small oak chest with gold', 'arca pequena de carvalho com ouro', 'treasure', 'solid', T_CHESTS, (64, 64, 96, 96), None, None),
    ('crimson_chest_gold', 'crimson chest with gold', 'arca carmesim com ouro', 'treasure', 'solid', T_CHESTS, (96, 64, 128, 96), None, None),
    ('frost_chest_gold', 'frost chest with gold', 'arca gélida com ouro', 'treasure', 'solid', T_CHESTS, (128, 64, 160, 96), None, None),
    ('banded_chest_gold', 'banded chest with gold', 'arca cintada com ouro', 'treasure', 'solid', T_CHESTS, (160, 64, 192, 96), None, None),
    ('bronze_tub_chest_gold', 'bronze tub chest with gold', 'arca de tina de bronze com ouro', 'treasure', 'solid', T_CHESTS, (192, 64, 224, 96), None, None),
    ('sapphire_chest_gold', 'sapphire chest with gold', 'arca de safira com ouro', 'treasure', 'solid', T_CHESTS, (224, 64, 256, 96), None, None),
    ('emerald_chest_gold', 'emerald chest with gold', 'arca de esmeralda com ouro', 'treasure', 'solid', T_CHESTS, (256, 64, 288, 96), None, None),
    ('obsidian_chest_gold', 'obsidian chest with gold', 'arca de obsidiana com ouro', 'treasure', 'solid', T_CHESTS, (288, 64, 320, 96), None, None),
    ('oak_chest_full', 'oak chest full of gold', 'arca de carvalho cheia de ouro', 'treasure', 'solid', T_CHESTS, (0, 96, 32, 128), None, None),
    ('ruby_eye_chest_full', 'ruby-eyed chest full of gold', 'arca de olho de rubi cheia de ouro', 'treasure', 'solid', T_CHESTS, (32, 96, 64, 128), None, None),
    ('small_oak_chest_full', 'small oak chest full of gold', 'arca pequena de carvalho cheia de ouro', 'treasure', 'solid', T_CHESTS, (64, 96, 96, 128), None, None),
    ('crimson_chest_full', 'crimson chest full of gold', 'arca carmesim cheia de ouro', 'treasure', 'solid', T_CHESTS, (96, 96, 128, 128), None, None),
    ('frost_chest_full', 'frost chest full of gold', 'arca gélida cheia de ouro', 'treasure', 'solid', T_CHESTS, (128, 96, 160, 128), None, None),
    ('banded_chest_full', 'banded chest full of gold', 'arca cintada cheia de ouro', 'treasure', 'solid', T_CHESTS, (160, 96, 192, 128), None, None),
    ('bronze_tub_chest_full', 'bronze tub chest full of gold', 'arca de tina de bronze cheia de ouro', 'treasure', 'solid', T_CHESTS, (192, 96, 224, 128), None, None),
    ('sapphire_chest_full', 'sapphire chest full of gold', 'arca de safira cheia de ouro', 'treasure', 'solid', T_CHESTS, (224, 96, 256, 128), None, None),
    ('emerald_chest_full', 'emerald chest full of gold', 'arca de esmeralda cheia de ouro', 'treasure', 'solid', T_CHESTS, (256, 96, 288, 128), None, None),
    ('obsidian_chest_full', 'obsidian chest full of gold', 'arca de obsidiana cheia de ouro', 'treasure', 'solid', T_CHESTS, (288, 96, 320, 128), None, None),
    # the cauldron
    ('ember_cauldron', 'ember cauldron', 'caldeirão em brasa', 'cauldron', 'solid', M_BOIL, (0, 0, 32, 32), (0, 64, 12), (2, FIRE)),
    ('frost_rim_cauldron', 'frost-rimmed cauldron', 'caldeirão de borda gélida', 'cauldron', 'solid', M_BOIL, (32, 0, 64, 32), (0, 64, 12), (2, ICE)),
    ('small_amber_cauldron', 'small amber cauldron', 'pequeno caldeirão âmbar', 'cauldron', 'solid', M_BOIL, (64, 0, 96, 32), (0, 64, 12), (2, CANDLE)),
    ('brass_cauldron', 'brass cauldron', 'caldeirão de latão', 'cauldron', 'solid', M_BOIL, (96, 0, 128, 32), (0, 64, 12), (2, CANDLE)),
    ('crystal_wing_cauldron', 'crystal-winged cauldron', 'caldeirão de asas de cristal', 'cauldron', 'solid', M_BOIL, (128, 0, 160, 32), (0, 64, 12), (2, ICE)),
    ('pink_brew_cauldron', 'pink brew cauldron', 'caldeirão de poção rosa', 'cauldron', 'solid', M_BOIL, (0, 32, 32, 64), (0, 64, 12), (2, PINK)),
    ('pumpkin_cauldron', 'pumpkin cauldron', 'caldeirão da abóbora', 'cauldron', 'solid', M_BOIL, (32, 32, 64, 64), (0, 64, 12), (2, VIOLET)),
    ('sprouting_cauldron', 'sprouting cauldron', 'caldeirão brotado', 'cauldron', 'solid', M_BOIL, (64, 32, 96, 64), (0, 64, 12), (2, GREEN)),
    ('spider_cauldron', 'spider cauldron', 'caldeirão da aranha', 'cauldron', 'solid', M_BOIL, (96, 32, 128, 64), (0, 64, 12), (2, SLIME)),
    ('demon_face_cauldron', 'demon-faced cauldron', 'caldeirão de rosto demoníaco', 'cauldron', 'solid', M_BOIL, (128, 32, 160, 64), (0, 64, 12), (2, RED)),
    # the chapel
    ('praying_maiden_statue', 'praying maiden statue', 'estátua da donzela orante', 'chapel', 'solid', H_STAT, (0, 0, 56, 80), (112, 0, 3), (2, CANDLE)),
    ('chapel_dragon_statue', 'chapel dragon statue', 'estátua do dragão da capela', 'chapel', 'solid', H_STAT, (56, 0, 112, 80), (112, 0, 3), (2, CANDLE)),
    ('chapel_blue_runner', 'chapel blue runner', 'passadeira azul da capela', 'chapel', 'flat', H_INT, (0, 6, 33, 123, 'blob'), None, None),
    ('long_chapel_pew', 'long chapel pew', 'banco longo da capela', 'chapel', 'solid', H_INT, (139, 5, 188, 21, 'blob'), None, None),
    ('short_chapel_pew', 'short chapel pew', 'banco curto da capela', 'chapel', 'solid', H_INT, (264, 5, 297, 21, 'blob'), None, None),
    ('tall_blue_flower_vase', 'tall blue flower vase', 'vaso alto de flores azuis', 'chapel', 'solid', H_INT, (39, 83, 59, 119, 'blob'), None, None),
    ('blue_flower_vase', 'blue flower vase', 'vaso de flores azuis', 'chapel', 'solid', H_INT, (136, 86, 153, 119, 'blob'), None, None),
    ('small_blue_flower_vase', 'small blue flower vase', 'vaso pequeno de flores azuis', 'chapel', 'solid', H_INT, (71, 87, 87, 119, 'blob'), None, None),
    ('lectern_table', 'lectern table with a book', 'mesa de leitura com livro', 'chapel', 'solid', H_INT, (261, 82, 298, 123, 'blob'), None, None),
    ('chapel_table', 'chapel table', 'mesa da capela', 'chapel', 'solid', H_INT, (261, 134, 298, 155, 'blob'), None, None),
    ('blue_saint_icon', 'blue saint icon', 'ícone de santo azul', 'chapel', 'flat', H_INT, (14, 132, 27, 151, 'blob'), None, None),
    ('red_saint_icon', 'red-haired saint icon', 'ícone de santo ruivo', 'chapel', 'flat', H_INT, (78, 132, 91, 151, 'blob'), None, None),
    ('dragon_stained_window', 'dragon stained glass window', 'vitral do dragão', 'chapel', 'flat', H_WALL, (27, 345, 69, 387, 'blob'), None, None),
    ('red_lancet_window', 'red lancet window', 'janela ogival vermelha', 'chapel', 'flat', H_WALL, (13, 350, 23, 392, 'blob'), None, None),
    ('golden_lancet_window', 'golden lancet window', 'janela ogival dourada', 'chapel', 'flat', H_WALL, (68, 402, 81, 443, 'blob'), None, None),
    ('narrow_stained_window', 'narrow stained window', 'vitral estreito', 'chapel', 'flat', H_WALL, (3, 402, 12, 443, 'blob'), None, None),
    ('chapel_candle_cluster', 'cluster of chapel candles', 'grupo de velas da capela', 'chapel', 'flat', H_CAND, (0, 0, 32, 32), (0, 32, 3), (2, CANDLE)),
    ('chapel_candle_pair', 'pair of chapel candles', 'par de velas da capela', 'chapel', 'flat', H_CAND, (32, 0, 64, 32), (0, 32, 3), (2, CANDLE)),
    ('chapel_candle', 'chapel candle', 'vela da capela', 'chapel', 'flat', H_CAND, (64, 0, 96, 32), (0, 32, 3), (1, CANDLE)),
    ('chapel_candelabra', 'chapel candelabra', 'candelabro da capela', 'chapel', 'solid', H_CDL, (0, 0, 32, 32), (32, 0, 3), (3, CANDLE)),
    ('chapel_altar', 'chapel altar with a tome', 'altar da capela com tomo', 'chapel', 'solid', H_ALT, (0, 0, 64, 32), (64, 0, 3), (2, CANDLE)),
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
    """the frames of a piece: one picture, the frame files of a tuple of src, or the n boxes of an animated sheet"""
    if isinstance(src, tuple):
        frames = [sheet_of(found, s, cache) for s in src]
    else:
        sheet = sheet_of(found, src, cache)
        if cut is None:
            frames = [sheet]
        else:
            x0, y0, x1, y1 = cut[:4]
            dx, dy, n = anim or (0, 0, 1)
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
    return t + (' step %d %d %d' % anim if anim else '')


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
        log('pack decor 4: %d items (%s; %d animated), %d out' % (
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
    head = ('# decor of seven object packs of pair %d (O915, gen_pack_decor4.py table --write): sha256 of the phases side by side '
            'as imported (gen_pack_decor4.strip_digest)\n' % PAIR)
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
        if len(srcs) != 1 or not all(len(s) == 12 and all(ch in '0123456789abcdef' for ch in s) for s in srcs):
            bad.append('%s: src %r (12 hex of the sha256 of a file)' % (k, r['src']))
        step = r['cut'].split(' step ')[1].split() if ' step ' in r['cut'] else None
        frames = int(step[2]) if step and len(step) == 3 and step[2].isdigit() else 1
        if (r['phases'] > 1) != bool(step) or r['phases'] != frames or not 1 <= r['phases'] <= 12 or \
                r['ms'] != (ANIM_MS if r['phases'] > 1 else 0):
            bad.append('%s: phases, ms and step' % k)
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
    lines = ['-- Generated by client/tools/sprites/gen_pack_decor4.py ids from client/tools/sprites/art_import/pack_decor4.csv. Do not edit.',
             '-- The decoration of seven object packs of client pair %d (O915): key -> server id (client' % PAIR,
             '-- id + 4000), kind (solid, flat), family (cursed, undead, swamp, cave, treasure, cauldron, chapel), part and ox / oy (a piece split into parts: lay part P at the whole',
             '-- piece\'s tile + ox, oy), w x h tiles, walk (false: it blocks its tile), lit, phases (an animated loop), the English',
             '-- name and its pt-BR name. The items exist in items.otb / items.xml only from chaosClientPair %d (install step' % PAIR,
             '-- `packdecor4`). Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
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
            bad.append('%s is stale (run gen_pack_decor4.py ids)' % os.path.basename(ids))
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
            bad.append('the table is not the table of the packs (run gen_pack_decor4.py table --src ... --write)')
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
        w.writerow([r['key'], 'item', 'decor', r['name'], 'packdecor4/%s' % r['key'], 0, 0, r['w'], r['h'], 1, r['phases'],
                    r['flags'], 'new', '', extra])
    return out.getvalue()


def build(dat, spr, out_dir, srcs, expect_md5=None, table=TABLE, sums=SUMS, expect=None, log=print):
    """blank items up to FIRST - 1, then every row as a new item (import_art_things.py --first-item); every other byte
    stays. `expect`: the input's last item must be this one (pair 113: PREV_LAST, the last O914 icon)"""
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
        raise SystemExit('refused: the input has %d items, want %d (pair 113)' % (last, expect))
    if last >= FIRST:
        raise SystemExit('refused: the input has %d items, already at or past %d (pair 114 or later?)' % (last, FIRST))
    drawn = pictures(rows, srcs, read_sums(sums))
    work = tempfile.mkdtemp(prefix='pack_decor4_', dir=os.path.dirname(os.path.abspath(out_dir)) or '.')
    try:
        os.makedirs(os.path.join(work, 'packdecor4'))
        for r in rows:
            Image.fromarray(strip(drawn[r['key']]), 'RGBA').save(os.path.join(work, 'packdecor4', r['key'] + '.png'))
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
    log('pack decor 4: %d items %d..%d appended%s' % (len(rows), FIRST, FIRST + len(rows) - 1,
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
        return ['the pair ends at item %d: the decor of seven object packs (%d..) is not in it' % (last, rows[0]['client_id'])], []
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
    dr.text((10, 6), 'pair %d decor of seven object packs: %d items at 1x and 2x' % (PAIR, len(rows)), fill=(230, 220, 200))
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
            print('pack decor 4 check: %d items, %d out%s, %s' % (len(rows), len(outs), ' (packs read)' if srcs else '',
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
                print('pack decor 4 ids: %s' % ('current' if cur == text else 'stale (run gen_pack_decor4.py ids)'))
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
            print('pack decor 4 live: %d items, %d problems' % (n, len(bad)))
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
