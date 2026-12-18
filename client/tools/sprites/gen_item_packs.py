#!/usr/bin/env python3
"""The animated 32 x 32 item icons of 21 purchased item packs as new client items of pair 100 (O866; client/MANIFEST.md
"Item packs (O866)", server/README.md "Item packs (O866)").

    python3 -I gen_item_packs.py table --src CAT=DIR ... [--write]   # the table art_import/item_packs.csv and item_packs.sums
                                                  #   from the packs (one folder a category, the categories of CATEGORIES)
    python3 -I gen_item_packs.py check [--src CAT=DIR ...]            # CI, no pack: table rules, sums, wire rows, ids file;
                                                  #   with --src also the table and every picture against the packs
    python3 -I gen_item_packs.py ids [--check]                       # -> server/data/lib/chaos_item_packs_ids.lua
    python3 -I gen_item_packs.py build DAT SPR OUT_DIR --src DIR ...  # pair 99 (dat md5 07f3b7b8...) -> OUT_DIR (pair 100)
    python3 -I gen_item_packs.py live DAT SPR                         # the pair holds every row at its id, pixel for pixel;
                                                  #   a pair without the items is pending while client_pair.PAIR_ASSETS < 100
    python3 -I gen_item_packs.py preview OUT.mp4 --dat D --spr S      # every item animating on a pair floor, 1x then 3x
                                                  #   (ffmpeg; never committed)

Owner 2026-12-05 (pt-BR): "Pode começar o par 100, usa tudo". 21 purchased packs of 32 x 32 RPG item icons (docs/CREDITS.md):
weapons, staffs, spellbooks, armour, jewellery, containers and tools, 565 icons in all. Their licence allows use and edits in
our game and forbids redistributing the files and any machine-learning use, and the repository is public: no picture of the
packs is committed or sent to a service. The table names each source by `src`, the first 12 hex of the sha256 of its file
(the spritesheet of an animated icon, the still PNG of a static one; no file or pack name) and item_packs.sums holds the
digest of the frames as imported. The packs are read by this local script only; nothing in them is run.

Two pack layouts: one folder an icon (NAME_spritesheet.png, 32 px frames left to right, and a README.txt whose line "Frame
durations (milliseconds, in order): ..." gives the timing), or static/ (one PNG an icon, in category sub folders or not),
spritesheet/ (the animated ones, same relative path) and one README.txt with a "[section]" and a "NAME N frames: ms ..." line
an icon ("static" for a still one). Each --src of `table` names the category of its folder (CAT=DIR): the pack is not named.

Picks: every icon. Icons of two packs that are the same pixel for pixel (the mixed packs repeat icons of the others: the
mage pack's books and staffs, the knight pack's swords, the axe-and-mace pack) become one item, owned by the first category
of OWNER_ORDER that has it; two different pictures under one name keep both (the second key takes its category word). An icon
whose frames are all the same picture (the empty buckets and the unlit lamps) is one still phase.

Import: the frames of the spritesheet (32 x 32 each, in order) as the phases of a 1 x 1 item with an animator that runs on its
own (async, loop forever, start 0) and the pack's duration a phase; alpha cut at 128 (0 / 255, colour under a clear pixel
cleared); identical frames stored once. Dat flags: those of a stock item of the same kind (STOCK_OF: the sword, axe, club,
bow, crossbow, rod, spellbook, steel shield, helmet, plate armour, plate legs, leather boots, scarf, gold ring, backpack, rope
and the tools, torch), market data dropped: pickupable, moveable, the slot, multi-use, container. Ids: client 45497.. after the
45,496 items of pair 99, server id = client id + 4000 (49497..).

Server: server/tools/install_item_packs.py (install_all step `itempacks`, behind client_pair.PAIR_ITEM_PACKS = 100) writes
the items.otb nodes and an items.xml block (English names, weight, slot, weapon type, low placeholder numbers that wait for
the loot and unique pass); the phase byte of the animated ones follows server/data/items/item_wire_packs.csv. Ids file:
server/data/lib/chaos_item_packs_ids.lua. Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import csv
import glob
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

TABLE = os.path.join(HERE, 'art_import', 'item_packs.csv')
SUMS = os.path.join(HERE, 'art_import', 'item_packs.sums')
WIRE = os.path.join(REPO, 'server', 'data', 'items', 'item_wire_packs.csv')
IDS_LUA = os.path.join(REPO, 'server', 'data', 'lib', 'chaos_item_packs_ids.lua')

PAIR = 100                                           # client_pair.PAIR_ITEM_PACKS
SOURCE_PAIR = 99
SOURCE_DAT_MD5 = '07f3b7b8c25f90b464dd7a69090e2032'  # pair 99 as built on 2026-12-05 (client/MANIFEST.md "Pair 100")
EXPECT_ITEMS = 45496                                 # the last item of pair 99 (the library realms end at 45496)
FIRST = EXPECT_ITEMS + 1
SERVER_OFFSET = 4000
CELL = 32
ANIM_HEAD = (1, 0, 0)                                # async, loop forever, start at phase 0
MS_MIN, MS_MAX = 20, 5000
COLUMNS = ('n', 'category', 'key', 'client_id', 'server_id', 'kind', 'stock', 'name', 'src', 'frames', 'ms')

# the categories in the order the items are numbered (the 21 packs, one each)
CATEGORIES = ('mage', 'staffs', 'swords', 'knight', 'bows', 'axes', 'axes_maces', 'crossbows', 'containers', 'spellbooks',
              'maces', 'tools', 'armor', 'legs', 'shields', 'boots', 'hats', 'necklaces', 'rings', 'helmets', 'sets')
# who owns an icon two packs share: the packs of one kind first, the mixed packs last
OWNER_ORDER = ('staffs', 'swords', 'bows', 'axes', 'crossbows', 'containers', 'spellbooks', 'maces', 'tools', 'armor', 'legs',
               'shields', 'boots', 'hats', 'necklaces', 'rings', 'helmets', 'sets', 'mage', 'knight', 'axes_maces')
CAT_WORD = {'mage': 'mage', 'staffs': 'staff', 'swords': 'sword', 'knight': 'knight', 'bows': 'bow', 'axes': 'axe',
            'axes_maces': 'war', 'crossbows': 'crossbow', 'containers': 'pack', 'spellbooks': 'book', 'maces': 'mace',
            'tools': 'tool', 'armor': 'armor', 'legs': 'legs', 'shields': 'shield', 'boots': 'boots', 'hats': 'hat',
            'necklaces': 'necklace', 'rings': 'ring', 'helmets': 'helmet', 'sets': 'set'}

# the stock item whose dat flags a kind copies (client ids of the 10.98 base; market data dropped)
STOCK_OF = {'sword': 3264, 'greatsword': 3264, 'axe': 3274, 'club': 3270, 'maul': 3270, 'bow': 3350, 'crossbow': 3349,
            'staff': 3066, 'spellbook': 3059, 'shield': 3409, 'helmet': 3351, 'hat': 3351, 'armor': 3357, 'robe': 3357,
            'legs': 3557, 'boots': 3552, 'amulet': 3572, 'ring': 3063, 'container': 2854, 'tool': 3003, 'light': 2920}
TOOL_STOCK = (('pickaxe', 3456), ('shovel', 3457), ('fishing_rod', 3483), ('machete', 3308), ('scythe', 3453),
              ('crowbar', 3304))
KINDS = tuple(STOCK_OF)
SMALL_WORDS = ('of', 'the')
ROBE_WORDS = ('robe', 'coat', 'jacket', 'dolman', 'jupon', 'vestments')
ARMOR_WORDS = ROBE_WORDS + ('armor', 'breastplate', 'cuirass', 'plate', 'plates', 'hauberk', 'carapace', 'lamellar',
                            'brigandine', 'mail')
# names a stock or Chaos item already has (the engine finds a loot item by its name: a second item of that name breaks the
# loot of the monsters that drop it, O794); install_item_packs.py refuses any other clash
NAME_CLASH = {
    'Arcane Staff': 'Arcanist Staff', 'Assassin Dagger': 'Assassin Kris', 'Bone Sword': 'Bonecarved Sword',
    'Bucket': 'Wooden Pail', 'Crowbar': 'Iron Crowbar', 'Dark Armor': 'Darksteel Armor', 'Dwarven Axe': 'Dwarfsteel Axe',
    'Gem Pouch': 'Jeweller Pouch', 'Hammer': 'Smith Hammer', 'Hoe': 'Field Hoe', 'Ice Shard Ring': 'Frost Shard Ring',
    'Machete': 'Jungle Machete', 'Paladin Armor': 'Paladin Plate', 'Pitchfork': 'Farm Pitchfork', 'Rapier': 'Duelling Rapier',
    'Rope': 'Coiled Rope', 'Saw': 'Carpenter Saw', 'Scimitar': 'Desert Scimitar', 'Scythe': 'Reaper Scythe',
    'Shovel': 'Digging Shovel', 'Sickle': 'Harvest Sickle', 'Torch': 'Pitch Torch', 'Watering Can': 'Garden Watering Can',
}


class PackError(Exception):
    pass


# -------------------------------------------------------------------------------------------------------- the kinds
def words_of(key):
    return key.split('_')


def kind_of(cat, key):
    """our kind of an icon by its category and the words of its key"""
    w = words_of(key)
    if cat in ('staffs',):
        return 'staff'
    if cat == 'spellbooks':
        return 'spellbook'
    if cat in ('swords',):
        return 'greatsword' if 'greatsword' in w else 'sword'
    if cat == 'bows':
        return 'bow'
    if cat == 'crossbows':
        return 'crossbow'
    if cat == 'axes':
        return 'axe'
    if cat == 'maces':
        return 'maul' if 'maul' in w else 'club'
    if cat == 'containers':
        return 'container'
    if cat == 'tools':
        return 'light' if ('torch' in w or 'lantern' in w) else 'tool'
    if cat == 'armor':
        return 'robe' if set(w) & set(ROBE_WORDS) else 'armor'
    if cat == 'legs':
        return 'legs'
    if cat == 'shields':
        return 'shield'
    if cat == 'boots':
        return 'boots'
    if cat == 'hats':
        return 'hat'
    if cat == 'helmets':
        return 'helmet'
    if cat == 'necklaces':
        return 'amulet'
    if cat == 'rings':
        return 'ring'
    # the mixed packs: by the last word
    last = w[-1]
    if last in ('staff', 'rod', 'sceptre'):
        return 'staff'
    if last == 'book':
        return 'spellbook'
    if last in ('greatsword',):
        return 'greatsword'
    if last in ('sword', 'saber', 'sabre', 'blade', 'rapier', 'scimitar', 'gladius', 'runeblade', 'khopesh', 'falchion',
                'dagger'):
        return 'sword'
    if last in ('axe', 'hatchet', 'cleaver'):
        return 'axe'
    if last in ('maul',):
        return 'maul'
    if last in ('mace', 'hammer', 'club', 'warhammer'):
        return 'club'
    if last in ('helm', 'helmet'):
        return 'helmet'
    if last in ('hat', 'hood', 'cowl', 'cap'):
        return 'hat'
    if last in ('legs',):
        return 'legs'
    if last in ('boots', 'greaves', 'sabatons'):
        return 'boots'
    if last in ROBE_WORDS:
        return 'robe'
    return 'armor'


def stock_of(kind, key):
    if kind == 'tool':
        for word, cid in TOOL_STOCK:
            if word in key:
                return cid
    return STOCK_OF[kind]


def name_of(key, cat, kind):
    """the English item name, title case: the words of the key; an armour key without an armour word ends in Armor; a
    name a stock or Chaos item has is changed by NAME_CLASH"""
    w = words_of(key)
    if kind in ('armor', 'robe') and not set(w) & set(ARMOR_WORDS):
        w = w + ['armor']
    name = ' '.join(x if (i and x in SMALL_WORDS) else x.capitalize() for i, x in enumerate(w))
    return NAME_CLASH.get(name, name)


# -------------------------------------------------------------------------------------------------------- the packs
def file_src(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def prepare(a):
    """(hard alpha frame, pixels snapped): alpha cut at 128 (0 / 255), no colour under a clear pixel"""
    a = np.array(a, dtype=np.uint8, copy=True)
    soft = int(((a[..., 3] > 0) & (a[..., 3] < 255)).sum())
    on = a[..., 3] >= 128
    a[..., 3] = np.where(on, 255, 0)
    a[~on] = 0
    return a, soft


def sheet_frames(path):
    """the 32 x 32 frames of a spritesheet (or a still PNG), left to right, or of a GIF as it plays (Pillow composes each
    frame), prepared; (frames, pixels snapped)"""
    from PIL import Image
    with Image.open(path) as im:
        if path.lower().endswith('.gif'):
            out, soft = [], 0
            for i in range(getattr(im, 'n_frames', 1)):
                im.seek(i)
                f, s = prepare(np.asarray(im.convert('RGBA')))
                if f.shape != (CELL, CELL, 4):
                    raise PackError('%s: a frame of %s' % (os.path.basename(path), f.shape[:2]))
                out.append(f)
                soft += s
            return out, soft
        a = np.asarray(im.convert('RGBA'))
    if a.shape[0] != CELL or a.shape[1] % CELL:
        raise PackError('%s: %dx%d is not a row of 32 px frames' % (os.path.basename(path), a.shape[1], a.shape[0]))
    out, soft = [], 0
    for i in range(a.shape[1] // CELL):
        f, s = prepare(a[:, i * CELL:(i + 1) * CELL])
        out.append(f)
        soft += s
    return out, soft


def collapse(frames, ms):
    """one still phase (no durations) when every frame is the same picture or there is one frame"""
    if all(np.array_equal(frames[0], f) for f in frames[1:]):
        return frames[:1], []
    return frames, ms


DUR_ONE = re.compile(r'Frame durations \(milliseconds, in order\):\s*([0-9 ]+)')
DUR_LINE = re.compile(r'^\s*([a-z0-9_]+)\s+(?:(\d+) frames:\s*([0-9 ]+)|static)\s*$')


def readme_durations(text):
    """{name: [ms] or [] (static)} of a pack README with one line an icon"""
    out = {}
    for ln in text.splitlines():
        m = DUR_LINE.match(ln)
        if m:
            out[m.group(1)] = [int(x) for x in m.group(3).split()] if m.group(2) else []
            if m.group(2) and int(m.group(2)) != len(out[m.group(1)]):
                raise PackError('README line of %s: %s frames, %d durations' % (m.group(1), m.group(2), len(out[m.group(1)])))
    return out


def animated(sheet, gif, ms, key):
    """(source file, frames, pixels snapped) of an animated icon: the spritesheet when it has one frame a duration, else the
    GIF when it has (a few packs drew the spritesheet and the GIF apart; the README timing is the GIF's)"""
    frames, soft = sheet_frames(sheet)
    if len(frames) == len(ms):
        return sheet, frames, soft
    if os.path.exists(gif):
        gf, gs = sheet_frames(gif)
        if len(gf) == len(ms):
            return gif, gf, gs
    raise PackError('%s: %d frames, %d durations' % (key, len(frames), len(ms)))


def scan_pack(cat, folder):
    """[(key, source file, frames, ms, pixels snapped)] of a pack folder (either layout)"""
    out = []
    static = os.path.join(folder, 'static')
    if os.path.isdir(static):
        readme = os.path.join(folder, 'README.txt')
        durs = readme_durations(open(readme, encoding='utf-8', errors='replace').read()) if os.path.exists(readme) else {}
        for p in sorted(glob.glob(os.path.join(static, '**', '*.png'), recursive=True)):
            rel = os.path.relpath(p, static)
            key = os.path.basename(rel)[:-4]
            sheet = os.path.join(folder, 'spritesheet', rel)
            if os.path.exists(sheet):
                if key not in durs or not durs[key]:
                    raise PackError('%s: an animated icon without its durations in the README' % key)
                ms = durs[key]
                src, frames, soft = animated(sheet, os.path.join(folder, 'gif', rel[:-4] + '.gif'), ms, key)
            else:
                if durs.get(key):
                    raise PackError('%s: the README gives durations, no spritesheet' % key)
                frames, soft = sheet_frames(p)
                ms = []
                src = p
            if len(frames) != max(1, len(ms)):
                raise PackError('%s: %d frames, %d durations' % (key, len(frames), len(ms)))
            out.append((key, src, frames, ms, soft))
        return out
    for key in sorted(os.listdir(folder)):
        d = os.path.join(folder, key)
        if not os.path.isdir(d):
            continue
        sheet = os.path.join(d, key + '_spritesheet.png')
        readme = os.path.join(d, 'README.txt')
        if not os.path.exists(sheet) or not os.path.exists(readme):
            raise PackError('%s: no spritesheet or README' % key)
        m = DUR_ONE.search(open(readme, encoding='utf-8', errors='replace').read())
        if not m:
            raise PackError('%s: no frame durations in the README' % key)
        ms = [int(x) for x in m.group(1).split()]
        src, frames, soft = animated(sheet, os.path.join(d, key + '.gif'), ms, key)
        out.append((key, src, frames, ms, soft))
    return out


def parse_src(specs, need_cat):
    """[(category or None, folder)] of --src arguments CAT=DIR or DIR"""
    out = []
    for s in specs:
        cat, sep, d = s.partition('=')
        if sep and cat in CATEGORIES:
            out.append((cat, d))
        elif need_cat:
            raise PackError('--src %s: CAT=DIR expected, CAT one of %s' % (s, ', '.join(CATEGORIES)))
        else:
            out.append((None, s))
    return out


def digest(frames):
    h = hashlib.sha256()
    for f in frames:
        f = np.ascontiguousarray(f, np.uint8)
        h.update(('%dx%d;' % (f.shape[1], f.shape[0])).encode())
        h.update(f.tobytes())
    return h.hexdigest()


def collect(srcs, log=None):
    """(rows, {key: frames}, stats) of every icon of the packs: deduplicated by pixels, numbered in CATEGORIES order"""
    pairs = parse_src(srcs, True)
    cats = [c for c, _d in pairs]
    if len(set(cats)) != len(cats):
        raise PackError('a category twice in --src')
    scanned = {c: scan_pack(c, d) for c, d in pairs}
    owner = {}           # digest -> (cat, key)
    items = {}           # (cat, key) -> dict
    used_keys = set()
    stats = dict(icons=0, duplicates=0, snapped=0, collapsed=0)
    for cat in [c for c in OWNER_ORDER if c in scanned]:
        for key, src, frames, ms, soft in scanned[cat]:
            stats['icons'] += 1
            dg = digest(frames)
            if dg in owner:
                stats['duplicates'] += 1
                continue
            stats['snapped'] += soft
            fr, mm = collapse(frames, ms)
            if len(fr) < len(frames):
                stats['collapsed'] += 1
            k = key
            if k in used_keys:
                w = words_of(key)
                k = '_'.join(w[:-1] + [CAT_WORD[cat]] + w[-1:])
                if k in used_keys:
                    raise PackError('%s: key twice even with its category word' % key)
            used_keys.add(k)
            owner[dg] = (cat, k)
            items[(cat, k)] = dict(src=file_src(src), frames=fr, ms=mm)
    rows, drawn = [], {}
    cid = FIRST
    for cat in CATEGORIES:
        for (c, k) in sorted(x for x in items if x[0] == cat):
            it = items[(c, k)]
            kind = kind_of(cat, k)
            rows.append(dict(n=len(rows) + 1, category=cat, key=k, client_id=cid, server_id=cid + SERVER_OFFSET, kind=kind,
                             stock=stock_of(kind, k), name=name_of(k, cat, kind), src=it['src'], frames=len(it['frames']),
                             ms=list(it['ms'])))
            drawn[k] = it['frames']
            cid += 1
    if log:
        log('item packs: %(icons)d icons read, %(duplicates)d the same as an earlier one, %(snapped)d soft alpha pixels '
            'snapped, %(collapsed)d icons whose frames are one picture' % stats)
    return rows, drawn, stats


# -------------------------------------------------------------------------------------------------------- the table
def read_table(path=TABLE):
    with open(path, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ('n', 'client_id', 'server_id', 'stock', 'frames'):
            r[k] = int(r[k])
        r['ms'] = [int(x) for x in r['ms'].split()]
    return rows


def table_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, COLUMNS, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    for r in rows:
        w.writerow(dict(r, ms=' '.join(str(x) for x in r['ms'])))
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


def sums_text(rows, drawn):
    head = ('# item pack icons of pair %d (O866, gen_item_packs.py table --write): sha256 of the frames as imported '
            '(gen_item_packs.digest)\n' % PAIR)
    return head + ''.join('%s  %s\n' % (digest(drawn[r['key']]), r['key']) for r in rows)


def wire_rows(path=WIRE):
    if not os.path.exists(path):
        return []
    with open(path, newline='') as fh:
        return list(csv.DictReader(fh))


def wire_text(rows):
    lines = ['server,client,animation,group']
    lines += ['%d,%d,1,' % (r['server_id'], r['client_id']) for r in rows if r['frames'] > 1]
    return '\n'.join(lines) + '\n'


def table_errors(rows):
    bad = []
    if [r['n'] for r in rows] != list(range(1, len(rows) + 1)):
        bad.append('rows are not numbered 1..%d' % len(rows))
    if [r['client_id'] for r in rows] != list(range(FIRST, FIRST + len(rows))):
        bad.append('client ids are not %d.. in order' % FIRST)
    if len({r['key'] for r in rows}) != len(rows):
        bad.append('a key twice')
    names = [r['name'].lower() for r in rows]
    if len(set(names)) != len(names):
        bad.append('a name twice: %s' % sorted({n for n in names if names.count(n) > 1})[:5])
    order = [CATEGORIES.index(r['category']) if r['category'] in CATEGORIES else -1 for r in rows]
    if order != sorted(order) or -1 in order:
        bad.append('categories out of CATEGORIES order')
    for r in rows:
        k = r['key']
        if r['server_id'] != r['client_id'] + SERVER_OFFSET:
            bad.append('%s: server id is client id + %d' % (k, SERVER_OFFSET))
        if not re.fullmatch(r'[a-z0-9]+(_[a-z0-9]+)*', k):
            bad.append('%s: a key of lower case words' % k)
        if r['kind'] not in KINDS or r['kind'] != kind_of(r['category'], k):
            bad.append('%s: kind %r, the rule gives %r' % (k, r['kind'], kind_of(r['category'], k) if r['category'] in CATEGORIES else None))
        elif r['stock'] != stock_of(r['kind'], k):
            bad.append('%s: stock %d, the rule gives %d' % (k, r['stock'], stock_of(r['kind'], k)))
        if r['category'] in CATEGORIES and r['kind'] in KINDS and r['name'] != name_of(k, r['category'], r['kind']):
            bad.append('%s: name %r, the rule gives %r' % (k, r['name'], name_of(k, r['category'], r['kind'])))
        if r['name'] in NAME_CLASH:
            bad.append('%s: %r is the name of a stock item (NAME_CLASH)' % (k, r['name']))
        if not re.fullmatch(r'[0-9a-f]{12}', r['src']):
            bad.append('%s: src %r (12 hex of the sha256 of the file)' % (k, r['src']))
        if r['frames'] < 1 or (r['frames'] == 1) != (not r['ms']) or (r['frames'] > 1 and len(r['ms']) != r['frames']):
            bad.append('%s: %d frames, durations %s' % (k, r['frames'], r['ms']))
        if any(not MS_MIN <= m <= MS_MAX for m in r['ms']):
            bad.append('%s: a duration outside %d-%d ms' % (k, MS_MIN, MS_MAX))
    srcs = [r['src'] for r in rows]
    if len(set(srcs)) != len(srcs):
        bad.append('two rows on one source file')
    return bad


# -------------------------------------------------------------------------------------------------------- ids file
def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def ids_text(rows):
    lines = ['-- Generated by client/tools/sprites/gen_item_packs.py ids from client/tools/sprites/art_import/item_packs.csv. Do not edit.',
             '-- The item pack icons of client pair 100 (O866): key -> server id (client id + 4000), category, kind, animated.',
             '-- The items exist in items.otb / items.xml only from chaosClientPair 100 (install step `itempacks`); their',
             '-- numbers are placeholders until the loot and unique pass. Plain Lua, Lua 5.1 / LuaJIT and Lua 5.3.',
             'local M = {}', '', 'M.PAIR = %d' % PAIR,
             'M.first = %d' % rows[0]['server_id'], 'M.last = %d' % rows[-1]['server_id'], '', 'M.items = {']
    body = []
    for r in rows:
        parts = ['id = %d' % r['server_id'], 'category = "%s"' % r['category'], 'kind = "%s"' % r['kind']]
        if r['frames'] > 1:
            parts.append('animated = true')
        body.append('\t[%s] = {%s}' % (lua_str(r['key']), ', '.join(parts)))
    lines.append(',\n'.join(body))
    lines += ['}', '', '-- category -> {server ids in table order}', 'M.byCategory = {']
    cats = []
    for c in CATEGORIES:
        ids = [str(r['server_id']) for r in rows if r['category'] == c]
        if ids:
            cats.append('\t%s = {%s}' % (c, ', '.join(ids)))
    lines.append(',\n'.join(cats))
    lines += ['}', '', 'return M', '']
    return '\n'.join(lines)


# -------------------------------------------------------------------------------------------------------- check
def check(srcs=None, table=TABLE, sums=SUMS, wire=WIRE, ids=IDS_LUA):
    """problems of the committed files (with srcs also against the packs)"""
    rows = read_table(table)
    bad = table_errors(rows)
    have = read_sums(sums) if os.path.exists(sums) else {}
    if list(have) != [r['key'] for r in rows]:
        bad.append('%s names the keys of the table in its order' % os.path.basename(sums))
    if wire is not None:
        cur = open(wire, encoding='utf-8').read() if os.path.exists(wire) else ''
        if cur != wire_text(rows):
            bad.append('%s is not the animated rows of the table (run gen_item_packs.py ids)' % os.path.basename(wire))
    if ids is not None and rows:
        cur = open(ids, encoding='utf-8').read() if os.path.exists(ids) else ''
        if cur != ids_text(rows):
            bad.append('%s is stale (run gen_item_packs.py ids)' % os.path.basename(ids))
    if srcs:
        try:
            want, drawn, _st = collect(srcs)
        except PackError as e:
            return bad + [str(e)]
        if table_text(want) != table_text(rows):
            bad.append('the table is not the table of the packs (run gen_item_packs.py table --src ... --write)')
        for r in want:
            if have.get(r['key']) != digest(drawn[r['key']]):
                bad.append('%s: the pictures differ from the sums' % r['key'])
    return bad


def cmd_check(a):
    bad = check(a.src)
    for b in bad:
        print('FAIL', b)
    print('item packs check: %d items%s, %s' % (len(read_table()), ' (packs read)' if a.src else '',
                                                'OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def cmd_table(a):
    rows, drawn, _st = collect(a.src, log=print)
    bad = table_errors(rows)
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    if a.write:
        open(TABLE, 'w', encoding='utf-8', newline='').write(table_text(rows))
        open(SUMS, 'w', encoding='utf-8', newline='').write(sums_text(rows, drawn))
        print('wrote %s and %s (%d items)' % (os.path.relpath(TABLE, REPO), os.path.relpath(SUMS, REPO), len(rows)))
    else:
        sys.stdout.write(table_text(rows))
    return 0


def cmd_ids(a):
    rows = read_table()
    texts = ((IDS_LUA, ids_text(rows)), (WIRE, wire_text(rows)))
    if a.check:
        stale = [p for p, t in texts if (open(p, encoding='utf-8').read() if os.path.exists(p) else '') != t]
        for p in stale:
            print('FAIL %s is stale (run gen_item_packs.py ids)' % os.path.relpath(p, REPO))
        print('item packs ids: %s' % ('current' if not stale else 'stale'))
        return 1 if stale else 0
    for p, t in texts:
        open(p, 'w', encoding='utf-8', newline='').write(t)
        print('wrote', os.path.relpath(p, REPO))
    return 0


# -------------------------------------------------------------------------------------------------------- the pair
def file_md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def stock_flags(od, cid):
    """the dat flag bytes of a stock item, market data dropped (import_art_things copy:)"""
    import import_art_things as iat
    return iat.item_flags(dict(flags='copy:%d' % cid), od)


def find_sources(src_dirs):
    """{src: path} of every PNG and GIF under the folders"""
    out = {}
    for d in src_dirs:
        for root, _dirs, files in os.walk(d):
            for f in sorted(files):
                if f.lower().endswith(('.png', '.gif')):
                    p = os.path.join(root, f)
                    out.setdefault(file_src(p), p)
    return out


def frames_of(row, sources):
    p = sources.get(row['src'])
    if p is None:
        raise PackError('%s: no file with src %s in the pack folders' % (row['key'], row['src']))
    frames, _soft = sheet_frames(p)
    frames, ms = collapse(frames, list(row['ms']) or [0] * len(frames))
    return frames


def build(dat, spr, out_dir, src_dirs, table=TABLE, sums=SUMS, source_md5=SOURCE_DAT_MD5, expect=EXPECT_ITEMS, log=print):
    """pair 99 + every row appended as a new item; every other byte stays. Returns (dat path, spr path)."""
    import import_art_things as iat
    import import_donor_things as idt
    from datspr import Dat, Spr
    if os.path.abspath(os.path.dirname(os.path.abspath(dat))) == os.path.abspath(out_dir):
        raise SystemExit('out-dir must differ from the input dir')
    md5 = file_md5(dat)
    if md5 != source_md5:
        raise SystemExit('refused: the input dat has md5 %s, this step takes pair %d only (%s)' % (md5, SOURCE_PAIR, source_md5))
    rows = read_table(table)
    bad = table_errors(rows) if table == TABLE else []
    if bad:
        raise SystemExit('refused: the table breaks its rules:\n' + '\n'.join(bad))
    want = read_sums(sums)
    sources = find_sources([d for _c, d in parse_src(src_dirs, False)])
    drawn = {}
    for r in rows:
        fr = frames_of(r, sources)
        if len(fr) != r['frames'] or digest(fr) != want.get(r['key']):
            raise SystemExit('refused: %s: the pack picture differs from the table / sums' % r['key'])
        drawn[r['key']] = fr
    od, ospr = Dat(dat), Spr(spr)
    d = od.data
    ours = idt.parse_dat(d, idt.OUR_KINDS)
    if ours['item'][-1].id != expect:
        raise SystemExit('refused: the input has %d items, want %d' % (ours['item'][-1].id, expect))
    if rows[0]['client_id'] != expect + 1:
        raise SystemExit('refused: the table starts at %d, the pair ends at %d' % (rows[0]['client_id'], expect))
    newrecs, have, blob, empty = [], {}, bytearray(), 0
    flags_of = {}
    for r in rows:
        if r['stock'] not in flags_of:
            flags_of[r['stock']] = stock_flags(od, r['stock'])
        sids = []
        for cell in drawn[r['key']]:
            rec = iat.encode_sprite(cell)
            if rec is None:
                sids.append(0)
                empty += 1
                continue
            if rec not in have:
                newrecs.append(rec)
                have[rec] = ospr.count + len(newrecs)
            sids.append(have[rec])
        n = len(sids)
        anim = (ANIM_HEAD, tuple(x for m in r['ms'] for x in (m, m))) if n > 1 else None
        g = dict(gtype=0, w=1, h=1, exact=32, layers=1, px=1, py=1, pz=1, phases=n, anim=anim, sprites=tuple(sids))
        blob += flags_of[r['stock']] + idt.entry_bytes('item', [], [g])
    end = ours['item'][-1].raw[1]
    out = bytearray(d[:end]) + blob + d[end:]
    import struct
    struct.pack_into('<H', out, 4, rows[-1]['client_id'])
    os.makedirs(out_dir, exist_ok=True)
    dat_path, spr_path = os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr')
    with open(dat_path, 'wb') as f:
        f.write(out)
    idt.write_spr(spr_path, ospr.signature, ospr.m, ospr.count, newrecs)
    nt = idt.parse_dat(bytes(out), idt.OUR_KINDS)
    same = 0
    for cat in idt.CATS:
        old_list, new_list = ours[cat], nt[cat]
        assert len(new_list) == len(old_list) + (len(rows) if cat == 'item' else 0), cat
        for to, tn in zip(old_list, new_list):
            assert bytes(out[tn.raw[0]:tn.raw[1]]) == d[to.raw[0]:to.raw[1]], (cat, to.id, 'entry changed')
            same += 1
    log('wrote %s (%s bytes, md5 %s), %s (%s bytes; %d sprite records appended, %d to %d); %d items %d..%d appended '
        '(%d empty frames), %d old entries byte-identical' % (
            dat_path, f'{len(out):,}', hashlib.md5(out).hexdigest(), spr_path, f'{os.path.getsize(spr_path):,}',
            len(newrecs), ospr.count, ospr.count + len(newrecs), len(rows), rows[0]['client_id'], rows[-1]['client_id'],
            empty, same))
    import check_pair as cp
    rep = cp.check(dat_path, spr_path, old=(dat, spr), new_only=True, auras=set(), monsters={})
    if not rep.ok:
        raise SystemExit('the append-only guard of check_pair fails:\n' + rep.text())
    log('check_pair append-only guard: OK')
    probs, _pend = live(dat_path, spr_path, table, sums, pending_ok=False)
    if probs:
        raise SystemExit('live on the output:\n' + '\n'.join(probs[:20]))
    log('live on the output: OK')
    return dat_path, spr_path


def thing_canvas(t, spr, phase=0):
    from datspr import sprite_index
    sid = t.sprites[sprite_index(t, 0, 0, 0, 0, phase, 0, 0)]
    a = spr.sprite(sid) if sid else None
    out = np.zeros((CELL, CELL, 4), np.uint8) if a is None else np.array(a, np.uint8)
    out[out[..., 3] == 0] = 0
    return out


def live(dat, spr, table=TABLE, sums=SUMS, pending_ok=None):
    """(problems, pending): every row's item at its id, 1 x 1, its phases, animator and durations, the dat flags of its
    stock item, the frames of the sums; a pair that ends before the first row is pending while pending_ok (default:
    client_pair.PAIR_ASSETS < PAIR)"""
    import import_donor_things as idt
    from datspr import Dat, Spr
    if pending_ok is None:
        import client_pair
        pending_ok = client_pair.PAIR_ASSETS < PAIR
    d, s = Dat(dat), Spr(spr)
    ours = idt.parse_dat(d.data, idt.OUR_KINDS)
    raw = {t.id: t for t in ours['item']}
    rows = read_table(table)
    want = read_sums(sums)
    last = ours['item'][-1].id
    if last < rows[0]['client_id']:
        if pending_ok:
            return [], [r['client_id'] for r in rows]
        return ['the pair ends at item %d: the item packs (%d..) are not in it' % (last, rows[0]['client_id'])], []
    bad = []
    flags_of = {}
    import fix_fx_p122                  # O1034: an item in its fixed form of pair 122 is held by fix_fx_p122.py live
    fixed = fix_fx_p122.fixed_items(dat, spr)
    for r in rows:
        cid = r['client_id']
        if cid > last:
            bad.append('%s: item %d is not in the pair' % (r['key'], cid))
            continue
        if cid in fixed:
            continue
        t = d.items[cid - 100]
        n = r['frames']
        if (len(t.groups), t.w, t.h, t.layers, t.px, t.py, t.pz, t.phases) != (1, 1, 1, 1, 1, 1, 1, n):
            bad.append('%s: item %d is %dx%d of %d phases, want 1x1 of %d' % (r['key'], cid, t.w, t.h, t.phases, n))
            continue
        if n > 1:
            durs = tuple(x for m in r['ms'] for x in (m, m))
            if t.anim is None or tuple(t.anim[:3]) != ANIM_HEAD or tuple(t.anim[3]) != durs:
                bad.append('%s: item %d animator %s, want %s and the table durations' % (r['key'], cid, t.anim and t.anim[:3], ANIM_HEAD))
        if r['stock'] not in flags_of:
            flags_of[r['stock']] = stock_flags(d, r['stock'])
        if idt.flag_bytes(raw[cid].flags) != flags_of[r['stock']]:
            bad.append('%s: item %d has other dat flags than stock item %d' % (r['key'], cid, r['stock']))
        if digest([thing_canvas(t, s, ph) for ph in range(n)]) != want.get(r['key']):
            bad.append('%s: item %d frames differ from the sums' % (r['key'], cid))
    return bad, []


def cmd_live(a):
    bad, pend = live(a.dat, a.spr)
    for b in bad:
        print('FAIL', b)
    n = len(read_table())
    if pend and not bad:
        print('live: the pair has none of the %d items: pending (client_pair.PAIR_ASSETS < %d)' % (n, PAIR))
    print('item packs live: %d items, %d problems' % (n, len(bad)))
    return 1 if bad else 0


# -------------------------------------------------------------------------------------------------------- preview
FLOOR = 4526                                         # a grass ground of the base pair (preview only)


def preview(out, dat, spr, table=TABLE, floor=FLOOR, tick=40, seconds_1x=8, seconds_page=3):
    """an MP4 of every item as the pair draws it, the pair's timing, on a floor of the pair: all at 1x, then pages at 3x
    with the names (never committed)"""
    from PIL import Image, ImageDraw
    from datspr import Dat, Spr
    d, s = Dat(dat), Spr(spr)
    rows = read_table(table)
    looks = []
    for r in rows:
        t = d.items[r['client_id'] - 100]
        fr = [thing_canvas(t, s, ph) for ph in range(t.phases)]
        looks.append((r, fr, list(r['ms']) if len(r['ms']) == t.phases else [1000]))
    ft = d.items[floor - 100]
    ground = Image.fromarray(thing_canvas(ft, s), 'RGBA')
    W, H = 1280, 720

    def phase(fr_ms, now):
        ms = fr_ms
        at, ph = now % sum(ms), 0
        while at >= ms[ph]:
            at -= ms[ph]
            ph += 1
        return ph

    def tiled(w, h, scale):
        g = ground.resize((CELL * scale, CELL * scale), Image.NEAREST) if scale > 1 else ground
        img = Image.new('RGB', (w, h), (18, 16, 20))
        for y in range(0, h, CELL * scale):
            for x in range(0, w, CELL * scale):
                img.paste(g, (x, y), g)
        return img

    with tempfile.TemporaryDirectory() as tmp:
        k = 0
        cols = 36
        base1 = tiled(cols * CELL, ((len(looks) + cols - 1) // cols) * CELL, 1)
        for i in range(seconds_1x * 1000 // tick):
            now = i * tick
            img = Image.new('RGB', (W, H), (18, 16, 20))
            sheet = base1.copy()
            for j, (r, fr, ms) in enumerate(looks):
                pic = Image.fromarray(fr[phase(ms, now)], 'RGBA')
                sheet.paste(pic, ((j % cols) * CELL, (j // cols) * CELL), pic)
            img.paste(sheet, ((W - sheet.width) // 2, 40))
            ImageDraw.Draw(img).text((20, 12), 'pair 100 item packs: %d items at 1x' % len(looks), fill=(230, 220, 200))
            img.save(os.path.join(tmp, 'f%05d.png' % k))
            k += 1
        sc, pc, pr = 3, 12, 6
        cw, ch = CELL * sc + 8, CELL * sc + 18
        per = pc * pr
        for p0 in range(0, len(looks), per):
            page = looks[p0:p0 + per]
            base = tiled(pc * cw, pr * ch, sc)
            for i in range(seconds_page * 1000 // tick):
                now = i * tick
                img = Image.new('RGB', (W, H), (18, 16, 20))
                sheet = base.copy()
                dr = ImageDraw.Draw(sheet)
                for j, (r, fr, ms) in enumerate(page):
                    x0, y0 = (j % pc) * cw + 4, (j // pc) * ch + 2
                    pic = Image.fromarray(fr[phase(ms, now)], 'RGBA').resize((CELL * sc, CELL * sc), Image.NEAREST)
                    sheet.paste(pic, (x0, y0), pic)
                    dr.text((x0, y0 + CELL * sc + 2), r['name'][:15], fill=(255, 250, 230))
                img.paste(sheet, ((W - sheet.width) // 2, 40))
                ImageDraw.Draw(img).text((20, 12), 'pair 100 item packs at 3x: %d-%d of %d' % (
                    p0 + 1, p0 + len(page), len(looks)), fill=(230, 220, 200))
                img.save(os.path.join(tmp, 'f%05d.png' % k))
                k += 1
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(1000 // tick), '-i',
                        os.path.join(tmp, 'f%05d.png'), '-vf', 'format=yuv420p', '-crf', '24', '-an', out], check=True)
    print('wrote', out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('table')
    t.add_argument('--src', nargs='+', required=True)
    t.add_argument('--write', action='store_true')
    c = sub.add_parser('check')
    c.add_argument('--src', nargs='+')
    i = sub.add_parser('ids')
    i.add_argument('--check', action='store_true')
    b = sub.add_parser('build')
    b.add_argument('dat')
    b.add_argument('spr')
    b.add_argument('out_dir')
    b.add_argument('--src', nargs='+', required=True)
    lv = sub.add_parser('live')
    lv.add_argument('dat')
    lv.add_argument('spr')
    pv = sub.add_parser('preview')
    pv.add_argument('out')
    pv.add_argument('--dat', required=True)
    pv.add_argument('--spr', required=True)
    a = p.parse_args(argv)
    try:
        if a.cmd == 'table':
            return cmd_table(a)
        if a.cmd == 'check':
            return cmd_check(a)
        if a.cmd == 'ids':
            return cmd_ids(a)
        if a.cmd == 'build':
            build(a.dat, a.spr, a.out_dir, a.src)
            return 0
        if a.cmd == 'live':
            return cmd_live(a)
        preview(a.out, a.dat, a.spr)
        return 0
    except PackError as e:
        print('refused:', e)
        return 1


if __name__ == '__main__':
    sys.exit(main())
