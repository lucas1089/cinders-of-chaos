#!/usr/bin/env python3
"""Bounty board monster pool (data/scripts/chaos/bounty_pool.lua) from the map that is really loaded.

usage: python3 -I gen_bounty_pool.py DATA_DIR [OUT_FILE] [--spawn PATH] [--config PATH] [--csv PATH]
       python3 -I gen_bounty_pool.py --relook DATA_DIR [POOL_FILE]

Reads
  - the spawn file of the loaded map: DATA_DIR/world/<mapName>-spawn.xml, mapName from config.lua
    (default DATA_DIR/../config.lua), or --spawn PATH
  - the monster definitions: DATA_DIR/monster/monsters.xml (name -> XML file) and every Lua monster under
    DATA_DIR/monster/ (Game.createMonsterType("Name"))
and writes OUT_FILE (default: data/scripts/chaos/bounty_pool.lua next to this tools folder, i.e. the repo copy) as a
plain Lua table: every monster that spawns on the map with its spawn count, experience, health, outfit and an
estimated hunting level (see estimate_level). bounty.lua picks the daily contracts from it per level band.

--relook rewrites only the look fields (look and the colours) of the lines of an existing pool file from the monster files
of DATA_DIR and keeps everything else (levels, spawns, order): for a look change (O533, new looks with an idle animation) on a
machine that has the monster files but not the loaded map; a rerun on the real server gives the same look fields.

A hunt monster or boss named in server/data/monster/pool_held_out.csv (name, reason) stays out of the pool (its --csv row says
why): it spawns, but waits for a named fix, such as a look that moves while it stands (O533, O1043).

Rerun it after any change to the spawn file (for example after tools/late_game.py) or to monster experience/health.
The output is sorted and carries no date, so a rerun without changes gives the same file. --csv writes every
spawned monster (also the rejected ones, with the reason) for review.
"""
import glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'bounty_pool.lua')

MIN_SPAWNS = 6           # hunt/elite targets need at least this many spawn entries on the map
MIN_EXP = 1              # experience 0 = scenery / training monsters
BOSS_MAX_SPAWNTIME = 4 * 3600  # bosses that respawn slower than this are not doable in a day
# names that the project's CI name check (tools/ci/check_names.py) would reject are never written to the pool; the
# pattern is read from that file so it is not repeated here
def _deny_pattern():
    path = os.path.join(HERE, '..', '..', 'tools', 'ci', 'check_names.py')
    try:
        text = open(path, encoding='utf-8').read()
    except OSError:
        return None
    m = re.search(r"DENY = re\.compile\((r'.*?'\s*(?:r'.*?')?)\s*,\s*re\.I\)", text, re.S)
    if not m:
        return None
    pattern = ''.join(re.findall(r"r'(.*?)'", m.group(1), re.S))
    return re.compile(pattern, re.I)


DENY = _deny_pattern()
# hunt monsters that spawn on the map but stay out of the pool until a named fix is done (O1043): name, reason
HELD_OUT_FILE = os.path.join(HERE, '..', 'data', 'monster', 'pool_held_out.csv')


def held_out(path=HELD_OUT_FILE):
    """{monster name: reason} of pool_held_out.csv (lines starting with # are notes)"""
    import csv
    if not os.path.isfile(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {r['name'].strip(): r['reason'].strip() for r in csv.DictReader(l for l in f if not l.startswith('#'))
                if (r.get('name') or '').strip()}


def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


RECOLOUR = os.path.join(HERE, '..', 'data', 'monster', 'monster_recolour_looks.csv')


def _recolour_copies():
    """{monster name: (old look, copy look)} of data/monster/monster_recolour_looks.csv (O531)"""
    import csv
    out = {}
    if os.path.exists(RECOLOUR):
        for r in csv.DictReader(open(RECOLOUR, newline='', encoding='utf-8')):
            out[r['monster']] = (int(r['look']), int(r['new_look']))
    return out


COPIES = _recolour_copies()
DONOR_MAP = os.path.join(HERE, '..', 'data', 'monster', 'monster_donor_looks.csv')


def _donor_looks(path=DONOR_MAP):
    """{monster name: (old look, new look)} of data/monster/monster_donor_looks.csv (O538, client pair 70)"""
    import csv
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, newline='', encoding='utf-8')):
            out[r['monster']] = (int(r['look']), int(r['new_look']))
    return out


DONOR = _donor_looks()
PURCHASED = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_wst_looks.csv'))   # O540, client pair 71: the same shape
CREATURE = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_creature_looks.csv'))   # O605, client pair 73: the same shape
SWAP = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_o619_looks.csv'))   # O619, client pair 73: the same shape
PIXELLAB = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_pixellab_looks.csv'))   # O640, client pair 74: the same shape
DRIVE = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_drive_looks.csv'))   # O726, client pair 81: the same shape
RELOOK = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_relook_looks.csv'))   # O768, client pair 86: the same shape
OWNER = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_owner_looks.csv'))   # O841, client pair 94: the same shape
OBLIQUE = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_oblique_looks.csv'))   # O847, client pair 96: the same shape
PACK = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_pack_looks.csv'))   # O909, client pair 109: the same shape
BANANA = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_banana_looks.csv'))   # O948, client pair 118: the same shape
DONOR2 = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_donor2_looks.csv'))   # O1062, client pair 122: the same shape
REDRAW = _donor_looks(os.path.join(HERE, '..', 'data', 'monster', 'monster_redraw_looks.csv'))   # O1129, client pair 124: the same shape


def committed_look(name, look):
    """The look the committed pool carries. From client pair 69 the install step `monsterrecolour` writes the hue shifted copy of
    a monster's outfit into its installed file, and into the installed copy of this pool; a run of this tool on such a server
    must still give the committed file (old look), so the copy is turned back here (README "Monster recolours (O531)")."""
    c = COPIES.get(name)
    if c and look == c[1]:
        return c[0]
    d = DONOR.get(name)   # O538: from client pair 70 the install step `monsterdonorlooks` writes the donor look the same way
    if d and look == d[1]:
        return d[0]
    w = PURCHASED.get(name)     # O540: from client pair 71 the step `monsterwstlooks` writes the purchased look (over a donor look) the same way
    if w and look == w[1]:
        return w[0]
    k = CREATURE.get(name)      # O605: from client pair 73 the step `monstercreaturelooks` writes the creature pack look the same way
    if k and look == k[1]:
        return k[0]
    s = SWAP.get(name)          # O619: from client pair 73 the step `monsterswaplooks` writes the swapped look the same way
    if s and look == s[1]:
        return s[0]
    x = PIXELLAB.get(name)      # O640: from client pair 74 the step `monsterpixellablooks` writes the PixelLab look the same way
    if x and look == x[1]:
        return x[0]
    v = DRIVE.get(name)         # O726: from client pair 81 the step `monsterdrivelooks` writes the Drive pack look the same way
    if v and look == v[1]:
        return v[0]
    o = RELOOK.get(name)        # O768: from client pair 86 the step `monsterrelooklooks` writes its look the same way
    if o and look == o[1]:
        return o[0]
    g = OWNER.get(name)         # O841: from client pair 94 the step `ownermonsters` writes the owner's look the same way
    if g and look == g[1]:
        return g[0]
    q = OBLIQUE.get(name)       # O847: from client pair 96 the step `obliquemonsters` writes its look (over any look above) the same way
    if q and look == q[1]:
        return q[0]
    k2 = PACK.get(name)         # O909: from client pair 109 the step `packmonsters` writes the pack monsters' looks the same way
    if k2 and look == k2[1]:
        return k2[0]
    b2 = BANANA.get(name)       # O948: from client pair 118 the step `bananamonsters` writes the Crimson Lich and the Stormguard the same way
    if b2 and look == b2[1]:
        return b2[0]
    d2 = DONOR2.get(name)       # O1062: from client pair 122 the step `monsterdonor2looks` writes the recoloured donor looks the same way
    if d2 and look == d2[1]:
        return d2[0]
    r2 = REDRAW.get(name)       # O1129: from client pair 124 the step `monsterredrawlooks` writes the three redrawn looks the same way
    return r2[0] if r2 and look == r2[1] else look


def attr(tag, name):
    m = re.search(r'\b%s\s*=\s*"([^"]*)"' % name, tag)
    return m.group(1) if m else None


def num(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def map_name(config_text):
    m = re.search(r'^\s*mapName\s*=\s*"([^"]+)"', config_text, re.M)
    return m.group(1) if m else None


def parse_spawns(text):
    """{lower name: {'name', 'count', 'spawntime' (min seen)}}"""
    out = {}
    for m in re.finditer(r'<monster\s[^>]*?/?>', text):
        tag = m.group(0)
        name = attr(tag, 'name')
        if not name:
            continue
        e = out.setdefault(name.lower(), {'name': name, 'count': 0, 'spawntime': None})
        e['count'] += 1
        st = num(attr(tag, 'spawntime'), 60)
        e['spawntime'] = st if e['spawntime'] is None else min(e['spawntime'], st)
    return out


def parse_xml_monster(path):
    t = read(path)
    head = re.search(r'<monster\s[^>]*>', t)
    if not head:
        return None
    h = head.group(0)
    m = {'name': attr(h, 'name') or '', 'exp': num(attr(h, 'experience')), 'health': 0, 'look': 0, 'lookTypeEx': 0,
         'boss': False, 'hostile': True, 'attackable': True, 'minLevel': 0, 'maxLevel': 0, 'src': 'xml'}
    hp = re.search(r'<health\s[^>]*>', t)
    if hp:
        m['health'] = num(attr(hp.group(0), 'max'))
    look = re.search(r'<look\s[^>]*>', t)
    if look:
        m['look'] = num(attr(look.group(0), 'type'))
        m['lookTypeEx'] = num(attr(look.group(0), 'typeex'))
        for k in ('head', 'body', 'legs', 'feet', 'addons'):
            m['look_' + k] = num(attr(look.group(0), k))
    lv = re.search(r'<level\s[^>]*>', t)
    if lv:
        m['minLevel'], m['maxLevel'] = num(attr(lv.group(0), 'min')), num(attr(lv.group(0), 'max'))
    for f in re.finditer(r'<flag\s+(\w+)\s*=\s*"([^"]*)"', t):
        k, v = f.group(1).lower(), f.group(2)
        if k in ('isboss', 'rewardboss') and v not in ('0', 'false'):
            m['boss'] = True
        elif k == 'hostile':
            m['hostile'] = v not in ('0', 'false')
        elif k == 'attackable':
            m['attackable'] = v not in ('0', 'false')
    return m


def lua_field(t, key):
    m = re.search(r'^\s*monster\.%s\s*=\s*([^\n]+)' % key, t, re.M)
    return m.group(1).strip().rstrip(',') if m else None


def parse_lua_monsters(path):
    t = read(path)
    names = re.findall(r'Game\.createMonsterType\(\s*"([^"]+)"\s*\)', t)
    if len(names) != 1:
        return []  # files that define several types or none are skipped (rare; review with --csv)
    m = {'name': names[0], 'exp': num(lua_field(t, 'experience')), 'health': num(lua_field(t, 'maxHealth')),
         'look': 0, 'lookTypeEx': 0, 'boss': False, 'hostile': True, 'attackable': True, 'minLevel': 0, 'maxLevel': 0,
         'src': 'lua'}
    lt = re.search(r'monster\.outfit\s*=\s*\{([^}]*)\}', t, re.S)
    if lt:
        o = lt.group(1)
        g = lambda k: num((re.search(r'\b%s\s*=\s*(\d+)' % k, o) or [None, 0])[1])
        m['look'], m['lookTypeEx'] = g('lookType'), g('lookTypeEx')
        m['look_head'], m['look_body'], m['look_legs'], m['look_feet'], m['look_addons'] = (
            g('lookHead'), g('lookBody'), g('lookLegs'), g('lookFeet'), g('lookAddons'))
    fl = re.search(r'monster\.flags\s*=\s*\{(.*?)\n\}', t, re.S)
    if fl:
        f = fl.group(1)
        if re.search(r'\b(rewardBoss|isBoss)\s*=\s*true', f):
            m['boss'] = True
        if re.search(r'\bhostile\s*=\s*false', f):
            m['hostile'] = False
        if re.search(r'\battackable\s*=\s*false', f):
            m['attackable'] = False
    if re.search(r'monster\.bosstiary\s*=', t):
        m['boss'] = True
    return [m]


def load_monsters(data_dir):
    mons = {}
    reg = os.path.join(data_dir, 'monster', 'monsters.xml')
    if os.path.exists(reg):
        for tag in re.findall(r'<monster\s[^>]*?/?>', read(reg)):
            name, f = attr(tag, 'name'), attr(tag, 'file')
            path = os.path.join(data_dir, 'monster', f or '')
            if not name or not f or not os.path.exists(path):
                continue
            m = parse_xml_monster(path)
            if m:
                m['name'] = m['name'] or name
                mons[name.lower()] = m
    # The engine (otserv.cpp, monsters.cpp, script.cpp) only notes the monsters.xml names at startup and loads an XML
    # file the first time its name is asked for; the Lua monsters run before that, in path order, and
    # Game.createMonsterType makes the type (or takes over the one a former Lua file made). So a Lua definition wins over
    # monsters.xml, and the last Lua file of a name wins. Files with '#' in the name and lib/ or events/ folders are skipped.
    for path in sorted(glob.glob(os.path.join(data_dir, 'monster', '**', '*.lua'), recursive=True)):
        if '#' in os.path.basename(path) or os.path.basename(os.path.dirname(path)) in ('lib', 'events'):
            continue
        for m in parse_lua_monsters(path):
            mons[m['name'].lower()] = m
    return mons


def estimate_level(m):
    """The character level this monster is a fair hunt for.
    Level-scaled monsters (<level min max>) use the middle of their range. Others: 1.6 x sqrt(experience), which puts
    a Dragon (700) at 42, a Hydra (2100) at 73, a Demon (6000) at 124 and a 20000 exp monster at 226, raised by
    health when a monster is much tougher than its experience says (health / 60 ~ the level at which it dies quickly)."""
    if m['minLevel'] > 0 and m['maxLevel'] >= m['minLevel']:
        return (m['minLevel'] + m['maxLevel']) // 2
    by_exp = 1.6 * (max(m['exp'], 1) ** 0.5)
    by_hp = m['health'] / 60.0
    lvl = max(by_exp, min(by_hp, by_exp * 1.5))
    return max(1, int(round(lvl)))


def build(data_dir, spawn_path):
    spawns = parse_spawns(read(spawn_path))
    mons = load_monsters(data_dir)
    held = held_out()
    hunt, bosses, rows = [], [], []
    for key, s in sorted(spawns.items()):
        m = mons.get(key)
        reason = ''
        if not m:
            reason = 'no definition'
        elif m['name'].lower() != key and m['name'].lower() in mons:
            # registered under another name ("Demon (Goblin)", demon_(goblin).xml) but showing the name of a type the
            # engine has ("Demon"): every consumer looks the pool name up (MonsterType, the class loot and jewelry rows),
            # so its line would land on that other type (O1046: the level 137 Demon got the level 8 rows too)
            reason = 'shows the name of the type %s (registered as %s)' % (m['name'], s['name'])
        elif DENY and DENY.search(m['name']):
            reason = 'name rejected by the name check'
        elif not m['attackable'] or not m['hostile']:
            reason = 'not hostile/attackable'
        elif m['exp'] < MIN_EXP:
            reason = 'no experience'
        if m:
            lvl = estimate_level(m)
            entry = {'name': m['name'], 'level': lvl, 'exp': m['exp'], 'health': m['health'], 'spawns': s['count'],
                     'look': committed_look(m['name'], m['look']), 'outfit': [m.get('look_' + k, 0) for k in ('head', 'body', 'legs', 'feet', 'addons')],
                     'spawntime': s['spawntime']}
            if not reason and m['name'] in held:
                reason = 'held out (pool_held_out.csv): ' + held[m['name']]
            elif not reason and m['boss']:
                if s['spawntime'] <= BOSS_MAX_SPAWNTIME:
                    bosses.append(entry)
                    reason = 'boss'
                else:
                    reason = 'boss with respawn %ds (above %d)' % (s['spawntime'], BOSS_MAX_SPAWNTIME)
            elif not reason and s['count'] < MIN_SPAWNS:
                reason = 'only %d spawn(s)' % s['count']
            elif not reason:
                hunt.append(entry)
                reason = 'hunt'
            rows.append((m['name'], lvl, m['exp'], m['health'], s['count'], s['spawntime'], m['minLevel'], m['maxLevel'], reason))
        else:
            rows.append((s['name'], 0, 0, 0, s['count'], s['spawntime'], 0, 0, reason))
    key = lambda e: (e['level'], e['name'].lower())
    return sorted(hunt, key=key), sorted(bosses, key=key), rows


def lua_string(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def render(hunt, bosses, spawn_name):
    def line(e):
        outfit = e['outfit']
        extra = ''
        if any(outfit):
            extra = ', head = %d, body = %d, legs = %d, feet = %d, addons = %d' % tuple(outfit)
        return '\t\t{name = %s, level = %d, exp = %d, health = %d, spawns = %d, look = %d%s},' % (
            lua_string(e['name']), e['level'], e['exp'], e['health'], e['spawns'], e['look'], extra)

    out = [
        '-- Bounty board monster pool (bounty.lua). GENERATED by server/tools/gen_bounty_pool.py: do not edit by hand,',
        '-- rerun the tool after changing spawns (e.g. tools/late_game.py) or monster experience/health.',
        '-- Source: %s and the monster definitions of the same data folder.' % spawn_name,
        '-- level = estimated hunting level (middle of <level min max> for level-scaled monsters, else from experience',
        '-- and health); spawns = spawn entries on the map; look = outfit look type (window preview).',
        '-- hunt: %d monsters with at least %d spawns. bosses: %d (boss flag, respawn up to %d s).' % (
            len(hunt), MIN_SPAWNS, len(bosses), BOSS_MAX_SPAWNTIME),
        '',
        'return {',
        '\thunt = {',
    ]
    out += [line(e) for e in hunt]
    out += ['\t},', '\tbosses = {']
    out += [line(e) for e in bosses]
    out += ['\t}', '}', '']
    return '\n'.join(out)


POOL_LINE = re.compile(r'^(\t\t\{name = ("(?:[^"\\]|\\.)*"), level = \d+, exp = \d+, health = \d+, spawns = \d+, look = )(\d+)'
                       r'((?:, head = \d+, body = \d+, legs = \d+, feet = \d+, addons = \d+)?)\},$', re.M)


def relook(text, mons):
    """(new pool text, number of lines changed): the look fields of every pool line from mons (load_monsters)."""
    changed = [0]

    def sub(m):
        name = m.group(2)[1:-1].replace('\\"', '"').replace('\\\\', '\\')
        mon = mons.get(name.lower())
        if not mon:
            return m.group(0)
        if committed_look(name, mon['look']) != mon['look']:
            return m.group(0)   # the monster wears a copy (O531) or a donor look (O538) of its committed look: the line stays
        outfit = [mon.get('look_' + k, 0) for k in ('head', 'body', 'legs', 'feet', 'addons')]
        extra = ', head = %d, body = %d, legs = %d, feet = %d, addons = %d' % tuple(outfit) if any(outfit) else ''
        line = '%s%d%s},' % (m.group(1), mon['look'], extra)
        if line != m.group(0):
            changed[0] += 1
        return line
    return POOL_LINE.sub(sub, text), changed[0]


def main():
    argv = sys.argv[1:]
    if argv and argv[0] == '--relook':
        if len(argv) not in (2, 3):
            print(__doc__)
            return 1
        pool = argv[2] if len(argv) == 3 else DEFAULT_OUT
        text, n = relook(read(pool), load_monsters(argv[1]))
        with open(pool, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print(f'{pool}: {n} look field(s) changed')
        return 0
    opts = {}
    for k in ('--spawn', '--config', '--csv'):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    if not argv or len(argv) > 2:
        print(__doc__)
        return 1
    data_dir = argv[0]
    out_path = argv[1] if len(argv) == 2 else DEFAULT_OUT
    spawn_path = opts.get('--spawn')
    if not spawn_path:
        cfg_path = opts.get('--config', os.path.join(data_dir, '..', 'config.lua'))
        name = map_name(read(cfg_path))
        if not name:
            print(f'{cfg_path}: mapName not found, pass --spawn')
            return 1
        spawn_path = os.path.join(data_dir, 'world', name + '-spawn.xml')
    hunt, bosses, rows = build(data_dir, spawn_path)
    text = render(hunt, bosses, 'world/<mapName>-spawn.xml')
    with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    if '--csv' in opts:
        import csv
        with open(opts['--csv'], 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['name', 'level', 'exp', 'health', 'spawns', 'spawntime', 'minlevel', 'maxlevel', 'result'])
            w.writerows(sorted(rows, key=lambda r: (r[1], r[0])))
    print(f'{out_path}: {len(hunt)} hunt monsters, {len(bosses)} bosses ({len(rows)} spawned names)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
