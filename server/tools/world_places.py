#!/usr/bin/env python3
"""World places of a generated world (new map plan phase 3, O969; server/README.md "World places (phase 3)").

usage: python3 -I server/tools/world_places.py --check
       python3 -I server/tools/world_places.py --world DIR [--lua]
       python3 -I server/tools/world_places.py --needs

The configs name their map positions:  place("temple.main", {x = ..., y = ..., z = ...})  (data/lib/chaos_place.lua).
On the base map every call returns its own old value. install_world.py writes data/lib/chaos_world_places.lua with the
places of the installed world (places_lua below), and the same calls then return the world's positions.

Where a world's places come from (derive):
  * the manifest's towns: temple.<town slug> and town.<town slug> (the town id), temple.main and town.main (the first
    town: where world_gen.py puts the start);
  * the campaign data <id>-campaign.json (tools/world_campaign.py, O962): temple.<city id> of each city (the first city
    is temple.main), city.<city id>.landing, waypoint.<zone id> and zone.<zone id>.start (the zone's start),
    zone.<zone id>.boss (the boss room's spot), gate.<gate id> (an older world's), entry.<act id> (the end
    of the open passage into an act, O974), npc.<kind> and npc.<kind>.<city id> of the NPC spots
    (npc.wandering_paths: the Guia das Sendas, O964);
  * derived from those: invasion.main (the main temple +- 45 tiles, the temple as the target: invasion_config.lua's
    town rule) and the ALIASES (an old name of a config that a derived place stands for: invasion.cinderhold is
    invasion.main);
  * the campaign data's own `places` object, when it has one: {"name": [x, y, z]} or {"name": {...}} wins over the
    rest. This is the hook for the generator (phase 2): a room it builds for a system names its place there.
The file also carries the world's map marks (poi: temples, hunts, boss rooms) for poi.lua, which shows them in place of
the base map's data/chaos_poi.lua.

NEEDS is the table "rooms the world needs": every place name a config asks that derive() never makes, with the size
and the purpose of the room or spot the generator has to build for it. --check fails when a config asks a name that is
neither derived nor covered by a NEEDS row (a new place name must be added here first). --needs prints the table.
--world DIR prints the places a built world provides and the config names it lacks; --lua prints the file.
Python 3, no third-party module. Test: world_places_test.py.
"""
import fnmatch
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
SCHEMA = 'chaos-world-places/1'
PLACES_LUA = os.path.join('data', 'lib', 'chaos_world_places.lua')
INVASION_HALF = 45  # invasion_config.lua towns: the temple +- 45 tiles

# old config name -> the derived place it stands for on a generated world
ALIASES = {
    'invasion.cinderhold': 'invasion.main',
    'invasion.thornmere': 'invasion.second',   # O1030: the second town area (the Wandering Merchant's second stop)
}
MERCHANT = 'Wandering Merchant'     # invasion_config.lua worldEvents.merchant: his stall is the area's merchantSpots

# names derive() can make on any campaign world (the rest of its names are per city / zone / gate)
DERIVED = ['temple.main', 'town.main', 'invasion.main', 'npc.wandering_paths'] + sorted(ALIASES)

# the rooms the world needs: (name pattern, size, purpose, the systems that read it)
NEEDS = [
    ('portal.court', 'two rows of 5 portals, 4 tiles apart and 5 between the rows, on a paved square off the streets of '
     'the main city', 'every portal of the systems, one look each (O1216: {spots = {name = pos}}; without it the portals '
     'stand by the temples of cityportals_config.lua)', 'cityportals.lua, descent.lua, raid.lua'),
    ('portal.roulettes', 'the hall under the main city\'s square, 39 x 18 tiles, a portal on the square and one back',
     'the two portals of the roulettes\' hall (O1216: {gate = pos, back = pos}; their goals are on the map)', 'cityportals.lua'),
    ('portal.descent.main', '1 free tile with a clear 3 x 3 front, in or beside the main temple',
     'the Ember Descent portal (a portal gallery of 12 alcoves, about 25 x 6 tiles along the temple front, holds it and '
     'the city portals of cityportals_config.lua)', 'descent.lua'),
    ('portal.raid.main', '1 free tile with a clear 3 x 3 front, in or beside the main temple',
     'the raid portal (the Ashen Sepulchre window)', 'raid.lua'),
    ('dungeon.1.area', '53 x 40 tiles, one floor', 'the Bones Dungeon boss room with its lever and entry / exit teleports',
     'dungeons.lua (Chaos.dungeons.extra)'),
    ('dungeon.2.boss', '1 tile in a boss room of about 20 x 20', 'the Master of the Elements boss tile', 'dungeons.lua'),
    ('dungeon.3.area', '129 x 148 tiles over floors 0-10', 'the Forbidden Chevalier tower: spawns, lever, boss room on top',
     'dungeons.lua'),
    ('dungeon.4.area', '285 x 150 tiles over floors 8-12', 'the Rootmaw caves: spawns, lever on floor 11, boss room below',
     'dungeons.lua'),
    ('boss.*', 'a lair of about 13 x 13 to 41 x 41 (twice the entry radius) in a zone of the boss level',
     'the spawn tile of each tracked map boss (island bosses, raid bosses, lair bosses)', 'bossspawns.lua, gen_poi.py'),
    ('waystone.map.*', 'about 160-320 x 110-210 tiles each, 12 maps (two per base tier I-VI)',
     'the waystone tier maps (monster level by the run, arrival, levers, boss room); the base device (tier_maps.lua) must '
     'teleport to the same places', 'waystone_tiers.lua'),
    ('waystone.arrival.*', '1 tile per waystone map', 'where the waystone device puts a group (tester bots too)',
     'waystone_tiers.lua, tester_checks.py'),
    ('gather.*', 'a circle of radius 20-24 in a hunt of the tier (tiers 1-5)', 'the gathering grounds of the professions',
     'professions.lua'),
    ('invasion.*', 'towns: 91 x 91 round the temple with a target tile; hunts: about 110 x 46 / 140 x 50',
     'invasion and world event areas other than the main town', 'invasion.lua'),
    ('guildhall.hunt.*', 'a landing tile and a way back tile in a hunt of level 650-900',
     'the four endgame hunts of the guild hall hub (needs a campaign act past level 400)', 'guild_hall.lua'),
    ('rumour.*', '1 point in a hunt of level 100 / 150', 'the hunting grounds the rumour NPCs name', 'rumours.lua'),
    ('tale.*', 'a spot of radius 8 in a hunt of the tale band', 'the places to visit and the elite spawns of the tales '
     '(19 steps)', 'tales.lua'),
    ('areagen.*.entrance', '1 portal tile in the open world of the area level (1000-1300)',
     'the entrances of the runtime areas Emberdeep, Ossuary and Cinderfall', 'areagen.lua'),
    ('areagen.*.back', '1 tile beside the entrance', 'where a player leaving a runtime area lands', 'areagen.lua'),
    ('hunt_teleports.room', 'none: a generated world has no teleport room (hunt_teleports.lua is off on a world)',
     'the goals window\'s mark of the teleport room', 'goals.lua'),
    ('xmas.tree', 'a free 3 x 3 spot on the main town square', 'the giant Christmas tree of the December event',
     'xmas_event.lua'),
    ('brazier.main', '1 free tile with a clear 3 x 3, beside the main temple',
     'the Great Brazier of the community goal (O987: community_config.lua brazier.pos; townId is another city on a world)',
     'community.lua'),
    ('roulette.*', 'a lever with a walkable free tile beside it and its strip of 5-14 free tiles in one row, the lever at its end or in its middle, on the main '
     'city\'s plaza or in their hall under it', 'the five base roulettes (O987): {lever = pos, strip = {pos, ...}}; patch_roulette.py makes the base '
     'scripts read the strip (data/lib/chaos_place.lua positions)', 'base roulette scripts, place_marks.lua'),
    ('mainquest.*', 'none: the old main quest rests on a campaign map (mainquest_config.lua campaign.replaced)',
     'the visit and hunting marks of the old main quest steps (18 places); the campaign act quests replace them',
     'mainquest.lua, questguide.lua'),
]
# the campaign generator gives these rows in the campaign json `places` (world_campaign.campaign_places, O968)
CAMPAIGN_GIVES = ('portal.court', 'portal.roulettes', 'portal.descent.main', 'portal.raid.main', 'xmas.tree', 'gather.*', 'rumour.*', 'brazier.main',
                  'roulette.*')


def slug(text):
    return re.sub(r'[^a-z0-9]+', '_', str(text).lower()).strip('_')


def pos(v):
    """{x, y, z} of a [x, y, z] list or an {x, y, z} dict, else None"""
    if isinstance(v, (list, tuple)) and len(v) >= 3 and all(isinstance(n, int) for n in v[:3]):
        return {'x': v[0], 'y': v[1], 'z': v[2]}
    if isinstance(v, dict) and all(isinstance(v.get(k), int) for k in 'xyz'):
        return {'x': v['x'], 'y': v['y'], 'z': v['z']}
    return None


def derive(manifest, campaign=None):
    """{name: value} of a world: positions as {x, y, z[, town]}, an area as its own table"""
    out = {}
    towns = [t for t in (manifest or {}).get('towns') or [] if isinstance(t, dict) and pos(t.get('temple'))]
    for i, t in enumerate(towns):
        p = dict(pos(t['temple']), town=t['id']) if isinstance(t.get('id'), int) else pos(t['temple'])
        out['temple.' + slug(t.get('name', t.get('id')))] = p
        if isinstance(t.get('id'), int):
            out['town.' + slug(t.get('name', t.get('id')))] = {'town': t['id']}
        if i == 0:
            out['temple.main'] = dict(p)
            if isinstance(t.get('id'), int):
                out['town.main'] = {'town': t['id']}
    c = campaign if isinstance(campaign, dict) else {}
    town_of = {slug(t.get('name')): t.get('id') for t in towns}
    cities = [ci for ci in c.get('cities') or [] if isinstance(ci, dict) and ci.get('id')]
    for i, ci in enumerate(cities):
        tp = pos(ci.get('temple'))
        if tp:
            tid = ci.get('town') if isinstance(ci.get('town'), int) else town_of.get(slug(ci.get('name')))
            if isinstance(tid, int):
                tp['town'] = tid
            out['temple.' + ci['id']] = tp
            if i == 0:
                out['temple.main'] = dict(tp)
                if isinstance(tid, int):
                    out['town.main'] = {'town': tid}
        lp = pos(ci.get('landing'))
        if lp:
            out['city.%s.landing' % ci['id']] = lp
        for n in ci.get('npcs') or []:
            np_ = pos(n.get('at')) if isinstance(n, dict) else None
            if np_ and n.get('kind'):
                out['npc.%s.%s' % (slug(n['kind']), ci['id'])] = np_
                out.setdefault('npc.' + slug(n['kind']), dict(np_))
    for z in c.get('zones') or []:
        if not isinstance(z, dict) or not z.get('id'):
            continue
        st = pos(z.get('start'))
        if st:
            out['zone.%s.start' % z['id']] = st
            out['waypoint.' + z['id']] = dict(st)
        boss = z.get('boss') if isinstance(z.get('boss'), dict) else {}
        bp = pos(boss.get('at'))
        if bp:
            out['zone.%s.boss' % z['id']] = bp
    # Only the campaign install supplies hunt alternatives for the Archivist.
    hunts = []
    for z in c.get('zones') or []:
        if not isinstance(z, dict) or not z.get('name'):
            continue
        band = z.get('level')
        names = z.get('monsters')
        if (isinstance(band, list) and len(band) == 2 and all(isinstance(n, int) for n in band)
                and isinstance(names, list) and names and all(isinstance(n, str) and n for n in names)):
            hunts.append(dict(name=z['name'], low=band[0], high=band[1], monsters=names))
    if hunts:
        out['tale.hunts'] = {'zones': hunts}
    for w in c.get('waypoints') or []:
        if isinstance(w, dict) and w.get('zone') and pos(w.get('at')):
            out['waypoint.' + w['zone']] = pos(w['at'])
    for g in c.get('gates') or []:
        if isinstance(g, dict) and g.get('id') and pos(g.get('at')):
            out['gate.' + slug(g['id'])] = pos(g['at'])
    for e in c.get('entries') or []:
        if isinstance(e, dict) and e.get('act') and pos(e.get('at')):
            out['entry.' + slug(e['act'])] = pos(e['at'])
    main = out.get('temple.main')

    def town_area(t, ci):
        h = INVASION_HALF
        a = {'from': {'x': t['x'] - h, 'y': t['y'] - h}, 'to': {'x': t['x'] + h, 'y': t['y'] + h}, 'z': t['z'],
             'target': {'x': t['x'], 'y': t['y'], 'z': t['z']}}
        if 'town' in t:
            a['town'] = t['town']
        if (ci or {}).get('name'):
            a['name'] = ci['name']     # the event texts name the campaign city, not the base town of the config
        # O1030: a campaign city is a protection zone end to end, where the merchant's random tile never falls: he
        # stands in his stall of the city's market (worldevents.lua takes merchantSpots first)
        spots = [pos(sh.get('at')) for sh in (ci or {}).get('shops') or [] if isinstance(sh, dict) and
                 sh.get('npc') == MERCHANT and pos(sh.get('at'))]
        if spots:
            a['merchantSpots'] = spots
        return a
    if main:
        out['invasion.main'] = town_area(main, cities[0] if cities else None)
    if len(cities) > 1 and pos(cities[1].get('temple')):
        out['invasion.second'] = town_area(out.get('temple.' + cities[1]['id']) or pos(cities[1]['temple']), cities[1])
    for old, new in ALIASES.items():
        if new in out:
            out.setdefault(old, json.loads(json.dumps(out[new])))
    own = c.get('places') if isinstance(c.get('places'), dict) else {}
    for name, v in own.items():
        p = pos(v)
        if p is not None:
            out[name] = p
        elif isinstance(v, dict):
            out[name] = v
    return out


def poi(manifest, campaign=None):
    """the world's map marks in the format of data/chaos_poi.lua: temples (always shown), hunts and boss rooms"""
    marks = []
    c = campaign if isinstance(campaign, dict) else {}
    cities = [ci for ci in c.get('cities') or [] if isinstance(ci, dict) and pos(ci.get('temple'))]
    if cities:
        for ci in cities:
            p = pos(ci['temple'])
            marks.append(dict(k='temple', n='Temple of %s' % ci.get('name', ci['id']), r=0, **p))
    else:
        for t in (manifest or {}).get('towns') or []:
            p = pos(t.get('temple')) if isinstance(t, dict) else None
            if p:
                marks.append(dict(k='temple', n='Temple of %s' % t.get('name', t.get('id')), r=0, **p))
    for z in c.get('zones') or []:
        if not isinstance(z, dict):
            continue
        st = pos(z.get('start'))
        lv = z.get('level') if isinstance(z.get('level'), list) and len(z['level']) == 2 else None
        if st:
            marks.append(dict(k='hunt', n='%s%s' % (z.get('name', z.get('id')), ' (%d-%d)' % tuple(lv) if lv else ''),
                              r=1, **st))
        boss = z.get('boss') if isinstance(z.get('boss'), dict) else {}
        bp = pos(boss.get('at'))
        if bp:
            marks.append(dict(k='boss', n=str(boss.get('name') or z.get('name') or 'Boss'), r=1, **bp))
    version = hashlib.sha256(json.dumps(marks, sort_keys=True).encode('utf-8')).hexdigest()[:12]
    return {'version': version, 'marks': marks}


def places_table(world_id, manifest, campaign=None):
    return {'schema': SCHEMA, 'world': world_id, 'places': derive(manifest, campaign), 'poi': poi(manifest, campaign)}


def lua_str(s):
    return '"' + ''.join('\\\\' if ch == '\\' else '\\"' if ch == '"' else '\\%03d' % ord(ch) if ord(ch) < 32 or ord(ch) == 127
                         else ch for ch in s) + '"'


LUA_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*$')
LUA_WORDS = {'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function', 'goto', 'if', 'in', 'local',
             'nil', 'not', 'or', 'repeat', 'return', 'then', 'true', 'until', 'while'}


def lua_value(v, indent=''):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(int(v)) if v == int(v) else repr(v)
    if isinstance(v, str):
        return lua_str(v)
    if isinstance(v, (list, tuple)):
        if all(not isinstance(x, (dict, list, tuple)) for x in v):
            return '{' + ', '.join(lua_value(x) for x in v) + '}'
        inner = indent + '\t'
        return '{\n' + ''.join(inner + lua_value(x, inner) + ',\n' for x in v) + indent + '}'
    if isinstance(v, dict):
        flat = all(not isinstance(x, (dict, list, tuple)) for x in v.values())
        parts = []
        for k in sorted(v):
            if v[k] is None:
                continue
            key = k if LUA_NAME.match(k) and k not in LUA_WORDS else '[%s]' % lua_str(k)
            parts.append('%s = %s' % (key, lua_value(v[k], indent + '\t')))
        if flat:
            return '{' + ', '.join(parts) + '}'
        inner = indent + '\t'
        return '{\n' + ''.join('%s%s,\n' % (inner, p) for p in parts) + indent + '}'
    raise ValueError('a value of type %s cannot be written to Lua' % type(v).__name__)


def places_lua(world_id, manifest, campaign=None):
    return ('-- Generated by server/tools/install_world.py (tools/world_places.py, O969) from data/world/%s.json%s; do not\n'
            '-- edit. Read by data/lib/chaos_place.lua: inert while config.lua mapName is not "%s".\n'
            'return %s\n' % (world_id, ' and %s-campaign.json' % world_id if campaign else '', world_id,
                             lua_value(places_table(world_id, manifest, campaign))))


# ------------------------------------------------------------------------------------------------ the config names
def config_names():
    """[(path, line, name)] of every resolver call of the configs (tools/ci/check_world_coords.py reads them)"""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'ci'))
    import check_world_coords as CW
    return CW.place_names()


def need_of(name):
    for row in NEEDS:
        if fnmatch.fnmatchcase(name, row[0]):
            return row
    return None


def uncovered(names=None):
    """the config place names neither derived nor in a NEEDS row"""
    names = config_names() if names is None else names
    return sorted({n for _p, _l, n in names if n not in DERIVED and need_of(n) is None})


def report(manifest, campaign, names=None, log=print):
    names = config_names() if names is None else names
    have = derive(manifest, campaign)
    asked = sorted({n for _p, _l, n in names})
    got = [n for n in asked if n in have]
    lack = [n for n in asked if n not in have]
    log('%d place(s) in the world, %d config name(s): %d provided, %d missing' % (len(have), len(asked), len(got), len(lack)))
    for n in got:
        log('  provided %s' % n)
    by_row = {}
    for n in lack:
        row = need_of(n)
        by_row.setdefault(row[0] if row else '(no NEEDS row)', []).append(n)
    for k in sorted(by_row):
        log('  missing %s: %d name(s)%s' % (k, len(by_row[k]), '' if len(by_row[k]) > 3 else ' (%s)' % ', '.join(by_row[k])))
    return got, lack


def read_world(world_dir):
    sys.path.insert(0, HERE)
    import install_world as IW
    w = IW.find_world(world_dir)
    return w['id'], w['manifest'], w.get('campaign')


def main(argv):
    if '--check' in argv:
        bad = uncovered()
        for n in bad:
            print('a config asks the place %s: neither derived nor in NEEDS (server/tools/world_places.py)' % n)
        print('world places: %d config name(s), %s' % (len({n for _p, _l, n in config_names()}),
                                                     'every one derived or in NEEDS' if not bad else '%d uncovered' % len(bad)))
        return 1 if bad else 0
    if '--needs' in argv:
        for pat, size, purpose, systems in NEEDS:
            print('%s\n  size: %s\n  purpose: %s\n  read by: %s' % (pat, size, purpose, systems))
        return 0
    if '--world' in argv:
        i = argv.index('--world')
        if i + 1 >= len(argv):
            print('--world needs a folder')
            return 2
        wid, man, camp = read_world(argv[i + 1])
        if '--lua' in argv:
            sys.stdout.write(places_lua(wid, man, camp))
        else:
            report(man, camp)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
