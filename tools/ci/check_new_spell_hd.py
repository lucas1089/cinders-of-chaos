#!/usr/bin/env python3
"""The new spells keep their approved figures with the client option "HD effects" on (owner 2026-12-22).

The option (O801, game_hdfx) swaps an effect or missile id for an HD sheet when the id has a row in
client/overlay/data/hdfx/map.txt. The server sends the id only, so a row of an id a new spell sends hides that spell's
figure. The source of the map is client/tools/sprites/art_import/hd_fx_map.csv (gen_hd_fx.py): a `keep` row draws the pair.

    python3 -I tools/ci/check_new_spell_hd.py            # the check, at the live pair (client_pair.py PAIR_ASSETS)
    python3 -I tools/ci/check_new_spell_hd.py --measure  # prints the shared ids, their spells and the counts as measured
    python3 -I tools/ci/check_new_spell_hd.py --cover    # and the lines that send an effect and that no scene ran

Held, for the 189 new spells (ids 256-444):
  1. no id of the new spells' figure tables is in the map: every plain effect, every heading, every missile (FIGURES);
  2. the real spell scripts play the scenes of spell_fx_scene.lua on the mocked engine of spell_fx_probe.lua and nothing the
     client gets is in the map: effects, missiles AFTER the server's missile table (src-patch 0045: `fire_bolt` 116 leaves as
     173), the hit effect of a combat call. The scenes: eight directions, near and far, one enemy or a crowd, enemies that die,
     a boss, a player, a party, minions and wolves near and far, corpses, no tile to land on, nobody near, every chance true or
     none, the timers of the spell run to their end, a second cast; then a basic attack, a hit taken, a kill and the thinks,
     counted when they send something they do not send without the cast. A spell that sends nothing, or a script error, fails;
  3. SHARED is the closed exception: ids the old game sends too, so they stay HD. The list may only shrink: a new id or a
     new spell on it fails, and so does a row that no longer holds;
  4. ENGINE: the engine's own effect of a damage hit, by element, is HD for every hit of the game, old or new. Closed too;
  5. the old effects stay HD: a row kept for the new spells (REASON) is a figure or an id a new spell sends, and none an old
     spell sends; the map keeps at least MAP_MIN rows; every id of OLD_HD (what the old spells send in HD) has its row;
  6. NARROW: rules 1 to 3 are for a client with 16-bit missile ids (feature 77). Without them the server sends an old one-byte
     missile for an id above 255, in HD. Closed too. A client that has this map can be without them: it asks at login only when
     the 4 bytes of the "W" block fit the 128-byte login block (client base patch 0208). A long account name, password and
     character name together leave no room: by an estimate on a local base client, a block of 125 to 128 bytes. Such a
     client never draws the purchased projectiles, HD on or off.

Not measured, and not claimed:
  - a Form that converts the element, and an awakened cast, may show the element's effects in place of the spell's own figure,
    as with the option off: those are shared with the old spells and HD;
  - the ticks and the icon of a damage condition (poison 337 348, fire 419, dazzled 427), the slowed, stunned and other marks
    the client draws, spell combos, supports, skins and the critical mark of a hit: the same effects for old and new spells;
  - the scenes are a choice of cases, not a proof: a branch none of them reaches is not seen. --cover lists the lines of the
    new spells' scripts that no scene ran.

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
FIGURES = ('chaos_new_spell_pack_ids.lua', 'chaos_new_spell_fx_ids.lua', 'chaos_mega5_fx_ids.lua', 'chaos_ground_fix_fx_ids.lua')
FIRST, LAST = 256, 444
REASON = 'new spells: the approved figure stays with HD effects on (2026-12-22)'
MAP_MIN = 4216

# (kind, id): who else sends it, the new spells that do. Closed: it may only shrink.
SHARED = {
    ('e', 1): ('the red blood hit: Gorehook, Razor Rain, Bloodrage, weapon hits',
        {259, 275, 277, 278, 280, 282, 301, 303, 338, 341, 346, 355, 356, 358, 359}),
    ('e', 3): ('the puff: Iaijutsu, refused casts, the engine',
        {392, 393, 401, 409}),
    ('e', 4): ('the block hit: Snare Trap, the engine',
        {358, 361}),
    ('e', 10): ('the physical hit area: Ashen Fist, Bone Spear, Iron Chain',
        {256, 257, 258, 259, 260, 265, 266, 268, 269, 274, 276, 283, 292, 293, 294, 296, 305, 339, 365, 382, 383,
         384, 386, 394, 401, 403, 412}),
    ('e', 12): ('the energy hit: Prismatic Rupture, the engine',
        {295, 312, 313, 314, 321, 329, 331, 332, 357, 412}),
    ('e', 13): ('the blue shimmer: Lightward, Ironhold, the engine',
        {273, 291, 315, 318, 324, 333}),
    ('e', 14): ('the red shimmer: Red Frenzy, Bloodrage',
        {327}),
    ('e', 15): ('the green shimmer: Tautstring, heals, the engine',
        {264, 300, 309, 316, 325, 334, 336, 372, 381, 390, 399, 408, 409, 410, 413, 417}),
    ('e', 18): ('the death hit: Marrow Bolt, Grave Nova, the engine',
        {330, 340, 347, 349, 364, 366, 367, 368, 374, 375, 376, 385, 400, 402, 404}),
    ('e', 21): ("the poison hit: Packhunter's Dart, Venom Spiral",
        {267, 302, 304, 314, 337, 348, 410, 411, 412, 413}),
    ('e', 37): ('the fire hit: monsters, item powers',
        {310, 313, 314, 319, 322, 323, 391, 395, 412, 419, 430}),
    ('e', 40): ('the holy hit: Judgement, Radiant Smite, Sunspear',
        {284, 285, 286, 287, 289, 418, 420, 421, 422, 427, 428, 429, 431, 436, 437, 438, 439, 440}),
    ('e', 44): ('the ice hit: Eclipse of Ruin, the engine',
        {311, 313, 314, 320, 373, 377, 412}),
    ('e', 389): ('blood_ring: Iron Bellow, Town Portal, cosmetics',
        {263, 272, 281}),
    ('e', 415): ('crit_burst: Last Breath, Death Between Heartbeats, every critical hit',
        {350}),
    ('e', 452): ('earth_spikes: Quaking Stomp, boss hits, Forms of 69 old spells',
        {258, 260, 269, 276}),
    ('e', 482): ('blunt_smash: boss and rift hits, Town Portal',
        {265}),
    ('e', 492): ('heavy_cleave_n: Rending Pounce',
        {266, 275}),
    ('e', 493): ('heavy_cleave_ne: Rending Pounce',
        {266, 275}),
    ('e', 494): ('heavy_cleave_e: Rending Pounce',
        {266, 275}),
    ('e', 495): ('heavy_cleave_se: Rending Pounce',
        {266, 275}),
    ('e', 496): ('heavy_cleave_s: Rending Pounce',
        {266, 275}),
    ('e', 497): ('heavy_cleave_sw: Rending Pounce',
        {266, 275}),
    ('e', 498): ('heavy_cleave_w: Rending Pounce',
        {266, 275}),
    ('e', 499): ('heavy_cleave_nw: Rending Pounce',
        {266, 275}),
    ('e', 508): ('claw_rake_n: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 509): ('claw_rake_ne: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 510): ('claw_rake_e: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 511): ('claw_rake_se: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 512): ('claw_rake_s: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 513): ('claw_rake_sw: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 514): ('claw_rake_w: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 515): ('claw_rake_nw: Feral Command, Pack Frenzy, Gorehook',
        {256}),
    ('e', 530): ('dome_blast_holy: Bell of Reckoning, Rampart Quake, Pyre of Absolution',
        {422, 431, 440}),
    ('e', 798): ('blast_lightning, sent for the energy hit 12: Phantom Needles, Forked Storm',
        {328}),
    ('e', 3036): ('mega_gravity_press, the slowed mark: Shattered Psyche and every slow',
        {265, 281, 290, 302, 308, 326, 330, 339, 353, 355, 364, 373, 380, 389, 434, 436, 443}),
    ('m', 129): ("holy_spear: Judgement, Lance of Vigil, Heretic's Brand, Dawnbreaker Shot",
        {284, 438}),
    ('m', 136): ('razor_disc: Razor Rain',
        {268}),
    ('m', 153): ('bone_spear: Bone Spear',
        {365}),
    ('m', 173): ('bolt_fire, what fire_bolt 116 and the stock fire shot leave as: 60 monster attacks, fire wands',
        {310, 319}),
    ('m', 175): ('bolt_ice, what ice_shard 118 and the stock ice shot leave as: 17 monster attacks',
        {311, 320}),
    ('m', 180): ("bolt_poison, what the poison shots leave as: Packhunter's Dart, Briar Prison",
        {304}),
    ('m', 181): ('bolt_shadow, what shadow_bolt 120 leaves as: Pack Howl, Rending Pounce, Feral Command',
        {301, 303}),
}

# the engine's own effect of a damage hit (chaos_pack29_vfx.lua elementHits and raceHits; holy keeps the stock one)
ENGINE = {828: 'blood', 801: 'fire', 800: 'ice', 797: 'energy', 811: 'earth', 796: 'death', 40: 'holy'}


# a connection without 16-bit missile ids (feature 77; src-patch 0094) gets an old one-byte missile for an id above 255
# (chaos_wide_missiles.lua FALLBACK), in HD like every old shot. Closed too: {one-byte missile: the new spells}
NARROW = {
    4: {310, 322, 323},                    # stock fire
    5: {295, 312, 322},                    # stock energy
    29: {322, 373},                        # stock ice
    31: {284, 428},                        # stock holy
    36: {256, 265, 268, 283, 290, 292, 293, 294, 296, 328, 346, 365, 382},  # stock energy ball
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
    """{(kind, id)} of one run: what the scripts send, at the cast and later"""
    out = set()
    for line in lines:
        w = line.split('\t')
        if w[0] in ('SEND', 'LATER') and len(w) == 3 and w[1] in ('e', 'm') and w[2].isdigit():
            out.add((w[1], int(w[2])))
    return out


def faults(lines):
    """why a run is no measure: a script error, no missile table, no scene in which the spell went through"""
    rows = [line.split('\t', 1) for line in lines if '\t' in line]
    out = [v for k, v in rows if k == 'ERR']
    n = {k: int(v) for k, v in rows if k in ('TABLE', 'SCENE')}
    if n.get('TABLE', 0) < 1:
        out.append("the server's missile table was not loaded")
    if n.get('SCENE', 0) < 1:
        out.append('no scene cast it')
    return out


def cast_all(spells, pair, cover=None):
    """{spell id: {(kind, id)}} over every vocation, every scene in one run; the engine's own ids; {one-byte missile: spells}; the errors.
    cover: a set that takes the file:line of every script line that ran"""
    root, exe = make_root(), lua()
    errs, engine, narrow = [], set(), {}
    env = dict(os.environ, CHAOS_PROBE_HITS='1', CHAOS_PROBE_COVER='0' if cover is None else '1')
    probe = os.path.abspath(fx.PROBE).replace(os.sep, '/')

    def run(job):
        s, voc = job
        p = subprocess.run([exe, probe, str(fx.VOC[voc]), str(s['id']), s['script'], '300', '5', '0', '', str(pair), 'plain', '1'],
                           cwd=root, capture_output=True, text=True, timeout=120, env=env)
        return s, voc, p.stdout.split('\n'), p.stderr.strip()[-300:] or (p.returncode and 'exit %d' % p.returncode)
    try:
        jobs = [(s, v) for s in spells for v in s['vocs'] if v in fx.VOC]
        out = {s['id']: set() for s in spells}
        with concurrent.futures.ThreadPoolExecutor(max(4, os.cpu_count() or 2)) as ex:
            for s, voc, lines, err in ex.map(run, jobs):
                out[s['id']] |= sent(lines)
                bad = [err] if err else faults(lines) if is_new(s['id']) else []
                errs += ['%s (%d) as %s: %s' % (s['name'], s['id'], voc, e) for e in bad]
                if is_new(s['id']):
                    engine |= {int(x[4:]) for x in lines if x.startswith('ENG\t')}
                    for x in lines:
                        if x.startswith('BYTE\t'):
                            narrow.setdefault(int(x[5:]), set()).add(s['id'])
                if cover is not None:
                    cover |= {x[4:] for x in lines if x.startswith('COV\t')}
        return out, engine, narrow, errs
    finally:
        shutil.rmtree(root, ignore_errors=True)


SENDS = re.compile(r'send(Magic|Distance)Effect|(fx|Fx|art|shoot|shot|burst|burst2|fxAt|fxOr|vfxDir|hitAll|hit|Target|TargetCombat|slow)\(')


def uncovered(cover):
    """the lines of the new spells' scripts that send something and that no scene ran"""
    out = []
    for name in sorted({c.rsplit(':', 1)[0] for c in cover}):
        path = os.path.join(ROOT, 'server/data', name.replace('spells/scripts/chaos', 'spells/chaos'))
        with open(path, encoding='utf-8') as f:
            for n, line in enumerate(f, 1):
                code = line.split('--')[0].strip()
                if SENDS.search(code) and 'function' not in code and '%s:%d' % (name, n) not in cover:
                    out.append('%s:%d  %s' % (os.path.basename(name), n, code[:120]))
    return out


# ------------------------------------------------------------------------------------------------ the rules

def label(key):
    return '%s %d' % ('missile' if key[0] == 'm' else 'effect', key[1])


def ranges(ids):
    """"1 3-5" of 1, 3, 4, 5"""
    out = []
    for i in sorted(ids):
        if out and out[-1][1] == i - 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return ' '.join('%d' % a if a == b else '%d-%d' % (a, b) for a, b in out)


def unranges(text):
    out = set()
    for part in text.split():
        a, _, b = part.partition('-')
        out |= set(range(int(a), int(b or a) + 1))
    return out


def is_new(sid):
    return FIRST <= sid <= LAST


# what the old spells send in HD (--measure prints it): each keeps its sheet
OLD_HD = {('e', i) for i in unranges(
    '1 3-5 10 12-18 21 35 39-40 44 372 379 383-384 388-393 397 401-403 405-406 412-415 433 448 452-453 456 460-461 464 '
    '467-468 470 479-480 482 484-515 524 528 530-531 534-535 546 552 556-557 584-586 588-589 591-592 599 602 604-605 608 '
    '610-620 622-627 633 638-639 641-647 649 653-656 673-686 700 708-709 711-712 714-716 718-729 731-742 748-751 754 756-759 '
    '761-774 776-778 798-799 803 809 811 2314-2321 2867 2888 2906 3036 3340-3347 3508 3510 3512 3514 3596 3599 3793-3794 3822 '
    '3864 3887 3896-3897 3953 3965 4061-4062 4076 4128 4144 4147 4190 4235 4260 4293 4328 4400 4416-4417 4426 4467 4495 4505 '
    '4537 4551 4573-4575 4579 4584 4616 4702-4704 4707 4714-4715 4730 4736-4737 4743-4744 5300-5323 ')} | {('m', i) for i in unranges(
    '19 46 122 128-129 132-133 136 139 141 144 146 153 155-157 159-164 166-170 174 180-182 221-222 253 ')}


def figure_errors(figures, hd):
    """rule 1"""
    return ['%s (%s) is a figure of a new spell and is drawn in HD: a keep row in hd_fx_map.csv, then gen_hd_fx.py map' % (label(k), figures[k])
            for k in sorted(figures) if k in hd]


def cast_errors(casts, hd, names, shared):
    """rules 2 and 3"""
    errs = []
    users = {}
    for sid in sorted(casts):
        if not is_new(sid):
            continue
        if not casts[sid]:                 # never a pass for want of a measure
            errs.append('%s (%d) sends nothing in the probe: it is not checked' % (names[sid], sid))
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


def engine_errors(engine, hd, known):
    """rule 4"""
    return ['the engine draws effect %d on a hit of a new spell, in HD and not in ENGINE' % i for i in sorted(engine) if ('e', i) in hd and i not in known]


def narrow_errors(narrow, hd, known):
    """rule 6"""
    errs = []
    for i in sorted(set(narrow) | set(known)):
        sends, rows = narrow.get(i, set()) if ('m', i) in hd else set(), known.get(i, set())
        if sends - rows:
            errs.append('without 16-bit missile ids %s send missile %d, drawn in HD and not in NARROW' % (sorted(sends - rows), i))
        if rows - sends:
            errs.append('NARROW: missile %d is no longer drawn in HD for %s: take them off its row' % (i, sorted(rows - sends)))
    return errs


def old_errors(casts, hd, table, figures, map_min, old_hd):
    """rule 5"""
    errs = []
    old = set().union(*(ids for sid, ids in casts.items() if not is_new(sid)))
    new = set().union(*(ids for sid, ids in casts.items() if is_new(sid)))
    for k, (key, reason) in sorted(table.items()):
        if reason != REASON:
            continue
        if k in old:
            errs.append('%s is kept for the new spells but an old spell sends it: it must stay HD' % label(k))
        elif k not in new and k not in figures:
            errs.append('%s is kept for the new spells but none sends it: give it its HD row back' % label(k))
    if len(hd) < map_min:
        errs.append('the HD map has %d rows, under %d: old effects lost their HD sheet' % (len(hd), map_min))
    errs += ['%s of the old spells lost its HD sheet' % label(k) for k in sorted(old_hd - hd)]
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
    if '--cover' in argv:
        cover = set()
        cast_all([s for s in spells if is_new(s['id'])], fx.live_pair(), cover)
        print('\n'.join(uncovered(cover)))
        return 0
    casts, engine, narrow, errs = cast_all(spells, fx.live_pair())
    if '--measure' in argv:
        users = {}
        for sid in new:
            for k in casts[sid] & hd:
                users.setdefault(k, []).append(sid)
        for k in sorted(users):
            print(k, 'figure' if k in figures else 'support', sorted(users[k]),
                  'old: %s' % ', '.join(names[i] for i in sorted(casts) if not is_new(i) and k in casts[i]))
        old = set().union(*(casts[i] for i in casts if not is_new(i)))
        print('map rows', len(hd), 'shared', len(users), 'in', len(set().union(*users.values())), 'spells, engine', sorted(engine))
        print('NARROW', {i: sorted(narrow[i]) for i in sorted(narrow) if ('m', i) in hd})
        for kind in 'em':
            print('OLD_HD', kind, ranges(i for k, i in old & hd if k == kind))
        return 0
    if sorted(new) != list(range(FIRST, LAST + 1)):
        errs.append('%d new spells found in spells_chaos.xml, not every id of %d-%d' % (len(new), FIRST, LAST))
    errs += table_errors(table, hd) + figure_errors(figures, hd)
    errs += cast_errors(casts, hd, names, SHARED) + old_errors(casts, hd, table, figures, MAP_MIN, OLD_HD) + engine_errors(engine, hd, ENGINE)
    errs += narrow_errors(narrow, hd, NARROW)
    for e in errs:
        print('check_new_spell_hd:', e)
    if errs:
        hit = {i for i in new if any(k in hd and i not in SHARED.get(k, ('', ()))[1] for k in casts[i])}
        print('check_new_spell_hd: %d errors; %d figure ids in the HD map, %d of %d new spells send an id that must not be HD'
              % (len(errs), len(set(figures) & hd), len(hit), len(new)))
        return 1
    print('check_new_spell_hd: ok (%d new spells, %d figure ids, %d shared ids in %d spells, %d HD rows)'
          % (len(new), len(figures), len(SHARED), len(set().union(*(s for _, s in SHARED.values()))), len(hd)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
