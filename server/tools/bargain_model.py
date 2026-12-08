#!/usr/bin/env python3
"""Rift Bargains (O921): the median class lives through the hardest stack of bargains a rift tier allows (computed, not
measured; server/README.md "Rift Bargains (O921)").

usage: python3 -I server/tools/bargain_model.py [--check] [--today]

The hardest stack: bargain_core.lua B.worstStack (luajit or $LUAJIT): at the tier, the top grade the tier offers, the cap
of bargains (3, 4 from tier 10), the bargains that raise the monsters' damage the most (damage, one elemental brand, rot
at its share, the Rares the Gathering makes over the run), one brand at most. Health, speed and resistance make a fight
longer, not a hit harder: they are the gold faucet's and the clear time's business, not this model's.

The hunt pack: tools/survival_model.py table() at its hunting levels (the bounty pool's monsters of the level, the pack of
survival_balance_config.lua). A level without hunt monsters in the band (pack damage 0) is skipped. The rift tier of a
level is the highest tier a character of the level opens (rift_config.lua tiers minLevel, then `beyond`).

--check (CI), at every hunting level: the median class heals at least SUSTAIN_MIN x the stacked pack damage, and when it
heals less, it lives at least DIE_MIN seconds in the stacked pack. The numbers of the bargains: bargain_config.lua.
"""
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)  # python -I leaves the script's folder out of sys.path
import survival_model as SV  # noqa: E402

SERVER = os.path.normpath(os.path.join(HERE, '..'))

# limits (the reason: a stack of bargains is a choice the player makes for a reward; it may make the pack press harder
# than a hunt, never into a wall for the median class)
SUSTAIN_MIN = 0.90   # healing at least 0.9 x the stacked damage per second
DIE_MIN = 20.0       # and, when the healing is under the damage, at least 20 s to die with it
# hunting levels of the check: the rift tiers' band (tier 1 opens at 100, the last window at 900 and beyond)
LEVELS = [100, 200, 300, 400, 500, 600, 670, 750, 850, 1000]

LUA = r'''
dofile("data/scripts/chaos/bargain_core.lua")
local cfg = dofile("data/scripts/chaos/bargain_config.lua")
local rift = dofile("data/scripts/chaos/rift_config.lua")
local out = {tiers = {}, levels = {}}
for i, t in ipairs(rift.tiers) do out.levels[i] = t.minLevel end
local step = rift.beyond and rift.beyond.minLevelStep or 25
for i = #rift.tiers + 1, 25 do out.levels[i] = rift.tiers[#rift.tiers].minLevel + step * (i - #rift.tiers) end
for t = 1, 25 do
  local w = ChaosBargainCore.worstStack(cfg, t)
  local picks = {}
  for j, k in ipairs(w.picks) do picks[#picks + 1] = string.format("%q", k) end
  out.tiers[t] = string.format('{"damage": %.6f, "grade": %d, "cap": %d, "picks": [%s]}', w.damage, w.grade, w.cap,
    table.concat(picks, ","))
end
local lv = {}
for i, v in ipairs(out.levels) do lv[i] = tostring(v) end
print('{"levels": [' .. table.concat(lv, ",") .. '], "tiers": [' .. table.concat(out.tiers, ",") .. ']}')
'''


def stacks():
    """{'levels': [tier minLevel], 'tiers': [{damage, grade, cap, picks}]} from the Lua core"""
    p = subprocess.run([SV.lua_bin(), '-e', LUA], cwd=SERVER, capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def tier_of(level, levels):
    tier = 1
    for i, lv in enumerate(levels):
        if level >= lv:
            tier = i + 1
    return tier


def evaluate(hl, t, factor):
    """every class in the hunt pack of level hl with the pack damage x factor; the median class's numbers (the median of
    each class's own healing share and seconds, as survival_model.py takes its median)"""
    sus, die, burst = [], [], []
    for r in t['rows'].values():
        damage = r['damage'] * factor
        heal = r['heal']
        sus.append(heal / damage if damage > 0 else float('inf'))
        die.append(float('inf') if heal >= damage else r['pool'] / (damage - heal))
        burst.append(r['pool'] / damage if damage > 0 else float('inf'))
    return {'level': hl, 'factor': factor, 'sustain0': t['median']['sustain'], 'sustain': statistics.median(sus),
            'die': statistics.median(die), 'burst': statistics.median(burst)}


def run(levels=None):
    st = stacks()
    res = SV.table(levels or LEVELS)
    rows = []
    for hl, t in sorted(res.items()):
        if not t['median']['damage'] or t['median']['damage'] <= 0:
            continue
        tier = tier_of(t['player'], st['levels'])
        w = st['tiers'][tier - 1]
        r = evaluate(hl, t, w['damage'])
        r.update({'tier': tier, 'grade': w['grade'], 'cap': w['cap'], 'picks': w['picks']})
        rows.append(r)
    return rows


def check(rows):
    errors = []
    for r in rows:
        if r['sustain'] < SUSTAIN_MIN:
            errors.append('hunt %d (rift tier %d): the median class heals %.2f x the stacked damage, under %.2f' % (
                r['level'], r['tier'], r['sustain'], SUSTAIN_MIN))
        if r['die'] < DIE_MIN:
            errors.append('hunt %d (rift tier %d): the median class dies in %.1f s in the stacked pack, under %.0f s' % (
                r['level'], r['tier'], r['die'], DIE_MIN))
    if not rows:
        errors.append('no hunting level with a pack')
    return errors


def fmt(x):
    return 'never' if x == float('inf') else '%.1f' % x


def report(rows):
    print('Rift Bargains: the median class in a hunt pack under the hardest stack of its rift tier')
    print('%5s %4s %5s %3s %6s %8s %8s %8s %7s  %s' % ('hunt', 'tier', 'grade', 'cap', 'damage', 'sust.0', 'sustain',
                                                       'burst s', 'die s', 'stack'))
    for r in rows:
        print('%5d %4d %5d %3d %6.3f %8.2f %8.2f %8.1f %7s  %s' % (r['level'], r['tier'], r['grade'], r['cap'],
              r['factor'], r['sustain0'], r['sustain'], r['burst'], fmt(r['die']), ', '.join(r['picks'])))


def main(argv):
    argv = SV.SU.from_argv(argv)  # --upgrades (the default since O709) / --today, as every balance model
    rows = run()
    report(rows)
    if '--check' in argv:
        errors = check(rows)
        for e in errors:
            print('FAIL ' + e)
        if errors:
            return 1
        print('OK: %d hunting levels, healing at least %.2f x the stacked damage' % (len(rows), SUSTAIN_MIN))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
