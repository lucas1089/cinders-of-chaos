#!/usr/bin/env python3
"""The game numbers of the 535 item pack icons of client pair 100 (O867, owner 2026-12-05 "Depois coloca os itens novos no loot e
nos uniques"): which piece of gear each icon is, its level, element, who wears it and where it is found.

usage: python3 -I item_packs_gear.py [--write | --check]

Input: the icon table of O866 (client/tools/sprites/art_import/item_packs.csv: key, category, kind, name). Output, all generated:
  server/data/items/item_packs_gear.csv   key, server_id, name, gear, fit, level, element, tier, use
  the 44 pack uniques: data/items/chaos_items.xml, data/items/unique_flavor_pt.tsv, data/lib/chaos_unique_items.lua and
  data/scripts/chaos/unique_passives_config.lua, each between marker lines (tools/gen_unique_specs.py then makes the specs).
--check exits 1 when any of them is stale (CI).

Rules (server/README.md "Pack items in loot and uniques (O867)"):
  * gear kind and fit by the icon's kind and words of its key (GEAR_OF, fit words): the kinds of the equipment sets
    (install_gear_sets.py: helmet / armor / legs with fit H heavy, M medium, C cloth; boots, shield, spellbook, sword / axe / club
    with 1 or 2 hands, bow, crossbow, wand (every staff: every caster wields it, as the relic staffs), amulet, ring); containers,
    tools and lights are no gear.
  * element by words of the key (ELEMENT_WORDS), else by a hash of the key.
  * level: every track (gear kind and fit) is ordered by a look score (words, LOOK) and spread from level 8 to 2400 on a
    logarithmic scale, rounded to 5: a plain piece is low, a grand one high. The numbers are then the equipment sets' curves at
    that level (install_item_packs.py), so a piece is as strong as a set piece of its level.
  * tier: the 44 UNIQUES; of the rest of a track the top 15% by look `boss` (boss loot), the next 20% `chest` (Cursed Chest
    loot), the rest `hunt` (monster loot near the level). Containers, tools and lights are `hunt` loot at a plain level.
  * use: a container's size (pouch 8, sack 12, pack 20, saddlebags 24, as the stock bag and backpack), the stock tool action
    a tool shares (rope, shovel, pick, machete, scythe, crowbar), `decor` for the rest.
"""
import csv
import hashlib
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
TABLE = os.path.join(ROOT, 'client', 'tools', 'sprites', 'art_import', 'item_packs.csv')
OUT = os.path.join(SERVER, 'data', 'items', 'item_packs_gear.csv')
XML = os.path.join(SERVER, 'data', 'items', 'chaos_items.xml')
PT = os.path.join(SERVER, 'data', 'items', 'unique_flavor_pt.tsv')
ITEMS_LUA = os.path.join(SERVER, 'data', 'lib', 'chaos_unique_items.lua')
PASSIVES = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'unique_passives_config.lua')
FIELDS = ['key', 'server_id', 'name', 'gear', 'fit', 'level', 'element', 'tier', 'use']
PAIR = 100
LOW, HIGH = 8, 2400
UNIQUE_LOW = 250

# icon kind -> gear kind (None: no gear)
GEAR_OF = {'sword': 'sword', 'greatsword': 'sword', 'axe': 'axe', 'club': 'club', 'maul': 'club', 'bow': 'bow',
           'crossbow': 'crossbow', 'staff': 'wand', 'spellbook': 'spellbook', 'shield': 'shield', 'helmet': 'helmet',
           'hat': 'helmet', 'armor': 'armor', 'robe': 'armor', 'legs': 'legs', 'boots': 'boots', 'amulet': 'amulet',
           'ring': 'ring', 'container': None, 'tool': None, 'light': None}
TWO_HANDED_WORDS = ('great', 'war_axe', 'cleaver', 'guillotine', 'dreadnought', 'brute', 'anvil', 'cannon', 'pillar',
                    'sarcophagus', 'warhammer')
MEDIUM_HELMET = ('fox', 'jackal', 'wasp', 'vulture', 'gale', 'manta', 'porcupine')
MEDIUM_HAT = ('dune_hood', 'ash_wrap', 'indigo_headscarf', 'nomad_hat', 'patchwork_hat', 'velvet_beret', 'parasol_hat',
              'tear_mask', 'glass_mask')
MEDIUM_ARMOR = ('bat_wing', 'captain', 'duelist', 'raider', 'samurai', 'brigandine', 'lamellar', 'bison', 'hussar', 'sipahi',
                'toreador', 'jupon', 'wayfarer', 'nomad')
CLOTH_ARMOR = ('augur', 'monsoon', 'apothecary', 'candle', 'sun_priest')
HEAVY_ROBE = ('coat_of_plates',)
CLOTH_LEGS = ('necromancer', 'battle_mage', 'apothecary', 'candle')
MEDIUM_LEGS = ('assassin', 'scout', 'pirate', 'duelist', 'warrior_monk', 'copper_leaf', 'nomad')

ELEMENTS = ('fire', 'ice', 'energy', 'earth', 'holy', 'death')
ELEMENT_WORDS = [   # first match wins
    ('fire', ('flame', 'ember', 'infernal', 'molten', 'lava', 'brazier', 'kiln', 'forge', 'pyre', 'cinnabar', 'sulfur', 'hellhorn',
              'demon', 'ruby', 'meteor', 'comet', 'phoenix', 'dragon', 'candle', 'torch', 'lantern', 'bomb', 'cannon', 'anvil',
              'oxblood', 'blazing', 'redplate', 'red_dark')),
    ('ice', ('frost', 'glacier', 'glacial', 'rime', 'ice', 'aurora', 'frozen', 'winter', 'narwhal', 'sapphire', 'pearl',
             'raindrop', 'monsoon', 'kraken', 'shark', 'coral', 'manta', 'anchor', 'diver', 'harbor', 'seahorse', 'crab', 'nacre',
             'blue', 'aquarium', 'sea_', 'shell')),
    ('energy', ('storm', 'thunder', 'spark', 'electro', 'conduit', 'gale', 'astral', 'star', 'constellation', 'clock', 'chrono',
                'gear', 'dark_energy', 'swamp_energy', 'orbit', 'planet', 'sextant', 'astrolabe', 'arcane', 'lighthouse', 'coil',
                'violet', 'fluorite', 'labradorite', 'bismuth', 'mirror', 'tuning', 'hourglass', 'compass', 'prism')),
    ('earth', ('nature', 'druid', 'thorn', 'venom', 'poison', 'acid', 'serpent', 'scorpion', 'spider', 'fungus', 'ginkgo', 'leaf',
               'verdigris', 'malachite', 'emerald', 'overgrown', 'plague', 'bloom', 'acorn', 'herb', 'wasp', 'hive', 'mantis',
               'centipede', 'beetle', 'flytrap', 'petrified', 'totem', 'sylvan', 'forest', 'bamboo', 'flint', 'stone', 'golem',
               'geode', 'rhino', 'bear', 'mammoth', 'boar', 'green', 'jaguar', 'antler', 'wheat', 'orchard', 'seed', 'trilobite',
               'weevil', 'dwar', 'brick', 'pumpkin')),
    ('holy', ('sun', 'holy', 'cleric', 'paladin', 'templar', 'cathedral', 'halo', 'angel', 'crusader', 'inquisitor', 'golden',
              'royal', 'crown', 'oath', 'temple', 'priest', 'light', 'gild', 'lion', 'magistrate', 'chalice', 'promise', 'seer',
              'moon', 'pilgrim', 'knight', 'guardian', 'bell', 'stained_glass', 'gold', 'elven', 'owl', 'peacock')),
    ('death', ('blood', 'necromancer', 'lich', 'bone', 'skeleton', 'grave', 'coffin', 'shadow', 'void', 'eclipse', 'night', 'dark',
               'vampire', 'wraith', 'banshee', 'soul', 'sarcophagus', 'abyssal', 'raven', 'bat', 'hex', 'witch', 'warlock',
               'voodoo', 'femur', 'obsidian', 'onyx', 'executioner', 'black', 'assassin', 'sexton', 'scythe', 'gargoyle',
               'mimic', 'chained', 'iron_maiden', 'wendigo', 'tyrant', 'vulture', 'jackal', 'scarab')),
]
# look score: +3 grand, +1 fine, -2 plain (first word list hits only once each)
LOOK = {
    3: ('comet', 'eclipse', 'infernal', 'demon', 'dragon', 'void', 'celestial', 'archmage', 'astral', 'chrono', 'storm',
        'thunder', 'soul', 'phoenix', 'meteor', 'obsidian', 'runeblade', 'oathbreaker', 'nightshade', 'hellhorn', 'molten',
        'dreadnought', 'crown', 'royal', 'magistrate', 'general', 'vampire', 'necromancer', 'constellation', 'dark_energy',
        'glacier', 'tyrant', 'lich', 'abyssal', 'kraken', 'dark_lord', 'cathedral', 'starcradle', 'ringed_planet', 'aurora',
        'behemoth', 'juggernaut', 'admiral', 'rime', 'wyrm'),
    1: ('elven', 'dwarven', 'knight', 'crusader', 'mirror', 'stained_glass', 'geode', 'pearl', 'coral', 'narwhal', 'malachite',
        'emerald', 'bismuth', 'pyrite', 'nacre', 'tyrian', 'cloisonne', 'damascus', 'paladin', 'templar', 'sun', 'frost', 'flame',
        'ember', 'blood', 'ruby', 'sapphire', 'lion', 'tiger', 'mammoth', 'basilisk', 'executioner', 'seer', 'sorcerer',
        'warlock', 'witch', 'shadow', 'golden', 'glacial', 'sunstone', 'rose_quartz', 'manticore', 'banshee', 'wraith',
        'inquisitor', 'gargoyle', 'temple', 'oath', 'flame', 'ice', 'spark', 'electro', 'conduit', 'labradorite', 'fluorite'),
    -2: ('bamboo', 'flint', 'bronze', 'squire', 'trooper', 'patchwork', 'linen', 'wooden', 'bone', 'copper', 'scout', 'pilgrim',
         'gladius', 'ink', 'scholar', 'herb', 'potion', 'nomad', 'apothecary', 'candle', 'wayfarer', 'femur', 'brick', 'pumpkin',
         'dice', 'bell', 'horseshoe', 'key', 'bear_trap', 'gear', 'fungus', 'ginkgo', 'anchor', 'acorn', 'wheat', 'rivet',
         'courier', 'pipe', 'lyre', 'violin', 'totem', 'petrified', 'clogs', 'sandals', 'raider', 'insurgent', 'forest_tribe',
         'orc', 'hunter', 'horn', 'bucket', 'smoke', 'chime', 'spiral', 'scroll', 'spellpaper', 'quill', 'lantern', 'parasol'),
}

# the 44 pack uniques: key -> (unique name, passive name, English flavour, pt-BR flavour). The flavour is the first sentence of the
# description; gen_unique_specs.py adds the passive line and "(Requires level N.)" / "(Requer nível N.)".
UNIQUES = {
    'comet_sword': ('Tail of the Falling Star', 'Starfall', 'It fell burning and it never cooled.',
                    'Caiu em chamas e nunca esfriou.'),
    'flame_sword': ('Brand of the Unbanked Fire', 'Fire Kept Fed', 'Its flame was never banked, not even in its sheath.',
                    'Sua chama nunca foi abafada, nem mesmo na bainha.'),
    'frost_blade': ('Last Edge of Winter', 'Edge of Winter', 'Winter ended everywhere but on this blade.',
                    'O inverno acabou em toda parte, menos nesta lâmina.'),
    'nightshade_sword': ('Nightshade Communion', 'Bitter Sacrament', 'One taste of its edge and the poison does the rest.',
                         'Um gosto do seu fio e o veneno faz o resto.'),
    'runeblade': ('Runeblade of the Ninth Seal', 'Ninth Seal', 'Eight seals were broken to forge it; the ninth is the blade.',
                  'Oito selos foram quebrados para forjá-la; o nono é a lâmina.'),
    'oathbreaker_sword': ('Oathbreaker\'s Due', 'Broken Word', 'Every oath it broke left a notch, and it has no edge left.',
                          'Cada juramento que quebrou deixou um entalhe, e não lhe resta fio.'),
    'malachite_greatsword': ('Greensworn Colossus Blade', 'Green Oath', 'Carved from one stone, and the stone remembers.',
                             'Talhada de uma só pedra, e a pedra se lembra.'),
    'knight_greatsword': ('Vigil of the Last Knight', 'Last Vigil', 'The last knight kept watch until the watch kept him.',
                          'O último cavaleiro vigiou até a vigília guardá-lo.'),
    'eclipse_axe': ('Eclipse Reaper', 'Moon Over Sun', 'It swings when the sun goes out, and the sun goes out when it swings.',
                    'Golpeia quando o sol se apaga, e o sol se apaga quando golpeia.'),
    'molten_crescent_axe': ('Molten Crescent', 'Crescent Pour', 'Poured, not forged, and still not set.',
                            'Vertido, não forjado, e ainda não endureceu.'),
    'hellhorn_cleaver_axe': ('Hellhorn Headsman', 'Horned Verdict', 'The horn was the last thing its owner raised.',
                             'O chifre foi a última coisa que seu dono ergueu.'),
    'dark_energy_axe': ('Hungering Void Axe', 'Void Hunger', 'It cuts a hole in the air and the air does not close.',
                        'Corta um buraco no ar, e o ar não se fecha.'),
    'meteor_mace': ('Skyfall Maul of Ruin', 'Skyfall', 'A falling star, caught and given a handle.',
                    'Uma estrela cadente, apanhada e com um cabo.'),
    'thunder_mace': ('Thundercall Mace', 'Rolling Thunder', 'Each blow is a clap you feel in your teeth.',
                     'Cada golpe é um trovão que se sente nos dentes.'),
    'glacier_hammer': ('Glacier\'s Patience', 'Slow Ice', 'A glacier moves an inch a year, and it never stops.',
                       'Uma geleira anda um palmo por ano, e nunca para.'),
    'soul_gem_maul': ('Maul of Captive Souls', 'Captive Chorus', 'The souls inside it hum when it is about to strike.',
                      'As almas dentro dela zumbem quando vai golpear.'),
    'eclipse_crescent_bow': ('Crescent of the Dark Noon', 'Dark Noon', 'Drawn at noon, it brings the night down on its mark.',
                             'Retesado ao meio-dia, traz a noite sobre o alvo.'),
    'dragon_bow': ('Wyrmsinew Longbow', 'Wyrm Draw', 'Strung with the sinew of a wyrm that still wants it back.',
                   'Encordoado com o tendão de uma serpe que ainda o quer de volta.'),
    'abyssal_hunter_bow': ('Abyss-Stalker\'s Bow', 'Deep Hunt', 'It was found at the bottom of the deep, still hunting.',
                           'Foi achado no fundo do abismo, ainda caçando.'),
    'tyrant_crossbow': ('Tyrant\'s Decree', 'Decree', 'Every bolt carries a law, and the law is final.',
                        'Cada virote carrega uma lei, e a lei é final.'),
    'lich_crossbow': ('Lich-King\'s Arbalest', 'Cold Hands', 'Its string is a dead man\'s vein, and it never tires.',
                      'Sua corda é a veia de um morto, e nunca se cansa.'),
    'archmage_crown_staff': ('Crown of the First Archmage', 'First Crown', 'The first archmage crowned a staff and not his head.',
                             'O primeiro arquimago coroou um cajado e não a própria cabeça.'),
    'void_staff': ('Staff of the Hollow Between', 'Hollow Between', 'It points at the space between the stars and draws from it.',
                   'Aponta para o espaço entre as estrelas e bebe dele.'),
    'chronomancer_staff': ('Chronomancer\'s Lost Hour', 'Lost Hour', 'It keeps the hour its maker lost, and spends it for you.',
                           'Guarda a hora que seu criador perdeu, e a gasta por você.'),
    'storm_staff': ('Stormherald Rod', 'Herald\'s Call', 'The sky answers it before it is raised.',
                    'O céu responde antes que seja erguido.'),
    'storm_book': ('Almanac of Ten Storms', 'Ten Storms', 'Nine storms are written in it; the tenth is waiting for you.',
                   'Nove tempestades estão escritas nele; a décima espera por você.'),
    'sun_book': ('Liturgy of the Noon Sun', 'Noon Liturgy', 'Read at noon, it casts no shadow.',
                 'Lido ao meio-dia, não faz sombra.'),
    'dark_lord_shield': ('Bulwark of the Dark Lord', 'Dark Bulwark', 'It held the throne room alone for a hundred years.',
                         'Defendeu sozinho a sala do trono por cem anos.'),
    'kraken_shield': ('Kraken\'s Embrace', 'Eight Arms', 'Eight arms hold it, and none of them let go.',
                      'Oito braços o seguram, e nenhum o solta.'),
    'cathedral_helmet': ('Helm of the Drowned Cathedral', 'Bells Below', 'Under the water the bells still ring for matins.',
                         'Sob a água os sinos ainda tocam as matinas.'),
    'constellation_circlet': ('Circlet of the Seventh Sky', 'Seventh Sky', 'Seven stars are set in it, and they still move.',
                              'Sete estrelas estão nele, e ainda se movem.'),
    'eclipse_breastplate': ('Eclipse Aegis', 'Corona', 'A black sun on the chest, and light bends round it.',
                            'Um sol negro no peito, e a luz se curva em volta.'),
    'infernal': ('Hellforged Carapace', 'Hell\'s Hide', 'Forged in the pit, it still smells of the forge.',
                 'Forjada no abismo, ainda cheira à forja.'),
    'monsoon_robe': ('Monsoon Vestments', 'Season of Rain', 'The rain follows the wearer and asks nothing.',
                     'A chuva segue quem a veste e não pede nada.'),
    'vampire_knight_legs': ('Greaves of the Blood Knight', 'Crimson March', 'The knight marched on blood, and the greaves drank it.',
                            'O cavaleiro marchou sobre sangue, e as grevas o beberam.'),
    'necromancer_legs': ('Gravewalker Wraps', 'Grave Walk', 'They were sewn for a walk among the dead.',
                         'Foram costuradas para um passeio entre os mortos.'),
    'storm_boots': ('Stridesof the Gale', 'Gale Stride', 'One step and the wind is already behind you.',
                    'Um passo e o vento já está atrás de você.'),
    'wyrmhide_boots': ('Wyrmhide Treads', 'Scaled Step', 'The wyrm walked a thousand miles in its hide; now you do.',
                       'A serpe andou mil léguas em seu couro; agora é você.'),
    'storm_ring': ('Eye of the Tempest', 'Calm Centre', 'At the centre of the storm it is very quiet.',
                   'No centro da tempestade é muito quieto.'),
    'flame_ring': ('Hearthless Ember Ring', 'Ember Kept', 'An ember that outlived every hearth it warmed.',
                   'Uma brasa que sobreviveu a todo lar que aqueceu.'),
    'oath_ring': ('Ring of the Unspoken Oath', 'Unspoken', 'The oath was never said aloud, and it still binds.',
                  'O juramento nunca foi dito em voz alta, e ainda prende.'),
    'comet_necklace': ('Heart of the Wandering Comet', 'Wanderer\'s Heart', 'It returns to the sky every hundred years; not yet.',
                       'Volta ao céu a cada cem anos; ainda não.'),
    'soul_anchor_amulet': ('Anchor of the Drifting Soul', 'Soul Anchor', 'It holds the soul down when the body would let it go.',
                           'Segura a alma quando o corpo a deixaria ir.'),
    'rime_crystal_amulet': ('Rimeheart Pendant', 'Rimeheart', 'A heart of rime, and it beats once a winter.',
                            'Um coração de geada, e bate uma vez por inverno.'),
}
UNIQUES['storm_boots'] = ('Strides of the Gale',) + UNIQUES['storm_boots'][1:]

# O873 item 5 (build diversity): the element build uniques, one per class line per element its classes reach (their own spells
# and the element Forms, check_spell_forms.py --elements). key -> (line letter, element, unique name, passive name, English
# flavour, pt-BR flavour). The piece keeps its own level and track (its tier becomes unique; the boss / chest shares of the
# others and the 44 levels of UNIQUES do not move). Passive: family attune (unique_passives_config.lua), the element's hits
# gain, every other hit pays: the piece is worth it only to a build that commits to the element.
ELEMENT_UNIQUES = {
    'ruby_heart_mace': ('W', 'fire', 'Heart of the Kiln Warden', 'Kiln Heart', 'The kiln went cold; its warden did not.',
                        'O forno esfriou; seu guardião não.'),
    'behemoth_crossbow': ('R', 'holy', 'Dawnwarden Arbalest', 'Dawn Bolt', 'Every bolt it looses is the first light of a day.',
                          'Cada virote que dispara é a primeira luz de um dia.'),
    'juggernaut_crossbow': ('R', 'energy', 'Stormlatch Arbalest', 'Charged Latch', 'The latch hums before the storm does.',
                            'A trava zumbe antes da tempestade.'),
    'admiral_crossbow': ('R', 'earth', 'Rootbound Arbalest', 'Root Draw', 'Roots grew through its stock and it shoots straighter.',
                         'Raízes cresceram pela coronha e ele atira mais reto.'),
    'chained_book': ('M', 'death', 'Ledger of the Unburied', 'Unburied Ledger', 'Every name in it is still waiting for a grave.',
                     'Cada nome nele ainda espera por um túmulo.'),
    'dwarven_runecaster_sceptre': ('M', 'earth', 'Sceptre of the Deep Vein', 'Deep Vein', 'It was cut where the mountain bleeds green.',
                                   'Foi talhado onde a montanha sangra verde.'),
    'ringed_planet_staff': ('M', 'energy', 'Orrery of the Bright Wanderer', 'Bright Wanderer', 'Its rings turn even when it lies still.',
                            'Seus anéis giram mesmo quando ele repousa.'),
    'demon_forged_staff': ('M', 'fire', 'Staff of the Ninth Furnace', 'Ninth Furnace', 'Eight furnaces failed to melt it; the ninth is inside.',
                           'Oito fornalhas não o derreteram; a nona está dentro.'),
    'frost_staff': ('M', 'ice', 'Staff of the Long Winter', 'Long Winter', 'It remembers a winter that never ended.',
                    'Ele lembra um inverno que nunca acabou.'),
    'geode_sword': ('T', 'earth', 'Geodeheart Blade', 'Stone Heart', 'Split it open and the stone inside is still growing.',
                    'Abra-a e a pedra dentro ainda cresce.'),
    'witch_axe': ('T', 'death', 'Hag-Bitten Hatchet', 'Hag Bite', 'The hag bit its edge, and the edge bit back ever since.',
                  'A bruxa mordeu seu fio, e desde então o fio morde de volta.'),
    'mirror_sword': ('T', 'energy', 'Mirrorflash Edge', 'Mirror Flash', 'It shows you the strike a moment before you make it.',
                     'Mostra o golpe um instante antes de você desferi-lo.'),
    'necromancer_staff': ('N', 'death', 'Staff of the Ninefold Grave', 'Ninefold Grave', 'Nine graves were opened to carve it.',
                          'Nove túmulos foram abertos para talhá-lo.'),
    'map_book': ('N', 'ice', 'Atlas of the Frozen Dead', 'Frozen Atlas', 'Its maps lead only to places where the dead keep cold.',
                 'Seus mapas só levam aos lugares onde os mortos ficam frios.'),
    'bison_cuirass': ('K', 'fire', 'Cuirass of the Burning Step', 'Burning Step', 'Each step its wearer takes leaves the ground warm.',
                      'Cada passo de quem a veste deixa o chão quente.'),
    'paladin_sword': ('P', 'holy', 'Blade of the Unbroken Vigil', 'Unbroken Vigil', 'It was held upright through a hundred nights of prayer.',
                      'Foi mantida erguida por cem noites de oração.'),
    'demon_forged_axe': ('P', 'fire', 'Axe of the Pyre Oath', 'Pyre Oath', 'Sworn on a pyre, and the pyre is still burning.',
                         'Jurado sobre uma pira, e a pira ainda arde.'),
}
ELEMENT_BONUS, ELEMENT_OTHER = 10, 5   # attune numbers (unique_passives_config.lua families.attune), held by the passives model

# gear kind (and fit) -> the class lines of unique_passives_config.lua `lines` the piece serves
LINES_OF = {'sword': 'WTKP', 'axe': 'WTKP', 'club': 'WTKP', 'bow': 'R', 'crossbow': 'R', 'wand': 'MN', 'spellbook': 'MN',
            'shield': 'WP', 'H': 'WP', 'M': 'RTK', 'C': 'MN', 'A': 'WRMTKNP'}
# gear kind -> chaos_items.xml / ChaosUniqueItems slot of a unique (the template unique of the same slot)
SLOT_OF = {'sword': 'sword', 'axe': 'axe', 'club': 'club', 'bow': 'distance', 'crossbow': 'distance', 'wand': 'wand',
           'spellbook': 'shield', 'shield': 'shield', 'helmet': 'head', 'armor': 'body', 'legs': 'legs', 'boots': 'feet',
           'amulet': 'necklace', 'ring': 'ring'}
BANDS = ((1, 100), (101, 400), (401, 900), (901, 1600), (1601, 99999))   # unique_passives_config.lua model.bands
UNIQUE_CHANCE = 10   # per 10000 before the boss tier multiplier (the boss-only uniques of chaos_unique_items.lua: 10-20)

XML_BEGIN = '\t<!-- BEGIN pack uniques of pair 100 (server/tools/item_packs_gear.py, O867; do not edit by hand) -->\n'
XML_END = '\t<!-- END pack uniques of pair 100 -->\n'
LUA_BEGIN = '\t-- BEGIN pack uniques of pair 100 (server/tools/item_packs_gear.py, O867; do not edit by hand)\n'
LUA_END = '\t-- END pack uniques of pair 100\n'
PT_MARK = 'pack unique (O867)'


def hash01(key):
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / float(0xffffffff)


def round5(x):
    return max(LOW, int(5 * math.floor(x / 5.0 + 0.5)))


def has(key, words):
    k = '_' + key + '_'
    return any(w in k for w in words)


def fit_of(r):
    key, kind = r['key'], r['kind']
    if kind == 'greatsword' or kind == 'maul':
        return '2'
    if kind in ('axe', 'club'):
        return '2' if has(key, TWO_HANDED_WORDS) else '1'
    if kind == 'sword':
        return '1'
    if kind == 'helmet':
        return 'M' if has(key, MEDIUM_HELMET) else 'H'
    if kind == 'hat':
        return 'M' if has(key, MEDIUM_HAT) else 'C'
    if kind in ('armor', 'robe'):
        if has(key, CLOTH_ARMOR):
            return 'C'
        if has(key, HEAVY_ROBE):
            return 'H'
        if kind == 'robe' or has(key, MEDIUM_ARMOR):
            return 'M' if not has(key, ('robe', 'vestments')) else 'C'
        return 'H'
    if kind == 'legs':
        return 'C' if has(key, CLOTH_LEGS) else 'M' if has(key, MEDIUM_LEGS) else 'H'
    return ''


def element_of(key):
    for elem, words in ELEMENT_WORDS:
        if has(key, words):
            return elem
    return ELEMENTS[int(hash01('element:' + key) * len(ELEMENTS)) % len(ELEMENTS)]


def look_of(key):
    s = 0.0
    for v, words in LOOK.items():
        if has(key, words):
            s += v
    if key in UNIQUES:
        s += 100
    return s + hash01('look:' + key)


def use_of(r):
    key, kind = r['key'], r['kind']
    if kind == 'container':
        if 'saddlebags' in key:
            return 'container:24'
        if 'pouch' in key and 'pack' not in key:
            return 'container:8'
        if has(key, ('pack', 'duffel', 'roll_top')):
            return 'container:20'
        return 'container:12'
    if kind == 'tool':
        for word, action in (('rope', 'rope'), ('shovel', 'shovel'), ('pickaxe', 'pick'), ('machete', 'machete'),
                             ('scythe', 'scythe'), ('crowbar', 'crowbar')):
            if word in key:
                return 'tool:' + action
        return 'decor'
    if kind == 'light':
        return 'decor'
    return ''


def read_table(path=TABLE):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def assign(rows):
    """the gear rows (dicts with FIELDS) in table order"""
    out = []
    for r in rows:
        gear = GEAR_OF[r['kind']]
        out.append({'key': r['key'], 'server_id': int(r['server_id']), 'name': r['name'], 'gear': gear or r['kind'],
                    'fit': fit_of(r) if gear else '', 'level': 0, 'element': element_of(r['key']) if gear else '',
                    'tier': '', 'use': use_of(r), '_look': look_of(r['key'])})
    tracks = {}
    for g in out:
        tracks.setdefault((g['gear'], g['fit']) if g['gear'] in SLOT_OF else ('misc', ''), []).append(g)
    for (gear, _fit), gs in tracks.items():
        gs.sort(key=lambda g: (g['_look'], g['key']))
        n = len(gs)
        top = 600 if gear == 'misc' else HIGH
        for i, g in enumerate(gs):
            g['level'] = round5(LOW * (top / float(LOW)) ** (i / float(n - 1))) if n > 1 else 400
        if gear == 'misc':
            for g in gs:
                g['tier'] = 'hunt'
            continue
        rest = [g for g in gs if g['key'] not in UNIQUES]
        nb = int(round(len(rest) * 0.15))
        nc = int(round(len(rest) * 0.20))
        for i, g in enumerate(reversed(rest)):
            g['tier'] = 'boss' if i < nb else 'chest' if i < nb + nc else 'hunt'
        for g in gs:
            if g['key'] in UNIQUES:
                g['tier'] = 'unique'
    # the uniques are spread over 250-2400 in a fixed order of their own (a hash), so every band from the mid levels on has some
    us = sorted((g for g in out if g['key'] in UNIQUES), key=lambda g: hash01('unique:' + g['key']))
    for i, g in enumerate(us):
        g['level'] = round5(UNIQUE_LOW * (HIGH / float(UNIQUE_LOW)) ** (i / float(len(us) - 1)))
    # O873 item 5: the element build uniques keep their track level and element; only the tier changes
    for g in out:
        if g['key'] in ELEMENT_UNIQUES:
            g['tier'] = 'unique'
            g['element'] = ELEMENT_UNIQUES[g['key']][1]
    for g in out:
        del g['_look']
    return out


def csv_text(gear):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    for g in gear:
        w.writerow({k: g[k] for k in FIELDS})
    return buf.getvalue()


# ------------------------------------------------------------------------------------------------ the uniques
def read(path):
    return open(path, encoding='utf-8', newline='').read()


def xml_items(text):
    """[(id, name, slot, level, attrs [(key, value)])] of chaos_items.xml outside the pack block"""
    s, e = text.find(XML_BEGIN), text.find(XML_END)
    if s >= 0:
        text = text[:s] + text[e + len(XML_END):]
    out = []
    for m in re.finditer(r'<item id="(\d+)"[^>]*?name="([^"]*)">(.*?)</item>', text, re.S):
        attrs = re.findall(r'<attribute key="([^"]+)" value="([^"]*)"', m.group(3))
        out.append((int(m.group(1)), m.group(2), attrs))
    return out


def template_uniques(xml_text, items_lua):
    """slot -> [(level, id, attrs)] of the existing uniques (not boss sets, not seasons): the numbers a pack unique copies"""
    slots = {}
    for m in re.finditer(r'\{ name = "[^"]*", id = (\d+), minTier = "[a-z]+", chance = \d+, level = (\d+), slot = "([a-z]+)"(.*?)\}',
                         items_lua, re.S):
        if "season =" in m.group(4) or "set =" in m.group(4) or "pair =" in m.group(4) or "story =" in m.group(4):
            continue   # a story unique (O875) changes a rule of play: its numbers are not a plain unique's to copy
        slots.setdefault(m.group(3), {})[int(m.group(1))] = int(m.group(2))
    out = {}
    want = {'shield': 'shield', 'distance': 'distance', 'wand': 'wand', 'sword': 'sword', 'axe': 'axe', 'club': 'club'}
    for iid, _name, attrs in xml_items(xml_text):
        wt = dict(attrs).get('weaponType')
        for slot, ids in slots.items():
            if iid in ids and (slot not in want or wt == want[slot]):
                out.setdefault(slot, []).append((ids[iid], iid, attrs))
    for v in out.values():
        v.sort()
    return out


def passives(text):
    """id -> (lv, the entry text inside the braces) of unique_passives_config.lua, outside the pack block"""
    s, e = text.find(LUA_BEGIN), text.find(LUA_END)
    if s >= 0:
        text = text[:s] + text[e + len(LUA_END):]
    out = {}
    for m in re.finditer(r'\n\t\[(\d+)\] = \{lv = (\d+), name = "[^"]*", (.*?)\},', text):
        if m.group(3).startswith('namePt ='):
            continue   # the rule passives of the story uniques (O875) carry their own pt-BR name and are not copied
        out[int(m.group(1))] = (int(m.group(2)), m.group(3))
    return out


def band_of(level):
    return next(i for i, (a, b) in enumerate(BANDS) if a <= level <= b)


def pick_template(slot_list, level, avoid=()):
    best = None
    for lv, iid, attrs in slot_list:
        if iid in avoid:
            continue
        d = abs(lv - level)
        if best is None or d < best[0]:
            best = (d, lv, iid, attrs)
    return best


def pick_passive(pas, level, lines, used):
    """the existing passive of the same model band whose lines the piece serves, closest in level (each once if it can)"""
    band = band_of(level)
    cands = []
    for iid, (lv, body) in pas.items():
        m = re.search(r'lines = "([A-Z]+)"', body)
        pl = m.group(1) if m else ''
        if band_of(lv) != band or 'nova' in body or 'perLevel' in body or 'family = "lowlife"' in body:
            continue   # a nova grows with the level and a low-life bonus is sized to its own piece's base:
            # a copy on another level or piece would not keep its model number
        ok = pl == 'ALL' or all(c in lines for c in pl)
        if ok:
            share = 7 if pl == 'ALL' else len(set(pl) & set(lines))
            cands.append((iid in used, -min(share, len(lines)), abs(lv - level), iid, body))
    cands.sort()
    return cands[0][:1] + cands[0][2:] if cands else None


def unique_rows(gear):
    """the pack uniques: the 44 of O867 in table order, then the element build uniques of O873 (so the O867 ones keep the
    templates and passives they had)"""
    return ([g for g in gear if g['tier'] == 'unique' and g['key'] not in ELEMENT_UNIQUES]
            + [g for g in gear if g['key'] in ELEMENT_UNIQUES])


def bosses_near(level, bosses):
    """the bosses whose level is within 0.6-1.6 x the piece's; at least the two closest"""
    near = [n for n, lv in bosses if 0.6 * level <= lv <= 1.6 * level]
    if len(near) < 2:
        near = [n for n, lv in sorted(bosses, key=lambda b: (abs(b[1] - level), b[0]))[:2]]
    return sorted(set(near))


def boss_list():
    """(name, level) of the bosses of bounty_pool.lua and the boss sources of chaos_gear_sets.lua"""
    pool = read(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'bounty_pool.lua'))
    part = pool[pool.find('\tbosses = {'):]
    out = {n: int(lv) for n, lv in re.findall(r'name = "([^"]+)", level = (\d+)', part)}
    gs = read(os.path.join(SERVER, 'data', 'lib', 'chaos_gear_sets.lua'))
    for body in re.findall(r'bosses = \{((?:\{"[^"]+", \d+\},?\s*)*)\}', gs):
        for n, lv in re.findall(r'\{"([^"]+)", (\d+)\}', body):
            out.setdefault(n, int(lv))
    return sorted(out.items())


KEEP_FROM_TEMPLATE = {'weight', 'slotType', 'weaponType', 'ammoType', 'shootType', 'range', 'description', 'equipLevel',
                      'equipLines', 'showattributes'}


def unique_parts(gear):
    """the generated texts of the pack uniques: chaos_items.xml block, pt-BR rows, ChaosUniqueItems block, passives block"""
    xml_text, items_lua, pas_text = read(XML), read(ITEMS_LUA), read(PASSIVES)
    tpl = template_uniques(xml_text, items_lua)
    pas = passives(pas_text)
    bosses = boss_list()
    stats = {}
    import install_item_packs as IP   # the piece's own numbers (the base the unique is a copy of)
    for r in IP.gear_rows():
        stats[r['server_id']] = r
    xml, pt, lua, pv = [], [], [], []
    used_tpl, used_pas = set(), set()
    for g in unique_rows(gear):
        elem_row = ELEMENT_UNIQUES.get(g['key'])
        if elem_row:
            name, pname, en, ptxt = elem_row[2:]
        else:
            name, pname, en, ptxt = UNIQUES[g['key']]
        slot = SLOT_OF[g['gear']]
        lines = LINES_OF.get(g['gear']) or LINES_OF[g['fit'] or 'A']
        if g['gear'] in ('boots', 'amulet', 'ring'):
            lines = LINES_OF['A']
        t = pick_template(tpl[slot], g['level'], used_tpl)
        if t is None:   # O873: more pack uniques of a slot than template uniques; a template serves twice
            t = pick_template(tpl[slot], g['level'])
        used_tpl.add(t[2])
        base = stats[g['server_id']]
        attrs = [('weight', IP.weight(base))]
        own = dict(base['stats'])
        for k, v in base['xml_head']:
            attrs.append((k, v))
        # the base's own numbers, raised by a quarter (a unique sits above a plain piece of its level), then the template's
        # extras (skills, crits, leech, absorbs, the mods line) that the base does not carry
        for k, v in base['stats']:
            if isinstance(v, int) and k not in ('range', 'attackspeed', 'hitChance'):
                v = v + max(1, int(abs(v) * 0.25 + 0.5)) if v > 0 else v
            attrs.append((k, v))
        for k, v in t[3]:
            if k in KEEP_FROM_TEMPLATE or k in own or k in ('attack', 'defense', 'armor', 'extradef') or k.startswith('element'):
                continue
            if k == 'mods':
                attrs.append((k, v))
            elif k.startswith('magic') and any(o.startswith('magic') for o in own):
                continue
            elif k.startswith(('skill', 'magic', 'absorbPercent', 'critical', 'lifeLeech', 'manaLeech', 'speed')):
                attrs.append((k, v))
        attrs.append(('description', '%s (Requires level %d.)' % (en, g['level'])))
        attrs.append(('showattributes', 1))
        body = ''.join('\t\t<attribute key="%s" value="%s" />\n' % (k, v) for k, v in attrs)
        xml.append('\t<!-- %d: pack item %s (pair 100), numbers of the %s unique %d (O867) -->\n'
                   '\t<item id="%d" article="the" name="%s">\n%s\t</item>\n'
                   % (g['server_id'], g['key'], slot, t[2], g['server_id'], name.replace('&', '&amp;'), body))
        pt.append('%d\t%s (Requer nível %%s.)\n' % (g['server_id'], ptxt))
        lua.append('\t{ name = "%s", id = %d, minTier = "boss", chance = %d, level = %d, slot = "%s", pair = %d,\n'
                   '\t  bossOnly = true, monsters = {%s} },\n'
                   % (name, g['server_id'], UNIQUE_CHANCE, g['level'], slot, PAIR,
                      ', '.join('"%s"' % b for b in bosses_near(g['level'], bosses))))
        if elem_row:   # O873 item 5: the element build's own passive
            pv.append('\t[%d] = {lv = %d, name = "%s", family = "attune", lines = "%s", elem = "%s", bonus = %d, other = %d}, '
                      '-- %s (element build, O873)\n' % (g['server_id'], g['level'], pname, elem_row[0], elem_row[1],
                                                         ELEMENT_BONUS, ELEMENT_OTHER, name))
            continue
        p = pick_passive(pas, g['level'], lines, used_pas)
        if not p:
            raise SystemExit('no passive of the band of level %d for lines %s (%s)' % (g['level'], lines, g['key']))
        used_pas.add(p[2])
        pv.append('\t[%d] = {lv = %d, name = "%s", %s}, -- %s (pack, as %d)\n'
                  % (g['server_id'], g['level'], pname, p[3], name, p[2]))
    return ''.join(xml), ''.join(pt), ''.join(lua), ''.join(pv)


def put_block(text, begin, end, block, anchor):
    s = text.find(begin)
    if s >= 0:
        e = text.find(end, s)
        return text[:s] + begin + block + end + text[e + len(end):]
    i = text.rfind(anchor)
    return text[:i] + begin + block + end + text[i:]


def new_texts(gear):
    xml, pt, lua, pv = unique_parts(gear)
    out = {}
    out[XML] = put_block(read(XML), XML_BEGIN, XML_END, xml, '</items>')
    ours = {str(g['server_id']) for g in unique_rows(gear)}   # a unique of the Forge (O1156) may sit on another pack item: its row stays
    rows = [ln for ln in read(PT).splitlines(True) if ln.split('\t', 1)[0] not in ours]
    out[PT] = ''.join(rows) + pt
    items = read(ITEMS_LUA)
    if items.find(LUA_BEGIN) >= 0:
        out[ITEMS_LUA] = put_block(items, LUA_BEGIN, LUA_END, lua, '')
    else:
        i = items.find('\n}\n', items.find('ChaosUniqueItems = {')) + 1
        out[ITEMS_LUA] = items[:i] + LUA_BEGIN + lua + LUA_END + items[i:]
    pas = read(PASSIVES)
    if pas.find(LUA_BEGIN) >= 0:
        out[PASSIVES] = put_block(pas, LUA_BEGIN, LUA_END, pv, '')
    else:
        i = pas.rfind('\t},\n}')
        out[PASSIVES] = pas[:i] + LUA_BEGIN + pv + LUA_END + pas[i:]
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    gear = assign(read_table())
    texts = {OUT: csv_text(gear)}
    if '--check' in args:
        stale = [p for p, t in texts.items() if not os.path.isfile(p) or read(p) != t]
        if not stale:
            sys.path.insert(0, HERE)
            texts.update(new_texts(gear))
            stale = [p for p, t in texts.items() if read(p) != t]
        for p in stale:
            print('%s is stale: run python3 -I server/tools/item_packs_gear.py --write' % os.path.relpath(p, ROOT))
        if stale:
            return 1
        print('item pack gear and pack uniques up to date (%d items, %d uniques)' % (len(gear), len(unique_rows(gear))))
        return 0
    if '--write' in args:
        open(OUT, 'w', encoding='utf-8', newline='').write(texts[OUT])
        sys.path.insert(0, HERE)
        for p, t in new_texts(gear).items():
            open(p, 'w', encoding='utf-8', newline='').write(t)
        print('wrote %s and the pack uniques' % os.path.relpath(OUT, ROOT))
        return 0
    import collections
    c = collections.Counter(g['tier'] for g in gear)
    print('tiers: %s' % dict(c))
    return 0


if __name__ == '__main__':
    sys.exit(main())
