#!/usr/bin/env python3
"""Bots that walk and explore (O803, server/README.md "Bots that walk and explore (O803)"; tests: tester_explore_test.py).

The owner (2026-11-30): the bots were too robotic, stood still for long and then teleported to a hunt; they must walk the map to find
bugs, visual or of logic, and decide better. This file holds the pure parts testers.py uses for that, and the exploration walk on an `io`:

  * personality(index): a seeded mix of explorer / hunter / trader / social, so the bots do not all act alike
  * needs(state, persona) and choose(): the small utility pick that replaced the fixed timers of the default run: health, the rest after a
    flee or a death, the bag, the potions, how long since the last exploration, the unvisited places near, other bots online give scores;
    the bot does one of the best with some randomness, and the reason of its score is the `why` of the staff map (bot_live.py, O727)
  * IdleWatch: how long the bot has stood still; the act loop moves it before STAND_MAX seconds, the report counts every longer stand
  * world: the run's shared map knowledge (cells and regions visited, places tried and reached, findings), JSON in run.json `explore`
  * assign_regions(): the map's regions shared out by bot index, so 100 bots spread over the world
  * finding rules: a step the engine path said was free that the server refused at a wall, a teleport or stairs that did not move the
    bot or put it somewhere else, a landing on no ground, a stuck walk, an NPC that does not answer "hi", a text with a Lua value or a
    format placeholder, a window answer that is not JSON
  * explore_once(io, ...): one exploration: the helper's `explore` (the places round the bot), a target it and the other bots have not
    reached, the walk there by the engine path in legs (`path toward`), the checks on the way and at the place
  * report_lines(world, ...): the sections "Bots that walk and explore (O803)", "Map coverage" and "Exploration findings"

Standard library only.
"""
import random
import re

import tester_checks as TX
import tester_journey as TJ

# ------------------------------------------------------------------------------------------------ numbers
STAND_MAX = 10.0         # seconds a bot may stand still (not dead, not logging in): then it moves, and the report counts a longer stand
FIDGET_AT = 7.0          # seconds of standing after which the act loop moves the bot (a turn, a few steps) before STAND_MAX
PAUSE = (0.3, 2.0)       # seconds between two decisions (was 5 to 15 s)
STEP_PAUSE = (0.25, 0.45)   # seconds between two steps of a walk on foot
LINGER = (0.6, 1.6)      # a short stop on the way, now and then, with a look around
LINGER_P = 0.06          # the share of steps after which the bot stops a moment
CELL = 16                # tiles of a coverage cell
REGION = 64              # tiles of a region (tester_helper_core.lua H.EXPLORE.region)
ANSWER = 6.0             # seconds to wait for the helper
LEG_ROUNDS = 12          # path answers in one exploration walk at most
WALK_BUDGET = 150.0      # seconds an exploration walk may take
STALL = 2                # rounds in a row without getting nearer: a stuck walk
SETTLE = 2.5             # seconds after a step onto a teleport or a stair
NPC_WAIT = 3.0           # seconds an NPC may take to answer "hi"
NPC_SILENT_MIN = 2       # silent greetings of one NPC (by any bot) before it is a finding (another NPC may have been nearer once)
REFUSED_FREE_MIN = 2     # refusals at one free tile before it is a finding (a creature may have stepped off)
EXAMPLES = 3             # examples kept per finding kind
PLACES_KEEP = 4000       # places kept in the world table
FINDINGS_MAX = 60        # finding kinds kept
COMMUTE_BUDGET = 240.0   # seconds the walk to a hunt by the temple teleport, the hall and the hunt teleport may take: then the helper's `hunt`
CHECK_COMMUTE = 120.0    # the same for a system check that asks for the hunt (io.go('hunt')): the checks wait for it
SPOT_NEAR = 60           # tiles: a hunt spot this near on the same floor is walked to directly (`hunt where`), not by the hall
TURN_BYTES = {'n': 0x6F, 'e': 0x70, 's': 0x71, 'w': 0x72}   # the turn packets: a look around

PERSONAS = ('explorer', 'hunter', 'trader', 'social')


# ------------------------------------------------------------------------------------------------ personality and decisions
def personality(index):
    """a seeded mix of the four personas (shares that add up to 1); the main one goes round by index, so a run has as many of each"""
    rng = random.Random(7919 * (int(index) + 1))
    main = PERSONAS[int(index) % len(PERSONAS)]
    mix = {p: 0.15 + 0.35 * rng.random() for p in PERSONAS}
    mix[main] += 1.0
    total = sum(mix.values())
    return {'main': main, 'mix': {p: round(v / total, 3) for p, v in mix.items()}}


def needs(state, persona):
    """{behaviour: (score, why)} for the default run. state (all optional): health (percent), resting (the rest after a flee or a death is
    not over), back (the rest is over: back to the hunt), at_hunt, in_town, bag (0..1), keep_due, potions_low, hunt_failing (no
    experience for a window), since ({behaviour: seconds since it was last done}), unvisited (places near the bot not reached yet),
    others (testers online), kills (loot waiting), idle (seconds standing), scenarios (the coverage table is loaded).
    The scores are plain sums: a need, the persona's share of it and a bit for the time since it was last done"""
    m = (persona or {}).get('mix') or {p: 0.25 for p in PERSONAS}
    s = dict(state or {})
    health = int(s.get('health', 100) or 0)
    since = s.get('since') or {}

    def ago(name, cap, per):
        t = since.get(name)
        return cap if t is None else min(cap, float(t) / per)
    out = {}
    resting = bool(s.get('resting'))
    if resting:
        out['rest'] = (90 + max(0, 80 - health) * 0.5, 'rests at %d %% health: walks slowly in the protection zone until 80 %%' % health)
    if s.get('back') or (not resting and not s.get('at_hunt')):
        why = 'the rest is over (health %d %%): walks back to a hunt by the hall' % health if s.get('back') else \
            'not at a hunt: walks there by the hall (temple teleport, stairs, hunt teleport)'
        out['back'] = (70 + 25 * m['hunter'], why)
    if s.get('at_hunt') and not resting:
        failing = bool(s.get('hunt_failing'))
        out['hunt'] = (35 + 45 * m['hunter'] - (25 if failing else 0),
                       'at its hunt%s: fights with its rotation, walks to the next monster' % (' (no experience for a while)' if failing else ''))
    unvisited = s.get('unvisited')
    if not resting:
        near = 5 if unvisited is None else min(15, 3 * int(unvisited))
        out['explore'] = (8 + 60 * m['explorer'] + ago('explore', 25, 24) + near,
                          'explorer share %d %%, %s since the last exploration, %s' % (
                              round(100 * m['explorer']), '%d s' % since['explore'] if since.get('explore') is not None else 'never',
                              'unvisited places near unknown' if unvisited is None else '%d unvisited places near' % unvisited))
    if s.get('keep_due'):
        out['keep'] = (75 + 15 * m['trader'], 'the bag needs keeping (%d %% full, junk or a better piece)' % round(100 * float(s.get('bag') or 0)))
    else:
        out['keep'] = (10 * float(s.get('bag') or 0) + 5 * m['trader'], 'a look at the bag (%d %% full)' % round(100 * float(s.get('bag') or 0)))
    if s.get('potions_low'):
        out['shop'] = (60, 'few potions left: to a shop on foot')
    else:
        out['shop'] = (4 + 30 * m['trader'] + ago('shop', 10, 60), 'trader share %d %%: a shop visit on foot' % round(100 * m['trader']))
    out['depot'] = (3 + 18 * m['trader'] + ago('depot', 8, 90), 'the depot on foot (trader share %d %%)' % round(100 * m['trader']))
    out['town'] = (3 + 12 * m['social'] + (6 if s.get('in_town') else 0), 'a walk round the town (social share %d %%)' % round(100 * m['social']))
    others = int(s.get('others') or 0)
    if others > 0:
        out['party'] = (4 + 30 * m['social'], '%d other testers online: a party' % others)
        out['pm'] = (3 + 25 * m['social'], '%d other testers online: a message' % others)
    if s.get('scenarios'):
        out['opcodes'] = (12 + 12 * m['explorer'], 'a client window of the coverage table')
    kills = int(s.get('kills') or 0)
    out['loot'] = ((20 + 30 * m['hunter']) if kills else 1, '%d kills with loot to take' % kills if kills else 'a look in the backpack')
    idle = float(s.get('idle') or 0)
    out['wander'] = (4 + 4 * min(idle, 15.0), 'a few steps (standing %.0f s)' % idle)
    out['relog'] = (2, 'log out in a safe place and in again')
    return {k: (round(v, 2), why) for k, (v, why) in out.items()}


def choose(scores, ready, rng, top=3):
    """(name, score, why) of one of the `top` best scores among the behaviours in `ready` (cooldown over), weighted by score squared;
    None when none scores above 0"""
    rows = sorted(((v, k, why) for k, (v, why) in (scores or {}).items() if (ready is None or k in ready) and v > 0), key=lambda r: (-r[0], r[1]))[:top]
    if not rows:
        return None
    total = sum(v * v for v, _, _ in rows)
    r = rng.random() * total
    for v, k, why in rows:
        r -= v * v
        if r < 0:
            return k, v, why
    v, k, why = rows[-1]
    return k, v, why


def human_pause(rng, lo=PAUSE[0], hi=PAUSE[1]):
    """a short pause of a person: mostly near the short end"""
    return round(lo + (hi - lo) * (rng.random() ** 2), 3)


def step_pause(rng):
    """(seconds after this step, linger): a step a person takes, now and then a short stop to look round"""
    base = STEP_PAUSE[0] + (STEP_PAUSE[1] - STEP_PAUSE[0]) * rng.random()
    if rng.random() < LINGER_P:
        return round(base + LINGER[0] + (LINGER[1] - LINGER[0]) * rng.random(), 3), True
    return round(base, 3), False


# ------------------------------------------------------------------------------------------------ standing still
class IdleWatch:
    """the time since the bot last moved or acted (a step, a cast, a turn); every stand longer than `limit` is counted by what the bot
    was doing (the report's "standing still" line)"""

    def __init__(self, limit=STAND_MAX):
        self.limit = limit
        self.last = None
        self.over = 0
        self.longest = 0.0
        self.by = {}

    def moved(self, now, situation=''):
        if self.last is not None:
            gap = now - self.last
            if gap > self.limit:
                self.over += 1
                self.longest = max(self.longest, round(gap, 1))
                key = situation or 'other'
                self.by[key] = self.by.get(key, 0) + 1
        self.last = now

    def reset(self, now):
        """a login or a death: the time before it is no stand"""
        self.last = now

    def idle(self, now):
        return 0.0 if self.last is None else max(0.0, now - self.last)

    def due(self, now, at=FIDGET_AT):
        return self.last is not None and self.idle(now) >= at


# ------------------------------------------------------------------------------------------------ positions, regions, the world table
def pos_of(d):
    if isinstance(d, (list, tuple)) and len(d) == 3 and all(isinstance(v, int) and not isinstance(v, bool) for v in d):
        return tuple(d)
    return TJ.pos_of(d)


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def cell_key(pos, size=CELL):
    return '%d:%d:%d' % (pos[0] // size, pos[1] // size, pos[2])


def region_key(pos, size=REGION):
    """tester_helper_core.lua H.regionKey"""
    return '%d:%d:%d' % (pos[0] // size, pos[1] // size, pos[2])


def new_world():
    return {'cells': {}, 'regions': {}, 'regions_all': {}, 'places': {}, 'findings': {}, 'npc_silent': {}, 'refused': {},
            'stand': {'over': 0, 'longest': 0.0, 'by': {}}, 'walks': {'legs': 0, 'steps': 0, 'fallbacks': {}, 'arrived': 0},
            'picks': {}, 'personas': {}}


def cover(world, pos):
    """a position the bot stood on: its cell and its region count once more"""
    p = pos_of(pos)
    if p is None or world is None:
        return False
    c, r = cell_key(p), region_key(p)
    world['cells'][c] = world['cells'].get(c, 0) + 1
    world['regions'][r] = world['regions'].get(r, 0) + 1
    return True


def set_regions(world, regions):
    """the map's places by region (the helper's `explore regions`), once"""
    if world is None or world.get('regions_all') or not isinstance(regions, list):
        return False
    for r in regions:
        if isinstance(r, dict) and isinstance(r.get('key'), str) and pos_of(r) is not None:
            world['regions_all'][r['key']] = {'x': r['x'], 'y': r['y'], 'z': r['z'], 'n': int(r.get('n') or 0)}
    return bool(world['regions_all'])


def assign_regions(keys, index, count):
    """the regions of bot `index` of `count`: every count-th region from its own start, so the bots share the map out; with fewer regions
    than bots, the bots share them round robin"""
    keys = sorted(keys or [])
    if not keys:
        return []
    count = max(1, int(count))
    if len(keys) < count:
        return [keys[int(index) % len(keys)]]
    return keys[int(index) % count::count]


def place_key(t):
    return '%s:%s:%d:%d:%d' % (t.get('kind', '?'), t.get('k', ''), t['x'], t['y'], t['z'])


def note_place(world, t, reached, why='', bot=''):
    """a place a bot tried: reached, or not and why"""
    if world is None:
        return
    key = place_key(t)
    places = world['places']
    p = places.get(key)
    if p is None:
        if len(places) >= PLACES_KEEP:
            return
        p = places[key] = {'kind': t.get('kind'), 'k': t.get('k', ''), 'n': str(t.get('n') or '')[:40], 'x': t['x'], 'y': t['y'], 'z': t['z'],
                           'tried': 0, 'reached': 0, 'why': ''}
    p['tried'] += 1
    if reached:
        p['reached'] += 1
    elif why:
        p['why'] = str(why)[:60]


def add_finding(world, kind, pos, detail, bot=''):
    """one more finding of `kind` at `pos` (x, y, z) with its detail; the first and a few examples are kept"""
    if world is None:
        return False
    f = world['findings'].get(kind)
    if f is None:
        if len(world['findings']) >= FINDINGS_MAX:
            return False
        f = world['findings'][kind] = {'n': 0, 'first': None, 'examples': [], 'bots': []}
    p = pos_of(pos)
    row = {'pos': list(p) if p else None, 'detail': str(detail)[:120], 'bot': bot}
    f['n'] += 1
    if f['first'] is None:
        f['first'] = row
    elif len(f['examples']) < EXAMPLES and all(e.get('pos') != row['pos'] for e in f['examples'] + [f['first']]):
        f['examples'].append(row)
    if bot and bot not in f['bots'] and len(f['bots']) < 10:
        f['bots'].append(bot)
    return True


def note_fallback(world, why):
    w = world['walks']['fallbacks']
    key = str(why)[:70]
    w[key] = w.get(key, 0) + 1


def merge_stand(world, watch):
    """the IdleWatch of a bot into the run's table (at the end of a session)"""
    if world is None or watch is None:
        return
    st = world['stand']
    st['over'] += watch.over
    st['longest'] = max(st['longest'], watch.longest)
    for k, n in watch.by.items():
        st['by'][k] = st['by'].get(k, 0) + n
    watch.over, watch.by = 0, {}


# ------------------------------------------------------------------------------------------------ what counts as a finding
TEXT_RULES = (
    ('a Lua value in a text', re.compile(r'\b(?:table|userdata|function): 0x[0-9a-f]+|\bnil\b')),
    ('a format placeholder in a text', re.compile(r'%[0-9.]*[sdifx]\b|%\{|\$\{')),
    ('a template placeholder in a text', re.compile(r'\{[A-Za-z_][A-Za-z0-9_.]*\}')),
)
TEMPLATE_RE = re.compile(r'\{([A-Za-z_][A-Za-z0-9_.]*)\}')
# O823: an NPC marks the words a player may say in braces ("I can {heal} you", "Ask me to {sell}"): that is the NPC system's keyword
# markup, not a template left unfilled (5112 false findings in the run of 2026-11-30). A brace is a template when its name is one of
# a template's variables or looks like a variable of code: an underscore, a dot, a digit or camelCase ({item_name}, {cfg.x}, {playerName})
TEMPLATE_KEYS = frozenset(('name', 'player', 'playername', 'count', 'amount', 'price', 'cost', 'value', 'level', 'target', 'who',
                           'what', 'n', 'x', 'y', 'z', 'id', 'time', 'seconds', 'minutes', 'monster', 'item', 'number'))


def is_template_name(word):
    """True when a {word} reads as a template variable left unfilled; False for an NPC keyword ({heal}, {trade}, {Thais})"""
    w = str(word or '')
    if not w:
        return False
    if w.lower() in TEMPLATE_KEYS or re.search(r'[_.0-9]', w) or re.search(r'[a-z][A-Z]', w):
        return True
    return False


def text_finding(text):
    """(kind, text) when a text of the server shows a Lua value or a placeholder that was never filled; None otherwise. The helper's own
    lines, the JSON of the windows and anything that is not a sentence (fewer than two spaces) are left out"""
    t = str(text or '')
    if not t or t.startswith('[tester-') or t.lstrip()[:1] in ('{', '[') or '":' in t or t.count(' ') < 2:
        return None
    for kind, rx in TEXT_RULES:
        if kind == 'a template placeholder in a text':
            if any(is_template_name(w) for w in TEMPLATE_RE.findall(t)):
                return kind, t[:120]
        elif rx.search(t):
            return kind, t[:120]
    return None


def refused_finding(tile):
    """(kind, detail) of a step the server refused on a tile the engine path led over, from the helper's `tile` answer; None when the
    refusal is expected (a creature stood there) or the tile is unknown"""
    if not isinstance(tile, dict) or tile.get('err'):
        return None
    if tile.get('creature'):
        return None
    if tile.get('none') or tile.get('ground') is False:
        return 'the engine path led over a tile with no ground', 'no ground'
    if tile.get('solid'):
        return 'the engine path led into a tile that blocks', 'blocking'
    if tile.get('house'):
        return 'the engine path led onto a house tile', 'house tile'
    return 'a step refused on a free tile', 'free'


def gate_finding(gate, before, after, ground=True):
    """(kind, detail) of a teleport or a stair the bot stepped on, from where it stood `before` and stands `after` (x, y, z); None when it
    worked. gate: {x, y, z, dest: {x, y, z} of a teleport, change: up | down of a stair}"""
    g, b, a = pos_of(gate), pos_of(before), pos_of(after)
    if g is None or a is None:
        return None
    if ground is False:
        return ('a floor change landed on no ground' if gate.get('change') else 'a teleport landed on no ground'), 'at %d,%d,%d' % a
    dest = pos_of(gate.get('dest'))
    stayed = a[2] == g[2] and cheb(a, g) <= 1
    if dest is not None:
        if stayed and cheb(dest, g) > 2:
            return 'a teleport did not move the bot', 'teleport at %d,%d,%d to %d,%d,%d' % (g + dest)
        if not stayed and (a[2] != dest[2] or cheb(a, dest) > 3):
            return 'a teleport put the bot somewhere else', 'to %d,%d,%d, landed %d,%d,%d' % (dest + a)
        return None
    change = gate.get('change')
    if change:
        want = g[2] - 1 if change == 'up' else g[2] + 1
        if a[2] == g[2]:
            return ('stairs did not move the bot' if stayed or b is None or cheb(a, b) <= 1 else None), 'stairs %s at %d,%d,%d' % ((change,) + g)
        if a[2] != want:
            return 'stairs led to an unexpected floor', 'stairs %s at %d,%d,%d to floor %d' % ((change,) + g + (a[2],))
    return None


def window_finding(op, text, known=None):
    """(kind, detail) of a window answer (extended opcode) that starts as JSON and does not parse; None when it is no window answer.
    O823: the bots find the 0x32 header by a scan of the decrypted message, so the bytes of another message can look like one: a
    position x 10034 is the bytes 0x32 0x27, read as "opcode 39" (no opcode of ours) followed by map bytes (27 false findings in the
    run of 2026-11-30). A window answer is text: a body with control bytes or bytes that are not UTF-8 is no answer, nor is an opcode
    outside `known` (the opcodes of chaos_constants.lua) when that set is given"""
    t = str(text or '')
    if known is not None and op not in known:
        return None
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', t):
        return None
    try:
        t.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return None
    return 'a window answer that is not JSON', 'opcode %s: %s' % (op, t[:60])


# ------------------------------------------------------------------------------------------------ what to explore next
def candidates(answer):
    """the places of the helper's `explore` answer a bot may walk to: [{kind, k, n, x, y, z, ...}]; hot ones (a monster far above the
    level there) are left out"""
    out = []
    if not isinstance(answer, dict):
        return out
    for m in answer.get('marks') or []:
        if isinstance(m, dict) and pos_of(m) and not m.get('hot'):
            out.append({'kind': 'mark', 'k': str(m.get('k') or ''), 'n': str(m.get('n') or ''), 'x': m['x'], 'y': m['y'], 'z': m['z']})
    for g in answer.get('gates') or []:
        if isinstance(g, dict) and pos_of(g) and not g.get('hot'):
            out.append({'kind': 'gate', 'k': 'teleport' if g.get('dest') else 'stairs %s' % g.get('change'), 'n': '', 'x': g['x'], 'y': g['y'],
                        'z': g['z'], 'dest': g.get('dest'), 'change': g.get('change')})
    for n in answer.get('npcs') or []:
        if isinstance(n, dict) and pos_of(n) and n.get('n'):
            out.append({'kind': 'npc', 'k': 'npc', 'n': str(n['n'])[:40], 'x': n['x'], 'y': n['y'], 'z': n['z']})
    return out


def pick_target(cands, pos, world, mine, prefer, rng):
    """the next place to explore: one this bot has not reached (`mine`: place keys), the ones no bot reached first, then the ones in the
    bot's own regions (`prefer`), then the nearest; a little randomness among equals. None when every place near is done"""
    p = pos_of(pos)
    if p is None:
        return None
    best, best_s = None, None
    places = (world or {}).get('places') or {}
    for t in cands or []:
        key = place_key(t)
        if key in (mine or ()):
            continue
        d = cheb(p, (t['x'], t['y'], t['z'])) + 50 * abs(p[2] - t['z'])
        s = d
        if (places.get(key) or {}).get('reached', 0) == 0:
            s -= 25
        if prefer and region_key((t['x'], t['y'], t['z'])) in prefer:
            s -= 60   # the bot's own share of the map (assign_regions): the bots spread out
        if t['kind'] == 'gate':
            s -= 5
        s += 6 * rng.random()
        if best_s is None or s < best_s:
            best, best_s = t, s
    return best


def label(t):
    if t['kind'] == 'npc':
        return 'NPC %s' % t['n']
    if t['kind'] == 'gate':
        return '%s at %d,%d,%d' % (t['k'], t['x'], t['y'], t['z'])
    return '%s %s' % (t['k'], t['n'] or '%d,%d,%d' % (t['x'], t['y'], t['z']))


class Explorer:
    """what one bot knows of its exploration: the places it reached, its regions, the tiles that refused it"""

    def __init__(self, name, index, count, seed=None):
        self.name = name
        self.index, self.count = index, count
        self.rng = random.Random(seed if seed is not None else 104729 * (index + 1))
        self.mine = set()
        self.failed = {}       # place key -> tries that did not arrive
        self.prefer = set()
        self.goal = None
        self.last = None       # the clock of the last exploration
        self.unvisited = None  # places near not reached, after the last look

    def regions(self, world):
        if not self.prefer and world and world.get('regions_all'):
            self.prefer = set(assign_regions(list(world['regions_all']), self.index, self.count))
        return self.prefer


# ------------------------------------------------------------------------------------------------ the exploration walk
def step_obstacle(origin, tile, allow_jump=False):
    '''Reject a stale leg or an obstructed next tile without sending a walk packet.'''
    if not isinstance(tile, dict) or tile.get('err'):
        return 'no tile reply'
    if tile.get('none') or tile.get('ground') is False:
        return 'missing ground'
    if pos_of(tile.get('pos')) != origin:
        return 'position changed'
    if tile.get('solid'):
        return 'solid'
    # a player on a protection zone tile is walked through (the engine's canWalkthrough): 15 bots at one NPC, run 50917783128;
    # never on a depot or a house tile (src-patch 0101 ChaosFreestep::tileAllows: depot, house door), there the player blocks
    passes = tile.get('who') == 'player' and tile.get('pz') and not tile.get('house') and not tile.get('depot')
    if tile.get('creature') and not passes:
        return 'occupied'
    if not allow_jump:
        if tile.get('change'):
            return 'floor change'
        if tile.get('dest'):
            return 'teleport'
    return None


def step_target(start, steps, n):
    """the tile the n-th step (0-based) of `steps` leads to from `start`"""
    x, y, z = start
    for dx, dy in steps[:n + 1]:
        x, y = x + dx, y + dy
    return x, y, z


async def floor_change(io, act):
    """O840 follow-up: one floor change of a walk (TX.floor_action): the step onto a stair or a hole, a ladder or a grate used, the rope
    used on a rope spot"""
    if act[0] == 'step':
        if hasattr(io, 'walk_floor'):
            await io.walk_floor(act[1])
        else:
            await io.walk(act[1])
    elif act[0] == 'use':
        await io.use_at(act[1], act[2], act[3])
    elif act[0] == 'rope':
        await io.use_item_with(act[1], act[2], act[3], act[4])


async def walk_watch(io, ex, world, t, near=1):
    """walks to the place `t` by the engine path in legs (`path pos` for a near place, `path toward` for a far one, `path npc` for an NPC)
    and watches the way: a refused step is looked at (`tile`), a walk that gets no nearer is a stuck spot. -> 'foot' or why not.
    O840 follow-up (helper v58): a place on another floor: the answer names the floor change on the way (`via` with `how`), the bot walks
    to it and takes it (floor_change) and asks again on the new floor; one that leaves it on its floor twice is a finding (the stairs, the
    ladder, the grate or the rope spot of the way). Floor changes do not count as legs (at most TX.FLOOR_CHANGES)"""
    if t['kind'] == 'npc':
        command = 'path npc ' + t['n']
    else:
        command = 'path toward %d %d %d' % (t['x'], t['y'], t['z'])
    t0 = io.now()
    last, stalled = None, 0
    visited = set()
    legs, floors, misses, taken = 0, 0, 0, None
    halt = getattr(io, 'walk_halt', None)
    while legs < LEG_ROUNDS:
        if not io.alive():
            return 'gone'
        if callable(halt) and halt():
            return 'fled'   # testers.py walk_halt: a level gate leg out of potions; the caller's flee rule takes it
        r = await io.helper(command, 'path', ANSWER)
        if not isinstance(r, dict):
            return 'no answer'
        here = pos_of(r.get('pos'))
        if here is not None:
            cover(world, here)
        if r.get('err'):
            return str(r['err'])[:40]
        if taken is not None:
            misses = misses + 1 if here is not None and here[2] == taken[0] else 0
            if misses >= TX.FLOOR_MISSES:
                add_finding(world, 'a floor change on the way did not move the bot', taken[1], 'toward %s' % label(t), ex.name)
                return 'stuck'
            taken = None
        via = TX.path_via(r)
        if via:
            floors += 1
            act = TX.floor_action(via)
            if floors > TX.FLOOR_CHANGES:
                return 'far'
            if act is None:
                return 'no way to take the %s' % via.get('how')
            steps = TX.raid_path_steps(r.get('path'), diagonal=True)
            done, refused_at = await io.walk(steps)
            world['walks']['steps'] += done
            # A preflight interruption is not a refusal or arrival at the stairs.
            if refused_at is None and done == len(steps):
                await floor_change(io, act)
                taken = (here[2] if here is not None else None, (via.get('x'), via.get('y'), via.get('z')))
            last, stalled = None, 0
            visited.clear()
            await io.sleep(SETTLE)
            continue
        legs += 1
        dist = TX.path_left(r)
        if r.get('here') or (r.get('dist') is not None and r['dist'] <= near):
            return 'foot'
        steps = TX.raid_path_steps(r.get('path'), diagonal=True)   # O1008: a diagonal as one step
        if not steps:
            return 'an empty path'
        # Going around a wall may increase straight-line distance for several legs.
        # Count non-progress only at a repeated tile. Keep the leg and time bounds.
        repeated = here is None or here in visited
        visited.add(here)
        if repeated and last is not None and dist is not None and dist >= last:
            stalled += 1
            if stalled >= STALL:
                add_finding(world, 'a stuck spot (no way nearer for two legs)', here, 'toward %s' % label(t), ex.name)
                return 'stuck'
        else:
            stalled = 0
        last = dist
        world['walks']['legs'] += 1
        done, refused_at = await io.walk(steps)
        world['walks']['steps'] += done
        if refused_at is not None and here is not None:
            tile = step_target(here, steps, refused_at)
            info = await io.helper('tile %d %d %d' % tile, 'tile', ANSWER)
            f = refused_finding(info)
            if f:
                kind, _ = f
                key = '%d:%d:%d' % tile
                n = world['refused'][key] = world['refused'].get(key, 0) + 1
                if kind != 'a step refused on a free tile' or n == REFUSED_FREE_MIN:
                    add_finding(world, kind, tile, 'on the way to %s' % label(t), ex.name)
        if io.now() - t0 > WALK_BUDGET:
            return 'far'
    return 'far'


async def look_around(io, rng, turns=2):
    for d in rng.sample('nesw', turns):
        await io.turn(d)
        await io.sleep(0.4 + 0.6 * rng.random())


async def use_gate(io, ex, world, t):
    """steps from beside the teleport or stair onto it and judges where it led (gate_finding)"""
    a = await io.helper('explore 1', 'explore', ANSWER)
    here = pos_of(a.get('pos')) if isinstance(a, dict) else None
    steps = TJ.step_toward(here, (t['x'], t['y'], t['z']))
    if not steps:
        return False
    for dx, dy in steps:
        await io.step(dx, dy)
        await io.sleep(0.35)
    await io.sleep(SETTLE)
    b = await io.helper('explore 1', 'explore', ANSWER)
    after = pos_of(b.get('pos')) if isinstance(b, dict) else None
    if after is None:
        return False
    cover(world, after)
    f = gate_finding(t, here, after, b.get('ground'))
    if f and f[0]:
        add_finding(world, f[0], after, f[1], ex.name)
    return True


async def greet(io, ex, world, t):
    """hi to the NPC; silent NPC_SILENT_MIN times (any bots) is a finding"""
    spoke = await io.npc_hi(t['n'], NPC_WAIT)
    if spoke:
        return True
    silent = world['npc_silent']
    n = silent[t['n']] = silent.get(t['n'], 0) + 1
    if n == NPC_SILENT_MIN:
        add_finding(world, 'an NPC did not answer hi', (t['x'], t['y'], t['z']), t['n'], ex.name)
    return False


async def explore_once(io, ex, world):
    """one exploration of the bot `ex`: -> (outcome, target or None). outcome: 'reached', 'missed', 'nothing new', 'no answer'"""
    if not world.get('regions_all') and not world.get('regions_asked'):
        world['regions_asked'] = True
        r = await io.helper('explore regions', 'explore', ANSWER)
        if isinstance(r, dict):
            set_regions(world, r.get('regions'))
    a = await io.helper('explore', 'explore', ANSWER)
    if not isinstance(a, dict) or a.get('err'):
        return 'no answer', None
    pos = pos_of(a.get('pos'))
    cover(world, pos)
    if a.get('ground') is False:
        add_finding(world, 'the bot stands on no ground', pos, 'at the start of an exploration', ex.name)
    cands = candidates(a)
    ex.unvisited = len([c for c in cands if place_key(c) not in ex.mine])
    t = pick_target(cands, pos, world, ex.mine, ex.regions(world), ex.rng)
    ex.last = io.now()
    if t is None:
        return 'nothing new', None
    ex.goal = t
    io.plan(t, pos)
    near = 2 if t['kind'] == 'npc' else 1
    how = await walk_watch(io, ex, world, t, near)
    key = place_key(t)
    if how != 'foot':
        ex.failed[key] = ex.failed.get(key, 0) + 1
        if ex.failed[key] >= 2:
            ex.mine.add(key)   # tried twice: another place next time
        note_place(world, t, False, how, ex.name)
        return 'missed', t
    ex.mine.add(key)
    note_place(world, t, True, '', ex.name)
    world['walks']['arrived'] += 1
    if t['kind'] == 'gate':
        await use_gate(io, ex, world, t)
    elif t['kind'] == 'npc':
        await greet(io, ex, world, t)
    else:
        await look_around(io, ex.rng)
    return 'reached', t


# ------------------------------------------------------------------------------------------------ the report
def report_lines(world, journeys=None):
    """the sections of the report: the walks and decisions, the map coverage, the findings (world: run.json `explore`)"""
    out = []
    if not world:
        return out
    w = world.get('walks') or {}
    fb = w.get('fallbacks') or {}
    st = world.get('stand') or {}
    out.append('== Bots that walk and explore (O803)')
    picks = world.get('picks') or {}
    if picks:
        out.append('  decisions (utility picks): ' + ', '.join('%s %d' % (k, picks[k]) for k in sorted(picks, key=lambda k: (-picks[k], k))))
    per = world.get('personas') or {}
    if per:
        out.append('  personalities: ' + ', '.join('%s %d' % (k, per[k]) for k in sorted(per)))
    out.append('  walks on foot: %d legs, %d steps, %d places reached; helper teleports in place of walking: %d%s' % (
        w.get('legs', 0), w.get('steps', 0), w.get('arrived', 0), sum(fb.values()),
        (' (%s)' % ', '.join('%s %d' % (k, fb[k]) for k in sorted(fb, key=lambda k: (-fb[k], k))[:12])) if fb else ''))
    by = st.get('by') or {}
    out.append('  standing still over %d s: %d times, longest %.0f s%s' % (
        STAND_MAX, st.get('over', 0), float(st.get('longest', 0) or 0),
        ('; while ' + ', '.join('%s %d' % (k, by[k]) for k in sorted(by, key=lambda k: (-by[k], k))[:10])) if by else ''))
    cells, regions, all_r = world.get('cells') or {}, world.get('regions') or {}, world.get('regions_all') or {}
    floors = sorted({int(k.split(':')[2]) for k in cells})
    out.append('== Map coverage')
    out.append('  cells of %dx%d tiles visited: %d (floors %s)' % (CELL, CELL, len(cells), ', '.join(str(f) for f in floors) or '-'))
    if all_r:
        seen = [k for k in all_r if k in regions]
        out.append('  regions of %dx%d tiles with places: %d of %d visited (%d %%)' % (REGION, REGION, len(seen), len(all_r),
                                                                                    round(100 * len(seen) / max(1, len(all_r)))))
        never = sorted((k for k in all_r if k not in regions), key=lambda k: (-all_r[k].get('n', 0), k))
        if never:
            out.append('  regions never reached (most places first): ' + '; '.join(
                '%s (%d,%d,%d, %d places)' % (k, all_r[k]['x'], all_r[k]['y'], all_r[k]['z'], all_r[k].get('n', 0)) for k in never[:15])
                + (' and %d more' % (len(never) - 15) if len(never) > 15 else ''))
    else:
        out.append('  regions of %dx%d tiles visited: %d (the map\'s list of regions was not read)' % (REGION, REGION, len(regions)))
    places = world.get('places') or {}
    if places:
        kinds = {}
        for p in places.values():
            k = p.get('k') if p.get('kind') == 'mark' else p.get('kind')
            row = kinds.setdefault(k, [0, 0])
            row[0] += 1
            row[1] += 1 if p.get('reached') else 0
        out.append('  places tried %d, reached %d; by kind (tried / reached): %s' % (
            len(places), sum(1 for p in places.values() if p.get('reached')),
            ', '.join('%s %d/%d' % (k, v[0], v[1]) for k, v in sorted(kinds.items()))))
        never = [p for p in places.values() if not p.get('reached')]
        never.sort(key=lambda p: (-p.get('tried', 0), p.get('k', ''), p['x'], p['y']))
        for p in never[:20]:
            out.append('  never reached: %s %s (%d,%d,%d), %d tries: %s' % (p.get('k') or p.get('kind'), p.get('n') or '', p['x'], p['y'], p['z'],
                                                                           p.get('tried', 0), p.get('why') or '?'))
    fs = world.get('findings') or {}
    out.append('== Exploration findings (%d kinds)' % len(fs))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        pos = first.get('pos')
        out.append('%5dx %s; first: %s at %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?',
                                                     ','.join(str(v) for v in pos) if pos else '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            p = e.get('pos')
            out.append('        also at %s: %s' % (','.join(str(v) for v in p) if p else '?', e.get('detail') or ''))
    return out
