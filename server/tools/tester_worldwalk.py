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
    and, after a target it could not reach, the step to that target, so the walk after it is still tested (each counted)
  * verdict(state, server_errors): PASS / FAIL / INCOMPLETE by the rules below; report_lines(state, ...) the report section

Rules (a target's result):
  ok     reached on foot (the hole and the ladder took the bot to the next floor, the portal put it within LAND of its destination, the NPC
         answered hi, the sealed gate sent it back and the open gate let it through)
  fail   not reached after RETRIES walks (a stuck spot or the way gave out), a floor change that left the bot on its floor, a portal that
         did not move it or put it elsewhere, an NPC that stood there and did not answer, a sealed gate that let it through, an open gate
         that sent it back, the bot standing on no ground
  skip   not a fault of the map: the bot died or left the game twice in the target, the NPC of a system that is off (the Guia das Sendas),
         the run ended first (also counted as not reached)
Verdict: FAIL when a target failed or the server console has a Lua error; INCOMPLETE when no target failed but some were not reached;
PASS when every planned target is ok or a named skip and the console is clean.

Standard library only.
"""
import json
import os
import re

import tester_checks as TX
import tester_explore as TE
import tester_journey as TJ

# ------------------------------------------------------------------------------------------------ numbers
BOTS = 4               # the bots of a world walk unless --count N is given
RETRIES = 2            # walks of one target before it fails (a creature in the way, a leg the engine gave up)
WALKS = 4              # walk_watch calls in one walk while each gets nearer (each is LEG_ROUNDS legs, WALK_BUDGET seconds)
NEAR = 1               # tiles from a plain target that count as there
NEAR_NPC = 3           # tiles from an NPC's spot (it wanders a little; the NPC library hears within 3)
NEAR_BOSS = 6          # tiles from a boss spot: the room is reached, the fight is not this test's
LAND = 2               # tiles from a portal's destination that count as its landing
FINISH = 18             # tiles from the goal on its floor where the last tiles go by `path pos` (the helper's TOWARD.near is 16)
SETTLE = 2.5           # seconds after a step onto a hole, a portal or a gate
ANSWER = 8.0           # seconds to wait for the helper
DEATHS = 2             # deaths or logouts in one target before it is a skip
MAX_TARGETS = 4000     # a world with more targets is cut (said in the plan)
OPTIONAL_NPC = {'wandering_paths': 'the Wandering Paths ship off (live_switches.py switches them on)'}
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
                ts.append(target('%s:portal:%s' % (rid, p.get('target')), 'portal', rid, pos(p['at']), 'portal to %s' % p.get('target'),
                                 to=list(pos(p['to'])), back=list(temple)))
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
                ts.append(target('%s:boss:%s' % (rid, z['id']), 'boss', rid, pos(b['at']), 'boss room of %s' % z.get('name', z['id'])))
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


def row(state, t, result, reason='', bot='', secs=0.0, tries=1):
    d = {'key': t['key'], 'kind': t['kind'], 'region': t['region'], 'name': t.get('n'), 'at': [t['x'], t['y'], t['z']], 'result': result,
         'reason': str(reason)[:160], 'bot': bot, 'secs': int(secs), 'tries': tries}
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


async def walk_to(io, ex, state, t, near):
    """the walk on foot to `t` in up to WALKS calls of tester_explore.walk_watch while each gets nearer, the last tiles by `path pos`;
    -> 'foot' or why not"""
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


async def judge(io, ex, state, t):
    """what the bot does at a reached target and the verdict there: -> (result, reason)"""
    k = t['kind']
    if k == 'npc':
        if await io.npc_hi(t['n'], TE.NPC_WAIT) or await io.npc_hi(t['n'], TE.NPC_WAIT):
            return 'ok', ''
        TE.add_finding(state['explore'], 'an NPC did not answer hi', (t['x'], t['y'], t['z']), t['n'], ex.name)
        return 'fail', 'stood at %s and it did not answer hi twice' % t['n']
    if k == 'hole':
        if not await step_on(io, (t['x'], t['y'], t['z'])):
            return 'fail', 'no step onto the hole from where the walk ended'
        after = await where(io)
        if after is None or after[2] != t['below']:
            TE.add_finding(state['explore'], 'a hole did not take the bot down', (t['x'], t['y'], t['z']), t['n'], ex.name)
            return 'fail', 'the hole left the bot on floor %s' % (after[2] if after else '?')
        return 'ok', ''
    if k == 'portal':
        if not await step_on(io, (t['x'], t['y'], t['z'])):
            return 'fail', 'no step onto the portal from where the walk ended'
        after = await where(io)
        dest = tuple(t['to'])
        ok = after is not None and after[2] == dest[2] and cheb(after, dest) <= LAND
        if not ok:
            TE.add_finding(state['explore'], 'a portal did not lead to its destination', (t['x'], t['y'], t['z']),
                           '%s: landed %s' % (t['n'], after), ex.name)
        await go(io, state, t['back'], 'world walk: back to the portal room after a portal')
        return ('ok', '') if ok else ('fail', 'landed at %s, not within %d of %s' % (after, LAND, list(dest)))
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


async def run_target(io, ex, state, t):
    """one target: the walk on foot (up to RETRIES walks), then its own judgement; -> the row, or {'gone': True} when the bot left the
    game (the target is tried again after the next login; DEATHS of them make it a skip)"""
    t0 = io.now()
    tries, how = 0, 'far'
    if t['kind'] == 'gate':
        walk_t = dict(t, kind='spot', x=t['frm'][0], y=t['frm'][1], z=t['frm'][2])
    else:
        # an NPC by its spot: our own plaza NPCs keep one name in every city, so `path npc NAME` could lead to another city's
        walk_t = dict(t, kind='spot')
    if hasattr(io, 'plan'):
        io.plan(walk_t, None)
    while tries < RETRIES:
        if not io.alive():
            n = state['gone'][t['key']] = state['gone'].get(t['key'], 0) + 1
            state['deaths'] += 1
            if n >= DEATHS:
                return row(state, t, 'skip', 'the bot died or left the game %d times in this target' % n, ex.name, io.now() - t0, tries)
            return {'gone': True}
        tries += 1
        how = await walk_to(io, ex, state, walk_t, near_of(t))
        if how == 'foot':
            break
    if how != 'foot':
        if t.get('optional'):
            return row(state, t, 'skip', '%s (not reached: %s)' % (t['optional'], how), ex.name, io.now() - t0, tries)
        TE.add_finding(state['explore'], 'a place of the world not reached on foot', (t['x'], t['y'], t['z']),
                       '%s (%s)' % (t['n'], how), ex.name)
        r = row(state, t, 'fail', 'not reached on foot after %d walks: %s' % (tries, how), ex.name, io.now() - t0, tries)
        await go(io, state, (t['x'], t['y'], t['z']), 'world walk: to a target the walk did not reach')
        return r
    result, reason = await judge(io, ex, state, t)
    if result == 'fail' and t.get('optional'):
        result, reason = 'skip', '%s (%s)' % (t['optional'], reason)
    return row(state, t, result, reason, ex.name, io.now() - t0, tries)


async def walk_region(io, ex, state, region, resume=None):
    """the bot walks every target of `region` it has not done; -> True when through (False: the bot left the game, the next login goes on)"""
    todo = [t for t in region['targets'] if t['key'] not in state['done']]
    if not todo:
        return True
    here = await where(io)
    done = [t for t in region['targets'] if t['key'] in state['done']]
    # the region's start, or after a new login the last target done in it (the walk from there on is still on foot)
    start = (done[-1]['x'], done[-1]['y'], done[-1]['z']) if done else tuple(region['start'])
    if here is None or here[2] != start[2] or cheb(here, start) > 3:
        await go(io, state, start, 'world walk: to the start of %s' % region['id'])
    for t in todo:
        r = await run_target(io, ex, state, t)
        if r.get('gone'):
            return False
    return True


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
    for r in [r for r in state.get('rows') or [] if r['result'] == 'fail'][:60]:
        out.append('  FAIL %s %s at %s (%s): %s' % (r['kind'], r['name'], ','.join(str(c) for c in r['at']), r['bot'], r['reason']))
    for b, rs in sorted((state.get('split') or {}).items()):
        out.append('  %s walked %s' % (b, ', '.join(rs) or 'nothing'))
    return out


def report_rows(state):
    """the rows for the Markdown report: FAIL first, then skip, then ok"""
    order = {'fail': 0, 'skip': 1, 'ok': 2}
    return sorted(state.get('rows') or [], key=lambda r: (order.get(r['result'], 3), r['region'], r['key']))
