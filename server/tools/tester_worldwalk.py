#!/usr/bin/env python3
"""Whole-world walk of the campaign map (O985, server/README.md "Whole-world walk of the campaign map (O985)"; tests: tester_worldwalk_test.py).

Owner 2026-12-11: the beta plays the campaign world (O968 / O972); install it and pass the bot test over the whole world. This file holds the
plan and the rules; testers.py --worldwalk runs it on bots in game (helper v68 `!tester campaign`, the walk of tester_explore.walk_watch).

  * load_world(server_dir): the installed world (data/world/chaos_world.json when config.lua mapName is its world, the manifest and the
    campaign json beside it), or None on the base map
  * world_marks(world): (temples, hunts) of the world for testers.py setup, in the shapes chaos_poi.lua gives on the base map
  * plan(world): the targets in walk order, by region: a city (its temple, every NPC of the world's files in it, our own NPCs of its plaza,
    every portal of its portal room with the landing checked), an act (the start of every zone, the boss room, every cave link: the hole,
    the cave floor below, the ladder back up; the act gate: sealed, then open), a link area between two continents (the Great Staircase,
    the Descent, the Pass: the floors from the gate of the act before to the first zone after)
  * assign(regions, bots): the regions shared out among the bots, the heaviest first onto the bot with the least to walk
  * walk_region(io, bot, region, state): one bot walks its region on foot; the only teleports are the TEST ONLY step to the region's start
    and, after a target it could not reach, the step to that target, so the walk after it is still tested (each counted;
    never into a boss room: O988 goes back to the zone's start instead)
  * verdict(state, server_errors): PASS / FAIL / INCOMPLETE by the rules below; report_lines(state, ...) the report section

Rules (a target's result):
  ok     reached on foot (the hole and the ladder took the bot to the next floor, the portal put it within LAND of its destination, the NPC
         answered hi, the sealed gate sent it back and the open gate let it through)
  fail   not reached after RETRIES walks (a stuck spot or the way gave out; NO_WAY: the map has no way there, a world fault), a floor change that left the bot on its floor, a portal that
         did not move it or put it elsewhere, an NPC that stood there and did not answer, a sealed gate that let it through, an open gate
         that sent it back, the bot standing on no ground
  skip   not a fault of the map: the bot died or left the game twice in the target, the NPC of a system that is off (the Guia das Sendas),
         the run ended first (also counted as not reached)
Verdict: FAIL when a target failed or the server console has a Lua error; INCOMPLETE when no target failed but some were not reached;
PASS when every planned target is ok or a named skip and the console is clean.

Routes (O988): the live run 48904183289 failed 104 of 143 targets with "no path" in seconds: the plain legs of `path toward` run
on the straight line to the goal and stop at the first wall, river or zone edge. With ROUTES['router'] set (testers.py loads
tester_worldroute.Router from the installed map, numpy) every walk first plans its way on the map (A* over the walkable tiles and
the floor changes) and walks it through waypoints at most LEG tiles apart (O991: each leg one the engine's own search finds,
tester_worldroute.legs); a goal the map itself has no way to is said so ("no way on the
map"), a world fault, not the bot's. The plain legs stay the fallback. An NPC is walked to beside it (the nearest NPC answers a
greeting: chaos_npc_focus.lua), a boss room only to its edge (NEAR_BOSS) and never by the TEST ONLY step (the act boss killed a
bot of that run), and after it the bot goes back to the zone's start.

Rounds (O988): the regions of every bot through, the run goes on until its minutes are over: each bot walks the whole world
again (round 2, 3, ...: the regions of all bots, from its own index on), every target on foot; a target ok in round 1 that fails
later and one that failed and is reached later are counted apart (`again`), the round 1 rows stay the verdict's.

Standard library only (the router's map reading needs numpy; without it the plain legs).
"""
import asyncio
import json
import os
import re

import tester_checks as TX
import tester_core as TC
import tester_explore as TE
import tester_journey as TJ
import tester_worldroute as TWR

# ------------------------------------------------------------------------------------------------ numbers
BOTS = 4               # the bots of a world walk unless --count N is given
RETRIES = 2            # walks of one target before it fails (a creature in the way, a leg the engine gave up)
WALKS = 4              # walk_watch calls in one walk while each gets nearer (each is LEG_ROUNDS legs, WALK_BUDGET seconds)
NEAR = 1               # tiles from a plain target that count as there
NEAR_NPC = 1           # tiles from an NPC's spot: beside it, so it is the nearest NPC and answers (chaos_npc_focus.lua)
TALK_NPC = 3           # ... or, when no way leads beside it (a counter), within the NPC library's talk radius
NEAR_BOSS = 9          # tiles from a boss spot: the edge of its room is reached, the fight is not this test's (O988: no closer)
WP_NEAR = 1            # tiles from a waypoint of a route that count as there
REPLANS = 2            # routes planned in one walk (the second from where the first ended)
LAND = 2               # tiles from a portal's destination that count as its landing
FINISH = 18             # tiles from the goal on its floor where the last tiles go by `path pos` (the helper's TOWARD.near is 16)
SETTLE = 2.5           # seconds after a step onto a hole, a portal or a gate
ANSWER = 8.0           # seconds to wait for the helper
DEATHS = 2             # deaths or logouts in one target before it is a skip
MAX_TARGETS = 4000     # a world with more targets is cut (said in the plan)
AGAIN_KEEP = 400       # rows of the later rounds kept for the report
NO_WAY = 'no way on the map'   # the router found no way: the map's fault, not the bot's
SHORT_ROUND = 120.0    # seconds: a later round faster than this rests REST seconds after it (every target failing at once)
REST = 30.0
OPTIONAL_NPC = {'wandering_paths': 'the Wandering Paths ship off (live_switches.py switches them on)'}
ROUTES = {'router': None}   # the map router of the run (tester_worldroute.Router), set by testers.py; None: the plain legs
KINDS = ('temple', 'npc', 'portal', 'zone', 'boss', 'hole', 'cave', 'ladder', 'gate', 'stairs')


# ------------------------------------------------------------------------------------------------ the installed world
def _json(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def map_name(server_dir):
    try:
        with open(os.path.join(server_dir, 'config.lua'), encoding='latin-1') as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r'^\s*mapName\s*=\s*"([^"]*)"', text, re.M)
    return m.group(1) if m else None


def load_world(server_dir):
    """{'id', 'manifest', 'campaign'} of the generated world config.lua runs (install_world.py's marker names it), else None"""
    if not server_dir:
        return None
    wdir = os.path.join(server_dir, 'data', 'world')
    marker = _json(os.path.join(wdir, 'chaos_world.json'))
    if not marker or not str(marker.get('schema', '')).startswith('chaos-world-install/'):
        return None
    wid = marker.get('world')
    if not isinstance(wid, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', wid) or map_name(server_dir) != wid:
        return None
    man = _json(os.path.join(wdir, wid + '.json'))
    if not man:
        return None
    camp = _json(os.path.join(wdir, wid + '-campaign.json')) or (man.get('campaign') if isinstance(man.get('campaign'), dict) else None)
    return {'id': wid, 'manifest': man, 'campaign': camp, 'spawn': os.path.join(wdir, wid + '-spawn.xml')}


def pos(v):
    """(x, y, z) of [x, y, z] or {x, y, z}, else None"""
    if isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(c, int) and not isinstance(c, bool) for c in v):
        return tuple(v)
    if isinstance(v, dict) and all(isinstance(v.get(k), int) for k in 'xyz'):
        return v['x'], v['y'], v['z']
    return None


def world_marks(world):
    """(temples [(x, y, z)], hunts [(low, high, x, y, z)]) of the world: the city temples (else the manifest towns) and the zone starts with
    their level bands; testers.py setup places the bots by them as it does by data/chaos_poi.lua on the base map"""
    camp = (world or {}).get('campaign') or {}
    man = (world or {}).get('manifest') or {}
    temples = [pos(c.get('temple')) for c in camp.get('cities') or [] if isinstance(c, dict)]
    temples = [t for t in temples if t]
    if not temples:
        temples = [t for t in (pos(x.get('temple')) for x in man.get('towns') or [] if isinstance(x, dict)) if t]
    hunts = []
    for z in camp.get('zones') or []:
        st = pos(z.get('start')) if isinstance(z, dict) else None
        lv = z.get('level') if isinstance(z, dict) else None
        if st and isinstance(lv, list) and len(lv) == 2 and all(isinstance(v, int) for v in lv):
            hunts.append((lv[0], lv[1]) + st)
    return temples, hunts


def facts(world):
    """the key=value lines of tools/ci/live_world.py facts"""
    temples, hunts = world_marks(world)
    camp = world.get('campaign') or {}
    out = ['world=%s' % world['id'], 'map=%s' % world['id']]
    if temples:
        out.append('temple=%d,%d,%d' % temples[0])
    out += ['temples=%d' % len(temples), 'zones=%d' % len(hunts), 'acts=%d' % len(camp.get('acts') or []),
            'gates=%d' % len(camp.get('gates') or []), 'cities=%d' % len(camp.get('cities') or [])]
    return out


# ------------------------------------------------------------------------------------------------ the plan
def target(key, kind, region, at, name=None, **extra):
    t = {'key': key, 'kind': kind, 'k': kind, 'region': region, 'x': at[0], 'y': at[1], 'z': at[2], 'n': name or key}
    t.update(extra)
    return t


def _links_of(man):
    out = []
    for c in man.get('continents') or []:
        for l in (c.get('links') or []) if isinstance(c, dict) else []:
            if isinstance(l, dict):
                out.append(l)
    return out


def plan(world):
    """[{'id', 'kind', 'name', 'start': (x, y, z), 'targets': [...]}] in the order a person meets them; every target has key, kind, region,
    x, y, z, n and what its kind needs (to: a portal's destination; from / to: a gate's sides; below: a hole's floor)"""
    camp = (world or {}).get('campaign') or {}
    man = (world or {}).get('manifest') or {}
    regions = []
    gen_npcs = [n for n in man.get('npcs') or [] if isinstance(n, dict) and pos(n.get('at')) and n.get('name')]
    # O988: a portal room portal of a zone has no engine destination: campaign.lua picks the copy on the step (the party's, else the
    # least full), so the landing is the start of any copy of that zone, not only the one the data names
    lands_of = {}
    for z in camp.get('zones') or []:
        if isinstance(z, dict):
            starts = [list(pos(c['start'])) for c in z.get('copies') or [] if isinstance(c, dict) and pos(c.get('start'))]
            for c in z.get('copies') or []:
                if isinstance(c, dict) and c.get('area') and starts:
                    lands_of[c['area']] = starts
    for c in camp.get('cities') or []:
        if not isinstance(c, dict) or not pos(c.get('temple')):
            continue
        rid = 'city:%s' % c['id']
        temple = pos(c['temple'])
        ts = [target('%s:temple' % rid, 'temple', rid, temple, 'Temple of %s' % c.get('name', c['id']))]
        for n in gen_npcs:
            if n.get('city') == c['id']:
                ts.append(target('%s:npc:%s' % (rid, n['name']), 'npc', rid, pos(n['at']), n['name'], role=n.get('role')))
        for n in c.get('npcs') or []:
            if isinstance(n, dict) and pos(n.get('at')):
                name = n.get('npc') or n.get('name')
                ts.append(target('%s:npc:%s' % (rid, name), 'npc', rid, pos(n['at']), name, role=n.get('kind'),
                                 optional=OPTIONAL_NPC.get(n.get('kind'))))
        for p in c.get('tp_portals') or []:
            if isinstance(p, dict) and pos(p.get('at')) and pos(p.get('to')):
                lands = lands_of.get(p.get('target')) if p.get('kind', 'zone') == 'zone' else None
                ts.append(target('%s:portal:%s' % (rid, p.get('target')), 'portal', rid, pos(p['at']), 'portal to %s' % p.get('target'),
                                 to=list(pos(p['to'])), back=list(temple), lands=lands or [list(pos(p['to']))]))
        regions.append({'id': rid, 'kind': 'city', 'name': c.get('name', c['id']), 'start': temple, 'targets': ts})
    zones = {z['id']: z for z in camp.get('zones') or [] if isinstance(z, dict) and z.get('id')}
    links = _links_of(man)
    gates = [g for g in camp.get('gates') or [] if isinstance(g, dict) and pos(g.get('at'))]
    stairs = [s for s in camp.get('stairs') or [] if isinstance(s, dict)]
    for act in camp.get('acts') or []:
        if not isinstance(act, dict):
            continue
        rid = 'act:%s' % act['id']
        ts = []
        zs = [zones[z] for z in act.get('zones') or [] if z in zones and pos(zones[z].get('start'))]
        if not zs:
            continue
        seen = set()
        for z in zs:
            ts.append(target('%s:zone:%s' % (rid, z['id']), 'zone', rid, pos(z['start']), z.get('name', z['id'])))
            for l in links:
                if z['id'] not in (l.get('zones') or []) or l.get('id') in seen:
                    continue
                seen.add(l.get('id'))
                holes = [pos(h) for h in l.get('holes') or []]
                ladders = [pos(h) for h in l.get('ladders') or []]
                # hole k down, the cave walked to the ladder of the other end, up there (the generator lays a ladder under each hole)
                for k, h in enumerate(holes):
                    ld = ladders[(k + 1) % len(ladders)] if ladders else None
                    if not h or not ld:
                        continue
                    lk = '%s:%s:%d' % (rid, l.get('id'), k)
                    ts.append(target(lk + ':hole', 'hole', rid, h, 'hole of %s' % l.get('id'), below=h[2] + 1))
                    ts.append(target(lk + ':cave', 'cave', rid, ld, 'cave floor at the ladder of %s' % l.get('id')))
                    ts.append(target(lk + ':ladder', 'ladder', rid, (ld[0], ld[1], ld[2] - 1), 'ladder up of %s' % l.get('id'),
                                     ladder=list(ld)))
            b = z.get('boss') if isinstance(z.get('boss'), dict) else None
            if b and pos(b.get('at')):
                ts.append(target('%s:boss:%s' % (rid, z['id']), 'boss', rid, pos(b['at']), 'boss room of %s' % z.get('name', z['id']),
                                 back=list(pos(z['start']))))
        for g in gates:
            if g.get('from_act') == act['id'] and pos(g.get('from')) and pos(g.get('to')):
                ts.append(target('%s:gate:%s' % (rid, g.get('id')), 'gate', rid, pos(g['at']), 'gate %s' % g.get('id'),
                                 frm=list(pos(g['from'])), to=list(pos(g['to']))))
        regions.append({'id': rid, 'kind': 'act', 'name': act.get('name', act['id']), 'start': pos(zs[0]['start']), 'targets': ts})
    acts = [a for a in camp.get('acts') or [] if isinstance(a, dict)]
    for s in stairs:
        # a crossing: from the last zone of the act before (else the far side of its gate) up or down the stairs to the act's first zone
        k = next((i for i, a in enumerate(acts) if a.get('id') == s.get('act')), None)
        if k is None:
            continue
        nxt = next((zones[z] for z in (acts[k].get('zones') or [])[:1] if z in zones and pos(zones[z].get('start'))), None)
        before = [zones[z] for z in (acts[k - 1].get('zones') or []) if z in zones and pos(zones[z].get('start'))] if k > 0 else []
        gate = next((g for g in gates if g.get('to_act') == s.get('act') and pos(g.get('to'))), None)
        start = pos(gate['to']) if gate else (pos(before[-1]['start']) if before else None)
        if not nxt or not start:
            continue
        rid = 'stairs:%s' % s.get('id')
        ts = [target('%s:across' % rid, 'stairs', rid, pos(nxt['start']), '%s to %s' % (s.get('name', s.get('id')), nxt.get('name', nxt['id'])),
                     floors=list(s.get('z') or []))]
        regions.append({'id': rid, 'kind': 'stairs', 'name': s.get('name', s.get('id')), 'start': start, 'targets': ts})
    n = 0
    for r in regions:
        r['targets'] = r['targets'][:max(0, MAX_TARGETS - n)]
        n += len(r['targets'])
    return [r for r in regions if r['targets']]


def weight(region):
    """the walk a region asks, in plain units: a target, more for one that crosses a floor or a long way"""
    w = 0
    for t in region['targets']:
        w += {'stairs': 6, 'zone': 3, 'boss': 3, 'gate': 3, 'portal': 2}.get(t['kind'], 1)
    return w


def assign(regions, bots):
    """{bot name: [region ids]}: the heaviest region first, each onto the bot with the least to walk (ties by the bot's order); the same
    regions and bots give the same split"""
    out = {b: [] for b in bots}
    if not bots:
        return out
    load = {b: 0 for b in bots}
    for r in sorted(regions, key=lambda r: (-weight(r), r['id'])):
        b = min(bots, key=lambda b: (load[b], bots.index(b)))
        out[b].append(r['id'])
        load[b] += weight(r)
    for b in bots:   # each bot walks its regions in the world's order
        order = [r['id'] for r in regions]
        out[b].sort(key=order.index)
    return out


def new_state(regions, split):
    return {'regions': [{k: r[k] for k in ('id', 'kind', 'name', 'start')} for r in regions], 'split': split,
            'planned': sum(len(r['targets']) for r in regions), 'rows': [], 'teleports': 0, 'deaths': 0, 'explore': TE.new_world(),
            'done': {}, 'gone': {}}


def row(state, t, result, reason='', bot='', secs=0.0, tries=1, again=0):
    """a target's result. Round 1 (again 0) is the verdict's row; a later round (again N) is kept apart in state['again'] (the last
    AGAIN_KEEP rows) and counted, with the targets whose result changed from round 1 in state['changed']"""
    d = {'key': t['key'], 'kind': t['kind'], 'region': t['region'], 'name': t.get('n'), 'at': [t['x'], t['y'], t['z']], 'result': result,
         'reason': str(reason)[:160], 'bot': bot, 'secs': int(secs), 'tries': tries}
    if again:
        d['round'] = again
        ag = state.setdefault('again', [])
        ag.append(d)
        del ag[:-AGAIN_KEEP]
        c = state.setdefault('again_counts', {'ok': 0, 'fail': 0, 'skip': 0})
        c[result] = c.get(result, 0) + 1
        first = state['done'].get(t['key'])
        if first in ('ok', 'fail') and result in ('ok', 'fail') and first != result:
            ch = state.setdefault('changed', {})
            ch[t['key']] = dict(d, first=first)
        return d
    state['rows'].append(d)
    state['done'][t['key']] = result
    return d


# ------------------------------------------------------------------------------------------------ in game
def cheb(a, b):
    return TE.cheb(a, b)


async def where(io):
    """the bot's tile (helper `campaign state`), or None"""
    r = await io.helper('campaign state', 'campaign', ANSWER)
    return TE.pos_of(r.get('pos')) if isinstance(r, dict) else None


async def go(io, state, at, why):
    """the TEST ONLY step to a free tile beside `at` (helper `campaign go`), counted; -> the new tile or None"""
    r = await io.helper('campaign go %d %d %d' % tuple(at), 'campaign', ANSWER)
    state['teleports'] += 1
    TE.note_fallback(state['explore'], why)
    if not isinstance(r, dict) or r.get('err'):
        return None
    await io.sleep(0.5)
    return TE.pos_of(r.get('pos'))


async def finish(io, goal, near):
    """the last tiles by `path pos` (the engine's path to within one tile of the goal): `path toward` takes no teleport, hole or stair
    as its goal, so the walk to one ends here; -> 'foot' or why not"""
    for _ in range(3):
        r = await io.helper('path pos %d %d %d' % tuple(goal), 'path', ANSWER)
        if not isinstance(r, dict):
            return 'no answer'
        if r.get('here') or (r.get('dist') is not None and r['dist'] <= max(1, near)):
            return 'foot'
        if r.get('err'):
            return str(r['err'])[:40]
        steps = TX.raid_path_steps(r.get('path'))
        if not steps:
            return 'an empty path'
        await io.walk(steps)
    return 'far'


def route_stats(state):
    return state.setdefault('routes', {'planned': 0, 'none': 0, 'walked': 0, 'doors': 0, 'replans': 0, 'plain': 0, 'misread': 0})


def route_legs(router, here, goal, near):
    """the route and its waypoints: legs the engine's own search finds (tester_worldroute.legs, O991); (None, []) with no route"""
    path = router.route(here, goal, near)
    if path is None:
        return None, []
    return path, TWR.legs(path, router.walkable, router.doors)


async def plan_route(router, here, goal, near):
    """route_legs in a worker thread (a long way over a continent takes a few seconds; the other bots walk on meanwhile)"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, route_legs, router, here, goal, near)


async def walk_route(io, ex, state, t, near):
    """O988: the walk by the map's route (ROUTES['router']): planned from where the bot stands, walked waypoint by waypoint by
    tester_explore.walk_watch, a closed door on the way opened by use; up to REPLANS plans. -> 'foot', NO_WAY (no route on the map),
    why not, or None without a router"""
    router = ROUTES.get('router')
    if router is None:
        return None
    rs = route_stats(state)
    goal = (t['x'], t['y'], t['z'])
    how = 'far'
    for k in range(REPLANS):
        here = await where(io)
        if here is None:
            return 'no answer'
        if here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
            return 'foot'
        path, wps = await plan_route(router, here, goal, near)
        rs['planned'] += 1
        if k:
            rs['replans'] += 1
        if path is None:
            rs['none'] += 1
            return NO_WAY
        rs['walked'] += 1
        how = 'foot'
        for wp in wps:
            if not io.alive():
                return 'gone'
            door = router.door(wp)
            if door is not None:
                rs['doors'] += 1
                await io.use_at(wp, door[0], door[1], 0.8)
            how = await TE.walk_watch(io, ex, state['explore'], dict(t, kind='spot', x=wp[0], y=wp[1], z=wp[2]),
                                      0 if door is not None else WP_NEAR)
            if how != 'foot':
                at = await where(io)
                if at is not None and at[2] == wp[2] and cheb(at, wp) <= WP_NEAR:
                    how = 'foot'
                    continue
                break
        if how == 'foot':
            here = await where(io)
            if here is not None and here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
                return 'foot'
            if here is not None and here[2] == goal[2] and cheb(here, goal) <= FINISH:
                return await finish(io, goal, near)
            how = 'far'
    return how


async def walk_to(io, ex, state, t, near):
    """the walk on foot to `t`: by the map's route when the run has one (walk_route), else (or when the route was walked and gave
    out) in up to WALKS calls of tester_explore.walk_watch while each gets nearer, the last tiles by `path pos`; -> 'foot' or why not"""
    routed = await walk_route(io, ex, state, t, near)
    if routed == 'foot' or routed == 'gone':
        return routed
    if routed is not None:
        route_stats(state)['plain'] += 1
    how = await walk_plain(io, ex, state, t, near)
    if routed == NO_WAY:
        if how == 'foot':   # the plain legs found a way the router did not: the router misread a tile (the report counts it)
            route_stats(state)['misread'] += 1
            return how
        return NO_WAY
    return how


async def walk_plain(io, ex, state, t, near):
    """the plain legs: up to WALKS calls of tester_explore.walk_watch while each gets nearer, the last tiles by `path pos`"""
    best, how = None, 'far'
    goal = (t['x'], t['y'], t['z'])
    for _ in range(WALKS):
        how = await TE.walk_watch(io, ex, state['explore'], t, near)
        if how == 'foot':
            return how
        here = await where(io)
        if here is None:
            return 'no answer'
        if here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
            return 'foot'
        if here[2] == goal[2] and cheb(here, goal) <= FINISH:
            return await finish(io, goal, near)
        if how != 'far':
            return how
        d = cheb(here, goal) + 100 * abs(here[2] - goal[2])
        if best is not None and d >= best:
            return 'far'
        best = d
    return how


async def step_on(io, at):
    """from beside `at` onto it; -> True when a step was sent"""
    here = await where(io)
    steps = TJ.step_toward(here, tuple(at))
    if not steps:
        return False
    for dx, dy in steps:
        await io.step(dx, dy)
        await io.sleep(0.35)
    await io.sleep(SETTLE)
    return True


def heard_since(io, n0):
    """O991: the newest server text the bot read after its counter stood at n0 ('' when none): a refused
    portal or hole (campaign.lua X.enter: every copy full, a sealed act) sends the bot back beside it with a
    line that says why, and the report row carries it"""
    recent, n = getattr(io, 'recent', None) or [], getattr(io, 'recent_n', 0)
    new = recent[-(n - n0):] if n > n0 else []
    for text in reversed(new):
        if text and TC.classify(text)[0] != 'helper':
            return text.strip()[:140]
    return ''


def said(io, n0):
    text = heard_since(io, n0)
    return '; the server said: %s' % text if text else ''


async def judge(io, ex, state, t):
    """what the bot does at a reached target and the verdict there: -> (result, reason)"""
    k = t['kind']
    if k == 'npc':
        if await io.npc_hi(t['n'], TE.NPC_WAIT) or await io.npc_hi(t['n'], TE.NPC_WAIT):
            return 'ok', ''
        TE.add_finding(state['explore'], 'an NPC did not answer hi', (t['x'], t['y'], t['z']), t['n'], ex.name)
        return 'fail', 'stood at %s and it did not answer hi twice' % t['n']
    if k == 'hole':
        n0 = getattr(io, 'recent_n', 0)
        if not await step_on(io, (t['x'], t['y'], t['z'])):
            return 'fail', 'no step onto the hole from where the walk ended'
        after = await where(io)
        if after is None or after[2] != t['below']:
            TE.add_finding(state['explore'], 'a hole did not take the bot down', (t['x'], t['y'], t['z']), t['n'], ex.name)
            return 'fail', 'the hole left the bot on floor %s%s' % (after[2] if after else '?', said(io, n0))
        return 'ok', ''
    if k == 'portal':
        n0 = getattr(io, 'recent_n', 0)
        if not await step_on(io, (t['x'], t['y'], t['z'])):
            return 'fail', 'no step onto the portal from where the walk ended'
        after = await where(io)
        dest = tuple(t['to'])
        lands = [tuple(q) for q in t.get('lands') or [t['to']]]
        ok = after is not None and any(after[2] == q[2] and cheb(after, q) <= LAND for q in lands)
        why = '' if ok else said(io, n0)
        if not ok:
            TE.add_finding(state['explore'], 'a portal did not lead to its destination', (t['x'], t['y'], t['z']),
                           '%s: landed %s' % (t['n'], after), ex.name)
        await go(io, state, t['back'], 'world walk: back to the portal room after a portal')
        return ('ok', '') if ok else ('fail', 'landed at %s, not within %d of %s%s%s' % (
            after, LAND, list(dest), ' or the start of another copy of its zone' if len(lands) > 1 else '', why))
    if k == 'gate':
        return await judge_gate(io, ex, state, t)
    if k in ('zone', 'temple', 'boss'):
        here = await where(io)
        if here is not None:
            st = await io.helper('explore 1', 'explore', ANSWER)
            if isinstance(st, dict) and st.get('ground') is False:
                TE.add_finding(state['explore'], 'the bot stands on no ground', here, t['n'], ex.name)
                return 'fail', 'on no ground'
    return 'ok', ''


async def judge_gate(io, ex, state, t):
    """the act gate: from its `from` side, sealed (the helper's `campaign seal`) it must send the bot back; open (`campaign open`) it must
    let it through to the `to` side. The bot's mark is left open after, so the walk goes on"""
    frm, at, to = tuple(t['frm']), (t['x'], t['y'], t['z']), tuple(t['to'])
    here = await where(io)
    if here is not None and here != frm and here[2] == frm[2] and cheb(here, frm) <= 1:
        await step_on(io, frm)
        here = await where(io)
    if here != frm:
        return 'fail', 'the bot could not stand on the gate\'s near side %s (at %s)' % (list(frm), here)
    await io.helper('campaign seal', 'campaign', ANSWER)
    await step_on(io, at)
    sealed_at = await where(io)
    sealed_ok = sealed_at is not None and sealed_at not in (at, to)
    await io.helper('campaign open', 'campaign', ANSWER)
    if sealed_at != frm and sealed_at is not None and cheb(sealed_at, frm) <= 1:
        await step_on(io, frm)
    await step_on(io, at)
    here = await where(io)
    if here == at:
        await step_on(io, to)
    after = await where(io)
    open_ok = after is not None and after[2] == to[2] and cheb(after, to) <= 1 and after not in (frm, at)
    if not sealed_ok:
        TE.add_finding(state['explore'], 'a sealed act gate let the bot through', at, t['n'], ex.name)
    if not open_ok:
        TE.add_finding(state['explore'], 'an open act gate sent the bot back', at, t['n'], ex.name)
    if sealed_ok and open_ok:
        return 'ok', ''
    return 'fail', '; '.join(x for x in ('sealed it let the bot through (at %s)' % (sealed_at,) if not sealed_ok else '',
                                          'open it left the bot at %s' % (after,) if not open_ok else '') if x)


def near_of(t):
    return {'npc': NEAR_NPC, 'boss': NEAR_BOSS, 'gate': 1}.get(t['kind'], NEAR)


async def run_target(io, ex, state, t, again=0):
    """one target: the walk on foot (up to RETRIES walks), then its own judgement; -> the row, or {'gone': True} when the bot left the
    game (the target is tried again after the next login; DEATHS of them make it a skip). `again`: the round of a later walk (row)"""
    t0 = io.now()
    tries, how = 0, 'far'
    if t['kind'] == 'gate':
        walk_t = dict(t, kind='spot', x=t['frm'][0], y=t['frm'][1], z=t['frm'][2])
    else:
        # an NPC by its spot: our own plaza NPCs keep one name in every city, so `path npc NAME` could lead to another city's
        walk_t = dict(t, kind='spot')
    if hasattr(io, 'plan'):
        io.plan(walk_t, None)
    gone = state['gone'] if not again else state.setdefault('gone_again', {})
    while tries < RETRIES:
        if not io.alive():
            n = gone[t['key']] = gone.get(t['key'], 0) + 1
            state['deaths'] += 1
            if n >= DEATHS:
                return row(state, t, 'skip', 'the bot died or left the game %d times in this target' % n, ex.name, io.now() - t0, tries,
                           again)
            return {'gone': True}
        tries += 1
        how = await walk_to(io, ex, state, walk_t, near_of(t))
        if how in ('foot', NO_WAY):
            break
    if how != 'foot' and t['kind'] == 'npc' and io.alive():
        # O988: a counter between: no way beside the NPC, within the talk radius it is still greeted
        here = await where(io)
        if here is not None and here[2] == t['z'] and cheb(here, (t['x'], t['y'], t['z'])) <= TALK_NPC:
            how = 'foot'
        else:
            how = await walk_to(io, ex, state, walk_t, TALK_NPC)
    if how != 'foot':
        if t.get('optional'):
            return row(state, t, 'skip', '%s (not reached: %s)' % (t['optional'], how), ex.name, io.now() - t0, tries, again)
        if not again:
            TE.add_finding(state['explore'], 'a place of the world not reached on foot', (t['x'], t['y'], t['z']),
                           '%s (%s)' % (t['n'], how), ex.name)
        why = ('the map has no way on foot there from where the bot stood (a world fault)' if how == NO_WAY
               else 'not reached on foot after %d walks: %s' % (tries, how))
        r = row(state, t, 'fail', why, ex.name, io.now() - t0, tries, again)
        if t['kind'] == 'boss':   # O988: never the TEST ONLY step into a boss room (the act boss killed a bot of run 48904183289)
            if t.get('back'):
                await go(io, state, t['back'], 'world walk: back to the zone start after a boss room')
        else:
            await go(io, state, (t['x'], t['y'], t['z']), 'world walk: to a target the walk did not reach')
        return r
    result, reason = await judge(io, ex, state, t)
    if result == 'fail' and t.get('optional'):
        result, reason = 'skip', '%s (%s)' % (t['optional'], reason)
    r = row(state, t, result, reason, ex.name, io.now() - t0, tries, again)
    if t['kind'] == 'boss' and t.get('back'):   # the edge of the room reached: away before the boss sees the bot
        await go(io, state, t['back'], 'world walk: back to the zone start after a boss room')
    return r


async def walk_region(io, ex, state, region, again=0, keys=None):
    """the bot walks every target of `region` it has not done; -> True when through (False: the bot left the game, the next login goes on).
    A later round (`again` N, O988) walks every target again; `keys` holds the targets done in that round (kept by the caller)"""
    keys = keys if keys is not None else set()
    book = keys if again else state['done']
    todo = [t for t in region['targets'] if t['key'] not in book]
    if not todo:
        return True
    here = await where(io)
    done = [t for t in region['targets'] if t['key'] in book]
    # the region's start, or after a new login the last target done in it (the walk from there on is still on foot)
    start = (done[-1]['x'], done[-1]['y'], done[-1]['z']) if done else tuple(region['start'])
    if done and done[-1]['kind'] == 'boss' and done[-1].get('back'):
        start = tuple(done[-1]['back'])
    if here is None or here[2] != start[2] or cheb(here, start) > 3:
        await go(io, state, start, 'world walk: to the start of %s' % region['id'])
    for t in todo:
        r = await run_target(io, ex, state, t, again)
        if r.get('gone'):
            return False
        if again:
            keys.add(t['key'])
    return True


def round_order(region_ids, index):
    """the regions of a later round: every region of the world, from the bot's own index on (the bots spread over the world)"""
    ids = list(region_ids)
    if not ids:
        return []
    k = index % len(ids)
    return ids[k:] + ids[:k]


def not_reached(state, regions):
    """the planned targets with no result (the run ended first): rows 'skip' with the reason, counted apart"""
    left = 0
    for r in regions:
        for t in r['targets']:
            if t['key'] not in state['done']:
                row(state, t, 'skip', 'not reached: the run ended first', '', 0, 0)
                state['done'][t['key']] = 'not reached'
                left += 1
    state['not_reached'] = left
    return left


# ------------------------------------------------------------------------------------------------ verdict and report
def totals(state):
    out = {'ok': 0, 'fail': 0, 'skip': 0}
    for r in state.get('rows') or []:
        out[r['result']] = out.get(r['result'], 0) + 1
    out['not reached'] = int(state.get('not_reached') or 0)
    out['planned'] = int(state.get('planned') or 0)
    return out


def verdict(state, server_errors=0):
    """('PASS' | 'FAIL' | 'INCOMPLETE', reasons)"""
    if not state or not state.get('planned'):
        return 'FAIL', ['no target planned: no campaign world on the server, or its data has no city, act or zone']
    t = totals(state)
    why = []
    if t['fail']:
        why.append('%d target(s) failed' % t['fail'])
    if server_errors:
        why.append('%d Lua error group(s) in the server console' % server_errors)
    if why:
        return 'FAIL', why
    if t['not reached']:
        return 'INCOMPLETE', ['%d of %d target(s) not reached before the run ended' % (t['not reached'], t['planned'])]
    return 'PASS', ['every one of %d target(s) ok or a named skip, the console clean' % t['planned']]


def report_lines(state, server_errors=0):
    if not state:
        return []
    v, why = verdict(state, server_errors)
    t = totals(state)
    out = ['', '== Whole-world walk of the campaign map (O985) ==', 'verdict: %s (%s)' % (v, '; '.join(why)),
           'targets: %d planned, %d ok, %d fail, %d skip (%d of them not reached); %d TEST ONLY teleports, %d deaths' % (
               t['planned'], t['ok'], t['fail'], t['skip'], t['not reached'], int(state.get('teleports') or 0), int(state.get('deaths') or 0))]
    by = {}
    for r in state.get('rows') or []:
        b = by.setdefault(r['kind'], {'ok': 0, 'fail': 0, 'skip': 0})
        b[r['result']] = b.get(r['result'], 0) + 1
    for k in KINDS:
        if k in by:
            out.append('  %-7s ok %d, fail %d, skip %d' % (k, by[k]['ok'], by[k]['fail'], by[k]['skip']))
    rs = state.get('routes')
    if rs:
        out.append('routes (O988): %d planned, %d walked, %d with no way on the map, %d replans, %d doors opened, %d walks on the '
                   'plain legs after a route, %d reached by the plain legs where the map had no way (router misread)' % (
                       rs['planned'], rs['walked'], rs['none'], rs['replans'], rs['doors'], rs['plain'], rs['misread']))
    else:
        out.append('routes (O988): none (no map router: the plain legs of `path toward`)')
    rounds = state.get('rounds') or {}
    ac = state.get('again_counts') or {}
    if rounds or ac:
        out.append('later rounds (O988): %s; targets walked again: ok %d, fail %d, skip %d; %d changed from round 1' % (
            ', '.join('%s %d' % (b, n) for b, n in sorted(rounds.items())) or 'none',
            ac.get('ok', 0), ac.get('fail', 0), ac.get('skip', 0), len(state.get('changed') or {})))
        for d in list((state.get('changed') or {}).values())[:30]:
            out.append('  CHANGED %s %s at %s: round 1 %s, round %d %s (%s)' % (
                d['kind'], d['name'], ','.join(str(c) for c in d['at']), d['first'], d['round'], d['result'], d['reason'] or 'ok'))
    for r in [r for r in state.get('rows') or [] if r['result'] == 'fail'][:60]:
        out.append('  FAIL %s %s at %s (%s): %s' % (r['kind'], r['name'], ','.join(str(c) for c in r['at']), r['bot'], r['reason']))
    for b, rs in sorted((state.get('split') or {}).items()):
        out.append('  %s walked %s' % (b, ', '.join(rs) or 'nothing'))
    return out


def report_rows(state):
    """the rows for the Markdown report: FAIL first, then skip, then ok"""
    order = {'fail': 0, 'skip': 1, 'ok': 2}
    return sorted(state.get('rows') or [], key=lambda r: (order.get(r['result'], 3), r['region'], r['key']))
