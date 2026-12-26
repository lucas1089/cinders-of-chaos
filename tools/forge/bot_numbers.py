#!/usr/bin/env python3
"""The typical character of a class at a level, for the Forge's robots (O1148): damage on one and on five targets, health pool, healing a
second and the share of a monster's blow that gets through, from the balance models of server/tools (class_dps_model.py, survival_model.py).

usage: python3 -I tools/forge/bot_numbers.py LEVEL CLASS...   -> JSON {"classes": {name: {...}}, "xph": typical experience an hour}
A program of its own: a config changed in the Forge is read again on every run.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..', '..', 'server')
sys.path.insert(0, os.path.join(SERVER, 'tools'))
import class_dps_model as DPS  # noqa: E402
import survival_model as SURV  # noqa: E402

HEAL_CAP = 0.25   # of the pool a second: the model's flat potions are made for late levels, a low level character has smaller ones
FAR = {'Ranger', 'Deadeye', 'Beastmaster', 'Mystic', 'Elementalist', 'Illusionist', 'Necromancer', 'Lich', 'Bone Lord'}   # they fight from 4 squares


def xp_per_hour(level):
    text = open(os.path.join(SERVER, 'data', 'scripts', 'chaos', 'spell_ranks_config.lua'), encoding='utf-8').read()
    block = re.search(r'refXpPerHour = \{(.*?)\n\t\t?\},', text, re.S).group(1)
    points = [(int(a), float(b)) for a, b in re.findall(r'\{(\d+), (\d+)\}', block)]
    return round(SURV.lin(points, level))


def survival(level):
    """the model's row a class; the model knows hunts from its pool: a level with none in its band is asked with a wider one"""
    bal = dict(SURV.dump([1000])['balance'])
    hunt = max(1, level - int(bal['gap']))
    for wide in (1, 3, 10, 30, 90):   # the pool's scaled monsters begin at about level 600; only the mix of their blows is read below that
        try:
            got = SURV.table([hunt], bal_override={'band': bal['band'] * wide})[hunt]
        except ZeroDivisionError:
            continue
        raw = sum(got['pack'][k] for k in ('melee', 'physical', 'element'))
        if raw > 0:
            return got['rows'], raw
    raise SystemExit('no hunt monsters near level %d' % level)


def main(argv):
    level, names = max(1, min(2500, int(argv[0]))), argv[1:]
    rows, raw = survival(level)
    out = {}
    for n in names:
        r = rows[DPS.KEY[n]]
        one, five = DPS.dps(n, level)
        out[n] = {'dps1': max(1, round(one)), 'dps5': max(1, round(five)), 'pool': round(r['pool']), 'heal': round(min(r['heal'], r['pool'] * HEAL_CAP)),
                  'through': round(max(0.05, min(3.0, r['damage'] / raw)), 3), 'reach': 4 if n in FAR else 1}
    print(json.dumps({'classes': out, 'xph': xp_per_hour(level)}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
