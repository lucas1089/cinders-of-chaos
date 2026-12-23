#!/usr/bin/env python3
"""Objects put together in the Forge (O1075): approved pictures of ours that become new items and outfits of the client pair.

    python3 -I forge_objects.py check                             # objects.json, the sheets, the server table
    python3 -I forge_objects.py table [--write]                   # server/data/items/forge_objects.csv from objects.json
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
    'pickup': ('Item que se pega', 0, PICKUP | MOVE, 0, 'pickupable'),
    'stack': ('Item que empilha', 0, PICKUP | MOVE | STACK, 0, 'stackable pickupable'),
}
KEY = re.compile(r'[a-z][a-z0-9_]{2,40}')


def read(root=ROOT):
    path = os.path.join(root, 'objects.json')
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def text_of(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + '\n'


def with_ids(lot):
    """[(object, client id or look)] of a lot, in order"""
    nxt = {'item': lot['first_item'], 'outfit': lot['first_outfit']}
    out = []
    for o in lot['objects']:
        out.append((o, nxt[o['cat']]))
        nxt[o['cat']] += 1
    return out


def ends(lot):
    """(last item, last outfit) of the pair the lot makes"""
    n = [sum(o['cat'] == c for o in lot['objects']) for c in ('item', 'outfit')]
    return lot['first_item'] + n[0] - 1, lot['first_outfit'] + n[1] - 1


def sheet_size(o):
    """(width, height) in px of the object's sheet"""
    W, H = o['w'] * 32, o['h'] * 32
    if o['cat'] == 'item':
        return W * o['frames'][0], H * o['patterns'][0] * o['patterns'][1]
    return W * 4 * o['layers'], H * sum(o['frames'])


def object_errors(o):
    """what is wrong with one object's words and numbers"""
    out = []
    def whole(v, lo, hi):
        return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    if not isinstance(o.get('key'), str) or not KEY.fullmatch(o['key']):
        out.append('a chave usa letras minúsculas, números e _')
    item = o.get('cat') == 'item'
    if o.get('cat') not in ('item', 'outfit'):
        out.append('o objeto é um item ou uma roupa')
    for k in ('name', 'name_pt', 'from', 'owner'):
        if not isinstance(o.get(k), str) or not o[k].strip() or re.search(r'["<>&\r\n]', o[k]):
            out.append('falta %s, ou tem um sinal que não pode' % k)
    fr, ms = o.get('frames'), o.get('ms')
    if not (whole(o.get('w'), 1, 8) and whole(o.get('h'), 1, 8)):
        out.append('o tamanho vai de 1 a 8 tiles')
    if not isinstance(fr, list) or len(fr) not in ((1,) if item else (1, 2)) or not all(whole(f, 1, 64) for f in fr):
        out.append('cada animação tem de 1 a 64 quadros')
    elif not isinstance(ms, list) or len(ms) != len(fr) or not all(whole(m, 20, 5000) for m in ms):
        out.append('o tempo de um quadro vai de 20 a 5000 ms')
    if item:
        p = o.get('patterns')
        if o.get('kind') not in KINDS:
            out.append('tipo de item desconhecido')
        if not isinstance(p, list) or len(p) != 2 or not all(whole(v, 1, 8) for v in p):
            out.append('os padrões vão de 1 a 8')
        if o.get('kind') == 'ground' and not whole(o.get('speed'), 1, 1000):
            out.append('o chão tem uma velocidade de 1 a 1000')
        if o.get('kind') in ('pickup', 'stack') and not whole(o.get('weight'), 1, 1000000):
            out.append('um item que se pega tem peso')
        li, mm = o.get('light'), o.get('minimap')
        if li is not None and not (isinstance(li, list) and len(li) == 2 and whole(li[0], 1, 15) and whole(li[1], 0, 215)):
            out.append('a luz tem força de 1 a 15 e cor de 0 a 215')
        if mm is not None and not whole(mm, 0, 215):
            out.append('a cor do minimapa vai de 0 a 215')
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


def problems(root=ROOT, table=TABLE, assets=None):
    data = read(root)
    out, keys, names, want = [], set(), set(), {'objects.json', 'README.md'}
    before = None
    for lot in data['lots']:
        if before and (lot['pair'] <= before[0] or lot['first_item'] <= before[1] or lot['first_outfit'] <= before[2]):
            out.append('lot of pair %d: its pair and first ids come after the lot before it' % lot['pair'])
        before = (lot['pair'],) + ends(lot)
        for o in lot['objects']:
            bad = object_errors(o)
            out += ['%s: %s' % (o.get('key'), b) for b in bad]
            if o.get('key') in keys or (o.get('cat'), str(o.get('name')).lower()) in names:
                out.append('%s: the key or the name is there twice' % o.get('key'))
            keys.add(o.get('key'))
            names.add((o.get('cat'), str(o.get('name')).lower()))
            png = '%s.png' % o.get('key')
            want.add(png)
            path = os.path.join(root, png)
            if bad:
                continue
            if not os.path.isfile(path):
                out.append('%s: %s is missing' % (o['key'], png))
            elif hashlib.sha256(read_bytes(path)).hexdigest() != o.get('sha256'):
                out.append('%s: %s is not the sheet objects.json names' % (o['key'], png))
            elif png_size(path) != sheet_size(o):
                out.append('%s: the sheet is %s px, the numbers say %s' % (o['key'], png_size(path), sheet_size(o)))
    if out:
        return out
    out += ['%s belongs to no object' % f for f in sorted(os.listdir(root)) if f not in want]
    other = taken_ids(os.path.dirname(table))
    out += ['%s: server id %d is in %s' % (r[3], r[0], other[r[0]]) for r in rows(data) if r[0] in other]
    if not os.path.isfile(table) or read_bytes(table).decode('utf-8') != table_text(data):
        out.append('server/data/items/forge_objects.csv is not up to date (forge_objects.py table --write)')
    return out


# ---------------------------------------------------------------- the pair
def dat_flags(o):
    if o['cat'] == 'outfit':
        toks = []
    else:
        toks = KINDS[o['kind']][4].split()
        if o['kind'] == 'ground':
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
        if o['cat'] == 'item':
            px, py = o['patterns']
            extra = 'px=%d|py=%d|ms=%d' % (px, py, o['ms'][0])
            w.writerow([o['key'], 'item', 'decor', 'new', o['key'], 0, 0, o['w'], o['h'], px * py, o['frames'][0], dat_flags(o), o['name'], extra])
        else:
            extra = 'layers=%d|' % o['layers'] + '|'.join('durs%d=%s' % (g, '/'.join(['%d:%d' % (m, m)] * n)) for g, (n, m) in enumerate(zip(o['frames'], o['ms'])))
            w.writerow([o['key'], 'outfit', '', 'new', o['key'], 0, 0, o['w'], o['h'], 4, '+'.join(map(str, o['frames'])), dat_flags(o), o['name'], extra])
    return buf.getvalue()


def build(dat, spr, out_dir, trial=False, root=ROOT, log=print):
    """the last lot appended to the pair; returns [(key, id)]"""
    from datspr import Dat
    import import_art_things as iat
    lot = read(root)['lots'][-1]
    if not lot['objects']:
        raise SystemExit('refused: the open lot (pair %d) holds no object' % lot['pair'])
    if os.path.exists(out_dir):
        raise SystemExit('refused: %s exists, name a new folder' % out_dir)
    counts = Dat(dat).counts
    need = (lot['first_item'] - 1, lot['first_outfit'] - 1)
    if counts[:2] != need and not (trial and counts[0] <= need[0] and counts[1] <= need[1]):
        raise SystemExit('refused: the pair ends at item %d and outfit %d, the lot of pair %d comes after item %d and outfit %d%s'
                         % (counts[0], counts[1], lot['pair'], need[0], need[1], '' if trial else ' (--trial pads an older pair, only to look at)'))
    parent = os.path.dirname(os.path.abspath(out_dir))
    os.makedirs(parent, exist_ok=True)
    work = tempfile.mkdtemp(prefix='forge_objects_', dir=parent)
    try:
        for o in lot['objects']:
            shutil.copyfile(os.path.join(root, o['key'] + '.png'), os.path.join(work, o['key'] + '.png'))
        with open(os.path.join(work, 'things.csv'), 'w', encoding='utf-8', newline='') as f:
            f.write(things_text(lot))
        made = os.path.join(work, 'pair')
        old = sys.argv
        sys.argv = ['import_art_things.py', '--ours-dat', dat, '--ours-spr', spr, '--out-dir', made, '--things', os.path.join(work, 'things.csv'),
                    '--first-item', str(lot['first_item']), '--first-outfit', str(lot['first_outfit']), '--server-offset', str(SERVER_OFFSET)]
        try:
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
            item = o['cat'] == 'item'
            t = (d.items[i - 100] if i <= d.counts[0] else None) if item else d.outfit(i)
            if t is None:
                out.append('%s: %s %d is not in the pair' % (o['key'], o['cat'], i))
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
        bad = problems()
        print('\n'.join('PROBLEM ' + b for b in bad) or 'forge objects: %d in %d lots, ok' % (sum(len(q['objects']) for q in read()['lots']), len(read()['lots'])))
        return 1 if bad else 0
    if a[:1] == ['table'] and len(a) == 1:
        text = table_text(read())
        if '--write' in argv:
            with open(TABLE, 'w', encoding='utf-8', newline='') as f:
                f.write(text)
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
