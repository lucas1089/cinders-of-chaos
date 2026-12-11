#!/usr/bin/env python3
"""One hit of a common hunt monster against the frailest class at the hunt's level (O831; computed, not measured;
server/README.md "One hit of a hunt monster (O831)").

usage: python3 -I server/tools/onehit_model.py [--all] [--nocap] [--check] [--upgrades | --today]

Tester round 3: a level 248 character with 1,407 health died to one hit of 1,509 from a Frost Larva (a stock monster of
pool level 225, melee max 3,200, hunts "Frost Hydra, Frost Larva (level 220-440)"). survival_model.py counts seconds to die
in a pack, not the single hit, so no model saw it.

Per common hunt monster (an entry of bounty_pool.lua `hunt` with a row in data/spells/guardian_hits.csv; bosses are not in
`hunt`): the lowest level of a hunt that holds it (the "(level A-B)" of the "Hunting: ..." points of data/chaos_poi.lua that
name it; a monster no point names takes its pool level), its biggest roll of each kind (melee and physical; every other
direct attack) as it lands on a character of that level:
  roll  = the largest roll (guardian_hits.csv: melee_max, elem_max)
        x (1 + engineBonus x mlevel)                        a level-scaled monster (the engine bonus, once: engine patch 0090)
        x pace damage (pace_config.lua: `base.damage` by pool level for a stock monster, `damage` by mlevel for a scaled one)
        x (1 + late boost / 100)                            melee and physical only (monster_damage_config.lua)
        x rank                                              the rank of onehit_balance_config.lua `rank` (monster_tiers.lua)
  layers (survival_model.py's class rows at that level, the median build of each class by this share):
        physical: 1 - min(cap, armour share A / (A + armourHitFactor x H) + the tree's physical absorb)   (O464, defence_config)
        element:  1 - the tree's all-element absorb (as survival_model.py: the level penalty of the resistances is left out,
                  gear resistances are expected to meet it)
        then the class toughness and the Ninja guard. No dodge, no block, no suppression: the hit that lands.
  pool  = the maximum health. The mana shield lines are not given their mana: a character without the shield up is the case
          that dies (and the cap's pool counts the mana only while the shield is up, hitcap_core.lua H.pool).
  share = the layered hit / pool; the frailest class is the class with the largest share, the median the median over the 21.
With the hunt cap on (hunt_hitcap_config.lua, a source of ChaosHitCap), the landed hit is at most cap.share x pool for a rank of
`ranks`, cap.eliteShare x pool for a rank of `eliteRanks` (O970), uncapped for any other rank (cap_share).

The elite run (O970): the same chain at the strongest rank of `eliteRanks` (legendary, x1.70), held to `eliteLimit`. A rank's
modifiers (Brutal x1.4, Berserker x1.5, a Ruthless crit x1.5) are left out of the roll: the cap cuts what lands after them, so a
capped rank stays at its share whatever they add (live tester run 2026-12-11: rare and legendary Slagborer Queens, uncapped then).

--check (CI): no common hunt monster's biggest hit takes more than `limit` of the frailest class's pool at the low end of
its hunt (onehit_balance_config.lua), with the cap as configured, and none of the strongest elite rank more than `eliteLimit`. --nocap prints and checks without it. --all lists every
monster, not only the ones over `report`.
"""
import csv, os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # python -I leaves the script's folder out of sys.path
import survival_model as S  # noqa: E402
import spell_upgrade_model as SU  # noqa: E402

SERVER = S.SERVER
HITS = os.path.join(SERVER, 'data', 'spells', 'guardian_hits.csv')
POI = os.path.join(SERVER, 'data', 'chaos_poi.lua')


MON_TIERS = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'monster_tiers.lua')


def ranks(text=None):
    """{rank: damage factor} of monster_tiers.lua ChaosTiers (normal 1)"""
    text = text if text is not None else S.read(MON_TIERS)
    out = {'normal': 1.0}
    for k, v in re.findall(r'\b(\w+) = \{label = "[A-Za-z]+", hp = [0-9.]+, speed = \d+, damage = ([0-9.]+)', text):
        out[k] = float(v)
    return out


def numbers(levels):
    """the survival dump at these levels (tools/survival_numbers.lua: classes, builds, pace, boost, defence_config.lua,
    onehit_balance_config.lua, hunt_hitcap_config.lua) and the monster ranks"""
    d = S.dump(levels)
    return d, {'balance': d['onehit'], 'cap': d['huntCap'], 'defence': d['defence'], 'pace': d['pace'],
               'engineBonus': d['balance']['engineBonus'], 'ranks': ranks()}


def hit_rows(path=HITS):
    rows = {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rows[r['name'].lower()] = {'name': r['name'], 'level': int(r['level']), 'mlevel': int(r['mlevel']),
                                       'melee': float(r['melee_max']), 'elem': float(r['elem_max']),
                                       'melee_mean': float(r['melee_mean']), 'elem_mean': float(r['elem_mean'])}
    return rows


def pool_hunt(text=None):
    """[(name, pool level)] of bounty_pool.lua `hunt` (the bosses list is cut off)"""
    txt = (text if text is not None else S.read(S.POOL)).split('\tbosses = ')[0]
    return [(m.group(1), int(m.group(2))) for m in re.finditer(r'\{name = "([^"]+)", level = (\d+), exp = \d+', txt)]


def hunt_lows(text=None):
    """{lower monster name: the lowest A of the "Hunting: ... (level A-B)" points that name it}"""
    txt = text if text is not None else S.read(POI)
    out = {}
    for names, lo, _hi in re.findall(r'n = "Hunting: ([^"]*?) \(level (\d+)-(\d+)\)"', txt):
        for n in names.split(','):
            k = n.strip().lower()
            if k:
                out[k] = min(out.get(k, 10 ** 9), int(lo))
    return out


def at_player(row, kind, nums, d, rank=None, roll=None):
    """the biggest roll of `kind` ('melee' / 'elem') as it reaches the player, before the player's layers (roll: another
    roll of that attack instead of its largest; rank: another rank than the config's)"""
    v = row[kind] if roll is None else roll
    if v <= 0:
        return 0.0
    pace = nums['pace']
    scaled = row['mlevel'] > 0
    if scaled:
        v *= 1 + nums['engineBonus'] * row['mlevel']
    if pace.get('enabled', True):
        v *= S.lin(pace['damage'] if scaled else pace['baseDamage'], row['mlevel'] if scaled else row['level'])
    if kind == 'melee' and d['boost'].get('enabled', True):
        lvl = row['mlevel'] if scaled else row['level']
        v *= 1 + S.boost_percent(d['boost']['points'], lvl) / 100.0
    return v * nums['ranks'][rank or nums['balance']['rank']]


def armour_share(defc, a, h):
    return a / (a + defc['armourHitFactor'] * h) if a > 0 and h > 0 else 0.0


def landed(r, hit, kind, defc):
    """a class row r (survival_model.survive) takes this much of a hit of `kind`"""
    if hit <= 0:
        return 0.0
    if kind == 'melee':
        red = min(defc['physicalReductionCap'] / 100.0, armour_share(defc, r['armour'], hit) + r['absorbPhys'])
    else:
        red = r['absorbElem']
    return hit * (1 - red) * r['toughness'] * (1 - r['guard'])


ZERO_PACK = {'melee': 0.0, 'physical': 0.0, 'element': 0.0, 'meleeHits': 0.0}


def class_rows(d, bal, level, gear, varm):
    """{class: [row per build]} at a player level (survival_model.survive with no pack: health, armour, absorbs, toughness,
    guard)"""
    return {cls: [S.survive(d, bal, cls, level, b, ZERO_PACK, gear, varm) for b in d['builds'][cls][str(level)]]
            for cls in S.ORDER}


def shares(rows, hits, defc, cap):
    """{class: (share, landed, pool, share before the cap)} with the median build of each class (by the share before the
    cap); cap = the share ceiling or None"""
    out = {}
    for cls, cands in rows.items():
        vals = []
        for r in cands:
            raw = max(landed(r, hits[k], k, defc) for k in ('melee', 'elem'))
            pool = r['health']
            hit = raw if cap is None else min(raw, cap * pool)
            vals.append((raw / pool, hit / pool, hit, pool))
        vals.sort()
        before, share, hit, pool = vals[len(vals) // 2]
        out[cls] = (share, hit, pool, before)
    return out


def cap_share(cap, rank):
    """the share of the pool one hit of this rank may take under the hunt cap config `cap`, or None (hunt_hitcap_core.lua K.share)"""
    if not cap.get('enabled'):
        return None
    if (cap.get('ranks') or {}).get(rank) is True:
        share = cap.get('share')
    elif (cap.get('eliteRanks') or {}).get(rank) is True:
        share = cap.get('eliteShare')
    else:
        return None
    return float(share) if share and float(share) > 0 else None


def elite_rank(nums):
    """the strongest rank of the elite list (by its damage factor), the one the elite run models"""
    elite = [k for k, v in (nums['cap'].get('eliteRanks') or {}).items() if v is True and k in nums['ranks']]
    return max(elite or ['legendary'], key=lambda k: nums['ranks'].get(k, 0))


def compute(nocap=False, cap_override=None, rank=None, elite=False):
    hits, lows = hit_rows(), hunt_lows()
    mons = []
    for nm, plv in pool_hunt():
        row = hits.get(nm.lower())
        if not row:
            continue
        low = lows.get(nm.lower())
        mons.append((nm, plv, row, low if low is not None else plv, low is not None))
    levels = sorted({max(1, m[3]) for m in mons})
    d, nums = numbers(levels)
    bal = nums['balance']
    cap = dict(nums['cap'])
    cap.update(cap_override or {})
    if elite:
        rank = elite_rank(dict(nums, cap=cap))
    rank = rank or bal['rank']
    share = None if nocap else cap_share(cap, rank)
    sbal = dict(d['balance'])
    gear, varm = S.gear_curves(), S.vocation_armour()
    cache = {}
    out = []
    for nm, plv, row, low, named in mons:
        lv = max(1, low)
        if lv not in cache:
            cache[lv] = class_rows(d, sbal, lv, gear, varm)
        h = {k: at_player(row, k, nums, d, rank) for k in ('melee', 'elem')}
        sh = shares(cache[lv], h, nums['defence'], share)
        frail = max(sh, key=lambda c: (sh[c][3], sh[c][0]))
        med = statistics.median(v[0] for v in sh.values())
        out.append({'name': nm, 'pool': plv, 'low': lv, 'named': named, 'mlevel': row['mlevel'], 'raw': row,
                    'hit': h, 'frail': frail, 'share': sh[frail][0], 'landed': sh[frail][1], 'health': sh[frail][2],
                    'median': med, 'before': sh[frail][3]})
    out.sort(key=lambda r: (-r['before'], r['name']))
    limit = bal['eliteLimit'] if elite else bal['limit']
    return {'rows': out, 'balance': bal, 'cap': share, 'rank': rank, 'limit': limit, 'elite': elite}


def drift(cap_share=None):
    """what the cap takes from the hunts of survival_model.py (its levels, band, gap and median builds): per hunting level the
    share of the pack's average damage the cap leaves, for the median class and the class it cuts most. Each attack rolls
    evenly between 2 x mean - max and its max (guardian_model.uniform_retention); weights: spawns x the attack's mean.
    1.00 = the survival, pack, PvP and descent models see the same damage as before"""
    import guardian_model as G
    d0 = S.dump([1000])
    sbal = d0['balance']
    lvls = [int(x) for x in sbal['levels']]
    players = [lv + sbal['gap'] for lv in lvls]
    d, nums = numbers(players)
    if cap_share is None:
        cap_share = float(nums['cap']['share']) if nums['cap'].get('enabled') else None
    hits = hit_rows()
    gear, varm = S.gear_curves(), S.vocation_armour()
    pool_text, mons_all = S.read(S.POOL), S.scaled_monsters()
    out = {}
    for hl, pl in zip(lvls, players):
        rows = class_rows(d, dict(d['balance']), pl, gear, varm)
        mons = [(m[0], m[1]) for m in S.hunt(hl, sbal['band'], pool_text, mons_all) if m[0].lower() in hits]
        per = {}
        for cls, cands in rows.items():
            r = cands[len(cands) // 2]
            kept = total = 0.0
            for nm, sp in mons:
                row = hits[nm.lower()]
                for k in ('melee', 'elem'):
                    if row[k] <= 0:
                        continue
                    lo_raw, hi_raw = max(0.0, 2 * row[k + '_mean'] - row[k]), row[k]
                    hi = landed(r, at_player(row, k, nums, d), k, nums['defence'])
                    lo = landed(r, at_player(row, k, nums, d, roll=lo_raw), k, nums['defence']) if lo_raw > 0 else 0.0
                    w = sp * (lo + hi) / 2.0
                    ret = 1.0 if cap_share is None else G.uniform_retention(lo, hi, cap_share * r['health'])
                    kept += w * ret
                    total += w
            per[cls] = kept / total if total > 0 else 1.0
        worst = min(per, key=per.get)
        out[hl] = {'median': statistics.median(per.values()), 'worst': worst, 'worstKept': per[worst],
                   'monsters': len(mons)}
    return out


def check(res):
    lim = res.get('limit', res['balance']['limit'])
    what = ' (%s rank)' % res['rank'] if res.get('elite') else ''
    return ['%s%s (pool level %d, hunt from level %d): one hit takes %.0f%% of a %s\'s %d health, over %.0f%%' % (
        r['name'], what, r['pool'], r['low'], 100 * r['share'], S.name(r['frail']), r['health'], 100 * lim)
        for r in res['rows'] if r['share'] > lim + 1e-9]


def report(res, show_all=False):
    bal = dict(res['balance'], limit=res.get('limit', res['balance']['limit']))
    rows = res['rows']
    print('# one hit of a common hunt monster (%s rank) at the low end of its hunt; cap: %s' % (
        res['rank'], 'off' if res['cap'] is None else '%.0f%% of the pool' % (100 * res['cap'])))
    print('%-26s %5s %5s %6s %6s %6s  %-12s %6s %6s %7s %6s %6s' % ('monster', 'pool', 'hunt', 'melee', 'elem', 'top',
                                                                   'frailest', 'health', 'hit', 'uncapped', 'share',
                                                                   'median'))
    for r in rows:
        if not show_all and r['before'] <= bal['report']:
            continue
        print('%-26s %5d %4d%s %6.0f %6.0f %6.0f  %-12s %6.0f %6.0f %7.0f%% %5.0f%% %5.0f%%' % (
            r['name'][:26], r['pool'], r['low'], ' ' if r['named'] else '*', r['raw']['melee'], r['raw']['elem'],
            max(r['hit'].values()), S.name(r['frail']), r['health'], r['landed'], 100 * r['before'], 100 * r['share'],
            100 * r['median']))
    over = [r for r in rows if r['share'] > bal['limit'] + 1e-9]
    print('%d common hunt monsters; %d over %.0f%% of the frailest pool, %d over 100%% (* = no hunt point names it: its pool '
          'level)' % (len(rows), len(over), 100 * bal['limit'], sum(1 for r in rows if r['share'] > 1.0)))


def main(argv):
    argv = SU.from_argv(argv)
    if SU.active():
        print(SU.banner())
    res = compute(nocap='--nocap' in argv)
    report(res, '--all' in argv)
    elite = compute(nocap='--nocap' in argv, elite=True)
    print('elite ranks (O970): a %s one takes over 100%% of the frailest pool for %d monsters before the cap, at most %.0f%% '
          'with the cap %s, %d over the %.0f%% rule' % (
              elite['rank'], sum(1 for r in elite['rows'] if r['before'] > 1.0),
              100 * max(r['share'] for r in elite['rows']), 'off' if elite['cap'] is None else '%.0f%%' % (100 * elite['cap']),
              len(check(elite)), 100 * elite['limit']))
    if res['cap'] is not None:
        print('# the cap against the hunts of survival_model.py (share of the average damage left; 1.00 = no drift)')
        for hl, x in sorted(drift(res['cap']).items()):
            print('  hunt %4d (%d monsters): median class %.4f, lowest %s %.4f' % (hl, x['monsters'], x['median'],
                                                                                   S.name(x['worst']), x['worstKept']))
    if '--check' in argv:
        errors = check(res) + check(elite)
        for e in errors:
            print('FAIL ' + e)
        print('one hit check: %s' % ('%d failure(s)' % len(errors) if errors else 'ok'))
        return 1 if errors else 0
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
