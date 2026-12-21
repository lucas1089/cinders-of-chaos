#!/usr/bin/env python3
"""Tester bots ride mounts and wear cosmetics (O812, server/README.md "Bots ride mounts and wear cosmetics (O812)"; tests: tester_style_test.py).

The owner (2026-11-30): "Faça os bots usarem montarias e cosméticos." Before this only the check runs touched a mount (mount_ride, O657: a TEST ONLY
mount of the helper, on and off once) and no bot ever opened the wardrobe or the Cosmetics window. This file holds the pure parts testers.py uses
for that in the walking run (O803); the packets, the windows and the walks stay in testers.py.

  * taste(index, persona): a seeded taste per bot: how much it cares for its look (vanity), its colours, whether it rides, the kinds of cosmetics
    it reaches for first and the store categories it would spend test coins on
  * pick_outfit(), pick_mount(), pick_cosmetics(): a look, a mount and cosmetics of what the bot owns (the wardrobe's and the Cosmetics window's
    owned flags), never a look the live client pair does not draw (pair_of_look, the pair gates of cosmetics_config.lua)
  * ride_rule(): ride or walk: a long walk in town or between hunts is ridden, a protection zone, a dungeon, the arena, a raid or a fight is not
  * mount_findings(), step_ms(), pace_samples(), speed_proof(): what the mount toggle and the walks show (refused where allowed, kept where not
    allowed, the speed of the mount not applied), the walk time per tile on foot and mounted against the engine's step formula
  * change_due(), needs(): when a bot changes its look (after a level up, before a party, in town, now and then by its taste)
  * parse_outfit_window(), parse_outfit_change(), wardrobe_problems(), rows_problems(), looks_problems(), lost_after_relog(): the base outfit
    window (0xC8) and the outfit of a creature (0x8E) as the plain 10.98 wire carries them (the bots log in without the OTCv8 markers), and the
    finding rules of the windows
  * pick_store(): an offer of the Chaos store the bot may buy with the beta's test coins (beta_config.lua starterCoins: the coins and every
    purchase are wiped with the tester accounts by `testers.py cleanup`), never more than BUY_MAX a run and never more than BUY_SHARE of them
  * LINES: what a bot says when it shows its new look ("olha minha asa nova"); added to tester_social.LINES
  * report_lines(): the section "Mounts and cosmetics (O812)"

Standard library only.
"""
import math
import os
import random
import re
import struct

import tester_social as SOC

# ------------------------------------------------------------------------------------------------ numbers
RIDE_MIN = 12            # tiles: a walk at least this long is ridden (a few steps are walked)
STYLE_GAP = (240.0, 1200.0)   # seconds between two look changes of a bot by its taste alone (vain bots change sooner)
FIRST_AFTER = 20.0       # seconds after a login before the first look at the wardrobe (the relog check)
EVENT_KEEP = 600.0       # seconds a reason to change (a level up, a party, the town) stays a reason
MOUNT_WAIT = 2.0         # seconds from the mount toggle (0xD4) to the look at the mount (`!tester mount state`)
TOGGLE_GAP = 3.5         # seconds between two toggles (the engine refuses a toggle within 3 s: "You are exhausted.")
OUTFIT_WAIT = 3.0        # seconds an outfit change (0xD3) may take to come back as the bot's own creature outfit (0x8E)
WINDOW_WAIT = 4.0        # seconds the outfit window (0xC8) may take after its request (0xD2)
LEVEL_WINGS_WAIT = 3.0   # seconds after the bot's own level up in which the level-up wings (opcode levelWings, `play`) must come
BUY_MAX = 2              # store purchases of one bot in a run at most
BUY_SHARE = 0.5          # share of the bot's coins one purchase may take at most
PACE_MIN_TILES = 30      # tiles of walk samples on foot and mounted before the walk pace is judged
PACE_SLACK = 0.5         # the mounted walk must save at least this share of the gain the step formula expects (else a lead)
COLOURS = 133            # the outfit colour palette of the 10.98 client: 7 rows of 19
SPEED_A, SPEED_B, SPEED_C = 857.36, 261.29, -4795.01   # the engine's step formula (Creature::getStepDuration)
GROUND_SPEED = 150       # the ground speed of a plain floor

# the kinds of the Cosmetics window (cosmetics_config.lua `kinds`) a bot wears; spell skins only for its own class line
COSMETIC_KINDS = ('footprint', 'killfx', 'outline', 'chatcolor', 'head', 'cape', 'levelfx', 'rarefx', 'lootbeam', 'spellskin')
KIND_PAIR = {'head': 83, 'cape': 83}   # cosmetics_config.lua `kinds` with `pair`: the whole kind needs that client pair (O747)
DISSOLVE_PAIR = {'melt': 73, 'sink': 73, 'bones': 73, 'vapour': 73, 'stone': 73}   # the dissolve modes of pair 73 (O597)
# creature looks a player can wear that only a newer client pair draws (client/tools/client_pair.py): (first, last, pair, what)
LOOK_PAIRS = ((3511, 3524, 72, 'the fun costumes, the Dusk Moth, the Rune Seal (PAIR_FUN)'),
              (3555, 3560, 78, 'the code-drawn wings (PAIR_DRAWN_WINGS)'),
              (3589, 3733, 83, 'the purchased wings, heads and capes (PAIR_WST_WEAR)'))
# store categories of what a bot can wear without the OTCv8 markers (wings, auras and shaders ride on the extended outfit packet)
STORE_WANTS = ('Mounts', 'Footprints', 'Kill Effects', 'Outfits', 'Outfit Addons', 'Head Pieces', 'Cloaks and Capes', 'Outlines',
               'Chat Colours', 'Pets')
# palette families of the outfit colours: index = row x 19 + column; column 0 is grey, the hue goes round the columns
PALETTES = ('dark', 'bright', 'warm', 'cool', 'grey', 'mixed')
PERSONA_VANITY = {'social': 0.35, 'trader': 0.2, 'explorer': 0.1, 'hunter': 0.0}

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'cosmetics_config.lua')

# what a bot says when it shows its look ({what}: the piece). No names of other games or servers
LINES = {
    'show_look': {'pt': ['olha meu visual novo', 'troquei o visual', 'roupa nova kkk', 'gostei desse visual'],
                  'en': ['new look', 'changed my outfit', 'check my new look']},
    'show_piece': {'pt': ['olha minha {what} nova', 'peguei {what}', 'to de {what} agora'],
                   'en': ['check my new {what}', 'got {what}', 'wearing {what} now']},
    'show_mount': {'pt': ['montaria nova!', 'olha minha montaria', 'bora de montaria'], 'en': ['new mount!', 'check my mount', 'mounted up']},
    'show_buy': {'pt': ['comprei {what} na loja', 'gastei uns coins em {what}'], 'en': ['bought {what} in the store', 'spent coins on {what}']},
}
for _k, _v in LINES.items():   # the talk of O804 says them (its pace, the run's cap, no repeat)
    SOC.LINES.setdefault(_k, _v)


# ------------------------------------------------------------------------------------------------ taste
def taste(index, persona=None):
    """a seeded taste: vanity 0..1 (how often it looks at its look), palette, rider (rides when it owns a mount), addons (wears every addon it
    owns), kinds (the cosmetic kinds in the order it reaches for them), store (the store categories it would spend test coins on), buyer"""
    rng = random.Random(104729 * (int(index) + 1))
    mix = (persona or {}).get('mix') or {}
    main = (persona or {}).get('main')
    vanity = 0.15 + 0.55 * rng.random() + PERSONA_VANITY.get(main, 0.0) + 0.2 * float(mix.get('social', 0.0))
    kinds = list(COSMETIC_KINDS)
    rng.shuffle(kinds)
    store = list(STORE_WANTS)
    rng.shuffle(store)
    return {'vanity': round(min(1.0, vanity), 3), 'palette': rng.choice(PALETTES), 'rider': rng.random() < 0.85,
            'addons': rng.random() < 0.8, 'kinds': kinds, 'store': store, 'buyer': rng.random() < 0.6 + 0.3 * min(1.0, vanity)}


def palette_colours(name):
    """the colour indexes of a palette family"""
    out = []
    for i in range(COLOURS):
        row, col = divmod(i, 19)
        if name == 'dark':
            ok = row >= 4
        elif name == 'bright':
            ok = row <= 2 and col != 0
        elif name == 'warm':
            ok = col in (1, 2, 3, 4, 5, 17, 18)
        elif name == 'cool':
            ok = 8 <= col <= 14
        elif name == 'grey':
            ok = col == 0 or row >= 5
        else:
            ok = True
        if ok:
            out.append(i)
    return out or list(range(COLOURS))


def colours(t, rng):
    """head, body, legs, feet by the taste: mostly of its palette, now and then one of any"""
    pool = palette_colours((t or {}).get('palette', 'mixed'))
    return [rng.choice(pool) if rng.random() < 0.85 else rng.randrange(COLOURS) for _ in range(4)]


# ------------------------------------------------------------------------------------------------ the client pair
def live_pair(config_text):
    """config.lua chaosClientPair (the pair the shipped client is on), None when missing"""
    text = re.sub(r'--[^\n]*', '', config_text or '')
    m = re.search(r'^\s*chaosClientPair\s*=\s*(\d+)', text, re.M)
    return int(m.group(1)) if m else None


def pair_gates(text=None, path=CONFIG_FILE):
    """{cosmetic id: client pair} of the cosmetics_config.lua entries with `pair = N` (the server leaves them out below that pair)"""
    if text is None:
        try:
            with open(path, encoding='utf-8') as f:
                text = f.read()
        except OSError:
            return {}
    out = {}
    for m in re.finditer(r'\{\s*id\s*=\s*(\d+)\s*,\s*key\s*=\s*"[^"]*"[^\n{}]*?\bpair\s*=\s*(\d+)', text):
        out[int(m.group(1))] = int(m.group(2))
    return out


def pair_of_look(look):
    """(pair, what) a creature look needs, or (None, None) for a look every pair since 54 draws"""
    try:
        look = int(look)
    except (TypeError, ValueError):
        return None, None
    for first, last, pair, what in LOOK_PAIRS:
        if first <= look <= last:
            return pair, what
    return None, None


def look_drawn(look, pair):
    """True when the live pair draws the look (an unknown live pair: only the plain looks count as drawn)"""
    need, _ = pair_of_look(look)
    return need is None or (pair is not None and pair >= need)


def row_pair(row, gates=None):
    """the client pair a Cosmetics window row needs: its entry's `pair`, its kind's, a head or cape look; None for none"""
    need = []
    if isinstance(row, dict):
        try:
            need.append((gates or {}).get(int(row.get('id'))))
        except (TypeError, ValueError):
            pass
        need.append(KIND_PAIR.get(row.get('kind')))
        if row.get('look') is not None:
            need.append(pair_of_look(row.get('look'))[0])
    need = [n for n in need if n]
    return max(need) if need else None


# ------------------------------------------------------------------------------------------------ picks
def owned_outfits(wardrobe, pair=None):
    """[(look, name, addons)] of the outfits the wardrobe marks owned and the live pair draws"""
    out = []
    for r in (wardrobe or {}).get('outfit') or []:
        if isinstance(r, dict) and r.get('o') and isinstance(r.get('l'), int) and look_drawn(r['l'], pair):
            out.append((r['l'], str(r.get('n') or r['l']), int(r.get('a') or 0) & 3))
    return out


def owned_mounts(wardrobe, pair=None):
    """[(client look, name)] of the mounts the wardrobe marks owned and the live pair draws"""
    return [(r['l'], str(r.get('n') or r['l'])) for r in (wardrobe or {}).get('mount') or []
            if isinstance(r, dict) and r.get('o') and isinstance(r.get('l'), int) and r['l'] > 0 and look_drawn(r['l'], pair)]


def pick_mount(wardrobe, t, rng, current=None, pair=None):
    """(look, name) of an owned mount, another than `current` when it owns two; None when it owns none"""
    rows = owned_mounts(wardrobe, pair)
    if not rows:
        return None
    other = [r for r in rows if r[0] != current]
    return rng.choice(other or rows)


def pick_outfit(wardrobe, t, rng, current=None, pair=None, mount=None):
    """the look the bot puts on: {type, name, head, body, legs, feet, addons, mount}: an owned outfit (another than `current` when it has more),
    the addons it owns (all of them by its taste, else some), its colours; mount = the mount look it keeps (0: none). None when it owns none"""
    rows = owned_outfits(wardrobe, pair)
    if not rows:
        return None
    other = [r for r in rows if r[0] != current]
    look, name, owned = rng.choice(other or rows)
    addons = owned if (t or {}).get('addons', True) else owned & rng.choice((0, 1, 2, 3))
    h, b, l, f = colours(t, rng)
    return {'type': look, 'name': name, 'head': h, 'body': b, 'legs': l, 'feet': f, 'addons': addons, 'mount': int(mount or 0)}


def pick_cosmetics(rows, t, rng, pair=None, gates=None, at_most=2):
    """[(kind, id, name, line)] of the Cosmetics window rows the bot puts on now: owned, not in use, drawn by the live pair, in the order of its
    taste's kinds; a spell skin only of its own line (`mine`); now and then back to the default (id 0) of a kind it wears"""
    by_kind = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get('kind') in COSMETIC_KINDS:
            by_kind.setdefault(r['kind'], []).append(r)
    out = []
    for kind in (t or {}).get('kinds') or COSMETIC_KINDS:
        cand = [r for r in by_kind.get(kind, []) if r.get('owned') and not r.get('selected') and isinstance(r.get('id'), int)
                and (kind != 'spellskin' or r.get('mine')) and (row_pair(r, gates) is None or (pair is not None and pair >= row_pair(r, gates)))]
        worn = [r for r in by_kind.get(kind, []) if r.get('selected')]
        if cand:
            r = rng.choice(cand)
            out.append((kind, r['id'], str(r.get('name') or kind), r.get('line') if kind == 'spellskin' else None))
        elif worn and rng.random() < 0.08:
            r = worn[0]
            out.append((kind, 0, 'the default', r.get('line') if kind == 'spellskin' else None))
        if len(out) >= at_most:
            break
    return out


def worn(rows):
    """{kind: (id, name, art, look)} of the rows in use"""
    out = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get('selected') and r.get('kind'):
            key = r['kind'] if r['kind'] != 'spellskin' else 'spellskin:%s' % r.get('line')
            out[key] = (r.get('id'), r.get('name'), r.get('art'), r.get('look'))
    return out


# ------------------------------------------------------------------------------------------------ riding
def ride_rule(s):
    """('on' | 'off' | 'keep', why) for the bot's place and walk. s: owns (a mount), rider (its taste), mounted, pz (a protection zone),
    kind ('dungeon', 'arena', 'raid' or None), fight (in a fight now), tiles (the walk ahead), place ('town', 'route', 'hunt')"""
    s = dict(s or {})
    if not s.get('owns'):
        return 'keep', 'owns no mount: walks'
    if s.get('kind') in ('dungeon', 'arena', 'raid'):
        return ('off' if s.get('mounted') else 'keep'), 'no mount in a %s' % s['kind']
    if s.get('fight'):
        return ('off' if s.get('mounted') else 'keep'), 'gets off before a fight'
    if s.get('pz'):
        return 'keep', 'a protection zone: the engine refuses a mount there (and takes it off at the edge)'
    if s.get('place') == 'hunt':
        return ('off' if s.get('mounted') else 'keep'), 'at the hunt: fights on foot'
    if not s.get('rider'):
        return 'keep', 'its taste: walks'
    if int(s.get('tiles') or 0) >= RIDE_MIN and not s.get('mounted'):
        return 'on', 'a walk of %d tiles %s: rides' % (int(s['tiles']), 'in town' if s.get('place') == 'town' else 'between hunts')
    return 'keep', 'a short walk' if not s.get('mounted') else 'rides on'


def mount_findings(before, after, toggled, texts=(), expect_pz_off=False):
    """[(kind, detail)] of one toggle. before / after: `!tester mount state` answers ({mounted, pz, speed, current}); toggled: 'on' or 'off';
    texts: the server's lines after the toggle; expect_pz_off: the bot walked into a protection zone mounted (the engine must take it off)"""
    out = []
    if not isinstance(after, dict) or after.get('err'):
        return out
    said = ' '.join(str(x) for x in texts or [])
    b = before if isinstance(before, dict) else {}
    if after.get('pz') and after.get('mounted'):
        out.append(('mount kept where it is not allowed', 'mounted on a protection zone tile (look mount %s)' % after.get('lookMount')))
        return out
    # O832: the speed tells the mount's part only when nothing else moved it between the two reads: the same fight state (the charms'
    # out-of-combat speed goes at the first hit and comes back after it) and the same base speed (a level up)
    speed_same = bool(b.get('inFight')) == bool(after.get('inFight')) and not after.get('inFight') \
        and (b.get('baseSpeed') is None or after.get('baseSpeed') is None or int(b['baseSpeed']) == int(after['baseSpeed']))
    if toggled == 'on':
        if not after.get('mounted'):
            if re.search(r'exhausted|protection zone|transformed|cannot|not possible', said, re.I) or after.get('pz') or b.get('pz'):
                return out   # the engine's own refusals: a toggle within 3 s, a protection zone, a transformed look
            if not b.get('current'):
                return out   # no current mount: the engine opens the outfit window instead (the bot sets one first)
            out.append(('mount refused where it is allowed', 'toggled on outside a protection zone with mount %s set, not mounted%s' % (
                b.get('current'), (': ' + said[:60]) if said else ', and no word came')))
        elif speed_same and int(after.get('speed') or 0) <= int(b.get('speed') or 0) and b.get('speed') is not None and not b.get('mounted'):
            out.append(('mount speed not applied', 'speed %s on foot, %s mounted' % (b.get('speed'), after.get('speed'))))
    elif toggled == 'off':
        if after.get('mounted') and not re.search(r'exhausted', said, re.I):
            out.append(('dismount refused', 'toggled off and still mounted (look mount %s)%s' % (after.get('lookMount'), (': ' + said[:60]) if said else '')))
        elif speed_same and b.get('mounted') and b.get('speed') is not None and int(after.get('speed') or 0) >= int(b.get('speed') or 0) \
                and after.get('baseSpeed') is not None and int(after.get('speed') or 0) > int(after.get('baseSpeed') or 0) + 2:
            out.append(('dismount left the mount speed', 'speed %s mounted, %s after the dismount (base %s)' % (
                b.get('speed'), after.get('speed'), after.get('baseSpeed'))))
    return out


def step_ms(speed, ground=GROUND_SPEED):
    """the engine's step time of a straight step in ms at `speed` (Creature::getStepDuration, rounded up to 50 ms)"""
    speed = int(speed or 0)
    if speed / 2.0 + SPEED_B <= 0:
        return None
    calc = math.floor(SPEED_A * math.log(speed / 2.0 + SPEED_B) + SPEED_C + 0.5)
    calc = max(1, calc)
    return int(math.ceil(math.floor(1000.0 * ground / calc) / 50.0) * 50)


def pace_samples(track, max_tiles=20, max_gap=30.0):
    """[(mounted, tiles, seconds)] of a position track [(time, (x, y, z), mounted)]: pairs in a row on one floor, 1 to max_tiles tiles apart,
    with the same mount state at both ends"""
    out = []
    for (t0, p0, m0), (t1, p1, m1) in zip(track, track[1:]):
        if not p0 or not p1 or p0[2] != p1[2] or m0 != m1:
            continue
        d = max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))
        dt = t1 - t0
        if 1 <= d <= max_tiles and 0.2 <= dt <= max_gap:
            out.append((bool(m0), d, round(dt, 3)))
    return out


def speed_proof(st):
    """the speed check of the run from st = {'pairs': [[foot, mounted]], 'pace': {'foot': [tiles, seconds], 'mounted': [...]}}:
    {foot_speed, mount_speed, gain, rides, foot_ms, mount_ms (expected by the step formula), walk_foot_ms, walk_mount_ms (measured per tile),
    verdict ('applied', 'not applied', 'unknown'), lead (the walk is not faster mounted, a lead: the bot's own pace may hide it)}.
    O822: the verdict comes from the pairs only (the speed of ONE bot just before and just after its own toggle). The report of 2026-11-30
    compared the median of every foot speed of the run (150 bots, high levels) with the median of the three rides (other bots, lower
    levels): 2536 against 2056 read as "not applied" although each ride gained the mount's speed"""
    st = st or {}

    def med(v):
        v = sorted(int(x) for x in v or [] if x is not None)
        return v[len(v) // 2] if v else None
    pairs = [(int(f), int(m)) for f, m in st.get('pairs') or [] if f and m]
    fs, ms = med([f for f, _ in pairs]), med([m for _, m in pairs])
    gain = med([m - f for f, m in pairs])
    out = {'foot_speed': fs, 'mount_speed': ms, 'gain': gain, 'rides': len(pairs), 'foot_ms': step_ms(fs) if fs else None,
           'mount_ms': step_ms(ms) if ms else None, 'walk_foot_ms': None, 'walk_mount_ms': None, 'verdict': 'unknown', 'lead': False}
    if pairs:
        out['verdict'] = 'applied' if gain > 0 else 'not applied'
    pace = st.get('pace') or {}
    f, m = pace.get('foot') or [0, 0.0], pace.get('mounted') or [0, 0.0]
    if f[0] >= PACE_MIN_TILES:
        out['walk_foot_ms'] = int(round(1000.0 * f[1] / f[0]))
    if m[0] >= PACE_MIN_TILES:
        out['walk_mount_ms'] = int(round(1000.0 * m[1] / m[0]))
    if out['walk_foot_ms'] and out['walk_mount_ms'] and out['foot_ms'] and out['mount_ms'] and out['foot_ms'] > out['mount_ms']:
        gain_ms = out['foot_ms'] - out['mount_ms']
        out['lead'] = out['walk_foot_ms'] - out['walk_mount_ms'] < PACE_SLACK * gain_ms
    return out


# ------------------------------------------------------------------------------------------------ when to change
def change_due(now, last_change, t, events=None, in_town=False):
    """(due, why): a look change after a level up, before a party, in town (vain bots), or after the taste's gap (STYLE_GAP, sooner for vain
    bots); never twice within a minute. events: {name: when} of the reasons (EVENT_KEEP)"""
    vanity = float((t or {}).get('vanity', 0.3))
    if last_change is not None and now - last_change < 60.0:
        return False, 'changed its look %d s ago' % (now - last_change)
    ev = {k: v for k, v in (events or {}).items() if v is not None and now - v <= EVENT_KEEP and (last_change is None or v > last_change)}
    for name, why in (('level', 'a level up: a new look'), ('party', 'a party: dresses up for it'), ('war', 'a war: its colours')):
        if name in ev:
            return True, why
    if in_town and vanity >= 0.5 and (last_change is None or now - last_change > 300.0):
        return True, 'in town: a look in the mirror'
    gap = STYLE_GAP[1] - (STYLE_GAP[1] - STYLE_GAP[0]) * vanity
    if last_change is None or now - last_change >= gap:
        return True, 'now and then by its taste (every %d min)' % round(gap / 60.0)
    return False, 'its look is %d min old' % ((now - last_change) / 60.0)


def needs(state, persona=None, t=None):
    """{'style': (score, why)} added to tester_explore.needs. state: since_login (seconds), checked (the relog check is done), last_change,
    events, in_town, resting, fight, free (no check or party check holds the bot), now"""
    s = dict(state or {})
    if not s.get('free', True) or s.get('fight'):
        return {}
    t = t or {}
    vanity = float(t.get('vanity', 0.3))
    now = float(s.get('now') or 0.0)
    if not s.get('checked') and float(s.get('since_login') or 0.0) >= FIRST_AFTER:
        return {'style': (round(48.0 + 20.0 * vanity, 2), 'in game again: a look at its wardrobe and its cosmetics (still on after the login?)')}
    due, why = change_due(now, s.get('last_change'), t, s.get('events'), s.get('in_town'))
    if not due:
        return {'style': (round(1.0 + 3.0 * vanity, 2), why)}
    ev = s.get('events') or {}
    base = 55.0 if any(k in ev for k in ('level', 'party', 'war')) else 8.0 + 22.0 * vanity
    if s.get('resting'):
        base += 10.0   # a rest in the temple is when a person fiddles with its look
    return {'style': (round(base, 2), why)}


# ------------------------------------------------------------------------------------------------ the wire (plain 10.98, no OTCv8 markers)
_NAME = re.compile(r'^[\x20-\x7e\xa0-\xff]{1,48}$')


def _str(buf, i):
    if i + 2 > len(buf):
        raise ValueError('short')
    n = struct.unpack_from('<H', buf, i)[0]
    if n > 64 or i + 2 + n > len(buf):
        raise ValueError('long')
    s = buf[i + 2:i + 2 + n].decode('latin-1')
    if not _NAME.match(s):
        raise ValueError('name')
    return s, i + 2 + n


def _outfit(buf, i, extras=False):
    look = struct.unpack_from('<H', buf, i)[0]
    i += 2
    if look:
        head, body, legs, feet, addons = struct.unpack_from('<5B', buf, i)
        i += 5
        o = {'type': look, 'head': head, 'body': body, 'legs': legs, 'feet': feet, 'addons': addons}
    else:
        o = {'type': 0, 'item': struct.unpack_from('<H', buf, i)[0]}
        i += 2
    o['mount'] = struct.unpack_from('<H', buf, i)[0]
    i += 2
    if extras:   # F2: a login with our client's markers (loadtest.game_markers): u16 wings, u16 aura, string shader follow
        o['wings'], o['aura'] = struct.unpack_from('<HH', buf, i)
        size = struct.unpack_from('<H', buf, i + 4)[0]
        if i + 6 + size > len(buf):
            raise ValueError('shader')
        i += 6 + size
    return o, i


def parse_outfit_window(plain):
    """the base outfit window (0xC8) of a decrypted message: {'current': outfit, 'outfits': [(look, name, addons)], 'mounts': [(look, name)]}
    or None. Every 0xC8 byte is tried; a parse counts only when the counts, the names and the colours read sensibly"""
    at = 0
    while True:
        i = plain.find(b'\xc8', at)
        if i < 0:
            return None
        at = i + 1
        for extras in (False, True):
            got = _outfit_window(plain, i, extras)
            if got:
                return got


def _outfit_window(plain, i, extras):
    """the outfit window at the 0xC8 byte `i`, or None when it does not read sensibly (`extras`: the current look carries wings, aura and
    shader, the lists of wings, auras and shaders after the mounts are not read)"""
    try:
        cur, j = _outfit(plain, i + 1, extras)
        if cur['type'] and max(cur['head'], cur['body'], cur['legs'], cur['feet']) >= COLOURS or cur['type'] and cur['addons'] > 3:
            return None
        n = plain[j]
        j += 1
        if not 1 <= n <= 200:
            return None
        outfits = []
        for _ in range(n):
            look = struct.unpack_from('<H', plain, j)[0]
            name, j = _str(plain, j + 2)
            addons = plain[j]
            j += 1
            if not look or addons > 3:
                raise ValueError('outfit')
            outfits.append((look, name, addons))
        m = plain[j]
        j += 1
        mounts = []
        for _ in range(m):
            look = struct.unpack_from('<H', plain, j)[0]
            name, j = _str(plain, j + 2)
            mounts.append((look, name))
        return {'current': cur, 'outfits': outfits, 'mounts': mounts}
    except (ValueError, IndexError, struct.error):
        return None


def parse_outfit_change(plain, cid):
    """the outfit of creature `cid` in a 0x8E message (u32 creature id, the outfit), the newest of the message; None when none"""
    if not cid:
        return None
    key = b'\x8e' + struct.pack('<I', cid)
    out, at = None, 0
    while True:
        i = plain.find(key, at)
        if i < 0:
            return out
        at = i + 1
        try:
            o, _ = _outfit(plain, i + 5)
        except (IndexError, struct.error):
            continue
        if o['type'] and (max(o['head'], o['body'], o['legs'], o['feet']) >= COLOURS or o['addons'] > 3):
            continue
        out = o


def pkt_set_outfit(o):
    """0xD3 of the plain wire: u16 look, u8 head body legs feet addons, u16 mount (a mount id 0 while mounted is a dismount)"""
    return b'\xd3' + struct.pack('<H5BH', int(o['type']), int(o['head']), int(o['body']), int(o['legs']), int(o['feet']),
                                 int(o['addons']) & 3, int(o.get('mount') or 0))


PKT_OUTFIT_WINDOW = b'\xd2'


def pkt_mount(on):
    return b'\xd4' + (b'\x01' if on else b'\x00')


def same_look(want, got):
    """the outfit the server shows is the one the bot asked for (look, colours, addons)"""
    if not want or not got:
        return False
    return all(int(want.get(k) or 0) == int(got.get(k) or 0) for k in ('type', 'head', 'body', 'legs', 'feet', 'addons'))


# ------------------------------------------------------------------------------------------------ finding rules of the windows
def _bad_text(v):
    return isinstance(v, str) and (v.strip().lower() in ('nil', 'null', 'none') or re.search(r'table: 0x|%[sd]\b|\{name\}', v) is not None)


def wardrobe_problems(data, pair=None):
    """[(kind, detail)] of a `wardrobe` answer: not a table, a list missing, a row with no look or a name that is a Lua value, a look the live
    pair does not draw"""
    if not isinstance(data, dict):
        return [('the wardrobe answered nothing usable', 'data is %s' % type(data).__name__)]
    out = []
    for kind in ('outfit', 'mount', 'wings', 'aura', 'shader'):
        v = data.get(kind)
        if v is None or v == {}:
            v = []
        if not isinstance(v, list):
            out.append(('the wardrobe answered nothing usable', '%s is %s' % (kind, type(v).__name__)))
            continue
        for r in v:
            if not isinstance(r, dict):
                out.append(('the wardrobe answered nothing usable', 'a %s row is %s' % (kind, type(r).__name__)))
                break
            if kind != 'shader' and not isinstance(r.get('l'), int):
                out.append(('a wardrobe row with a nil look', '%s %s' % (kind, str(r.get('n'))[:40])))
            if _bad_text(r.get('n')) or r.get('n') in (None, ''):
                out.append(('a wardrobe row with a nil name', '%s look %s: %r' % (kind, r.get('l'), r.get('n'))))
            if kind != 'shader' and isinstance(r.get('l'), int) and not look_drawn(r['l'], pair):
                need, what = pair_of_look(r['l'])
                out.append(('a look the client pair does not draw', '%s %s (look %d) needs pair %d, %s; the live pair is %s' % (
                    kind, r.get('n'), r['l'], need, what, pair)))
    return out


def rows_problems(rows, pair=None, gates=None):
    """[(kind, detail)] of the Cosmetics window rows: nil names or kinds, a row the live pair does not draw (the server leaves those out)"""
    if not isinstance(rows, list):
        return [('the Cosmetics window answered nothing usable', 'rows is %s' % type(rows).__name__)]
    out = []
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get('id'), int):
            out.append(('the Cosmetics window answered nothing usable', 'a row: %s' % str(r)[:60]))
            continue
        if r.get('name') in (None, '') or _bad_text(r.get('name')) or _bad_text(r.get('how')):
            out.append(('a Cosmetics row with a nil text', 'id %s kind %s: %r / %r' % (r['id'], r.get('kind'), r.get('name'), r.get('how'))))
        need = row_pair(r, gates)
        if need is not None and (pair is None or pair < need):
            out.append(('a look the client pair does not draw', 'cosmetic %s (%s, id %d) needs pair %d; the live pair is %s' % (
                r.get('name'), r.get('kind'), r['id'], need, pair)))
    return out


def looks_problems(entry, rows):
    """[(kind, detail)] of the bot's own entry in a `looks` broadcast ({f print art, o glow art, h head look, c cape look} or false) against
    its Cosmetics rows: a piece shown that the bot did not unlock, or that is not the one it wears"""
    if not isinstance(entry, dict) or not isinstance(rows, list):
        return []
    out = []
    for key, kind, field in (('f', 'footprint', 'art'), ('o', 'outline', 'art'), ('h', 'head', 'look'), ('c', 'cape', 'look')):
        v = entry.get(key)
        if v in (None, False, '', 0):
            continue
        mine = [r for r in rows if isinstance(r, dict) and r.get('kind') == kind and r.get(field) == v]
        if not mine:
            continue   # a piece the window does not list (an effect footprint's name, a row of another pair): not judged
        if not any(r.get('owned') for r in mine):
            out.append(('a cosmetic shown that is not unlocked', '%s %s is shown on the bot and it owns none of it' % (kind, v)))
        elif not any(r.get('selected') for r in mine):
            out.append(('a cosmetic shown that is not worn', '%s %s is shown on the bot and the window says another is in use' % (kind, v)))
    return out


class CosmeticView:
    """O822: the bot's Cosmetics rows as the server sent them last and its own `looks` entry, judged against the rows that follow it.
    A `select` makes the server write the choice, broadcast the new look (`looks`), send the fresh rows (`state`) and only then the
    `result`: the look judged at once met the rows of before the select (the report of 2026-11-30: 122 "a cosmetic shown that is not worn",
    the footprint just chosen). Every `state` the server sends is the bot's current rows, also the one a select sends unasked (a choice
    back to the default changes the rows with no look of its own to wait for: the relog check then compared rows of before it)."""

    def __init__(self, rows=None):
        self.rows = rows
        self.pending = None

    def on_looks(self, entry):
        """its own entry of a `looks` message (a dict, or False for none): kept until the next rows"""
        self.pending = entry

    def on_state(self, rows):
        """the rows of a `state` message: the view's rows from now; -> the findings of a look that waited for them"""
        if not isinstance(rows, list):
            return []
        self.rows = rows
        entry, self.pending = self.pending, None
        return looks_problems(entry, rows) if entry is not None else []


def dissolve_problems(data, pair=None):
    """[(kind, detail)] of a dissolve kill (`kdis`) the bot was sent: a mode or a ground overlay of a pair above the live one"""
    if not isinstance(data, dict):
        return []
    out = []
    need = DISSOLVE_PAIR.get(str(data.get('m')))
    if need and (pair is None or pair < need):
        out.append(('a kill dissolve the client pair does not draw', 'mode %s needs pair %d; the live pair is %s' % (data.get('m'), need, pair)))
    if data.get('p') and (pair is None or pair < 73):
        out.append(('a kill dissolve the client pair does not draw', 'a ground overlay (pair 73) at the live pair %s' % pair))
    return out


def lost_after_relog(saved, now_worn, now_outfit=None):
    """[(kind, detail)]: what the bot wore before its logout and does not wear after the login. saved = {'worn': {kind: id}, 'outfit': {...},
    'mount': look}; now_worn = worn() of the rows after the login; now_outfit: the outfit window's current outfit"""
    out = []
    if not saved:
        return out
    for kind, sid in sorted((saved.get('worn') or {}).items()):
        got = (now_worn or {}).get(kind)
        if sid and (got is None or got[0] != sid):
            out.append(('a cosmetic lost after relog', '%s %s before the logout, %s after' % (kind, sid, got[0] if got else 'none')))
    o = saved.get('outfit')
    if o and now_outfit and not same_look(o, now_outfit):
        out.append(('the outfit changed after relog', 'look %s colours %s/%s/%s/%s addons %s before, look %s colours %s/%s/%s/%s addons %s after' % (
            o['type'], o['head'], o['body'], o['legs'], o['feet'], o['addons'], now_outfit.get('type'), now_outfit.get('head'),
            now_outfit.get('body'), now_outfit.get('legs'), now_outfit.get('feet'), now_outfit.get('addons'))))
    if saved.get('mount') and now_outfit and int(now_outfit.get('mount') or 0) not in (0, int(saved['mount'])):
        out.append(('a cosmetic lost after relog', 'mount %s before the logout, %s after' % (saved['mount'], now_outfit.get('mount'))))
    return out


def window_problems(win, wardrobe, pair=None):
    """[(kind, detail)]: the outfit window and the wardrobe disagree on an outfit or a mount the bot may use"""
    if not win or not isinstance(wardrobe, dict):
        return []
    out = []
    w_out = {look for look, _, _ in owned_outfits(wardrobe, pair)}
    w_mnt = {look for look, _ in owned_mounts(wardrobe, pair)}
    o_out = {look for look, _, _ in win.get('outfits') or []}
    o_mnt = {look for look, _ in win.get('mounts') or []}
    if w_out and o_out and w_out != o_out:
        out.append(('the wardrobe and the outfit window disagree', 'outfits only in the wardrobe %s, only in the window %s' % (
            sorted(w_out - o_out)[:6], sorted(o_out - w_out)[:6])))
    if w_mnt != o_mnt and (w_mnt or o_mnt):
        out.append(('the wardrobe and the outfit window disagree', 'mounts only in the wardrobe %s, only in the window %s' % (
            sorted(w_mnt - o_mnt)[:6], sorted(o_mnt - w_mnt)[:6])))
    for look, name, _ in win.get('outfits') or []:
        if not look_drawn(look, pair):
            out.append(('a look the client pair does not draw', 'the outfit window offers %s (look %d); the live pair is %s' % (name, look, pair)))
    return out


def pick_pet(state, t, rng):
    """the species key of an owned pet the bot calls out (pets window `state`: pets with canSummon), None when one is out or none can come"""
    if not isinstance(state, dict) or state.get('out'):
        return None
    cand = [p.get('species') for p in state.get('pets') or [] if isinstance(p, dict) and p.get('canSummon') and p.get('species')]
    return rng.choice(cand) if cand else None


def pet_problems(species, after, texts=()):
    """[(kind, detail)]: the pet the bot called (it could: canSummon) is not out and the server said no word (a rest, a cooldown or the zone
    say why, in the state or as a text)"""
    if not species or not isinstance(after, dict):
        return []
    if after.get('out') or after.get('rest') or after.get('zone'):
        return []
    if any(str(x).strip() for x in texts or []):
        return []
    return [('a pet summon refused although owned', '%s could be called, it is not out and no word came' % species)]


# ------------------------------------------------------------------------------------------------ the store (test coins only)
def store_category(categories, t, owned_kinds=()):
    """(index from 1, name) of the first category of the taste's store list that the store sells; None when none"""
    names = {}
    for i, c in enumerate(categories or [], 1):
        if isinstance(c, dict) and c.get('name') and c['name'] not in names:
            names[c['name']] = i
    for want in (t or {}).get('store') or STORE_WANTS:
        if want in names and want not in owned_kinds:
            return names[want], want
    return None


def pick_store(offers, points, bought, rng):
    """(index from 1, offer) of an offer the bot buys: not owned, priced, at most BUY_SHARE of its coins; None when the bot bought BUY_MAX
    things this run, has no coins or nothing fits"""
    if bought >= BUY_MAX or not points or points <= 0:
        return None
    rows = [(i, o) for i, o in enumerate(offers or [], 1) if isinstance(o, dict) and not o.get('owned') and isinstance(o.get('cost'), int)
            and 0 < o['cost'] <= BUY_SHARE * points and o.get('title')]
    if not rows:
        return None
    return rng.choice(rows)


def store_problems(before, after, cost, owned_after, message=None):
    """[(kind, detail)] of a purchase: coins taken and the offer not owned after it, or coins taken more than the price"""
    out = []
    if before is None or after is None:
        return out
    taken = int(before) - int(after)
    title = (message or {}).get('title') if isinstance(message, dict) else None
    if taken > 0 and not owned_after:
        out.append(('a store item that charges and gives nothing', '%d coins taken (%s), the offer is not owned after it' % (taken, title or 'no message')))
    if taken > int(cost or 0) > 0:
        out.append(('the store took more than the price', '%d coins taken for a price of %d' % (taken, cost)))
    return out


# ------------------------------------------------------------------------------------------------ the run's numbers and the report
def new_stats():
    return {'bots': 0, 'mounts': {'owned': 0, 'bots_owning': 0, 'rides': 0, 'dismounts': 0, 'refused': 0, 'mounted_s': 0.0, 'changed': 0,
                                  'windows': 0, 'walked_no_mount': 0},
            'speed': {'foot': [], 'mounted': [], 'pairs': [], 'pace': {'foot': [0, 0.0], 'mounted': [0, 0.0]}},
            'worn': {}, 'changes': {'outfit': 0, 'cosmetic': 0, 'refused': 0, 'by': {}}, 'unlocks': {}, 'store': {'bought': 0, 'coins': 0, 'refused': 0},
            'pets': {'owned': 0, 'summoned': 0, 'refused': 0}, 'level_wings': {'own': 0, 'seen': 0, 'missing': 0}, 'shown': 0,
            'pair': None, 'findings': {}}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def add_speed(st, mounted, speed):
    v = st['speed']['mounted' if mounted else 'foot']
    if speed and len(v) < 500:
        v.append(int(speed))


def add_speed_pair(st, before, after):
    """O822: the speed of one bot just before and just after its own toggle, when the toggle changed the mount state: [foot, mounted]"""
    if not isinstance(before, dict) or not isinstance(after, dict) or bool(before.get('mounted')) == bool(after.get('mounted')):
        return None
    foot, mounted = (before, after) if after.get('mounted') else (after, before)
    if not foot.get('speed') or not mounted.get('speed'):
        return None
    v = st['speed'].setdefault('pairs', [])
    pair = [int(foot['speed']), int(mounted['speed'])]
    if len(v) < 500:
        v.append(pair)
    return pair


def add_pace(st, samples):
    for mounted, tiles, secs in samples or []:
        p = st['speed']['pace']['mounted' if mounted else 'foot']
        p[0] += int(tiles)
        p[1] = round(p[1] + float(secs), 3)


def report_lines(st):
    """the section "Mounts and cosmetics (O812)" of the report (st: run.json `style`)"""
    if not st:
        return []
    m = st.get('mounts') or {}
    out = ['== Mounts and cosmetics (O812)']
    out.append('  live client pair %s; bots that looked at their wardrobe %d' % (st.get('pair') if st.get('pair') is not None else 'unknown', st.get('bots', 0)))
    out.append('  mounts owned %d by %d bots; rides %d, dismounts %d, toggles refused %d, minutes mounted %.1f, mount changes %d, outfit windows %d,'
               ' walks of bots with no mount %d' % (m.get('owned', 0), m.get('bots_owning', 0), m.get('rides', 0), m.get('dismounts', 0), m.get('refused', 0),
                                                    float(m.get('mounted_s') or 0) / 60.0, m.get('changed', 0), m.get('windows', 0), m.get('walked_no_mount', 0)))
    sp = speed_proof(st.get('speed'))
    out.append('  speed: %s on foot, %s mounted, %s a toggle (the server\'s numbers of the same bot before and after its own toggle, medians of %d):'
               ' %s; step time by the engine formula %s / %s ms, walked %s / %s ms a tile%s' % (
                   sp['foot_speed'] or '-', sp['mount_speed'] or '-', ('%+d' % sp['gain']) if sp['gain'] is not None else '-', sp['rides'],
                   {'applied': 'the mount speed is applied', 'not applied': 'THE MOUNT SPEED IS NOT APPLIED',
                    'unknown': 'not measured (no ride)'}[sp['verdict']],
                   sp['foot_ms'] or '-', sp['mount_ms'] or '-', sp['walk_foot_ms'] or '-', sp['walk_mount_ms'] or '-',
                   '; lead: the walk is not faster mounted' if sp['lead'] else ''))
    w = st.get('worn') or {}
    ch = st.get('changes') or {}
    out.append('  worn by kind: %s' % (', '.join('%s %d' % (k, w[k]) for k in sorted(w, key=lambda k: (-w[k], k))) or 'nothing'))
    by = ch.get('by') or {}
    out.append('  look changes: outfits %d, cosmetics %d, refused %d; why: %s' % (ch.get('outfit', 0), ch.get('cosmetic', 0), ch.get('refused', 0),
                                                                              ', '.join('%s %d' % (k, by[k]) for k in sorted(by, key=lambda k: (-by[k], k))[:6]) or '-'))
    u = st.get('unlocks') or {}
    s = st.get('store') or {}
    out.append('  unlocks the bots own: %s; store purchases with test coins %d (%d coins), refused %d' % (
        ', '.join('%s %d' % (k, u[k]) for k in sorted(u)) or 'none', s.get('bought', 0), s.get('coins', 0), s.get('refused', 0)))
    p, lw = st.get('pets') or {}, st.get('level_wings') or {}
    out.append('  pets owned %d, summoned %d, refused %d; level-up wings on its own level up %d of %d (missing %d), on other testers %d;'
               ' looks shown to others %d' % (p.get('owned', 0), p.get('summoned', 0), p.get('refused', 0), lw.get('own', 0) - lw.get('missing', 0),
                                              lw.get('own', 0), lw.get('missing', 0), lw.get('seen', 0), st.get('shown', 0)))
    fs = st.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out


def view(state):
    """the bot's mount and look in words for the staff map (bot_live.decision_view `look`)"""
    if not state:
        return None
    bits = []
    if state.get('mounted'):
        bits.append('rides %s' % (state.get('mount_name') or 'a mount'))
    elif state.get('mount_name'):
        bits.append('walks (owns %s)' % state['mount_name'])
    if state.get('outfit_name'):
        bits.append('wears %s' % state['outfit_name'])
    pieces = [n for n in state.get('pieces') or [] if n]
    if pieces:
        bits.append('with ' + ', '.join(pieces[:3]))
    if state.get('pet'):
        bits.append('pet %s' % state['pet'])
    return '; '.join(bits) or None
