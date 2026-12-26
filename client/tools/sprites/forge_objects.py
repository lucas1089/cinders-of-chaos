#!/usr/bin/env python3
"""Objects put together in the Forge (O1075, O1078): pictures of ours that become new items, outfits, effects and projectiles of the pair.

    python3 -I forge_objects.py check                             # objects.json, the sheets, the server table
    python3 -I forge_objects.py table [--write]                   # forge_objects.csv and the effect files (FX_FILES) from objects.json
    python3 -I forge_objects.py build DAT SPR OUT_DIR [--trial]   # the pair with the open lot appended
    python3 -I forge_objects.py live DAT SPR                      # every lot of a pair on windows-assets is in it, pixel for pixel

art_import/forge_objects/objects.json holds lots, one per pair: {"pair", "first_item", "first_outfit", "objects"}. The first ids are the
ones after the last thing of the pair before it. An object's id is the first id plus its place among the items (or outfits) of its lot, so
a lot that is in a published pair (pair <= client_pair.PAIR_ASSETS) never changes; the Forge opens a new lot then. Lot 1 is pair 123, on
top of pair 122 (items end at 48489, the elemental chests; outfits at 3795, O1062). An object:

    key, cat (item | outfit), name, name_pt, kind (KINDS, items), w, h, frames ([n] or [idle, walk]), ms (one number per frame group),
    patterns ([px, py], items), layers (1, or 2 with the colour mask, outfits), light ([level, colour] or null), speed (grounds),
    minimap (0-215 or null), offset ([x, y], the dat displacement, may be below 0), weight (pickups, hundredths of an ounce),
    from (where the picture came from), owner (who said it is ours, the date), sha256 (of KEY.png)

Effects and projectiles (O1078; lot keys first_effect, first_missile): key, cat (effect | missile), name, name_pt, w, h, frames ([n]), ms ([m]),
dx, dy (the send offset: the bottom right tile of the art is the target tile + (dx, dy)), element, headings (effects: 1, 4 or 8, that many
ids in a row, HEADINGS order), from, owner, sha256. An effect's sheet has one row a heading and one column a frame. A projectile's sheet is
the client's 3 x 3 directions (DIRS9), each a block of its frames from left to right. import_fx_art.py appends them after the items and
outfits. The server sends them by key through data/lib/chaos_forge_fx.lua, from the generated data/lib/chaos_forge_fx_ids.lua, each row only
from its own pair on.

A recipe (O1116, forge_recipes.py; key `recipe`): an item made from an item the pair already has. No KEY.png; sha256 is of its pixels, drawn
from the pair at the build and refused when the source is another picture.

The sheet KEY.png is the layout of import_art_things.py: an item has one row a pattern and one column a frame; an outfit one row a frame
(idle first) and one column a direction (N E S W), the mask columns after them. `build` writes the things file and lets
import_art_things.py append it: old things and sprites stay byte for byte, every slot is read back. The pair must end right before the
lot; `--trial` takes an older pair and pads blank things up to the first id, so the ids are the final ones (to look at, never to ship).

The server side reads server/data/items/forge_objects.csv alone (server/tools/install_forge_objects.py). An outfit has no server row: a
monster or a costume names its id once the pair is live. `check` and `table` need no numpy unless there is a sheet to measure.
"""
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ROOT = os.path.join(HERE, 'art_import', 'forge_objects')
TABLE = os.path.join(REPO, 'server', 'data', 'items', 'forge_objects.csv')
SERVER_OFFSET = 4000
HEADER = ['server_id', 'client_id', 'pair', 'key', 'name', 'name_pt', 'kind', 'otb_group', 'otb_flags', 'top_order', 'speed', 'light_level',
          'light_color', 'weight']
SOLID, MISSILE, PATH, PICKUP, MOVE, STACK, ONTOP, HANG, ANIM = 1, 2, 4, 32, 64, 128, 1 << 13, 1 << 16, 1 << 24
# kind -> (words, items.otb group, flags, top order, dat flags)
KINDS = {
    'decor': ('Enfeite no chão', 0, 0, 0, 'notmoveable'),
    'solid': ('Enfeite que bloqueia', 0, SOLID | PATH, 0, 'notwalkable notmoveable blockpath'),
    'tall': ('Parede, árvore ou pilar', 0, SOLID | MISSILE | PATH | ONTOP, 2, 'bottom notwalkable notmoveable blockmissile blockpath'),
    'top': ('Por cima de quem passa', 0, ONTOP, 3, 'top notmoveable'),
    'wall': ('Pendurado na parede', 0, HANG, 0, 'notmoveable hangable'),
    'border': ('Borda de chão', 0, ONTOP, 1, 'clip notmoveable'),
    'ground': ('Chão', 1, 0, 0, 'fullground notmoveable'),
    'void': ('Chão que não se pisa', 1, SOLID | PATH, 0, 'fullground notwalkable notmoveable blockpath'),
    'pickup': ('Item que se pega', 0, PICKUP | MOVE, 0, 'pickupable'),
    'stack': ('Item que empilha', 0, PICKUP | MOVE | STACK, 0, 'stackable pickupable'),
}
FX = ('effect', 'missile')
HEADINGS = {1: [''], 4: ['n', 'e', 's', 'w'], 8: ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw']}
DIRS9 = {(0, 0): 'nw', (1, 0): 'n', (2, 0): 'ne', (0, 1): 'w', (1, 1): 's', (2, 1): 'e', (0, 2): 'sw', (1, 2): 's', (2, 2): 'se'}
# element -> the one-byte projectile a client without 16-bit ids sees instead (as gen_spellcraft3_fx.FALLBACK_BY_TAG)
FALLBACK = {'fire': 4, 'energy': 5, 'death': 11, 'ice': 29, 'earth': 30, 'holy': 31, 'arcane': 36, 'physical': 10, 'any': 36}
FX_LUA = 'server/data/lib/chaos_forge_fx_ids.lua'
FX_TAGS = 'server/data/spells/spell_fx_elements.csv'
FX_WIDE = 'server/data/lib/chaos_wide_missiles.lua'
FX_HD = 'client/tools/sprites/art_import/hd_fx_map.csv'
FX_PREFIX, HD_REASON = 'fo_', 'O1078: an effect or projectile made in the Forge keeps its pixel art'
KEY = re.compile(r'[a-z][a-z0-9_]{2,40}')


def read(root=ROOT):
    path = os.path.join(root, 'objects.json')
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def text_of(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + '\n'


def with_ids(lot):
    """[(object, its first id)] of a lot, in order"""
    nxt = {'item': lot['first_item'], 'outfit': lot['first_outfit'], 'effect': lot.get('first_effect', 1), 'missile': lot.get('first_missile', 1)}
    out = []
    for o in lot['objects']:
        out.append((o, nxt[o['cat']]))
        nxt[o['cat']] += o['headings'] if o['cat'] == 'effect' else 1
    return out


def ends(lot):
    """(last item, last outfit, last effect, last missile) of the pair the lot makes"""
    out = [lot['first_item'] - 1, lot['first_outfit'] - 1, lot.get('first_effect', 1) - 1, lot.get('first_missile', 1) - 1]
    for o in lot['objects']:
        out[('item', 'outfit', 'effect', 'missile').index(o['cat'])] += o['headings'] if o['cat'] == 'effect' else 1
    return tuple(out)


def sheet_size(o):
    """(width, height) in px of the object's sheet"""
    W, H = o['w'] * 32, o['h'] * 32
    if o['cat'] == 'item':
        return W * o['frames'][0], H * o['patterns'][0] * o['patterns'][1]
    if o['cat'] == 'effect':
        return W * o['frames'][0], H * o['headings']
    if o['cat'] == 'missile':
        return W * 3 * o['frames'][0], H * 3
    return W * 4 * o['layers'], H * sum(o['frames'])


def object_errors(o):
    """what is wrong with one object's words and numbers"""
    out = []
    def whole(v, lo, hi):
        return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    if not isinstance(o.get('key'), str) or not KEY.fullmatch(o['key']):
        out.append('a chave usa letras minúsculas, números e _')
    item, fx = o.get('cat') == 'item', o.get('cat') in FX
    if o.get('cat') not in ('item', 'outfit') + FX:
        out.append('o objeto é um item, uma roupa, um efeito ou um projétil')
    if 'recipe' in o:  # the sheet is drawn from the pair at the build (forge_recipes.py), no picture in git
        import forge_recipes as R
        out += R.errors(o['recipe']) if item else ['só um item nasce de uma receita']
    for k in ('name', 'name_pt', 'from', 'owner'):
        if not isinstance(o.get(k), str) or not o[k].strip() or re.search(r'["<>&\r\n]', o[k]):
            out.append('falta %s, ou tem um sinal que não pode' % k)
    fr, ms = o.get('frames'), o.get('ms')
    big = {'missile': 3, 'effect': 8}.get(o.get('cat'), 7)  # the size byte of an item or outfit is 32 x the side: 8 tiles do not fit in it
    if not (whole(o.get('w'), 1, big) and whole(o.get('h'), 1, big)):
        out.append('o tamanho vai de 1 a %d tiles' % big)
    if not isinstance(fr, list) or len(fr) not in ((1,) if item or fx else (1, 2)) or not all(whole(f, 1, 64) for f in fr):
        out.append('cada animação tem de 1 a 64 quadros')
    elif not isinstance(ms, list) or len(ms) != len(fr) or not all(whole(m, 20, 5000) for m in ms):
        out.append('o tempo de um quadro vai de 20 a 5000 ms')
    if item:
        p = o.get('patterns')
        if o.get('kind') not in KINDS:
            out.append('tipo de item desconhecido')
        if not isinstance(p, list) or len(p) != 2 or not all(whole(v, 1, 8) for v in p):
            out.append('os padrões vão de 1 a 8')
        if o.get('kind') in ('ground', 'void') and not whole(o.get('speed'), 1, 1000):
            out.append('o chão tem uma velocidade de 1 a 1000')
        if o.get('kind') in ('pickup', 'stack') and not whole(o.get('weight'), 1, 1000000):
            out.append('um item que se pega tem peso')
        li, mm = o.get('light'), o.get('minimap')
        if li is not None and not (isinstance(li, list) and len(li) == 2 and whole(li[0], 1, 15) and whole(li[1], 0, 215)):
            out.append('a luz tem força de 1 a 15 e cor de 0 a 215')
        if mm is not None and not whole(mm, 0, 215):
            out.append('a cor do minimapa vai de 0 a 215')
    elif fx:
        if o.get('element') not in FALLBACK:
            out.append('elemento desconhecido')
        if not (whole(o.get('dx'), 0, big - 1) and whole(o.get('dy'), 0, big - 1)) or (whole(o.get('w'), 1, big) and whole(o.get('h'), 1, big) and (o['dx'] >= o['w'] or o['dy'] >= o['h'])):
            out.append('o centro fica dentro do tamanho')
        if o.get('cat') == 'effect' and o.get('headings') not in HEADINGS:
            out.append('um efeito tem 1, 4 ou 8 direções')
        return out
    elif o.get('layers') not in (1, 2):
        out.append('uma roupa tem 1 ou 2 camadas')
    off = o.get('offset')
    if not isinstance(off, list) or len(off) != 2 or not all(whole(v, -255, 255) for v in off):
        out.append('o deslocamento vai de -255 a 255')
    return out


def pair_assets():
    sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
    import client_pair
    return client_pair.PAIR_ASSETS


def rows(data):
    """the items of every lot as rows of the server table"""
    out = []
    for lot in data['lots']:
        for o, cid in with_ids(lot):
            if o['cat'] == 'item':
                _w, group, flags, top, _d = KINDS[o['kind']]
                li = o.get('light') or [0, 0]
                out.append([cid + SERVER_OFFSET, cid, lot['pair'], o['key'], o['name'], o['name_pt'], o['kind'], group,
                            flags | (ANIM if o['frames'][0] > 1 else 0), top, o.get('speed') or 0, li[0], li[1], o.get('weight') or 0])
    return out


def table_text(data):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(HEADER)
    w.writerows(rows(data))
    return buf.getvalue()


def play_ms(o):
    return o['frames'][0] * o['ms'][0]


def fx_rows(data):
    """[(pair, object, first id)] of the effects, then of the projectiles, of every lot"""
    got = [(lot['pair'], o, i) for lot in data['lots'] for o, i in with_ids(lot) if o['cat'] in FX]
    return [r for r in got if r[1]['cat'] == 'effect'], [r for r in got if r[1]['cat'] == 'missile']


def fx_files(data, repo):
    """{path in the repository: text} of the files the server and the client tools read the effects and projectiles from"""
    eff, mis = fx_rows(data)
    L = ['-- GENERATED by client/tools/sprites/forge_objects.py from art_import/forge_objects/objects.json (O1078). Do not edit by hand.',
         '-- The effects and projectiles made in the Forge: id the first id, dirs that many ids in a row (4: n e s w, 8: n ne e se s sw w nw),',
         '-- dx / dy the send offset, ms the whole play, el the element, pair the client pair that draws it.',
         '-- Read only through data/lib/chaos_forge_fx.lua, which answers nothing for a row above config.lua chaosClientPair.', 'ChaosForgeFxIds = {', '\teffects = {']
    L += ['\t\t%s = {id = %d, dirs = %d, dx = %d, dy = %d, ms = %d, el = "%s", pair = %d},' % (o['key'], i, o['headings'], o['dx'], o['dy'], play_ms(o), o['element'], p) for p, o, i in eff]
    L += ['\t},', '\tmissiles = {']
    L += ['\t\t%s = {id = %d, dx = %d, dy = %d, el = "%s", pair = %d},' % (o['key'], i, o['dx'], o['dy'], o['element'], p) for p, o, i in mis]
    out = {FX_LUA: '\n'.join(L + ['\t},', '}']) + '\n'}

    def have(rel):
        path = os.path.join(repo, *rel.split('/'))
        return read_bytes(path).decode('utf-8') if os.path.isfile(path) else None

    def names(o, i):
        return [(i + k, FX_PREFIX + o['key'] + ('_' + d if d else '')) for k, d in enumerate(HEADINGS[o['headings']])]

    tags = have(FX_TAGS)
    if tags is not None:
        lines = [q for q in tags.splitlines() if not q.split(',')[1:2] or not q.split(',')[1].startswith(FX_PREFIX)]
        mine = ['%d,%s,%s' % (i, n, o['element']) for _p, o, first in eff for i, n in names(o, first)]
        out[FX_TAGS] = '\n'.join(lines[:1] + sorted(lines[1:] + mine, key=lambda q: int(q.split(',')[0]))) + '\n'
    hd = have(FX_HD)
    if hd is not None:
        lines = [q for q in hd.splitlines() if q.split(',')[8:9] != [HD_REASON]]
        mine = []
        for _p, o, first in eff + mis:
            for i in [n[0] for n in names(o, first)] if o['cat'] == 'effect' else [first]:
                mine.append('%s,%d,keep,%d,%d,0,0,normal,%s,%s/%s %dx%dpx %df' % (o['cat'], i, max(o['w'], o['h']), play_ms(o) if o['cat'] == 'effect' else 0, HD_REASON,
                                                                                o['element'], o['cat'], o['w'] * 32, o['h'] * 32, o['frames'][0]))
        out[FX_HD] = '\n'.join(lines[:1] + sorted(lines[1:] + mine, key=lambda q: (FX.index(q.split(',')[0]), int(q.split(',')[1])))) + '\n'
    wide = have(FX_WIDE)
    if wide is not None:
        begin, end = '\t-- BEGIN forge_objects.py (O1078)', '\t-- END forge_objects.py\n'
        block = begin + ': projectiles made in the Forge, one-byte fallback by element\n' + ''.join('\t[%d] = %d,\n' % (i, FALLBACK[o['element']]) for _p, o, i in mis if i > 255) + end
        if begin in wide:
            wide = wide[:wide.index(begin)] + block + wide[wide.index(end) + len(end):]
        else:
            at = wide.index('\t-- END gen_spellcraft4_fx.py\n') + len('\t-- END gen_spellcraft4_fx.py\n')
            wide = wide[:at] + block + wide[at:]
        out[FX_WIDE] = wide
    return out


def taken_ids(folder):
    """server ids of the other item tables: {id: file}"""
    out = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if name.endswith('.csv') and name != 'forge_objects.csv':
            with open(os.path.join(folder, name), encoding='utf-8', errors='replace', newline='') as f:
                for r in csv.DictReader(f):
                    v = (r.get('server_id') or '').strip()
                    if v.isdigit():
                        out.setdefault(int(v), name)
    return out


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def png_size(path):
    with open(path, 'rb') as f:
        head = f.read(24)
    return (int.from_bytes(head[16:20], 'big'), int.from_bytes(head[20:24], 'big')) if head[:8] == b'\x89PNG\r\n\x1a\n' else None


def problems(root=ROOT, table=TABLE, repo=None):
    """what is wrong; repo: also the effect files of that repository"""
    data = read(root)
    out, keys, names, want = [], set(), set(), {'objects.json', 'README.md'}
    before = None
    for lot in data['lots']:
        if any(o.get('cat') in FX for o in lot['objects']) and not (lot.get('first_effect') and lot.get('first_missile')):
            return out + ['lot of pair %d: first_effect and first_missile are missing' % lot['pair']]
        if before and (lot['pair'] <= before[0] or any(lot.get(k, 1) <= e for k, e in zip(('first_item', 'first_outfit', 'first_effect', 'first_missile'), before[1:]) if e)):
            out.append('lot of pair %d: its pair and first ids come after the lot before it' % lot['pair'])
        before = None
        for o in lot['objects']:
            bad = object_errors(o)
            out += ['%s: %s' % (o.get('key'), b) for b in bad]
            if o.get('key') in keys or (o.get('cat'), str(o.get('name')).lower()) in names:
                out.append('%s: the key or the name is there twice' % o.get('key'))
            keys.add(o.get('key'))
            names.add((o.get('cat'), str(o.get('name')).lower()))
            if bad:
                want.add('%s.png' % o.get('key'))
                continue
            if 'recipe' in o:
                if o['recipe']['item'] >= lot['first_item']:
                    out.append('%s: a recipe starts from an item of an earlier pair' % o['key'])
                if not re.fullmatch('[0-9a-f]{64}', str(o.get('sha256'))):
                    out.append('%s: the digest of its picture is missing' % o['key'])
                continue
            png = '%s.png' % o.get('key')
            want.add(png)
            path = os.path.join(root, png)
            if not os.path.isfile(path):
                out.append('%s: %s is missing' % (o['key'], png))
            elif hashlib.sha256(read_bytes(path)).hexdigest() != o.get('sha256'):
                out.append('%s: %s is not the sheet objects.json names' % (o['key'], png))
            elif png_size(path) != sheet_size(o):
                out.append('%s: the sheet is %s px, the numbers say %s' % (o['key'], png_size(path), sheet_size(o)))
        if out:
            return out
        before = (lot['pair'],) + ends(lot)
    if out:
        return out
    out += ['%s belongs to no object' % f for f in sorted(os.listdir(root)) if f not in want]
    other = taken_ids(os.path.dirname(table))
    out += ['%s: server id %d is in %s' % (r[3], r[0], other[r[0]]) for r in rows(data) if r[0] in other]
    if not os.path.isfile(table) or read_bytes(table).decode('utf-8') != table_text(data):
        out.append('server/data/items/forge_objects.csv is not up to date (forge_objects.py table --write)')
    for rel, text in fx_files(data, repo).items() if repo else ():
        path = os.path.join(repo, *rel.split('/'))
        if not os.path.isfile(path) or read_bytes(path).decode('utf-8') != text:
            out.append('%s is not up to date (forge_objects.py table --write)' % rel)
    return out


# ---------------------------------------------------------------- the pair
def dat_flags(o):
    if o['cat'] == 'outfit':
        toks = []
    else:
        toks = KINDS[o['kind']][4].split()
        if o['kind'] in ('ground', 'void'):
            toks.append('ground:%d' % o['speed'])
        if o.get('light'):
            toks.append('light:%d:%d' % tuple(o['light']))
        if o.get('minimap') is not None:
            toks.append('minimap:%d' % o['minimap'])
        if o['frames'][0] > 1:
            toks.append('animateAlways')
    if any(o['offset']):
        toks.append('displacement:%d:%d' % tuple(v & 0xFFFF for v in o['offset']))
    return ' '.join(toks)


def things_text(lot):
    """the lot as a things file of import_art_things.py"""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['key', 'cat', 'kind', 'mode', 'atlas', 'x', 'y', 'w', 'h', 'patterns', 'phases', 'flags', 'name', 'extra'])
    for o in lot['objects']:
        if o['cat'] in FX:
            continue
        if o['cat'] == 'item':
            px, py = o['patterns']
            extra = 'px=%d|py=%d|ms=%d' % (px, py, o['ms'][0])
            w.writerow([o['key'], 'item', 'decor', 'new', o['key'], 0, 0, o['w'], o['h'], px * py, o['frames'][0], dat_flags(o), o['name'], extra])
        else:
            extra = 'layers=%d|' % o['layers'] + '|'.join('durs%d=%s' % (g, '/'.join(['%d:%d' % (m, m)] * n)) for g, (n, m) in enumerate(zip(o['frames'], o['ms'])))
            w.writerow([o['key'], 'outfit', '', 'new', o['key'], 0, 0, o['w'], o['h'], 4, '+'.join(map(str, o['frames'])), dat_flags(o), o['name'], extra])
    return buf.getvalue()


def digest_of(sheet):
    """the digest of a recipe's picture: its pixels, not a PNG"""
    return hashlib.sha256(sheet.tobytes()).hexdigest()


def draw_recipe(d, s, o):
    """the sheet of a recipe from the pair, held to the numbers and the digest of objects.json"""
    import forge_recipes as R
    sheet, _nums = R.render(d, s, o['recipe'])
    if (sheet.shape[1], sheet.shape[0]) != sheet_size(o) or digest_of(sheet) != o['sha256']:
        raise SystemExit('refused: item %d of this pair is not the picture %s was made from' % (o['recipe']['item'], o['key']))
    return sheet


def build(dat, spr, out_dir, trial=False, root=ROOT, log=print):
    """the last lot appended to the pair; returns [(key, id)]"""
    from PIL import Image
    from datspr import Dat, Spr
    import import_art_things as iat
    lot = read(root)['lots'][-1]
    if not lot['objects']:
        raise SystemExit('refused: the open lot (pair %d) holds no object' % lot['pair'])
    if os.path.exists(out_dir):
        raise SystemExit('refused: %s exists, name a new folder' % out_dir)
    counts = Dat(dat).counts
    kinds, keys = ('item', 'outfit', 'effect', 'missile'), ('first_item', 'first_outfit', 'first_effect', 'first_missile')
    need = [lot[k] - 1 if k in lot else counts[n] for n, k in enumerate(keys)]
    if list(counts[:4]) != need and not (trial and all(c <= q for c, q in zip(counts, need))):
        raise SystemExit('refused: the pair ends at %s, the lot of pair %d comes after %s%s'
                         % (', '.join('%s %d' % q for q in zip(kinds, counts)), lot['pair'], ', '.join('%s %d' % q for q in zip(kinds, need)),
                            '' if trial else ' (--trial pads an older pair, only to look at)'))
    parent = os.path.dirname(os.path.abspath(out_dir))
    os.makedirs(parent, exist_ok=True)
    work = tempfile.mkdtemp(prefix='forge_objects_', dir=parent)
    src = None
    try:
        for o in lot['objects']:
            if 'recipe' in o:
                src = src or (Dat(dat), Spr(spr))
                Image.fromarray(draw_recipe(*src, o), 'RGBA').save(os.path.join(work, o['key'] + '.png'))
            else:
                shutil.copyfile(os.path.join(root, o['key'] + '.png'), os.path.join(work, o['key'] + '.png'))
        src = None
        made = os.path.join(work, 'pair')
        old = sys.argv
        if any(o['cat'] in FX for o in lot['objects']):
            fx = os.path.join(work, 'fx')
            fx_pair(lot, dat, spr, fx, work, [need[2] - counts[2], need[3] - counts[3]])
            dat, spr = os.path.join(fx, 'Tibia.dat'), os.path.join(fx, 'Tibia.spr')
        things = any(o['cat'] not in FX for o in lot['objects'])
        if things:
            with open(os.path.join(work, 'things.csv'), 'w', encoding='utf-8', newline='') as f:
                f.write(things_text(lot))
        else:
            made = fx
        sys.argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', made, '--things', os.path.join(work, 'things.csv'),
                    '--first-item', str(lot['first_item']), '--first-outfit', str(lot['first_outfit']), '--server-offset', str(SERVER_OFFSET)]
        try:
            if things:
                iat.main()
        finally:
            sys.argv = old
            iat._atlas.clear()
        os.replace(made, out_dir)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    bad = live(os.path.join(out_dir, 'Tibia.dat'), os.path.join(out_dir, 'Tibia.spr'), root=root, assets=lot['pair'], only=lot['pair'], log=log)
    if bad:
        raise SystemExit('the new pair does not hold the lot:\n' + '\n'.join(bad))
    got = [(o['key'], i) for o, i in with_ids(lot)]
    for k, i in got:
        log('%s -> %d' % (k, i))
    return got


def fx_pair(lot, dat, spr, out, work, pads):
    """the effects and projectiles of the lot appended by import_fx_art.py; pads: blank effects and projectiles before them (a trial)"""
    import subprocess
    from PIL import Image
    cols = ['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank']
    lines = []
    for kind, n in zip(FX, pads):
        empty = os.path.join(work, 'blank_%s.png' % kind)
        Image.new('RGBA', (32, 32) if kind == 'effect' else (96, 96)).save(empty)
        lines += [['', kind, 'blank_%s_%d' % (kind, k), empty, 1, 1, 1, 100, 0, 0, '', 'soft', '', '', 1] for k in range(n)]
    for o in lot['objects']:
        if o['cat'] not in FX:
            continue
        rows_ = [('', None)] if o['cat'] == 'missile' else [(d, k) for k, d in enumerate(HEADINGS[o['headings']])]
        for d, k in rows_:
            path = os.path.join(work, o['key'] + '.png')
            if k is not None and o['headings'] > 1:
                im, H = Image.open(path).convert('RGBA'), o['h'] * 32
                path = os.path.join(work, '%s_%s.png' % (o['key'], d))
                im.crop((0, k * H, im.width, (k + 1) * H)).save(path)
            n, ms = o['frames'][0], o['ms'][0]
            lines.append(['', o['cat'], FX_PREFIX + o['key'] + ('_' + d if d else ''), path, o['w'], o['h'], n, ms, o['dx'], o['dy'], o['element'], 'soft', ';'.join([str(ms)] * n), '', ''])
    lines.sort(key=lambda q: FX.index(q[1]))
    spec = os.path.join(work, 'fx.csv')
    with open(spec, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(cols)
        w.writerows(lines)
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out, '--spec', spec, '--keep-donor-names', '--wide-missiles']
    got = subprocess.run(cmd, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit('import_fx_art.py failed:\n' + (got.stdout + got.stderr)[-3000:])
    for name in os.listdir(out):
        if name not in ('Tibia.dat', 'Tibia.spr'):
            os.remove(os.path.join(out, name))


def fx_live(d, s, o, i, sheet):
    """the problems of one effect or projectile of the pair against its sheet"""
    import numpy as np
    from import_vfx import render_back
    out, W, H, n = [], o['w'] * 32, o['h'] * 32, o['frames'][0]
    things = d.effects if o['cat'] == 'effect' else d.missiles
    for k in range(o['headings'] if o['cat'] == 'effect' else 1):
        t = things[i + k - 1] if i + k <= len(things) else None
        if t is None:
            return ['%s: %s %d is not in the pair' % (o['key'], o['cat'], i + k)]
        if (t.w, t.h, t.phases) != (o['w'], o['h'], n):
            out.append('%s: %d is %dx%d with %d frames' % (o['key'], i + k, t.w, t.h, t.phases))
            continue
        if n > 1 and set(t.anim[3]) != {o['ms'][0]}:
            out.append('%s: %d plays at %s ms, not %d' % (o['key'], i + k, sorted(set(t.anim[3])), o['ms'][0]))
        back = render_back(t, s, 1)
        for x, y in DIRS9 if o['cat'] == 'missile' else [(0, 0)]:
            for f in range(n):
                cx, cy = (x * n + f, y) if o['cat'] == 'missile' else (f, k)
                want, have = sheet[cy * H:(cy + 1) * H, cx * W:(cx + 1) * W], back[(f, x, y, 0)].copy()
                have[have[..., 3] == 0] = 0
                if not np.array_equal(np.where(want[..., 3:] == 0, 0, want), have):
                    out.append('%s: %d differs in frame %d' % (o['key'], i + k, f))
    return out


def live(dat, spr, root=ROOT, assets=None, only=None, log=print):
    """the problems of every lot whose pair is live (pair <= PAIR_ASSETS): each picture at its id, its size, frames and times"""
    import numpy as np
    from PIL import Image
    from datspr import Dat, Spr, sprite_index
    from import_outfits import parse_body
    from import_art_things import tiles_of, decoded
    assets = pair_assets() if assets is None else assets
    d = s = None
    out, seen = [], 0
    for lot in read(root)['lots']:
        if lot['pair'] > assets or (only is not None and lot['pair'] != only):
            log('live: pending, the lot of pair %d (%d objects), PAIR_ASSETS is %d' % (lot['pair'], len(lot['objects']), assets))
            continue
        if d is None:
            d, s = Dat(dat), Spr(spr)
        for o, i in with_ids(lot):
            seen += 1
            if o['cat'] in FX:
                out += fx_live(d, s, o, i, np.asarray(Image.open(os.path.join(root, o['key'] + '.png')).convert('RGBA')))
                continue
            item = o['cat'] == 'item'
            t = (d.items[i - 100] if i <= d.counts[0] else None) if item else d.outfit(i)
            if t is None:
                out.append('%s: %s %d is not in the pair' % (o['key'], o['cat'], i))
                continue
            if 'recipe' in o:
                import forge_recipes as R
                have = R.sheet_of(d, s, i)[0]
                if (have.shape[1], have.shape[0]) != sheet_size(o) or digest_of(have) != o['sha256']:
                    out.append('%s: %d is not the picture of its recipe' % (o['key'], i))
                if o['frames'][0] > 1 and set(t.anim[3]) != {o['ms'][0]}:
                    out.append('%s: %d plays at another speed than %d ms' % (o['key'], i, o['ms'][0]))
                continue
            sheet = np.asarray(Image.open(os.path.join(root, o['key'] + '.png')).convert('RGBA'))
            W, H, row = o['w'] * 32, o['h'] * 32, 0
            groups = parse_body(d, t) if not item else [t]
            if [g.phases for g in groups] != o['frames'] or (groups[0].w, groups[0].h) != (o['w'], o['h']):
                out.append('%s: %d is %dx%d with %s frames' % (o['key'], i, groups[0].w, groups[0].h, [g.phases for g in groups]))
                continue
            for g, n, ms in zip(groups, o['frames'], o['ms']):
                if n > 1 and set(g.anim[3]) != {ms}:
                    out.append('%s: %d plays at %s ms, not %d' % (o['key'], i, sorted(set(g.anim[3])), ms))
                for f in range(n):
                    for x in range(g.px):
                        for y in range(g.py if item else 1):
                            for layer in range(g.layers):
                                cx, cy = (f, y * g.px + x) if item else (layer * 4 + x, row)
                                for (ww, hh), tile in tiles_of(sheet[cy * H:(cy + 1) * H, cx * W:(cx + 1) * W], o['w'], o['h']).items():
                                    have = s.sprite(g.sprites[sprite_index(g, x, y, 0, layer, f, ww, hh)])
                                    if not np.array_equal(decoded(tile), have if have is not None else np.zeros((32, 32, 4), np.uint8)):
                                        out.append('%s: %d differs in frame %d, picture %d' % (o['key'], i, f, x))
                    row += 1
    log('live: %d objects checked, %d problems' % (seen, len(out)))
    return sorted(set(out))


def main(argv):
    a = [x for x in argv if not x.startswith('--')]
    if a[:1] == ['check'] and len(a) == 1:
        bad = problems(repo=REPO)
        print('\n'.join('PROBLEM ' + b for b in bad) or 'forge objects: %d in %d lots, ok' % (sum(len(q['objects']) for q in read()['lots']), len(read()['lots'])))
        return 1 if bad else 0
    if a[:1] == ['table'] and len(a) == 1:
        text = table_text(read())
        if '--write' in argv:
            for rel, body in [(os.path.relpath(TABLE, REPO), text)] + sorted(fx_files(read(), REPO).items()):
                with open(os.path.join(REPO, *rel.replace(os.sep, '/').split('/')), 'w', encoding='utf-8', newline='') as f:
                    f.write(body)
        else:
            print(text, end='')
        return 0
    if a[:1] == ['build'] and len(a) == 4:
        build(a[1], a[2], a[3], '--trial' in argv)
        return 0
    if a[:1] == ['live'] and len(a) == 3:
        bad = live(a[1], a[2])
        print('\n'.join('PROBLEM ' + b for b in bad))
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    sys.exit(main(sys.argv[1:]))
