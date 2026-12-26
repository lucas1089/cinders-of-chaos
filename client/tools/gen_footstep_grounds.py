#!/usr/bin/env python3
"""Ground classes of the footsteps (O892): client item id -> footstep class, the table
client/overlay/modules/game_chaosfootsteps/footstep_grounds.lua that game_chaosfootsteps reads.

The inputs are what the repository knows of its grounds by client id: every row of a ground (otb group 1) in the item
tables of our own art, server/data/items/*.csv (art_items.csv, the packs, pair 50, the donor and dark tiles, the temple
and theme items) and client/tools/sprites/art_import/*.csv (the sky, crypt, nature and realm kits, the ruined heaven).
A row's class comes from its words (name, key, family, piece, biome, role): the material word that comes first in the
text wins (CLASS_WORDS: "Grass Dirt Patch" is grass, "Stone Mud" stone, "Mud Wood" mud), a few phrases are read before
that (PHRASES: a stone path is stone, a boardwalk wood), then the family or biome (FAMILY_CLASS), then stone. The stock
grounds have no row here (their client ids are not in the repository): the client classes them by the dat minimap
colour and the ground speed (footsteplogic.lua F.ruleClass).

  python3 -I client/tools/gen_footstep_grounds.py            # writes footstep_grounds.lua, prints the counts
  python3 -I client/tools/gen_footstep_grounds.py --check    # the committed file is what the tables give (CI)
  python3 -I client/tools/gen_footstep_grounds.py --list     # every id with its class and the words that chose it

--check fails when the file differs (a new ground in a table, a changed rule), when a class of footsteplogic.lua's
F.CLASSES is not one of CLASSES, or when one client id would get two classes from two tables."""
import csv
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_chaosfootsteps', 'footstep_grounds.lua')
LOGIC = os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_chaosfootsteps', 'footsteplogic.lua')
SOURCES = ['server/data/items/*.csv', 'client/tools/sprites/art_import/*.csv']
CLASSES = ['stone', 'wood', 'grass', 'dirt', 'sand', 'snow', 'water', 'mud', 'metal', 'marble', 'cloud', 'lavarock']
TEXT_FIELDS = ['name', 'key', 'family', 'piece', 'extra', 'biome', 'role', 'theme']

# phrases read before the single words (a whole phrase, anywhere in the text)
PHRASES = [
    ('stone path', 'stone'), ('boardwalk', 'wood'), ('cloud stone', 'cloud'), ('open sky', 'cloud'),
    ('gold plate', 'metal'), ('gold block', 'metal'), ('forge grate', 'metal'), ('lava ash', 'lavarock'),
    ('ash soil', 'dirt'), ('floortiles', 'stone'), ('rune pad', 'marble'),
]
# material words; the one that comes first in the text wins
CLASS_WORDS = {
    'wood': ['wood', 'wooden', 'plank', 'planks', 'log', 'logs', 'timber', 'parquet', 'deck'],
    'metal': ['metal', 'iron', 'steel', 'grate', 'grating', 'brass', 'copper', 'bronze'],
    'water': ['water', 'shallow', 'shallows', 'ford', 'puddle', 'lagoon', 'lake', 'pool', 'wade'],
    'lavarock': ['lava', 'magma', 'ember', 'molten', 'obsidian', 'basalt', 'cinder', 'volcanic'],
    'cloud': ['cloud', 'clouds', 'void', 'starfield', 'cosmic', 'nebula'],
    'marble': ['marble', 'mosaic', 'tile', 'tiles', 'polished', 'gilded', 'temple', 'jade', 'inlay', 'bathroom'],
    'snow': ['snow', 'snowy', 'ice', 'icy', 'frost', 'frozen', 'rime'],
    'sand': ['sand', 'sandy', 'desert', 'dune', 'dunes', 'beach', 'seabed'],
    'mud': ['meat', 'mud', 'muddy', 'swamp', 'bog', 'marsh', 'mire', 'slime', 'acid', 'gore', 'sludge'],
    'grass': ['grass', 'grassy', 'meadow', 'lawn', 'leaf', 'leaves', 'clover', 'fern', 'stubble', 'hay', 'moss'],
    'dirt': ['dirt', 'earth', 'soil', 'loam', 'clay', 'path', 'road', 'tilled', 'gravel', 'dust', 'grave'],
    'stone': ['stone', 'rock', 'cobble', 'cobblestone', 'brick', 'slate', 'flagstone', 'flagstones', 'granite', 'slab',
              'pebble'],
}
# the words of a floor that names no material: stone after the family has had its say
GENERIC_STONE = ['floor', 'floors', 'cave']
# a family or biome word when the name has no material word ('floors' of a pack sheet)
FAMILY_CLASS = {
    'autumn_graveyard': 'dirt', 'graveyard_kit': 'stone', 'sewer_kit': 'stone', 'throne_room': 'stone',
    'celestial': 'cloud', 'deepsea': 'sand', 'ice': 'snow', 'lava': 'lavarock', 'hauntedfarm': 'dirt',
}
# the words a moss reading gives up to (a mossy cobble is a stone floor)
MOSS_STONE = ('cobble', 'cobblestone', 'stone', 'rock', 'brick', 'flagstone')


def is_ground(row):
    if row.get('otb_group') == '1':
        return True
    if row.get('kind') == 'ground':
        return True
    return 'ground:' in (row.get('flags') or '') or 'ground' in (row.get('dat_flags') or '').split()


def text_of(row):
    parts = []
    for f in TEXT_FIELDS:
        v = row.get(f) or ''
        if f == 'extra':
            v = ' '.join(re.findall(r'family=([a-z0-9_]+)', v))
        parts.append(v)
    t = ' '.join(parts).lower()
    return re.sub(r'[^a-z]+', ' ', t).strip()


def classify(row):
    """(class, reason) of one ground row"""
    name = re.sub(r'[^a-z]+', ' ', (row.get('name') or '').lower()).strip()
    text = text_of(row)
    for hay in (name, text):
        for phrase, cls in PHRASES:
            if re.search(r'\b%s\b' % re.escape(phrase), hay):
                return cls, 'phrase "%s"' % phrase
        words = hay.split()
        best = None
        for cls, ws in CLASS_WORDS.items():
            for w in ws:
                if w in words:
                    i = words.index(w)
                    if cls == 'grass' and w == 'moss' and any(s in words for s in MOSS_STONE):
                        continue
                    if best is None or i < best[0]:
                        best = (i, cls, w)
        if best:
            return best[1], 'word "%s"' % best[2]
    fam = ' '.join([row.get('family') or ''] + re.findall(r'family=([a-z0-9_]+)', row.get('extra') or '')
                   + re.split(r'[ ,]+', row.get('biome') or ''))
    for key in fam.split():
        if key in FAMILY_CLASS:
            return FAMILY_CLASS[key], 'family "%s"' % key
    words = text.split()
    for w in GENERIC_STONE:
        if w in words:
            return 'stone', 'word "%s"' % w
    return 'stone', 'default'


def read_tables(root=ROOT):
    """[(client id, class, reason, source)] of every ground row of the tables, sorted by id"""
    out = []
    for pattern in SOURCES:
        for path in sorted(glob.glob(os.path.join(root, pattern))):
            with open(path, newline='', encoding='utf-8') as fh:
                try:
                    rows = list(csv.DictReader(fh))
                except csv.Error:
                    continue
            if not rows or 'client_id' not in rows[0]:
                continue
            for r in rows:
                if not is_ground(r) or not (r.get('client_id') or '').isdigit():
                    continue
                cls, why = classify(r)
                out.append((int(r['client_id']), cls, why, os.path.relpath(path, root)))
    out.sort()
    return out


def index_of(entries):
    """id -> class, and the ids two tables disagree on"""
    index, clash = {}, []
    for cid, cls, _why, src in entries:
        if cid in index and index[cid] != cls:
            clash.append('%d: %s and %s (%s)' % (cid, index[cid], cls, src))
        index.setdefault(cid, cls)
    return index, clash


def ranges(ids):
    out = []
    ids = sorted(ids)
    i = 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1] == ids[j] + 1:
            j += 1
        out.append(str(ids[i]) if i == j else '{%d, %d}' % (ids[i], ids[j]))
        i = j + 1
    return out


def render(index):
    by = {c: [] for c in CLASSES}
    for cid, cls in index.items():
        by[cls].append(cid)
    lines = ['-- Generated by client/tools/gen_footstep_grounds.py from the item tables of our own art. Do not edit.',
             '-- The footstep class of every ground of our art by client id (O892); a number is one id, a pair a range.',
             '-- The stock grounds are not listed: footsteplogic.lua F.ruleClass reads their minimap colour and speed.',
             'ChaosFootstepGrounds = {', '  version = 1,', '  count = %d,' % len(index), '  classes = {']
    for cls in CLASSES:
        items = ranges(by[cls])
        lines.append('    %s = {' % cls)
        row = '     '
        for it in items:
            if len(row) + len(it) + 2 > 118:
                lines.append(row.rstrip())
                row = '     '
            row += ' ' + it + ','
        if row.strip():
            lines.append(row.rstrip())
        lines.append('    },')
    lines += ['  },', '}', 'return ChaosFootstepGrounds', '']
    return '\n'.join(lines)


def logic_classes(text):
    m = re.search(r'F\.CLASSES = \{([^}]*)\}', text)
    return re.findall(r"'([a-z]+)'", m.group(1)) if m else []


def counts(index):
    c = {k: 0 for k in CLASSES}
    for cls in index.values():
        c[cls] += 1
    return c


def main(argv):
    entries = read_tables()
    index, clash = index_of(entries)
    errs = list(clash)
    if os.path.isfile(LOGIC):
        lc = logic_classes(open(LOGIC, encoding='utf-8').read())
        if lc != CLASSES:
            errs.append('footsteplogic.lua F.CLASSES %s is not CLASSES %s' % (lc, CLASSES))
    text = render(index)
    if '--list' in argv:
        for cid, cls, why, src in entries:
            print('%6d %-9s %-24s %s' % (cid, cls, why, src))
        return 0
    if errs:
        print('\n'.join(errs))
        return 1
    if '--check' in argv:
        have = open(OUT, encoding='utf-8').read() if os.path.isfile(OUT) else ''
        if have != text:
            print('footstep_grounds.lua is stale: run python3 -I client/tools/gen_footstep_grounds.py')
            return 1
        print('gen_footstep_grounds: %d ground ids in %d classes: ok' % (len(index), len([1 for v in counts(index).values() if v])))
        return 0
    with open(OUT, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)
    print('wrote %s: %d ground ids' % (os.path.relpath(OUT, ROOT), len(index)))
    for cls, n in counts(index).items():
        print('  %-9s %d' % (cls, n))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
