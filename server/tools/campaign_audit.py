#!/usr/bin/env python3
"""Campaign audit: every zone of a campaign world against the audits of the map (new map phase 2; server/README.md
"Campaign audit (new map phase 2)").

usage: python3 -I server/tools/campaign_audit.py SPEC.json [--seed N] [--client-pair N] [--json FILE] [--check] [--quiet]

Builds the campaign world of SPEC (tools/world_campaign.py, nothing written) and runs per zone, on the zone's compiled
area (its copies are the same area moved, the world QA checks each copy's reach):
  qa         the area planner's QA errors of the zone (warnings counted)
  reach      every copy of the zone reached on foot from its entry, the zone's start reached on foot from the zone before
             (the world QA: tools/world_campaign.py), and the continent reached from its temple
  tiles      the map tile audit over the zone with the world 3 tiles round it (world_gen.area_audit: the
             audit_map_tiles.py rules; findings on the zone's own tiles)
  look       audit_plan_look.py's codes that hold for every plan: HANGING_CUT, LONE_PROP
  hunt       audit_hunts.py's density and size over the zone's walkable ground off the camp (the protection zone):
             `packed`, `stacked`, `sparse`, `small` and `band` (the monsters' hunting level against the zone's band) fail;
             `big` and `dead` are reported (a large zone of an act is swept in parts by its party)
  landing    (O1187) no monster of the zone, the boss left out, stands within LANDING_CLEAR tiles of a tile the zone's own stairs,
             holes and ladders set a player down on, in the zone and in each copy (tools/world_campaign.py landing_crowd)
  step       the walk from the zone before into this one (the link cave and its gate): audit_hunt_transitions.verdict on the
             median monster level and the density of the two zones; `danger` or `extreme` fails
  onehit     the biggest hit of every monster of the zone (onehit_model.py: guardian_hits.csv, the class rows of
             survival_model.py, the hunt hit cap) against the frailest class at the zone's lowest level; over the limit of
             onehit_balance_config.lua fails. A monster with no hits row is listed as `unmeasured` (not a failure)
  capacity   players a copy is made for x copies; the prologue and act I hold 400 at once (owner 2026-12-11), every copy
             holds its spawn target (a spawn block per 2 players in the prologue and act I, per 4 after)
  boss       an act's last zone has the act boss's room and its spawn (a monster file of campaign_bosses_config.lua), the
             room at least ARENA_MIN of tools/world_campaign.py and dressed as an arena (ARENA_PIECES pillars and fires)
  objects    (whole world, O987) every city holds the objects the base map held: depot lockers with its town id, a
             mailbox, the seven crafting tables, the exercise dummies, and in the main city the five roulette levers with
             their strips in the world places (tools/world_campaign.py object_faults); a missing one fails
  shops      (whole world, O1030) every trade stall of a city: the keeper inside its building (not a house), a counter
             between the keeper and each talk tile, the talk tile in talk range and reached on foot from the temple, the
             sign with its pt-BR and English text beside the door; no NPC of a city outside a building (unless named in
             OUTDOOR_NPCS with a reason) or on wild ground (tools/world_campaign.py shop_faults)
  npcs       (whole world, O1030) every NPC a quest, tale, faction or service config names (tools/npc_levels.lua: its
             start level, the lowest level of its content) has a stall on the world, in a city whose level (the first
             zone of the acts it serves) is at most that start level (tools/world_campaign.py npc_level_faults)
  tales      (whole world, O1119) the zones, monsters and bosses the tales of the campaign name (tales_campaign_config.lua) are
             on the world, near the tale's level (tools/world_campaign.py tale_faults)
The table (one row per zone) is the report; --json writes the rows; --check exits 1 on a failure. Needs luajit and numpy.
The world build takes most of the run (15-30 minutes for the example, the audit itself seconds): a progress line a
stage goes to stderr, also with --quiet (O1030).
"""
import json
import os
import re
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import world_gen as WG  # noqa: E402
import world_campaign as WC  # noqa: E402

LAUNCH_PLAYERS = 400            # owner 2026-12-11: 400 players at once on every early spawn
ZONE_PLAYERS = 100              # every zone, the last act too (one copy of 50 refused the 51st of a 100 bot test)
LAUNCH_ACTS = 2                 # the prologue and act I (act_defaults: 8 copies)
LOOK_CODES = ('HANGING_CUT', 'LONE_PROP')
HUNT_FAIL = ('packed', 'stacked', 'sparse', 'small', 'band')
STEP_FAIL = ('danger', 'extreme')
ARENA_PIECES = 8                # an act boss's arena: at least this many pillars and fires (world_campaign.arena_polish)
# Base server monster XMLs live outside git; record known stock summoners whose summons appear in campaign zones.
STOCK_SUMMONS = {
    'furious troll': ('Mechanical Fighter',),
}
_XML_NAME_RE = re.compile(r'<monster\b[^>]*\bname\s*=\s*"([^"]+)"', re.I)
_XML_SUMMON_RE = re.compile(r'<summon\b[^>]*\bname\s*=\s*"([^"]+)"', re.I)
_LUA_NAME_RE = re.compile(r'createMonsterType\(\s*"([^"]+)"')
_LUA_SUMMON_HDR_RE = re.compile(r'monster\.summons?\s*=\s*\{')
_LUA_SUMMON_NAME_RE = re.compile(r'\bname\s*=\s*"([^"]+)"')
_summons_cache = None


def _lua_summons(text):
    out = []
    for m in _LUA_SUMMON_HDR_RE.finditer(text):
        depth, i, n = 1, m.end(), len(text)
        while i < n and depth > 0:
            ch = text[i]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
            i += 1
        out.extend(_LUA_SUMMON_NAME_RE.findall(text[m.end():i]))
    return out


def monster_summons(monster_dirs=None):
    """{lower monster name: tuple of summoned monster names} from known stock summoners plus XML/Lua monster files."""
    global _summons_cache
    if monster_dirs is None and _summons_cache is not None:
        return _summons_cache
    out = {k.lower(): list(v) for k, v in STOCK_SUMMONS.items()}
    if monster_dirs is None:
        server_dir = os.path.dirname(HERE)
        dirs = [
            os.path.join(server_dir, 'data', 'monster', 'monsters', 'chaos'),
            os.path.join(server_dir, 'data', 'monster', 'lua', 'chaos'),
        ]
    else:
        dirs = list(monster_dirs)
    for root in dirs:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, _dn, files in os.walk(root):
            for fname in sorted(files):
                if not fname.endswith(('.xml', '.lua')):
                    continue
                path = os.path.join(dirpath, fname)
                try:
                    text = open(path, encoding='utf-8', errors='replace').read()
                except OSError:
                    continue
                if fname.endswith('.xml'):
                    m = _XML_NAME_RE.search(text)
                    found = _XML_SUMMON_RE.findall(text) if m else []
                else:
                    m = _LUA_NAME_RE.search(text)
                    found = _lua_summons(text) if m else []
                if not m or not found:
                    continue
                key = m.group(1).lower()
                cur = out.setdefault(key, [])
                seen = {x.lower() for x in cur}
                for child in found:
                    if child.lower() not in seen:
                        cur.append(child)
                        seen.add(child.lower())
    frozen = {k: tuple(v) for k, v in out.items()}
    if monster_dirs is None:
        _summons_cache = frozen
    return frozen


def expand_summons(monsters, summons):
    """Zone monsters plus any creatures they transitively summon, preserving order and deduplicating case-insensitively."""
    out = []
    seen = set()
    queue = list(monsters or ())
    i = 0
    while i < len(queue):
        name = queue[i]
        i += 1
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(name)
        for child in summons.get(key) or ():
            if child.lower() not in seen:
                queue.append(child)
    return out


# ------------------------------------------------------------------------------------------------ pieces
def zone_tile_audit(res, world_tiles, pair, ring=3):
    """the map tile audit over a zone's tiles with the world round them (O972: a zone opens into the land, so a border
    piece at its edge may edge the land's ground): findings on the zone's own tiles only"""
    own = set(res['tiles'])
    frame = {}
    for (x, y, z) in own:
        for dx in range(-ring, ring + 1):
            for dy in range(-ring, ring + 1):
                k = (x + dx, y + dy, z)
                if k not in own and k in world_tiles:
                    frame[k] = world_tiles[k]
    found = WG.area_audit(dict(tiles=res['tiles'], frame=frame), pair)
    return [f for f in found if tuple(f[1]) in own]


def spawn_entries(res):
    """one (x, y, z, name) per monster of the zone's spawns, at the tile spawn_xml puts it on"""
    out = []
    for s in res['spawns'] + ([res['boss']] if res.get('boss') else []):
        used = 0
        for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            if used >= s['count']:
                break
            if (s['x'] + dx, s['y'] + dy, s['z']) in res['walk']:
                out.append((s['x'] + dx, s['y'] + dy, s['z'], s['monster']))
                used += 1
    return out


def hunt_numbers(res, band, boss_name=None):
    """audit_hunts.py's metrics and flags over the zone's walkable ground off the protection zone"""
    import audit_hunts as AH
    tiles = {t for t in res['walk'] if not (res['tiles'].get(t, {}).get('flags', 0) & PC.FLAG_PZ)}
    ents = [e for e in spawn_entries(res) if not boss_name or e[3].lower() != boss_name.lower()]
    lo, hi = band
    m = AH.metrics([e[:3] for e in ents], tiles, (lo + hi) // 2)
    mons = C.monsters()
    levels = [(mons.get(e[3].lower()) or {}).get('level') or 0 for e in ents]
    in_share, far_share, med = AH.band_fit(levels, lo, hi)
    flags = AH.density_flags(m, dead=True) + AH.size_flags(m)
    if levels and (in_share < AH.IN_SHARE or far_share >= AH.FAR_SHARE):
        flags.append('band')
    return dict(m=m, flags=flags, median=med, in_share=in_share, far_share=far_share)


def step_verdict(prev, cur):
    import audit_hunt_transitions as AT
    if prev is None:
        return 'ok'
    return AT.verdict(dict(level=prev['median'], exp=0.0, density=prev['m']['per100']),
                      dict(level=cur['median'], exp=0.0, density=cur['m']['per100']))


def own_hit_rows(folder=None):
    """{lower name: hits row} of the monster files of ours (O1083): guardian_hits.csv is the snapshot of the bounty pool's monsters, and
    the hunt monsters that join the pool only at install (levels 2100-2500, the pack and image model monsters) have no row there"""
    import survey_guardian_hits as G
    folder = folder or os.path.join(HERE, '..', 'data', 'monster', 'monsters', 'chaos')
    out = {}
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for f in sorted(files):
            if not f.endswith('.xml'):
                continue
            text = G.read(os.path.join(root, f))
            m = re.search(r'<monster\s+name="([^"]+)"', text)
            b = G.best(G.xml_attacks(text))
            if not m or not b:
                continue
            lv = G.xml_level(text)
            melee, elem = b.get('melee', (0, 0)), b.get('elem', (0, 0))
            out[m.group(1).lower()] = {'name': m.group(1), 'level': lv, 'mlevel': lv, 'melee': float(melee[0]), 'elem': float(elem[0]),
                                       'melee_mean': float(melee[1]), 'elem_mean': float(elem[1])}
    return out


class OneHit(object):
    """onehit_model.py's landed hit at a chosen player level (the model holds each pool monster at its hunt's low level;
    a campaign zone names its own low level)"""

    def __init__(self):
        import onehit_model as O
        import survival_model as S
        self.O, self.S = O, S
        self.hits = O.hit_rows()
        for k, row in own_hit_rows().items():
            self.hits.setdefault(k, row)
        self.cache = {}

    def rows(self, pairs):
        """pairs [(name, level)] -> {(name, level): row or None}"""
        O, S = self.O, self.S
        levels = sorted({max(1, lv) for _n, lv in pairs})
        if not levels:
            return {}
        d, nums = O.numbers(levels)
        cap = dict(nums['cap'])
        cap_share = float(cap['share']) if cap.get('enabled') else None
        gear, varm = S.gear_curves(), S.vocation_armour()
        sbal = dict(d['balance'])
        out = {}
        for nm, lv in pairs:
            row = self.hits.get(nm.lower())
            if not row:
                out[(nm, lv)] = None
                continue
            lv = max(1, lv)
            if lv not in self.cache:
                self.cache[lv] = O.class_rows(d, sbal, lv, gear, varm)
            h = {k: O.at_player(row, k, nums, d) for k in ('melee', 'elem')}
            sh = O.shares(self.cache[lv], h, nums['defence'], cap_share)
            frail = max(sh, key=lambda c: (sh[c][3], sh[c][0]))
            out[(nm, lv)] = dict(name=nm, level=lv, share=sh[frail][0], frail=frail, limit=nums['balance']['limit'])
        return out


# ------------------------------------------------------------------------------------------------ the audit
def guide_fault(z):
    """O1207: a boss below its hunt's start stands on the floor the zone's stairs lead to, else the quest guide would point
    at the ground above it (campaign_core.lua K.wayTo); None when the guide finds it"""
    at = (z.get('boss') or {}).get('at')
    if not at or at[2] == z['start'][2]:
        return None
    if any(s['up'][2] == at[2] and s['room'][0] <= at[0] <= s['room'][2] and s['room'][1] <= at[1] <= s['room'][3]
           for s in z.get('stairs') or ()):
        return None
    return 'no stairs lead to the boss at %d,%d,%d' % tuple(at)


def audit(world, log=print, summons=None):
    """-> (rows, failures): one row per zone in play order"""
    cam = world['campaign']
    by_id = {a['id']: a for a in world['areas']}
    pair = world.get('client_pair')
    mons = C.monsters()
    acts = [a['id'] for a in cam['acts']]
    try:
        import onehit_model  # noqa: F401
        oh = OneHit()
    except Exception as e:      # the balance tables are part of the repo; a missing one is a failure, not a skip
        oh = None
        log('onehit: %s' % e)
    smap = monster_summons() if summons is None else {k.lower(): tuple(v) for k, v in summons.items()}
    zr_all = cam['zones']
    zone_mons = {z['id']: expand_summons(z['monsters'], smap) for z in zr_all}
    pairs = [(m, WC.play_band(*z['level'])[0]) for z in zr_all for m in zone_mons[z['id']]]
    hits = oh.rows(pairs) if oh else {}
    reach = {rec['id']: rec.get('reach') or {} for rec in world['conts']}
    chain = {}
    for rec in world['conts']:
        for c in rec.get('chain') or []:
            chain[c['zones'][1]] = c['on_foot']
    last_of_act = {a['id']: a['zones'][-1] for a in cam['acts']}
    rows, fails = [], []
    prev, prev_cont = None, None
    for z in zr_all:
        ar = by_id[z['id']]
        res, plan = ar['res'], ar['plan']
        fz = []
        qa_err = [m for l, m in res['qa'] if l == 'ERROR']
        if qa_err:
            fz.append('qa: %s' % qa_err[0])
        lost = [c['area'] for c in z['copies'] if not c.get('reached')]
        r = reach.get(z['cont']) or {}
        if lost or r.get('unreached') or r.get('foreign') or chain.get(z['id']) is False:
            fz.append('reach: copies %s, continent %s, on foot from the zone before %s' % (lost, r, chain.get(z['id'])))
        tiles = zone_tile_audit(res, world['tiles'], pair)
        if tiles:
            fz.append('tiles: %d finding(s), first %s' % (len(tiles), tiles[0]))
        import audit_plan_look as L
        look = [f for f in L.look_findings(plan, res) if f[0] in LOOK_CODES]
        if look:
            fz.append('look: %d finding(s), first %s' % (len(look), look[0][:4]))
        band = WC.play_band(*z['level'])
        boss = z.get('boss') or {}
        hn = hunt_numbers(res, band, boss.get('name'))
        bad = [f for f in hn['flags'] if f in HUNT_FAIL]
        if bad:
            fz.append('hunt: %s (%.1f a 100 tiles, %d monsters on %d tiles, median level %d)' % (
                ','.join(bad), hn['m']['per100'], hn['m']['monsters'], hn['m']['walkable'], hn['median']))
        crowd = [(c['area'], f) for c in z['copies'] for f in WC.landing_crowd(by_id[c['area']]['res'])]
        if crowd:
            fz.append('landing: %d monster(s) within %d tiles of a stair\'s landing, first %s in %s' % (
                len(crowd), WC.LANDING_CLEAR, crowd[0][1], crowd[0][0]))
        step = step_verdict(prev if prev_cont == z['cont'] else None, hn)
        if step in STEP_FAIL:
            fz.append('step: %s from the zone before (median %d -> %d)' % (step, prev['median'], hn['median']))
        z_mons = zone_mons[z['id']]
        oh_rows = [hits.get((m, band[0])) for m in z_mons]
        worst = max((x for x in oh_rows if x), key=lambda x: x['share'], default=None)
        unmeasured = [m for m, x in zip(z_mons, oh_rows) if x is None]
        if oh is None:
            fz.append('onehit: the model did not load')
        elif worst and worst['share'] > worst['limit'] + 1e-9:
            fz.append('onehit: %s takes %.0f%% of a %s at level %d (limit %.0f%%)' % (
                worst['name'], 100 * worst['share'], worst['frail'], band[0], 100 * worst['limit']))
        ai = acts.index(z['act'])
        if ai < LAUNCH_ACTS and z['capacity'] < LAUNCH_PLAYERS:
            fz.append('capacity: %d players at once, the launch needs %d' % (z['capacity'], LAUNCH_PLAYERS))
        elif z['capacity'] < ZONE_PLAYERS:
            fz.append('capacity: %d players at once, every zone needs %d' % (z['capacity'], ZONE_PLAYERS))
        if z['spawns_per_copy'] < z['spawn_target']:
            fz.append('capacity: %d spawn blocks a copy, target %d' % (z['spawns_per_copy'], z['spawn_target']))
        lost = guide_fault(z)
        if lost:
            fz.append('guide: ' + lost)
        if last_of_act[z['act']] == z['id']:
            if not boss or boss.get('missing') or not boss.get('spawn') or not boss.get('room') or not boss.get('at'):
                fz.append('boss: the act\'s last zone has no boss arena with its spawn')
            else:
                bx = boss['room']
                if (bx[2] - bx[0] + 1) * (bx[3] - bx[1] + 1) < WC.ARENA_MIN[0] * WC.ARENA_MIN[1]:
                    fz.append('boss: the arena %dx%d is under %dx%d' % (bx[2] - bx[0] + 1, bx[3] - bx[1] + 1,
                                                                       WC.ARENA_MIN[0], WC.ARENA_MIN[1]))
                elif (z.get('polish') or {}).get('arena', 0) < ARENA_PIECES:
                    fz.append('boss: the arena holds %d pillar(s) and fire(s), at least %d' % (
                        (z.get('polish') or {}).get('arena', 0), ARENA_PIECES))
        row = dict(zone=z['id'], act=z['act'], cont=z['cont'], level=list(z['level']), biome=z['biome'],
                   size=list(z['size']), floors=z['floors'], walkable=hn['m']['walkable'],
                   monsters_per_copy=z['monsters_per_copy'], spawns_per_copy=z['spawns_per_copy'],
                   spawn_target=z['spawn_target'], players_per_copy=z['players_per_copy'], copies=len(z['copies']),
                   capacity=z['capacity'], per100=round(hn['m']['per100'], 2), sweep=round(hn['m']['sweep']),
                   hunt_flags=hn['flags'], median=hn['median'], step=step,
                   onehit=round(worst['share'], 3) if worst else None, unmeasured=unmeasured,
                   boss=boss.get('name'), decoration=plan.get('decoration', 'normal'), light=plan.get('light') or '-',
                   reached=not lost, tiles=len(tiles), look=len(look), qa_warn=sum(1 for l, _m in res['qa'] if l == 'WARN'),
                   status='OK' if not fz else 'FAIL', failures=fz)
        rows.append(row)
        fails += ['%s: %s' % (z['id'], f) for f in fz]
        prev, prev_cont = hn, z['cont']
    for l, m in world['qa']:
        if l == 'ERROR':
            fails.append('world: %s' % m)
    fails += ['objects: %s' % m for m in WC.object_faults(world)]
    fails += ['shops: %s' % m for m in WC.shop_faults(world)]
    fails += ['npcs: %s' % m for m in WC.npc_level_faults(world)]
    return rows, fails


def table(rows):
    head = ('zone', 'act', 'level', 'biome', 'size', 'fl', 'walk', 'mon/copy', 'spawns', 'copies', 'players',
            'per100', 'sweep', 'step', 'onehit', 'status')
    lines = [head]
    for r in rows:
        lines.append((r['zone'], r['act'], '%d-%d' % tuple(r['level']), r['biome'], '%dx%d' % tuple(r['size']),
                      str(r['floors']), str(r['walkable']), '%d/%d' % (r['monsters_per_copy'], r['players_per_copy']),
                      '%d/%d' % (r['spawns_per_copy'], r['spawn_target']), str(r['copies']), str(r['capacity']),
                      '%.1f' % r['per100'], '%ds' % r['sweep'], r['step'],
                      '-' if r['onehit'] is None else '%.0f%%' % (100 * r['onehit']), r['status']))
    w = [max(len(x[i]) for x in lines) for i in range(len(head))]
    out = ['  '.join(c.ljust(w[i]) for i, c in enumerate(x)).rstrip() for x in lines]
    for r in rows:
        extra = [f for f in r['hunt_flags'] if f not in HUNT_FAIL]
        if extra:
            out.append('note %s: %s' % (r['zone'], ', '.join(extra)))
        if r['unmeasured']:
            out.append('note %s: no hits row (onehit unmeasured): %s' % (r['zone'], ', '.join(r['unmeasured'])))
        for f in r['failures']:
            out.append('FAIL %s: %s' % (r['zone'], f))
    return '\n'.join(out) + '\n'


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a in ('--check', '--quiet'):
            opts[a] = True
            i += 1
        elif a.startswith('--') and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print(__doc__.split('\n\n')[0] + '\n' + __doc__.split('\n\n')[1])
        return 2
    log = (lambda *_a: None) if opts.get('--quiet') else print
    spec = json.load(open(pos[0], encoding='utf-8'))
    if spec.get('campaign') is None:
        print('%s: not a campaign spec' % pos[0])
        return 2
    t0 = time.time()

    def progress(cont, conts, stage, k, n, area_id):
        # O1030: the build takes most of the run (15-30 minutes for the example): a line a stage on stderr, also with
        # --quiet, so a long run shows where it is
        sys.stderr.write('campaign_audit: %5ds  continent %d/%d  %s %d/%d  %s\n' % (
            time.time() - t0, min(cont + 1, conts), conts, stage, k, n, area_id))
        sys.stderr.flush()
    world = WG.build_world(spec, seed=int(opts['--seed']) if '--seed' in opts else None,
                           client_pair=int(opts['--client-pair']) if '--client-pair' in opts else None, log=log,
                           progress=progress)
    sys.stderr.write('campaign_audit: %5ds  world built, auditing\n' % (time.time() - t0))
    rows, fails = audit(world, log)
    if world['spec']['id'] == 'campaign_world':   # the tales are written for this world, not for a small one
        fails += ['tales: %s' % m for m in WC.tale_faults(world)]
    sys.stdout.write(table(rows))
    shown = {'%s: %s' % (r['zone'], f) for r in rows for f in r['failures']}
    for f in fails:     # O1083: the world, object, shop and NPC faults were counted and never named
        if f not in shown:
            print('FAIL %s' % f)
    if opts.get('--json'):
        with open(opts['--json'], 'w', encoding='utf-8') as f:
            f.write(json.dumps(dict(world=spec['id'], rows=rows, failures=fails), indent=1, ensure_ascii=False) + '\n')
    print('campaign_audit: %d zone(s), %s' % (len(rows), 'OK' if not fails else '%d failure(s)' % len(fails)))
    return 1 if (fails and opts.get('--check')) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
