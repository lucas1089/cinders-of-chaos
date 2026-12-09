#!/usr/bin/env python3
"""Tree jewel model (O949), computed not measured.

Every Auto build of every class (passive_builds_data.lua, kind "role", read by tools/tree_jewels_numbers.lua) at levels
500 and 1000 gets the best loadout of maxActive Flawless jewels of tree_jewels_config.lua (any kinds, repeats allowed).
The sockets cost points, so the jewelled build is the build with maxActive points fewer plus the jewels, held against
the build with every point. Limits and the value rule: data/scripts/chaos/tree_jewels_balance_config.lua.

  damage    1 + charStat(strength or intelligence) / 230 by the class's primary stat, x 1 / (1 - charStat(dexterity) / 100)
            for a class that lists dexterity, x (100 + attack speed) under maxAttackSpeed, x (100 + soft(increment))
            through the damage pool's soft cap (incrementPhysical for strength classes, multiIncrement for the others)
  survival  (1 + charStat(vitality) / 100) x the mean of 1 / (1 - absorb) over physical and elemental hits (maxAbsorb),
            x 1 + healShare x (charStat(spirit) + incrementHealth) / 100
  value     damage x survival ^ survivalWeight (as keystone_model.py)

--check: no build's best loadout above maxValueGain, maxDamageGain or maxSurvivalGain; the median class's best gain at
level 1000 at least minValueGain; no jewel above maxJewelPoints; every class's best damage gain applied to
class_dps_model.py keeps the class band; the pity n is the one chase_pity_core.lua derives.

usage: python3 -I server/tools/tree_jewels_model.py [--check] [--detail]
       (spell upgrades on by default, --today the switch-off numbers, as every balance model; O686 phase 3)
"""
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import class_dps_model as C  # noqa: E402
import spell_upgrade_model as SU  # noqa: E402

BALANCE = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'tree_jewels_balance_config.lua')


def read_balance(path=BALANCE):
    text = open(path, encoding='utf-8').read()
    out = {}
    for key, value in re.findall(r'^\s*(\w+)\s*=\s*([\w.]+)\s*,?\s*(?:--.*)?$', text, re.M):
        out[key] = value == 'true' if value in ('true', 'false') else float(value)
    out['levels'] = [int(x) for x in re.search(r'levels = \{([\d, ]+)\}', text).group(1).split(',')]
    return out


def numbers(levels):
    lua = shutil.which('luajit') or shutil.which('lua5.3')
    if not lua:
        raise SystemExit('tree_jewels_model.py: needs luajit or lua5.3')
    raw = subprocess.check_output([lua, 'tools/tree_jewels_numbers.lua'] + [str(lv) for lv in levels], cwd=SERVER)
    return json.loads(raw)


def soft_cap(raw, cap, h):
    return raw if raw <= cap else cap + h * __import__('math').log(1 + (raw - cap) / h)


def char_stat(eff, points, stat):
    knee, cap, mx = eff['charStatKnee'][stat], eff['charStatCap'][stat], eff['charStatMax'][stat]
    share = eff['charStatKneeShare']
    raw = max(0.0, points or 0)
    p = min(raw, cap)
    v = mx * share * p / knee if p <= knee else mx * share + mx * (1 - share) * (p - knee) / (cap - knee)
    if raw > cap:
        slope = mx * (1 - share) / (cap - knee) if cap > knee else 0
        v += slope * (soft_cap(raw, cap, eff['softCap']['charStatH'][stat]) - cap)
    return v


def damage(eff, cls, s):
    prim = cls['primary']
    sec = cls['secondary']
    if 'strength' in prim:
        d = 1 + char_stat(eff, s['strength'], 'strength') / 230
        inc = s['incrementPhysical']
    elif 'intelligence' in prim:
        d = 1 + char_stat(eff, s['intelligence'], 'intelligence') / 230
        inc = s['multiIncrement']
    else:
        d = max(1 + char_stat(eff, s['strength'], 'strength') / 230, 1 + char_stat(eff, s['intelligence'], 'intelligence') / 230)
        inc = max(s['incrementPhysical'], s['multiIncrement'])
    if 'dexterity' in prim or 'dexterity' in sec:
        d /= 1 - char_stat(eff, s['dexterity'], 'dexterity') / 100
    if 'attackSpeed' in prim or 'attackSpeed' in sec:
        d *= 1 + min(eff['maxAttackSpeed'], s['attackSpeed']) / 100
    return d * (100 + C.soft(inc)) / 100


def survival(eff, bal, s):
    hp = 1 + char_stat(eff, s['vitality'], 'vitality') / 100
    cap = eff['maxAbsorb']
    phys = 1 / (1 - min(cap, s['absorbPhysical']) / 100)
    elem = 1 / (1 - min(cap, s['absorbAllElements']) / 100)
    heal = 1 + bal['healShare'] * (char_stat(eff, s['spirit'], 'spirit') + s['incrementHealth']) / 100
    return hp * (phys + elem) / 2 * heal


def value(eff, bal, cls, s):
    d, sv = damage(eff, cls, s), survival(eff, bal, s)
    return d * sv ** bal['survivalWeight'], d, sv


def add(base, stats_list):
    s = dict(base)
    for st in stats_list:
        for k, v in st.items():
            s[k] = s.get(k, 0) + v
    return s


def best_loadout(eff, bal, cls, row, kinds, slots):
    """(gain, dmg gain, survival gain, [kind keys]) of the best loadout against the build with every point"""
    v0, d0, s0 = value(eff, bal, cls, row['full'])
    flawless = [(k['key'], k['stats'][-1]) for k in kinds]
    best = None
    for combo in itertools.combinations_with_replacement(range(len(flawless)), slots):
        s = add(row['short'], [flawless[i][1] for i in combo])
        v, d, sv = value(eff, bal, cls, s)
        if best is None or v > best[0]:
            best = (v, d, sv, [flawless[i][0] for i in combo])
    return best[0] / v0 - 1, best[1] / d0 - 1, best[2] / s0 - 1, best[3]


DISPLAY = {v: k for k, v in C.KEY.items()}


def run():
    bal = read_balance()
    data = numbers(bal['levels'])
    eff, cfg = data['effects'], data['jewels']
    slots = int(cfg['maxActive'])
    rows = []  # (class, level, build id, gain, dgain, sgain, loadout)
    for cls_key in sorted(data['builds']):
        for lv in bal['levels']:
            for row in data['builds'][cls_key][str(lv)]:
                g, dg, sg, load = best_loadout(eff, bal, data['classes'][cls_key], row, cfg['kinds'], slots)
                rows.append((cls_key, lv, row['id'], g, dg, sg, load))
    return bal, data, rows


def class_band(rows, bal):
    """class_dps_model.py with every class's best damage gain at 500 and 1000 (the best of its builds): the problems"""
    out, _med = C.model()
    best = {}
    for cls_key, lv, _bid, _g, dg, _sg, _load in rows:
        best[(cls_key, lv)] = max(best.get((cls_key, lv), 0.0), dg)
    for (cls, lv), row in out.items():
        g = best.get((C.KEY.get(cls), lv), 0.0)
        row['1t'] *= 1 + g
        row['5t'] *= 1 + g
    med = {lv: (statistics.median(out[(c, lv)]['1t'] for c in C.KEY), statistics.median(out[(c, lv)]['5t'] for c in C.KEY))
           for lv in C.LEVELS}
    return C.problems(out, med)


def problems(bal, data, rows):
    bad = []
    cfg = data['jewels']
    for cls_key, lv, bid, g, dg, sg, load in rows:
        name = '%s level %d build %s (%s)' % (cls_key, lv, bid, '+'.join(load))
        if g > bal['maxValueGain']:
            bad.append('%s: value %+.1f%% over the limit %+.0f%%' % (name, g * 100, bal['maxValueGain'] * 100))
        if dg > bal['maxDamageGain']:
            bad.append('%s: damage %+.1f%% over the limit %+.0f%%' % (name, dg * 100, bal['maxDamageGain'] * 100))
        if sg > bal['maxSurvivalGain']:
            bad.append('%s: survival %+.1f%% over the limit %+.0f%%' % (name, sg * 100, bal['maxSurvivalGain'] * 100))
    top = max(bal['levels'])
    per_class = {}
    for cls_key, lv, _bid, g, _dg, _sg, _load in rows:
        if lv == top:
            per_class[cls_key] = max(per_class.get(cls_key, -1.0), g)
    med = statistics.median(per_class.values()) if per_class else 0.0
    if med < bal['minValueGain']:
        bad.append('median class best loadout at level %d: %+.1f%%, under %+.0f%% (a jewel not worth its socket)'
                   % (top, med * 100, bal['minValueGain'] * 100))
    for kind in cfg['kinds']:
        for gi, st in enumerate(kind['stats']):
            pts = sum(st.values())
            if pts > bal['maxJewelPoints']:
                bad.append('%s grade %d: %d points over %d' % (kind['key'], gi + 1, pts, bal['maxJewelPoints']))
    if bal.get('pityDerived') and int(cfg['pity']['n']) != int(data['pity']['derived']):
        bad.append('pity n %d, chase_pity_core.lua derives %d' % (cfg['pity']['n'], data['pity']['derived']))
    if data['sockets'] < slots_needed(cfg):
        bad.append('fewer sockets (%d) than maxActive' % data['sockets'])
    if bal.get('classBand'):
        for p in class_band(rows, bal):
            bad.append('class band with the jewels: ' + p)
    return bad, med


def slots_needed(cfg):
    return int(cfg['maxActive'])


def table(rows, detail=False):
    """every build (detail) or the best build of each class and level"""
    lines = ['%-13s %5s %-28s %8s %8s %8s  %s' % ('class', 'level', 'build', 'value', 'damage', 'surv', 'best loadout')]
    if not detail:
        best = {}
        for r in rows:
            if (r[0], r[1]) not in best or r[3] > best[(r[0], r[1])][3]:
                best[(r[0], r[1])] = r
        rows = [best[k] for k in sorted(best)]
    for cls_key, lv, bid, g, dg, sg, load in rows:
        lines.append('%-13s %5d %-28s %+7.1f%% %+7.1f%% %+7.1f%%  %s' % (cls_key, lv, bid, g * 100, dg * 100, sg * 100,
                                                                          '+'.join(load)))
    return '\n'.join(lines)


def main(argv):
    argv = SU.from_argv(argv)
    bal, data, rows = run()
    print(SU.banner())
    print(table(rows, '--detail' in argv))
    bad, med = problems(bal, data, rows)
    print('median class best loadout at level %d: %+.1f%%; pity n %d (mean %.1f boss kills, %.1f%% shorter)'
          % (max(bal['levels']), med * 100, data['jewels']['pity']['n'], data['pity']['mean'], data['pity']['shift'] * 100))
    if '--check' in argv:
        for b in bad:
            print('FAIL', b)
        print('tree_jewels_model: %s' % ('OK' if not bad else '%d problems' % len(bad)))
        return 1 if bad else 0
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
