#!/usr/bin/env python3
"""How a tester bot fights like a good player (server/README.md "Bots fight like good players (O1053)").

The bot reads the fight from the helper's `!tester foes` (helper v77): the monsters in view (name, health percent, distance,
the resistances of the monster type, whether it hits the bot) and the bot's own conditions. Then, each beat:

  heal_mode     the heal ladder: 'emergency' (health at EMERGENCY_AT or falling fast under 50 %: the potion and the heal spell
                both, the attack held), 'dispel' (a condition a cure spell of the class takes off), 'routine' (under the bot's heal
                mark), else None
  order_spells  the rotation ordered by what each attack spell does to the monsters it hits: area spells count the monsters
                within their reach of the target, each hit worth 1 - resistance; a spell the target resists by RESIST_SKIP or more
                is left for the end (a person does not cast fire on a fire elemental)
  pick_target   a score for each foe (near, low health, on the bot), the current target held unless a much better one comes;
                the hold is shorter in a crowd (SWITCH_HOLD by the number of foes)
  lure_exit     the pack is more than the bot holds: more foes on it than LURE_MAX, or under LURE_HEALTH with LURE_MIN or more
  kite_step     a ranged class steps away from a foe at its side: back along its own trail first, else to the free neighbour
                farthest from the foes (never a dead end: a neighbour with at least two free tiles round it)
  refill_due    the round's supply check: potions under their minimum, free capacity under its minimum, or ROUND_MAX rounds
  hunt_score    0..100 of a hunt from experience an hour, deaths, kills an hour, potions a kill and time in a fight

Every number a person would tune is a constant here. The bot spends what it uses for real: potions, mana, runes.
Written for this project from scratch. Python 3 standard library.
"""
import os, re

EMERGENCY_AT = 35        # health percent: the potion and the heal together, nothing else this beat
FALLING_AT = 50          # health percent under which a fast fall is an emergency
RESIST_SKIP = 50         # resistance percent at which a spell goes to the end of the rotation
AREA_REACH = {'around': 1, 'circle': 3, 'wave': 3, 'beam': 5, 'square': 1, 'single': 0}
SWITCH_HOLD = ((1, 1.0), (3, 5.0), (6, 4.0), (10, 2.5), (10 ** 9, 1.5))   # (foes up to, seconds a target is held)
SWITCH_MARGIN = 1.5      # a new target needs this times the current one's score
LURE_MAX = 6             # foes on the bot at once
LURE_MIN, LURE_HEALTH = 3, 45
KITE_CLASSES = {'Ranger', 'Deadeye', 'Elementalist', 'Mystic', 'Illusionist', 'Necromancer', 'Lich', 'Bone Lord'}
TRAIL = 12               # own positions kept for the backtrack
MIN_POTIONS = {'health': 5, 'mana': 10}
MIN_CAP = 50             # ounces of free capacity
ROUND_MAX = 50
CURE_NAME = re.compile(r'purif|cleans|divine ward', re.I)
CURABLE = {'poison', 'fire', 'energy', 'bleeding', 'freezing', 'dazzled', 'cursed', 'drown'}
ELEMENT_KEY = re.compile(r'(\w+)Percent="(-?\d+)"')
BOSS_MECHANICS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'boss_mechanics_config.lua')


def boss_adds(path=BOSS_MECHANICS):
    """the shown names of the adds and totems of every boss profile (boss_mechanics_config.lua: an add's `name`, a channel's
    `totemName`): they shield, empower, heal or channel, so a person kills them before the boss"""
    try:
        text = open(path, encoding='utf-8').read()
    except OSError:
        return frozenset()
    names = set(re.findall(r'totemName\s*=\s*"([^"]+)"', text))
    names.update(re.findall(r'\btype\s*=\s*WARD,\s*name\s*=\s*"([^"]+)"', text))
    return frozenset(names)


BOSS_ADDS = boss_adds()
ADD_FAR = 5              # tiles: a boss add held farther than this gives way to a nearer one

NEIGH8 = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


# ------------------------------------------------------------------------------------------------ data
def load_spell_data(path):
    """{words: dict(element, shape, size)} of the client's game_chaosspells/spelldata.lua"""
    out = {}
    if not path or not os.path.isfile(path):
        return out
    for line in open(path, encoding='utf-8'):
        w = re.search(r'words = "([^"]+)"', line)
        if not w:
            continue
        e = re.search(r'element = "(\w+)"', line)
        sh = re.search(r'areaShape = "(\w+)"', line)
        sz = re.search(r'areaSize = (\d+)', line)
        out[w.group(1)] = dict(element=e.group(1) if e else 'physical', shape=sh.group(1) if sh else 'single',
                               size=int(sz.group(1)) if sz else None)
    return out


def load_resists(dirs):
    """{monster name lowercased: {element: percent}} of the monster XML files under dirs (the bestiary a person reads)"""
    out = {}
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                if not f.endswith('.xml'):
                    continue
                try:
                    text = open(os.path.join(root, f), encoding='latin-1').read()
                except OSError:
                    continue
                m = re.search(r'<monster\s+name="([^"]+)"', text)
                if not m:
                    continue
                block = re.search(r'<elements>(.*?)</elements>', text, re.S)
                res = {k.lower(): int(v) for k, v in ELEMENT_KEY.findall(block.group(1))} if block else {}
                out[m.group(1).lower()] = {k: v for k, v in res.items() if v}
    return out


def foe_resists(foe, book=None):
    """a foe's resistances: the helper's answer, else the book by name"""
    r = foe.get('res') if isinstance(foe, dict) else None
    if r:
        return r
    return (book or {}).get(str(foe.get('name') or '').lower(), {}) if isinstance(foe, dict) else {}


# ------------------------------------------------------------------------------------------------ heals
def heal_mode(health, heal_at, conds=(), cure=None, falling=False):
    """'emergency' | 'dispel' | 'routine' | None (heal_at: the bot's (spell mark, potion mark))"""
    if health is None:
        return None
    if health <= EMERGENCY_AT or (falling and health < FALLING_AT):
        return 'emergency'
    if cure and CURABLE & set(conds or ()):
        return 'dispel'
    if health < heal_at[0]:
        return 'routine'
    return None


def cure_spell(spells, level=None):
    """the class's spell that takes conditions off (by its name), or None"""
    for s in spells or ():
        if CURE_NAME.search(str(s.get('name') or '')) and not s.get('needlearn') and (level is None or s.get('level', 0) <= level):
            return s
    return None


# ------------------------------------------------------------------------------------------------ attacks
def reach_of(info):
    if not info:
        return 0
    base = AREA_REACH.get(info.get('shape') or 'single', 1)
    return info['size'] if info.get('size') is not None and info.get('shape') != 'single' else base


AREA_OWN = {'kah grund krak': 2}   # words -> tiles round the caster its script reaches (ground_slam.lua, AREA_CIRCLE2X2); the client's table says 1


def in_reach(rotation, data, foes):
    """O1300: a melee class's rotation without the spells round itself that would hit nobody: no monster it can see stands in their reach. The
    Warrior of 2026-12-29 cast ten a minute among archers four tiles off, at 0 damage. `foes` None (no fresh look): as it is"""
    if foes is None:
        return list(rotation)
    near = min([f.get('dist', 99) for f in foes if not f.get('unseen')], default=99)

    def hits(s):
        info = data.get(s['words']) or {}
        return s.get('group') != 'attack' or info.get('shape') != 'around' or near <= (AREA_OWN.get(s['words']) or reach_of(info))
    return [s for s in rotation if hits(s)]


def spell_value(spell, info, foes, target, book=None):
    """what one cast does: the hits it lands, each worth 1 - resistance / 100 (a weak spot counts more)"""
    if target is None:
        return 1.0
    el = (info or {}).get('element', 'physical')
    reach = reach_of(info)
    tpos = (target['x'], target['y'])
    hit = [f for f in foes if f is target or (reach and cheb((f['x'], f['y']), tpos) <= reach)] if reach else [target]
    return sum(max(0.0, 1.0 - foe_resists(f, book).get(el, 0) / 100.0) for f in hit)


def order_spells(rotation, data, foes, target, book=None):
    """the rotation: supports first as before, then attacks by value (a resisted spell at the end, the old order breaks ties)"""
    if not foes or target is None:
        return list(rotation)
    sup = [s for s in rotation if s.get('group') != 'attack']
    att = [s for s in rotation if s.get('group') == 'attack']

    def key(ix):
        i, s = ix
        info = data.get(s['words'])
        res = foe_resists(target, book).get((info or {}).get('element', 'physical'), 0)
        return (res >= RESIST_SKIP, -round(spell_value(s, info, foes, target, book), 3), i)
    return sup + [s for _, s in sorted(enumerate(att), key=key)]


def hold_for(n):
    for upto, sec in SWITCH_HOLD:
        if n <= upto:
            return sec
    return SWITCH_HOLD[-1][1]


def foe_score(f):
    """a foe worth hitting: near, low health, hitting the bot"""
    return (8 - min(8, f.get('dist', 8))) + (100 - f.get('hp', 100)) / 20.0 + (4 if f.get('onMe') else 0)


class Targeting:
    """the bot's own target choice with a hold: no zigzag between two foes, a kill finished"""

    def __init__(self):
        self.cur, self.since = None, None

    def pick(self, foes, now, first=()):
        """`first`: names that come before every other foe (a boss's adds and totems), the nearest of them, held while it lives"""
        if not foes:
            self.cur = None
            return None
        cur = next((f for f in foes if f.get('id') == self.cur), None)
        prio = [f for f in foes if f.get('name') in first]
        if prio:
            best = min(prio, key=lambda f: (f.get('dist', 8), f.get('id', 0)))
            # held while it lives, unless it is far (ADD_FAR) and another add is nearer: a person breaks the one beside him
            if cur in prio and (cur.get('dist', 8) <= ADD_FAR or best.get('dist', 8) >= cur.get('dist', 8)):
                return cur
            self.cur, self.since = best.get('id'), now
            return best
        best = max(foes, key=lambda f: (foe_score(f), -f.get('id', 0)))
        if cur is None:
            self.cur, self.since = best.get('id'), now
            return best
        if best is not cur and now - self.since >= hold_for(len(foes)) and foe_score(best) > SWITCH_MARGIN * foe_score(cur):
            self.cur, self.since = best.get('id'), now
            return best
        return cur


# ------------------------------------------------------------------------------------------------ the pack
def lure_exit(foes, health):
    """the reason to leave the pack, or None"""
    on = sum(1 for f in foes or () if f.get('onMe'))
    if on > LURE_MAX:
        return 'pack of %d' % on
    if health is not None and health < LURE_HEALTH and on >= LURE_MIN:
        return '%d on it at %d %% health' % (on, health)
    return None


def kite_step(pos, foes, free, trail=(), keep=2):
    """(dx, dy) away from the foes, or None. free(x, y) -> True when the bot may step there"""
    near = [f for f in foes or () if cheb(pos, (f['x'], f['y'])) < keep]
    if not near:
        return None

    def gap(p):
        return min(cheb(p, (f['x'], f['y'])) for f in foes)

    def open_round(p):
        return sum(1 for dx, dy in NEIGH8 if free(p[0] + dx, p[1] + dy))
    for t in reversed(list(trail)):
        t = tuple(t[:2])
        if cheb(t, pos) == 1 and free(*t) and gap(t) > gap(pos):
            return (t[0] - pos[0], t[1] - pos[1])
    best = None
    for dx, dy in NEIGH8:
        p = (pos[0] + dx, pos[1] + dy)
        if not free(*p) or open_round(p) < 2:
            continue
        k = (gap(p), open_round(p))
        if k > (gap(pos), 0) and (best is None or k > best[0]):
            best = (k, (dx, dy))
    return best[1] if best else None


def push_trail(trail, pos):
    if not trail or tuple(trail[-1]) != tuple(pos):
        trail.append(tuple(pos))
        del trail[:-TRAIL]
    return trail


# ------------------------------------------------------------------------------------------------ rounds
def refill_due(potions, cap, rounds, mins=None, min_cap=MIN_CAP, max_rounds=ROUND_MAX):
    """the reason to go to town after a round, or None (potions: {'health': n, 'mana': n}; cap: free ounces or None)"""
    mins = mins or MIN_POTIONS
    for k, n in mins.items():
        if k in (potions or {}) and potions[k] is not None and potions[k] < n:
            return '%s potions %d under %d' % (k, potions[k], n)
    if cap is not None and cap < min_cap:
        return 'capacity %d under %d' % (cap, min_cap)
    if rounds >= max_rounds:
        return '%d rounds' % rounds
    return None


def hunt_score(xp_h, ref_xp_h, deaths_h, kills_h, potions_per_kill, uptime):
    """0..100: experience 35, staying alive 25, kills 20, supplies 10, time in a fight 10"""
    xp = min(1.0, xp_h / ref_xp_h) if ref_xp_h else 0.0
    live = max(0.0, 1.0 - deaths_h)
    kills = min(1.0, kills_h / 300.0)
    sup = max(0.0, 1.0 - potions_per_kill / 3.0)
    return round(35 * xp + 25 * live + 20 * kills + 10 * sup + 10 * max(0.0, min(1.0, uptime)))
