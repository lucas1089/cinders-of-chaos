#!/usr/bin/env python3
"""Tester bots use the NPC shops and the exchange NPCs like players (O814, server/README.md "Bots use the shops and the exchange NPC (O814)";
tests: tester_shops_test.py).

Owner 2026-11-30 (pt-BR): the bots use the NPC shops and the exchange NPC like players.

The walking run (testers.py run, the default since O803) only; closed test mode, --journey, --video and --teleports keep their rules. A
bot that a check or PARTY_BUSY holds is never sent on an errand.

  * the shops: a bot walks on foot to the NPC it needs (potions under its own mark, a rope or a shovel missing, a basic piece of its slots
    missing, loot to sell when the backpack is heavy), says hi and trade, reads the trade window, buys inside a gold budget (a reserve
    stays), sells the loot it does not use (never a worn piece: the sale packet ignores the equipment; never a quest or locked item, never
    a crafting orb or anything another errand of the run holds), says bye. The nearest NPC whose list (its XML shop lists, the windows the
    bots of the run read) trades the item; the personality moves how often and how much (a trader sells more, a hunter keeps more potions)
  * the exchange NPCs (named in the report): Iselde Varrow, the Conquest vendor (Conquest Tokens for a piece of the bot's level band that
    fills an empty slot or fits its class; Ascended Shards of one kind for one of another, the vendor's conversion), through her window
    as a player does ("wares", the window, Buy); Veyra the Apothecary's Everfull flask upgrade (the potions she names and the flask for
    the next tier) through her own talk ("upgrade", the line she names, "yes"). The faction quartermasters' token turn-in is O806's
    (tester_quests.py runs chore_faction), the Material Broker's tools and materials are O810's (tester_craft.py), the Orb Exchange is
    O805 / O810's: this module leaves them alone
  * the proofs: the gold in the backpack and the bank and the counts of the items (`!tester count`, helper v49) before and after each buy,
    sale and exchange; the server's own lines ("Bought 3x ... for 135 gold.", "Sold ...")
  * the findings: a price in the window different from the one charged, gold taken and no item given or the reverse, an item sold for
    another price than shown, an item the NPC lists but refuses, a sell price above a buy price (a gold loop, in one window or between two
    NPCs), an NPC price under the market floor rule (only when market_config.lua has one: it has none today, the check says so), the
    unset price 4294967295, an exchange that takes and gives nothing or the wrong count, an exchange whose keywords do not answer, NPC
    text with nil / %s / {name} or in English for a pt-BR bot, a shop out of reach of its town's temple

Only the testers' own gold and items: no helper gold grant here (the gear-up's TEST ONLY grant stays the check's own named fallback).
"""
import glob
import os
import re

import bot_live as BL
import tester_core as TC

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..')
NPC_DIR = os.path.join('data', 'npc')
CONQUEST_FILE = os.path.join('data', 'scripts', 'chaos', 'conquest_config.lua')
MARKET_FILE = os.path.join('data', 'scripts', 'chaos', 'market_config.lua')
PT_FILE = os.path.join('data', 'scripts', 'chaos', 'i18n_strings.lua')

NPC_CHANNEL = 12           # TALKTYPE_PRIVATE_PN: the words to the NPC a player talks to (testers.NPC_CHANNEL)
LOOT_BUYER = 'Loot Buyer'
APOTHECARY = 'Veyra the Apothecary'
GAMBLER = 'Mordecai Ashwager'
CONQUEST = 'Iselde Varrow'
BROKER = 'Material Broker'          # O810's (tester_craft.py): never an errand of this module
MERCHANT = 'Wandering Merchant'     # moves every 3 hours, one of each per stop: a bot buys from him only when he stands near
EXCHANGES = (CONQUEST, APOTHECARY)
HUB_SHOPS = (LOOT_BUYER, APOTHECARY, GAMBLER, CONQUEST)   # the hub's stalls by the temple of Cinderhold (npc_booths_config.lua)
LEFT_ALONE = (BROKER, 'Orb Exchange')
TEMPLE = (32369, 32241, 7)          # Cinderhold's temple (tester_journey.TEMPLE)
SHOP_REACH = 80                     # tiles: a hub shop farther than this from the temple, or on another floor, is out of reach

POTIONS = {'health': ('health potion', 7618), 'mana': ('mana potion', 7620)}   # the stock potions the heal rule drinks
TOOLS = {2120: 'rope', 2554: 'shovel'}   # what a person carries out of town; Veyra sells both
POTION_FLOOR = 20          # potions a bot keeps at least
POTION_HUNTER = 70         # what a pure hunter keeps (the mark is POTION_FLOOR + this x its hunter share)
POTION_BUY = 60            # potions bought up to (u8 amounts: TC.buy_packet holds one buy at 100)
RESERVE_BASE, RESERVE_PER_LEVEL, RESERVE_MAX = 500, 25, 200000   # gold kept after a visit: potion money of the next one
SPEND_SHARE = {'trader': 0.3, 'hunter': 0.6, 'explorer': 0.45, 'social': 0.4}   # of the gold above the reserve, what one visit may spend
SELL_SHARE = {'trader': 1.0, 'hunter': 0.5, 'explorer': 0.6, 'social': 0.6}    # share of the loot kinds a bot sells in one visit
BAG_HEAVY = 0.6            # a backpack this full sends the bot to sell
SHOP_GAP = 240.0           # seconds between two shop errands of one bot when nothing is urgent
SHOP_MIN_GAP = 90.0        # seconds after a shop errand before the next, urgent or not (a buy the gold did not pay does not loop)
EXCHANGE_GAP = 600.0       # seconds between two exchange visits of one bot
FOUND_EVERY = 600.0        # seconds between two looks at what the bot wears (`!tester found`)
GAMBLE_MIN = 40            # gamble_config.lua minLevel (tester_checks.GAMBLE_MIN)
GEAR_SLOTS = {1: 'Helmet', 4: 'Armor', 7: 'Legs', 8: 'Boots'}   # tester_checks.GEAR_SLOTS
FLASK_MIN = 80             # Veyra's first flask upgrade (potions_config.lua upgrade levels 80, 130, 200)
BUYS_MAX = 4               # rows bought in one visit
SELL_STACKS = TC.SELL_STACKS
ANSWER_WAIT = 2.5          # seconds an NPC line is waited for
EXAMPLES = 3

# the findings (kinds of the report); the detail carries the numbers and the exact texts
F_PRICE = 'a buy charged another price than the window shows'
F_NO_ITEM = 'gold taken and no item given'
F_FREE = 'an item given and no gold taken'
F_SOLD_PRICE = 'an item sold for another price than shown'
F_SOLD_NOGOLD = 'an item taken in a sale and no gold paid'
F_REFUSED = 'an item the NPC lists but refuses'
F_LOOP = 'a sell price above a buy price (a gold loop)'
F_FLOOR = 'an NPC price under the market floor rule'
F_UNSET = 'the trade window shows the unset price 4294967295'
F_WINDOW = 'no trade window from a shop NPC'
F_EX_NOTHING = 'an exchange that takes and gives nothing'
F_EX_COUNT = 'an exchange that gives the wrong count'
F_EX_PRICE = 'an exchange that takes another price than it shows'
F_EX_REFUSED = 'an exchange refused with everything it asks held'
F_EX_SILENT = 'an exchange whose keywords do not answer'
F_TEXT = 'NPC text with a Lua value or a placeholder'
F_PT = 'NPC text in English for a pt-BR bot'
F_REACH = "a shop out of reach of its town's temple"

LUA_LEAK = re.compile(r'(?<![A-Za-z])nil(?![A-Za-z])|table: 0x|%[sdif]|\{name\}|\|PLAYERNAME\|')
BOUGHT_RE = re.compile(r'^Bought (\d+)x (.+?) for ([\d.,]+) gold')
SOLD_RE = TC.SOLD_RE
# refusals a player meets in normal play (counted, never a finding)
EXPECTED = ('not enough money', 'do not have enough money', 'capacity', 'enough room', 'no room', 'not there yet', 'is for level',
            'one of each', 'season characters', 'cannot buy', 'protection zone', 'opens at level', 'carry nothing i buy', 'inbox')


# ------------------------------------------------------------------------------------------------ the run's numbers
def new_stats():
    return {'npcs': {}, 'exchange': {'conquest_looks': 0, 'conquest_trades': 0, 'tokens': 0, 'conversions': 0, 'no_offer': 0,
                                     'flask_looks': 0, 'flask_upgrades': 0, 'flask_none': 0, 'silent': 0},
            'wants': {}, 'refused': {}, 'fallbacks': {}, 'findings': {}, 'bots': [], 'floor_rule': None}


def stats_of(results):
    d = results.d
    if d.get('shops') is None:
        d['shops'] = new_stats()
    return d['shops']


def npc_row(stats, npc):
    r = stats['npcs'].get(npc)
    if r is None:
        r = stats['npcs'][npc] = {'visits': 0, 'windows': 0, 'bought': 0, 'gold_out': 0, 'sold': 0, 'gold_in': 0, 'kinds_sold': 0}
    return r


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def add_finding(stats, kind, bot, detail, pos=None):
    f = stats['findings'].get(kind)
    if f is None:
        f = stats['findings'][kind] = {'n': 0, 'first': None, 'examples': []}
    row = {'bot': bot, 'detail': str(detail)[:240], 'pos': list(pos) if pos else None}
    f['n'] += 1
    if f['first'] is None:
        f['first'] = row
    elif len(f['examples']) < EXAMPLES:
        f['examples'].append(row)
    return f['n']


# ------------------------------------------------------------------------------------------------ what the NPCs trade
LIST_RE = re.compile(r'key="(shop_buyable|shop_sellable)"\s+value="([^"]*)"')
MSG_RE = re.compile(r'key="message_(greet|farewell|walkaway|sendtrade)"\s+value="([^"]*)"')
NAME_RE = re.compile(r'<npc\s+name="([^"]+)"')


ITEM_TAG_RE = re.compile(r'<item\s([^>]*)>')
ITEM_ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
ITEMS_FILE = os.path.join('data', 'items', 'items.xml')


def item_names(server_dir):
    """{server id: item name lower} of the installed items.xml (fromid / toid ranges too), {} without one. O821: a base
    NPC list names its entries as it likes (Hedtor's "bow" is item 2684, a carrot); the trade window shows the item's
    own name, so the lists are keyed by it"""
    out = {}
    path = os.path.join(server_dir, ITEMS_FILE) if server_dir else None
    if not path or not os.path.isfile(path):
        return out
    try:
        with open(path, encoding='latin-1') as f:
            text = f.read()
    except OSError:
        return out
    for m in ITEM_TAG_RE.finditer(text):
        a = dict(ITEM_ATTR_RE.findall(m.group(1)))
        name = (a.get('name') or '').strip().lower()
        if not name:
            continue
        try:
            if 'id' in a:
                out[int(a['id'])] = name
            elif 'fromid' in a and 'toid' in a:
                for i in range(int(a['fromid']), int(a['toid']) + 1):
                    out[i] = name
        except ValueError:
            continue
    return out


def parse_list(value, names=None):
    """the base shop list "name,id,price;..." -> {name lower: (server id, price)}; with `names` ({server id: item
    name}) an entry is keyed by the item's own name, the name the trade window shows (O821)"""
    out = {}
    for part in (value or '').split(';'):
        bits = [b.strip() for b in part.split(',')]
        if len(bits) >= 3 and bits[0] and bits[1].isdigit() and bits[2].lstrip('-').isdigit():
            out[(names or {}).get(int(bits[1])) or bits[0].lower()] = (int(bits[1]), int(bits[2]))
    return out


def parse_npc_xml(text, names=None):
    """one NPC file -> {'name', 'buy' (the player buys), 'sell' (the NPC buys), 'msgs'} or None"""
    m = NAME_RE.search(text or '')
    if not m:
        return None
    row = {'name': m.group(1), 'buy': {}, 'sell': {}, 'msgs': {}, 'win': {}}
    for key, value in LIST_RE.findall(text):
        row['buy' if key == 'shop_buyable' else 'sell'].update(parse_list(value, names))
    for key, value in MSG_RE.findall(text):
        row['msgs'][key] = value
    return row


def read_catalog(server_dir=None):
    """{npc name: row} of every NPC file of the installed server (base NPCs too) and of this repository (a name already read is kept);
    the entries keyed by the item names of the installed items.xml (O821)"""
    out = {}
    names = item_names(server_dir)
    for base in [d for d in (server_dir, SERVER) if d]:
        for path in sorted(glob.glob(os.path.join(base, NPC_DIR, '*.xml'))):
            try:
                with open(path, encoding='utf-8', errors='replace') as f:
                    row = parse_npc_xml(f.read(), names)
            except OSError:
                continue
            if row and row['name'] not in out:
                out[row['name']] = row
    return out


def learn_window(cat, npc, window):
    """what a trade window showed (client ids, the prices of the moment) joins the NPC's row: {name lower: {cid, buy, sell}}"""
    row = cat.get(npc)
    if row is None:
        row = cat[npc] = {'name': npc, 'buy': {}, 'sell': {}, 'msgs': {}, 'win': {}}
    for i in window or []:
        if isinstance(i, dict) and i.get('name'):
            row['win'][str(i['name']).lower()] = {'cid': i.get('id'), 'buy': int(i.get('buy') or 0), 'sell': int(i.get('sell') or 0)}
    return row


def sells_item(row, name):
    """the NPC sells `name` to a player: its XML list or a window a bot read"""
    n = (name or '').lower()
    return n in (row.get('buy') or {}) or int(((row.get('win') or {}).get(n) or {}).get('buy') or 0) > 0


def server_id(cat, name):
    """the server id of an item name from any NPC list (the `!tester count` id), or None"""
    n = (name or '').lower()
    for row in cat.values():
        for side in ('buy', 'sell'):
            hit = (row.get(side) or {}).get(n)
            if hit:
                return hit[0]
    return None


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) + (1000 if a[2] != b[2] else 0)


def nearest(names, positions, here):
    """the names sorted by distance from `here` (positions: {name: {x, y, z}}); unknown positions last, by name"""
    def key(n):
        p = (positions or {}).get(n)
        if not p or not here:
            return (1, 0, n)
        return (0, cheb((p['x'], p['y'], p['z']), here), n)
    return sorted(names, key=key)


def reach_findings(positions, temple=TEMPLE, reach=SHOP_REACH):
    """[(F_REACH, detail)] for a hub shop farther than `reach` tiles from the temple or on another floor"""
    out = []
    for n in HUB_SHOPS:
        p = (positions or {}).get(n)
        if not p:
            continue
        d = max(abs(p['x'] - temple[0]), abs(p['y'] - temple[1]))
        if p['z'] != temple[2] or d > reach:
            out.append((F_REACH, '%s stands at %d,%d,%d: %d tiles from the temple %d,%d,%d%s' % (
                n, p['x'], p['y'], p['z'], d, temple[0], temple[1], temple[2], ', another floor' if p['z'] != temple[2] else '')))
    return out


# ------------------------------------------------------------------------------------------------ what a bot wants of a shop
def main_of(persona):
    return (persona or {}).get('main') or 'explorer'


def mix_of(persona):
    return (persona or {}).get('mix') or {'trader': 0.25, 'hunter': 0.25, 'explorer': 0.25, 'social': 0.25}


def potion_mark(persona):
    """the potions of each kind a bot keeps: a hunter keeps more"""
    return int(POTION_FLOOR + POTION_HUNTER * float(mix_of(persona).get('hunter', 0.25)))


def wants(state, persona):
    """[(kind, item name, amount, why)] of what the bot needs of a shop now, the most pressing first. kind: potion | sell | tool | piece.
    state: potions {health, mana} (None: not seen), tools {server id: held} (None: not counted), gaps [slot names], level, bag (0..1),
    sells (kinds the Loot Buyer buys)"""
    s = dict(state or {})
    out = []
    mark = potion_mark(persona)
    p = s.get('potions')
    if isinstance(p, dict):
        for kind in ('health', 'mana'):
            have = int(p.get(kind) or 0)
            if have < mark:
                out.append(('potion', POTIONS[kind][0], max(1, min(100, POTION_BUY - have)),
                            '%d %s potions held, it keeps %d' % (have, kind, mark)))
    if int(s.get('sells') or 0) > 0 and float(s.get('bag') or 0) >= BAG_HEAVY:
        out.append(('sell', None, 0, 'the backpack is %d %% full: loot to sell' % round(100 * float(s['bag']))))
    tools = s.get('tools')
    if isinstance(tools, dict):
        for tid, name in sorted(TOOLS.items()):
            if int(tools.get(tid) or 0) <= 0:
                out.append(('tool', name, 1, 'no %s in the backpack' % name))
    if int(s.get('level') or 0) >= GAMBLE_MIN:
        for name in s.get('gaps') or []:
            out.append(('piece', name, 1, 'no %s worn' % name.lower()))
    return out


def needs(state, persona):
    """{'shops': (score, why), 'exchange': (score, why)} for tester_explore.choose. state (all optional): busy (a check holds it), free,
    resting, wants (the list of wants()), since_shops, since_exchange (seconds, None: never), level, exchange_due (why: tokens for an
    offer, shards to convert, the potions of a flask upgrade), exchange_min (the lowest level an exchange opens)"""
    s = dict(state or {})
    if s.get('busy') or s.get('resting') or not s.get('free', True):
        return {}
    m = mix_of(persona)
    trader, hunter = float(m.get('trader', 0.25)), float(m.get('hunter', 0.25))
    out = {}
    w = s.get('wants') or []
    kinds = {x[0] for x in w}
    since = s.get('since_shops')
    rested = since is None or since >= SHOP_GAP
    if since is not None and since < SHOP_MIN_GAP:
        pass
    elif 'potion' in kinds:
        out['shops'] = (52.0 + 25.0 * hunter, 'potions under its mark: ' + next(x[3] for x in w if x[0] == 'potion'))
    elif 'sell' in kinds:
        out['shops'] = (36.0 + 30.0 * trader, next(x[3] for x in w if x[0] == 'sell'))
    elif rested and kinds & {'tool', 'piece'}:
        x = next(x for x in w if x[0] in ('tool', 'piece'))
        out['shops'] = (24.0 + 10.0 * trader, x[3])
    elif rested:
        out['shops'] = (2.0 + 12.0 * trader + (6.0 if since is None else min(6.0, since / 120.0)),
                        'a look at the shops (trader share %d %%)' % round(100 * trader))
    lvl, low = int(s.get('level') or 0), int(s.get('exchange_min') or FLASK_MIN)
    se = s.get('since_exchange')
    if lvl >= low and (se is None or se >= EXCHANGE_GAP):
        if s.get('exchange_due'):
            out['exchange'] = (44.0 + 10.0 * trader, 'the exchange: %s' % s['exchange_due'])
        else:
            out['exchange'] = (2.0 + 10.0 * trader + (5.0 if se is None else min(5.0, se / 240.0)),
                               'a look at what the exchange NPCs give (trader share %d %%)' % round(100 * trader))
    return {k: (round(v, 2), why) for k, (v, why) in out.items()}


def pick_npc(wants_list, cat, positions, here, rng=None):
    """(npc, [wants it serves]) of the errand: the most pressing want's nearest NPC, and every other want that NPC serves; a sale is the
    Loot Buyer's, a basic piece the Gambler's. With nothing wanted: a look at one of the hub's shops. Never the Material Broker (O810)"""
    def serves(npc, w):
        kind, name = w[0], w[1]
        if kind == 'sell':
            return npc == LOOT_BUYER
        if kind == 'piece':
            return npc == GAMBLER
        row = cat.get(npc)
        return row is not None and npc not in LEFT_ALONE and sells_item(row, name)
    for w in wants_list or []:
        if w[0] == 'sell':
            cands = [LOOT_BUYER]
        elif w[0] == 'piece':
            cands = [GAMBLER]
        else:
            cands = [n for n in cat if serves(n, w)]
        if w[0] in ('potion', 'tool') and MERCHANT in cands and not (positions or {}).get(MERCHANT):
            cands.remove(MERCHANT)
        if cands:
            npc = nearest(cands, positions, here)[0]
            return npc, [x for x in wants_list if serves(npc, x)]
    pick = (rng.choice if rng is not None else (lambda xs: xs[0]))([LOOT_BUYER, APOTHECARY])
    return pick, []


# ------------------------------------------------------------------------------------------------ the gold and the plans
def reserve(level):
    return int(min(RESERVE_MAX, RESERVE_BASE + RESERVE_PER_LEVEL * int(level or 0)))


def budget(gold, level, persona):
    """the gold one visit may spend: a share of what is above the reserve"""
    return max(0, int((int(gold or 0) - reserve(level)) * SPEND_SHARE.get(main_of(persona), 0.4)))


def window_row(window, name):
    n = (name or '').lower()
    for i in window or []:
        if str(i.get('name') or '').lower() == n:
            return i
    return None


def buy_plan(window, served, gold, level, persona):
    """[(window row, amount, why)] of the buys of a visit: each want the window sells, as many as the budget pays (u8: at most 100)"""
    left = budget(gold, level, persona)
    out = []
    for kind, name, n, why in served or []:
        if kind not in ('potion', 'tool') or len(out) >= BUYS_MAX:
            continue
        row = window_row(window, name)
        if row is None or row.get('unset') or int(row.get('buy') or 0) <= 0:
            continue
        price = int(row['buy'])
        k = min(int(n), left // price, 100)
        if k <= 0:
            continue
        left -= k * price
        out.append((row, k, why))
    return out


def sell_plan(window, report, protect, persona, rng):
    """[(window row, packets, held)] of the sales of a visit: the window's rows the NPC buys (sell price > 0, a real price) that the backpack
    holds as loot (report rows of kind 'sell', by client id), never a protected server id (orbs, an item a deal or a craft holds); a trader
    sells every kind, the others a share"""
    held, ids = {}, {}
    for r in (report or {}).get('rows') or []:
        if r.get('k') != 'sell' or r.get('cid') is None or r.get('id') in (protect or ()):
            continue
        held[r['cid']] = held.get(r['cid'], 0) + int(r.get('n') or 1)
        ids[r['cid']] = r.get('id')
    share = SELL_SHARE.get(main_of(persona), 0.6)
    out = []
    for row in window or []:
        cid = row.get('id')
        if row.get('unset') or int(row.get('sell') or 0) <= 0 or cid not in held:
            continue
        if share < 1.0 and rng.random() >= share:
            continue
        n = held[cid]
        out.append((row, max(1, min(SELL_STACKS, -(-n // TC.SELL_AMOUNT))), n, ids[cid]))
    return out[:TC.SELL_ITEMS]


# ------------------------------------------------------------------------------------------------ the verdicts
def expected(texts):
    """the first line of `texts` that is a refusal a player meets in normal play, or None"""
    for t in texts or []:
        low = str(t).lower()
        if any(e in low for e in EXPECTED):
            return str(t)
    return None


def money(v):
    return int(str(v).replace(',', '').replace('.', ''))


def bought_lines(texts):
    """[(count, name, total)] of the "Bought Nx name for G gold." lines"""
    out = []
    for t in texts or []:
        m = BOUGHT_RE.match(str(t))
        if m:
            out.append((int(m.group(1)), m.group(2), money(m.group(3))))
    return out


def sold_lines(texts):
    """[(count, name, total)] of the "Sold Nx name for G gold." lines"""
    out = []
    for t in texts or []:
        m = SOLD_RE.match(str(t))
        if m:
            out.append((int(m.group(1) or 1), m.group(2), money(m.group(3))))
    return out


def buy_verdict(npc, row, amount, gold0, gold1, have0, have1, texts):
    """('bought' | 'refused' | 'none', findings) of one buy: gold0 / gold1 the gold (backpack and bank) before and after, have0 / have1
    the count of the item (None when its server id is unknown)"""
    paid = int(gold0) - int(gold1)
    got = None if have0 is None or have1 is None else int(have1) - int(have0)
    price = int(row.get('buy') or 0)
    name = row.get('name')
    said = bought_lines(texts)
    out = []
    if paid > 0 and got == 0:
        out.append((F_NO_ITEM, '%s: %d gold taken for %dx %s, the count stayed %s; the server said: %s' % (
            npc, paid, amount, name, have0, ' | '.join(map(str, texts or []))[:120])))
        return 'none', out
    if paid <= 0 and got is not None and got > 0:
        out.append((F_FREE, '%s: %d %s given, the gold went %d -> %d' % (npc, got, name, gold0, gold1)))
        return 'bought', out
    if paid <= 0 and not got:
        refusal = expected(texts)
        if refusal:
            return 'refused', []
        out.append((F_REFUSED, '%s lists %s at %d gold; a buy of %d with %d gold moved nothing; the server said: %s' % (
            npc, name, price, amount, gold0, ' | '.join(map(str, texts or [])) or 'nothing')))
        return 'none', out
    n = got if got is not None else (said[0][0] if said else amount)
    if n > 0 and paid != n * price:
        out.append((F_PRICE, '%s: %dx %s shown at %d each (%d), %d gold taken' % (npc, n, name, price, n * price, paid)))
    for k, _, total in said:
        if total != paid:
            out.append((F_PRICE, '%s: the line says %dx for %d gold, %d gold taken' % (npc, k, total, paid)))
            break
    return 'bought', out


def sell_verdict(npc, plan, gold0, gold1, have0, have1, texts):
    """(kinds sold, gold in, findings) of the sales of a visit. plan: [(window row, packets, held, server id)]; have0 / have1: {server id:
    count} before and after (missing: unknown). The Loot Buyer pays a rare copy its own price, never less than the list"""
    gold_in = int(gold1) - int(gold0)
    said = sold_lines(texts)
    out = []
    by_name = {}
    for k, name, total in said:
        a, b = by_name.get(name.lower(), (0, 0))
        by_name[name.lower()] = (a + k, b + total)
    kinds = 0
    for row, _, held, sid in plan or []:
        name = str(row.get('name') or '')
        gone = None
        if sid is not None and sid in (have0 or {}) and sid in (have1 or {}):
            gone = int(have0[sid]) - int(have1[sid])
        k, total = by_name.get(name.lower(), (0, 0))
        if gone is not None and gone > 0 and k == 0:
            if gold_in <= 0:
                out.append((F_SOLD_NOGOLD, '%s took %d %s and paid no gold (gold %d -> %d)' % (npc, gone, name, gold0, gold1)))
            continue
        if k <= 0:
            continue
        kinds += 1
        shown = k * int(row.get('sell') or 0)
        if (npc == LOOT_BUYER and total < shown) or (npc != LOOT_BUYER and total != shown):
            out.append((F_SOLD_PRICE, '%s: %dx %s shown at %d each (%d), the line says %d' % (npc, k, name, int(row.get('sell') or 0),
                                                                                              shown, total)))
    total_said = sum(t for _, _, t in said)
    if said and total_said != gold_in:
        out.append((F_SOLD_PRICE, '%s: the sale lines say %d gold, the gold went %d -> %d (%+d)' % (npc, total_said, gold0, gold1, gold_in)))
    return kinds, max(0, gold_in), out


def loop_findings(npc, window, cat):
    """a sell price above a buy price in the same window, or above what another NPC sells the item for (gold made by walking between two
    NPCs); the unset price"""
    out = []
    for i in window or []:
        name = str(i.get('name') or '')
        if i.get('unset'):
            out.append((F_UNSET, '%s: %s (one of its prices is 4294967295)' % (npc, name)))
            continue
        buy, sell = int(i.get('buy') or 0), int(i.get('sell') or 0)
        if buy > 0 and sell > buy:
            out.append((F_LOOP, '%s buys %s for %d and sells it for %d' % (npc, name, sell, buy)))
            continue
        if sell <= 0:
            continue
        for other, row in (cat or {}).items():
            if other == npc:
                continue
            cheap = None
            hit = (row.get('buy') or {}).get(name.lower())
            if hit and hit[1] > 0:
                cheap = hit[1]
            w = (row.get('win') or {}).get(name.lower())
            if w and int(w.get('buy') or 0) > 0:
                cheap = min(cheap or w['buy'], int(w['buy']))
            if cheap is not None and sell > cheap:
                out.append((F_LOOP, '%s buys %s for %d, %s sells it for %d' % (npc, name, sell, other, cheap)))
                break
    return out


def floor_rule(path):
    """the NPC price floor of market_config.lua (a key `npcFloor` or `npcPriceFloor`), or None: the market has no such rule today (its
    `gold.min` is the floor of a listing, not of an NPC price)"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except (OSError, TypeError):
        return None
    m = re.search(r'\bnpc(?:Price)?Floor\s*=\s*(\d+)', text)
    return int(m.group(1)) if m else None


def floor_findings(npc, window, floor):
    if not floor:
        return []
    return [(F_FLOOR, '%s sells %s for %d, the market floor is %d' % (npc, i.get('name'), int(i['buy']), floor))
            for i in window or [] if 0 < int(i.get('buy') or 0) < floor]


# ------------------------------------------------------------------------------------------------ NPC text
_PT = {}


def pt_table(path):
    """the pt-BR strings of i18n_strings.lua: (exact English keys with a translation, [(prefix, regex)] of the keys with %s / %d)"""
    if path in _PT:
        return _PT[path]
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except (OSError, TypeError):
        _PT[path] = (set(), [])
        return _PT[path]
    exact, pats = set(), []
    for m in re.finditer(r'\[\s*"((?:[^"\\\n]|\\.)*)"\s*\]\s*=\s*"((?:[^"\\\n]|\\.)*)"', text):
        key, val = m.group(1), m.group(2)
        if not val or val == key or len(key.split()) < 4:
            continue
        if '%' in key:
            head = key.split('%', 1)[0]
            if len(head) >= 8:
                body = re.escape(key).replace(r'\%s', '.+').replace(r'\%d', r'\d+').replace('%s', '.+').replace('%d', r'\d+')
                pats.append((head, re.compile('^' + body + '$')))
        else:
            exact.add(key)
    _PT[path] = (exact, pats)
    return _PT[path]


def english_line(line, table, msgs=None, name=''):
    """True when `line` is an English text the server has a pt-BR translation of (or an XML line of the NPC said as written)"""
    exact, pats = table
    if line in exact:
        return True
    for head, rx in pats:
        if line.startswith(head) and rx.match(line):
            return True
    for v in (msgs or {}).values():
        if v and v.replace('|PLAYERNAME|', name or '') == line and v in exact:
            return True
    return False


def text_findings(npc, lines, pt, table, msgs=None, name=''):
    """[(kind, detail)] of the NPC's lines a bot heard: a Lua value or a placeholder; for a pt-BR bot, an English line with a translation"""
    out = []
    for t in lines or []:
        t = str(t)
        if t.startswith('[tester-'):
            continue
        if LUA_LEAK.search(t):
            out.append((F_TEXT, '%s: %s' % (npc, t[:160])))
        elif pt and table and len(t.split()) >= 4 and t[-1:] in '.!?' and english_line(t, table, msgs, name):
            out.append((F_PT, '%s: %s' % (npc, t[:160])))
    return out


# ------------------------------------------------------------------------------------------------ the exchange NPCs
def conquest_min(server_dir=None):
    """conquest_config.lua minLevel (50 when the file is missing)"""
    for base in [d for d in (server_dir, SERVER) if d]:
        try:
            with open(os.path.join(base, CONQUEST_FILE), encoding='utf-8') as f:
                m = re.search(r'C\.minLevel\s*=\s*(\d+)', f.read())
            if m:
                return int(m.group(1))
        except OSError:
            continue
    return 50


def conquest_pick(state, level, gaps=(), fits=None, rng=None):
    """what a bot buys of Iselde Varrow's state: a unique or set piece offer (key "u:...") the vendor shows as buyable, its level band
    reached, the tokens there, that fills an empty slot or that its class may wear (fits(server id) is not False); else Ascended Shards
    of a kind it holds enough of converted into its scarcest kind. -> {'k', 'what', 'price', 'id', 'name', 'from', 'to', 'need'} or None"""
    if not isinstance(state, dict):
        return None
    bal = int(state.get('bal') or 0)
    rows = []
    for o in state.get('offers') or []:
        if not isinstance(o, dict) or not o.get('ok') or not str(o.get('k') or '').startswith('u:'):
            continue
        p = int(o.get('p') or 0)
        if p <= 0 or p > bal or int(o.get('l') or 0) > int(level or 0):
            continue
        fit = fits(o.get('id')) if fits else None
        if fit is False:
            continue
        gap = str(o.get('s') or '').capitalize() in {g.capitalize() for g in gaps or ()}
        rows.append((0 if gap else 1, p, str(o.get('k')), o))
    if rows:
        rows.sort(key=lambda r: r[:3])
        o = rows[0][3]
        return {'k': o['k'], 'what': 'piece', 'price': int(o['p']), 'id': o.get('id'), 'name': o.get('n'), 'gap': rows[0][0] == 0}
    c = state.get('cinder') or {}
    conv = c.get('convert') or {}
    need, fee = int(conv.get('shards') or 0), int(conv.get('fee') or 0)
    shards = {k: int(v or 0) for k, v in (c.get('shards') or {}).items()}
    if need > 0 and fee <= bal and len(shards) >= 2:
        rich = sorted((k for k, v in shards.items() if v >= need + 1), key=lambda k: (-shards[k], k))
        if rich:
            src = rich[0]
            dst = sorted((k for k in shards if k != src), key=lambda k: (shards[k], k))[0]
            return {'k': 'conv:shards:%s:%s' % (src, dst), 'what': 'convert', 'price': fee, 'from': src, 'to': dst, 'need': need}
    return None


def conquest_due(state, level, gaps=(), fits=None):
    """why the exchange is worth a visit from what the bot last saw of the vendor's state, or None"""
    p = conquest_pick(state, level, gaps, fits)
    if p is None:
        return None
    if p['what'] == 'piece':
        return '%d Conquest Tokens buy %s' % (p['price'], p.get('name') or 'a piece')
    return '%d %s shards convert into a %s one' % (p['need'], p['from'], p['to'])


def conquest_verdict(pick, a, b, result, have0, have1):
    """('traded' | 'refused' | 'none', findings) of one purchase at Iselde Varrow. a / b: the window state before and after; result: the
    window's `result` data {ok, text}; have0 / have1: the count of the piece (pieces) or the shard counts (conversion)"""
    out = []
    if not isinstance(a, dict) or not isinstance(b, dict):
        return 'none', out
    spent = int(a.get('bal') or 0) - int(b.get('bal') or 0)
    ok = isinstance(result, dict) and bool(result.get('ok'))
    text = str((result or {}).get('text') or '') if isinstance(result, dict) else ''
    if pick['what'] == 'piece':
        got = None if have0 is None or have1 is None else int(have1) - int(have0)
        if ok:
            if spent != pick['price']:
                out.append((F_EX_PRICE, '%s: %s shown at %d tokens, %d taken' % (CONQUEST, pick.get('name'), pick['price'], spent)))
            if got == 0 and 'inbox' not in text.lower():
                out.append((F_EX_NOTHING, '%s: %d tokens taken for %s, no piece in the backpack; she said: %s' % (
                    CONQUEST, spent, pick.get('name'), text[:100])))
            elif got is not None and got > 1:
                out.append((F_EX_COUNT, '%s: one %s bought, %d given' % (CONQUEST, pick.get('name'), got)))
            return 'traded', out
        if spent > 0:
            out.append((F_EX_NOTHING, '%s refused (%s) and %d tokens went' % (CONQUEST, text[:80], spent)))
            return 'none', out
        if expected([text]):
            return 'refused', out
        out.append((F_EX_REFUSED, '%s refused %s (shown buyable, %d tokens of %d): %s' % (
            CONQUEST, pick.get('name'), pick['price'], int(a.get('bal') or 0), text[:100] or 'no text')))
        return 'refused', out
    s0 = ((a.get('cinder') or {}).get('shards') or {}) if have0 is None else have0
    s1 = ((b.get('cinder') or {}).get('shards') or {}) if have1 is None else have1
    took = int(s0.get(pick['from']) or 0) - int(s1.get(pick['from']) or 0)
    gave = int(s1.get(pick['to']) or 0) - int(s0.get(pick['to']) or 0)
    if ok or took or gave:
        if took > 0 and gave <= 0:
            out.append((F_EX_NOTHING, '%s took %d %s shards and gave no %s one' % (CONQUEST, took, pick['from'], pick['to'])))
        elif took != pick['need'] or gave != 1:
            out.append((F_EX_COUNT, '%s: %d %s shards for 1 %s asked, %d taken and %d given' % (
                CONQUEST, pick['need'], pick['from'], pick['to'], took, gave)))
        return 'traded', out
    if expected([text]):
        return 'refused', out
    out.append((F_EX_REFUSED, '%s refused %d %s shards into a %s one: %s' % (CONQUEST, pick['need'], pick['from'], pick['to'], text[:100])))
    return 'refused', out


FLASK_OFFER = re.compile(r'(?:Bring me|Traga-me) (\d+) (.+?) (?:and keep|e deixe)')
FLASK_LINES = re.compile(r'\{(\w+)\} \((?:[^,)]*\d+, )?(\d+) ([^)]+)\)')
FLASK_DONE = ('Done. Your flask is now', 'Pronto. Seu frasco agora')
FLASK_NONE = ('I have no upgrade for your flask', 'Não tenho upgrade', 'N\xe3o tenho upgrade')


def singular(name):
    n = (name or '').strip().lower()
    return n[:-1] if n.endswith('s') else n


def flask_answer(texts):
    """what Veyra said to "upgrade": ('none', None) | ('offer', (count, material)) | ('choose', [(keyword, count, material)]) | (None, None)"""
    for t in texts or []:
        t = str(t)
        if any(t.startswith(x) for x in FLASK_NONE):
            return 'none', None
        m = FLASK_OFFER.search(t)
        if m:
            return 'offer', (int(m.group(1)), singular(m.group(2)))
        rows = FLASK_LINES.findall(t)
        if rows:
            return 'choose', [(k, int(n), singular(mat)) for k, n, mat in rows]
    return None, None


def flask_verdict(need, have0, have1, texts):
    """('upgraded' | 'refused' | 'none', findings) of a "yes" to Veyra: `need` potions asked, have0 / have1 the count before and after"""
    done = any(str(t).startswith(FLASK_DONE) for t in texts or [])
    took = None if have0 is None or have1 is None else int(have0) - int(have1)
    out = []
    if done:
        if took is not None and took != need:
            out.append((F_EX_COUNT, '%s: %d potions asked for the flask, %d taken' % (APOTHECARY, need, took)))
        return 'upgraded', out
    if took:
        out.append((F_EX_NOTHING, '%s took %d potions and gave no flask; she said: %s' % (APOTHECARY, took, ' | '.join(map(str, texts or []))[:120])))
        return 'none', out
    if expected(texts) or any('Carry your Everfull' in str(t) or 'Leve sua' in str(t) for t in texts or []):
        return 'refused', out
    out.append((F_EX_REFUSED, '%s: %d potions held of %d asked, "yes" upgraded nothing; she said: %s' % (
        APOTHECARY, have0 or 0, need, ' | '.join(map(str, texts or []))[:120] or 'nothing')))
    return 'refused', out


def exchange_pick(level, cmin, persona, rng, due=None):
    """which exchange NPC a bot visits: the one whose trade is due, else a seeded pick among those its level opens"""
    if due in EXCHANGES:
        return due
    open_ = [n for n, lv in ((CONQUEST, cmin), (APOTHECARY, FLASK_MIN)) if int(level or 0) >= lv]
    if not open_:
        return None
    return rng.choice(open_)


# ------------------------------------------------------------------------------------------------ the report
def _top(d, n=10):
    return ', '.join('%s %d' % kv for kv in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n])


def report_lines(st):
    """the section "Shops and exchange (O814)" of the report (st: run.json `shops`)"""
    out = ['== Shops and exchange (O814)']
    rows = st.get('npcs') or {}
    if not rows:
        out.append('shop visits: none')
    for npc, r in sorted(rows.items(), key=lambda kv: (-kv[1].get('visits', 0), kv[0])):
        out.append('%s: %d visits, %d windows read; bought %d items for %d gold, sold %d items (%d kinds) for %d gold' % (
            npc, r.get('visits', 0), r.get('windows', 0), r.get('bought', 0), r.get('gold_out', 0), r.get('sold', 0),
            r.get('kinds_sold', 0), r.get('gold_in', 0)))
    e = st.get('exchange') or {}
    out.append('exchange: %s (Conquest Tokens for a piece, shards converted): %d looks at the window, %d trades for %d tokens, %d '
               'conversions, %d looks with nothing to buy; %s (Everfull flask upgrade): %d asks, %d upgrades, %d with no upgrade due; '
               '%d keywords with no answer' % (
                   CONQUEST, e.get('conquest_looks', 0), e.get('conquest_trades', 0), e.get('tokens', 0), e.get('conversions', 0),
                   e.get('no_offer', 0), APOTHECARY, e.get('flask_looks', 0), e.get('flask_upgrades', 0), e.get('flask_none', 0),
                   e.get('silent', 0)))
    out.append('left to their own errands: %s (O810 tools and materials), the Orb Exchange (O805 / O810), the faction quartermasters\' '
               'token turn-in (O806)' % BROKER)
    if st.get('wants'):
        out.append('wants that sent a bot: ' + _top(st['wants']))
    if st.get('refused'):
        out.append('refused as a player meets it: ' + _top(st['refused']))
    out.append('market floor rule for NPC prices: %s' % ('%d gold' % st['floor_rule'] if st.get('floor_rule')
                                                         else 'none in market_config.lua (check off)'))
    if st.get('fallbacks'):
        out.append('helper teleports in place of walking: ' + _top(st['fallbacks']))
    f = st.get('findings') or {}
    if not f:
        out.append('findings: none')
    else:
        out.append('findings:')
        for kind, v in sorted(f.items(), key=lambda kv: -kv[1]['n']):
            first = v.get('first') or {}
            out.append('  %s: %d (first %s: %s)' % (kind, v['n'], first.get('bot'), first.get('detail')))
            for x in v.get('examples') or []:
                out.append('    also %s: %s' % (x.get('bot'), x.get('detail')))
    return out


# ------------------------------------------------------------------------------------------------ the errands (on a bot of testers.py)
def _new_texts(bot, n0):
    new = min(bot.recent_n - n0, len(bot.recent))
    return list(bot.recent[-new:]) if new > 0 else []


def _pos(bot):
    p = getattr(bot, 'last_pos', None)
    return tuple(p) if isinstance(p, (list, tuple)) and len(p) == 3 else None


def _finding(bot, kind, detail):
    add_finding(stats_of(bot.results), kind, bot.name, detail, _pos(bot))
    bot.results.log(bot, 'SHOP', 'finding: %s: %s' % (kind, detail))


def _view(bot, kind, errand, plan, why=''):
    """the staff map (O727): the errand in words after the need's reason, its steps as the plan (bot_live.decision_view)"""
    try:
        v = BL.decision_view(kind, why, None, plan, errand=errand)
        bot.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])
    except Exception:  # noqa: BLE001 - the staff map is a view only
        pass


async def counts(bot, ids=()):
    """`!tester count` (helper v49): {'gold': backpack and bank, 'n': {server id: count}} or None"""
    ids = [int(i) for i in ids if i][:8]
    r = await bot.helper_says(('count ' + ' '.join(map(str, ids))).strip(), 'count', 6.0)
    if not isinstance(r, dict) or r.get('err'):
        return None
    return {'gold': int(r.get('money') or 0) + int(r.get('bank') or 0),
            'n': {int(x['id']): int(x.get('n') or 0) for x in r.get('n') or [] if isinstance(x, dict) and x.get('id') is not None}}


async def _say(bot, io, text, first=False, wait=ANSWER_WAIT):
    n0 = bot.recent_n
    bot.say(text) if first else bot.say(text, NPC_CHANNEL)
    await io.sleep(wait)
    return _new_texts(bot, n0)


def _fallbacks(bot):
    try:
        return sum((bot.world()['walks']['fallbacks'] or {}).values())
    except Exception:  # noqa: BLE001 - a bot double without the explore world
        return 0


async def reach(bot, io, clock, npc, why, positions=None):
    """next to the NPC on foot from the temple (testers.py reach_npc: the Town Portal, the hall, the engine path; the Go to NPC button; the
    helper's `enter npc` last, counted). A helper teleport to a hub shop is a finding too: a person reaches it from its temple on foot.
    -> True when there"""
    st = stats_of(bot.results)
    n0 = _fallbacks(bot)
    ok = bool(await bot.reach_npc(clock, npc, '%s: %s' % (why, npc)))
    if ok and _fallbacks(bot) > n0:
        count(st['fallbacks'], '%s: %s' % (why, npc))
        if npc in HUB_SHOPS:
            p = (positions or {}).get(npc)
            _finding(bot, F_REACH, '%s: the walk from the temple did not arrive, the helper took the bot there%s' % (
                npc, ' (it stands at %d,%d,%d)' % (p['x'], p['y'], p['z']) if p else ''))
    return ok


def pt_of(bot):
    try:
        return bot.talker_of().lang == 'pt'
    except Exception:  # noqa: BLE001 - a bot of a run without the social hub
        return False


def _texts_check(bot, npc, lines, cat):
    sd = getattr(bot.args, 'server_dir', None) or SERVER
    table = pt_table(os.path.join(sd, PT_FILE)) if pt_of(bot) else None
    for kind, detail in text_findings(npc, lines, pt_of(bot), table, (cat.get(npc) or {}).get('msgs'), bot.name):
        _finding(bot, kind, detail)


async def gambler_visit(bot, io, gaps, gold, st):
    """a basic piece for each empty slot at the Gambler (his window as a player uses it), inside the budget; -> pieces bought"""
    row = npc_row(st, GAMBLER)
    reply = await io.request('gamble', 'open', {}, ('state',), 6.0)
    a = (reply or {}).get('data') if isinstance(reply, dict) else None
    if not isinstance(a, dict):
        await io.request('gamble', 'close', {}, [], 2.0)
        return 0
    row['windows'] += 1
    left = budget(gold, bot.level, bot.persona)
    got = 0
    try:
        for name in sorted(set(gaps)):
            cands = sorted((e for e in a.get('items') or [] if isinstance(e, dict) and not e.get('sold') and e.get('sn') == name
                            and 0 < int(e.get('p') or 0) <= left), key=lambda e: (int(e['p']), int(e.get('i') or 0)))
            if not cands:
                continue
            e = cands[0]
            before = await counts(bot)
            await io.sleep(0.4)   # gamble_config.lua requestMs: the next request of the window within 300 ms is dropped
            r = await io.request('gamble', 'buy', {'i': e['i'], 'w': a.get('w'), 'id': e.get('id')}, ('state', 'result'), 6.0)
            await io.sleep(1.0)
            again = await io.request('gamble', 'open', {}, ('state',), 6.0)
            b = (again or {}).get('data') if isinstance(again, dict) else None
            after = await counts(bot)
            sold = next((x for x in (b or {}).get('items') or [] if x.get('i') == e.get('i')), None) if isinstance(b, dict) else None
            paid = (before['gold'] - after['gold']) if before and after else None
            if sold is not None and sold.get('sold'):
                got += 1
                left -= int(e['p'])
                row['bought'] += 1
                row['gold_out'] += max(0, paid or 0)
                if paid is not None and paid != int(e['p']):
                    _finding(bot, F_PRICE, '%s: %s shown at %d gold, %d taken' % (GAMBLER, e.get('sn'), int(e['p']), paid))
                bot.results.log(bot, 'SHOP', 'bought a %s at the Gambler for %d gold' % (e.get('sn'), int(e['p'])))
            elif paid:
                _finding(bot, F_NO_ITEM, '%s: %d gold taken, the %s not marked sold' % (GAMBLER, paid, e.get('sn')))
            else:
                text = str(((r or {}).get('data') or {}).get('text') or '') if isinstance(r, dict) else ''
                count(st['refused'], '%s: %s' % (GAMBLER, (text or 'no answer')[:50]))
            if isinstance(b, dict):
                a = b
    finally:
        await io.request('gamble', 'close', {}, [], 2.0)
    return got


async def trade_visit(bot, io, npc, served, cat, protect, st, rng):
    """hi, trade, the window read, the buys and the sales proved one by one, bye. -> True when the window came (or the Loot Buyer had
    nothing to buy)"""
    row = npc_row(st, npc)
    n_all = bot.recent_n
    bot.shop_npc, bot.shop, bot.npc_spoke, bot.nothing_to_sell = npc, None, False, False
    opened = await bot.open_trade()
    window = bot.shop
    try:
        if not window:
            if bot.nothing_to_sell:
                count(st['refused'], '%s: carries nothing it buys' % npc)
                return True
            _finding(bot, F_WINDOW, '%s: hi and trade, no trade window (%s)' % (npc, 'it answered' if bot.npc_spoke else 'no answer to hi'))
            return bool(opened)
        row['windows'] += 1
        learn_window(cat, npc, window)
        for kind, detail in loop_findings(npc, window, cat) + floor_findings(npc, window, st.get('floor_rule')):
            _finding(bot, kind, detail)
        report = await bot.keep_report()
        c0 = await counts(bot)
        gold = c0['gold'] if c0 else int((report or {}).get('gold') or 0)
        for item, n, why in buy_plan(window, served, gold, bot.level, bot.persona):
            sid = server_id(cat, item['name'])
            before = await counts(bot, [sid] if sid else [])
            if before is None:
                break
            n0 = bot.recent_n
            bot.conn.send(TC.buy_packet(int(item['id']), int(item.get('sub') or 0), n))
            await bot.conn.w.drain()
            await io.sleep(1.2)
            texts = _new_texts(bot, n0)
            after = await counts(bot, [sid] if sid else [])
            if after is None:
                break
            what, found = buy_verdict(npc, item, n, before['gold'], after['gold'], before['n'].get(sid) if sid else None,
                                      after['n'].get(sid) if sid else None, texts)
            for kind, detail in found:
                _finding(bot, kind, detail)
            if what == 'bought':
                k = (after['n'].get(sid, 0) - before['n'].get(sid, 0)) if sid else n
                row['bought'] += max(0, k)
                row['gold_out'] += max(0, before['gold'] - after['gold'])
                bot.results.log(bot, 'SHOP', '%s: bought %dx %s (%s)' % (npc, max(0, k), item['name'], why))
            elif what == 'refused':
                count(st['refused'], '%s: %s' % (npc, (expected(texts) or '')[:50]))
        report = await bot.keep_report() or report
        plan = sell_plan(window, report, protect, bot.persona, rng)
        if plan:
            ids = sorted({p[3] for p in plan if p[3] is not None})[:8]
            before = await counts(bot, ids)
            n0 = bot.recent_n
            for item, packets, _, _ in plan:
                for _ in range(packets):
                    bot.conn.send(TC.sale_packet(int(item['id']), int(item.get('sub') or 0), TC.SELL_AMOUNT))
                    await bot.conn.w.drain()
                    await io.sleep(0.5)
            await io.sleep(1.0)
            texts = _new_texts(bot, n0)
            after = await counts(bot, ids)
            if before is not None and after is not None:
                kinds, gold_in, found = sell_verdict(npc, plan, before['gold'], after['gold'], before['n'], after['n'], texts)
                for kind, detail in found:
                    _finding(bot, kind, detail)
                row['kinds_sold'] += kinds
                row['sold'] += sum(k for k, _, _ in sold_lines(texts))
                row['gold_in'] += gold_in
                bot.results.log(bot, 'SHOP', '%s: sold %d kinds for %d gold' % (npc, kinds, gold_in))
        bot.conn.send(b'\x7c')   # the trade window closed
        return True
    finally:
        await _say(bot, io, 'bye', wait=0.5)
        bot.shop_npc = None
        _texts_check(bot, npc, _new_texts(bot, n_all), cat)


async def shop_errand(bot, io, clock, facts, cat, positions, protect, why=''):
    """O814: one shop errand of a bot: the NPC its wants name (nearest), on foot, the trade window or the Gambler's window, bye.
    facts: what testers.py read for wants() (potions, tools, gaps, level, bag, sells)"""
    st = stats_of(bot.results)
    if bot.name not in st['bots']:
        st['bots'].append(bot.name)
    rng = bot.rng()
    w = wants(facts, bot.persona)
    npc, served = pick_npc(w, cat, positions, _pos(bot), rng)
    for x in served:
        count(st['wants'], x[0])
    errand = '%s at %s' % (', '.join(x[3] for x in served) if served else 'a look at the window', npc)
    _view(bot, 'shops', errand, ['Walk to %s from the temple' % npc, 'hi, trade', 'Buy what it needs inside its gold budget',
                                 'Sell the loot it does not use', 'bye'], why)
    if not await reach(bot, io, clock, npc, 'shop', positions):
        return False
    row = npc_row(st, npc)
    row['visits'] += 1
    if npc == GAMBLER:
        await _say(bot, io, 'hi', True)
        c = await counts(bot)
        await gambler_visit(bot, io, [x[1] for x in served if x[0] == 'piece'], c['gold'] if c else 0, st)
        await _say(bot, io, 'bye', wait=0.5)
        return True
    return await trade_visit(bot, io, npc, served, cat, protect, st, rng)


async def conquest_visit(bot, io, gaps, fits, mem, st, cat):
    """Iselde Varrow: hi, wares (her window), the state, one purchase or conversion when it is useful, the state again, bye"""
    e = st['exchange']
    n_all = bot.recent_n
    await _say(bot, io, 'hi', True)
    said = await _say(bot, io, 'wares')
    if not [t for t in said if not str(t).startswith('[tester-')]:
        e['silent'] += 1
        _finding(bot, F_EX_SILENT, '%s: "wares" got no answer' % CONQUEST)
    try:
        reply = await io.request('conquest', 'open', {}, ('state',), 6.0)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            return False
        e['conquest_looks'] += 1
        mem['conquest'] = a
        pick = conquest_pick(a, bot.level, gaps, fits)
        if pick is None:
            e['no_offer'] += 1
            return True
        sid = pick.get('id') if pick['what'] == 'piece' else None
        c0 = await counts(bot, [sid] if sid else [])
        r = await io.request('conquest', 'buy', {'k': pick['k']}, ('result',), 6.0)
        await io.sleep(1.0)
        again = await io.request('conquest', 'open', {}, ('state',), 6.0)
        b = (again or {}).get('data') if isinstance(again, dict) else None
        c1 = await counts(bot, [sid] if sid else [])
        res = (r or {}).get('data') if isinstance(r, dict) else None
        h0 = c0['n'].get(sid) if (c0 and sid) else None
        h1 = c1['n'].get(sid) if (c1 and sid) else None
        what, found = conquest_verdict(pick, a, b, res, h0, h1)
        for kind, detail in found:
            _finding(bot, kind, detail)
        if what == 'traded':
            if pick['what'] == 'piece':
                e['conquest_trades'] += 1
                e['tokens'] += max(0, int(a.get('bal') or 0) - int((b or {}).get('bal') or 0))
            else:
                e['conversions'] += 1
            bot.results.log(bot, 'SHOP', '%s: %s' % (CONQUEST, pick['k']))
        elif what == 'refused':
            count(st['refused'], '%s: %s' % (CONQUEST, str((res or {}).get('text') or '')[:50]))
        if isinstance(b, dict):
            mem['conquest'] = b
        return True
    finally:
        await io.request('conquest', 'close', {}, [], 2.0)
        await _say(bot, io, 'bye', wait=0.5)
        _texts_check(bot, CONQUEST, _new_texts(bot, n_all), cat)


async def flask_visit(bot, io, mem, st, cat):
    """Veyra the Apothecary: hi, upgrade, the line she names when there are several, "yes" when the bot holds the potions she asks, bye"""
    e = st['exchange']
    n_all = bot.recent_n
    try:
        await _say(bot, io, 'hi', True)
        said = await _say(bot, io, 'upgrade')
        e['flask_looks'] += 1
        kind, data = flask_answer(said)
        if kind is None:
            if not [t for t in said if not str(t).startswith('[tester-')]:
                e['silent'] += 1
                _finding(bot, F_EX_SILENT, '%s: "upgrade" got no answer' % APOTHECARY)
            return True
        if kind == 'none':
            e['flask_none'] += 1
            mem['flask'] = None
            return True
        if kind == 'choose':
            held = []
            for key, n, mat in data:
                sid = server_id(cat, mat)
                c = await counts(bot, [sid]) if sid else None
                if c is not None and c['n'].get(sid, 0) >= n:
                    held.append((key, n, mat, sid, c['n'][sid]))
            if not held:
                mem['flask'] = data[0][1:]
                return True
            key, n, mat, sid, have = held[0]
            said = await _say(bot, io, key)
            k2, d2 = flask_answer(said)
            if k2 == 'offer':
                n, mat = d2
        else:
            n, mat = data
            sid = server_id(cat, mat)
            c = await counts(bot, [sid]) if sid else None
            have = c['n'].get(sid, 0) if c else None
            if have is None or have < n:
                mem['flask'] = (n, mat)   # she named it; the bot holds too few: the shop errand may buy them first
                return True
        c0 = await counts(bot, [sid])
        said = await _say(bot, io, 'yes')
        c1 = await counts(bot, [sid])
        what, found = flask_verdict(n, c0['n'].get(sid) if c0 else None, c1['n'].get(sid) if c1 else None, said)
        for kind2, detail in found:
            _finding(bot, kind2, detail)
        if what == 'upgraded':
            e['flask_upgrades'] += 1
            mem['flask'] = None
            bot.results.log(bot, 'SHOP', '%s: the Everfull flask upgraded for %d %s' % (APOTHECARY, n, mat))
        elif what == 'refused':
            count(st['refused'], '%s: %s' % (APOTHECARY, (expected(said) or ' | '.join(map(str, said)))[:50]))
        return True
    finally:
        await _say(bot, io, 'bye', wait=0.5)
        _texts_check(bot, APOTHECARY, _new_texts(bot, n_all), cat)


async def exchange_errand(bot, io, clock, npc, gaps, fits, mem, cat, positions, why=''):
    """O814: a visit to an exchange NPC on foot: Iselde Varrow's window or Veyra's flask talk"""
    st = stats_of(bot.results)
    if bot.name not in st['bots']:
        st['bots'].append(bot.name)
    if npc == CONQUEST:
        _view(bot, 'exchange', 'Conquest Tokens or shards at %s' % CONQUEST, ['Walk to %s' % CONQUEST, 'hi, wares: her window',
                                                                             'Buy a piece of its band or convert shards when useful',
                                                                             'The tokens and the counts before and after prove it', 'bye'], why)
    else:
        _view(bot, 'exchange', 'the Everfull flask upgrade at %s' % APOTHECARY, ['Walk to %s' % APOTHECARY, 'hi, upgrade',
                                                                                  'yes when it holds the potions she names', 'bye'], why)
    if not await reach(bot, io, clock, npc, 'exchange', positions):
        return False
    npc_row(st, npc)['visits'] += 1
    if npc == CONQUEST:
        return await conquest_visit(bot, io, gaps, fits, mem, st, cat)
    return await flask_visit(bot, io, mem, st, cat)
