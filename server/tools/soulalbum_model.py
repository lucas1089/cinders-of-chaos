#!/usr/bin/env python3
"""Soul Album model (O930), computed, not measured: is a page a real goal of the hunt, its bonus small enough to keep the
damage models whole, and the Soul Dust free of a loop?

Inputs, all read, none copied:
- soulalbum_config.lua and bestiary_config.lua through tools/soulalbum_numbers.lua (the soul rate of every difficulty band
  at its Mastered stage, the slots, the bonus, the prices, the recycle rows);
- gold_faucets_balance_config.lua `huntKills` (kills an hour of the median class by level, the pack model's numbers).

What it checks (LIMITS below, each with its reason):
- bonus: a family's album bonus plus the Bestiary's best completion bonus stays at most `bonus.maxTotal` (5), and the album
  bonus alone at most ALBUM_MAX (2). The bonus is a flat percent of every class's damage against one family, so the class
  spread of class_dps_model.py does not move (every class times the same factor); pack_model.py's kill time of a family's
  pack falls by at most 1 - 100 / (100 + maxPerFamily) (under 2%), inside its own band (LATE_MAX 3.0 is a ceiling).
- pace: hours to fill a page at the middle level of its band: slots x kills a soul / kills an hour x SPREAD (the page's
  monsters live in several hunts). Every band within 0.3 - 8 hours: not free, not a wall.
- souls: kills a soul at least the Studied stage of the band (a soul is never ahead of the Bestiary's own study) and at most
  its Completed stage (every entry the character completes gives one on average).
- dust: a bought soul costs at least 3 duplicates (`soulPrice` >= 3 x `soulRecycle`), so a soul bought and recycled never
  pays; Legendary cards give nothing; a band's price is at most the duplicates of completing two entries of that band.

No flag prints the table.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)

# the monsters of a page live in several hunts: the walk between them and the kills of other monsters (assumption)
SPREAD = 2.0
# the middle hunting level of each band (bestiary_config.lua maxLevel; deadly: the late hunts)
BAND_LEVEL = {'harmless': 10, 'easy': 30, 'medium': 100, 'hard': 270, 'challenging': 600, 'deadly': 1300}

LIMITS = {
    'albumMax': 2,       # percent against one family from the album
    'totalMax': 5,       # album and Bestiary together (config bonus.maxTotal, held here as well)
    'pageHoursMin': 0.3,  # a page is never free
    'pageHoursMax': 8.0,  # nor a wall
    'buyDupesMin': 3,     # a bought soul costs at least 3 duplicates
    'buyCompletedMax': 2,  # at most the duplicates of completing two entries
}


def lua():
    for exe in ('luajit', 'lua5.3', 'lua'):
        try:
            subprocess.run([exe, '-v'], capture_output=True, check=False)
            return exe
        except OSError:
            continue
    raise SystemExit('soulalbum_model: needs luajit or lua5.3')


def numbers(text=None):
    if text is None:
        text = subprocess.run([lua(), 'tools/soulalbum_numbers.lua'], cwd=SERVER, capture_output=True, text=True,
                              check=True).stdout
    out = {'band': {}, 'hunt': []}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        kv = dict(p.split('=', 1) for p in parts[1:] if '=' in p)
        if parts[0] == 'band':
            out['band'][kv['key']] = {k: float(v) for k, v in kv.items() if k != 'key'}
        elif parts[0] == 'hunt':
            out['hunt'].append((int(kv['level']), int(kv['kills'])))
        elif parts[0] in ('album', 'dust'):
            out[parts[0]] = {k: float(v) for k, v in kv.items()}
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
    rows = []
    for key, b in n['band'].items():
        level = BAND_LEVEL.get(key, 100)
        kph = lin(n['hunt'], level)
        hours = n['album']['slots'] * b['kps'] * SPREAD / kph
        rows.append({'key': key, 'level': level, 'kps': b['kps'], 'studied': b['studied'], 'completed': b['completed'],
                     'kph': kph, 'hours': hours, 'price': b['price'],
                     'completedDupes': max(0.0, b['completed'] / b['kps'] - 1) * n['dust']['soulRecycle']})
    return rows


def problems(n=None):
    n = n or numbers()
    out = []
    a, d = n['album'], n['dust']
    if a['maxPerFamily'] > LIMITS['albumMax']:
        out.append('album bonus %g%% over %g%%' % (a['maxPerFamily'], LIMITS['albumMax']))
    if a['maxPerFamily'] + a['bestiaryMax'] > min(a['maxTotal'], LIMITS['totalMax']):
        out.append('album %g%% + Bestiary %g%% over %g%%' % (a['maxPerFamily'], a['bestiaryMax'], LIMITS['totalMax']))
    if d['legendary'] != 0:
        out.append('a Legendary card gives dust')
    for r in table(n):
        if not LIMITS['pageHoursMin'] <= r['hours'] <= LIMITS['pageHoursMax']:
            out.append('%s: a page takes %.2f h (%.1f-%.1f)' % (r['key'], r['hours'], LIMITS['pageHoursMin'],
                                                                 LIMITS['pageHoursMax']))
        if r['kps'] < r['studied']:
            out.append('%s: a soul every %.0f kills, ahead of Studied (%d)' % (r['key'], r['kps'], r['studied']))
        if r['kps'] > r['completed']:
            out.append('%s: a soul every %.0f kills, past Completed (%d)' % (r['key'], r['kps'], r['completed']))
        if r['price'] < LIMITS['buyDupesMin'] * d['soulRecycle']:
            out.append('%s: a soul costs %g dust, under %d duplicates' % (r['key'], r['price'], LIMITS['buyDupesMin']))
        if r['price'] > LIMITS['buyCompletedMax'] * max(1.0, r['completedDupes']):
            out.append('%s: a soul costs %g dust, more than two Completed entries give (%.1f)' % (
                r['key'], r['price'], r['completedDupes']))
    return out


def main(argv):
    n = numbers()
    rows = table(n)
    print('Soul Album (O930): bonus %g%% a page, at most %g%% a family (+ Bestiary %g%% <= %g%%); pack time -%.1f%%' % (
        n['album']['perPage'], n['album']['maxPerFamily'], n['album']['bestiaryMax'], n['album']['maxTotal'],
        100 * (1 - 100 / (100 + n['album']['maxPerFamily']))))
    print('%-12s %6s %8s %8s %10s %8s %7s %8s' % ('band', 'level', 'kps', 'studied', 'completed', 'hours', 'price',
                                                  'dupes'))
    for r in rows:
        print('%-12s %6d %8.0f %8d %10d %8.2f %7g %8.1f' % (r['key'], r['level'], r['kps'], r['studied'], r['completed'],
                                                           r['hours'], r['price'], r['completedDupes']))
    if '--check' in argv:
        bad = problems(n)
        for p in bad:
            print('FAIL ' + p)
        if bad:
            return 1
        print('soulalbum_model: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
