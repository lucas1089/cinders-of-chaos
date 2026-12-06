#!/usr/bin/env python3
"""Monster sound families (O891; client game_chaossound, server worldsound.lua; server/README.md "Monster sounds and
biome ambience (O891)").

Every monster the server knows by name gets one sound family: the client plays that family's attack, hurt, death and
(for some families) idle sounds. The table is server/data/monster/monster_families.csv (name, family, why), made by the
rules below and checked by hand; server/data/scripts/chaos/monstersound_families.lua is generated from it for the
server, which sends it to the client at login (opcode 124, action `families`).

The names: the hunt and boss lists of data/scripts/chaos/bounty_pool.lua and every monster file of data/monster
(XML <monster name=...> and Lua Game.createMonsterType(...)). The family of a new name, in this order:
  1. word   a whole word of the name in WORDS (the first family in FAMILY_ORDER whose list has one; then PHRASES)
  2. race   the race of our own monster file when it is plain (undead, fire, energy)
  3. look   the family most monsters of the same outfit look already have (bounty_pool.lua `look`)
  4. hand   a row written by hand (why = hand): the rules leave it, the csv keeps it

  python3 -I server/tools/gen_monster_families.py --check    # every name has a row, no stray rows, families known,
                                                             # the Lua table current, every family has a monster
  python3 -I server/tools/gen_monster_families.py --write    # adds rows for new names by the rules (refuses a name no
                                                             # rule names: write its row by hand), drops stray rows,
                                                             # writes the Lua table
  python3 -I server/tools/gen_monster_families.py --unmatched   # the names no rule names (for hand rows)
"""
import csv
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.normpath(os.path.join(HERE, '..'))
POOL = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'bounty_pool.lua')
MONSTER_DIR = os.path.join(SERVER, 'data', 'monster')
CSV = os.path.join(MONSTER_DIR, 'monster_families.csv')
LUA = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'monstersound_families.lua')

# the families, the client's sound sets (game_chaossound soundlogic.lua S.FAMILIES holds the same list)
FAMILIES = ['undead', 'ghost', 'beast', 'insect', 'demon', 'dragon', 'fire', 'ice', 'earth', 'energy', 'humanoid',
            'golem', 'slime']

# order of the word rules: a name with words of two families takes the first (a "fire elemental" is fire, a
# "skeleton warrior" undead, a "frost dragon" a dragon)
FAMILY_ORDER = ['ghost', 'undead', 'golem', 'dragon', 'demon', 'fire', 'ice', 'energy', 'slime', 'insect', 'earth',
                'beast', 'humanoid']

WORDS = {
    'ghost': ['ghost', 'ghosts', 'wraith', 'spectre', 'specter', 'spirit', 'phantom', 'phantasm', 'banshee', 'shade',
              'apparition', 'wisp', 'poltergeist', 'haunt', 'haunting', 'revenant', 'soul', 'souls', 'spectral',
              'wailing', 'gloom', 'ethereal', 'shadow', 'nightmare'],
    'undead': ['skeleton', 'skeletal', 'skull', 'bone', 'bones', 'bonelord', 'lich', 'zombie', 'ghoul', 'mummy',
               'vampire', 'vampiric', 'undead', 'corpse', 'corpses', 'risen', 'grave', 'crypt', 'tomb', 'dead',
               'deathslicer', 'necromancer', 'necro', 'death', 'dread', 'blightwalker', 'betrayed', 'gravedigger',
               'mortis', 'barrow', 'barrows', 'ossuary', 'marrow', 'rotting', 'cadaver', 'hollow',
               'deathling', 'draugr', 'wight', 'ghast'],
    'golem': ['golem', 'golems', 'construct', 'automaton', 'gargoyle', 'statue', 'sentinel', 'machine', 'mechanical',
              'clockwork', 'colossus', 'juggernaut', 'animated', 'armour', 'armor', 'obelisk', 'totem', 'idol',
              'sentry', 'pillar', 'titan'],
    'dragon': ['dragon', 'dragons', 'drake', 'wyrm', 'wyvern', 'hydra', 'serpent', 'snake', 'cobra', 'viper',
               'lizard', 'lizards', 'crocodile', 'turtle', 'tortoise', 'basilisk', 'salamander', 'frog', 'toad',
               'raptor', 'dragonling', 'naga', 'lindwurm', 'chimera', 'manticore', 'kraken', 'leviathan', 'serpentine',
               'thornback', 'stonerefiner', 'dino', 'reptile'],
    'demon': ['demon', 'demonic', 'devil', 'fiend', 'imp', 'hellhound', 'hellspawn', 'hellfire', 'hell', 'infernal',
              'diabolic', 'abyssal', 'abyss', 'succubus', 'incubus', 'hellflayer', 'dreadlord', 'archdemon',
              'destroyer', 'juggernaut', 'pit', 'void', 'chaos', 'nightfiend', 'gozzler', 'grimeleech', 'vexclaw',
              'hellgorak', 'fury', 'furies', 'cleftfiend', 'balor', 'tormentor'],
    'fire': ['fire', 'flame', 'flames', 'blaze', 'blazing', 'ember', 'embers', 'magma', 'lava', 'inferno', 'pyre',
             'cinder', 'cinders', 'burning', 'molten', 'scorch', 'scorched', 'phoenix', 'smoke', 'salamander',
             'efreet', 'ifrit', 'firestarter', 'pyro', 'blazewing'],
    'ice': ['ice', 'frost', 'frozen', 'snow', 'winter', 'glacier', 'glacial', 'crystalline', 'cold',
            'chill', 'rime', 'rimeshroud', 'yeti', 'blizzard', 'tide', 'icecold', 'hailstorm',
            'sleet', 'arctic', 'polar'],
    'energy': ['energy', 'lightning', 'storm', 'thunder', 'spark', 'sparks', 'volt', 'arc', 'arcspark', 'plasma',
               'charged', 'overcharged', 'static', 'electric', 'tempest', 'aether', 'arcane', 'mana', 'nightglass',
               'emitter', 'stormkeep', 'wind', 'air'],
    'slime': ['slime', 'ooze', 'blob', 'jelly', 'sludge', 'plague', 'pestilence', 'rot', 'rotworm', 'worm', 'worms',
              'leech', 'grub', 'maggot', 'larva', 'muck', 'toxic', 'acid', 'acidic', 'mould',
              'mold', 'fungus', 'fungal', 'spore', 'spores', 'mushroom', 'defiler', 'squid', 'bloated', 'gelatinous',
              'drownkin', 'corpse-grub', 'disease', 'diseased', 'blight', 'filth'],
    'insect': ['spider', 'spiders', 'tarantula', 'scarab', 'beetle', 'beetles', 'ant', 'ants', 'wasp', 'bee', 'bees',
               'hornet', 'scorpion', 'centipede', 'insect', 'insectoid', 'mantis', 'bug', 'fly', 'flies', 'moth',
               'butterfly', 'locust', 'crab', 'lobster', 'crawler', 'sandcrawler', 'carapace', 'chitin', 'swarm',
               'swarmer', 'tick', 'mite', 'weaver', 'broodmother', 'brood', 'hive', 'kollos', 'spidris', 'termite',
               'cockroach', 'dragonfly', 'arachnid', 'armorback', 'sporeback', 'quara'],
    'earth': ['earth', 'rock', 'mud', 'sand', 'dirt', 'quake', 'tremor', 'boulder', 'nettle', 'plant', 'tree', 'treant',
              'ent', 'root', 'roots', 'rootmaw', 'thorn', 'thorns', 'vine', 'vines', 'bramble', 'briar', 'leaf',
              'carniphila', 'dryad', 'flower', 'bush', 'wood', 'oak', 'willow', 'bark', 'moss', 'nymph',
              'gravel', 'clay', 'earthen', 'terra', 'geo', 'shrub', 'lotus', 'nettle'],
    'beast': ['wolf', 'wolves', 'bear', 'lion', 'tiger', 'panther', 'leopard', 'cat', 'boar', 'pig', 'hyaena', 'hyena',
              'rat', 'rats', 'bat', 'bats', 'badger', 'skunk', 'fox', 'dog', 'hound', 'jackal', 'coyote', 'deer',
              'stag', 'elk', 'buffalo', 'bison', 'bull', 'cow', 'ox', 'yak', 'mammoth', 'rhino', 'elephant', 'ape',
              'gorilla', 'monkey', 'chimp', 'baboon', 'kongra', 'sibang', 'merlkin', 'penguin', 'panda', 'werewolf',
              'werebear', 'werelion', 'wereboar', 'werebadger', 'werehyaena', 'werefox', 'warg', 'worg', 'beast',
              'beasts', 'gnarlhound', 'horse', 'pony', 'unicorn', 'bird', 'eagle', 'hawk', 'vulture', 'crow', 'raven',
              'owl', 'parrot', 'chicken', 'griffin', 'gryphon', 'harpy', 'roc', 'squirrel', 'rabbit', 'hare', 'mole',
              'sheep', 'lamb', 'goat', 'ram', 'camel', 'llama', 'kitten', 'pup', 'cub', 'hog', 'sabretooth',
              'crustacea', 'shark', 'fish', 'eel', 'piranha', 'seal', 'walrus', 'dolphin', 'whale',
              'manta', 'gnoll', 'troglodyte', 'ratling', 'rodent', 'vermin', 'feline', 'canine', 'jaguar',
              'lynx', 'cougar', 'puma', 'howler', 'prowler', 'maw', 'fang', 'fangs', 'claw', 'claws',
              'pack', 'alpha', 'tusk', 'tusked', 'horned'],
    'humanoid': ['orc', 'orcs', 'troll', 'trolls', 'goblin', 'goblins', 'bandit', 'bandits', 'thief', 'brigand',
                 'pirate', 'cultist', 'cult', 'knight', 'warrior', 'warlord', 'soldier', 'guard', 'mage', 'wizard',
                 'sorcerer', 'sorceress', 'witch', 'warlock', 'shaman', 'priest', 'priestess', 'monk', 'hunter',
                 'archer', 'ranger', 'assassin', 'smuggler', 'outlaw', 'nomad', 'barbarian', 'amazon', 'valkyrie',
                 'dwarf', 'dwarven', 'elf', 'elven', 'giant', 'cyclops', 'ogre', 'minotaur', 'centaur', 'kobold',
                 'gnome', 'human', 'man', 'woman', 'lord', 'lady', 'king', 'queen', 'prince', 'princess', 'baron',
                 'duke', 'captain', 'commander', 'general', 'chief', 'chieftain', 'champion', 'gladiator', 'berserker',
                 'marauder', 'raider', 'scout', 'acolyte', 'adept', 'apprentice', 'novice', 'disciple', 'zealot',
                 'fanatic', 'heretic', 'inquisitor', 'paladin', 'templar', 'crusader', 'savant', 'scholar', 'sage',
                 'engineer', 'glider', 'clan', 'tribe', 'footman', 'grunt', 'brute', 'thug', 'mercenary', 'slaver',
                 'executioner', 'butcher', 'hag', 'crone', 'mystic', 'oracle', 'seer', 'enchanter', 'enchantress',
                 'illusionist', 'conjurer', 'summoner', 'evoker', 'invoker', 'battlemaster', 'dworc', 'frog-man',
                 'lizardman', 'chakoya', 'tribesman', 'villager', 'peasant', 'farmer', 'merchant', 'nomads', 'djinn',
                 'marid', 'efreet', 'arch-sorcerer', 'sorcerers', 'ninja', 'samurai', 'ronin', 'bard', 'jester',
                 'hero', 'renegade', 'deserter', 'traitor', 'poacher', 'harvester', 'blacksmith',
                 'smith', 'miner', 'worker', 'slave', 'prisoner', 'convict', 'madman', 'lunatic', 'troglodytes',
                 'boss', 'big', 'master', 'mistress', 'matron', 'elder', 'high', 'arch', 'grand', 'warmaster'],
}

# two-word phrases tried before the single words
PHRASES = {
    'fire elemental': 'fire', 'energy elemental': 'energy', 'earth elemental': 'earth', 'water elemental': 'ice',
    'ice elemental': 'ice', 'blistering fire': 'fire', 'massive fire': 'fire', 'massive water': 'ice',
    'massive energy': 'energy', 'massive earth': 'earth', 'mud golem': 'golem', 'lost soul': 'ghost',
    'dark torturer': 'demon', 'hand of cursed fate': 'demon', 'dawnfire asura': 'demon', 'midnight asura': 'demon',
}

# more word parts, only for compound words (never a whole word on their own)
PARTS = {
    'golem': ['armor', 'steel', 'stonebark', 'forgewarden', 'brass'],
    'ghost': ['geist', 'wraith', 'shade', 'mourn', 'dirge', 'sorrow', 'terror', 'dread', 'dream', 'shadow', 'gloom',
              'soul', 'haunt'],
    'undead': ['skull', 'grave', 'tomb', 'lich', 'rattle', 'bone', 'thrall', 'gibbet', 'gallows', 'carcass', 'corpus',
               'corpse', 'death', 'hollow', 'doom'],
    'dragon': ['wrym', 'wyrm', 'scale', 'drake', 'crocodile', 'caiman', 'goanna', 'saurus', 'dragon'],
    'demon': ['hellhunter', 'infernal', 'pitlord', 'warp', 'void', 'devil'],
    'fire': ['blaze', 'cinder', 'pyre', 'pyro', 'flare', 'soot', 'slag', 'embermaw', 'emberlode', 'embered', 'ashmaw'],
    'ice': ['rime', 'frost', 'winter', 'brine', 'saltkin', 'coral', 'crystal'],
    'energy': ['storm', 'shock', 'thunder', 'volt'],
    'slime': ['ooze', 'sludgejaw', 'plague', 'worm', 'gut', 'bloat', 'leech', 'shroom', 'mycel', 'mire', 'swamp',
              'blight'],
    'insect': ['stinger', 'skitter', 'chitter', 'wasp', 'widow', 'terramite', 'beetle', 'spider', 'brood', 'shell',
               'weaver'],
    'earth': ['root', 'bark', 'bloom', 'thorn', 'moss', 'wood', 'treeling', 'pillar', 'geode'],
    'beast': ['fang', 'maw', 'claw', 'tusk', 'mane', 'hide', 'beak', 'jaw', 'horn', 'beast', 'bristle', 'wing',
              'lycan', 'were', 'mouse', 'behemoth', 'bear', 'tiger', 'panther', 'lion', 'wolf'],
    'humanoid': ['reaver', 'hunter', 'smith', 'guard', 'blade', 'priest', 'mancer', 'caller', 'shaper', 'mage',
                 'brute', 'cleaver', 'crusher', 'breaker', 'buccaneer', 'corsair', 'looter', 'plunderer', 'mastermind',
                 'grandmaster', 'hierarch', 'pyrarch', 'reaper'],
}

RACE = {'undead': 'undead', 'fire': 'fire', 'energy': 'energy'}


def words_of(name):
    return re.findall(r"[a-z][a-z'\-]*", name.lower())


def by_word(name):
    low = ' '.join(words_of(name))
    for phrase, fam in PHRASES.items():
        if re.search(r'(^| )' + re.escape(phrase) + r'( |$)', low):
            return fam, 'phrase:' + phrase
    ws = set()
    for w in words_of(name):
        ws.add(w)
        for part in w.split('-'):
            ws.add(part)
        if w.endswith("'s"):
            ws.add(w[:-2])
    for fam in FAMILY_ORDER:
        for w in WORDS[fam]:
            if w in ws:
                return fam, 'word:' + w
    # a compound word that starts or ends with a rule word of 4 letters or more (Bonecrusher, Cinderclaw)
    for fam in FAMILY_ORDER:
        for w in PARTS.get(fam, []):
            for x in ws:
                if x != w and (x.startswith(w) or x.endswith(w)):
                    return fam, 'part:' + w
    return None, None


# ---------------------------------------------------------------- the names
def read_text(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def read_pool(path=POOL):
    """[(name, look)] of the hunt and boss lists"""
    out = []
    for m in re.finditer(r'\{name = "([^"]+)",[^}]*?look = (\d+)', read_text(path)):
        out.append((m.group(1), int(m.group(2))))
    return out


def read_monster_files(root=MONSTER_DIR):
    """{name: race} of every monster file (XML and Lua) under data/monster"""
    out = {}
    for dirpath, _, files in os.walk(root):
        for f in sorted(files):
            p = os.path.join(dirpath, f)
            if f.endswith('.xml'):
                t = read_text(p)
                for m in re.finditer(r'<monster\s+name="([^"]+)"[^>]*?(?:race="([a-z]+)")?[^>]*>', t):
                    out.setdefault(m.group(1), m.group(2) or '')
            elif f.endswith('.lua'):
                t = read_text(p)
                m = re.search(r'Game\.createMonsterType\("([^"]+)"\)', t)
                if m:
                    r = re.search(r'monster\.race\s*=\s*"([a-z]+)"', t)
                    out.setdefault(m.group(1), r.group(1) if r else '')
    return out


def all_names(pool=None, files=None):
    pool = read_pool() if pool is None else pool
    files = read_monster_files() if files is None else files
    names = {}
    for n, _ in pool:
        names[n.lower()] = n
    for n in files:
        names.setdefault(n.lower(), n)
    return names


def propose(pool, files, rows):
    """{lower name: (family, why)} for the names the rules can name; rows (lower name -> row) of hand rows stay"""
    names = all_names(pool, files)
    looks = {n.lower(): look for n, look in pool}
    races = {n.lower(): r for n, r in files.items()}
    out = {}
    for low, name in names.items():
        fam, why = by_word(name)
        if not fam and RACE.get(races.get(low, '')):
            fam, why = RACE[races[low]], 'race:' + races[low]
        if fam:
            out[low] = (fam, why)
    for low, r in rows.items():
        if r['why'] == 'hand' and low in names:
            out[low] = (r['family'], 'hand')
    # look: the family most monsters of the same look have (a vote among named ones)
    votes = {}
    for low, look in looks.items():
        if low in out and look:
            votes.setdefault(look, Counter())[out[low][0]] += 1
    for low, name in names.items():
        if low not in out:
            look = looks.get(low)
            if look and look in votes:
                fam = sorted(votes[look].items(), key=lambda kv: (-kv[1], FAMILIES.index(kv[0])))[0][0]
                out[low] = (fam, 'look:%d' % look)
    return names, out


# ---------------------------------------------------------------- csv and Lua
FIELDS = ['name', 'family', 'why']


def read_rows(path=CSV):
    if not os.path.isfile(path):
        return {}
    with open(path, newline='', encoding='utf-8') as f:
        return {r['name'].lower(): r for r in csv.DictReader(f)}


def write_rows(rows, path=CSV):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        for low in sorted(rows):
            w.writerow({k: rows[low][k] for k in FIELDS})


def lua_text(rows):
    by = {fam: [] for fam in FAMILIES}
    for low in sorted(rows):
        by[rows[low]['family']].append(low)
    lines = ['-- Monster sound families (O891). GENERATED by server/tools/gen_monster_families.py from',
             '-- data/monster/monster_families.csv: do not edit by hand. Family -> monster names in lower case; the server',
             '-- sends it to the client at login (worldsound.lua, opcode 124, action `families`).',
             '-- %d monsters in %d families.' % (len(rows), len(FAMILIES)),
             'return {']
    for fam in FAMILIES:
        lines.append('\t%s = {' % fam)
        for low in by[fam]:
            lines.append('\t\t"%s",' % low.replace('\\', '\\\\').replace('"', '\\"'))
        lines.append('\t},')
    lines.append('}')
    return '\n'.join(lines) + '\n'


def problems(rows, names):
    errs = []
    for low in sorted(set(names) - set(rows)):
        errs.append('%s: no row in monster_families.csv (run --write, or write a hand row)' % names[low])
    for low in sorted(set(rows) - set(names)):
        errs.append('%s: row names no monster of the pool or the monster files' % rows[low]['name'])
    for low, r in sorted(rows.items()):
        if r['family'] not in FAMILIES:
            errs.append('%s: family %r is not one of %s' % (r['name'], r['family'], ', '.join(FAMILIES)))
        if not r['why']:
            errs.append('%s: no why' % r['name'])
    used = Counter(r['family'] for r in rows.values())
    for fam in FAMILIES:
        if not used[fam]:
            errs.append('family %s has no monster' % fam)
    return errs


def check():
    rows = read_rows()
    names = all_names()
    errs = problems(rows, names)
    if not errs:
        want = lua_text(rows)
        have = read_text(LUA) if os.path.isfile(LUA) else ''
        if want != have:
            errs.append('monstersound_families.lua is not current (run --write)')
    if errs:
        print('\n'.join(errs))
        return 1
    used = Counter(r['family'] for r in rows.values())
    print('gen_monster_families: %d monsters, %s: ok' % (len(rows), ', '.join('%s %d' % (f, used[f]) for f in FAMILIES)))
    return 0


def write():
    pool, files = read_pool(), read_monster_files()
    rows = read_rows()
    names, prop = propose(pool, files, rows)
    missing = []
    new = {}
    for low, name in names.items():
        if low in rows:
            new[low] = rows[low]
        elif low in prop:
            new[low] = {'name': name, 'family': prop[low][0], 'why': prop[low][1]}
        else:
            missing.append(name)
    write_rows(new)
    with open(LUA, 'w', encoding='utf-8') as f:
        f.write(lua_text(new))
    if missing:
        print('no rule names these (write a hand row each, why = hand):\n  ' + '\n  '.join(sorted(missing)))
        return 1
    return check()


def main(argv):
    if '--check' in argv:
        return check()
    if '--write' in argv:
        return write()
    if '--unmatched' in argv:
        names, prop = propose(read_pool(), read_monster_files(), read_rows())
        for low in sorted(set(names) - set(prop)):
            print(names[low])
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
