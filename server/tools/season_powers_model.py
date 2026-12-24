#!/usr/bin/env python3
"""Seasonal powers (O873 item 10), computed, not measured.

usage: python3 -I server/tools/season_powers_model.py [--check] [--today | --upgrades]

Reads server/data/scripts/chaos/season_powers_config.lua (one power a line) and holds, for every season:
  * at most maxPowers powers, each bonus in (0, cap];
  * every target underplayed: an element in the lower half of the elements of the spells the named rotations use
    (rotation_named.csv, rows `best` at 500 and 1000; the element of a spell from the client spell data), a spell that no
    named rotation of its class uses (season_balance_report.unused_spells);
  * every class's best set with all of the season's powers at most classCap above its best set without them, at 500 and
    1000 on the mean of 1 and 5 targets (rotation_sim.py best_set on a pool whose matching spells hit harder).
No flag prints the table. --today / --upgrades are accepted for the CI pair (the rotation model has one mode).
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
CONFIG = os.path.join(REPO, 'server', 'data', 'scripts', 'chaos', 'season_powers_config.lua')
SPELLDATA = os.path.join(REPO, 'client', 'overlay', 'modules', 'game_chaosspells', 'spelldata.lua')
NAMED = os.path.join(REPO, 'server', 'data', 'spells', 'rotation_named.csv')
LEVELS = (500, 1000)
ELEMENTS = ('physical', 'fire', 'ice', 'energy', 'earth', 'death', 'holy')


def config(text=None):
    """{'cap', 'classCap', 'maxPowers', 'enabled', 'seasons': {id: [power]}}"""
    text = text if text is not None else open(CONFIG, encoding='utf-8').read()
    num = lambda k: float(re.search(r'(?m)^\t%s = ([0-9.]+)' % k, text).group(1))
    out = {'cap': num('cap'), 'classCap': num('classCap'), 'maxPowers': int(num('maxPowers')),
           'enabled': re.search(r'(?m)^\tenabled = (true|false)', text).group(1) == 'true', 'seasons': {}}
    sid = None
    for line in text.splitlines():
        m = re.match(r'\t\t\[(\d+)\] = \{', line)
        if m:
            sid = int(m.group(1))
            out['seasons'][sid] = []
            continue
        m = re.match(r'\t\t\t\{key = "(\w+)", kind = "(\w+)", (?:target = "(\w+)"|spells = \{([0-9, ]+)\}), bonus = ([0-9.]+),', line)
        if m and sid is not None:
            out['seasons'][sid].append({'key': m.group(1), 'kind': m.group(2), 'target': m.group(3),
                                        'spells': [int(x) for x in (m.group(4) or '').split(',') if x.strip()],
                                        'bonus': float(m.group(5))})
    return out


def spell_elements(path=SPELLDATA):
    """{spell name: element} of the client spell data (the Chaos spells; a stock spell has none)"""
    return {m.group(1): m.group(2) for m in re.finditer(r'name = "([^"]+)"[^\n]*?element = "(\w+)"', open(path, encoding='utf-8').read())}


def element_counts(named=NAMED):
    """{element: spells of the `best` named rotations at LEVELS that carry it}"""
    el = spell_elements()
    out = {e: 0 for e in ELEMENTS}
    with open(named, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['rotation'] == 'best' and int(r['level']) in LEVELS:
                for s in r['spells'].split(';'):
                    if el.get(s) in out:
                        out[el[s]] += 1
    return out


def underplayed_elements(counts=None):
    """the lower half of the elements by count (ties at the cut join)"""
    counts = counts if counts is not None else element_counts()
    ranked = sorted(counts.values())
    cut = ranked[len(ranked) // 2]
    return {e for e, n in counts.items() if n <= cut}


def factor_of(powers, element, sid, cap):
    f = 1.0
    for p in powers:
        if (p['kind'] == 'element' and element == p['target']) or (p['kind'] == 'spells' and sid in p['spells']):
            f *= 1 + min(p['bonus'], cap) / 100.0
    return f


def class_gains(powers, cap):
    """rows (class, level, gain1, gain5) of each class's best set with the powers against without"""
    import rotation_sim as R
    spells, model = R.load_all()
    el = spell_elements()
    rows = []
    for cls, _, _ in R.CLASSES:
        for lv in LEVELS:
            a = R.analyse(spells, model, cls, lv)
            base = a['best']
            pool = []
            for p in a['pool']:
                q = R.clone(p)
                f = factor_of(powers, el.get(q.name), q.id, cap)
                q.dmg *= f
                q.dmg5 *= f
                pool.append(q)
            best = R.best_set(pool)
            if best['gap'] > max(base['gap'], R.GCD) + 1e-9:
                # the powered best set has a dead gap the base set did not (rotation_sim.py takes a gap-free set whenever
                # one exists, O1123): the powers left none, so the base set with the powers counts (O136: no long gaps)
                same = {p.words for p in base['spells']}
                _, _, d1, d5 = R.simulate(R.order([q for q in pool if q.words in same]))
                best = {'dps1': d1, 'dps5': d5}
            rows.append((cls, lv, best['dps1'] / base['dps1'] - 1 if base['dps1'] else 0.0,
                         best['dps5'] / base['dps5'] - 1 if base['dps5'] else 0.0))
    return rows


def problems(cfg=None):
    import rotation_sim as R
    import season_balance_report as SB
    cfg = cfg if cfg is not None else config()
    bad = []
    low = underplayed_elements()
    unused = SB.unused_spells()
    spells, _ = R.load_all()
    by_id = {}
    for s in spells:
        by_id.setdefault(s['id'], s)
    for sid, powers in sorted(cfg['seasons'].items()):
        if len(powers) > cfg['maxPowers']:
            bad.append('season %d: %d powers, at most %d' % (sid, len(powers), cfg['maxPowers']))
        for p in powers:
            if not 0 < p['bonus'] <= cfg['cap']:
                bad.append('season %d %s: bonus %g outside (0, %g]' % (sid, p['key'], p['bonus'], cfg['cap']))
            if p['kind'] == 'element' and p['target'] not in low:
                bad.append('season %d %s: %s is not underplayed (lower half: %s)' % (sid, p['key'], p['target'], ', '.join(sorted(low))))
            for x in p['spells']:
                s = by_id.get(x)
                if not s:
                    bad.append('season %d %s: unknown spell id %d' % (sid, p['key'], x))
                elif not any(s['name'] in unused.get(c, []) for c in s['vocations']):
                    bad.append('season %d %s: %s is used by a named rotation of every class that has it' % (sid, p['key'], s['name']))
        for cls, lv, g1, g5 in class_gains(powers, cfg['cap']):
            g = (g1 + g5) / 2
            if g > cfg['classCap'] / 100.0 + 1e-9:
                bad.append('season %d: %s level %d gains %+.1f%% with the powers, over %+g%%' % (sid, cls, lv, 100 * g, cfg['classCap']))
    return bad


def main(argv):
    cfg = config()
    if '--check' in argv:
        bad = problems(cfg)
        for b in bad:
            print(b)
        print('season powers: %s' % ('%d problems' % len(bad) if bad else 'ok (%d seasons, targets underplayed, every class within '
                                     '+%g%% at 500 / 1000)' % (len(cfg['seasons']), cfg['classCap'])))
        return 1 if bad else 0
    print('seasonal powers (O873 item 10), computed, not measured; enabled = %s' % cfg['enabled'])
    print('element counts of the best named rotations at 500 / 1000: %s' % ', '.join(
        '%s %d' % kv for kv in sorted(element_counts().items(), key=lambda kv: kv[1])))
    for sid, powers in sorted(cfg['seasons'].items()):
        print('season %d: %s' % (sid, ', '.join('%s +%g%%' % (p['key'], p['bonus']) for p in powers)))
        for cls, lv, g1, g5 in class_gains(powers, cfg['cap']):
            print('  %-12s %4d  %+5.1f%% %+5.1f%%' % (cls, lv, 100 * g1, 100 * g5))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
