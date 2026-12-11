#!/usr/bin/env python3
"""Map positions held in the server's configs and data files, against the instance grids and a world's bounds
(new map plan, phase 1; server/README.md "Installing a generated world (new map phase 1)").

usage: python3 -I tools/ci/check_world_coords.py [--write | --check] [--world DIR | --bounds FILE] [--list] [--quiet]

What is scanned (SCAN below): every .lua, .xml, .csv and .json under server/data, the .csv and .json files of server/tools,
and the area plans under server/tools/areaplan. Tests (*_test.*, tests/) are left out. A coordinate is one of:
  * a keyed table or object: {x = N, y = N[, z = N]} in Lua, "x": N, "y": N[, "z": N] in JSON;
  * Position(N, N, N);
  * a bare triple {N, N, Z} / [N, N, Z] / (N, N, Z);
  * the attributes of one XML tag with a shared prefix: x="N" y="N" z="N", centerx / centery / centerz, entryx ...;
  * the columns of a CSV header with a shared prefix (x, y, z; centerx, centery, centerz; to_x, to_y, to_z ...).
Only absolute map positions are kept: x and y both at least MIN_XY (offsets inside an area are small numbers) and below
65536, z (when given) 0-15.

Each coordinate gets a class:
  grid:NAME   inside an instance grid or a fixed block outside the world (GRIDS below; each row names the source line
              that sets it, and --check fails when that line is gone: the grid moved and this table must follow);
  base        inside the current base map (BASE: x 30700-34600, y 30900-33850, server/README.md "The map");
  other       anywhere else.

Modes:
  (none)      print the summary per class and pass. CI runs this way today: the inventory is a report, not a gate.
  --write     write the inventory server/data/world_coords_inventory.csv (path,line,x,y,z,class), sorted.
  --check     exit 1 when the committed inventory differs from a fresh scan (run --write and commit it), or when a
              grid's source line is gone. Line numbers are not compared: an edit above a position moves its line, and
              that alone is not stale (a new, removed or moved coordinate is); --write refreshes the lines.
  --world DIR exit 1 when a coordinate is neither in an instance grid nor inside the world of DIR: the continent
              rectangles of its manifest (<id>.json of server/tools/world_gen.py), else the bounding box of its map's
              tiles. --bounds FILE takes the boxes from a JSON file instead: {"boxes": [[x1, y1, x2, y2], ...]}.
  --list      print every coordinate that fails (with --world / --bounds) or every one (without).
Python 3, no third-party module. Test: tools/ci/check_world_coords_test.py.
"""
import csv
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SERVER = os.path.join(ROOT, 'server')
INVENTORY = os.path.join(SERVER, 'data', 'world_coords_inventory.csv')
INVENTORY_REL = 'server/data/world_coords_inventory.csv'
MIN_XY = 1000
MAX_Z = 15
# the base map today (server/README.md "The map": header 34800 x 34200, the world in x 30700-34600, y 30900-33850)
BASE = (30700, 30900, 34600, 33850)

# (name, x1, y1, x2, y2, source file under server/data/scripts/chaos (or a path from the repo root), text that sets it).
# Boxes are the grid's footprint (cols x rows x spacing) with its walls; the first row that holds a point names it.
GRIDS = [
    ('tower', 2000, 2000, 2679, 2079, 'infinitytower_run.lua', 'arenaBase = {x = 2000, y = 2000, z = 7}'),
    ('tutorial', 4500, 4500, 4799, 4699, 'newplayer_config.lua', 'origin = {x = 4600, y = 4600, z = 7}'),
    ('worldboss', 5000, 5000, 5099, 5099, 'chaos_constants.lua', 'origin = {x = 5000, y = 5000, z = 7}'),
    ('siege', 5100, 5000, 5599, 5199, 'siege_config.lua', 'origin = {x = 5100, y = 5000, z = 7}'),
    ('arena', 6000, 6000, 6119, 6099, 'arena_config.lua', 'grid = {origin = {x = 6000, y = 6000, z = 7}'),
    ('ascension', 7000, 7000, 7119, 7099, 'ascension_quest_config.lua', 'grid = {origin = {x = 7000, y = 7000, z = 7}'),
    ('uber', 7600, 7600, 7719, 7719, 'uber_config.lua', 'grid = {origin = {x = 7600, y = 7600, z = 7}'),
    ('trials', 9000, 9000, 9199, 9119, 'trials_config.lua', 'grid = {origin = {x = 9000, y = 9000, z = 7}'),
    ('guildhall', 9216, 9216, 9575, 9575, 'guild_config.lua', 'origin = {x = 9216, y = 9216, z = 7}'),
    ('descent', 10000, 10000, 10319, 10191, 'descent_config.lua', 'grid = {origin = {x = 10000, y = 10000, z = 7}'),
    ('raid', 10400, 10000, 10975, 10575, 'raid_config.lua', 'grid = {origin = {x = 10400, y = 10000, z = 7}'),
    ('guildboss', 11264, 10000, 11519, 10143, 'guildboss_config.lua', 'grid = {origin = {x = 11264, y = 10000, z = 7}'),
    ('pinnacle', 11520, 10112, 11759, 10255, 'pinnacle_config.lua', 'grid = {origin = {x = 11520, y = 10112, z = 7}'),
    ('pocketboss', 11520, 10000, 11951, 10143, 'pocketboss_config.lua', 'grid = {origin = {x = 11520, y = 10000, z = 7}'),
    ('battleground', 11264, 11264, 11519, 11519, 'battleground_config.lua', 'grid = {origin = {x = 11264, y = 11264, z = 7}'),
    ('hideout', 12288, 12288, 12831, 12831, 'hideout_config.lua', 'grid = {origin = {x = 12288, y = 12288, z = 7}'),
    ('pvpzone', 13312, 13312, 13951, 13567, 'pvpzone_config.lua', 'grid = {origin = {x = 13312, y = 13312, z = 7}'),
    # the runtime areas of the area generator (areagen_config.lua: "the map has no tiles at x/y 14336-15359")
    ('areagen', 14336, 14336, 15359, 15359, 'areagen_config.lua', 'the map has no tiles at x/y 14336-15359'),
    # the area planner's content blocks placed into the map (annex row, lairs, halls, chronicle, harvest; schema.json),
    # with the plans placed east of it (x up to 18900: brickhold_depths, emberwell_grotto, sinkmire_rings and others)
    ('content', 14336, 14200, 19199, 16383, '../../../tools/areaplan/schema.json', '"maximum": 17663'),
    ('rifts', 20480, 20480, 21503, 21503, 'rift_config.lua', 'grid = {origin = {x = 20480, y = 20480, z = 7}'),
    # the deep queue dungeons 6-9 and the weekly challenge (areagen_config.lua: "their own empty block x/y 24576-25599")
    ('deepareas', 24576, 24576, 25599, 25599, 'areagen_config.lua', 'own empty block x/y 24576-25599'),
]
CHAOS_DIR = os.path.join(SERVER, 'data', 'scripts', 'chaos')

TEXT_EXT = ('.lua', '.xml', '.csv', '.json')
NUM = r'(\d{1,5})'
KEYED = re.compile(r'''(?<![\w.])["']?x["']?\s*[=:]\s*%s\s*,\s*["']?y["']?\s*[=:]\s*%s(?:\s*,\s*["']?z["']?\s*[=:]\s*(\d{1,3}))?'''
                   % (NUM, NUM))
POSITION = re.compile(r'\bPosition\s*\(\s*%s\s*,\s*%s\s*,\s*(\d{1,3})\s*\)' % (NUM, NUM))
TRIPLE = re.compile(r'[{\[(]\s*%s\s*,\s*%s\s*,\s*(\d{1,2})\s*[}\])]' % (NUM, NUM))
XML_TAG = re.compile(r'<[A-Za-z][^<>]*>', re.S)
XML_ATTR = re.compile(r'([A-Za-z_][\w.-]*)\s*=\s*"([^"]*)"')
CELL_TRIPLE = re.compile(r'^\s*%s\s*,\s*%s\s*,\s*(\d{1,2})\s*$' % (NUM, NUM))


def scan_roots():
    """(folder, recursive) pairs to scan, from the repo root"""
    return [(os.path.join(SERVER, 'data'), True), (os.path.join(SERVER, 'tools'), False),
            (os.path.join(SERVER, 'tools', 'areaplan'), True)]


def is_test(rel):
    base = os.path.basename(rel)
    return re.search(r'_test\.\w+$', base) is not None or '/tests/' in '/' + rel


def files_to_scan(root=ROOT):
    out = []
    for folder, recursive in scan_roots():
        if not os.path.isdir(folder):
            continue
        if recursive:
            for dp, dns, fns in os.walk(folder):
                dns[:] = sorted(d for d in dns if d not in ('__pycache__',))
                for fn in sorted(fns):
                    out.append(os.path.join(dp, fn))
        else:
            out += [os.path.join(folder, fn) for fn in sorted(os.listdir(folder))
                    if os.path.isfile(os.path.join(folder, fn))]
    seen, keep = set(), []
    for p in out:
        rel = os.path.relpath(p, root).replace(os.sep, '/')
        if rel in seen or not p.endswith(TEXT_EXT) or is_test(rel) or rel == INVENTORY_REL:
            continue
        seen.add(rel)
        keep.append((rel, p))
    return sorted(keep)


def _ok(x, y, z):
    return MIN_XY <= x < 65536 and MIN_XY <= y < 65536 and (z is None or 0 <= z <= MAX_Z)


def _line_of(text, starts, pos):
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def coords_in_text(text, ext):
    """[(line, x, y, z or None)] of one file's text"""
    starts = [0] + [m.end() for m in re.finditer('\n', text)]
    found = []

    def add(pos, x, y, z):
        x, y = int(x), int(y)
        z = None if z is None or z == '' else int(z)
        if _ok(x, y, z):
            found.append((_line_of(text, starts, pos), x, y, z))
    if ext == '.csv':
        found += coords_in_csv(text)
    if ext == '.xml':
        for m in XML_TAG.finditer(text):
            attrs = dict(XML_ATTR.findall(m.group(0)))
            for k in attrs:
                if not k.lower().endswith('x'):
                    continue
                pre = k[:-1]
                ky, kz = pre + ('Y' if k.endswith('X') else 'y'), pre + ('Z' if k.endswith('X') else 'z')
                if ky in attrs and re.fullmatch(r'\d{1,5}', attrs[k] or '') and re.fullmatch(r'\d{1,5}', attrs[ky] or ''):
                    zv = attrs.get(kz)
                    add(m.start(), attrs[k], attrs[ky], zv if zv and re.fullmatch(r'\d{1,3}', zv) else None)
    for rx in (KEYED, POSITION, TRIPLE):
        for m in rx.finditer(text):
            add(m.start(), m.group(1), m.group(2), m.group(3))
    return sorted(set(found), key=lambda r: (r[0], r[1], r[2], -1 if r[3] is None else r[3]))


def coords_in_csv(text):
    out = []
    rows = list(csv.reader(io.StringIO(text)))
    head_at = next((i for i, r in enumerate(rows) if r and not r[0].lstrip().startswith('#')), None)
    if head_at is None:
        return out
    head = [h.strip() for h in rows[head_at]]
    trios = []
    for i, h in enumerate(head):
        if h.lower().endswith('x'):
            pre = h[:-1]
            iy = next((j for j, k in enumerate(head) if k.lower() == (pre + 'y').lower()), None)
            iz = next((j for j, k in enumerate(head) if k.lower() == (pre + 'z').lower()), None)
            if iy is not None:
                trios.append((i, iy, iz))
    # line numbers: count the physical lines of each record (quoted cells may hold a newline)
    recs, buf, start = [], '', 1
    for k, l in enumerate(text.split('\n')):
        if not buf:
            start = k + 1
        buf = buf + ('\n' if buf else '') + l
        if buf.count('"') % 2 == 0:
            recs.append((start, buf))
            buf = ''
    for idx, (ln, raw) in enumerate(recs):
        if idx <= head_at:
            continue
        cells = next(csv.reader(io.StringIO(raw)), [])
        if not cells or cells[0].lstrip().startswith('#'):
            continue
        for ix, iy, iz in trios:
            if max(ix, iy) < len(cells) and re.fullmatch(r'\s*\d{1,5}\s*', cells[ix]) and re.fullmatch(r'\s*\d{1,5}\s*', cells[iy]):
                z = cells[iz].strip() if iz is not None and iz < len(cells) and re.fullmatch(r'\s*\d{1,3}\s*', cells[iz]) else None
                x, y = int(cells[ix]), int(cells[iy])
                zi = int(z) if z is not None else None
                if _ok(x, y, zi):
                    out.append((ln, x, y, zi))
        for c in cells:
            m = CELL_TRIPLE.match(c)
            if m and _ok(int(m.group(1)), int(m.group(2)), int(m.group(3))):
                out.append((ln, int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return out


def grid_of(x, y):
    for name, x1, y1, x2, y2, _src, _pin in GRIDS:
        if x1 <= x <= x2 and y1 <= y <= y2:
            return name
    return None


def classify(x, y):
    g = grid_of(x, y)
    if g:
        return 'grid:' + g
    if BASE[0] <= x <= BASE[2] and BASE[1] <= y <= BASE[3]:
        return 'base'
    return 'other'


def scan(root=ROOT):
    """[(path, line, x, y, z, class)] sorted"""
    rows = []
    for rel, p in files_to_scan(root):
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for line, x, y, z in coords_in_text(text, os.path.splitext(p)[1].lower()):
            rows.append((rel, line, x, y, z, classify(x, y)))
    return sorted(rows, key=lambda r: (r[0], r[1], r[2], r[3], -1 if r[4] is None else r[4]))


def inventory_text(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['path', 'line', 'x', 'y', 'z', 'class'])
    for p, line, x, y, z, cls in rows:
        w.writerow([p, line, x, y, '' if z is None else z, cls])
    return out.getvalue()


def no_lines(text):
    """the inventory rows without their line numbers, sorted: --check holds what is where, not the line it sits on (an
    edit above a position moves its line; that alone is no stale inventory, --write refreshes the lines)"""
    out = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) == 6 and row[0] != 'path':
            out.append((row[0], row[2], row[3], row[4], row[5]))
    return sorted(out)


def grid_drift():
    """the GRIDS rows whose source text is gone"""
    bad = []
    for name, _x1, _y1, _x2, _y2, src, pin in GRIDS:
        p = os.path.normpath(os.path.join(CHAOS_DIR, src))
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            bad.append('%s: %s is missing' % (name, os.path.relpath(p, ROOT)))
            continue
        if pin not in text:
            bad.append('%s: "%s" is no longer in %s' % (name, pin, os.path.relpath(p, ROOT)))
    return bad


# ------------------------------------------------------------------------------------------------ world bounds
def world_boxes(world_dir):
    """[(x1, y1, x2, y2)] of a generated world: the continent rectangles of its manifest, else its map's tile box"""
    mans = []
    for fn in sorted(os.listdir(world_dir)):
        if fn.endswith('.json'):
            try:
                d = json.load(open(os.path.join(world_dir, fn), encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and str(d.get('schema', '')).startswith('chaos-world/'):
                mans.append(d)
    if len(mans) == 1:
        boxes = [tuple(int(v) for v in c['rect'][:4]) for c in mans[0].get('continents', []) if c.get('rect')]
        if boxes:
            return boxes
    maps = sorted(fn for fn in os.listdir(world_dir) if fn.endswith('.otbm'))
    if len(maps) != 1:
        raise SystemExit('%s: no world manifest with continent rectangles and not exactly one .otbm' % world_dir)
    sys.path.insert(0, os.path.join(SERVER, 'tools'))
    import map_write_guard as G
    sc = G.scan(os.path.join(world_dir, maps[0]))
    if not len(sc.keys):
        raise SystemExit('%s: the map has no tile' % maps[0])
    xs = [int(k) & 0xFFFF for k in sc.keys]
    ys = [(int(k) >> 16) & 0xFFFF for k in sc.keys]
    return [(min(xs), min(ys), max(xs), max(ys))]


def bounds_file(path):
    d = json.load(open(path, encoding='utf-8'))
    boxes = d.get('boxes') if isinstance(d, dict) else None
    if not isinstance(boxes, list) or not boxes:
        raise SystemExit('%s: needs {"boxes": [[x1, y1, x2, y2], ...]}' % path)
    return [tuple(int(v) for v in b[:4]) for b in boxes]


def outside(rows, boxes):
    """the rows that are neither in an instance grid nor inside one of the boxes"""
    bad = []
    for r in rows:
        if r[5].startswith('grid:'):
            continue
        if any(b[0] <= r[2] <= b[2] and b[1] <= r[3] <= b[3] for b in boxes):
            continue
        bad.append(r)
    return bad


def summary(rows):
    by_cls, files = {}, {}
    for r in rows:
        by_cls[r[5]] = by_cls.get(r[5], 0) + 1
        files.setdefault(r[5], set()).add(r[0])
    lines = ['%d coordinate(s) in %d file(s)' % (len(rows), len({r[0] for r in rows}))]
    for c in sorted(by_cls):
        lines.append('  %-18s %6d in %4d file(s)' % (c, by_cls[c], len(files[c])))
    return lines


def fmt(r):
    return '%s:%d %d,%d,%s %s' % (r[0], r[1], r[2], r[3], '-' if r[4] is None else r[4], r[5])


def main(argv):
    opts, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in ('--write', '--check', '--list', '--quiet'):
            opts[a] = True
        elif a in ('--world', '--bounds'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 2
            opts[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        else:
            print('unknown argument %s (see --help)' % a)
            return 2
        i += 1
    say = (lambda *_a: None) if opts.get('--quiet') else print
    rows = scan()
    for line in summary(rows):
        say(line)
    rc = 0
    drift = grid_drift()
    for d in drift:
        print('GRID MOVED %s' % d)
    if opts.get('--write'):
        with open(INVENTORY, 'w', encoding='utf-8', newline='') as f:
            f.write(inventory_text(rows))
        say('wrote %s' % INVENTORY_REL)
    if opts.get('--check'):
        have = open(INVENTORY, encoding='utf-8').read() if os.path.isfile(INVENTORY) else ''
        if no_lines(have) != no_lines(inventory_text(rows)):
            print('%s is stale: run python3 -I tools/ci/check_world_coords.py --write and commit it' % INVENTORY_REL)
            rc = 1
        if drift:
            rc = 1
    boxes = None
    if opts.get('--world'):
        boxes = world_boxes(opts['--world'])
    elif opts.get('--bounds'):
        boxes = bounds_file(opts['--bounds'])
    if boxes is not None:
        bad = outside(rows, boxes)
        say('world boxes: %s' % ' '.join('%d,%d-%d,%d' % b for b in boxes))
        if bad:
            print('%d coordinate(s) in %d file(s) are neither in an instance grid nor inside the world'
                  % (len(bad), len({r[0] for r in bad})))
            for r in bad if opts.get('--list') else bad[:20]:
                print('  ' + fmt(r))
            if len(bad) > 20 and not opts.get('--list'):
                print('  ... %d more (--list prints them all)' % (len(bad) - 20))
            rc = 1
        else:
            say('every coordinate is in an instance grid or inside the world')
    elif opts.get('--list'):
        for r in rows:
            print(fmt(r))
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
