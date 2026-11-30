#!/usr/bin/env python3
"""Tester bots that craft and use professions (O810, server/README.md "Bots craft and use professions (O810)"; tests: tester_craft_test.py).

The owner (2026-11-30): "Faça os bots usarem crafting e profissões." Before this only the system checks played a profession or the bench, once
each (tester_checks.py craft_found, gather_walk, flay_walk, angle_walk, chore_trade, chore_salvage, chore_gamble, O653-O657). In the walking
run (O803) a bot now lives with them as a person does: it takes one or two professions by its personality, gathers at its hunt or at a
gathering ground of its tier near it, sells or keeps the materials, crafts at the base crafting tables what it can use or sell, spends its
orbs and gems on its own pieces, salvages the rolled pieces it will not wear, gambles now and then, fuses three plain copies and trades orbs
at the Orb Exchange when the price is fair, all inside a gold budget. This file holds the pure parts; the packets, the walks and the reused
check functions stay in testers.py (TesterBot.do_craft).

  * read_professions(), read_fusion_allow(): the numbers of the server's files (professions_config.lua: professions, tiers, materials,
    gathering grounds, refining recipes, the broker's tools; item_fusion_config.lua: the fusion allowlist), with the stock numbers named in
    the report when a file is missing
  * pick_professions(): one or two professions by the personality (tester_explore.personality), seeded by the bot's index
  * spot_pick(): where it gathers: its hunt (every hunt of the hall has nodes, water and corpses) or a gathering ground of its tier near it
  * needs(): the score of the `craft` need the act loop adds to tester_explore.needs; next_step(): what the craft visit does
  * Budget: the gold a bot may spend on crafting and on the Gambler in a session (a share of its gold, capped by its level)
  * can_craft(), recipe_pick(), join_fetch(): the base crafting tables (extended opcode 91): a recipe it can make and use or sell
  * orb_plan(): the orb a person spends next on a piece of its own (a normal piece gets a rarity, a piece with room a modifier, a piece of low
    tier modifiers a reroll, a piece below Legendary a step up, then quality and sockets), at most ORBS_PER_PIECE per piece
  * fusion_pick(): three plain copies of a listed item (never a unique, set, locked or rolled copy)
  * exchange_plan(): an orb it holds more of than it needs, sold for gold when the bid is within FAIR of the last price
  * the finding rules: craft_findings(), orb_findings(), fusion_findings(), gamble_findings(), gather_note(), skill_finding(), text_finding()
  * new_stats(), report_lines(): the section "Crafting and professions (O810)"

Standard library only.
"""
import json
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')
PROF_FILE = os.path.join(CHAOS, 'professions_config.lua')
FUSION_FILE = os.path.join(CHAOS, 'item_fusion_config.lua')

# ------------------------------------------------------------------------------------------------ numbers
PROFESSIONS = ('delving', 'wortcunning', 'flaying', 'angling')
TOOL_IDS = {'delving': 2553, 'wortcunning': 2405, 'flaying': 5908, 'angling': 2580}   # the broker's tool of each (professions_config.lua tools)
CHECK_OF = {'delving': 'gather_walk', 'wortcunning': 'gather_walk', 'flaying': 'flay_walk', 'angling': 'angle_walk'}   # tester_checks.py
# the professions a personality takes first (weights) and its chance of a second one: traders and explorers take two more often
PREFS = {'explorer': {'delving': 3, 'wortcunning': 3, 'angling': 1, 'flaying': 1},
         'trader': {'wortcunning': 3, 'delving': 2, 'angling': 2, 'flaying': 1},
         'hunter': {'flaying': 4, 'delving': 1, 'wortcunning': 1, 'angling': 1},
         'social': {'angling': 3, 'wortcunning': 2, 'delving': 1, 'flaying': 1}}
TWO_CHANCE = {'explorer': 0.75, 'trader': 0.8, 'hunter': 0.25, 'social': 0.35}
COOLDOWN = 180.0         # seconds between two craft visits of one bot at least (a person crafts now and then, it hunts most of the time)
AREA_NEAR = 60           # tiles on the same floor: a gathering ground this near is worth the walk; else the bot gathers at its hunt
SELL_AT = 12             # gathered materials held before the bot sells to the Material Broker (fewer are kept for the refining recipes)
GOLD_SHARE = 0.25        # of the gold a bot holds when its session starts: what crafting may spend
GOLD_PER_LEVEL = 60      # crafting gold at most: level x this + GOLD_BASE
GOLD_BASE = 2000
GAMBLE_SHARE = 0.10      # of the gold: what the Gambler may take in a session
GAMBLE_EVERY = 900.0     # seconds between two purchases at the Gambler at least
ORBS_PER_PIECE = 4       # orbs a bot spends on one piece in a visit at most
ORBS_PER_SESSION = 16    # and in a session
LOW_TIER = 2             # modifiers of this tier or lower (T1 lowest .. T8) are bad: a piece whose modifiers average at most this is rerolled
LEGENDARY = 5            # the rarity rank an Orb of Fate does not go past for a bot (a person keeps a Legendary)
FUSE_COPIES = 3
FAIR = 0.15              # a bid this close to the last trade price (or better) is fair
EXCHANGE_MIN_GOLD = 1000  # the Orb Exchange's smallest gold leg (orbexchange_config.lua min.gold)
EMPTY_TRIES = 6          # uses of a tool at one spot with nothing gathered before it is a finding
FINDING_EXAMPLES = 3
BASE_CRAFT_OPCODE = 91   # the base crafting tables (server/README.md "Base crafting script": no Chaos opcode, the base protocol)
FUSION_OPCODE = 67       # the base item fusion
# the category of each refining book; the bot's materials go to these tables
BOOK_OF = {'delving': 'mining', 'wortcunning': 'herbalist', 'flaying': 'armorsmith', 'angling': 'herbalist'}
USE_WORDS = (('potion', 2.0), ('rune', 2.0), ('flask', 1.5), ('elixir', 1.5))   # a craft the bot uses (its kind of product)
# the refusals of the base crafting tables that are no fault: the bot's bag, its capacity, its own pace, an unlock it did not know
EXPECTED_REFUSALS = re.compile(r'capacity|free space|enough space|already crafting|wait a moment|unlocked|move|too far|table', re.I)
AWAY_STEPS = ('sell', 'refine', 'gems', 'salvage', 'gamble')   # steps that walk to a table or an NPC: the bot walks back to its hunt after
STEPS = ('gather', 'sell', 'refine', 'orbs', 'gems', 'salvage', 'gamble', 'fuse', 'exchange')
TEXT_BAD = re.compile(r'(?<![A-Za-z])nil(?![A-Za-z])|%[sdif]|\{[a-z_]+\}')

STOCK = {
    'min_level': 20,
    'tiers': [{'prof': 1, 'char': 8, 'price': 20}, {'prof': 20, 'char': 40, 'price': 75}, {'prof': 40, 'char': 100, 'price': 160},
              {'prof': 60, 'char': 250, 'price': 540}, {'prof': 80, 'char': 500, 'price': 870}],
    'materials': {}, 'areas': [], 'refine': [], 'tools': {2553: 50, 2405: 20, 5908: 600, 2580: 150},
}


# ------------------------------------------------------------------------------------------------ the server's numbers
def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def read_professions(path=PROF_FILE):
    """{min_level, tiers [{prof, char, price}], materials {id: {prof, tier, name}}, areas [{key, name, tier, pos, fishing, nodes}], refine
    [{prof, tier, book, ins, out, count, level, cost}], tools {id: price}, source} of professions_config.lua; the stock numbers when the file
    is missing (named in `source`)"""
    try:
        s = _read(path)
    except OSError:
        out = json.loads(json.dumps(STOCK))
        out['tools'] = {int(k): v for k, v in out['tools'].items()}
        out['source'] = 'the stock numbers (professions_config.lua not found)'
        return out
    out = {'source': os.path.basename(path)}
    m = re.search(r'C\.minLevel\s*=\s*(\d+)', s)
    out['min_level'] = int(m.group(1)) if m else STOCK['min_level']
    out['tiers'] = [{'prof': int(a), 'char': int(b), 'price': int(c)}
                    for a, b, c in re.findall(r'\{profLevel = (\d+), charLevel = (\d+), price = (\d+)', s)] or list(STOCK['tiers'])
    out['materials'] = {int(i): {'prof': p, 'tier': int(t), 'name': n}
                        for i, p, t, n in re.findall(r'\bm\((\d+), "(\w+)", (\d+), \d+, "([^"]+)"', s)}
    areas = []
    for key, name, tier, x, y, z, nodes, rest in re.findall(
            r'\{key = "(\w+)", name = "([^"]+)", tier = (\d+), center = \{x = (\d+), y = (\d+), z = (\d+)\}, r = \d+,\s*'
            r'nodes = \{([^}]*)\}([^\n]*)', s):
        areas.append({'key': key, 'name': name, 'tier': int(tier), 'pos': (int(x), int(y), int(z)), 'fishing': 'fishing = true' in rest,
                      'nodes': {k: int(v) for k, v in re.findall(r'(\w+) = (\d+)', nodes)}})
    out['areas'] = areas
    out['refine'] = [{'prof': p, 'tier': int(t), 'book': b, 'ins': int(i), 'out': int(o), 'count': int(c), 'level': int(lv), 'cost': int(g)}
                     for p, t, b, i, o, c, lv, g in re.findall(r'refine\("(\w+)", (\d+), "(\w+)", (\d+), (\d+), (\d+), (\d+), (\d+)\)', s)]
    m = re.search(r'tools = \{((?:\{id = \d+, price = \d+\},?\s*)+)\}', s)
    out['tools'] = {int(i): int(p) for i, p in re.findall(r'\{id = (\d+), price = (\d+)\}', m.group(1))} if m else dict(STOCK['tools'])
    return out


def read_fusion_allow(path=FUSION_FILE):
    """the client ids the item fusion takes (item_fusion_config.lua clientIds); an empty set when the file is missing (nothing fuses)"""
    try:
        s = _read(path)
    except OSError:
        return set()
    return {int(i) for i in re.findall(r'\[(\d+)\] = true', s)}


def char_tier(level, book):
    """the highest material tier a character of `level` may gather (1 at least)"""
    t = 1
    for i, row in enumerate(book.get('tiers') or STOCK['tiers']):
        if int(level or 0) >= row['char']:
            t = i + 1
    return t


def prof_tier(plevel, book):
    """the highest tier a profession of level `plevel` opens"""
    t = 1
    for i, row in enumerate(book.get('tiers') or STOCK['tiers']):
        if int(plevel or 0) >= row['prof']:
            t = i + 1
    return t


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


# ------------------------------------------------------------------------------------------------ who takes what
def pick_professions(persona, index):
    """one or two professions (keys) for the bot of `index` with `persona` (tester_explore.personality): the main personality's weights,
    a second one with its chance. Seeded: the same bot takes the same ones every run"""
    rng = random.Random(104729 * (int(index) + 1))
    main = (persona or {}).get('main') or 'hunter'
    w = dict(PREFS.get(main) or PREFS['hunter'])
    out = []
    n = 2 if rng.random() < TWO_CHANCE.get(main, 0.3) else 1
    while len(out) < n and w:
        total = sum(w.values())
        r = rng.random() * total
        for k in sorted(w):
            r -= w[k]
            if r < 0:
                out.append(k)
                del w[k]
                break
    return out


def spot_pick(prof, level, book, here, rng, explorer=0.25):
    """where the bot gathers `prof` now: {'kind': 'hunt'} (its hunt: hall hunts have nodes, water and its own corpses) or {'kind': 'area', key,
    name, tier, pos} (a gathering ground of professions_config.lua `areas` of a tier it may gather, on its floor within AREA_NEAR tiles).
    Flaying is at the hunt (its own kills); an explorer walks to a ground more often"""
    if prof == 'flaying' or not here:
        return {'kind': 'hunt', 'key': 'hunt', 'why': 'corpses of its own kills' if prof == 'flaying' else 'at its hunt'}
    ct = char_tier(level, book)
    rows = []
    for a in book.get('areas') or []:
        if a['tier'] > ct or a['pos'][2] != here[2] or cheb(a['pos'], here) > AREA_NEAR:
            continue
        if (prof == 'angling' and a.get('fishing')) or (a.get('nodes') or {}).get(prof):
            rows.append(a)
    rows.sort(key=lambda a: (-a['tier'], cheb(a['pos'], here), a['key']))
    if rows and rng.random() < 0.35 + 0.5 * float(explorer):
        a = rows[0] if len(rows) == 1 or rng.random() < 0.7 else rows[1]
        return {'kind': 'area', 'key': a['key'], 'name': a['name'], 'tier': a['tier'], 'pos': list(a['pos']),
                'why': '%s, a tier %d ground %d tiles away' % (a['name'], a['tier'], cheb(a['pos'], here))}
    return {'kind': 'hunt', 'key': 'hunt', 'why': 'at its hunt (its nodes and water)'}


# ------------------------------------------------------------------------------------------------ the need and the step
def needs(state, persona):
    """{'craft': (score, why)} added to tester_explore.needs. state: level, min_level, busy (a check or a party check holds the bot), party
    (in a party), since (seconds since the last craft visit, None: never), held (gathered materials), orbs, gems, junk (rolled pieces it will
    not wear), plain (a fusion is possible), resting, gold. Nothing under the professions' level, while busy or resting"""
    s = dict(state or {})
    if s.get('busy') or s.get('resting') or int(s.get('level') or 0) < int(s.get('min_level') or STOCK['min_level']):
        return {}
    since = s.get('since')
    if since is not None and float(since) < COOLDOWN:
        return {}
    m = (persona or {}).get('mix') or {}
    craft = 0.5 * (float(m.get('trader', 0.25)) + float(m.get('explorer', 0.25)))
    score = 5.0 + 40.0 * craft + (12.0 if since is None else min(12.0, float(since) / 60.0))
    parts = ['trader and explorer share %d %%' % round(100 * craft)]
    held, orbs, junk = int(s.get('held') or 0), int(s.get('orbs') or 0), int(s.get('junk') or 0)
    if held >= SELL_AT:
        score += 18.0
        parts.append('%d gathered materials to sell or refine' % held)
    if orbs:
        score += min(12.0, 3.0 * orbs)
        parts.append('%d orbs to spend' % orbs)
    if junk:
        score += min(10.0, 4.0 * junk)
        parts.append('%d rolled pieces it will not wear' % junk)
    if s.get('plain'):
        score += 6.0
        parts.append('three plain copies to fuse')
    if s.get('party'):
        score *= 0.4
        parts.append('in a party: later')
    return {'craft': (round(score, 2), 'crafting and professions: ' + ', '.join(parts))}


def next_step(f, rng, persona=None):
    """(step, why) of a craft visit from the facts f: profs (its professions), held (gathered materials), refine_ok (a refining recipe it can
    make), orbs, gems, runes, junk, plain, gold, budget (crafting gold left), gamble_left, gamble_due, extra_orbs (orbs beyond its plan), done
    ({step: times this session}). The needs first (a full bag of materials, orbs, junk), then a weighted pick of the rest"""
    done = f.get('done') or {}
    held = int(f.get('held') or 0)
    if held >= 2 * SELL_AT or (held >= SELL_AT and not f.get('refine_ok')):
        return 'sell', '%d gathered materials: to the Material Broker' % held
    if held and f.get('refine_ok') and int(f.get('budget') or 0) > 0:
        return 'refine', 'a refining recipe takes its %d materials' % held
    if int(f.get('orbs') or 0) and done.get('orbs', 0) < 2:
        return 'orbs', '%d orbs: on its own pieces' % int(f['orbs'])
    if int(f.get('junk') or 0) and done.get('salvage', 0) < 3:
        return 'salvage', '%d rolled pieces it will not wear: salvage' % int(f['junk'])
    w = {}
    if f.get('profs'):
        w['gather'] = 6.0 + 6.0 * float(((persona or {}).get('mix') or {}).get('explorer', 0.25))
    if int(f.get('gems') or 0) or int(f.get('runes') or 0):
        w['gems'] = 3.0
    if f.get('plain'):
        w['fuse'] = 2.5
    if int(f.get('extra_orbs') or 0) and done.get('exchange', 0) < 2:
        w['exchange'] = 1.5 + 3.0 * float(((persona or {}).get('mix') or {}).get('trader', 0.25))
    if f.get('gamble_due') and int(f.get('gamble_left') or 0) > 0:
        w['gamble'] = 1.5
    if not w:
        return None, 'nothing to craft, gather or spend'
    total = sum(w.values())
    r = rng.random() * total
    for k in sorted(w):
        r -= w[k]
        if r < 0:
            return k, 'picked by weight (%s)' % ', '.join('%s %.1f' % (x, w[x]) for x in sorted(w))
    k = sorted(w)[-1]
    return k, 'picked by weight'


class Budget:
    """the gold a bot may spend in a session: crafting (recipes, tools, the exchange's fees) GOLD_SHARE of its gold up to level x
    GOLD_PER_LEVEL + GOLD_BASE, the Gambler GAMBLE_SHARE of it; spend() refuses what goes past"""

    def __init__(self, level, gold):
        gold = max(0, int(gold or 0))
        self.craft = int(min(gold * GOLD_SHARE, int(level or 1) * GOLD_PER_LEVEL + GOLD_BASE))
        self.gamble = int(gold * GAMBLE_SHARE)
        self.spent = {'craft': 0, 'gamble': 0}
        self.orbs = 0

    def left(self, kind):
        return max(0, getattr(self, kind) - self.spent[kind])

    def can(self, kind, amount):
        return int(amount or 0) <= self.left(kind)

    def spend(self, kind, amount):
        amount = max(0, int(amount or 0))
        if not self.can(kind, amount):
            return False
        self.spent[kind] += amount
        return True


# ------------------------------------------------------------------------------------------------ the base crafting tables
def join_all(msgs):
    """every `fetch` page of the base crafting tables in their messages, in the order they came: the 512-byte `chunkedFetch` pieces of each
    msgID joined when all came (a page sent twice counts once, the newer), and plain `fetch` messages. -> ([data dict], broken: the first
    joined text that was not JSON, or None)"""
    pages, parts, broken = [], {}, None
    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        if m.get('action') == 'fetch' and isinstance(m.get('data'), dict):
            pages.append(m['data'])
        c = m.get('chunkData') if m.get('action') == 'chunkedFetch' else None
        if not (isinstance(c, dict) and c.get('msgID') is not None):
            continue
        row = parts.setdefault(str(c['msgID']), {'count': int(c.get('count') or 0), 'got': {}})
        if int(c.get('index') or 0) == 1:
            row['got'] = {}   # the page again (after a craft): its pieces start over
        row['count'] = int(c.get('count') or 0)
        row['got'][int(c.get('index') or 0)] = str(c.get('payload') or '')
        if row['count'] and len(row['got']) == row['count']:
            text = ''.join(row['got'].get(i, '') for i in range(1, row['count'] + 1))
            row['got'] = {}
            try:
                msg = json.loads(text)
            except ValueError:
                broken = broken or text[:120]
                continue
            d = msg.get('data') if isinstance(msg, dict) else None
            if isinstance(d, dict):
                pages.append(d)
    return pages, broken


def join_fetch(msgs):
    """the newest `fetch` page in the messages: (data dict or None, broken text or None)"""
    pages, broken = join_all(msgs)
    return (pages[-1] if pages else None), broken


def crafts_of(pages):
    """the recipe rows of every page, each index once (the newest row wins)"""
    rows = {}
    for p in pages or []:
        for c in p.get('crafts') or []:
            if isinstance(c, dict) and c.get('index') is not None:
                rows[int(c['index'])] = c
    return [rows[i] for i in sorted(rows)]


def unlocked(c):
    return int(c.get('storage') or 0) <= 0 or int(c.get('playerStorage') or -1) == 1


def can_craft(c, skill, money):
    """(True, '') when the recipe row of `fetch` can be made now: unlocked, the skill, the gold, every material; else (False, why)"""
    if not unlocked(c):
        return False, 'locked'
    if skill is not None and int(c.get('level') or 0) > int(skill):
        return False, 'skill %s of %s' % (skill, c.get('level'))
    if int(c.get('cost') or 0) > int(money or 0):
        return False, 'gold %s of %s' % (money, c.get('cost'))
    for m in c.get('materials') or []:
        if int(m.get('player') or 0) < int(m.get('count') or 0):
            return False, 'material %s %s of %s' % (m.get('id'), m.get('player'), m.get('count'))
    return True, ''


def use_of(c, materials):
    """how much a bot wants a recipe's product: a refining recipe of its own gathered materials 3, a potion or a rune 2, else 1"""
    if any(int(m.get('id') or 0) in materials for m in c.get('materials') or []):
        return 3.0
    name = str(c.get('name') or '').lower()
    for word, v in USE_WORDS:
        if word in name:
            return v
    return 1.0


def recipe_pick(crafts, skill, money, budget_left, materials, rng=None):
    """the recipe to make: one it can make now (can_craft) whose gold fits the budget, the most useful first (use_of), then the cheapest;
    ties by the seeded rng. -> the row or None"""
    rows = []
    for c in crafts or []:
        ok, _ = can_craft(c, skill, money)
        if ok and int(c.get('cost') or 0) <= int(budget_left or 0):
            rows.append((-use_of(c, materials), int(c.get('cost') or 0), (rng or random).random(), int(c.get('index') or 0), c))
    rows.sort(key=lambda r: r[:4])
    return rows[0][4] if rows else None


def held_of(crafts, mid):
    for c in crafts or []:
        for m in c.get('materials') or []:
            if int(m.get('id') or 0) == mid:
                return int(m.get('player') or 0)
    return None


def craft_findings(recipe, replies, before, after, prod0, prod1, skill, money):
    """(outcome, [(finding kind, detail)]) of one craft. recipe: the row of `fetch` asked for (its materials' `player` before), replies: the
    window's messages after the request, before / after: the crafts of the page before and after (after: the page the server sends after a
    craft), prod0 / prod1: the product's count before and after (`!tester craft count`). outcome: 'ok', 'refused' (a refusal that is no
    fault), 'unread' (nothing to judge) or 'fault'"""
    out = []
    kinds = [(m.get('action'), (m.get('data') or {}) if isinstance(m.get('data'), dict) else {}) for m in replies or [] if isinstance(m, dict)]
    ok = any(a == 'craft' and d.get('success') for a, d in kinds) or any(a == 'message' and d.get('kind') == 'ok' for a, d in kinds)
    refusals = [str(d.get('text') or '') for a, d in kinds if a == 'message' and d.get('kind') == 'error']
    name = recipe.get('name') or recipe.get('id')
    if refusals and not ok:
        text = refusals[0]
        could, why = can_craft(recipe, skill, money)
        if could and not EXPECTED_REFUSALS.search(text):
            out.append(('a recipe refused with materials, skill and gold enough', '%s: %s' % (name, text[:80])))
            return 'fault', out
        return 'refused', out
    if not ok:
        return 'unread', [('a crafting window did not answer', 'no answer to the craft of %s' % name)] if not kinds else []
    taken = []
    for m in recipe.get('materials') or []:
        b, a = int(m.get('player') or 0), held_of(after, int(m.get('id') or 0))
        if a is not None:
            taken.append(b - a)
            if b - a < int(m.get('count') or 0):
                out.append(('materials not taken by a craft', '%s: %s of material %s gone, the recipe takes %s' % (name, b - a, m.get('id'), m.get('count'))))
    if prod0 is not None and prod1 is not None:
        got = int(prod1) - int(prod0)
        want = int(recipe.get('count') or 1)
        if got <= 0 and taken and all(t > 0 for t in taken):
            out.append(('materials taken but no product', '%s: the materials went and the bag holds %s of item %s as before' % (name, prod1, recipe.get('id'))))
        elif got > want:
            out.append(('an item duplicated in a craft', '%s: %d made, the recipe makes %d' % (name, got, want)))
    return ('fault' if out else 'ok'), out


# ------------------------------------------------------------------------------------------------ orbs on its own pieces
def mods_tier(st):
    tiers = [int(m.get('tier') or 0) for m in (st or {}).get('mods') or [] if isinstance(m, dict) and not m.get('bound') and not m.get('implicit')]
    return (sum(tiers) / float(len(tiers))) if tiers else None


def orb_plan(st, counts, used_on_piece=0, budget=None):
    """(orb key, label, why) a person spends next on the bench's piece `st` (crafting.lua `select` item) from the orbs it holds (`counts`), or
    None. A unique, a ruined or a corrupted piece gets nothing; at most ORBS_PER_PIECE on a piece and ORBS_PER_SESSION in the session
    (budget.orbs). The order: a rarity for a normal piece (Gilding, else Awakening), a modifier on a piece with room (Grafting), a reroll of a
    piece whose modifiers are all of low tier (Upheaval), a step of rarity below Legendary with no bound modifier (Fate), quality (Whetstone),
    a socket (Sockets)"""
    if not isinstance(st, dict) or st.get('unique') or st.get('corrupted') or st.get('ruined') or st.get('kind') == 'riftkey':
        return None
    if used_on_piece >= ORBS_PER_PIECE or (budget is not None and budget.orbs >= ORBS_PER_SESSION):
        return None
    counts = counts if isinstance(counts, dict) else {}
    have = lambda k: int(counts.get(k) or 0) > 0   # noqa: E731
    rarity = int(st.get('rarity') or 0)
    mods = [m for m in st.get('mods') or [] if isinstance(m, dict) and not m.get('implicit')]
    room = int(st.get('maxMods') or 0)
    if rarity == 0:
        if have('alchemy'):
            return 'alchemy', 'Orb of Gilding', 'a normal piece: a rarity'
        if have('transmutation'):
            return 'transmutation', 'Orb of Awakening', 'a normal piece: a rarity'
        return None
    if len(mods) < room and have('exalted'):
        return 'exalted', 'Orb of Grafting', 'room for a modifier (%d of %d)' % (len(mods), room)
    t = mods_tier(st)
    if t is not None and t <= LOW_TIER and len(mods) >= 2 and have('chaos'):
        return 'chaos', 'Orb of Upheaval', 'its modifiers are of low tier (T%.1f): a reroll' % t
    if rarity < LEGENDARY and not any(m.get('bound') for m in mods) and have('divine'):
        return 'divine', 'Orb of Fate', 'rarity %d: one step up' % rarity
    if int(st.get('quality') or 0) < int(st.get('qualityCap') or 0) and have('whetstone'):
        return 'whetstone', 'Whetstone', 'quality %s of %s' % (st.get('quality'), st.get('qualityCap'))
    socks = st.get('sockets') if isinstance(st.get('sockets'), dict) else {}
    if int(socks.get('count') or 0) < int(socks.get('max') or 0) and have('sockets'):
        return 'sockets', 'Orb of Sockets', 'sockets %s of %s' % (socks.get('count'), socks.get('max'))
    return None


def orb_findings(label, res, tip0, tip1, other0, other1, held0, held1, problems=()):
    """[(kind, detail)] of one orb: res the window's result, tip0 / tip1 the piece's tooltip before and after, other0 / other1 the tooltip of
    another piece of the bag before and after (None: none looked at), held0 / held1 the count of that orb, problems tester_checks.orb_problems"""
    out = []
    if not isinstance(res, dict) or not res.get('ok'):
        return out
    if tip0 is not None and tip1 is not None and tip0 == tip1 and label != 'Orb of Sockets':
        out.append(('an orb that does nothing', '%s was accepted and the piece is as before' % label))
    if other0 is not None and other1 is not None and other0 != other1:
        out.append(('an orb that changed the wrong item', '%s changed another piece of the bag' % label))
    if held0 is not None and held1 is not None and int(held1) != int(held0) - 1:
        out.append(('an orb not counted off' if int(held1) >= int(held0) else 'orbs lost in a craft',
                    '%s: %s held before, %s after one was used' % (label, held0, held1)))
    for p in problems or ():
        out.append(('an orb did not do what its text says', '%s: %s' % (label, p)))
    return out


# ------------------------------------------------------------------------------------------------ fusion, the Gambler, the exchange
def plain(item, pieces_by_path=None):
    """a bench item ({path, id, clientId, rarity, unique, locked, ...}) that the fusion may take: no rarity, not unique, not locked, not a
    set piece (the `!tester found` row of its path names the set)"""
    if not isinstance(item, dict) or item.get('unique') or item.get('locked') or int(item.get('rarity') or 0) > 0 or item.get('key') == 'riftkey':
        return False
    p = (pieces_by_path or {}).get(str(item.get('path')))
    return not (p and (p.get('set') or p.get('unique')))


def fusion_pick(items, allow, pieces_by_path=None):
    """the client id of FUSE_COPIES plain copies of a listed item, or None. The bot never offers a unique, set, locked or rolled copy"""
    count = {}
    for it in items or []:
        cid = int(it.get('clientId') or 0)
        if cid in (allow or ()) and plain(it, pieces_by_path):
            count[cid] = count.get(cid, 0) + 1
    rows = sorted(c for c, n in count.items() if n >= FUSE_COPIES)
    return rows[0] if rows else None


def kept_of(items, pieces_by_path=None):
    """the pieces a fusion must never take: (id, rarity, unique) of every bench item that is not plain"""
    return sorted((int(i.get('id') or 0), int(i.get('rarity') or 0), bool(i.get('unique'))) for i in items or [] if not plain(i, pieces_by_path))


def fusion_findings(cid, allowed, reply, before, after, pieces_by_path=None):
    """[(kind, detail)] of a fusion of client id `cid` (allowed: on the list): reply the window's answer (`fused_success`, `invalid_item`),
    before / after the bench items"""
    out = []
    action = (reply or {}).get('action') if isinstance(reply, dict) else None
    if action == 'fused_success' and not allowed:
        out.append(('a fusion broke the allowlist', 'item %s is not on item_fusion_config.lua and it fused' % cid))
    k0, k1 = kept_of(before, pieces_by_path), kept_of(after, pieces_by_path)
    lost = [k for k in k0 if k not in k1 or k1.count(k) < k0.count(k)]
    if action == 'fused_success' and lost:
        out.append(('a fusion took a unique, set or rolled copy', 'item %s: %d kept piece(s) gone (%s)' % (cid, len(lost), lost[:3])))
    if action == 'fused_success':
        n0 = sum(1 for i in before or [] if int(i.get('clientId') or 0) == cid)
        n1 = sum(1 for i in after or [] if int(i.get('clientId') or 0) == cid)
        if n0 - n1 != FUSE_COPIES:
            out.append(('an item lost or duplicated in a fusion', 'item %s: %d copies before, %d after a fusion of %d' % (cid, n0, n1, FUSE_COPIES)))
    return out


def gamble_findings(level, offers, bought, before, after):
    """[(kind, detail)] of the Gambler: an offer above the character's level (the pool's rule), a purchase that brought a unique"""
    out = []
    for e in offers or []:
        if int(e.get('l') or 0) > int(level or 0) > 0:
            out.append(('a Gambler offer above the character level', 'stock %s (%s) of level %s for a character of %s' % (e.get('i'), e.get('n'), e.get('l'), level)))
            break
    u0 = sum(1 for i in before or [] if i.get('unique'))
    u1 = sum(1 for i in after or [] if i.get('unique'))
    if bought and u1 > u0:
        out.append(('the Gambler sold a unique', 'a sealed piece of %s became a unique' % (bought.get('n') or bought.get('i'))))
    return out


def gamble_due(last, now):
    return last is None or now - last >= GAMBLE_EVERY


def extra_orbs(have, plan_keys=('alchemy', 'transmutation', 'exalted', 'chaos', 'divine', 'whetstone', 'sockets'), keep=2):
    """{orb key: how many} the bot holds beyond what its plan uses (the plan's keys: `keep` each; others: all)"""
    out = {}
    for k, n in (have or {}).items():
        n = int(n or 0) - (keep if k in plan_keys else 0)
        if n > 0:
            out[str(k)] = n
    return out


def exchange_plan(extra, book, gold):
    """the order a person places: one orb of the key it holds most of beyond its plan, for gold at the best bid when it is within FAIR of the
    last price (or the last price when nobody bids), never under the exchange's smallest gold leg. -> (order {give, giveQty, want, wantQty,
    days} or None, why)"""
    if not extra:
        return None, 'no orb beyond what its plan uses'
    key = sorted(extra, key=lambda k: (-extra[k], k))[0]
    bids = [b for b in (book or {}).get('bids') or [] if isinstance(b, dict) and b.get('p')]
    last = (book or {}).get('last')
    best = max((float(b['p']) for b in bids), default=None)
    try:
        last = float(last) if last is not None else None
    except (TypeError, ValueError):
        last = None
    if best is None and last is None:
        return None, 'no price for %s among the testers yet: looked only' % key
    if best is not None and last is not None and best < last * (1.0 - FAIR):
        return None, 'the best bid %.0f is under the last price %.0f by more than %d %%: not fair' % (best, last, round(100 * FAIR))
    price = best if best is not None else last
    want = int(max(EXCHANGE_MIN_GOLD, round(price)))
    return {'give': key, 'giveQty': 1, 'want': 'gold', 'wantQty': want, 'days': 1}, 'sells one %s for %d gold (bid %s, last %s)' % (
        key, want, '%.0f' % best if best is not None else '-', '%.0f' % last if last is not None else '-')


# ------------------------------------------------------------------------------------------------ gathering
def gather_used(status, text):
    """True when a gather attempt reached the use of the tool (the node, corpse or water answered): a PASS, a FAIL, or a SKIP that names what
    the use did; False for the SKIPs before it (no tool, no node, no corpse, the walk)"""
    if status in ('pass', 'fail'):
        return True
    t = str(text or '')
    return bool(re.match(r'(the channel started|the node said|the corpse said|the cast said|\d+ cast\(s\) of the rod)', t))


def gather_note(stats, prof, spot, status, text, bot=''):
    """counts one gather attempt at (prof, spot) and returns the finding (kind, detail) of a spot that gives nothing over EMPTY_TRIES uses"""
    g = stats['gathers'].setdefault('%s|%s' % (prof, spot), {'tries': 0, 'used': 0, 'got': 0})
    g['tries'] += 1
    if gather_used(status, text):
        g['used'] += 1
    if status == 'pass':
        g['got'] += 1
    if g['used'] >= EMPTY_TRIES and g['got'] == 0 and not g.get('reported'):
        g['reported'] = True
        return 'a gather spot that gives nothing', '%s at %s: %d uses, nothing gathered' % (prof, spot, g['used'])
    return None


def prof_mark(a, prof):
    p = ((a or {}).get('prof') or {}).get(prof) or {}
    return int(p.get('level') or 0), int(p.get('xp') or 0)


def skill_finding(prof, a, b, status, max_level=100):
    """the finding (kind, detail) of a gather that worked (`status` pass: the materials rose) and left the profession's level and experience
    as they were (`!tester gather` before / after); None when it rose, at the top level, or the look has no profession"""
    if status != 'pass' or not isinstance(a, dict) or not isinstance(b, dict):
        return None
    if prof not in ((b.get('prof') or {})) or prof_mark(b, prof)[0] >= max_level:
        return None
    if int(b.get('held') or 0) > int(a.get('held') or 0) and prof_mark(b, prof) <= prof_mark(a, prof):
        return 'profession skill not rising', '%s: %d material(s) gathered, level / experience %s -> %s' % (
            prof, int(b.get('held') or 0) - int(a.get('held') or 0), '/'.join(map(str, prof_mark(a, prof))), '/'.join(map(str, prof_mark(b, prof))))
    return None


def text_finding(text):
    """('a profession or crafting text with nil or a placeholder', detail) of a server text that shows a Lua value or a format mark"""
    t = str(text or '')
    if t and TEXT_BAD.search(t):
        return 'a profession or crafting text with nil or a placeholder', t[:100]
    return None


# ------------------------------------------------------------------------------------------------ the run's numbers and the report
def new_stats():
    return {'bots': {}, 'gathers': {}, 'crafts': {}, 'orbs': {}, 'gems': 0, 'runes': 0, 'salvage': {}, 'gambles': {'bought': 0, 'gold': 0},
            'fusions': {}, 'exchange': {}, 'sold': {}, 'gold': {}, 'steps': {}, 'budget_stops': 0, 'findings': {}, 'source': ''}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def note_step(stats, step, outcome):
    count(stats['steps'].setdefault(step, {}), outcome)


def note_gold(stats, kind, amount):
    if amount and int(amount) > 0:
        count(stats['gold'], kind, int(amount))


def note_bot(stats, name, profs, levels=None):
    row = stats['bots'].setdefault(name, {'profs': list(profs), 'levels': {}})
    row['profs'] = list(profs)
    for k, v in (levels or {}).items():
        row['levels'][k] = int(v)


def add_finding(stats, kind, detail, bot=''):
    f = stats['findings'].setdefault(kind, {'n': 0, 'first': {'bot': bot, 'detail': str(detail)[:160]}, 'examples': []})
    f['n'] += 1
    if f['n'] > 1 and len(f['examples']) < FINDING_EXAMPLES:
        f['examples'].append({'bot': bot, 'detail': str(detail)[:160]})


def live_steps(step, why, spot=None, recipe=None):
    """the plan lines of the staff bot map (bot_live.decision_view steps) for a craft visit"""
    out = ['Now: %s (%s)' % (step, why)]
    if spot:
        out.append('Where: %s' % (spot.get('name') or spot.get('key') or 'its hunt'))
    if recipe:
        out.append('Recipe: %s' % recipe)
    out.append('Then back to its hunt; the needs are weighed again')
    return out


def _top(d, n=12):
    return ', '.join('%s %s' % (k, d[k]) for k in sorted(d, key=lambda k: (-d[k] if isinstance(d[k], int) else 0, k))[:n])


def report_lines(stats):
    """the section "Crafting and professions (O810)" of the report (stats: run.json `craft`)"""
    if not stats:
        return []
    out = ['== Crafting and professions (O810)']
    bots = stats.get('bots') or {}
    taken = {}
    for b in bots.values():
        for p in b.get('profs') or []:
            count(taken, p)
    out.append('  professions taken: %s (%d bots)%s' % (_top(taken) or 'none', len(bots), '; numbers: ' + stats['source'] if stats.get('source') else ''))
    lv = {}
    for b in bots.values():
        for p, v in (b.get('levels') or {}).items():
            lv.setdefault(p, []).append(int(v))
    if lv:
        out.append('  profession levels (lowest / highest): ' + ', '.join('%s %d/%d' % (p, min(v), max(v)) for p, v in sorted(lv.items())))
    g = stats.get('gathers') or {}
    if g:
        out.append('  gathers by kind and spot (tries / tool used / gathered): ' + '; '.join(
            '%s %d/%d/%d' % (k.replace('|', ' at '), g[k]['tries'], g[k]['used'], g[k]['got']) for k in sorted(g)))
    c = stats.get('crafts') or {}
    if c:
        out.append('  crafts by recipe (ok / refused / fault): ' + '; '.join(
            '%s %d/%d/%d' % (k, c[k].get('ok', 0), c[k].get('refused', 0), c[k].get('fault', 0)) for k in sorted(c)[:20]))
    out.append('  orbs used: %s; gems socketed %d, runes %d' % (_top(stats.get('orbs') or {}) or 'none', stats.get('gems', 0), stats.get('runes', 0)))
    out.append('  salvage: %s; gambles: %d bought for %d gold; fusions: %s; orb exchange: %s; materials sold: %s' % (
        _top(stats.get('salvage') or {}) or 'none', (stats.get('gambles') or {}).get('bought', 0), (stats.get('gambles') or {}).get('gold', 0),
        _top(stats.get('fusions') or {}) or 'none', _top(stats.get('exchange') or {}) or 'none', _top(stats.get('sold') or {}) or 'none'))
    gold = stats.get('gold') or {}
    out.append('  gold spent: %d (%s); stopped at the gold budget %d times' % (sum(gold.values()), _top(gold) or 'none', stats.get('budget_stops', 0)))
    st = stats.get('steps') or {}
    if st:
        out.append('  steps: ' + '; '.join('%s %s' % (k, _top(st[k])) for k in sorted(st)))
    fs = stats.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
