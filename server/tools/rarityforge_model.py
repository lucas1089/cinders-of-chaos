#!/usr/bin/env python3
"""Rarity Forge model (O931), computed, not measured: is every step a gold sink with no NPC loop, is the road a goal and not
a wall, and are the Divine chance and its pity what the window shows?

Inputs, all read, none copied (tools/rarityforge_numbers.lua):
- rarityforge_config.lua (the steps, the item level factor, the NPC floor, the Divine chance);
- data/lib/chaos_item_prices.lua and its data (the NPC sale price of every gear id at every rarity and item level);
- chaos_craftlayer_config.lua (the essence tiers and the levels they drop from);
- chase_pity_config.lua source "divine" and chase_pity_core.lua (the pity's n, its mean tries and its shift);
- hunt_gold_config.lua `hunting` (the one gold curve, gold an hour of hunting by level).

What it checks (LIMITS below, each with its reason):
- loop: for every gear id of the price table at item level 0 / 50 / 100 / 150 the gold of a step is at least `npcFloor`
  (>= LOOP_MIN 1.2) x what an NPC pays more for the item after it, so a step bought and sold at a Loot Buyer loses gold.
  The market has no NPC price; a player pays another player what he wants, as for a dropped item of that rarity.
- steps: each certain step at item level ILVL costs between STEP_HOURS hours of hunting gold at the level its essences
  start to drop (a step is never free, never a wall).
- divine: the mean tries of the Divine step (chase pity, n of the config) at most 1 / chance (the pity only helps), n equal
  to what chase_pity_core.deriveN gives, the shift of the mean chase within the pity's 10%; the mean gold of the Divine
  step within DIVINE_HOURS of hunting gold at the Searing level and its worst case (n tries) within DIVINE_WORST.

It adds no gold, item or coin (a sink: metrics_config.lua goldSinks "rarityforge"), so gold_faucets_model.lua does not
move; the Divine step adds one more road to the top rarity, sized by the chase pity (chase_pity_model.lua --check).
No flag prints the table.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)

ILVL = 100  # the item level of the table (a piece of the late hunts; gold x (1 + ILVL / ilvlDiv))

LIMITS = {
    'loopMin': 1.2,          # a step costs at least 1.2x the NPC sale gain (the config's floor is 1.25)
    'stepHoursMin': 0.05,    # a certain step costs at least 3 minutes of hunting gold
    'stepHoursMax': 1.5,     # and at most an hour and a half
    'pathHoursMax': 2.5,     # Common -> Legendary, the four certain steps, each at its own level
    'divineHoursMin': 3.0,   # the Divine step on average: a chase of an evening or more
    'divineHoursMax': 12.0,  # but not a week of gold
    'divineWorstMax': 24.0,  # the certain try (n tries) at most a day of hunting gold
    'shiftMax': 0.10,        # chase_pity_config.lua maxShift
}


def lua():
    for exe in ('luajit', 'lua5.3', 'lua'):
        try:
            subprocess.run([exe, '-v'], capture_output=True, check=False)
            return exe
        except OSError:
            continue
    raise SystemExit('rarityforge_model: needs luajit or lua5.3')


def _val(v):
    try:
        return float(v)
    except ValueError:
        return v


def numbers(text=None):
    if text is None:
        text = subprocess.run([lua(), 'tools/rarityforge_numbers.lua'], cwd=SERVER, capture_output=True, text=True,
                              check=True).stdout
    out = {'step': [], 'npc': [], 'hunt': []}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        kv = {k: _val(v) for k, v in (p.split('=', 1) for p in parts[1:] if '=' in p)}
        if parts[0] in ('step', 'npc'):
            out[parts[0]].append(kv)
        elif parts[0] == 'hunt':
            out['hunt'].append((int(kv['level']), int(kv['gold'])))
        elif parts[0] in ('forge', 'divine'):
            out[parts[0]] = kv
    return out


def lin(points, x):
    points = sorted(points)
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def table(n=None):
    n = n or numbers()
    f = n['forge']
    mult = 1 + min(150, ILVL) / f['ilvlDiv']
    rows = []
    for s in n['step']:
        level = max(f['minLevel'], s['tierMin'])
        gph = lin(n['hunt'], level)
        gold = s['gold'] * mult
        rows.append({'place': int(s['place']), 'tier': s['tierName'], 'count': int(s['count']), 'level': level,
                     'gold': gold, 'hours': gold / gph, 'gph': gph})
    return rows


def divine(n=None):
    n = n or numbers()
    d = n['divine']
    rows = table(n)
    last = rows[-1]
    return {'mean': d['mean'], 'n': int(d['n']), 'derived': int(d['derived']), 'shift': d['shift'], 'p': d['p'],
            'meanGold': d['mean'] * last['gold'], 'meanHours': d['mean'] * last['hours'],
            'worstHours': d['n'] * last['hours'], 'essences': d['mean'] * last['count'], 'tier': last['tier']}


def problems(n=None):
    n = n or numbers()
    out = []
    f = n['forge']
    if f['npcFloor'] < LIMITS['loopMin']:
        out.append('npcFloor %g under %g' % (f['npcFloor'], LIMITS['loopMin']))
    for r in n['npc']:
        if r['worstRatio'] < LIMITS['loopMin']:
            out.append('step %d: gold only %.3fx the NPC gain (id %d, item level %d)' % (
                r['place'], r['worstRatio'], r['worstId'], r['worstIlvl']))
    rows = table(n)
    certain = rows[:-1]
    for r in certain:
        if not LIMITS['stepHoursMin'] <= r['hours'] <= LIMITS['stepHoursMax']:
            out.append('step %d: %.2f h of hunting gold at level %d (%.2f-%.2f)' % (
                r['place'], r['hours'], r['level'], LIMITS['stepHoursMin'], LIMITS['stepHoursMax']))
    path = sum(r['hours'] for r in certain)
    if path > LIMITS['pathHoursMax']:
        out.append('Common -> Legendary takes %.2f h, over %.2f' % (path, LIMITS['pathHoursMax']))
    d = divine(n)
    if d['mean'] > 1 / d['p'] + 1e-9:
        out.append('Divine: %.2f mean tries, more than 1 / chance' % d['mean'])
    if d['n'] != d['derived']:
        out.append('Divine: pity n %d, chase_pity_core.deriveN gives %d' % (d['n'], d['derived']))
    if d['shift'] > LIMITS['shiftMax'] + 1e-9:
        out.append('Divine: the pity moves the mean chase by %.1f%%' % (100 * d['shift']))
    if not LIMITS['divineHoursMin'] <= d['meanHours'] <= LIMITS['divineHoursMax']:
        out.append('Divine: %.2f h of hunting gold on average (%.1f-%.1f)' % (
            d['meanHours'], LIMITS['divineHoursMin'], LIMITS['divineHoursMax']))
    if d['worstHours'] > LIMITS['divineWorstMax']:
        out.append('Divine: the certain try costs %.2f h, over %.1f' % (d['worstHours'], LIMITS['divineWorstMax']))
    return out


def main(argv):
    n = numbers()
    rows = table(n)
    print('Rarity Forge (O931): item level %d (gold x %.2f), NPC floor %gx' % (
        ILVL, 1 + ILVL / n['forge']['ilvlDiv'], n['forge']['npcFloor']))
    print('%-6s %-8s %6s %6s %10s %8s %10s %12s' % ('step', 'essence', 'count', 'level', 'gold', 'hours', 'npc ratio',
                                                    'floor hits'))
    for r, npc in zip(rows, n['npc']):
        print('%-6d %-8s %6d %6d %10.0f %8.2f %10.3f %12d' % (r['place'], r['tier'], r['count'], r['level'], r['gold'],
                                                             r['hours'], npc['worstRatio'], npc['floorHits']))
    d = divine(n)
    print('Common -> Legendary: %.2f h of hunting gold' % sum(r['hours'] for r in rows[:-1]))
    print('Divine: %g a try, certain at try %d, %.2f tries on average (shift %.1f%%): %.0f gold, %.2f h, %.1f %s '
          'essences; worst %.2f h' % (d['p'], d['n'], d['mean'], 100 * d['shift'], d['meanGold'], d['meanHours'],
                                      d['essences'], d['tier'], d['worstHours']))
    if '--check' in argv:
        bad = problems(n)
        for p in bad:
            print('FAIL ' + p)
        if bad:
            return 1
        print('rarityforge_model: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
