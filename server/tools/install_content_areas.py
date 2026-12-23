#!/usr/bin/env python3
"""Install the planned content hunts into a base server's world map, with their way in from the teleport room.

usage: python3 -I server/tools/install_content_areas.py DATA_DIR [--dry-run] [--only ID,...] [--no-room]
                                                        [--plans DIR] [--config FILE] [--map FILE] [--no-fixed]
                                                        [--remove-hall] [--cache-dir DIR]

DATA_DIR is the server's data folder. Read at run time, never hard-coded: every plan of server/tools/areaplan/plans/
(size, origin, arrival) and server/data/scripts/chaos/hunt_teleports_config.lua (the room, the order of the plans and
their display monsters; read through tools/hunt_teleports_dump.lua with luajit, or $LUA).
Fixed areas: every plan of server/tools/areaplan/chronicle/ (the Ashen Chronicle's chapter areas and the Capital
Memorial's plaza) and of server/tools/areaplan/rooms/ (the Idle Hall) is placed the same way at its own `origin`, with
its spawns and chest script, but gets no teleport and no line in the places file: its way in is a runtime portal of its
own (chronicle_config.lua `areas` gate, memorial_config.lua `plaza.portal`; tools/chronicle_areas_test.py checks that
their `at` is the plan's origin) or, for the Idle Hall, idlehall.lua's move (tools/idle_hall_test.py). The plans of
server/tools/areaplan/annexes/ (the caves behind the five rare base hunts, README "Hunt annexes (O337)") are fixed areas too: their
way in is a map portal that patch_hunt_annexes.py (step huntannexes) puts into the base hunt. The plans of
server/tools/areaplan/events/ (the Haunted Harvest, server/README.md "Haunted Harvest") are fixed areas too, but only
while ChaosHarvestArt.PAIR33 (data/lib/chaos_harvest_art.lua) is on: their tiles are the pair 33 kit's; their ways in
are the event's Harvest Portals and the crypt seal (harvest_event.lua).
--no-fixed leaves them out.

Steps (server/README.md "Hunt teleports"; docs/MAP_GUIDE.md "Content plans"):
  compile  every plan with `area_planner.py compile` into a temporary folder (at its own origin)
  room     the teleport room of the config (Cinderhold, floor 6) grows on both sides: the alcove module columns are
           copied past the old end and the end (with its temple teleport and destination) moves out by the module
           width per module. Only the old end's tiles are replaced; every other new tile must land where the map has
           no tile, else nothing is written. The copies carry no teleport (hunt_teleports.lua puts ours on at startup)
  areas    each plan's tiles pasted at its origin; refused when one lands on a tile the map has. Then its view frame
           (<id>-frame.otbm: bare rock where a player would see void) only on spots the map has no tile and no
           area or room takes; it never replaces a tile
  spawns   each plan's spawn blocks (marked chaoscontent="ID") and two display monsters per teleport in the closed
           cells beside its counter, like the room's own (marked chaoshunt="ID"; blocks of a slot no longer used go)
  chests   the plan's chest script into data/scripts/chaos_areaplan (`area_planner.py install`)
  places   data/lib/chaos_hunt_places.lua: per placed plan its teleport, sign, arrival, exit, level band and display
           monster (read by data/scripts/chaos/hunt_teleports.lua)
Slots go to the plans by level band ascending (floor, ceiling, id), along the corridor from west to east (north
teleport before south in each column); the config's `plans` gives each its display monster (a plan it does not list
gets its most frequent one; the log names it). More plans than slots: refused (raise `modules`).
Hall order (tools/hall_order.py, server/README.md "Hall order"): with tools/hall_hunts.csv present and the config's
`hall.enabled`, every hunt slot of the hall (the base teleports' places on floors 7, 6 and 5 and the wings' slots)
gets a hunt by band, the base server's and the planned ones together: the entry floor first, along the corridor from
west to east, then each floor up. The base teleport tiles are rewritten (a base hunt's teleport with its destination,
or none where a planned hunt's teleport goes at startup), the display spawns follow their hunts (the base server's
unmarked display blocks of the hall's cells are taken over) and the places file lists the base hunts and the floors'
bands. Each room shows the monster its sign names (hall_order.room_monster). The way back from every base hunt and
quest (a teleport outside the hall leading in front of a hall teleport) is rewritten to lead in front of the teleport
it has now, and a placed plan's places entry gets that tile (`front`) for its exit. The ground floor's wings get
ground under every tile (their copies of floor 6 have none under the outer walls; items.otb names the grounds).
--remove-hall puts every base hunt back where the CSV says it stood (the planned hunts in the wings again).
Idempotent: a placed plan (every tile there, the same items) and a grown room are recognised and left alone; a plan
that changed since it was placed is written again in place ("update"): its tiles, plus (O907) a few new spots inside
the extent it has on the map when at least half of its tiles are on the map as the plan has them, and the tiles of its
box (origin and size) on its floors that the plan has no more (an earlier compile's leftovers and old view frame; more
than one in 20 that no view frame takes back is refused, a house tile in the box too). A plan that grew past its area,
or one most of whose tiles differ, is refused with the reason (restore the map from <map>.otbm.bak, which is written
before the first change when missing, and run the whole install again). The map is written through
<map>.otbm.tmp and checked (tile count, and write_map's splice guard map_write_guard.py, O512: no tile but the intended
ones differs) before it replaces the old one. The end tiles the room moves keep every item node byte for byte.
--dry-run computes and checks everything and writes nothing. --only places only these plans (the room and the places
file still cover every placed plan). --no-room leaves the room alone (no slots: no teleports, no display spawns).
--cache-dir DIR (default $CHAOS_CACHE_DIR, else none): the plan compile cache, see "compile cache" below; a miss is
the compile as before. Exit 0 on success, 1 on a refusal.
Python 3 standard library and numpy (tools/map/otbm.py reads the world).
"""
import glob, hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))
import client_pair  # noqa: E402  the pair gate of PAIR_ITEMS

PLANS_DIR = os.path.join(HERE, 'areaplan', 'plans')
EVENTS_DIR = os.path.join(HERE, 'areaplan', 'events')
HARVEST_SWITCH = os.path.join(SERVER, 'data', 'lib', 'chaos_harvest_art.lua')


def harvest_on(path=HARVEST_SWITCH):
    """ChaosHarvestArt.PAIR33: the event areas of areaplan/events/ use the pair 33 kit and are placed only while on"""
    try:
        return re.search(r'^M\.PAIR33\s*=\s*true\b', open(path, encoding='utf-8').read(), re.M) is not None
    except OSError:
        return False


FIXED_DIRS = (os.path.join(HERE, 'areaplan', 'chronicle'), os.path.join(HERE, 'areaplan', 'rooms'),
              os.path.join(HERE, 'areaplan', 'annexes')) + (
    (EVENTS_DIR,) if harvest_on() else ())
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'hunt_teleports_config.lua')
PLACES_REL = os.path.join('lib', 'chaos_hunt_places.lua')

ATTR_TILE_FLAGS, ATTR_ITEM, ATTR_ACTION, ATTR_TELE = 3, 9, 4, 8
T_AREA, T_TILE, T_HOUSETILE = 4, 5, 14


class InstallError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ inputs
def load_config(path=CONFIG):
    lua = os.environ.get('LUA') or shutil.which('luajit') or shutil.which('lua5.3') or 'luajit'
    proc = subprocess.run([lua, os.path.join(HERE, 'hunt_teleports_dump.lua'), path], cwd=SERVER,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise InstallError('cannot read %s: %s' % (path, proc.stderr.decode('utf-8', 'replace').strip()))
    return json.loads(proc.stdout.decode('utf-8'))


def plan_files(plans_dir=PLANS_DIR):
    out = {}
    for name in sorted(os.listdir(plans_dir)):
        if name.endswith('.json'):
            plan = json.load(open(os.path.join(plans_dir, name), encoding='utf-8'))
            out[plan['id']] = (os.path.join(plans_dir, name), plan)
    return out


def compile_plan(path, out_dir):
    import area_import
    with open(path, encoding='utf-8') as f:
        if area_import.is_import(json.load(f)):  # an imported hunt: its tiles are a cut of a community map (area_import.py)
            try:
                area_import.compile_plan(path, out_dir)
            except area_import.ImportError_ as e:
                raise InstallError('compile %s failed:\n%s' % (os.path.basename(path), e))
            return
    proc = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'area_planner.py'), 'compile', path, out_dir],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if proc.returncode != 0:
        raise InstallError('compile %s failed:\n%s' % (os.path.basename(path), proc.stdout.strip()[-2000:]))



# ------------------------------------------------------------------------------------------------ compile cache
# Every run compiled every plan (area_planner.py compile: ~0.8 s each, a minute for ~70 plans) only to find the area
# "placed already". With a cache folder (--cache-dir, else $CHAOS_CACHE_DIR; none: as before) the compiled output of a
# plan is kept under a key of everything the compile reads: the plan file, the planner and generator sources, the
# catalogues it looks up (items, our libs, the monsters and NPCs it names) and the interpreters' identity. The same key
# is the same output (the compile is deterministic: tools/install_content_areas_test.py compiles one plan twice). A miss
# compiles exactly as before and stores the result; a stored entry is checked against its file list (names, sizes,
# SHA-256) before it is used, a damaged one is dropped and compiled again. Entries no run of the whole set used are
# removed at the end of a full run. server/README.md "Updating the kit server", "Plan compile cache".
CACHE_FORMAT = 'plan-compile-cache-1'
CACHE_OK = 'CACHE_OK.json'
COMPILE_INPUTS = (  # relative to server/: globs of the files a compile reads (tools/install_content_areas_test.py traces it)
    'tools/area_plan*.py', 'tools/area_planner.py', 'tools/area_import.py', 'tools/areaplan/imports/*', 'tools/areagen_export.py', 'tools/areaplan_build.lua',
    'tools/areagen_dump.lua', 'tools/areaplan/*.json',
    'data/items/art_items.csv', 'data/items/base_item_names.csv', 'data/items/chaos_items.xml',
    'data/lib/chaos_*.lua', 'data/scripts/chaos/areagen_*.lua', 'data/scripts/chaos/rift_config.lua',
    'data/scripts/chaos/bounty_config.lua', 'data/scripts/chaos/bounty_pool.lua',
    'data/monster/monsters/chaos/**/*.xml', 'data/npc/**',
)
_fingerprint = {}


def compile_fingerprint(server=SERVER, inputs=COMPILE_INPUTS):
    """SHA-256 over the names and contents of every file the compile reads (once per process and folder)"""
    key = (server, inputs)
    if key not in _fingerprint:
        h = hashlib.sha256(CACHE_FORMAT.encode())
        names = set()
        for pat in inputs:
            for p in glob.glob(os.path.join(server, pat), recursive=True):
                if os.path.isfile(p):
                    names.add(os.path.relpath(p, server).replace(os.sep, '/'))
        for rel in sorted(names):
            h.update(b'\0' + rel.encode() + b'\0')
            with open(os.path.join(server, rel), 'rb') as f:
                for block in iter(lambda: f.read(1 << 20), b''):
                    h.update(block)
        h.update(('\0py%d.%d\0%s' % (sys.version_info[0], sys.version_info[1], os.environ.get('LUAJIT', 'luajit'))).encode())
        _fingerprint[key] = h.hexdigest()
    return _fingerprint[key]


def plan_key(plan_path, server=SERVER, inputs=COMPILE_INPUTS):
    h = hashlib.sha256(compile_fingerprint(server, inputs).encode())
    with open(plan_path, 'rb') as f:
        h.update(b'\0plan\0' + f.read())
    return h.hexdigest()


def _file_list(folder):
    out = {}
    for base, _dirs, files in os.walk(folder):
        for name in files:
            p = os.path.join(base, name)
            rel = os.path.relpath(p, folder).replace(os.sep, '/')
            if rel == CACHE_OK:
                continue
            with open(p, 'rb') as f:
                data = f.read()
            out[rel] = [len(data), hashlib.sha256(data).hexdigest()]
    return out


def cache_valid(entry):
    """the stored compile output is whole: every file of its list there with its size and SHA-256"""
    try:
        with open(os.path.join(entry, CACHE_OK), encoding='utf-8') as f:
            listed = json.load(f)
        if listed.get('format') != CACHE_FORMAT or not listed.get('files'):
            return False
        return _file_list(entry) == listed['files']
    except (OSError, ValueError, AttributeError):
        return False


def cache_store(entry, out_dir):
    """out_dir (a finished compile) as the cache entry, through a folder of its own renamed into place"""
    part = '%s.partial-%d' % (entry, os.getpid())
    try:
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(out_dir, part)
        with open(os.path.join(part, CACHE_OK), 'w', encoding='utf-8') as f:
            json.dump({'format': CACHE_FORMAT, 'files': _file_list(part)}, f, sort_keys=True)
        os.rename(part, entry)
        return True
    except OSError:
        shutil.rmtree(part, ignore_errors=True)  # another run stored it first, or no room: the compile output stays in use
        return False


def compiled_area(path, out_dir, cache_dir=None, used=None, log=None):
    """the folder holding the compiled plan: out_dir after a compile, or the cache entry of an equal compile (read only)"""
    if not cache_dir:
        compile_plan(path, out_dir)
        return out_dir
    key = plan_key(path)
    entry = os.path.join(cache_dir, key)
    if used is not None:
        used.add(key)
    if os.path.isdir(entry):
        if cache_valid(entry):
            return entry
        if log:
            log('plan compile cache: %s is damaged; compiled again' % key[:12])
        shutil.rmtree(entry, ignore_errors=True)
    compile_plan(path, out_dir)
    try:
        os.makedirs(cache_dir, exist_ok=True)
    except OSError:
        return out_dir
    return entry if cache_store(entry, out_dir) and cache_valid(entry) else out_dir


def cache_prune(cache_dir, used):
    """the entries (and left-over partial folders) a full run did not use go"""
    gone = 0
    try:
        names = os.listdir(cache_dir)
    except OSError:
        return 0
    for name in names:
        if name in used:
            continue
        p = os.path.join(cache_dir, name)
        if os.path.isdir(p) and (re.fullmatch(r'[0-9a-f]{64}', name) or '.partial-' in name):
            shutil.rmtree(p, ignore_errors=True)
            gone += 1
    return gone


def read_area(out_dir, pid):
    """(tiles, manifest, frame): frame is the view frame (<id>-frame.otbm, area_plan_compile.py), {} without one"""
    import area_plan_compile as PC
    man = json.load(open(os.path.join(out_dir, pid + '.json'), encoding='utf-8'))
    _h, tiles, problems = PC.read_otbm_full(open(os.path.join(out_dir, pid + '.otbm'), 'rb').read())
    if problems:
        raise InstallError('%s: the compiled area is not a planner OTBM: %s' % (pid, problems[0]))
    frame = {}
    fp = os.path.join(out_dir, pid + '-frame.otbm')
    if os.path.isfile(fp):
        _h, frame, problems = PC.read_otbm_full(open(fp, 'rb').read())
        if problems:
            raise InstallError('%s: the view frame is not a planner OTBM: %s' % (pid, problems[0]))
    return tiles, man, frame


# Items a plan may lay that only exist from a later client pair, with the stock item a server below that pair gets
# instead (the compile output and its cache stay as they are). The campfire of the camp building kind (O740) is the
# flame campfire 48561 of the decor flames (O623, install step decorflames, pair 74); without pair 74 items.otb has no
# such item and the engine refuses the whole map ("Failed to create item"), so the stock campfire 1428 stands in.
PAIR_ITEMS = {48561: (client_pair.PAIR_DECOR, 1428)}


def pair_swap(tiles, pair, table=PAIR_ITEMS):
    """swap in place the items of `table` whose pair is above `pair` (None: no key, below every pair); returns the count"""
    n = 0
    for t in tiles.values():
        items = t['items']
        for i, (iid, attrs) in enumerate(items):
            row = table.get(iid)
            if row and (pair is None or pair < row[0]):
                items[i] = (row[1], attrs)
                n += 1
    return n


def frame_fill(world, areas, pids, claimed, gone=frozenset()):
    """the view frame tiles to add: of each area in pids (sorted, the first one wins a spot two frames share), only
    where the map has no tile (or one in `gone`, cut out by this run) and no area, room or new tile (`claimed`) goes.
    A frame never replaces a tile that stays"""
    out = {}
    for pid in sorted(pids):
        for p, t in sorted(areas[pid].get('frame', {}).items()):
            if p in out or p in claimed or (world.has(p) and p not in gone):
                continue
            out[p] = t
    return out


def frame_free(world, areas):
    """free(p): the map holds p as the bare ground of another area's view frame (laid by an earlier install), so an
    area placed there later may take it"""
    spots = {}
    for a in areas.values():
        for p, t in a.get('frame', {}).items():
            spots.setdefault(p, []).append(stack_of(t))
    return lambda p: p in spots and world.stack(p) in spots[p]


# ------------------------------------------------------------------------------------------------ world helpers
class World:
    """the few reads we need from tools/map/otbm.py's Map (or a stand-in in the tests)"""

    def __init__(self, m, teleports=None):
        self.m = m
        self.tele = teleports or {}  # (x, y, z) -> destination of the tile's teleport item

    def has(self, p):
        return self.m.find(*p) >= 0

    def stack(self, p):
        i = self.m.find(*p)
        return None if i < 0 else [int(a) for a in self.m.stack(i)]

    def flags(self, p):
        i = self.m.find(*p)
        return 0 if i < 0 else int(self.m.tiles['flags'][i])

    def house(self, p):
        i = self.m.find(*p)
        return 0 if i < 0 else int(self.m.tiles['house'][i])

    def count(self):
        return len(self.m.tiles['x'])

    def rect(self, x0, y0, x1, y1, z):
        """the positions of the map's tiles in [x0..x1] x [y0..y1] on floor z (inclusive)"""
        t = self.m.tiles
        return [(int(t['x'][i]), int(t['y'][i]), z) for i in self.m.rect(x0, y0, x1, y1, z)]


class GrownWorld:
    """the map as it stands once `tiles` ({pos: tile}, the grown room) are on it and the tiles of `cut` are gone, for the
    hall order's reads. The order was read from the map before the room grew: the corridor's new end tiles are
    protection zone, the old ones were not, so the first install stood four display monsters where nothing spawns and
    only the second one took them off (B6)."""

    def __init__(self, world, tiles, cut=()):
        self.world, self.tiles, self.cut = world, tiles, set(cut) - set(tiles)
        self.tele = world.tele

    def has(self, p):
        return p in self.tiles or (p not in self.cut and self.world.has(p))

    def stack(self, p):
        if p in self.tiles:
            return stack_of(self.tiles[p])
        return None if p in self.cut else self.world.stack(p)

    def flags(self, p):
        if p in self.tiles:
            return self.tiles[p].get('flags') or 0
        return 0 if p in self.cut else self.world.flags(p)


def item_kinds(data_dir, log=print):
    """(ground item ids, teleport item ids) of the server's items.otb (tools/map/itemdb.py: group 1 and group 7);
    (None, set()) without one (the ground under the wings is then not checked, the ways back only with the room's
    teleport items)"""
    otb = os.path.join(data_dir, 'items', 'items.otb')
    if not os.path.isfile(otb):
        log('no %s: the ground of the hall\'s wings is not checked' % otb)
        return None, set()
    import numpy as np
    from itemdb import ItemDB
    db = ItemDB(otb)
    tele = {int(i) for i in np.flatnonzero(db.group == 7)}
    # the engine takes a teleport from items.xml (type "teleport"); the otb group is not always set.
    # items_xml.py (O793): a self-closing item before a teleport is not one
    import items_xml
    tele |= items_xml.teleport_ids(os.path.join(data_dir, 'items', 'items.xml'))
    return {int(i) for i in np.flatnonzero(db.group == 1)}, tele


def load_world(path, portal, extra=()):
    """the map and its teleports: {pos: destination} of the `portal` item and of the `extra` teleport items (the base
    quests' own teleport items: the hall order moves them too)"""
    import otbm
    m = otbm.load_otbm(path)
    tele = {}
    for ti, _iid, d in otbm.teleports(m, [portal] + list(extra)):
        tele[(int(m.tiles['x'][ti]), int(m.tiles['y'][ti]), int(m.tiles['z'][ti]))] = tuple(d)
    return World(m, tele)


def stack_of(tile):
    """a tile of ours ({'ground', 'items'}) as the id list otbm.py gives for a map tile"""
    return ([tile['ground']] if tile.get('ground') else []) + [iid for iid, _a in tile['items']]


# ------------------------------------------------------------------------------------------------ the room
def room_layout(world, room, portal, portal_at=None, wing=None, grown=None):
    """the grown room: {'tiles': {pos: tile}, 'module': set(pos), 'caps': set(pos) (new place of the ends),
    'old': set(pos) (tiles of the old ends, replaced), 'swept': set(pos) (open ground of a wing's floor that the new
    tiles replace), 'slots': [...]}. portal_at: the places that hold a teleport in the base room (the hall order moves
    them; hall_hunts.csv keeps where they were), else the map says it.
    wing: grow another floor the same way ({z, from, east: {modules}, west: {modules}, sweep}): the alcoves are
    copied from floor `from` (the room's own, bare of rewards and signs), the ends are that floor's own; with `sweep`
    the new tiles may replace open ground (no house, nothing but decoration) where the floor has the town's lawn.
    grown ({side: modules}): the map has that side grown by fewer modules already (the config raised `modules`
    since): only the missing modules are new, the ends move on from where they stand now; the slots are the whole room's"""
    z = wing['z'] if wing else room['z']
    src_z = (wing.get('from') or z) if wing else z
    r0, r1 = room['rows']
    tiles, copies, module, caps, old, swept, cols, moved = {}, {}, set(), set(), set(), set(), [], {}
    for side in ('east', 'west'):
        s = room.get(side)
        n_mod = (wing.get(side) or {}).get('modules', 0) if wing else (s or {}).get('modules', 0)
        if not s or not n_mod:
            continue
        a, b = s['module']
        c0, c1 = s['cap']
        per = b - a + 1
        n = n_mod * per
        have = min((grown or {}).get(side, 0), n_mod) * per  # columns the map has grown already
        if side == 'east':
            new = list(range(c0, c0 + n))
            src = lambda x: a + (x - c0) % per
            shift, now = n, have
        else:
            new = list(range(c1, c1 - n, -1))  # from the stairs outward
            src = lambda x: b - (c1 - x) % per
            shift, now = -n, -have
        for col, x in enumerate(new):
            sx = src(x)
            for y in range(r0, r1 + 1):
                st = world.stack((sx, y, src_z))
                if st is None:
                    continue
                if world.house((sx, y, src_z)):
                    raise InstallError('room: the module tile %d,%d,%d belongs to a house' % (sx, y, src_z))
                items = [(i, {}) for i in st if i != portal]
                copies[(x, y, z)] = dict(ground=None, items=items, flags=world.flags((sx, y, src_z)))
                if col >= have:
                    tiles[(x, y, z)] = copies[(x, y, z)]
                    module.add((x, y, z))
            cols.append((side, x, sx))
        for x in range(c0, c1 + 1):
            for y in range(r0, r1 + 1):
                p = (x + now, y, z)  # where the end stands on the map
                st = world.stack(p)
                if st is None:
                    continue
                old.add(p)
                items = []
                for i in st:
                    attrs = {}
                    if i == portal and p in world.tele:
                        attrs['tele'] = world.tele[p]
                    items.append((i, attrs))
                q = (x + shift, y, z)
                tiles[q] = dict(ground=None, items=items, flags=world.flags(p))
                caps.add(q)
                moved[q] = p  # run() puts the old tile there byte for byte (keep_moved)
    if wing and wing.get('sweep'):
        swept = {p for p in tiles if world.has(p) and p not in old}
    # the slots: new columns whose source column has a teleport on the north teleport row
    tn, ts = room['teleportRows']
    slots = []
    for side, x, sx in cols:
        st = world.stack((sx, tn, src_z))
        has = (sx, tn, src_z) in portal_at if portal_at is not None else bool(st and portal in st)
        if not has:
            continue
        for row, cell, sign in ((tn, room['cellRows'][0], room['signRows'][0]), (ts, room['cellRows'][1], room['signRows'][1])):
            cells = []
            for cx in (x - 1, x + 1):
                t = copies.get((cx, cell, z))
                if t and not t['flags'] & 1 and len(t['items']) == 1:
                    cells.append((cx, cell, z))
            slots.append(dict(teleport=(x, row, z), sign=(x, sign, z), cells=cells, side=side))
    # along the corridor: west to east, the north teleport of a column before the south one (the bands ascend that way)
    slots.sort(key=lambda s: (s['teleport'][0], s['teleport'][1]))
    return dict(tiles=tiles, module=module, caps=caps, old=old, swept=swept, slots=slots, z=z, moved=moved)


def check_swept(map_path, swept, portal, items, log):
    """A wing may take the place of open ground (room_layout `sweep`): refused when one of those tiles holds anything
    but decoration - an action id, a unique id, a teleport, a sign, a container or an attribute we cannot write back."""
    import hall_order as H
    data = open(map_path, 'rb').read()
    ranges = tile_ranges(data, sorted(swept))
    sign, quest = items.get('sign'), set(items.get('questPortals') or ())
    for p in sorted(swept):
        s, e = ranges[p]
        try:
            t = H.parse_tile(data[s:e + 1], p)
        except H.HallError as ex:
            raise InstallError('room: a wing would replace a tile we cannot read back: %s' % ex)
        for iid, a in t['items']:
            if a.get('aid') or a.get('uid') or a.get('tele') or iid in (portal, sign) or iid in quest:
                raise InstallError('room: a wing would replace an action id, unique id, teleport or sign at %d,%d,%d '
                                   '(item %d); nothing written' % (p + (iid,)))
    log('room: %d tile(s) of open ground replaced by the wings hold only decoration' % len(swept))


def _split_node(raw):
    """(unescaped payload, [raw escaped bytes of each direct child node]) of one node's bytes (0xFE .. 0xFF)"""
    i, n, pay = 1, len(raw), bytearray()
    while i < n and raw[i] not in (0xFE, 0xFF):
        if raw[i] == 0xFD and i + 1 < n:
            pay.append(raw[i + 1])
            i += 2
        else:
            pay.append(raw[i])
            i += 1
    kids, depth, start = [], 0, 0
    while i < n:
        c = raw[i]
        if c == 0xFD:
            i += 2
            continue
        if c == 0xFE:
            if depth == 0:
                start = i
            depth += 1
        elif c == 0xFF:
            if depth == 0:
                break
            depth -= 1
            if depth == 0:
                kids.append(raw[start:i + 1])
        i += 1
    return bytes(pay), kids


def read_tile_lossless(raw, pos):
    """a map tile node (escaped bytes) as {'flags', 'ground', 'items': [(id, {'node': raw item node})]}: every item keeps
    its node bytes (any attribute, the things inside a container), so tile_nodes writes it back unchanged. Refused: a
    house tile, a tile attribute other than the flags and the ground, a child that is not an item (O512)"""
    pay, kids = _split_node(raw)
    if not pay or pay[0] != T_TILE:
        raise InstallError('%d,%d,%d is not a plain tile (a house tile?); cannot be moved byte for byte' % pos)
    k, flags, ground = 3, 0, None
    while k < len(pay):
        a = pay[k]
        if a == ATTR_TILE_FLAGS and k + 5 <= len(pay):
            flags = struct.unpack_from('<I', pay, k + 1)[0]
            k += 5
        elif a == ATTR_ITEM and k + 3 <= len(pay):
            ground = struct.unpack_from('<H', pay, k + 1)[0]
            k += 3
        else:
            raise InstallError('%d,%d,%d has a tile attribute (%d) we do not know; cannot be moved byte for byte' % (pos + (a,)))
    items = []
    for kid in kids:
        kp, _ = _split_node(kid)
        if len(kp) < 3 or kp[0] != 6:
            raise InstallError('%d,%d,%d holds a node that is not an item; cannot be moved byte for byte' % pos)
        items.append((struct.unpack_from('<H', kp, 1)[0], {'node': kid}))
    return dict(flags=flags, ground=ground, items=items)


def keep_moved(map_path, lays, log=print):
    """The end tiles of a growing room move (room_layout `moved`: new place -> old place). room_layout makes them from
    the item ids alone, which drops every attribute (an action id, a unique id, a text, a count, an attribute we do not
    know, the things in a container). Here each takes its old tile from the map byte for byte (O512). Refused when the
    old tile cannot be read that way."""
    src = {}
    for lay in lays:
        src.update(lay.get('moved') or {})
    if not src:
        return 0
    data = open(map_path, 'rb').read()
    ranges = tile_ranges(data, sorted(set(src.values())))
    for q, p in sorted(src.items()):
        s, e = ranges[p]
        t = read_tile_lossless(data[s:e + 1], p)
        for lay in lays:
            if q in lay['tiles']:
                lay['tiles'][q] = t
    log('room: %d end tile(s) moved with their items byte for byte' % len(src))
    return len(src)


def closed_ids(cfg):
    """the items a closed room's teleport tile changes (hall.closed): left out where the room's state is compared"""
    c = (cfg.get('hall') or {}).get('closed') or {}
    return ({c['wall']} if c.get('wall') else set()) | set(c.get('decor') or ())


def room_state(world, lay, portal=None, grounds=None, keep_edited=False):
    """'done' (grown already), 'todo' (can grow), or raises with the reason. A teleport on a copied tile (the hall
    order puts base hunts in the wings) does not count, nor a ground (grounds: their ids; the hall order puts ground
    under the ground floor's wings). keep_edited (the map is a map master, server/README.md "Map master"): a room whose
    copies mostly stand (at least half of the module's tiles as grown) is grown, the owner's hand edits stay."""
    if not lay['tiles']:
        return 'done'
    skip = {portal} | set(grounds or ())

    def bare(st):
        return None if st is None else [i for i in st if i not in skip]
    same = [p for p in lay['module'] if bare(world.stack(p)) == bare(stack_of(lay['tiles'][p]))]
    if len(same) == len(lay['module']):
        return 'done'  # the copies stand where the old ends were: grown (the ends were moved then)
    if keep_edited and 2 * len(same) >= len(lay['module']):
        return 'done'
    taken = [p for p in lay['tiles'] if world.has(p) and p not in lay['old'] and p not in lay.get('swept', ())]
    if taken:
        raise InstallError('room: %d target tile(s) are taken (first %d,%d,%d) and the room is not the one this '
                           'config grows from; nothing written' % ((len(taken),) + taken[0]))
    if not lay['old']:
        raise InstallError('room: no end (cap) tiles where the config says')
    for p in set(lay['old']) | set(lay.get('swept', ())):
        if world.house(p):
            raise InstallError('room: the tile %d,%d,%d belongs to a house; not replaced' % p)
    return 'todo'


def with_modules(room, wing, mods):
    """room and wing with `mods` ({side: modules}) alcove modules a side; a side not named has none"""
    room = dict(room)
    if wing:
        wing = dict(wing, **{side: {'modules': mods.get(side, 0)} for side in ('east', 'west')})
    else:
        for side in ('east', 'west'):
            if room.get(side):
                room[side] = dict(room[side], modules=mods.get(side, 0))
    return room, wing


def room_grow(world, room, portal, portal_at=None, wing=None, skip=(), keep_edited=False):
    """(layout, state) of a floor: the config's room_layout when the map has it or still has the base ends; a room
    grown before by fewer modules a side (the config raised `modules` since, 2026-10-25) grows on from the ends where
    they stand now (room_layout `grown`). Raises with room_state's reason when neither fits."""
    lay = room_layout(world, room, portal, portal_at, wing)
    refused = None
    try:
        st = room_state(world, lay, portal, skip, keep_edited)
        # a sweeping wing grown before reads as open lawn to sweep (its alcoves too, teleports and all): look for the
        # grown modules first (update of 2026-10-30: z 7 went from 8 to 9 modules a side)
        if st != 'todo' or not (wing or {}).get('sweep'):
            return lay, st
    except InstallError as e:
        refused = e
    grown = {}
    for side in ('east', 'west'):
        n = ((wing or {}).get(side) or {}).get('modules', 0) if wing else (room.get(side) or {}).get('modules', 0)
        for k in range(n - 1, 0, -1):
            r, w = with_modules(room, wing, {side: k})
            try:
                if room_state(world, room_layout(world, r, portal, portal_at, w), portal, skip, keep_edited) == 'done':
                    grown[side] = k
                    break
            except InstallError:
                pass
    if not grown:
        if refused is None:
            return lay, st
        raise refused
    lay = room_layout(world, room, portal, portal_at, wing, grown=grown)
    lay['grown'] = grown
    return lay, room_state(world, lay, portal, skip, keep_edited)


def top_monster(plan):
    """the plan's most frequent monster (by spawn count; ties by name)"""
    count = {}
    for s in plan.get('spawns', []):
        count[s['monster']] = count.get(s['monster'], 0) + s.get('count', 1)
    return sorted(count.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if count else None


def band_of(plans, pid):
    """the plan's level band (lo, hi); a plan without one sorts last"""
    lv = plans[pid][1].get('level') or [10 ** 9, 10 ** 9]
    return (int(lv[0]), int(lv[1]))


def plan_order(cfg, plans):
    """every plan that has a plan file, by level band ascending (floor, then ceiling, then id), each {id, monster, ...}:
    the config's entry gives the display monster, minLevel and a pinned `slot`; a plan the config does not list gets
    its most frequent monster (auto). The config's order does not count: a new hunt lands in its place by its band."""
    listed = {p['id']: dict(p) for p in cfg.get('plans', []) if p['id'] in plans}
    out = []
    for pid in sorted(plans, key=lambda pid: band_of(plans, pid) + (pid,)):
        out.append(listed.get(pid) or dict(id=pid, monster=top_monster(plans[pid][1]), auto=True))
    return out


def assign_slots(order, slots, placed):
    """{plan id: slot} for the placed plans, in `order` (pinned `slot` first)"""
    out, used = {}, set()
    plans = [p for p in order if p['id'] in placed]
    for p in plans:
        if p.get('slot'):
            k = p['slot'] - 1
            if not 0 <= k < len(slots) or k in used:
                raise InstallError('plan %s: slot %s is not free or does not exist (%d slots)' % (p['id'], p['slot'], len(slots)))
            out[p['id']] = slots[k]
            used.add(k)
    free = [k for k in range(len(slots)) if k not in used]
    for p in plans:
        if p['id'] in out:
            continue
        if not free:
            raise InstallError('the room has %d slots, too few for the %d plans: raise `modules` in the config'
                               % (len(slots), len(plans)))
        k = free.pop(0)
        out[p['id']] = slots[k]
        used.add(k)
    return out


# ------------------------------------------------------------------------------------------------ the areas
def area_state(world, pid, tiles, keep_edited=False, free=None):
    """'todo', 'done', or raises with the reason. keep_edited (the map is a map master): an area placed before whose
    tiles the owner changed by hand in the map editor (at least half of them still as the plan has them) is 'edited'
    and left as it is, so a second install over the master keeps the edits instead of refusing. Otherwise an area
    placed before whose plan changed since (every tile of the plan on the map, some different now: a new spawn list
    moves the decoration, which keeps off the spawn points) is 'update' and its tiles are written again; so is one placed
    by an earlier compile of another shape (O907: at least half of its tiles on the map as the plan has them, its new
    spots inside the area's extent on the map; area_leftovers clears what the earlier compile left). free
    (frame_free): an area whose only tiles on the map are another area's view frame is 'todo' (the frame tiles go)"""
    have = [p for p in tiles if world.has(p)]
    if not have:
        return 'todo'
    if free and len(have) < len(tiles) and all(free(p) for p in have):
        return 'todo'
    if keep_edited:
        same = sum(1 for p in have if world.stack(p) == stack_of(tiles[p]))
        if same == len(tiles):
            return 'done'
        if 2 * same >= len(tiles):
            return 'edited'
    if len(have) == len(tiles):
        diff = [p for p in tiles if world.stack(p) != stack_of(tiles[p])]
        if not diff:
            return 'done'
        if not keep_edited:
            return 'update'
        raise InstallError('%s: placed before, but %d tile(s) differ from the plan now (first %d,%d,%d): the plan changed; '
                           'restore the map from <map>.otbm.bak and install again (`touch <map>.otbm.restore` and install_all.py does it first)'
                           % ((pid, len(diff)) + diff[0]))
    if not keep_edited:
        # O907: placed by an earlier compile whose shape differs a little (O894 moved plateau lips: tiles on spots the
        # map has none). At least half of the plan's tiles on the map as the plan has them proves the earlier placement;
        # the new spots must lie inside the extent the area has on the map now (the box of its tiles there, on a floor
        # it has), so a plan that grew past its old area is still refused. run() writes the area again and clears what
        # the earlier compile left (area_leftovers).
        same = sum(1 for p in have if world.stack(p) == stack_of(tiles[p]))
        if 2 * same >= len(tiles):
            x0, x1 = min(p[0] for p in have), max(p[0] for p in have)
            y0, y1 = min(p[1] for p in have), max(p[1] for p in have)
            zs = {p[2] for p in have}
            out = [p for p in tiles if not world.has(p) and not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and p[2] in zs)]
            if not out:
                return 'update'
            raise InstallError('%s: placed before, but the plan grew past the area it has on the map (%d new tile(s) outside it, '
                               'first %d,%d,%d); move its origin, or restore the map from <map>.otbm.bak and install again '
                               '(`touch <map>.otbm.restore` and install_all.py does it first)' % ((pid, len(out)) + out[0]))
    raise InstallError('%s: %d of its %d tiles land on tiles the map has (first %d,%d,%d); move its origin, or, when the plan '
                       'changed size or shape since it was placed, restore the map from <map>.otbm.bak and install again '
                       '(`touch <map>.otbm.restore` and install_all.py does it first)' % ((pid, len(have), len(tiles)) + have[0]))


LEFTOVER_SHARE = 20  # O907: at most one tile in 20 of an area (at least LEFTOVER_MIN) cleared as an earlier compile's
LEFTOVER_MIN = 64    # leftover without a view frame tile coming back; more is not a reshaped plan but something else


def area_leftovers(world, tiles, origin, size, claimed):
    """O907: the map tiles an earlier compile of an area left that the plan has no more (a plateau lip moved, O894) and
    its old view frame inside its box: every map tile in the plan's box (origin and size, grown to hold every tile of the
    plan) on the floors its tiles use that is no tile of the plan and not `claimed` (another area's tiles, the room).
    A house tile there is refused: the box is the area's own"""
    if not tiles or not hasattr(world, 'rect'):
        return set()
    xs = [p[0] for p in tiles]
    ys = [p[1] for p in tiles]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    if origin and size:
        x0, y0 = min(x0, origin[0]), min(y0, origin[1])
        x1, y1 = max(x1, origin[0] + size[0] - 1), max(y1, origin[1] + size[1] - 1)
    out = set()
    for z in sorted({p[2] for p in tiles}):
        for p in world.rect(x0, y0, x1, y1, z):
            if p in tiles or p in claimed:
                continue
            if world.house(p):
                raise InstallError('a house tile at %d,%d,%d inside the box of a placed area; nothing written' % p)
            out.add(p)
    return out


# ------------------------------------------------------------------------------------------------ OTBM writing
def _esc(b):
    out = bytearray()
    for c in b:
        if c in (0xFD, 0xFE, 0xFF):
            out.append(0xFD)
        out.append(c)
    return bytes(out)


def tile_node_bytes(k, t):
    """the escaped bytes of the one tile node tile_nodes writes for tile t at k (no area node round it)"""
    p = bytes([T_TILE, k[0] & 0xFF, k[1] & 0xFF])
    if t.get('flags'):
        p += bytes([ATTR_TILE_FLAGS]) + struct.pack('<I', t['flags'])
    if t.get('ground'):
        p += bytes([ATTR_ITEM]) + struct.pack('<H', t['ground'])
    out = bytearray(b'\xFE' + _esc(p))
    for iid, attrs in t['items']:
        if attrs.get('node'):  # an item node kept as it was read (read_tile_lossless): every attribute and content
            out += attrs['node']
            continue
        q = bytes([6]) + struct.pack('<H', iid)
        if attrs.get('aid'):
            q += bytes([ATTR_ACTION]) + struct.pack('<H', attrs['aid'])
        if attrs.get('uid'):
            q += bytes([5]) + struct.pack('<H', attrs['uid'])
        if attrs.get('tele'):
            q += bytes([ATTR_TELE]) + struct.pack('<HHB', *attrs['tele'])
        if attrs.get('raw'):  # other attributes kept as read (a sign's text, a count)
            q += attrs['raw']
        kids = b''.join(b'\xFE' + _esc(bytes([6]) + struct.pack('<H', k)) + b'\xFF' for k in attrs.get('kids', ()))
        out += b'\xFE' + _esc(q) + kids + b'\xFF'  # kids: item ids of the things inside a container
    out += b'\xFF'
    return bytes(out)


def tile_nodes(tiles):
    """the escaped bytes of tile area nodes holding these tiles (ground inline when given, items as nodes)"""
    out = bytearray()
    keys = sorted(tiles, key=lambda t: (t[2], t[1] & 0xFF00, t[0] & 0xFF00, t[1], t[0]))
    cur = None
    for k in keys:
        t = tiles[k]
        akey = (k[0] & 0xFF00, k[1] & 0xFF00, k[2])
        if akey != cur:
            if cur is not None:
                out += b'\xFF'
            cur = akey
            out += b'\xFE' + _esc(bytes([T_AREA]) + struct.pack('<HHB', *akey))
        out += tile_node_bytes(k, t)
    if cur is not None:
        out += b'\xFF'
    return bytes(out)


def _unesc_head(data, i, n):
    """the first n unescaped payload bytes from offset i"""
    out = bytearray()
    while len(out) < n and i < len(data):
        c = data[i]
        if c == 0xFD:
            out.append(data[i + 1])
            i += 2
        elif c in (0xFE, 0xFF):
            break
        else:
            out.append(c)
            i += 1
    return bytes(out)


def tile_ranges(data, positions, houses=None, missing=None):
    """{pos: (start, end)} raw offsets (FE .. FF inclusive) of the tile nodes at these positions. A house tile is
    refused, or, with `houses` (a set), put there and left out; a position without a tile is refused, or, with
    `missing` (a set), put there."""
    import numpy as np
    import area_plan_place as PL
    want = set(positions)
    if not want:
        return {}
    bases = {(x & 0xFF00, y & 0xFF00, z) for x, y, z in want}
    a = np.frombuffer(data, np.uint8)
    mk, is_start, depth = PL._markers(a)
    areas = np.flatnonzero(is_start & (depth == 3))
    out = {}
    for k in areas:
        off = int(mk[k])
        if a[off + 1] != T_AREA:
            continue
        head = _unesc_head(data, off + 2, 5)
        if len(head) < 5 or struct.unpack('<HHB', head) not in bases:
            continue
        bx, by, bz = struct.unpack('<HHB', head)
        j = k + 1
        while j < len(mk) and depth[j] >= 3:
            if is_start[j] and depth[j] == 4:
                s = int(mk[j])
                kind = a[s + 1]
                h = _unesc_head(data, s + 2, 2)
                pos = (bx + h[0], by + h[1], bz)
                e = j + 1
                while not (not is_start[e] and depth[e] == 3):
                    e += 1
                if pos in want:
                    if kind == T_HOUSETILE:
                        if houses is None:
                            raise InstallError('the tile %d,%d,%d is a house tile; not replaced' % pos)
                        houses.add(pos)
                    else:
                        out[pos] = (s, int(mk[e]))
                j = e + 1
            else:
                j += 1
    gone = want - set(out) - (houses or set())
    if gone and missing is not None:
        missing |= gone
    elif gone:
        raise InstallError('%d tile(s) to replace were not found in the map file (first %s)' % (len(gone), sorted(gone)[0]))
    return out


def write_map(world_path, out_path, remove, new_tiles, log=None):
    """the world with the tiles at `remove` cut out and `new_tiles` added (before the towns node)"""
    import area_plan_place as PL
    data = open(world_path, 'rb').read()
    if data[:2] == b'\x1f\x8b':
        raise InstallError('the world map is compressed; unpack it first')
    cuts = sorted(tile_ranges(data, remove).values())
    k = PL.insertion_point(data)
    for s, e in cuts:
        if s <= k <= e:
            raise InstallError('internal: the insertion point is inside a removed tile')
    with open(out_path, 'wb') as f:
        pos = 0
        pieces = cuts + [(k, k - 1)]
        pieces.sort()
        for s, e in pieces:
            f.write(data[pos:s])
            if e < s:  # the insertion point
                f.write(tile_nodes(new_tiles))
                pos = s
            else:
                pos = e + 1
        f.write(data[pos:])
    guard_map(world_path, out_path, remove, new_tiles, log=log)
    return len(cuts)


def guard_map(old_path, new_path, remove, new_tiles, log=None, **kw):
    """The splice guard (map_write_guard.py, O512): the new map is the old one with exactly the tiles of `remove` cut out
    and `new_tiles` put in, and nothing else different. Raises InstallError when it is not; the caller then does not
    replace the map, and the new file stays for inspection. kw: allow_nodes, allow_content, text_only (see the guard)."""
    import map_write_guard as G
    gone, new = set(map(tuple, remove)), set(map(tuple, new_tiles))
    G.verify(InstallError, old_path, new_path, log=log, add=new - gone, change=new & gone, remove=gone - new,
             expect={tuple(p): tile_node_bytes(p, t) for p, t in new_tiles.items()}, **kw)


# ------------------------------------------------------------------------------------------------ spawns
SPAWN_RE = re.compile(r'\t<spawn\b[^>]*>.*?</spawn>\n', re.S)


def spawn_center(block):
    m = re.search(r'centerx="(\d+)" centery="(\d+)" centerz="(\d+)"', block)
    return tuple(int(v) for v in m.groups()) if m else None


def spawn_cells(block):
    """the tiles the creatures of a spawn block stand on (centre + each x / y offset, its own z)"""
    c = spawn_center(block)
    if not c:
        return []
    return [(c[0] + int(x), c[1] + int(y), int(z)) for x, y, z in
            re.findall(r'<(?:monster|npc)\b[^>]*?\bx="(-?\d+)" y="(-?\d+)" z="(\d+)"', block)]


def spawned_tiles(text):
    """every tile a spawn block of the spawn file stands a creature on"""
    return {c for b in SPAWN_RE.findall(text) for c in spawn_cells(b)}


def display_facing(cell, mid):
    """the spawn direction of a display cell (O713): toward its teleport and the corridor, south (2) for a cell
    north of the corridor's middle row `mid` (twice the row), else north (0); south when `mid` is unknown. The same
    rule as hunt_teleports_core.lua H.displayFacing: the spawn file's default is north, which turned every north
    cell's monster away from the player."""
    if mid is None:
        return 2
    return 2 if cell[1] * 2 < mid else 0


PLACE_MARK = '\0blocks\0'  # no spawn file holds a NUL


def update_spawns(text, plan_blocks, displays, spawntime, takeover=(), mid=None):
    """the spawn file with the plans' blocks (once each) and exactly the wanted display blocks; returns (text, notes).
    displays: {id: (monster, cells[, spawntime])}; takeover: display cells of the hall order whose unmarked blocks (the
    base server's own display monsters) are replaced too"""
    notes = []
    blocks = SPAWN_RE.findall(text)
    want, times = {}, {}
    for pid, d in displays.items():
        monster, cells = d[0], d[1]
        for c in cells:
            want[c] = (pid, monster)
            times[c] = d[2] if len(d) > 2 and d[2] else spawntime
    takeover = set(takeover)
    for b in blocks:
        # a base display block may stand its monster off its centre (centre in the corridor, monster in the cell)
        cells = spawn_cells(b)
        on_cell = spawn_center(b) in takeover or (cells and all(c in takeover for c in cells))
        if 'chaoshunt=' not in b and 'chaoscontent=' not in b and on_cell:
            text = text.replace(b, '', 1)
            notes.append('base display spawn at %s taken over by the hall order' % (spawn_center(b),))
    # display blocks no longer wanted (slot moved, plan dropped) go
    for b in blocks:
        m = re.search(r'chaoshunt="([^"]+)"', b)
        if m and want.get(spawn_center(b), (None,))[0] != m.group(1):
            text = text.replace(b, '', 1)
            notes.append('display spawn of %s at %s removed' % (m.group(1), spawn_center(b)))
    centers = {}
    for b in SPAWN_RE.findall(text):
        c = spawn_center(b)
        if c:
            centers.setdefault(c, []).append(b)
        for cell in spawn_cells(b):
            if cell != c and b not in centers.get(cell, []):
                centers.setdefault(cell, []).append(b)
    add = []
    for c in sorted(want):
        pid, monster = want[c]
        have = [b for b in centers.get(c, []) if 'chaoshunt="%s"' % pid in b]
        if have:
            if ('name="%s"' % monster in have[0] and 'spawntime="%d"' % times[c] in have[0]
                    and 'direction="%d"' % display_facing(c, mid) in have[0]):
                continue
            text = text.replace(have[0], '', 1)
        elif centers.get(c):
            notes.append('display cell %s already has a spawn (not ours); skipped' % (c,))
            continue
        add.append('\t<spawn centerx="%d" centery="%d" centerz="%d" radius="1" chaoshunt="%s">\n'
                   '\t\t<monster name="%s" x="0" y="0" z="%d" spawntime="%d" direction="%d" />\n\t</spawn>\n'
                   % (c[0], c[1], c[2], pid, monster, c[2], times[c], display_facing(c, mid)))
    if add:
        notes.append('%d display spawn(s) added' % len(add))
    existing_by_tag = {}
    for b in SPAWN_RE.findall(text):
        tm = re.search(r'chaoscontent="([^"]+)"', b)
        if tm:
            existing_by_tag.setdefault(tm.group(1), []).append(b)
    for pid, xml in plan_blocks:
        tag = 'chaoscontent="%s"' % pid
        wanted = [re.sub(r'^(\t<spawn\b[^>]*?)>', r'\1 %s>' % tag, b, count=1) for b in SPAWN_RE.findall(xml)]
        have = existing_by_tag.get(pid, [])
        if have:
            if sorted(have) == sorted(wanted):
                continue
            # the plan's spawn list changed since it was placed, or a later step renamed monsters in it (apexhunts and
            # its kind): its blocks are written again where they stood. At the end of the file they would jump over the
            # blocks of later steps, and every second install would change the file (B6)
            text = text.replace(have[0], PLACE_MARK, 1)
            for b in have[1:]:
                text = text.replace(b, '', 1)
            text = text.replace(PLACE_MARK, ''.join(wanted), 1)
            notes.append('%s: %d spawn block(s) replaced by %d' % (pid, len(have), len(wanted)))
            continue
        elif wanted:
            notes.append('%s: %d spawn block(s) added' % (pid, len(wanted)))
        add.extend(wanted)  # none: an area without monsters (the Memorial's plaza)
    if add:
        cut = text.rfind('</spawns>')
        if cut < 0:
            raise InstallError('the spawn file has no </spawns>')
        text = text[:cut] + ''.join(add) + text[cut:]
    return text, notes


# ------------------------------------------------------------------------------------------------ places file
def places_lua(back, entries, base=None, floors=None, hall=False, quests=None):
    def q(s):
        return 'nil' if s is None else '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')

    def pos(p):
        if isinstance(p, dict):
            p = (p['x'], p['y'], p['z'])
        return '{x = %d, y = %d, z = %d}' % tuple(p) if p else 'nil'
    lines = ['-- Written by server/tools/install_content_areas.py; do not edit (run the install again).',
             '-- The placed content hunts and their teleports (data/scripts/chaos/hunt_teleports.lua).',
             'return {', '\tback = %s,' % pos(back), '\tplaces = {']
    for e in entries:
        # front: the tile in front of the teleport, where the hunt's exit portal sends players back to
        lines.append('\t\t{id = "%s", name = %s, level = {%d, %d}, teleport = %s, sign = %s, arrival = %s, exit = %s, '
                     'monster = %s%s},' % (e['id'], q(e['name']), e['level'][0], e['level'][1], pos(e['teleport']),
                                           pos(e['sign']), pos(e['arrival']), pos(e['exit']), q(e.get('monster')),
                                           ', front = %s' % pos(e['front']) if e.get('front') else ''))
    lines.append('\t},')
    if base is not None:
        # the base server's hunt teleports of the hall (hall_hunts.csv): the map's teleport leads there; the script
        # writes the sign and floats the label
        lines.append('\thall = %s,' % ('true' if hall else 'false'))
        lines.append('\tbase = {')
        for e in base:
            lines.append('\t\t{id = "%s", name = %s, level = {%d, %d}, teleport = %s, sign = %s, dest = %s},'
                         % (e['id'], q(e['name']), e['level'][0], e['level'][1], pos(e['teleport']), pos(e['sign']),
                            pos(e['dest'])))
        lines.append('\t},')
        lines.append('\tfloors = {')
        for f in floors or []:  # level {lo, 0}: no upper limit (the top floor)
            lines.append('\t\t{z = %d, level = {%d, %d}},' % (f['z'], f['level'][0], f['level'][1]))
        lines.append('\t},')
        if quests:
            # the quest hall (hall_quests.py): where its "Quests" label floats (over its corridor and where the plaza's
            # aisle meets its connector) and how many alcoves it has
            lines.append('\tquests = {label = %s,%s count = %d},' % (
                pos(quests['label']), ' entrance = %s,' % pos(quests['entrance']) if quests.get('entrance') else '',
                quests['count']))
    lines += ['}', '']
    return '\n'.join(lines)


# ------------------------------------------------------------------------------------------------ run
def spawn_path(map_path):
    p = map_path[:-5] + '-spawn.xml'
    return p if os.path.isfile(p) else None


def fixed_plans(dirs, hunts, log=print):
    """the plans of the fixed-area folders: {id: (path, plan)}; a plan without an origin is left out (logged)"""
    out = {}
    for d in dirs or ():
        if not os.path.isdir(d):
            continue
        for pid, (path, plan) in plan_files(d).items():
            if pid in hunts or pid in out:
                raise InstallError('plan id %s is in two plan folders' % pid)
            if not isinstance(plan.get('origin'), dict):
                log('%s: no origin in %s; not placed' % (pid, os.path.basename(path)))
                continue
            out[pid] = (path, plan)
    return out


def hall_layout(world, cfg, rows, lay_slots, order, plans, placed, hall_on, log, monsters=None, known=()):
    """the hall order (hall_order.py): every hunt slot of the hall (the base teleports' places, the quest alcoves'
    places and the wings'), the base hunts of `rows` (hall_hunts.csv) and the placed content hunts, assigned by
    floor and band (hall_on) or as the base server had them (the content hunts in the wings as before; the quests
    stay in their alcoves). monsters: {lower name: file} of the server's monsters (hall_order.monster_files) to check
    the display monsters against, None: not checked. known: the tiles a spawn of the map stands a monster on (display
    cells the stack test alone would miss: hall_order.display_cells). Returns {'assign': {id: slot}, 'portal': {pos: dest or None},
    'displays': {id: (monster, cells, spawntime)}, 'takeover': cells, 'base': [...], 'floors': [...], 'slots': [...],
    'quests': rows}"""
    import hall_order as H
    room, hall = cfg['room'], cfg['hall']
    all_rows = rows
    quests = H.quests_of(rows) if hall_on else []  # a quest alcove is a hunt slot once its quest has moved
    rows = H.hunts_of(rows)  # a `not a hunt` row keeps its teleport where it stands, untouched
    counter = cfg['items'].get('counter')
    slots = H.share_cells(H.hall_slots(world, room, cfg['items']['sign'], rows, lay_slots, quests, known,
                                       hall.get('endRow'), counter), hall)
    mons = {p['id']: p for p in order}
    ours = [dict(id=pid, lo=int(plans[pid][1]['level'][0]), hi=int(plans[pid][1]['level'][1]), level=None) for pid in placed]
    hunts = [dict(id=r['id'], lo=r['lo'], hi=r['hi'], level=r['level']) for r in rows] + ours
    if hall_on:
        assign = H.assign(hunts, slots, hall)
        ordered = assign
    else:
        assign = H.original(rows, slots)
        wing = [s for s in slots if s['base'] is None]
        wing.sort(key=lambda s: (s['teleport'][0], s['teleport'][1]))
        assign.update(assign_slots(order, wing, set(placed)))
        # where the order puts each hunt: a way back that leads there goes back to the old place
        try:
            ordered = H.assign(hunts, H.share_cells(H.hall_slots(world, room, cfg['items']['sign'], rows, lay_slots,
                                                                  H.quests_of(all_rows), known, hall.get('endRow'),
                                                                  counter),
                                                    hall), hall)
        except H.HallError:
            ordered = {}
    by_row = {r['id']: r for r in rows}
    portal = {}
    for s in slots:
        portal[s['teleport']] = None
    for hid, s in assign.items():
        r = by_row.get(hid)
        if r:
            portal[s['teleport']] = (r['dest_x'], r['dest_y'], r['dest_z'])
    displays = {}
    for hid, s in assign.items():
        if hid in by_row:
            # the room shows the monster its sign and label name (H.room_monster), checked against the server's
            # monsters when they can be read: an unknown one is left out (no spawn errors), one that turns invisible
            # is named in the log (it would show nothing)
            m = H.room_monster(by_row[hid])
            f = monsters.get(m.lower()) if monsters else None
            if monsters and not f:
                log('hall: WARNING: %s: no monster named %s on this server: no display monster (fix hall_hunts.csv)' % (hid, m))
            elif m:
                if f and H.is_invisible(f):
                    log('hall: WARNING: %s: %s turns invisible: its room shows nothing (choose another in hall_hunts.csv)' % (hid, m))
                displays[hid] = (m, s['cells'], by_row[hid]['spawntime'])
        else:
            p = mons.get(hid) or {}
            if p.get('monster') and p.get('display', True):
                m = p['monster']
                f = monsters.get(m.lower()) if monsters else None
                if monsters and not f:
                    # the same check as for the base hunts: a name the server has no monster for spawns nothing
                    # ("Couldn't spawn monster" at every start, an empty cell in the showcase)
                    log('hall: WARNING: %s: no monster named %s on this server: no display monster (fix hunt_teleports_config.lua)' % (hid, m))
                    continue
                if f and H.is_invisible(f):
                    log('hall: WARNING: %s: %s turns invisible: its room shows nothing (choose another in hunt_teleports_config.lua)' % (hid, m))
                displays[hid] = (m, s['cells'], cfg.get('displaySpawntime', 120))
    # the PZ tiles a base spawn stands a display monster on are taken over too: their blocks go (H.pz_cells)
    takeover = {c for s in slots for c in s['cells']} | {c for s in slots for c in s.get('pz') or ()}
    # a hunt whose slot has no display cell (or no display monster) shows nothing in the hall: said loudly, once per
    # hunt (beta 2026-10-22/23: "Wyrmspine Hollows showcase empty"); install_all.py lifts these lines into its warnings
    nodisplay = []
    for hid, s in sorted(assign.items(), key=lambda kv: H.slot_key(hall, kv[1]['teleport'])):
        if hid not in by_row and (hid not in mons or not mons[hid].get('display', True)):
            continue  # not ours to show (a quest alcove, a plan with `display = false`)
        if not s['cells']:
            nodisplay.append(hid)
            log('hall: WARNING: %s: its slot %d,%d,%d has no display cell: the room shows no monster' % ((hid,) + tuple(s['teleport'])))
        elif hid not in displays:
            nodisplay.append(hid)
            log('hall: WARNING: %s: no display monster for its slot %d,%d,%d' % ((hid,) + tuple(s['teleport'])))
    base = []
    for hid, s in sorted(assign.items(), key=lambda kv: H.slot_key(hall, kv[1]['teleport'])):
        r = by_row.get(hid)
        if r:
            base.append(dict(id=hid, name=H.room_monster(r), level=(r['lo'], r['hi']), teleport=s['teleport'], sign=s['sign'],
                             dest=(r['dest_x'], r['dest_y'], r['dest_z'])))
    floors = H.floor_bands(assign, hunts, hall)
    if hall_on:
        bad = H.check_ascending(assign, hunts, hall)
        if bad:
            raise InstallError('hall order: not ascending: %s' % bad[0])
        for f in floors:
            on = sum(1 for s in assign.values() if s['teleport'][2] == f['z'])
            log('hall: floor %d (levels %s): %d hunts on %d slots' % (
                f['z'], H.floor_range_text(hall, f['z']), on, sum(1 for s in slots if s['teleport'][2] == f['z'])))
    log('hall: %d hunts on %d slots (%s)' % (len(assign), len(slots), 'by floor and level' if hall_on else 'as the base server had them'))
    return dict(assign=assign, portal=portal, displays=displays, takeover=takeover, nodisplay=nodisplay, base=base, floors=floors, slots=slots,
                quests=quests, ordered=ordered)


def close_slot(tile, closed, portal):
    """an unused room's teleport tile: no teleport, no ring or sparkle (`closed.decor`), the wall (`closed.wall`) on"""
    drop = {portal} | set(closed.get('decor') or ())
    items = [(i, a) for i, a in tile['items'] if i not in drop and not a.get('tele')]
    if not any(i == closed['wall'] for i, _a in items):
        items.append((closed['wall'], {}))
    return dict(flags=tile['flags'], ground=tile['ground'], items=items)


def open_slot(tile, closed, grounds=None):
    """a closed room's teleport tile opened again: the wall off, the ring and sparkle back after the ground; a tile
    without our wall is left as it is"""
    if not any(i == closed['wall'] for i, _a in tile['items']):
        return tile
    items = [(i, a) for i, a in tile['items'] if i != closed['wall']]
    at = 1 if (not tile['ground'] and items and (grounds is None or items[0][0] in grounds)) else 0
    for k, i in enumerate(closed.get('decor') or ()):
        items.insert(at + k, (i, {}))
    return dict(flags=tile['flags'], ground=tile['ground'], items=items)


def plan_prev_cleanup(ed, qlay, map_path, pcfg, log, moved=False):
    """{pos: tile}: the quest hall of an earlier placement (hall.quests.previous: over the pond east of the plaza,
    joined to its aisle by a corridor) taken away once its quests have moved: each of its tiles as the map had it before
    the first content install (<map>.otbm.bak, written then); a tile the backup does not have, or every tile when there
    is no backup and the quests were found there (moved), the pond's water (`fill`), so nothing of the old hall stays.
    A second run changes nothing."""
    import hall_order as H
    bak = map_path + '.bak'
    base = {}
    if os.path.isfile(bak):
        data = open(bak, 'rb').read()
        houses, missing = set(), set()
        for p, (s0, e0) in tile_ranges(data, qlay['prev'], houses=houses, missing=missing).items():
            try:
                base[p] = H.parse_tile(data[s0:e0 + 1], p)
            except H.HallError:
                continue
        # a backup written after the earlier hall was built (it holds a quest teleport there) is no use
        dests = {tuple(a['dest']) for a in qlay['alcoves']}
        if any(at.get('tele') and tuple(at['tele']) in dests for t in base.values() for _i, at in t['items']):
            log('quests: %s holds the earlier quest hall; not used' % os.path.basename(bak))
            base, bak_ok = {}, False
        else:
            bak_ok = True
    else:
        bak_ok = False
    writes = {}
    fill = pcfg.get('fill')
    for p in qlay['prev']:
        if ed.is_bad(p):
            continue
        t = ed.get(p) if ed.has(p) else None
        want = base.get(p)
        if want is None:
            # a tile the backup does not have (unmapped before the earlier hall), or no backup and the quests were there
            if t is None or not fill or not (bak_ok or moved):
                continue
            want = dict(flags=0, ground=fill, items=[])
        if t != want:
            writes[p] = want
    if writes:
        log('quests: the earlier quest hall taken away: %d tile(s), %s' % (
            len(writes), 'as before the first install (%s)' % os.path.basename(bak) if base else 'made water'))
    return writes


def wing_box(lay, room):
    """every position of a grown floor's wings and moved ends: the columns of the copies and of the old and new ends,
    the room's rows (`rows`), on the wing's floor"""
    ps = list(lay['tiles']) + list(lay['old'])
    if not ps:
        return set()
    z = ps[0][2]
    xs = {p[0] for p in ps}
    r0, r1 = room['rows']
    return {(x, y, z) for x in xs for y in range(r0, r1 + 1)}


def plan_ground(ed, world, box, grounds, room, gone=frozenset()):
    """{pos: tile}: ground under every tile of `box` (the ground floor's wings) that has none, and a ground tile where
    there is no tile at all. The wings of the ground floor are copies of floor 6, whose outer walls stand on no ground
    (floor 6 shows the floor below there); on the ground floor that is a black, unmapped square under the wall, and an
    old end tile with no copy over it was cut and left nothing (beta 2026-10-20: "many black squares in the teleport
    room"). The ground comes from the nearest tile of the same column outwards (the lawn outside the outer walls),
    then of the same row, then of the column inwards; flags from that tile for a new one. gone: the tiles this run cuts
    from the map without a new one there (the old ends where the copy has no tile). A second run finds every tile with
    its ground and changes nothing."""
    r0, r1 = room['rows']
    mid = (room['teleportRows'][0] + room['teleportRows'][1]) // 2

    def ground_of(q):
        if q in gone and q not in ed.cur:
            return None
        if not (q in ed.cur or q in ed.new or q in ed.orig):
            st = world.stack(q) if world.has(q) else None
            return (st[0], world.flags(q)) if st and st[0] in grounds else None
        t = ed.get(q)
        if t is None:
            return None
        if t['ground']:
            return t['ground'], t['flags']
        if t['items'] and t['items'][0][0] in grounds:
            return t['items'][0][0], t['flags']
        return None

    writes = {}
    for p in sorted(box):
        if ed.is_bad(p):
            continue
        t = None if (p in gone and p not in ed.cur) else (ed.get(p) if ed.has(p) else None)
        if t is not None and ground_of(p):
            continue
        x, y, z = p
        up = [(x, yy, z) for yy in range(y - 1, r0 - 2, -1)]
        down = [(x, yy, z) for yy in range(y + 1, r1 + 2)]
        row = [(x + s * k, y, z) for k in range(1, 5) for s in (1, -1)]
        order = up + row + down if y <= mid else down + row + up
        g = None
        for q in order:
            g = ground_of(q)
            if g:
                break
        if not g:
            continue
        if t is None:
            writes[p] = dict(flags=g[1], ground=g[0], items=[])
        else:
            writes[p] = dict(flags=t['flags'], ground=g[0], items=list(t['items']))
    return writes


def hall_edit(world, map_path, cfg, rows, hl, hall_on, new_tiles, log, wing_lays=(), grounds=None, gone=frozenset(), ways=None):
    """The hall order's changes to existing tiles, through one reading of them (hall_quests.TileEditor): the quest
    alcoves moved to the quest hall (or back), the reward chests of the plaza taken away, the hunt teleports of every
    slot (the slot's hunt, or none), the signs of unused slots blank, the way back from every hunt and quest leading in
    front of the teleport it has now, and ground under the ground floor's wings (grounds: the ground item ids of
    items.otb; None leaves that out; gone: the map tiles the room's growth cuts without a new tile there; ways: the base
    server's own ways back, hall_order.read_ways).
    Returns ({pos: tile} to write - the map's own tiles that differ now, and the quest layout or None)."""
    import hall_order as H
    import hall_quests as Q
    room, hall, portal, sign = cfg['room'], cfg['hall'], cfg['items']['portal'], cfg['items']['sign']
    qcfg = hall.get('quests')
    qrows = H.quests_of(rows)
    qlay = Q.layout(qcfg, room, qrows) if (qcfg and qrows) else None
    models = Q.model_cells(qcfg, room) if qlay else None
    ed = Q.TileEditor(world, map_path, new_tiles)
    ed.need(*hl['portal'])
    used = {s['teleport'] for s in hl['assign'].values()}
    # a display cell that is still a counter tile (the spare cell behind a teleport whose neighbour has the shared cell
    # beside it, hall_order.spare_cell) is opened: the counter item comes off, so a monster can stand there
    counter = cfg['items'].get('counter')
    opened = []
    if counter and hall_on:
        for s in hl['slots']:
            if tuple(s['teleport']) in used:
                opened += [tuple(c) for c in s['cells'] if c[0] == s['teleport'][0] and counter in (world.stack(tuple(c)) or ())]
        ed.need(*opened)
    for s in hl['slots']:
        if s['sign']:
            ed.need(tuple(s['sign']))
    chests, template_at = [], None
    if qlay:
        ed.need(*Q.need_positions(qlay, models))
        for c in qcfg.get('chests') or []:
            c = dict(c, z=qcfg['z'])
            chests.append(c)
            ed.need(*[(c['x'], y, c['z']) for y in range(c['rows'][0], c['rows'][1] + 1)])
        tn, ts = room['teleportRows']
        template_at = [(qrows[0]['x'], y, qrows[0]['z']) for y in (tn + 1, (tn + ts) // 2, ts - 1)]  # the corridor's 3 rows
        ed.need(*template_at)
    # the ways back: every teleport outside the hall that leads in front of one of its teleports, to the tile in front
    # of the one its hunt or quest has now (the hall order moves them; before, only the quests' ways back near their
    # destination were rewritten, so a hunt's way back led in front of another hunt's teleport, often on another floor)
    owners = []
    for r in rows:
        if r['x'] is None or r['kind'] == H.KIND_QUEST:
            continue
        old = (r['x'], r['y'], r['z'])
        s = hl['assign'].get(r['id'])
        new = tuple(s['teleport']) if s else old
        o = (hl.get('ordered') or {}).get(r['id'])
        ordered = tuple(o['teleport']) if o else new
        owners.append(dict(id=r['id'], dest=(r['dest_x'], r['dest_y'], r['dest_z']),
                           fronts=(H.front_of(room, old), H.front_of(room, ordered)), want=H.front_of(room, new)))
    for a in (qlay['alcoves'] if qlay else []):
        owners.append(dict(id=a['id'], dest=a['dest'],
                           fronts=(a['front_old'], a['front_new']) + ((a['front_prev'],) if a.get('front_prev') else ()),
                           want=a['front_new'] if hall_on else a['front_old']))
    r0, r1 = room['rows']
    quest_spots = set(qlay['rect']) | set(qlay['endwall']) | set(qlay['prev']) if qlay else set()

    def in_hall(p):
        return (p[2] in hall['floors'] and hall['x'][0] <= p[0] <= hall['x'][1] and r0 <= p[1] <= r1) or p in quest_spots
    places = [tuple(s['teleport']) for s in hl['slots'] if s.get('teleport')]
    places += [(r['x'], r['y'], r['z']) for r in rows if r['x'] is not None and r['kind'] != H.KIND_QUEST]
    fronts = {H.front_of(room, p): p for p in places}
    for a in (qlay['alcoves'] if qlay else []):
        for k in ('old', 'new', 'prev'):
            if a.get(k):
                fronts.setdefault(tuple(a['front_' + k]), tuple(a[k]))
    found = Q.ways_back(world.tele, owners, in_hall, fronts=fronts, listed=ways)
    ed.need(*[p for p, _d, _o in found], optional=True)
    # ground under the ground floor's wings
    box = set()
    if grounds is not None:
        for lay in wing_lays:
            box |= wing_box(lay, room)
        ed.need(*box, optional=True)
        ed.need(*{(x, y, z) for x, _y, z in box for y in (r0 - 1, r1 + 1)}, optional=True)
    try:
        ed.load()
        if qlay:
            template = [ed.get(p) for p in template_at]
            if None in template:
                raise Q.QuestError('no corridor tile at %s' % (template_at,))
            if hall_on:
                w, notes = Q.plan_chests(ed, chests)
                for p, t in w.items():
                    ed.set(p, t)
                for n in notes:
                    log('quests: ' + n)
            names = {r['id']: r['name'] for r in qrows}
            moved = any(v == 'moved' for v in Q.state(ed, qlay).values())
            w, notes = Q.plan_move(ed, qlay, room, portal, sign, template, forward=hall_on, models=models,
                                   items=qcfg.get('portalItems') or {}, names=names, grounds=grounds,
                                   log=lambda s: log('quests: ' + s))
            for p, t in w.items():
                ed.set(p, t)
            for n in notes:
                log('quests: ' + n)
            if hall_on and qlay.get('corridor_rows'):
                bad = Q.audit(ed, qlay, grounds)
                if bad:
                    raise Q.QuestError('the quest hall is not clean: ' + '; '.join(bad[:5]))
            if qlay['prev'] and hall_on:
                w = plan_prev_cleanup(ed, qlay, map_path, qcfg['previous'], log, moved)
                for p, t in w.items():
                    ed.set(p, t)
        for p, dest in hl['portal'].items():
            t = ed.get(p)
            if t is None:
                raise Q.QuestError('no tile at %d,%d,%d for a hunt teleport' % p)
            ed.set(p, H.with_portal(t, portal, dest, grounds))
        for c in opened:
            t = ed.get(c)
            if t is not None:
                ed.set(c, dict(flags=t['flags'], ground=t['ground'], items=[(i, a) for i, a in t['items'] if i != counter]))
        if opened:
            log('hall: %d display cell(s) opened: the counter behind the teleport taken off (first %d,%d,%d)' % ((len(opened),) + opened[0]))
        if hall_on:
            for s in hl['slots']:
                if s['teleport'] not in used and s['sign']:
                    t = ed.get(tuple(s['sign']))
                    if t is not None:
                        ed.set(tuple(s['sign']), Q.blank_sign(t, sign))
        # the rooms no hunt takes are closed: a wall on the teleport tile, its ring and sparkle off (beta 2026-10-20:
        # "many unused spawns", a stretch of rooms with a dead teleport ring and no label); a room a hunt takes again
        # (a new hunt, --remove-hall) is opened: the wall off, the ring and sparkle back
        closed = hall.get('closed')
        if closed:
            n_closed = 0
            for s in hl['slots']:
                p = tuple(s['teleport'])
                t = ed.get(p)
                if t is None:
                    continue
                shut = hall_on and p not in used
                nt = close_slot(t, closed, portal) if shut else open_slot(t, closed, grounds)
                n_closed += shut
                if nt != t:
                    ed.set(p, nt)
            log('hall: %d room(s) without a hunt closed' % n_closed)
        w = Q.plan_ways_back(ed, found)
        for p, t in w.items():
            ed.set(p, t)
        if found:
            log('hall: %d way(s) back from the hunts and quests, %d rewritten to lead in front of their teleport' % (
                len(found), len(w)))
        skipped = [p for p, _d, _o in found if ed.is_bad(p)]
        if skipped:
            log('hall: %d way(s) back on a tile that cannot be rewritten, left (first %d,%d,%d)' % ((len(skipped),) + skipped[0]))
        if box:
            w = plan_ground(ed, world, box, grounds, room, gone)
            for p, t in w.items():
                ed.set(p, t)
            if w:
                log('room: ground under %d tile(s) of the ground floor\'s wings' % len(w))
    except (Q.QuestError, H.HallError) as e:
        raise InstallError(str(e))
    return ed.changed(), qlay


def run(data_dir, dry=False, only=None, room_on=True, plans_dir=PLANS_DIR, config=CONFIG, map_path=None,
        compiled=None, world=None, log=print, fixed_dirs=FIXED_DIRS, hall_csv=None, hall_on=None, kinds=None,
        cache_dir=None):
    """compiled: {id: out_dir} already compiled (tests); world: a World (tests); fixed_dirs: the folders of the fixed
    areas (placed at their origin, no teleport); hall_csv: the base hunts of the hall (default tools/hall_hunts.csv;
    without it the hall is left as it is), with the base server's ways back beside it (hall_ways_back.csv); hall_on: False puts the base hunts back where they were (--remove-hall),
    default the config's hall.enabled; kinds: (ground ids, teleport ids) of the items (tests), default item_kinds of
    the server's items.otb. Returns a summary dict."""
    import area_plan_place as PL
    import hall_order
    cfg = load_config(config) if isinstance(config, str) else config
    portal = cfg['items']['portal']
    if map_path is None:
        import patch_base_towns
        map_path = patch_base_towns.map_path(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise InstallError('no world map in %s/world' % data_dir)
    # a map master (tools/map_master.py install writes this marker): the owner's hand edits in placed areas stay
    keep_edited = os.path.isfile(map_path + '.master.json')
    plans = plan_files(plans_dir)
    fixed = fixed_plans(fixed_dirs, plans, log)
    unknown = [p['id'] for p in cfg.get('plans', []) if p['id'] not in plans]
    for pid in unknown:
        log('config plan %s has no plan file; skipped' % pid)
    order = plan_order(cfg, plans)
    for p in order:
        if p.get('auto'):
            log('%s: not in the hunt teleports config: teleport in the place of its band, display monster %s (check its '
                'look in the client; list the plan in the config to choose)' % (p['id'], p['monster']))
    if only:
        bad = [o for o in only if o not in plans and o not in fixed]
        if bad:
            raise InstallError('unknown plan(s) for --only: %s' % ', '.join(bad))
    tmp = tempfile.mkdtemp(prefix='chaos_content_')
    try:
        areas = {}
        if cache_dir is None:
            cache_dir = os.environ.get('CHAOS_CACHE_DIR') or None
        if cache_dir:
            cache_dir = os.path.join(cache_dir, 'areaplan')
        used, hits = set(), 0
        pair_now = client_pair.recorded(data_dir)
        for pid, (path, plan) in list(plans.items()) + list(fixed.items()):
            out = (compiled or {}).get(pid)
            if not out:
                out = os.path.join(tmp, pid)
                out = compiled_area(path, out, cache_dir, used, log)
                hits += out != os.path.join(tmp, pid)
            tiles, man, frame = read_area(out, pid)
            swapped = pair_swap(tiles, pair_now)
            if swapped:
                log('%s: %d item(s) of a later client pair laid as their stock stand-in (chaosClientPair %s)'
                    % (pid, swapped, pair_now if pair_now is not None else 'missing'))
            areas[pid] = dict(out=out, tiles=tiles, man=man, plan=plan, frame=frame)
        if cache_dir and not compiled:
            gone = cache_prune(cache_dir, used) if not only else 0
            log('plan compile cache: %d of %d plan(s) from the cache, %d compiled%s' % (
                hits, len(areas), len(areas) - hits, ', %d old entr%s removed' % (gone, 'y' if gone == 1 else 'ies') if gone else ''))
        grounds, tele_ids = kinds if kinds is not None else item_kinds(data_dir, log)
        if world is None:
            log('reading %s ...' % map_path)
            world = load_world(map_path, portal, list(cfg['items'].get('questPortals') or ()) + sorted(tele_ids))
        # the hall order's data (tools/hall_hunts.csv): the base hunts and where they stood
        rows, ways = None, {}
        if room_on and cfg.get('hall'):
            rows = hall_order.read_csv(hall_csv or hall_order.CSV_PATH)
            ways = hall_order.read_ways(os.path.join(os.path.dirname(hall_csv or hall_order.CSV_PATH), hall_order.WAYS_NAME))
            rows = hall_order.hunting_rows(rows) if rows else rows  # the CSV is on the pool scale: the hall uses hunting levels
        if hall_on is None:
            hall_on = bool(cfg.get('hall', {}).get('enabled'))
        base_at = {(r['x'], r['y'], r['z']) for r in rows if r['x'] is not None} if rows else None
        # the room: floor 6 and, with the hall order, the other floors' wings (hall_order.assign names a floor's missing slots)
        lays, rstates, wing_lays = [], [], []
        skip = set(grounds or ()) | closed_ids(cfg)
        if room_on:
            for w in [None] + (list(cfg['room'].get('wings') or []) if rows else []):
                l, st = room_grow(world, cfg['room'], portal, base_at, w, skip, keep_edited)
                if l.get('grown'):
                    log('room: floor %d is grown by %s modules already; grows on from its ends' % (
                        l['z'], ' / '.join('%s %d' % kv for kv in sorted(l['grown'].items()))))
                lays.append(l)
                rstates.append(st)
                if w is not None:
                    wing_lays.append(l)
        todo_lays = [l for l, st in zip(lays, rstates) if st == 'todo']
        keep_moved(map_path, todo_lays, log)
        rstate = 'todo' if todo_lays else 'done'
        lay = dict(tiles={}, module=set(), caps=set(), old=set(), swept=set(), slots=[])
        for l in lays:
            for k in ('tiles',):
                lay[k].update(l[k])
            for k in ('module', 'caps', 'old', 'swept'):
                lay[k] |= l[k]
            lay['slots'] += l['slots']
        lay['slots'].sort(key=lambda s: (s['teleport'][0], s['teleport'][1], s['teleport'][2]))
        grow_tiles = {}
        for l in todo_lays:
            grow_tiles.update(l['tiles'])
        grow_cut = set()
        for l in todo_lays:
            grow_cut |= l['old'] | l['swept']
        swept_all = set().union(*[l['swept'] for l in todo_lays]) if todo_lays else set()
        if swept_all:
            check_swept(map_path, swept_all, portal, cfg['items'], log)
        log('room: %s (%d new tiles, %d replaced, %d teleport slots)' % (
            'grown already' if rstate == 'done' else 'grows', len(set(grow_tiles) - grow_cut) if rstate == 'todo' else 0,
            len(grow_cut & set(grow_tiles)) if rstate == 'todo' else 0, len(lay['slots'])))
        # the areas
        state = {}
        free = frame_free(world, areas)
        for pid, a in areas.items():
            st = area_state(world, pid, a['tiles'], keep_edited, free)
            edited = st == 'edited'
            if edited:
                st = 'done'
            clash = set(a['tiles']) & set(lay['tiles'])
            if clash:
                raise InstallError('%s overlaps the room (%d tiles)' % (pid, len(clash)))
            if st == 'todo' and only and pid not in only:
                st = 'skipped'
            state[pid] = st
            log('%s: %s (%d tiles at %s)%s%s' % (pid, {'done': 'placed already', 'todo': 'to place', 'skipped': 'not placed (--only)',
                                                      'update': 'placed before, the plan changed: written again'}[st],
                                                 len(a['tiles']), tuple(a['man']['origin']),
                                                 ', fixed area: no teleport' if pid in fixed else '',
                                                 ', edited by hand in the map master: kept' if edited else ''))
        # tiles of two areas on one spot: refused
        owner = {}
        for pid, a in areas.items():
            for p in a['tiles']:
                if p in owner:
                    raise InstallError('%s and %s overlap at %d,%d,%d' % ((owner[p], pid) + p))
                owner[p] = pid
        placed_all = {pid for pid, st in state.items() if st in ('done', 'todo', 'update')}
        placed = placed_all - set(fixed)
        hl = None
        if rows:
            try:
                sp0 = spawn_path(map_path)
                known = spawned_tiles(open(sp0, encoding='latin-1').read()) if sp0 else set()
                seen = GrownWorld(world, grow_tiles, grow_cut) if rstate == 'todo' else world
                hl = hall_layout(seen, cfg, rows, lay['slots'], order, plans, placed, hall_on, log,
                                 monsters=hall_order.monster_files(data_dir) or None, known=known)
            except hall_order.HallError as e:
                raise InstallError('hall order: %s' % e)
            slots = {pid: s for pid, s in hl['assign'].items() if pid in placed}
        else:
            slots = assign_slots(order, lay['slots'], placed) if lay['slots'] else {}
        if hl is not None:
            # the hall order spreads the plans over the whole hall, not only the wings' slots
            log('room: %d plan(s) on the hall\'s %d slots' % (len(slots), len(hl['slots'])))
        elif lay['slots']:
            log('room: %d of %d teleport slots used' % (len(slots), len(lay['slots'])))
        # the aid block must be free on the map
        if rstate == 'todo' or any(st == 'todo' for st in state.values()):
            import gen_poi
            used = gen_poi.find_action_items(open(map_path, 'rb').read(), [cfg['aid']])
            if used:
                raise InstallError('action id %d is on the map already (%s); pick another in the config' % (cfg['aid'], used[0][1]))
        # the chest scripts of every placed area: no shared action id or storage, checked before anything is written
        # (a dry run too); PL.install below only sees the scripts installed so far
        try:
            PL.check_batch([areas[pid]['out'] for pid in sorted(placed_all)], os.path.dirname(os.path.abspath(data_dir)))
        except PL.PlaceError as e:
            raise InstallError('chests: %s' % e)
        # the map
        new_tiles = {}
        if rstate == 'todo':
            new_tiles.update(grow_tiles)
        rewrite, leftovers = set(), set()
        room_spots = set(lay['tiles'])
        frames = set()
        for pid in placed_all:
            frames.update(areas[pid].get('frame', {}))
        for pid, st in state.items():
            if st in ('todo', 'update'):
                new_tiles.update(areas[pid]['tiles'])
            if st == 'update':
                a = areas[pid]
                rewrite.update(p for p in a['tiles'] if world.has(p))
                others = {p for p, o in owner.items() if o != pid}
                left = area_leftovers(world, a['tiles'], a['man'].get('origin'), a['plan'].get('size'), others | room_spots)
                bare = left - frames
                cap = max(LEFTOVER_MIN, len(a['tiles']) // LEFTOVER_SHARE)
                if len(bare) > cap:
                    q = min(bare)
                    raise InstallError('%s: placed before, but %d tile(s) of its box are no tile of the plan and no view frame '
                                       '(first %d,%d,%d; at most %d may go); restore the map from <map>.otbm.bak and install '
                                       'again (`touch <map>.otbm.restore` and install_all.py does it first)'
                                       % ((pid, len(bare)) + q + (cap,)))
                spots = sum(1 for p in a['tiles'] if not world.has(p))
                if spots or left:
                    log('%s: %d new spot(s), %d tile(s) of the earlier compile cleared (%d of them view frame again)'
                        % (pid, spots, len(left), len(left & frames)))
                leftovers |= left
            if st == 'todo':
                # an earlier install's view frame of another area under this one
                rewrite.update(p for p in areas[pid]['tiles'] if world.has(p))
        remove = sorted((set(grow_cut) if rstate == 'todo' else set()) | rewrite | leftovers)
        qlay = None
        if hl:
            changed, qlay = hall_edit(world, map_path, cfg, rows, hl, hall_on, new_tiles, log,
                                      wing_lays=[l for l in wing_lays if l['z'] >= 7],  # the ground floor's
                                      grounds=grounds, gone=set(remove) - set(new_tiles), ways=ways)
            if changed:
                log('hall: %d existing tile(s) to rewrite' % len(changed))
            new_tiles.update(changed)
            remove = sorted(set(remove) | {p for p in changed if world.has(p)})
        # the view frames of the placed areas (area_plan_compile.py): bare rock where a player of the area would see void
        frame_new = frame_fill(world, areas, placed_all, set(owner) | set(lay['tiles']) | set(new_tiles) | (set(remove) - leftovers),
                               gone=leftovers)
        if frame_new:
            log('view frames: %d tile(s) of bare rock around the areas' % len(frame_new))
            new_tiles.update(frame_new)
        summary = dict(room=rstate, areas=state, slots={k: v['teleport'] for k, v in slots.items()}, new_tiles=len(new_tiles),
                       removed=len(remove), frame=len(frame_new))
        if new_tiles and not dry:
            bak = map_path + '.bak'
            if not os.path.exists(bak):
                shutil.copyfile(map_path, bak)
                log('backup %s' % bak)
            tmp_map = map_path + '.tmp'
            write_map(map_path, tmp_map, remove, new_tiles, log=log)
            import otbm
            check = otbm.load_otbm(tmp_map)
            expect = world.count() - len(remove) + len(new_tiles)
            if len(check.tiles['x']) != expect:
                os.remove(tmp_map)
                raise InstallError('the new map holds %d tiles, %d expected; nothing replaced' % (len(check.tiles['x']), expect))
            os.replace(tmp_map, map_path)
            log('map: %d tile(s) added, %d replaced' % (len(new_tiles), len(remove)))
        elif new_tiles:
            log('map: would add %d tile(s), replace %d' % (len(new_tiles), len(remove)))
        # spawns
        sp = spawn_path(map_path)
        if sp:
            text = open(sp, encoding='latin-1').read()
            plan_blocks = [(pid, open(os.path.join(areas[pid]['out'], pid + '-spawn.xml'), encoding='latin-1').read())
                           for pid in sorted(placed_all)]
            if hl:
                displays, takeover = hl['displays'], hl['takeover']
            else:
                mons = {p['id']: p['monster'] for p in order if p.get('display', True)}
                displays, takeover = {pid: (mons[pid], s['cells']) for pid, s in slots.items() if mons.get(pid)}, ()
            tr = (cfg.get('room') or {}).get('teleportRows')
            spawn_mid = sum(tr) if tr else None
            new, notes = update_spawns(text, plan_blocks, displays, cfg.get('displaySpawntime', 120), takeover, mid=spawn_mid)
            for n in notes:
                log('spawns: ' + n)
            if new != text:
                if not dry:
                    open(sp, 'w', encoding='latin-1').write(new)
                log('spawns: %s %s' % ('would write' if dry else 'written', sp))
        else:
            log('spawns: no spawn file next to the map; skipped')
        # chest scripts
        server_dir = os.path.dirname(os.path.abspath(data_dir))
        for pid in sorted(placed_all):
            PL.install(areas[pid]['out'], server_dir, dry_run=dry, log=lambda s: log('chests: ' + s))
        # places file
        entries = []
        for p in order:
            pid = p['id']
            if pid not in slots:
                continue
            a = areas[pid]
            ex = a['man'].get('exit') or {}
            entries.append(dict(id=pid, name=a['man'].get('name') or a['plan'].get('name') or pid, level=a['plan']['level'],
                                teleport=slots[pid]['teleport'], sign=slots[pid]['sign'], arrival=a['man']['arrival'],
                                exit=ex.get('at'), monster=p.get('monster'),
                                front=hall_order.front_of(cfg['room'], slots[pid]['teleport'])))
        if hl:
            quests = dict(label=qlay['label'], entrance=qlay['entrance'], count=len(qlay['alcoves'])) if (qlay and hall_on) else None
            text = places_lua(cfg['room']['back'], entries, hl['base'], hl['floors'] if hall_on else [], hall_on, quests)
            summary['hall'] = dict(on=hall_on, assign={k: v['teleport'] for k, v in hl['assign'].items()},
                                   floors=hl['floors'], displays={k: v[0] for k, v in hl['displays'].items()},
                                   nodisplay=hl['nodisplay'])
        else:
            text = places_lua(cfg['room']['back'], entries)
        dst = os.path.join(data_dir, PLACES_REL)
        old = open(dst, encoding='utf-8').read() if os.path.isfile(dst) else None
        if old != text:
            if not dry:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, 'w', encoding='utf-8').write(text)
            log('places: %s %s (%d teleport(s))' % ('would write' if dry else 'written', dst, len(entries)))
        for e in entries:
            log('teleport %s at %s -> %s (level %d+)' % (e['id'], e['teleport'], tuple(e['arrival']), e['level'][0]))
        summary['places'] = entries
        return summary
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    args, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in ('--dry-run', '--no-room', '--no-fixed', '--remove-hall'):
            args[a] = True
        elif a in ('--only', '--plans', '--config', '--map', '--cache-dir'):
            if i + 1 >= len(argv):
                sys.exit('%s needs a value' % a)
            args[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        elif a.startswith('-'):
            sys.exit('unknown option %s' % a)
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        return 2
    only = [s.strip() for s in args['--only'].split(',') if s.strip()] if args.get('--only') else None
    try:
        run(pos[0], dry=bool(args.get('--dry-run')), only=only, room_on=not args.get('--no-room'),
            plans_dir=args.get('--plans', PLANS_DIR), config=args.get('--config', CONFIG), map_path=args.get('--map'),
            fixed_dirs=() if args.get('--no-fixed') else FIXED_DIRS, hall_on=False if args.get('--remove-hall') else None,
            cache_dir=args.get('--cache-dir'))
    except InstallError as e:
        print('refused: %s' % e)
        return 1
    print('done%s' % (' (dry run: nothing written)' if args.get('--dry-run') else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
