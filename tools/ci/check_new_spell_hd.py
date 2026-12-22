#!/usr/bin/env python3
"""The new spells keep their approved figures with the client option "HD effects" on (owner 2026-12-22).

The option (O801, game_hdfx) swaps an effect or missile id for an HD sheet when the id has a row in
client/overlay/data/hdfx/map.txt. The server sends the id only, so a row of an id a new spell sends hides that spell's
figure. The source of the map is client/tools/sprites/art_import/hd_fx_map.csv (gen_hd_fx.py): a `keep` row draws the pair.

    python3 -I tools/ci/check_new_spell_hd.py            # the check, at the live pair (client_pair.py PAIR_ASSETS)
    python3 -I tools/ci/check_new_spell_hd.py --measure  # prints the shared ids, their spells and the counts as measured

Held, for the 189 new spells (ids 256-444):
  1. no id of the new spells' figure tables is in the map: every plain effect, every heading, every missile (FIGURES);
  2. the real spell scripts run on the mocked engine (spell_fx_probe.lua: every vocation, a far and a near target, four
     directions) and nothing they send is in the map: effects, missiles and the hit effect of a combat call;
  3. SHARED is the closed exception: ids the old game sends too, so they stay HD. The list may only shrink: a new id or a
     new spell on it fails, and so does a row that no longer holds;
  4. the old effects stay HD: a row kept for the new spells (REASON) is an id no old spell sends, the map keeps at least
     MAP_MIN rows and the old spells send at least OLD_HD_MIN ids that have one.
A cast with a Form or awakened may also send an effect of the element kit all spells share: not held here.

Needs lua5.3 (or lua53)."""
import concurrent.futures
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_spell_fx as fx  # noqa: E402

ROOT = fx.ROOT
TABLE = os.path.join(ROOT, 'client/tools/sprites/art_import/hd_fx_map.csv')
MAP = os.path.join(ROOT, 'client/overlay/data/hdfx/map.txt')
LIB = os.path.join(ROOT, 'server/data/lib')
FIGURES = ('chaos_new_spell_pack_ids.lua', 'chaos_new_spell_fx_ids.lua', 'chaos_mega5_fx_ids.lua')
FIRST, LAST = 256, 444
REASON = 'new spells: the approved figure stays with HD effects on (2026-12-22)'
MAP_MIN = 4218
OLD_HD_MIN = 214

# spells whose cast sends nothing in the mock (a group heal with nobody to heal): rule 1 holds their figures
SILENT = {336, 417}

# (kind, id): who else sends it, the new spells that do. Closed: it may only shrink.
SHARED = {
    ('e', 1): ('the red blood hit: Gorehook, Razor Rain, Bloodrage, weapon hits',
        {280, 282, 301, 303, 341, 355}),
    ('e', 3): ('the puff: Iaijutsu, refused casts, the engine',
        {409}),
    ('e', 4): ('the block hit: Snare Trap, the engine',
        {358}),
    ('e', 10): ('the physical hit area: Ashen Fist, Bone Spear, Iron Chain',
        {256, 265, 268, 283, 293, 294, 365, 382, 412}),
    ('e', 12): ('the energy hit: Prismatic Rupture, the engine',
        {328}),
    ('e', 13): ('the blue shimmer: Lightward, Ironhold, the engine',
        {273, 315, 318, 324, 333}),
    ('e', 14): ('the red shimmer: Red Frenzy, Bloodrage',
        {327}),
    ('e', 15): ('the green shimmer: Tautstring, heals, the engine',
        {264, 300, 309, 316, 325, 334, 372, 381, 390, 399, 408, 409}),
    ('e', 18): ('the death hit: Marrow Bolt, Grave Nova, the engine',
        {374, 400}),
    ('e', 21): ("the poison hit: Packhunter's Dart, Venom Spiral",
        {304, 337}),
    ('e', 37): ('the fire hit: runes, monsters, the engine',
        {310, 322, 391}),
    ('e', 40): ('the holy hit: Judgement, Radiant Smite, Sunspear',
        {284, 418, 427, 436}),
    ('e', 44): ('the ice hit: Eclipse of Ruin, the engine',
        {373}),
    ('e', 389): ('blood_ring: Iron Bellow, Town Portal, cosmetics',
        {263, 272, 281}),
    ('e', 452): ('earth_spikes: Quaking Stomp, boss hits, Forms of 69 old spells',
        {258, 260, 269, 276}),
    ('e', 482): ('blunt_smash: boss and rift hits, Town Portal',
        {265}),
    ('e', 494): ('heavy_cleave_e: Rending Pounce',
        {266, 275}),
    ('e', 510): ('claw_rake_e: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 530): ('dome_blast_holy: Bell of Reckoning, Rampart Quake, Pyre of Absolution',
        {422, 431, 440}),
    ('e', 3036): ('mega_gravity_press, the slowed mark: Shattered Psyche and every slow',
        {265, 290, 308, 353, 355, 364, 373, 380, 389, 436}),
    ('m', 129): ("holy_spear: Judgement, Lance of Vigil, Heretic's Brand, Dawnbreaker Shot",
        {438}),
}


def read_map(path=MAP):
    """{(kind, id)} drawn in HD"""
    out = set()
    with open(path, encoding='utf-8') as f:
        for line in f:
            w = line.split()
            if len(w) == 8 and w[0] in ('e', 'm'):
                out.add((w[0], int(w[1])))
    return out


def read_table(path=TABLE):
    """{(kind, id): (key, reason)}"""
    with open(path, newline='', encoding='utf-8') as f:
        return {(r['kind'][0], int(r['id'])): (r['key'], r['reason']) for r in csv.DictReader(f)}


FIGURE = re.compile(r'^\s*(\w+) = \{id = (\d+),')
HEAD = re.compile(r'^\s*(\w+) = \{src = ')


def read_figures(text):
    """{(kind, id): name} of a generated id table: effects, the headings of `heads`, missiles"""
    out = {}
    section, head = '', ''
    for line in text.split('\n'):
        m = re.match(r'^\t(\w+) = \{$', line)
        if m:
            section = m.group(1)
            continue
        m = HEAD.match(line)
        if m:
            head = m.group(1)
            continue
        m = FIGURE.match(line)
        if m:
            name = '%s %s' % (head, m.group(1)) if section == 'heads' else m.group(1)
            out[('m' if section == 'missiles' else 'e', int(m.group(2)))] = name
    return out


def load_figures():
    out = {}
    for name in FIGURES:
        with open(os.path.join(LIB, name), encoding='utf-8') as f:
            rows = read_figures(f.read())
        if not rows:
            raise ValueError('%s: no id read' % name)
        out.update(rows)
    return out


# ------------------------------------------------------------------------------------------------ the casts

def lua():
    for name in ('lua5.3', 'lua53'):
        if shutil.which(name):
            return shutil.which(name)
    raise SystemExit('check_new_spell_hd: needs lua5.3')


def make_root():
    try:
        return fx.make_root()
    except OSError:                       # Windows without the right to make symbolic links: a copy
        root = tempfile.mkdtemp(prefix='newspellhd_')
        for a, b in (('lib', 'lib'), ('scripts/chaos', 'scripts/chaos'), ('spells/chaos', 'spells/scripts/chaos')):
            shutil.copytree(os.path.join(ROOT, 'server/data', a), os.path.join(root, 'data', b))
        shutil.copy(fx.FORMS, os.path.join(root, 'data/spells/forms.csv'))
        shutil.copy(fx.AWAKENED, os.path.join(root, 'data/spells/awakened.csv'))
        return root


def sent(lines):
    """{(kind, id)} of one run: the effects, the missiles and the hit effects of the combat calls"""
    out = {('e', i) for i in fx.parse_probe(lines)}
    for line in lines:
        w = line.split('\t')
        if len(w) > 1 and w[1].isdigit() and w[0] in ('ANI', 'HIT'):
            out.add(('m' if w[0] == 'ANI' else 'e', int(w[1])))
    return out


def cast_all(spells, pair):
    """{spell id: {(kind, id)}} over every vocation, a target 5 and 1 tiles away, the four directions; and the errors"""
    root, exe = make_root(), lua()
    errs = []

    def run(job):
        s, voc, dx, d = job
        env = dict(os.environ, CHAOS_PROBE_HITS='1')
        if s['name'] in fx.GROUND_PROBE:
            env['CHAOS_PROBE_GROUND'] = '1'
        p = subprocess.run([exe, fx.PROBE, str(fx.VOC[voc]), str(s['id']), s['script'], '300', str(dx), '0', '', str(pair),
                            'plain', str(d)], cwd=root, capture_output=True, text=True, timeout=60, env=env)
        if p.returncode or p.stderr.strip():
            errs.append('%s (%d) as %s: %s' % (s['name'], s['id'], voc, p.stderr.strip()[-300:]))
        return s['id'], sent(p.stdout.split('\n'))
    try:
        jobs = [(s, v, dx, d) for s in spells for v in s['vocs'] if v in fx.VOC for dx in (5, 1) for d in range(4)]
        out = {s['id']: set() for s in spells}
        with concurrent.futures.ThreadPoolExecutor(max(4, 2 * (os.cpu_count() or 2))) as ex:
            for sid, ids in ex.map(run, jobs):
                out[sid] |= ids
        return out, errs
    finally:
        shutil.rmtree(root, ignore_errors=True)


# ------------------------------------------------------------------------------------------------ the rules

def label(key):
    return '%s %d' % ('missile' if key[0] == 'm' else 'effect', key[1])


def is_new(sid):
    return FIRST <= sid <= LAST


def figure_errors(figures, hd):
    """rule 1"""
    return ['%s (%s) is a figure of a new spell and is drawn in HD: a keep row in hd_fx_map.csv, then gen_hd_fx.py map' % (label(k), figures[k])
            for k in sorted(figures) if k in hd]


def cast_errors(casts, hd, names, shared, silent):
    """rules 2 and 3"""
    errs = []
    users = {}
    for sid in sorted(casts):
        if not is_new(sid):
            continue
        if not casts[sid] and sid not in silent:
            errs.append('%s (%d) sends nothing in the probe: it is not checked' % (names[sid], sid))
        if casts[sid] and sid in silent:
            errs.append('SILENT: %s (%d) sends effects now, take it off the list' % (names[sid], sid))
        for k in sorted(casts[sid]):
            users.setdefault(k, set()).add(sid)
            if k in hd and sid not in shared.get(k, ('', ()))[1]:
                errs.append('%s (%d) sends %s, drawn in HD' % (names[sid], sid, label(k)))
    for k, (_, spells) in sorted(shared.items()):
        if k not in hd:
            errs.append('SHARED: %s is not in the HD map: take it off the list (or give the old effect its row back)' % label(k))
        gone = sorted(set(spells) - users.get(k, set()))
        if gone:
            errs.append('SHARED: %s is no longer sent by %s: take them off its row' % (label(k), gone))
    return errs


def old_errors(casts, hd, table, map_min, old_min):
    """rule 4"""
    errs = []
    old = set()
    for sid, ids in casts.items():
        if not is_new(sid):
            old |= ids
    for k, (key, reason) in sorted(table.items()):
        if reason == REASON and k in old:
            errs.append('%s is kept for the new spells but an old spell sends it: it must stay HD' % label(k))
    if len(hd) < map_min:
        errs.append('the HD map has %d rows, under %d: old effects lost their HD sheet' % (len(hd), map_min))
    n = len(old & hd)
    if n < old_min:
        errs.append('the old spells send %d HD ids, under %d: old effects lost their HD sheet' % (n, old_min))
    return errs


def table_errors(table, hd):
    """map.txt and its source say the same (gen_hd_fx.py --check holds the text; this one needs no numpy)"""
    drawn = {k for k, (key, _) in table.items() if key != 'keep'}
    return ['%s: hd_fx_map.csv and map.txt differ, run gen_hd_fx.py map' % label(k) for k in sorted(drawn ^ hd)]


def main(argv):
    spells = fx.chaos_spells()
    names = {s['id']: s['name'] for s in spells}
    new = [i for i in names if is_new(i)]
    hd, table, figures = read_map(), read_table(), load_figures()
    casts, errs = cast_all(spells, fx.live_pair())
    if '--measure' in argv:
        users = {}
        for sid in new:
            for k in casts[sid] & hd:
                users.setdefault(k, []).append(sid)
        for k in sorted(users):
            print(k, 'figure' if k in figures else 'support', sorted(users[k]),
                  'old: %s' % ', '.join(names[i] for i in sorted(casts) if not is_new(i) and k in casts[i]))
        old = set().union(*(casts[i] for i in casts if not is_new(i)))
        print('map rows', len(hd), 'old spells send', len(old & hd), 'silent', [i for i in new if not casts[i]])
        return 0
    if sorted(new) != list(range(FIRST, LAST + 1)):
        errs.append('%d new spells found in spells_chaos.xml, not every id of %d-%d' % (len(new), FIRST, LAST))
    errs += table_errors(table, hd) + figure_errors(figures, hd)
    errs += cast_errors(casts, hd, names, SHARED, SILENT) + old_errors(casts, hd, table, MAP_MIN, OLD_HD_MIN)
    for e in errs:
        print('check_new_spell_hd:', e)
    if errs:
        hit = {i for i in new if any(k in hd and i not in SHARED.get(k, ('', ()))[1] for k in casts[i])}
        print('check_new_spell_hd: %d errors; %d figure ids in the HD map, %d of %d new spells send an id that must not be HD'
              % (len(errs), len(set(figures) & hd), len(hit), len(new)))
        return 1
    print('check_new_spell_hd: ok (%d new spells, %d figure ids, %d shared ids, %d HD rows)'
          % (len(new), len(figures), len(SHARED), len(hd)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
