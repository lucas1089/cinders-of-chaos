#!/usr/bin/env python3
"""Concept table of the scenario panel of our map editor (O824).

    python3 -I server/tools/gen_editor_scenarios.py [--out FILE] [--check]

Writes mapeditor/data/1098/cinders/cinders_scenarios.json. The editor's scenario panel (patch 0018,
editor/map/mapview_scenario.cpp and the core editor/core/cindersscenario.h) reads it: each concept has the words of a
prompt in English and pt-BR, a role (area, path, water, river), its grounds with weights, its decoration groups with a
density per tile, and the noise numbers of its patches. mapeditor/tools/merge_brushes.py copies it into the editor's
data/1098/cinders/ (the build workflow and the Windows package run it). --check fails when the committed file
differs from what this script writes (CI).

The ids come from our tables, never from a hand list of ids:
  mapeditor/data/1098/cinders/cinders_brushes.json   our 12 pack grounds (grass, forest, desert, beach, snow, road)
  server/data/scripts/chaos/areagen_config.lua        the area planner families (cave, earth, lava, mud, mountain,
                                                      flagstone), the pack's deep water and its 19 shore pieces
  server/tools/areaplan/decor_kits.json               the planner's decoration groups (ids, blocking or not)
  server/data/items/art_items.csv                     the pack trees by family (2x2 ones only)
  server/tools/editor_scripts/cinders_editor.lua      NOISE_PRESETS: the noise scale and smoothing of cave, lava,
                                                      highland and mire
What this script decides (CONCEPTS below): which ground and groups each concept takes and the densities. Every id is
a server id (the editor places server ids). Grounds of a stock brush (cave, earth, lava, mountain) and our 12 brushes
are bordered by the editor's border logic; mud, flagstone and the deep water have no editor brush, so the panel lays
no border on them (the water gets our shore pieces from the core instead).

Theme palettes (O836): it also writes mapeditor/data/1098/cinders/cinders_themes.json in the editor's tilesets format,
{"collection": {"Cinders theme: NAME": [server ids]}}, which merge_brushes.py merges into the editor's tilesets.json
(the Collections palette of the editor):
  "area THEME"   one per theme of areagen_config.lua `themes` (its `dark` variant left out): the top ground of each
                 family it names (floor, rock, room and boss floors, patches, pools), then its decoration, obstacle,
                 light and prop items by weight, most first
  "kit KIT"      one per decoration kit of decor_kits.json: its groups by the weight of their slots, a group's ids
                 together in its order
  "area grounds" the top ground of every family of the area planner
At most 64 ids a palette, no repeat. --check covers both files."""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BRUSHES = os.path.join(ROOT, 'mapeditor', 'data', '1098', 'cinders', 'cinders_brushes.json')
AREAGEN = os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua')
KITS = os.path.join(ROOT, 'server', 'tools', 'areaplan', 'decor_kits.json')
ART_ITEMS = os.path.join(ROOT, 'server', 'data', 'items', 'art_items.csv')
EDITOR_LUA = os.path.join(ROOT, 'server', 'tools', 'editor_scripts', 'cinders_editor.lua')
OUT = os.path.join(ROOT, 'mapeditor', 'data', '1098', 'cinders', 'cinders_scenarios.json')
FORGE_OBJECTS = os.path.join(ROOT, 'server', 'data', 'items', 'forge_objects.csv')
THEMES_OUT = os.path.join(ROOT, 'mapeditor', 'data', '1098', 'cinders', 'cinders_themes.json')
THEME_CATEGORY = 'collection'
THEME_PREFIX = 'Cinders theme: '
THEME_LIMIT = 64

# ground sources: ('brush', NAME of cinders_brushes.json) or ('family', NAME of areagen_config.lua families) or
# ('water', NAME of areagen_config.lua water.families)
# decor: (group of decor_kits.json | 'trees:FAMILY,FAMILY' of art_items.csv, density per inner tile)
# noise: a NOISE_PRESETS name of cinders_editor.lua (scale and smooth) or (scale, smooth)
CONCEPTS = [
    {'key': 'grass', 'words': ['grass', 'grama', 'plains', 'planicie', 'campo', 'meadow', 'prado'],
     'role': 'area', 'ground': ('brush', 'cinders thick lush grass'),
     'decor': [('grass_tufts', 0.06), ('flowers', 0.025), ('bushes', 0.012)], 'noise': (10, 2), 'share': 0.32,
     'colour': '#4f8a3a'},
    {'key': 'forest', 'words': ['forest', 'floresta', 'woods', 'mata', 'bosque', 'trees', 'arvore'],
     'role': 'area', 'ground': ('brush', 'cinders dense grass'),
     'decor': [('trees:broadleaf,conifer,autumn', 0.11), ('bushes', 0.04), ('ferns', 0.035), ('grass_tufts', 0.05),
               ('small_mushrooms', 0.012)], 'noise': (9, 2), 'share': 0.32, 'colour': '#2f6a2a'},
    {'key': 'cave', 'words': ['cave', 'caverna', 'caves', 'gruta', 'caverns'],
     'role': 'area', 'ground': ('family', 'cave'),
     'decor': [('pebbles', 0.05), ('stalagmites', 0.03), ('small_mushrooms', 0.015), ('boulders', 0.01)],
     'noise': 'cave', 'share': 0.34, 'colour': '#6b5a48'},
    {'key': 'earth', 'words': ['earth', 'terra', 'rock', 'rocha', 'pedra'],
     'role': 'area', 'ground': ('family', 'earth'), 'decor': [], 'noise': 'cave', 'share': 0.30,
     'colour': '#3a2f26'},
    {'key': 'desert', 'words': ['desert', 'deserto', 'dunes', 'dunas'],
     'role': 'area', 'ground': ('brush', 'cinders fine sand'),
     'decor': [('dry_grass', 0.025), ('pebbles', 0.02), ('trees:palm', 0.008), ('ruddy_rocks', 0.006)],
     'noise': (11, 2), 'share': 0.30, 'colour': '#d8c27a'},
    {'key': 'beach', 'words': ['beach', 'praia', 'shore', 'litoral', 'areia', 'sand'],
     'role': 'area', 'ground': ('brush', 'cinders fine sand'),
     'decor': [('trees:palm', 0.02), ('pebbles', 0.015)], 'noise': (8, 2), 'share': 0.25, 'colour': '#e6d394'},
    {'key': 'swamp', 'words': ['swamp', 'pantano', 'mire', 'marsh', 'brejo', 'mangue', 'lamaçal', 'lama'],
     'role': 'area', 'ground': ('family', 'mud'),
     'decor': [('swamp_reeds', 0.05), ('swamp_lichen', 0.03), ('trees:swamp,dead', 0.03), ('high_grass', 0.03),
               ('rotten_plants', 0.01)], 'noise': 'mire', 'share': 0.32, 'colour': '#4d5a35'},
    {'key': 'lava', 'words': ['lava', 'magma', 'vulcao', 'volcano'],
     'role': 'area', 'ground': ('family', 'lava'),
     'decor': [], 'noise': 'lava', 'share': 0.25, 'colour': '#c8461e'},
    {'key': 'snow', 'words': ['snow', 'neve', 'ice', 'gelo', 'frozen', 'tundra', 'inverno', 'winter'],
     'role': 'area', 'ground': ('brush', 'cinders fresh snow'),
     'decor': [('snow_bits', 0.04), ('snowy_stones', 0.02), ('trees:frost', 0.03), ('snowy_dead_trees', 0.012)],
     'noise': (10, 2), 'share': 0.30, 'colour': '#e8eef4'},
    {'key': 'ruins', 'words': ['ruins', 'ruinas', 'ruina', 'ruin', 'escombros'],
     'role': 'area', 'ground': ('family', 'flagstone'),
     'decor': [('rubble', 0.05), ('broken_pillars', 0.025), ('debris_grey', 0.05)], 'noise': (6, 3),
     'share': 0.22, 'colour': '#8a8478'},
    {'key': 'mountain', 'words': ['mountain', 'montanha', 'mountains', 'serra', 'hills', 'morro', 'highland'],
     'role': 'area', 'ground': ('family', 'mountain'), 'decor': [], 'noise': 'highland', 'share': 0.22,
     'colour': '#5d5148'},
    {'key': 'road', 'words': ['road', 'estrada', 'caminho', 'path', 'trilha', 'trail', 'rua'],
     'role': 'path', 'ground': ('brush', 'cinders flagstone floor'), 'decor': [], 'noise': (10, 0), 'width': 2,
     'colour': '#9c8e74'},
    {'key': 'river', 'words': ['river', 'rio', 'stream', 'riacho', 'corrego'],
     'role': 'river', 'ground': ('water', 'water_deep'), 'decor': [], 'noise': (10, 0), 'width': 3,
     'colour': '#2d5f8c'},
    {'key': 'water', 'words': ['water', 'agua', 'lake', 'lago', 'pond', 'lagoa', 'sea', 'mar'],
     'role': 'water', 'ground': ('water', 'water_deep'), 'decor': [], 'noise': (9, 3), 'share': 0.25,
     'colour': '#2d5f8c'},
    # the abyss and the astral heaven (O1121); `piece:` names one object of server/data/items/forge_objects.csv
    {'key': 'abyss', 'words': ['abyss', 'abismo', 'basalt', 'basalto'],
     'role': 'area', 'ground': ('brush', 'cinders abyssal basalt'),
     'decor': [('piece:ab_skull', 0.02), ('piece:ab_claws', 0.012), ('piece:ab_spikes', 0.012), ('piece:ab_skull_heap', 0.006),
               ('piece:ab_brazier', 0.008)], 'noise': 'cave', 'share': 0.34, 'colour': '#2b2430'},
    {'key': 'flesh', 'words': ['flesh', 'carne', 'visceras'],
     'role': 'area', 'ground': ('brush', 'cinders living flesh'),
     'decor': [('piece:ab_eggs', 0.03), ('piece:ab_maw', 0.02)], 'noise': (8, 2), 'share': 0.25, 'colour': '#8c1f2e'},
    {'key': 'souls', 'words': ['souls', 'almas', 'drowned', 'afogados'],
     'role': 'area', 'ground': ('brush', 'cinders ice of the drowned souls'), 'decor': [], 'noise': (8, 2), 'share': 0.22, 'colour': '#123b4c'},
    {'key': 'astral', 'words': ['astral', 'heaven', 'ceu', 'paraiso'],
     'role': 'area', 'ground': ('brush', 'cinders astral marble'),
     'decor': [('piece:as_column', 0.006), ('piece:as_brazier', 0.008), ('piece:as_crystal', 0.006), ('piece:as_angel', 0.003),
               ('piece:as_feathers', 0.01)], 'noise': (10, 3), 'share': 0.34, 'colour': '#d9d9ea'},
    {'key': 'cloud', 'words': ['cloud', 'clouds', 'nuvem', 'nuvens'],
     'role': 'area', 'ground': ('brush', 'cinders heaped cloud'), 'decor': [('piece:as_feathers', 0.01)], 'noise': (8, 3), 'share': 0.28,
     'colour': '#eef6ff'},
    {'key': 'magma_sea', 'words': ['brasa', 'fornalha', 'furnace'],
     'role': 'water', 'ground': ('brush', 'cinders drifting magma'), 'decor': [], 'noise': (9, 3), 'share': 0.25, 'colour': '#d8501a'},
    # the land of rot and the blighted crypt (O1170)
    {'key': 'rot', 'words': ['rot', 'podridao', 'podre', 'apodrecida'],
     'role': 'area', 'ground': ('brush', 'cinders dead meat'),
     'decor': [('piece:rl_drops_a', 0.02), ('piece:rl_drops_b', 0.02), ('piece:rl_boils_small', 0.008), ('piece:rl_ribs', 0.006), ('piece:rl_knot', 0.008),
               ('piece:rl_maw_small', 0.006)], 'noise': 'cave', 'share': 0.34, 'colour': '#371019'},
    {'key': 'blood_sea', 'words': ['blood', 'sangue'],
     'role': 'water', 'ground': ('brush', 'cinders sea of blood'), 'decor': [], 'noise': (9, 3), 'share': 0.25, 'colour': '#8f0d12'},
    {'key': 'blight', 'words': ['blight', 'infestada', 'infestacao', 'praga'],
     'role': 'area', 'ground': ('brush', 'cinders blighted crypt slabs'),
     'decor': [('piece:tc_stud', 0.006), ('piece:tc_bloom', 0.006), ('piece:tc_bloom_small', 0.01), ('piece:tc_rubble', 0.008), ('piece:tc_column', 0.004)],
     'noise': (10, 3), 'share': 0.34, 'colour': '#1a2620'},
    {'key': 'acid', 'words': ['acid', 'acido'],
     'role': 'water', 'ground': ('brush', 'cinders seething acid'), 'decor': [], 'noise': (9, 3), 'share': 0.25, 'colour': '#4fc21a'},
    {'key': 'night', 'words': ['night', 'noite', 'stars', 'estrelas'],
     'role': 'water', 'ground': ('brush', 'cinders starry night below'), 'decor': [], 'noise': (9, 3), 'share': 0.25, 'colour': '#0e1638'},
]
JOINERS = ['with', 'com', 'and', 'e', 'plus', 'mais', 'of', 'de', 'do', 'da', 'in', 'em', 'no', 'na', 'over',
           'sobre', 'cheio', 'full', 'some', 'algumas', 'alguns']
STOPWORDS = ['a', 'an', 'the', 'o', 'os', 'as', 'um', 'uma', 'small', 'big', 'little', 'pequeno', 'pequena',
             'grande', 'area', 'zone', 'zona', 'complete', 'completa', 'completo', 'generate', 'gerar', 'gere',
             'create', 'criar', 'crie', 'make', 'faca']
BELOW = {'open': 'cave', 'solid': 'earth', 'openShare': 0.55}
PATH_BASE = 'grass'

# Full hunts of the scenario panel (O845, editor/core/cindershunt.h). A hunt prompt holds a hunt word; in a hunt
# prompt a theme or recipe word wins over a concept word of the same spelling ("cave" is the inner cave, "lake" the
# theme's liquid). Monsters: every monster of the bounty pool (bounty_pool.lua `hunt`, generated from the installed
# map's spawns) whose name holds one of the theme's words, with its estimated hunting level; at most HUNT_MONSTERS a
# theme, spread over the levels.
POOL = os.path.join(ROOT, 'server', 'data', 'scripts', 'chaos', 'bounty_pool.lua')
HUNT_MONSTERS = 40
HUNT_WORDS = ['hunt', 'hunts', 'hunting', 'caca', 'cacas', 'cacada', 'cacadas']
LEVEL_WORDS = ['level', 'nivel', 'lvl', 'lv', 'nv']
HUNT_ROCK = 'mountain'
HUNT_HAZARDS = ['lava']
HUNT_STAIRS = {'north': 3687, 'west': 3688, 'top': 411}   # the area planner's stair brush (area_plan_core.py)
# pt-BR monster words of a plain prompt (O883, cindersmonsterword.h): the singular, without accents, to a word of the
# pool's English names ("porcos" folds to porco -> pig: Vampire Pig). Each target must be a word of a pool name.
HUNT_ALIASES = {
    'lobo': 'wolf', 'urso': 'bear', 'porco': 'pig', 'javali': 'boar', 'elfo': 'elf', 'aranha': 'spider',
    'esqueleto': 'skeleton', 'rato': 'rat', 'orc': 'orc', 'troll': 'troll', 'dragao': 'dragon', 'goblin': 'goblin',
    'zumbi': 'zombie', 'carnical': 'ghoul', 'morcego': 'bat', 'cobra': 'snake', 'demonio': 'demon', 'fantasma': 'ghost',
    'ciclope': 'cyclops', 'minotauro': 'minotaur', 'anao': 'dwarf', 'cervo': 'deer', 'coelho': 'rabbit',
    'escorpiao': 'scorpion', 'vespa': 'wasp', 'caranguejo': 'crab', 'pinguim': 'penguin', 'texugo': 'badger',
    'gamba': 'skunk',
}
HUNT_SPAWN_TIME = 60
RECIPES = [
    {'key': 'ridge', 'words': ['ridge', 'crista', 'cordilheira', 'espinhaco'], 'chip': '+ridge'},
    {'key': 'jagged', 'words': ['jagged', 'rugged', 'sharp', 'pontiaguda', 'pontiagudo', 'escarpada', 'escarpado'],
     'chip': '+jagged'},
    {'key': 'flat', 'words': ['flat', 'plateau', 'plana', 'plano', 'planalto', 'mesa'], 'chip': '+flat plateau'},
    {'key': 'twin', 'words': ['twin', 'twins', 'double', 'gemea', 'gemeas', 'dupla', 'duplo'], 'chip': '+twin'},
    {'key': 'crater', 'words': ['crater', 'cratera'], 'chip': '+crater'},
    {'key': 'ramps', 'words': ['ramps', 'ramp', 'rampa', 'rampas'], 'chip': '+with ramps'},
    {'key': 'stairs', 'words': ['stairs', 'stair', 'escada', 'escadas'], 'chip': '+with stairs'},
    {'key': 'cave', 'words': ['cave', 'caves', 'caverna', 'gruta', 'interior', 'inside', 'dentro'], 'chip': '+with cave'},
    {'key': 'dense', 'words': ['dense', 'packed', 'denso', 'densa', 'lotado', 'lotada'], 'chip': '+dense'},
    {'key': 'lake', 'words': ['lake', 'lago', 'pool', 'poca'], 'chip': '+with lake'},
    {'key': 'boss', 'words': ['boss', 'chefe', 'chefao'], 'chip': '+boss'},
]
# key, phrase, words, base concepts, top, tunnel, liquid, monster name words, decor (ground, cave, top) by kit group
HUNT_THEMES = [
    {'key': 'dragon', 'phrase': 'dragon mountain',
     'words': ['dragon', 'dragons', 'dragao', 'dragoes', 'drake', 'drakes', 'wyrm', 'wyrms'],
     'base': ['earth', 'lava'], 'top': 'earth', 'tunnel': 'cave', 'liquid': 'lava',
     'monsters': ['Dragon', 'Drake', 'Wyrm'],
     'decor': [('bone_heap', 0.006), ('rib_bones', 0.01), ('small_bones', 0.02), ('ruddy_rocks', 0.01),
               ('ashes', 0.015)],
     'caveDecor': [('stalagmites', 0.03), ('pebbles', 0.04), ('small_bones', 0.015)],
     'topDecor': [('jagged_stone', 0.012), ('rock_spikes', 0.01), ('pebbles', 0.03)]},
    {'key': 'volcano', 'phrase': 'volcano',
     'words': ['volcano', 'volcanic', 'vulcao', 'vulcanica', 'vulcanico', 'fire', 'fogo', 'inferno'],
     'base': ['earth', 'lava'], 'top': 'earth', 'tunnel': 'cave', 'liquid': 'lava',
     'monsters': ['Fire', 'Lava', 'Magma', 'Ember', 'Flame', 'Blaze', 'Hellhound', 'Hellfire', 'Inferno'],
     'decor': [('lava_holes', 0.008), ('sulphur_stones', 0.012), ('sulphur_small', 0.02), ('ashes', 0.02),
               ('debris_red', 0.02), ('red_stalagmites', 0.008)],
     'caveDecor': [('red_crystals', 0.01), ('red_stalagmites', 0.02), ('ashes', 0.02)],
     'topDecor': [('sulphur_small', 0.02), ('lava_holes', 0.006), ('ruddy_rocks', 0.01)]},
    {'key': 'ice', 'phrase': 'ice mountain',
     'words': ['ice', 'gelo', 'frost', 'frozen', 'congelada', 'congelado', 'glacier', 'geleira', 'winter', 'inverno'],
     'base': ['snow', 'water'], 'top': 'snow', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Frost', 'Ice', 'Winter', 'Polar', 'Yeti', 'Glacier', 'Snow', 'Penguin'],
     'decor': [('ice_stones', 0.015), ('ice_blocks', 0.006), ('icicles', 0.008), ('snow_bits', 0.03),
               ('snowy_stones', 0.01)],
     'caveDecor': [('ice_pillar', 0.01), ('icicles', 0.02), ('ice_light', 0.004)],
     'topDecor': [('snow_bits', 0.03), ('ice_stones', 0.01)]},
    {'key': 'desert', 'phrase': 'desert mountain',
     'words': ['desert', 'deserto', 'saara', 'sahara', 'scarab', 'escaravelho'],
     'base': ['desert'], 'top': 'desert', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Sand', 'Scarab', 'Scorpion', 'Mummy', 'Nomad', 'Desert', 'Dune', 'Pharaoh', 'Djinn'],
     'decor': [('dry_grass', 0.02), ('ruddy_rocks', 0.01), ('orange_rubble', 0.01), ('small_bones', 0.01),
               ('cracks', 0.01)],
     'caveDecor': [('sarcophagi', 0.004), ('stone_coffins', 0.004), ('pebbles', 0.03)],
     'topDecor': [('ruddy_rocks', 0.01), ('dry_grass', 0.02)]},
    {'key': 'forest', 'phrase': 'forest hill',
     'words': ['forest', 'floresta', 'woods', 'mata', 'bosque', 'jungle', 'selva', 'wild', 'selvagem'],
     'base': ['grass', 'forest', 'river'], 'top': 'grass', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Wolf', 'Bear', 'Boar', 'Elf', 'Deer', 'Druid', 'Dryad', 'Treant', 'Wasp', 'Lion', 'Tiger'],
     'decor': [('flowers', 0.02), ('ferns', 0.02), ('mushroom_stalks', 0.005), ('big_mushrooms', 0.004)],
     'caveDecor': [('glow_mushrooms_big', 0.004), ('small_mushrooms', 0.02), ('pebbles', 0.03)],
     'topDecor': [('grass_tufts', 0.04), ('bushes', 0.01), ('flowers', 0.015)]},
    {'key': 'undead', 'phrase': 'crypt hill',
     'words': ['undead', 'mortos', 'crypt', 'cripta', 'tomb', 'tumba', 'graveyard', 'cemetery', 'cemiterio',
               'necropolis', 'necropole'],
     'base': ['earth', 'ruins'], 'top': 'earth', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Skeleton', 'Ghoul', 'Undead', 'Zombie', 'Vampire', 'Lich', 'Mummy', 'Ghost', 'Banshee',
                  'Revenant', 'Bone', 'Grave', 'Crypt', 'Wraith', 'Specter', 'Spectre'],
     'decor': [('grave_stones', 0.01), ('grave', 0.006), ('skull_pillar', 0.004), ('small_bones', 0.02),
               ('dead_trees', 0.006)],
     'caveDecor': [('stone_coffins', 0.006), ('sarcophagi', 0.004), ('bone_heap', 0.006)],
     'topDecor': [('grave_stones', 0.01), ('small_bones', 0.02)]},
    {'key': 'swamp', 'phrase': 'swamp hill',
     'words': ['swamp', 'pantano', 'bog', 'toxic', 'toxico', 'venenoso'],
     'base': ['swamp', 'water'], 'top': 'grass', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Swamp', 'Bog', 'Slime', 'Frog', 'Toad', 'Crocodile', 'Hydra', 'Lizard', 'Serpent', 'Mud'],
     'decor': [('swamp_gnarls', 0.008), ('swamp_claw', 0.006), ('rotten_plants', 0.01), ('mud_stone', 0.01),
               ('mud_debris', 0.015)],
     'caveDecor': [('glow_mushrooms_big', 0.004), ('swamp_lichen', 0.03)],
     'topDecor': [('high_grass', 0.02), ('swamp_reeds', 0.015)]},
    {'key': 'orc', 'phrase': 'orc mountain',
     'words': ['orc', 'orcs', 'orcish', 'goblin', 'goblins', 'troll', 'trolls'],
     'base': ['earth', 'grass'], 'top': 'earth', 'tunnel': 'cave', 'liquid': 'water',
     'monsters': ['Orc', 'Goblin', 'Troll', 'Cyclops', 'Minotaur', 'Ogre'],
     'decor': [('crates', 0.004), ('barrels', 0.004), ('debris_grey', 0.02), ('stone_pile_small', 0.01)],
     'caveDecor': [('pebbles', 0.03), ('stalagmites', 0.02), ('crates', 0.003)],
     'topDecor': [('stone_pile_small', 0.01), ('pebbles', 0.03)]},
]


def read_brush_grounds(path=BRUSHES):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return {name: [[int(i), int(w)] for i, w in g['items']] for name, g in data['grounds'].items()}


def lua_block(text, name, start=0):
    """the text of the table `name = { ... }` (balanced braces) after `start`"""
    m = re.compile(r'\b' + re.escape(name) + r'\s*=\s*\{').search(text, start)
    if not m:
        raise ValueError('no table %s' % name)
    depth, i = 0, m.end() - 1
    while i < len(text):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[m.end():i], m.end()
        i += 1
    raise ValueError('unbalanced table %s' % name)


def after_sky(text, start=0):
    """the place after the pair-gated `sky` block (O857), `cryptkit` block (O886), `realms` block (O863), `nature` block
    (O880), `tworealms` and `rotrealms` blocks (O1121, O1170) and `skykit` block (O885) of areagen_config.lua, whose own families and themes tables are not the planner's;
    `start` when there are none"""
    pos = start
    for name in ('sky', 'cryptkit', 'realms', 'nature', 'tworealms', 'rotrealms', 'skykit'):
        try:
            block, bpos = lua_block(text, name, pos)
        except ValueError:
            continue
        pos = max(pos, bpos + len(block))
    return pos


def read_areagen(path=AREAGEN):
    """{'families': {name: [[id, w], ...]}, 'water': {name: [[id, w]]}, 'shore': {piece: id}}"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    water, wpos = lua_block(text, 'water')
    wfam, _ = lua_block(water, 'families')
    shore, _ = lua_block(water, 'shore')
    out = {'families': {}, 'water': {}, 'shore': {}}
    # the top-level families table comes after the water block and after the
    # pair-gated sky block of O857 (its own families table is not the planner's)
    fams, _ = lua_block(text, 'families', after_sky(text, wpos + len(water)))
    for target, block in (('families', fams), ('water', wfam)):
        for m in re.finditer(r'\b(\w+)\s*=\s*\{', block):
            try:
                body, _ = lua_block(block, m.group(1), m.start())
            except ValueError:
                continue
            if 'grounds' not in body or m.group(1) in out[target]:
                continue
            grounds, _ = lua_block(body, 'grounds')
            pairs = [[int(a), int(b)] for a, b in re.findall(r'\{\s*(\d+)\s*,\s*(\d+)\s*\}', grounds)]
            if pairs:
                out[target][m.group(1)] = pairs
    for k, v in re.findall(r'\b(\w+)\s*=\s*(\d+)', shore):
        out['shore'][k] = int(v)
    return out


def read_noise_presets(path=EDITOR_LUA):
    with open(path, encoding='utf-8') as f:
        text = f.read()
    block, _ = lua_block(text, 'NOISE_PRESETS')
    out = {}
    for name, body in re.findall(r'\b(\w+)\s*=\s*\{(bands.*?)\}\s*,?\s*\n', block):
        scale = re.search(r'scale\s*=\s*(\d+)', body)
        smooth = re.search(r'smooth\s*=\s*(\d+)', body)
        if scale:
            out[name] = (int(scale.group(1)), int(smooth.group(1)) if smooth else 0)
    return out


def read_kits(path=KITS):
    with open(path, encoding='utf-8') as f:
        return json.load(f)['groups']


def read_trees(path=ART_ITEMS):
    """{family: [server ids of the 2x2 trees]}"""
    out = {}
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['kind'] != 'tree' or r['size'] != '2x2':
                continue
            extra = dict(kv.split('=', 1) for kv in r['extra'].split(';') if '=' in kv)
            out.setdefault(extra.get('family', ''), []).append(int(r['server_id']))
    return out


def top_tables(block):
    """[(name, body)] of the tables `name = { ... }` at the top level of a Lua table body"""
    out, depth, i = [], 0, 0
    pat = re.compile(r'\b(\w+)\s*=\s*\{')
    while i < len(block):
        ch = block[i]
        if ch == '-' and block.startswith('--', i):
            j = block.find('\n', i)
            i = len(block) if j < 0 else j
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif depth == 0:
            m = pat.match(block, i)
            if m and (i == 0 or not (block[i - 1].isalnum() or block[i - 1] == '_')):
                body, end = lua_block(block, m.group(1), i)
                out.append((m.group(1), body))
                i = end + len(body) + 1
                continue
        i += 1
    return out


def read_area_themes(path=AREAGEN):
    """{theme: {'families': [names in order], 'items': {id: weight}}} of areagen_config.lua `themes`, the `dark`
    variant left out (it names art of later pairs by key, not by id)"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    block, _ = lua_block(text, 'themes', after_sky(text))
    out = {}
    for name, body in top_tables(block):
        if 'dark' in dict(top_tables(body)):
            inner, pos = lua_block(body, 'dark')
            start = body.rfind('dark', 0, pos)
            body = body[:start] + body[pos + len(inner) + 1:]
        fams = []
        for key in ('floor', 'rock', 'bossFloor'):
            m = re.search(r'\b%s\s*=\s*"(\w+)"' % key, body)
            if m:
                fams.append(m.group(1))
        m = re.search(r'\broomFloors\s*=\s*\{([^}]*)\}', body)
        if m:
            fams += re.findall(r'"(\w+)"', m.group(1))
        fams += re.findall(r'\bfamily\s*=\s*"(\w+)"', body)
        items = {}
        for key in ('scatter', 'items'):
            for m in re.finditer(r'\b%s\s*=\s*\{' % key, body):
                inner, _ = lua_block(body, key, m.start())
                for i, w in re.findall(r'\{\s*(\d+)\s*,\s*(\d+)\s*\}', inner):
                    items[int(i)] = items.get(int(i), 0) + int(w)
        out[name] = {'families': list(dict.fromkeys(fams)), 'items': items}
    if not out:
        raise ValueError('no area themes')
    return out


def read_kit_table(path=KITS):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    return data['kits'], data['groups']


def theme_ids(grounds, weighted):
    """grounds first (in order), then the items by weight, most first (ties by id); no repeat, at most THEME_LIMIT"""
    ids = list(dict.fromkeys(grounds))
    for i, _ in sorted(weighted.items(), key=lambda kv: (-kv[1], kv[0])):
        if i not in ids:
            ids.append(i)
    return ids[:THEME_LIMIT]


def build_themes(areagen=None, area_themes=None, kits=None):
    """{"collection": {"Cinders theme: ...": [server ids]}}: the theme palettes of the editor (O836) in the editor's
    tilesets format. One palette a theme of the area generator (the top ground of each of its families, then its
    decoration, obstacles, lights and props by weight), one a decoration kit of the area planner (its groups by the
    weight of their slots), and one of every family's top ground."""
    areagen = read_areagen() if areagen is None else areagen
    area_themes = read_area_themes() if area_themes is None else area_themes
    kits, groups = read_kit_table() if kits is None else kits
    fams = areagen['families']

    def top(name, where):
        if name not in fams:
            raise ValueError('%s: no ground family %s' % (where, name))
        return max(fams[name], key=lambda p: (p[1], -p[0]))[0]

    palettes = {}
    for name, t in sorted(area_themes.items()):
        grounds = [top(f, 'area theme ' + name) for f in t['families']]
        ids = theme_ids(grounds, t['items'])
        if len(ids) < 2:
            raise ValueError('area theme %s: fewer than 2 ids' % name)
        palettes[THEME_PREFIX + 'area ' + name] = ids
    for name, slots in sorted(kits.items()):
        weight = {}
        for slot, rows in slots.items():
            if isinstance(rows, dict):  # a hall's named pieces
                rows = [[g, 1] for gs in rows.values() if isinstance(gs, list) for g in gs if isinstance(g, str)]
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, list) or not row or not isinstance(row[0], str):
                    continue
                g, w = row[0], (row[1] if len(row) > 1 and isinstance(row[1], (int, float)) else 1)
                if g not in groups:
                    raise ValueError('kit %s: no decor group %s' % (name, g))
                weight[g] = weight.get(g, 0) + w
        ordered = []  # the groups by weight, most first (ties by name), a group's ids together in its order
        for g, _ in sorted(weight.items(), key=lambda kv: (-kv[1], kv[0])):
            ordered += [int(i) for i in groups[g]['ids']]
        ids = list(dict.fromkeys(ordered))[:THEME_LIMIT]
        if len(ids) < 2:
            raise ValueError('kit %s: fewer than 2 ids' % name)
        palettes[THEME_PREFIX + 'kit ' + name] = ids
    palettes[THEME_PREFIX + 'area grounds'] = [top(f, 'families') for f in sorted(fams)]
    return {THEME_CATEGORY: palettes}


def read_pool(path=POOL):
    """[(name, level)] of the bounty pool's `hunt` list (bounty_pool.lua, generated by gen_bounty_pool.py)"""
    with open(path, encoding='utf-8') as f:
        text = f.read()
    start = text.find('hunt = {')
    if start < 0:
        raise ValueError('%s: no hunt list' % path)
    block, _end = lua_block(text, 'hunt', start)
    return [(m.group(1), int(m.group(2)))
            for m in re.finditer(r'\{name = "([^"]+)", level = (\d+)', block)]


def theme_monsters(words, pool, limit=HUNT_MONSTERS):
    """the pool monsters whose name holds one of `words` as a word, level order, at most `limit` spread evenly"""
    pat = re.compile(r'\b(%s)' % '|'.join(re.escape(w) for w in words), re.I)
    found = sorted({(lvl, name) for name, lvl in pool if pat.search(name)})
    if len(found) > limit:
        step = (len(found) - 1) / (limit - 1)
        found = [found[round(i * step)] for i in range(limit)]
    return [{'name': name, 'level': lvl} for lvl, name in found]


def hunt_aliases(pool):
    words = {w for name, _lvl in pool for w in name.lower().split()}
    out = {}
    for pt, en in sorted(HUNT_ALIASES.items()):
        key = pt
        if en not in words:
            raise ValueError('hunt alias %s: no pool monster name has the word %r' % (pt, en))
        if key in JOINERS or key in STOPWORDS:
            raise ValueError('hunt alias %s is a joiner or stopword' % pt)
        out[key] = en
    return out


def build_hunts(kits, pool, concept_keys):
    def groups(owner, pairs):
        out = []
        for group, density in pairs:
            if group not in kits:
                raise ValueError('hunt %s: no decor group %s' % (owner, group))
            g = kits[group]
            out.append({'name': group, 'items': [[int(i), 1] for i in g['ids']], 'density': density,
                        'block': bool(g['block'])})
        return out
    if HUNT_ROCK not in concept_keys:
        raise ValueError('hunts: no concept %s' % HUNT_ROCK)
    themes = []
    seen = {}
    for t in HUNT_THEMES:
        for k in t['base'] + [t['top'], t['tunnel'], t['liquid']]:
            if k not in concept_keys:
                raise ValueError('hunt %s: no concept %s' % (t['key'], k))
        monsters = theme_monsters(t['monsters'], pool)
        if len(monsters) < 2:
            raise ValueError('hunt %s: fewer than 2 monsters of the pool match %s' % (t['key'], t['monsters']))
        for w in t['words']:
            if w in seen:
                raise ValueError('hunt word %r in %s and %s' % (w, seen[w], t['key']))
            seen[w] = t['key']
        themes.append({'key': t['key'], 'phrase': t['phrase'], 'words': t['words'], 'base': t['base'],
                       'top': t['top'], 'tunnel': t['tunnel'], 'liquid': t['liquid'],
                       'decor': groups(t['key'], t['decor']), 'caveDecor': groups(t['key'], t['caveDecor']),
                       'topDecor': groups(t['key'], t['topDecor']), 'monsters': monsters})
    for r in RECIPES:
        for w in r['words']:
            if w in seen:
                raise ValueError('hunt word %r in %s and %s' % (w, seen[w], r['key']))
            seen[w] = r['key']
    for w in HUNT_WORDS + LEVEL_WORDS:
        if w in seen:
            raise ValueError('hunt word %r in %s and the hunt / level words' % (w, seen[w]))
    for w in list(seen) + HUNT_WORDS + LEVEL_WORDS:
        if w in JOINERS or w in STOPWORDS:
            raise ValueError('hunt word %r is a joiner or stopword' % w)
    return {'words': HUNT_WORDS, 'levelWords': LEVEL_WORDS, 'rock': HUNT_ROCK, 'hazards': HUNT_HAZARDS,
            'stairs': HUNT_STAIRS, 'spawnTime': HUNT_SPAWN_TIME,
            'recipes': [{'key': r['key'], 'words': r['words'], 'chip': r['chip']} for r in RECIPES],
            'themes': themes,
            # pt-BR monster words to a word of the names (O883)
            'aliases': hunt_aliases(pool),
            # every hunt monster of the pool, level order: the panel's monster menu (O845)
            'monsters': [{'name': n, 'level': l} for l, n in sorted({(l, n) for n, l in pool})]}


def read_pieces(path=FORGE_OBJECTS):
    """{key: (server id, blocks)} of the Forge's object table"""
    with open(path, encoding='utf-8', newline='') as f:
        return {r['key']: (int(r['server_id']), r['kind'] in ('solid', 'tall')) for r in csv.DictReader(f)}


def build(brushes=None, areagen=None, presets=None, kits=None, trees=None, pool=None):
    brushes = read_brush_grounds() if brushes is None else brushes
    areagen = read_areagen() if areagen is None else areagen
    presets = read_noise_presets() if presets is None else presets
    kits = read_kits() if kits is None else kits
    trees = read_trees() if trees is None else trees
    pool = read_pool() if pool is None else pool
    concepts = []
    for c in CONCEPTS:
        src, name = c['ground']
        table = {'brush': brushes, 'family': areagen['families'], 'water': areagen['water']}[src]
        if name not in table:
            raise ValueError('%s: no %s %r' % (c['key'], src, name))
        noise = presets[c['noise']] if isinstance(c['noise'], str) else c['noise']
        decor = []
        for group, density in c['decor']:
            if group.startswith('trees:'):
                ids = []
                for fam in group[6:].split(','):
                    if fam not in trees:
                        raise ValueError('%s: no 2x2 tree of family %s' % (c['key'], fam))
                    ids += trees[fam]
                decor.append({'name': group, 'items': [[i, 1] for i in sorted(ids)], 'density': density,
                              'block': True})
                continue
            if group.startswith('piece:'):
                pieces = read_pieces()
                if group[6:] not in pieces:
                    raise ValueError('%s: no object %s' % (c['key'], group[6:]))
                sid, block = pieces[group[6:]]
                decor.append({'name': group[6:], 'items': [[sid, 1]], 'density': density, 'block': block})
                continue
            if group not in kits:
                raise ValueError('%s: no decor group %s' % (c['key'], group))
            g = kits[group]
            decor.append({'name': group, 'items': [[int(i), 1] for i in g['ids']], 'density': density,
                          'block': bool(g['block'])})
        entry = {'key': c['key'], 'words': c['words'], 'role': c['role'], 'source': '%s:%s' % (src, name),
                 'grounds': table[name], 'decor': decor, 'scale': noise[0], 'smooth': noise[1],
                 'share': c.get('share', 0.3), 'width': c.get('width', 3), 'colour': c['colour']}
        concepts.append(entry)
    keys = [c['key'] for c in concepts]
    for k in (PATH_BASE, BELOW['open'], BELOW['solid']):
        if k not in keys:
            raise ValueError('no concept %s' % k)
    seen = {}
    for c in concepts:
        for w in c['words']:
            if w in seen:
                raise ValueError('word %r in %s and %s' % (w, seen[w], c['key']))
            if w in JOINERS or w in STOPWORDS:
                raise ValueError('word %r of %s is a joiner or stopword' % (w, c['key']))
            seen[w] = c['key']
    cave = presets.get('cave', (7, 4))
    return {
        'about': 'Cinders of Chaos scenario panel concepts (O824), written by server/tools/gen_editor_scenarios.py',
        'version': 1,
        'joiners': JOINERS,
        'stopwords': STOPWORDS,
        'pathBase': PATH_BASE,
        'below': {'open': BELOW['open'], 'solid': BELOW['solid'], 'openShare': BELOW['openShare'],
                  'scale': cave[0], 'smooth': cave[1]},
        'shore': dict(sorted(areagen['shore'].items())),
        'concepts': concepts,
        'hunts': build_hunts(kits, pool, keys),
    }


def render(data):
    return json.dumps(data, indent=1, ensure_ascii=False, sort_keys=False) + '\n'


def write_or_check(path, text, check, label):
    if check:
        try:
            with open(path, encoding='utf-8') as f:
                old = f.read()
        except OSError:
            old = None
        if old != text:
            print('%s is not current: run python3 -I server/tools/gen_editor_scenarios.py' % path)
            return 1
        print('%s is current' % label)
        return 0
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %s' % path)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--themes-out', default=THEMES_OUT)
    ap.add_argument('--check', action='store_true', help='fail when a committed file is not current')
    args = ap.parse_args(argv)
    rc = write_or_check(args.out, render(build()), args.check, 'cinders_scenarios.json')
    rc |= write_or_check(args.themes_out, render(build_themes()), args.check, 'cinders_themes.json')
    return rc


if __name__ == '__main__':
    sys.exit(main())
