#!/usr/bin/env python3
"""Boss trophies model (O932), computed, not measured: is a Gold trophy a goal and not a grind, the fusion a gold sink, and
the trophy free of a loop and of power?

Inputs, all read, none copied:
- trophies_config.lua (the drop chance, the first kill, the copies and the gold of a fusion, the grades, the item ids);
- hunt_gold_config.lua `hunting` (the one gold curve, gold an hour of hunting by level);
- data/lib/chaos_item_prices_data.lua (the NPC sale prices) and the npc lists of the repository (tools/ci/check_npc_prices.py).

What it checks (LIMITS below, each with its reason):
- pace: the boss kills to a Gold trophy on average (the first kill drops, then 1 / chance a trophy; 3^(grades-1) Bronze
  make a Gold) within KILLS (a chase of many weeks, not a season), and the first Silver within SILVER_KILLS.
- gold: the gold of the fusions to a Gold trophy at most GOLD_HOURS of hunting gold at BOSS_LEVEL (the bosses of the
  trophies are raid, Ascended, world and Cinderheart bosses: late content), and more than 0 (a sink).
- loop: no NPC price for any trophy id (an NPC never buys one; the market is between players), so gold in fusions never
  comes back from a shop.
- power: the config names no bonus (`bonus`, `damage`, `xp`, `rested` fields): a trophy is cosmetic, as the hideout.
It adds no gold and no coin, so gold_faucets_model.lua does not move; the fusion gold goes to the sink "trophies".
No flag prints the table.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'trophies_config.lua')
GOLD = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'hunt_gold_config.lua')
PRICES = os.path.join(SERVER, 'data', 'lib', 'chaos_item_prices_data.lua')

BOSS_LEVEL = 800  # the level the trophy bosses are fought at (raids 500+, world bosses and Ascended later)

LIMITS = {
    'silverMax': 15,   # boss kills to the first Silver
    'goldMin': 12,     # a Gold trophy is a chase
    'goldMax': 60,     # but not a season of one boss
    'goldHours': 1.0,  # the fusion gold of a Gold trophy at most an hour of hunting gold
}


def config(text=None):
    text = text if text is not None else open(CONFIG, encoding='utf-8').read()
    m = re.search(r'\bdrop\s*=\s*\{first\s*=\s*(\w+),\s*chance\s*=\s*([\d.]+)\}', text)
    f = re.search(r'\bfuse\s*=\s*\{copies\s*=\s*(\d+),\s*gold\s*=\s*\{([\d,\s]+)\}\}', text)
    grades = re.findall(r'"(\w+)"', re.search(r'\bgrades\s*=\s*\{([^}]*)\}', text).group(1))
    bosses = re.findall(r'\{key = "(\w+)"', text)
    first = int(re.search(r'\bfirstItem\s*=\s*(\d+)', text).group(1))
    return {'first': m.group(1) == 'true', 'chance': float(m.group(2)), 'copies': int(f.group(1)),
            'gold': [int(x) for x in re.findall(r'\d+', f.group(2))], 'grades': len(grades), 'bosses': len(bosses),
            'firstItem': first, 'power': re.findall(r'\b(bonus|damage|xp|rested)\s*=', text)}


def hunting(text=None):
    text = text if text is not None else open(GOLD, encoding='utf-8').read()
    body = re.search(r'\bhunting\s*=\s*\{(.*?\})\s*\}', text, re.S).group(1)
    return [(int(a), int(b)) for a, b in re.findall(r'\{(\d+),\s*(\d+)\}', body)]


def prices(text=None):
    text = text if text is not None else open(PRICES, encoding='utf-8').read()
    return {int(a) for a, _ in re.findall(r'\[(\d+)\]\s*=\s*(\d+)', text)}


def lin(points, x):
    points = sorted(points)
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def table(c=None, hunt=None):
    c = c or config()
    hunt = hunt or hunting()
    rows = []
    gold = 0
    for g in range(1, c['grades'] + 1):
        bronzes = c['copies'] ** (g - 1)
        kills = (1 if c['first'] else 1 / c['chance']) + (bronzes - 1) / c['chance']
        if g > 1:
            gold = gold * c['copies'] + c['gold'][g - 2]
        rows.append({'grade': g, 'bronzes': bronzes, 'kills': kills, 'gold': gold,
                     'hours': gold / lin(hunt, BOSS_LEVEL)})
    return rows


def problems(c=None, hunt=None, priced=None):
    c = c or config()
    priced = prices() if priced is None else priced
    out = []
    rows = table(c, hunt)
    if len(rows) >= 2 and rows[1]['kills'] > LIMITS['silverMax']:
        out.append('the first Silver takes %.1f kills, over %d' % (rows[1]['kills'], LIMITS['silverMax']))
    top = rows[-1]
    if not LIMITS['goldMin'] <= top['kills'] <= LIMITS['goldMax']:
        out.append('a Gold trophy takes %.1f kills (%d-%d)' % (top['kills'], LIMITS['goldMin'], LIMITS['goldMax']))
    if top['gold'] <= 0:
        out.append('the fusion costs no gold: no sink')
    if top['hours'] > LIMITS['goldHours']:
        out.append('a Gold trophy costs %.2f h of hunting gold, over %.1f' % (top['hours'], LIMITS['goldHours']))
    ids = range(c['firstItem'], c['firstItem'] + c['bosses'] * c['grades'])
    sold = sorted(set(ids) & priced)
    if sold:
        out.append('an NPC buys trophy ids %r' % sold)
    if c['power']:
        out.append('the config names a bonus field (%s): trophies are cosmetic' % ', '.join(sorted(set(c['power']))))
    return out


def main(argv):
    c = config()
    print('Boss trophies (O932): drop %g a kill (first kill %s), %d copies a fusion, %d bosses, items %d-%d' % (
        c['chance'], 'always' if c['first'] else 'by chance', c['copies'], c['bosses'], c['firstItem'],
        c['firstItem'] + c['bosses'] * c['grades'] - 1))
    print('%-6s %8s %8s %10s %8s' % ('grade', 'bronzes', 'kills', 'gold', 'hours'))
    for r in table(c):
        print('%-6d %8d %8.1f %10d %8.2f' % (r['grade'], r['bronzes'], r['kills'], r['gold'], r['hours']))
    if '--check' in argv:
        bad = problems(c)
        for p in bad:
            print('FAIL ' + p)
        if bad:
            return 1
        print('trophies_model: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
