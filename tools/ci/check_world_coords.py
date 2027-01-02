#!/usr/bin/env python3
"""Map positions held in the server's configs and data files, against the instance grids and a world's bounds
(new map plan, phase 1; server/README.md "Installing a generated world (new map phase 1)").

usage: python3 -I tools/ci/check_world_coords.py [--write | --check] [--world DIR | --bounds FILE] [--list] [--places] [--quiet]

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

World places (phase 3, O969; server/README.md "World places (phase 3)"): a coordinate no longer counts as an old-map
position, and leaves the inventory, when
  * it stands inside a resolver call  place("name", ...)  (Chaos.place / ChaosPlace.place, data/lib/chaos_place.lua):
    the generated world's position of that place when one is installed, the old value otherwise (class resolved);
  * it stands between the markers  -- world-places: old-map-only REASON {  and  -- world-places: }  of a Lua file, or in
    a file of OLD_MAP_FILES (class oldmap). REASON says why the old position is never used on a generated world:
      STEP          an install_all.py step of OLD_MAP_STEPS (or lategame) builds the old map from it: skipped on a world;
      guard:FILE    FILE (data/scripts/chaos) uses the block only while the old map is there (a temple compared, say);
      runtime:FILE  FILE asks ChaosPlace.oldMap() and leaves the block alone on a world.
  --check fails on a reason that does not hold (a step that is not in OLD_MAP_STEPS, a FILE that is missing, a runtime
  FILE without oldMap()) and on a place name that is not lower-case words joined by dots. --places prints every name.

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
    ('slaughter', 2000, 2100, 2679, 2179, 'slaughter_config.lua', 'arenaBase = {x = 2000, y = 2100, z = 7}'),
    ('tutorial', 4500, 4500, 4799, 4699, 'newplayer_config.lua', 'origin = {x = 4600, y = 4600, z = 7}'),
    ('worldboss', 5000, 5000, 5099, 5099, 'chaos_constants.lua', 'origin = {x = 5000, y = 5000, z = 7}'),
    ('siege', 5100, 5000, 5599, 5199, 'siege_config.lua', 'origin = {x = 5100, y = 5000, z = 7}'),
    ('arena', 6000, 6000, 6119, 6099, 'arena_config.lua', 'grid = {origin = {x = 6000, y = 6000, z = 7}'),
    ('miniarena', 6400, 6400, 6414, 6412, 'minievents_config.lua', 'origin = {x = 6400, y = 6400, z = 7}'),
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
INSTALL_ALL = os.path.join(SERVER, 'tools', 'install_all.py')

# whole files whose positions are the old map's only (see the docstring: REASON); the reason is checked by --check
OLD_MAP_FILES = {
    'server/data/chaos_poi.lua': 'runtime:poi.lua',  # written from the installed map by the step poi (OLD_MAP_STEPS)
    'server/tools/spawn_density.json': 'spawns',
    'server/tools/spawn_tuning.json': 'spawns',
    'server/tools/spawn_expand.json': 'spawns',
    'server/tools/dead_holes.csv': 'deadholes',
    'server/tools/late_game_spawns.csv': 'lategame',
    'server/tools/teleport_fixes.csv': 'mapfixes',
    'server/tools/hall_hunts.csv': 'contentareas',
    'server/tools/decor_flames_map.csv': 'decorflamesmap',
    'server/tools/map_audit_fixes.csv': 'auditfixes',
    'server/tools/hunt_annexes.json': 'huntannexes',
    'server/tools/hunt_gates.csv': 'huntgates',
    'server/tools/areaplan/annexes/scaledrake_roost.json': 'huntannexes',
    'server/tools/areaplan/annexes/fangclaw_den.json': 'huntannexes',
    'server/tools/areaplan/annexes/emerald_vaults.json': 'huntannexes',
    'server/tools/areaplan/annexes/deathrattle_ossuary.json': 'huntannexes',
    'server/tools/areaplan/annexes/blackblade_warren.json': 'huntannexes',
}
# steps that are not in OLD_MAP_STEPS but leave the old map's rows out on a world all the same (install_all.py)
EXTRA_STEPS = {'lategame': 'writes the experience stages only on a generated world'}
PLACE_CALL = re.compile(r'(?<![\w])(?:[A-Za-z_][\w]*\.)?place\s*\(\s*"([^"]*)"\s*,')
PLACE_NAME = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9_]+)+')
MARK_BEGIN = re.compile(r'--\s*world-places:\s*old-map-only\s+(\S+)\s*\{')
MARK_END = re.compile(r'--\s*world-places:\s*\}')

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


# {item, chance, count} rows, no place on a map (O1084)
NO_PLACES = {'server/data/scripts/chaos/forge_loot_config.lua'}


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
        if rel in seen or not p.endswith(TEXT_EXT) or is_test(rel) or rel == INVENTORY_REL or rel in NO_PLACES:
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
    return sorted(set(r[1:] for r in coords_at(text, ext)), key=lambda r: (r[0], r[1], r[2], -1 if r[3] is None else r[3]))


def coords_at(text, ext):
    """[(offset or None, line, x, y, z or None)] of one file's text (a CSV row has no offset)"""
    starts = [0] + [m.end() for m in re.finditer('\n', text)]
    found = []

    def add(pos, x, y, z):
        x, y = int(x), int(y)
        z = None if z is None or z == '' else int(z)
        if _ok(x, y, z):
            found.append((pos, _line_of(text, starts, pos), x, y, z))
    if ext == '.csv':
        found += [(None,) + r for r in coords_in_csv(text)]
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
    return found


def call_end(text, i):
    """the offset just past the parenthesis that closes the one at text[i] (Lua strings and comments skipped), or None"""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in '"\'':
            q, i = c, i + 1
            while i < n and text[i] != q:
                i += 2 if text[i] == '\\' else 1
        elif c == '-' and text.startswith('--', i):
            j = text.find('\n', i)
            i = n if j < 0 else j
            continue
        elif c in '({[':
            depth += 1
        elif c in ')}]':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def place_calls(text):
    """the resolver calls of a Lua text that are code (a call inside a -- comment is left out)"""
    out = []
    for m in PLACE_CALL.finditer(text):
        if '--' not in text[text.rfind('\n', 0, m.start()) + 1:m.start()]:
            out.append(m)
    return out


def spans_of(text):
    """[(start, end, kind, label)] of a Lua text: resolver calls (kind 'resolved', label the place name) and old-map
    blocks (kind 'oldmap', label the reason); an unclosed one is a span to the end (and --check names it)"""
    out = []
    for m in place_calls(text):
        end = call_end(text, text.index('(', m.start()))
        out.append((m.start(), end if end else len(text), 'resolved', m.group(1)))
    begin = None
    for m in re.finditer(r'[^\n]*', text):
        b = MARK_BEGIN.search(m.group(0))
        if b and begin is None:
            begin = (m.start(), b.group(1))
        elif MARK_END.search(m.group(0)) and begin is not None:
            out.append((begin[0], m.end(), 'oldmap', begin[1]))
            begin = None
    if begin is not None:
        out.append((begin[0], len(text), 'oldmap', begin[1] + ' (no end marker)'))
    return out


def place_names(root=ROOT):
    """[(path, line, name)] of every resolver call in the scanned Lua files"""
    out = []
    for rel, p in files_to_scan(root):
        if not p.endswith('.lua'):
            continue
        text = open(p, encoding='utf-8', errors='replace').read()
        for m in place_calls(text):
            out.append((rel, text.count('\n', 0, m.start()) + 1, m.group(1)))
    return out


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


def scan_all(root=ROOT):
    """[(path, line, x, y, z, class, label)] sorted: every coordinate, the resolved and old-map ones too (label: the place
    name or the old-map reason, '' for the others)"""
    rows = set()
    for rel, p in files_to_scan(root):
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        ext = os.path.splitext(p)[1].lower()
        spans = spans_of(text) if ext == '.lua' else []
        whole = OLD_MAP_FILES.get(rel)
        for pos, line, x, y, z in coords_at(text, ext):
            cls, label = classify(x, y), ''
            if whole:
                cls, label = 'oldmap', whole
            else:
                hit = [sp for sp in spans if pos is not None and sp[0] <= pos < sp[1]]
                if hit:
                    sp = min(hit, key=lambda sp: sp[1] - sp[0])
                    cls, label = sp[2], sp[3]
            rows.add((rel, line, x, y, z, cls, label))
    return sorted(rows, key=lambda r: (r[0], r[1], r[2], r[3], -1 if r[4] is None else r[4], r[5], r[6]))


def scan(root=ROOT):
    """[(path, line, x, y, z, class)] sorted: the coordinates still to move (resolved and old-map ones left out)"""
    out = sorted({r[:6] for r in scan_all(root) if r[5] not in ('resolved', 'oldmap')},
                 key=lambda r: (r[0], r[1], r[2], r[3], -1 if r[4] is None else r[4]))
    return out


def old_map_steps():
    """the step names of install_all.py OLD_MAP_STEPS"""
    try:
        text = open(INSTALL_ALL, encoding='utf-8').read()
    except OSError:
        return set()
    i = text.find('OLD_MAP_STEPS = {')
    if i < 0:
        return set()
    return set(re.findall(r"^\s*'([a-z0-9_]+)'\s*:", text[i:text.index('\n}', i)], re.M))


def reason_problem(reason, steps=None):
    """None when an old-map reason holds, else the text of what is wrong"""
    steps = old_map_steps() if steps is None else steps
    if reason.endswith('(no end marker)'):
        return 'an old-map block without its end marker'
    if ':' in reason:
        kind, f = reason.split(':', 1)
        p = os.path.join(CHAOS_DIR, f)
        if kind not in ('guard', 'runtime'):
            return 'unknown reason kind %s' % kind
        if not os.path.isfile(p):
            return '%s names data/scripts/chaos/%s, which is missing' % (reason, f)
        if kind == 'runtime' and 'oldMap()' not in open(p, encoding='utf-8', errors='replace').read():
            return '%s: the file never asks ChaosPlace.oldMap()' % reason
        return None
    if reason in steps or reason in EXTRA_STEPS:
        return None
    return 'the step %s is not in install_all.py OLD_MAP_STEPS' % reason


def resolve_problems(rows_all=None):
    """[text] of the reasons and place names that do not hold"""
    rows_all = scan_all() if rows_all is None else rows_all
    steps = old_map_steps()
    out = set()
    for r in rows_all:
        if r[5] == 'oldmap' and r[0] not in OLD_MAP_FILES:
            bad = reason_problem(r[6], steps)
            if bad:
                out.add('%s (old-map block %s) %s' % (r[0], r[6], bad))
    for rel, line, name in place_names():
        if not PLACE_NAME.fullmatch(name):
            out.add('%s:%d the place name %r is not lower-case words joined by dots' % (rel, line, name))
    for rel, reason in OLD_MAP_FILES.items():
        bad = reason_problem(reason, steps)
        if bad:
            out.add('%s (OLD_MAP_FILES) %s' % (rel, bad))
    return sorted(out)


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


def summary_moved(rows_all):
    res = [r for r in rows_all if r[5] == 'resolved']
    old = [r for r in rows_all if r[5] == 'oldmap']
    return ['  %-18s %6d in %4d file(s), %d place name(s)' % ('resolved', len(res), len({r[0] for r in res}), len({r[6] for r in res})),
            '  %-18s %6d in %4d file(s)' % ('oldmap', len(old), len({r[0] for r in old}))]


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
        if a in ('--write', '--check', '--list', '--quiet', '--places'):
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
    rows_all = scan_all()
    rows = sorted({r[:6] for r in rows_all if r[5] not in ('resolved', 'oldmap')},
                  key=lambda r: (r[0], r[1], r[2], r[3], -1 if r[4] is None else r[4]))
    for line in summary(rows):
        say(line)
    say('moved off the inventory (world places, phase 3):')
    for line in summary_moved(rows_all):
        say(line)
    rc = 0
    if opts.get('--places'):
        for rel, line, name in place_names():
            print('%s %s:%d' % (name, rel, line))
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
        for bad in resolve_problems(rows_all):
            print('WORLD PLACES %s' % bad)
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
