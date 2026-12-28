#!/usr/bin/env python3
"""The Forge's questions to the world generator about a campaign spec (O1085). The spec comes on stdin, the answer goes out as JSON.

  python3 -I tools/forge/campaign_check.py REPO facts            errors, the layout and what every zone gets, nothing compiled (seconds)
  python3 -I tools/forge/campaign_check.py REPO seed             the next seed whose layout has room for every area
  python3 -I tools/forge/campaign_check.py REPO zones ID,ID,...  these zones compiled as the world compiles them, each through campaign_audit.py

The map tile rules are left out of a zone alone: its edge pieces belong to the land the world lays round it. campaign_audit.py holds them.

Both run the real build (world_campaign.py) up to its zones: the compiles are caught, so a zone gets the box, biome, monsters, sides and
seeds it has in the world. The cities stand as an empty teleport room meanwhile: a zone only names the tile its exit leads to."""
import json
import os
import sys
import time
from pathlib import Path


class Caught(Exception):
    """the build has said what every zone gets; the rest of the world is not wanted"""


class Cities(dict):
    """what the city compiles answer here: a square at the city's own place, open only where a traveller arrives"""

    def __init__(self, items):
        super().__init__()
        self.at = {it[0]: it[4][2] if it[0][0] == 'city' else None for it in items}

    def __missing__(self, key):
        import campaign_square as SQ
        x1, y1, x2, y2 = self.at[key]
        x, y = (x1 + x2) // 2, (y1 + y2) // 2
        room = (x, y, x + SQ.MAIN[0] - 1, y + SQ.MAIN[1] - 1, 7)
        return {'id': key[2]}, {'zrect': {'tproom': room}, 'walk': {SQ.landing(room, main) for main in (True, False)}}, set(), set()


def caught(WC, WG, spec):
    """[(key, weight, step, compile function, arguments)] of every zone, in play order"""
    seen, real = [], WC._run_batch

    def batch(ex, items, step):
        if not seen:
            seen.append(None)
            return Cities(items)
        seen[0] = [it for it in items if it[0][0] == 'zone']
        raise Caught()
    WC._run_batch = batch
    try:
        WC._build_campaign(spec, log=lambda *_a: None)
    except Caught:
        pass
    finally:
        WC._run_batch = real
    return sorted(seen[0], key=lambda it: it[0])


FIELDS = ('cz', 'box', 'z0', 'biome', 'kind', 'seed', 'monsters', 'entry', 'exit', 'landing', 'theme', 'cont_theme', 'state', 'boss', 'target', 'band')


def facts(spec, WG, WC, AU):
    errors = WG.spec_errors(spec)
    if not errors:
        errors = WC.layout_errors(spec)
    out = {'errors': errors, 'zones': {}, 'boxes': {}, 'rects': []}
    AH = __import__('audit_hunts')
    if errors:
        return out
    sp = dict(spec, _seed=spec.get('seed', 1))
    lay = WC.WCN.grow_layout(sp, WC.districts_of, WC.DISTRICT_SIZE, WC.WCN.continent_knobs(WC.WCN.load_profile()))
    out['boxes'] = {k: {'box': list(b), 'act': lay['meta'][k]['act'], 'cont': lay['meta'][k]['cont'], 'kind': lay['meta'][k]['kind'], 'from': lay['anchor'].get(k)} for k, b in lay['boxes'].items()}
    out['rects'] = [{'id': c['id'], 'box': list(c['rect'])} for c in lay['conts']]
    try:
        items = [dict(zip(FIELDS, it[4])) for it in caught(WC, WG, spec)]
    except WG.WorldError as e:
        out['errors'] = [str(e)]
        return out
    mons, summons = WC.C.monsters(), AU.monster_summons()
    acts = {z['id']: a for c in spec['campaign']['continents'] for a in c['acts'] for z in a['zones']}
    order = [a['id'] for c in spec['campaign']['continents'] for a in c['acts']]
    wants = {z['cz']['id']: AU.expand_summons(z['monsters'], summons) for z in items}
    oh = AU.OneHit()
    hits = oh.rows([(m, z['band'][0]) for z in items for m in wants[z['cz']['id']]])
    prev, prev_cont = None, None
    for z in items:
        cz, act = z['cz'], acts[z['cz']['id']]
        lv = sorted((mons.get(m.lower()) or {}).get('level') or 0 for m in z['monsters'])
        median = lv[len(lv) // 2] if lv else 0
        rows = [r for r in (hits.get((m, z['band'][0])) for m in wants[cz['id']]) if r]
        worst = max(rows, key=lambda r: r['share'], default=None)
        now = {'median': median, 'm': {'per100': WC.DENSITY_GOAL}}
        step = AU.step_verdict(prev if prev_cont == z['cont_theme'] else None, now)
        players, _target = WC.zone_density(spec, act, cz)
        copies = WC.zone_copies(spec, act, cz)
        bad = []
        in_share, far, _m = AH.band_fit(lv, *z['band'])
        if lv and (in_share < AH.IN_SHARE or far >= AH.FAR_SHARE):
            bad.append(['band', '%d' % median, '%d-%d' % tuple(z['band'])])
        if step in AU.STEP_FAIL:
            bad.append(['step', '%d' % prev['median'], '%d' % median])
        if worst and worst['share'] > worst['limit'] + 1e-9:
            bad.append(['onehit', worst['name'], '%d' % round(100 * worst['share'])])
        need = AU.LAUNCH_PLAYERS if order.index(act['id']) < AU.LAUNCH_ACTS else AU.ZONE_PLAYERS
        if copies * players < need:
            bad.append(['players', '%d' % (copies * players), '%d' % need])
        if cz.get('boss') and not z['boss']:
            bad.append(['nofile', cz['boss'], ''])
        if cz['id'] == act['zones'][-1]['id'] and not cz.get('boss'):
            bad.append(['noboss', '', ''])
        for m in cz.get('monsters') or []:
            if m.lower() not in mons:
                bad.append(['unknown', m, ''])
        out['zones'][cz['id']] = {
            'biome': z['biome'], 'kind': z['kind'], 'wanted': cz['biome'][0], 'monsters': [{'name': m, 'level': (mons.get(m.lower()) or {}).get('level') or 0} for m in z['monsters']],
            'median': median, 'step': step, 'onehit': round(100 * worst['share']) if worst else None, 'copies': copies, 'players': players, 'capacity': copies * players, 'target': z['target'], 'bad': bad}
        prev, prev_cont = now, z['cont_theme']
    return out


def seed(spec, WG, WC):
    """a layout is drawn from the seed: the first one after this spec's own that has no error, for half a minute"""
    errors, end, k = WG.spec_errors(spec), time.time() + 30, spec.get('seed', 1)
    while not errors and time.time() < end:
        k += 1
        if not WC.layout_errors(dict(spec, seed=k)):
            return {'seed': k, 'errors': []}
    return {'seed': None, 'errors': errors}


def raster(res, z):
    """rows of one floor: # wall or rock, . walkable, ~ protection zone, m a pack, B the boss, blank nothing"""
    pts = [t for t in res['tiles'] if t[2] == z]
    if not pts:
        return None
    x1, y1, x2, y2 = min(t[0] for t in pts), min(t[1] for t in pts), max(t[0] for t in pts), max(t[1] for t in pts)
    grid = [[' '] * (x2 - x1 + 1) for _ in range(y2 - y1 + 1)]
    for t in pts:
        flags = res['tiles'][t].get('flags', 0)
        grid[t[1] - y1][t[0] - x1] = ('~' if flags & 1 else '.') if t in res['walk'] else '#'
    for s in res['spawns']:
        if s['z'] == z:
            grid[s['y'] - y1][s['x'] - x1] = 'm'
    b = res.get('boss')
    if b and b['z'] == z:
        grid[b['y'] - y1][b['x'] - x1] = 'B'
    return {'z': z, 'rows': [''.join(r) for r in grid]}


def zones(spec, want, WG, WC, AU):
    """each wanted zone through the audit of the campaign, as a world of its own"""
    items = [it for it in caught(WC, WG, spec) if it[4][0]['id'] in want]
    t0 = time.time()

    def step(*a):
        sys.stderr.write('%5ds  %s\n' % (time.time() - t0, a[-1]))
        sys.stderr.flush()
    ex = WG._executor() if WG.compile_jobs() > 1 and len(items) > 1 else None
    done = WC._run_batch(ex, items, step)
    for name in ('object_faults', 'shop_faults', 'npc_level_faults'):  # the cities are not here
        setattr(WC, name, lambda *_a: [])
    AU.zone_tile_audit = lambda *_a: []  # the land round the zone is not here
    acts = {z['id']: a for c in spec['campaign']['continents'] for a in c['acts'] for z in a['zones']}
    order = [a['id'] for c in spec['campaign']['continents'] for a in c['acts']]
    mons, out = WC.C.monsters(), []
    for it in items:
        z = dict(zip(FIELDS, it[4]))
        cz, act = z['cz'], acts[z['cz']['id']]
        plan, res, polish, _relay, _cleared, warns = done[it[0]]
        players, target = WC.zone_density(spec, act, cz)
        copies = WC.zone_copies(spec, act, cz)
        room, boss = res['zrect'].get('boss'), None
        if cz.get('boss'):
            b = res.get('boss')
            boss = {'name': cz['boss'], 'at': [b['x'], b['y'], b['z']] if b else None, 'missing': z['boss'] is None, 'room': list(room) if room else None, 'spawn': z['boss'] is not None}
        rec = dict(id=cz['id'], act=act['id'], cont='c', level=cz['level'], biome=z['biome'], size=cz['size'], floors=plan['floors'], monsters=sorted(set(z['monsters'])), boss=boss, start=list(res['arrival']), stairs=WC.zone_stairs(res), polish=polish, players_per_copy=players,
                   spawn_target=target, spawns_per_copy=len(res['spawns']), monsters_per_copy=sum(s['count'] for s in res['spawns']), copies=[{'area': cz['id'], 'reached': True}] * copies, capacity=copies * players)
        world = dict(client_pair=spec.get('client_pair'), tiles={**res['frame'], **res['tiles']}, areas=[dict(id=cz['id'], res=res, plan=plan)], conts=[], qa=[],
                     campaign=dict(zones=[rec], acts=[dict(id=a, zones=[z_['id'] for z_ in next(x for x in acts.values() if x['id'] == a)['zones']]) for a in order]))
        rows, fails = AU.audit(world, lambda *_a: None)
        floors = sorted({t[2] for t in res['tiles']})
        out.append(dict(rows[0], warns=warns, pictures=[p for p in (raster(res, f) for f in floors) if p], mons=[{'name': m, 'level': (mons.get(m.lower()) or {}).get('level') or 0} for m in rec['monsters']]))
    return {'zones': out}


def main(argv):
    tools = str(Path(argv[1]).resolve() / 'server' / 'tools')
    sys.path.insert(0, tools)
    import campaign_audit as AU
    import world_campaign as WC
    import world_gen as WG
    spec, say = json.load(sys.stdin), sys.stdout
    sys.stdout = sys.stderr  # what the tools print is no part of the answer
    os.environ.setdefault('CINDERS_PLAN_JOBS', '0')
    try:
        out = facts(spec, WG, WC, AU) if argv[2] == 'facts' else seed(spec, WG, WC) if argv[2] == 'seed' else zones(spec, set(argv[3].split(',')), WG, WC, AU)
    except WG.WorldError as e:
        out = {'errors': [str(e)], 'zones': [] if argv[2] != 'facts' else {}}
    say.write(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
