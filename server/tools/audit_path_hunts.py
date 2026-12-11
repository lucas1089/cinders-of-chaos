#!/usr/bin/env python3
"""Every hunt the Pathwarden can offer reaches its monsters on foot (O975; server/README.md "Sendas Errantes (O964)").

usage: python3 -I server/tools/audit_path_hunts.py [--check] [--only ID,...] [--jobs N]

The Pathwarden (wandering_paths.lua) offers the planned hunts of server/tools/areaplan/plans/ whose level (the middle of
the band) is at least minHuntLevel; the hunt's arrival is the plan's `arrival` (install_content_areas.py writes it into
data/lib/chaos_hunt_places.lua) and its area is `area.radius` tiles round it, `area.floors` floors up and down
(wandering_paths_core.lua P.area). At startup the server keeps a hunt only when that area holds minSpawns spawn monsters
(O971, P.spawnCounts); it cannot tell whether a player standing on the arrival can walk to them. This audit can: it
compiles each plan (area_plan_compile.compile_plan, at its own origin, as the install does), walks from the arrival over
the plan's walkable tiles (8 neighbours, the holes, ladders, stairs, ramps and teleports of the plan:
area_plan_core.tile_reach) and counts the spawn monsters inside the area on a tile it reaches. A hunt with fewer than
minSpawns is a hunt a player is sent to and cannot play: a sealed camp, an arrival on the wrong floor, a gate.

It also prints the steps from the arrival to the nearest spawn: the live tester run of 2026-12-11 (fourth) rolled
Slagmourn Foundry, whose camp is closed by rock on the west; all 233 of its monsters are reached, the nearest 36 steps
out, past the engine's own path search (100 closed nodes, about 6 steps: helper v65 walks the map's route, O975).

--check exits 1 when a hunt fails (CI). Numbers read from wandering_paths_config.lua, never copied.
"""
import argparse
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
PLANS = os.path.join(HERE, 'areaplan', 'plans')
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'wandering_paths_config.lua')


def read_config(path=CONFIG):
    """minHuntLevel, minSpawns, area radius and floors of wandering_paths_config.lua"""
    text = open(path, encoding='utf-8').read()

    def num(pattern):
        m = re.search(pattern, text)
        if not m:
            raise SystemExit('audit_path_hunts: %s not found in %s' % (pattern, path))
        return int(m.group(1))
    return dict(minHuntLevel=num(r'\n\s*minHuntLevel\s*=\s*(\d+)'), minSpawns=num(r'\n\s*minSpawns\s*=\s*(\d+)'),
                radius=num(r'\n\s*area\s*=\s*\{[^}]*radius\s*=\s*(\d+)'), floors=num(r'\n\s*area\s*=\s*\{[^}]*floors\s*=\s*(\d+)'))


def hunt_level(band):
    """the middle of the band, rounded as P.hunts does"""
    lo, hi = float(band[0]), float(band[1])
    if hi <= 0 or hi < lo:
        hi = lo
    return int((lo + hi) / 2 + 0.5)


def offered(plans_dir=PLANS, cfg=None):
    """[(id, path, level)] of the plans the Pathwarden can offer"""
    cfg = cfg or read_config()
    out = []
    for p in sorted(glob.glob(os.path.join(plans_dir, '*.json'))):
        plan = json.load(open(p))
        lv = hunt_level(plan['level'])
        if lv >= cfg['minHuntLevel']:
            out.append((plan.get('id') or os.path.basename(p)[:-5], p, lv))
    return out


def reach_row(arrival, walk, edges, spawns, cfg):
    """the counts of one hunt: arrival (x, y, z), walk = set of walkable (x, y, z), edges = [(from, to)], spawns =
    [{x, y, z, count}] -> dict(area = spawn monsters in the path's area, reached = those on a tile walked to from the
    arrival, nearest = steps to the nearest reached spawn or None, ok)"""
    import area_plan_core as C
    dist = C.tile_reach(walk, tuple(arrival), (), edges)
    ax, ay, az = arrival
    r, f = cfg['radius'], cfg['floors']
    area = reached = 0
    nearest = None
    for s in spawns:
        t = (s['x'], s['y'], s['z'])
        if abs(t[0] - ax) > r or abs(t[1] - ay) > r or abs(t[2] - az) > f:
            continue
        n = int(s.get('count', 1))
        area += n
        if t in dist:
            reached += n
            nearest = dist[t] if nearest is None else min(nearest, dist[t])
    return dict(area=area, reached=reached, nearest=nearest, arrival_walkable=tuple(arrival) in walk,
                ok=tuple(arrival) in walk and reached >= cfg['minSpawns'])


def import_spawns(plan):
    """the spawn monsters of an imported hunt (area_import.spawn_xml: a point and its pack offsets, on the plan's floor)"""
    z = plan['origin']['z']
    out = []
    for s in plan.get('spawns') or []:
        for p in s.get('points') or []:
            out.append(dict(x=p[0], y=p[1], z=z, count=1 + len(p[2])))
    return out


def audit_plan(args):
    pid, path, lv, cfg = args
    import area_plan_compile as PC
    import area_import
    plan = json.load(open(path))
    if area_import.is_import(plan):
        # an imported hunt (docs/MAP_GUIDE.md "Imported hunts"): its tiles are a cut of a donated map whose walkable test needs the base
        # items, not in git. area_import.extract keeps only the walkable tiles joined to the arrival and lays the spawns on them, so the
        # walk is the spawn points themselves: counted in the area, joined by construction
        spawns = import_spawns(plan)
        arrival = tuple(plan['arrival'])
        walk = {(s['x'], s['y'], s['z']) for s in spawns} | {arrival}
        row = reach_row(arrival, walk, [], spawns, cfg)
        row['reached'] = row['area']
        row['ok'] = row['area'] >= cfg['minSpawns']
        row.update(id=pid, level=lv, arrival=arrival, nearest='imp')
        return row
    res = PC.compile_plan(plan)
    row = reach_row(res['arrival'], res['walk'], res.get('reach_edges') or [], res['spawns'], cfg)
    row.update(id=pid, level=lv, arrival=tuple(res['arrival']))
    return row


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='exit 1 when a hunt fails')
    ap.add_argument('--only', default='', help='these plan ids only (comma separated)')
    ap.add_argument('--jobs', type=int, default=min(8, os.cpu_count() or 1))
    a = ap.parse_args(argv)
    cfg = read_config()
    todo = offered(cfg=cfg)
    if a.only:
        want = set(a.only.split(','))
        todo = [t for t in todo if t[0] in want]
    jobs = [(pid, p, lv, cfg) for pid, p, lv in todo]
    if a.jobs > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=a.jobs) as ex:
            rows = list(ex.map(audit_plan, jobs))
    else:
        rows = [audit_plan(j) for j in jobs]
    bad = [r for r in rows if not r['ok']]
    print('%-24s %5s  %-20s %6s %8s %8s  %s' % ('hunt', 'level', 'arrival', 'area', 'reached', 'nearest', ''))
    for r in rows:
        print('%-24s %5d  %-20s %6d %8d %8s  %s' % (r['id'], r['level'], '%d,%d,%d' % r['arrival'], r['area'], r['reached'],
                                                    '-' if r['nearest'] is None else r['nearest'],
                                                    'ok' if r['ok'] else ('FAIL: the arrival is not walkable' if not r['arrival_walkable']
                                                                          else 'FAIL: under %d monsters on foot' % cfg['minSpawns'])))
    print('%d hunt(s) the Pathwarden can offer (level %d+), %d reach at least %d spawn monsters of their area on foot from the arrival'
          % (len(rows), cfg['minHuntLevel'], len(rows) - len(bad), cfg['minSpawns']))
    if bad:
        print('FAIL: %s' % ', '.join(r['id'] for r in bad))
    return 1 if (a.check and bad) else 0


if __name__ == '__main__':
    sys.exit(main())
