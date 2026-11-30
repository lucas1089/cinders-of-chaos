#!/usr/bin/env python3
"""Tester bots that use the market and trade items with each other (O805, server/README.md "Bots use the market and trade (O805)";
tests: tester_trade_test.py).

The owner (2026-11-30): "Faça os bots usarem o mercado e trocarem itens entre eles." Before this the walking run (O803, O804) never
opened the market and never put an item in a trade window: only the closed check closed_market listed one item and bought it once.
This file holds the pure parts testers.py uses; the packets, the walks and the waits stay in testers.py.

  * market_rules(), history_rules(): the numbers of data/scripts/chaos/market_config.lua (listing fee, sales tax, gold price floor,
    active offers, durations, page size) and market_history_config.lua (sales before a typical price), read from the files; the
    stock numbers when a file is missing (named in the report). fee() and tax() are market_core.lua C.fee / C.tax
  * budget(): the gold a bot may spend: its bank above a potion reserve by level, a share of it, a cap per purchase
  * typical(), price_offer(), fair(): a price from the price history (the typical price, else the 7 day median, else the last sale),
    undercut a little, never under the NPC sell price the bots learned at the shops; a buy is fair against the same history
  * wants(), pick_buys(), pick_listings(), stale(), order_plan(): what a bot buys (potions it is short of, a gear piece of its class and
    level, the kinds of orb it uses), what it lists (1 to 3 items, a piece its class cannot wear first), the offers it cancels, the buy
    order it posts when nothing on the book fits
  * TradeHub: the run's market and trade book shared by the bots of one process: listings with their time (the browse rule), claims
    (two bots never buy one offer), the NPC prices, the deals between two bots, the sale notices waited for, the run's write cap, the
    findings and the counts of the report
  * Deal: one trade between two testers, its chat ("vendo X", "quanto?", "N gold", "fechado" / "caro, passo", "valeu") and the
    engine's trade window (0x7D request with the item, the partner's 0x7D with gold or an item, 0x7F accept on both sides), its states
  * pick_receiver(): a near tester of a class that can wear an item this bot's class cannot (the server's equip rules,
    tester_checks.load_equip_rules / equip_fits)
  * finding rules: fee_finding, tax_finding, sale_moved_finding, buy_moved_finding, browse_finding, refused_finding, history_finding,
    trade_findings (gold or an item not moved, duplicated, lost)
  * parse_trade(), trade_text(): what the client gets of a trade window (0x7D own offer, 0x7E counter offer, "... wants to trade with
    you.", "Trade cancelled.")
  * clean_statements(): the market book of the testers (realm 900000001) removed when a walking run ends, as closed mode does
  * report_lines(): the section "Market and trades (O805)"

Protocol 10.98 (the base TFS 1.4.2 engine; assumed, not read from its source here): client 0x7D request trade = position (u16 x, u16 y,
u8 z), u16 client id, u8 stack position, u32 creature id of the partner; 0x7E look in trade = u8 counter (1) or own (0), u8 index;
0x7F accept; 0x80 close. Server 0x7D = own offer, 0x7E = the partner's offer: string trader name, u8 item count, then each item
(u16 client id, u8 mark 0xFF, then a count byte for a stackable); 0x7F = the window closed. The partner's text "<name> wants to trade
with you." and "Trade cancelled." are the base engine's. An item in the opened backpack has the position (0xFFFF, 0x40, slot).

Standard library only.
"""
import os
import random
import re
import struct

import tester_explore as TE

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')
MARKET_FILE = os.path.join(CHAOS, 'market_config.lua')
HISTORY_FILE = os.path.join(CHAOS, 'market_history_config.lua')

# ------------------------------------------------------------------------------------------------ numbers
REALM = 900000001        # the testers' book (testers_core.lua K.REALM, market_core.lua TESTER_REALM, tester_closed.REALM)
RESERVE_MIN = 3000       # gold a bot always keeps in the bank for potions and the shops
RESERVE_PER_LEVEL = 40   # and this much more per level
SPEND_SHARE = 0.5        # of the bank above the reserve a market visit may spend
BUY_CAP = 200000         # gold one purchase may cost at most
UNDERCUT = (0.02, 0.08)  # an offer is the typical price less 2 to 8 %
NPC_MARKUP = (1.3, 2.0)  # with no history: the NPC sell price times this
NO_PRICE_GOLD = (300, 3000)   # nothing known of an item: a plain gold price in this range (the market floor is 100)
FAIR = 1.15              # a buy is fair at most 15 % over the typical price
FAIR_NO_HISTORY = 0.25   # with no history and no shop price: at most this share of the visit's budget
LIST_MAX = 3             # items a bot lists in one visit
BUY_MAX = 2              # offers a bot buys in one visit
ACTIVE_MAX = 4           # active offers of one bot in the testers' book (the server allows market_config maxActive)
BOOK_MAX = 200           # active tester offers in the run (100 bots must not flood the book)
WRITE_RATE = 30          # market writes (list, buy, cancel, order) a minute over all bots
WRITE_BURST = 6
STALE_AGE = 900.0        # seconds an offer of the run stays listed before its seller cancels it
ORDER_P = 0.3            # the share of visits short of potions that post a buy order when no offer fits
ORDER_MAX = 1            # buy orders a bot keeps
CLAIM_S = 60.0           # seconds a claim on an offer holds (a bot that went to buy it)
NOTICE_WAIT = 10.0       # seconds the seller's sale line or toast may take after a buy
WALLET_WAIT = 4.0        # seconds the seller's wallet may take to show the sale's gold
BROWSE_WAIT = 3.0        # seconds after a listing before browse must show it
TRADE_NEAR = 6           # tiles: two testers this near may trade
DEAL_BUDGET = 60.0       # seconds a deal may take from its first line to the close of the window
WINDOW_WAIT = 6.0        # seconds a trade window may take to open after 0x7D
CLOSE_WAIT = 6.0         # seconds after both accepted before the window must have closed
DECLINE_P = 0.15         # a buyer says no now and then, whatever the price
GIFT_POTIONS = 5         # a gift to a party member that ran out
DEALS_MAX = 20           # deals open at once in the run
TRADE_GAP = 240.0        # seconds between two deals one bot starts
ORBS_USED = 2            # kinds of orb a bot uses (the walking run never crafts: a seeded pick of the kinds it sees)
COINS = {2148: 1, 2152: 100, 2160: 10000}   # gold, platinum and crystal coins: their worth in gold (market_config blockedIds)
POTION_RE = re.compile(r'potion|flask|pot\b', re.I)
GEAR_CATS = ('weapon', 'shield', 'helmet', 'armor', 'legs', 'boots', 'jewel')

STOCK_MARKET = {'fee_pct': 1, 'min_fee': 100, 'max_fee': 1000000, 'coin_fee_gold': 100, 'tax_gold': 5, 'tax_coins': 5,
                'price_min': 100, 'price_max': 2000000000, 'max_active': 20, 'min_level': 8, 'durations': [1, 3, 7], 'page_size': 10,
                'source': 'the numbers of O805 (market_config.lua not found)'}
STOCK_HISTORY = {'min_samples': 5, 'source': 'the numbers of O805 (market_history_config.lua not found)'}


# ------------------------------------------------------------------------------------------------ the server's numbers
def _num(text, rx, default):
    m = re.search(rx, text)
    return int(m.group(1)) if m else default


def market_rules(path=MARKET_FILE):
    """the market's numbers of market_config.lua; the stock ones when the file is missing"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return dict(STOCK_MARKET)
    out = dict(STOCK_MARKET)
    fee = re.search(r'listingFee\s*=\s*\{([^}]*)\}', text)
    tax = re.search(r'\btax\s*=\s*\{([^}]*)\}', text)
    gold = re.search(r'\bgold\s*=\s*\{\s*min\s*=\s*(\d+)\s*,\s*max\s*=\s*(\d+)', text)
    dur = re.search(r'durations\s*=\s*\{([\d,\s]+)\}', text)
    if fee and tax and gold:
        f = fee.group(1)
        out.update(fee_pct=_num(f, r'pct\s*=\s*(\d+)', 1), min_fee=_num(f, r'minFee\s*=\s*(\d+)', 100),
                   max_fee=_num(f, r'maxFee\s*=\s*(\d+)', 1000000), coin_fee_gold=_num(f, r'coinFeeGold\s*=\s*(\d+)', 100),
                   tax_gold=_num(tax.group(1), r'gold\s*=\s*(\d+)', 5), tax_coins=_num(tax.group(1), r'coins\s*=\s*(\d+)', 5),
                   price_min=int(gold.group(1)), price_max=int(gold.group(2)),
                   max_active=_num(text, r'\bmaxActive\s*=\s*(\d+)', 20), min_level=_num(text, r'\bminLevel\s*=\s*(\d+)', 8),
                   page_size=_num(text, r'\bpageSize\s*=\s*(\d+)', 10), source='data/scripts/chaos/market_config.lua')
        if dur:
            out['durations'] = [int(x) for x in re.findall(r'\d+', dur.group(1))] or out['durations']
    return out


def history_rules(path=HISTORY_FILE):
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return dict(STOCK_HISTORY)
    m = re.search(r'minSamples\s*=\s*(\d+)', text)
    if not m:
        return dict(STOCK_HISTORY)
    return {'min_samples': int(m.group(1)), 'source': 'data/scripts/chaos/market_history_config.lua'}


def fee(rules, gold, coins=0):
    """market_core.lua C.fee: pct of the gold price (coins x coinFeeGold for a coins-only offer), at least minFee, at most maxFee"""
    gold, coins = int(gold or 0), int(coins or 0)
    base = gold if gold > 0 else coins * rules['coin_fee_gold']
    f = base * rules['fee_pct'] // 100
    return min(max(f, rules['min_fee']), rules['max_fee'])


def tax(rules, cur, price):
    """market_core.lua C.tax: (tax, net) of a sale, the tax rounded down"""
    price = int(price or 0)
    t = max(0, price * rules['tax_coins' if cur == 'coins' else 'tax_gold'] // 100)
    return t, price - t


# ------------------------------------------------------------------------------------------------ gold and prices
def budget(bank, level):
    """(reserve, spendable): the bank a bot keeps for its potions and shops, and what one market visit may spend"""
    reserve = RESERVE_MIN + RESERVE_PER_LEVEL * max(1, int(level or 1))
    spend = max(0, int(bank or 0) - reserve) * SPEND_SHARE
    return reserve, int(min(spend, 3 * BUY_CAP))


def typical(stats):
    """the price per unit the history gives: the server's typical price (enough sales), else the 7 day median, else the last sale; None"""
    if not isinstance(stats, dict):
        return None
    for k in ('typical', 'median7', 'last'):
        v = stats.get(k)
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return None


def nice(price):
    """a price a person types: two significant digits, never under 1"""
    p = max(1, int(price))
    if p < 100:
        return p
    step = 10 ** (len(str(p)) - 2)
    return p // step * step


def price_offer(stats, npc_sell, rng, rules, count=1):
    """(gold, why) of an offer of `count` units: the history's price undercut a little, or the NPC sell price times a markup, or a plain
    price; never under the NPC sell price nor the market's floor"""
    count = max(1, int(count or 1))
    t = typical(stats)
    floor_ = max(rules['price_min'], int(npc_sell or 0) * count)
    if t:
        cut = UNDERCUT[0] + (UNDERCUT[1] - UNDERCUT[0]) * rng.random()
        p, why = t * count * (1 - cut), 'the history (%d), %d %% under' % (round(t), round(100 * cut))
    elif npc_sell:
        k = NPC_MARKUP[0] + (NPC_MARKUP[1] - NPC_MARKUP[0]) * rng.random()
        p, why = npc_sell * count * k, 'no history: the NPC price %d x %.1f' % (npc_sell, k)
    else:
        p, why = rng.randint(*NO_PRICE_GOLD) * count, 'no history, no NPC price'
    p = nice(p)
    if p < floor_:
        p, why = floor_, why + ', raised to the floor %d' % floor_
    return min(int(p), rules['price_max']), why


def fair(price, stats, shop_buy, spend):
    """(True / False, why): a buy at `price` per unit against the history, the shop's own price, or the visit's budget"""
    t = typical(stats)
    if t:
        return price <= t * FAIR, '%d against the history %d' % (price, round(t))
    if shop_buy:
        return price < shop_buy, '%d against the shop %d' % (price, shop_buy)
    return price <= spend * FAIR_NO_HISTORY, '%d against a quarter of the budget %d' % (price, spend)


# ------------------------------------------------------------------------------------------------ what a bot wants
def orbs_used(index, names):
    """the kinds of orb a bot uses: ORBS_USED of the orb names it has seen, seeded by its index"""
    names = sorted(set(n for n in names or () if n))
    if len(names) <= ORBS_USED:
        return set(names)
    rng = random.Random(104729 * (int(index) + 1))
    return set(rng.sample(names, ORBS_USED))


def wants(row, me, fits=None):
    """(score, kind, why) of one Browse row for this bot, or None. me: {name, cls, level, potions_low, orbs (names it uses)};
    fits(item id, cls, level) -> True / False / None (the server's equip rules; None = no rule)"""
    if not isinstance(row, dict) or row.get('mine') or row.get('seller') == me.get('name'):
        return None
    name = str(row.get('name') or '')
    cat = row.get('cat') or ''
    level = int(me.get('level') or 1)
    if POTION_RE.search(name):
        if me.get('potions_low'):
            return 80.0, 'potion', 'short of potions'
        return None
    if cat == 'orb' or name.lower().endswith(' orb'):
        if name in (me.get('orbs') or ()):
            return 40.0, 'orb', 'an orb it uses'
        return None
    if cat in GEAR_CATS:
        ilvl = int(row.get('ilvl') or 0)
        f = fits(row.get('sid'), me.get('cls'), level) if fits else None
        if f is False:
            return None
        if ilvl and not (0.6 * level <= ilvl <= level):
            return None
        return 30.0 + min(20.0, ilvl / max(1.0, level) * 20.0) + (5 if f else 0), 'gear', 'a %s piece of its level (item level %d)' % (cat, ilvl)
    return None


def pick_buys(rows, me, hub, spend, stats_of, shop_buy, fits, now, rng):
    """[(row, why)] to buy now: wanted, not claimed by another bot, fair, within the budget, BUY_MAX at most, the best first"""
    scored = []
    for r in rows or []:
        w = wants(r, me, fits)
        if w is None or not r.get('gold') or hub.claimed(r.get('id'), me.get('name'), now):
            continue
        scored.append((-w[0], rng.random(), r, w))
    scored.sort(key=lambda x: (x[0], x[1]))
    out, left = [], int(spend)
    for _, _, r, (score, kind, why) in scored:
        if len(out) >= BUY_MAX:
            break
        price = int(r['gold'])
        unit = price / float(max(1, int(r.get('count') or 1)))
        ok, why2 = fair(unit, stats_of(r), shop_buy(r), spend)
        if not ok or price > left or price > BUY_CAP:
            continue
        out.append((r, '%s; %s' % (why, why2)))
        left -= price
    return out


def pick_listings(sellable, me, rng, room, fits=None, potion_ids=()):
    """the Sell tab rows a bot lists now (1 to LIST_MAX, at most `room`): never a potion it drinks, a coin or a row the server refuses
    (`why`); a piece its class cannot wear first, then the rest in a seeded order"""
    rows = []
    for r in sellable or []:
        if not isinstance(r, dict) or not r.get('ref') or r.get('why'):
            continue
        name = str(r.get('name') or '')
        if POTION_RE.search(name) or r.get('sid') in COINS or r.get('item') in potion_ids:
            continue
        f = fits(r.get('sid'), me.get('cls'), me.get('level')) if fits else None
        rows.append((0 if f is False else 1, rng.random(), r))
    rows.sort(key=lambda x: (x[0], x[1]))
    n = min(int(room), 1 + int(rng.random() * LIST_MAX))
    return [r for _, _, r in rows[:max(0, n)]]


def stale(active, listed_at, now, rules):
    """the ids of active offers of this bot to cancel: listed by this run over STALE_AGE s ago, or (not listed by the run) older than
    STALE_AGE by their time left"""
    out = []
    longest = max(rules['durations']) * 86400
    for o in active or []:
        oid = o.get('id')
        at = listed_at.get(oid)
        age = (now - at) if at is not None else (longest - int(o.get('left') or longest))
        if age > STALE_AGE:
            out.append(oid)
    return out


def order_plan(want, shop_buy, spend, rng, rules):
    """{sid, quantity, price, cur, days} of a buy order of potions under the shop price, or None"""
    if not want or not want.get('sid') or not shop_buy:
        return None
    price = max(rules['price_min'], nice(shop_buy * 0.8))
    if price >= shop_buy:
        return None
    qty = 5 + int(rng.random() * 16)
    while qty > 1 and price * qty + fee(rules, price * qty) > spend:
        qty -= 1
    if price * qty + fee(rules, price * qty) > spend:
        return None
    return {'sid': int(want['sid']), 'quantity': qty, 'price': price, 'cur': 'gold', 'days': min(rules['durations'])}


# ------------------------------------------------------------------------------------------------ findings
REFUSAL_OK = re.compile(r'no longer on the market|own offer|own account|busy|slow down|not on your market|cannot trade on the market|'
                        r'no longer where|already have \d+ active|not sold for that currency', re.I)


def fee_finding(bank_before, bank_after, price, rules):
    """the bank after a listing against the fee market_config says; None when it fits"""
    if bank_before is None or bank_after is None:
        return None
    want = fee(rules, price)
    got = bank_before - bank_after
    return None if got == want else 'listed for %d gold: the bank went down %d, market_config says the fee is %d' % (price, got, want)


def tax_finding(paid, taxed, rules, cur='gold'):
    """a sold row of My Offers: its tax against the config"""
    if not paid:
        return None
    want, _ = tax(rules, cur, paid)
    got = int(taxed or 0)
    return None if got == want else 'sold for %d: tax %d, market_config says %d' % (paid, got, want)


def sale_moved_finding(seller_before, seller_after, price, rules):
    """the seller's bank (its wallet) before the buy and the newest after it: + price - tax"""
    if seller_before is None or seller_after is None:
        return 'the seller\'s wallet was not read after the sale of %d' % price
    _, net = tax(rules, 'gold', price)
    got = seller_after - seller_before
    return None if got == net else 'sold for %d: the seller\'s bank moved %d, the sale pays %d' % (price, got, net)


def buy_moved_finding(bank_before, bank_after, price):
    if bank_before is None or bank_after is None:
        return None
    got = bank_before - bank_after
    return None if got == price else 'bought for %d: the buyer\'s bank went down %d' % (price, got)


def browse_finding(offer_id, rows, newer, page_size):
    """an offer listed a moment ago and not on the first Browse page sorted by newest, though fewer than a page were listed after it"""
    ids = {r.get('id') for r in rows or [] if isinstance(r, dict)}
    if offer_id in ids or newer >= page_size:
        return None
    return 'offer %s not on the first Browse page (newest first), %d listed after it' % (offer_id, newer)


def refused_finding(text, bank, price):
    """a buy refused while the bank held the price, for a reason other than a race or a rule"""
    t = str(text or '')
    if bank is None or bank < price or REFUSAL_OK.search(t):
        return None
    return 'refused with %d gold in the bank for a price of %d: %s' % (bank, price, t[:80])


def history_finding(before, after):
    """the price history of an item key after its sale: one sale more in the 7 days"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    b, a = int(before.get('n7') or 0), int(after.get('n7') or 0)
    return None if a > b else 'the 7 day sales of the key stayed %d after a sale' % a


def trade_findings(deal):
    """[(kind, detail)] of a finished deal from the counts both bots read before and after (`!tester count`): the item and the payment
    moved by the right amount, nothing came twice or vanished. A side whose read failed is not judged"""
    out = []
    b, a = deal.before, deal.after
    s, r = deal.seller, deal.buyer
    if not all(k in b and k in a for k in (s, r)):
        return out

    def n(side, who, item):
        return int((side.get(who) or {}).get(item, 0) or 0)
    item, cnt = deal.item_id, int(deal.count or 1)
    if item:
        give = n(b, s, item) - n(a, s, item)
        take = n(a, r, item) - n(b, r, item)
        if give == 0 and take == 0:
            out.append(('an item not moved after a trade', '%s gave %s x%d to %s: no count moved' % (s, deal.item_name, cnt, r)))
        elif take > give:
            out.append(('an item duplicated in a trade', '%s gave %d of %s, %s got %d' % (s, give, deal.item_name, r, take)))
        elif take < give:
            out.append(('an item lost in a trade', '%s gave %d of %s, %s got %d' % (s, give, deal.item_name, r, take)))
    if deal.pay_gold:
        got = n(a, s, 'money') - n(b, s, 'money')
        paid = n(b, r, 'money') - n(a, r, 'money')
        if got == 0 and paid == 0:
            out.append(('gold not moved after a trade', '%s paid %d gold to %s: no gold moved' % (r, deal.pay_gold, s)))
        elif got != paid:
            out.append(('gold duplicated or lost in a trade', '%s paid %d, %s got %d (asked %d)' % (r, paid, s, got, deal.pay_gold)))
    elif deal.pay_item:
        give = n(b, r, deal.pay_item) - n(a, r, deal.pay_item)
        take = n(a, s, deal.pay_item) - n(b, s, deal.pay_item)
        if give != take:
            out.append(('an item lost in a trade' if take < give else 'an item duplicated in a trade',
                        '%s gave %d of item %d, %s got %d' % (r, give, deal.pay_item, s, take)))
    return out


# ------------------------------------------------------------------------------------------------ deals between two bots
STATES = ('proposed', 'asked', 'priced', 'agreed', 'offered', 'countered', 'accepted', 'done', 'declined', 'failed')
OPEN_STATES = ('proposed', 'asked', 'priced', 'agreed', 'offered', 'countered', 'accepted')


class Deal:
    """one trade between two testers. kind: 'sale' (the item for gold or an item), 'handoff' (a piece the seller's class cannot wear,
    to a class that can, for gold), 'gift' (potions to a party member that ran out; the receiver puts its cheapest item, as the
    engine needs an item on both sides). The seller drives the window; the buyer pays"""

    def __init__(self, did, kind, seller, buyer, item, now, ask=0):
        self.id = did
        self.kind = kind
        self.seller, self.buyer = seller, buyer
        self.item = dict(item or {})          # the seller's backpack row: i, id (server), cid (client), n, name
        self.item_id = self.item.get('id')
        self.item_name = self.item.get('name') or 'item %s' % self.item_id
        self.count = int(self.item.get('n') or 1)
        self.ask = int(ask or 0)
        self.state = 'proposed'
        self.at = now
        self.moved_at = now
        self.why = ''
        self.pay_gold = 0      # the worth of the coin stack the buyer put
        self.pay_item = None   # the server id of the item the buyer put, when no coins
        self.window = {}       # name -> when its own offer showed (0x7D)
        self.counter = {}      # name -> when the other's offer showed (0x7E)
        self.accepted = {}     # name -> when it sent 0x7F
        self.closed_at = None  # the server closed the window (0x7F or a cancel text)
        self.cancelled = False
        self.before, self.after = {}, {}

    def role(self, name):
        return 'seller' if name == self.seller else 'buyer' if name == self.buyer else None

    def other(self, name):
        return self.buyer if name == self.seller else self.seller

    def is_open(self):
        return self.state in OPEN_STATES

    def go(self, state, now, why=''):
        self.state = state
        self.moved_at = now
        if why:
            self.why = why

    def turn(self, name):
        """True when it is `name`'s move"""
        s = self.state
        if s in ('asked', 'agreed'):
            return name == self.seller
        if s in ('proposed', 'priced', 'offered'):
            return name == self.buyer
        if s == 'countered':
            return name not in self.accepted
        return False

    def late(self, now):
        return now - self.at > DEAL_BUDGET

    def label(self):
        return '%s %s x%d %s -> %s%s' % (self.kind, self.item_name, self.count, self.seller, self.buyer,
                                        (' for %d gold' % (self.pay_gold or self.ask)) if (self.pay_gold or self.ask) else '')


def buyer_says_yes(deal, spend, value, rng):
    """(True / False, why) of the buyer at the priced step: a gift is always taken; else the price within the budget and the item's
    worth to it (the history or the shop), and no now and then"""
    if deal.kind == 'gift':
        return True, 'a gift'
    if rng.random() < DECLINE_P:
        return False, 'not now'
    if deal.ask > spend:
        return False, 'over its budget (%d)' % spend
    if value and deal.ask > value * FAIR:
        return False, 'dear: %d against %d' % (deal.ask, round(value))
    return True, 'fair'


def pick_receiver(item_id, me, others, fits):
    """a near tester (TRADE_NEAR tiles, the same floor) whose class at its level can wear `item_id` while mine cannot; the nearest.
    others: [{name, cls, level, pos, free}]. None when the rules say nothing of the item or nobody near fits"""
    if not fits or fits(item_id, me.get('cls'), me.get('level')) is not False:
        return None
    rows = []
    for o in others or []:
        if not o.get('free') or o.get('name') == me.get('name'):
            continue
        d = _tiles(me.get('pos'), o.get('pos'))
        if d is None or d > TRADE_NEAR:
            continue
        if fits(item_id, o.get('cls'), o.get('level')) is True:
            rows.append((d, o['name']))
    rows.sort()
    return rows[0][1] if rows else None


def _tiles(a, b):
    if not a or not b or a[2] != b[2]:
        return None
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def pay_stack(rows, ask):
    """the buyer's coin row to put for a price: the smallest stack worth at least the price, else the biggest (a person rounds up);
    rows: `!tester bag` rows ({i, id, cid, n, k}). -> (row, worth) or (None, 0)"""
    coins = [(COINS[r['id']] * int(r.get('n') or 1), r) for r in rows or [] if isinstance(r, dict) and r.get('id') in COINS]
    if not coins:
        return None, 0
    enough = sorted([c for c in coins if c[0] >= ask], key=lambda c: c[0])
    w, r = enough[0] if enough else max(coins, key=lambda c: c[0])
    return r, w


def cheapest(rows, keep=()):
    """the buyer's cheapest row to put when it pays with no coin: junk first, then a sell row; never a container, a supply it keeps
    or a worn kind"""
    order = {'junk': 0, 'sell': 1}
    rows = [r for r in rows or [] if isinstance(r, dict) and r.get('k') in order and r.get('id') not in keep]
    rows.sort(key=lambda r: (order[r['k']], r.get('i', 0)))
    return rows[0] if rows else None


# ------------------------------------------------------------------------------------------------ the run's book
def new_trade(rules=None, closed_on=None):
    rules = rules or STOCK_MARKET
    return {'market': {'visits': 0, 'listed': 0, 'sold': 0, 'bought': 0, 'cancelled': 0, 'orders': 0, 'order_cancels': 0,
                       'gold_in': 0, 'gold_out': 0, 'fees': 0, 'taxes': 0, 'refused': {}, 'held': {}, 'browsed': 0, 'priced': 0,
                       'coin_offers': 0},
            'trades': {'started': 0, 'done': 0, 'declined': 0, 'failed': 0, 'kinds': {}, 'items': 0, 'gold': 0, 'why_no': {}},
            'rules': 'listing fee %d %% (%d to %d gold), tax %d %%, floor %d gold (%s)' % (
                rules['fee_pct'], rules['min_fee'], rules['max_fee'], rules['tax_gold'], rules['price_min'], rules['source']),
            'closed': closed_on, 'findings': {}}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


class WriteCap:
    """the run's market writes over all bots: WRITE_RATE a minute in a bucket of WRITE_BURST"""

    def __init__(self, rate=WRITE_RATE, burst=WRITE_BURST):
        self.rate, self.burst = float(rate), float(burst)
        self.tokens, self.at = float(burst), None
        self.dropped = 0

    def take(self, now):
        if self.at is not None:
            self.tokens = min(self.burst, self.tokens + (now - self.at) * self.rate / 60.0)
        self.at = now
        if self.tokens < 1.0:
            self.dropped += 1
            return False
        self.tokens -= 1.0
        return True


class TradeHub:
    """the market and the trades of the bots of one run (one per process)"""

    def __init__(self, stats=None, rules=None, hist=None, rng=None):
        self.rules = rules or dict(STOCK_MARKET)
        self.hist = hist or dict(STOCK_HISTORY)
        self.stats = stats if stats is not None else new_trade(self.rules)
        self.cap = WriteCap()
        self.rng = rng or random.Random(7877)
        self.listings = {}     # offer id -> {seller, at, gold, name, sid}
        self.claims = {}       # offer id -> (bot, until)
        self.npc_sell = {}     # client id -> what an NPC pays for one
        self.npc_buy = {}      # client id -> what an NPC asks for one
        self.potion_ids = set()   # client ids of potions seen at the shops
        self.potion_names = {}    # client id -> its shop name (a buy order names the item kind)
        self.short = {}           # bot -> when it said it ran out of potions (O804 "to sem pot")
        self.orb_names = set()
        self.deals = {}        # deal id -> Deal
        self.of = {}           # bot -> deal id (one open deal a bot)
        self.notices = []      # [{seller, offer, at, name}]: a sale line or toast the seller should get
        self.deal_seq = 0
        self.last_deal = {}    # bot -> when it last started a deal

    # -- the book
    def active(self, seller=None):
        return [k for k, v in self.listings.items() if seller is None or v['seller'] == seller]

    def room(self, seller):
        if len(self.listings) >= BOOK_MAX:
            return 0
        return max(0, min(ACTIVE_MAX, self.rules['max_active']) - len(self.active(seller)))

    def listed(self, oid, seller, now, gold, name, sid=None):
        self.listings[oid] = {'seller': seller, 'at': now, 'gold': int(gold), 'name': name, 'sid': sid}
        m = self.stats['market']
        m['listed'] += 1

    def newer_than(self, oid):
        at = (self.listings.get(oid) or {}).get('at')
        return 0 if at is None else len([1 for v in self.listings.values() if v['at'] > at])

    def gone(self, oid):
        self.listings.pop(oid, None)
        self.claims.pop(oid, None)

    def claim(self, oid, bot, now):
        c = self.claims.get(oid)
        if c is not None and c[0] != bot and c[1] > now:
            return False
        self.claims[oid] = (bot, now + CLAIM_S)
        return True

    def claimed(self, oid, bot, now):
        c = self.claims.get(oid)
        return c is not None and c[0] != bot and c[1] > now

    def learn_shop(self, items):
        """the NPC trade window's rows: the prices the bots know"""
        for i in items or []:
            cid = i.get('id')
            if not cid:
                continue
            if i.get('sell'):
                self.npc_sell[cid] = max(self.npc_sell.get(cid, 0), int(i['sell']))
            if i.get('buy'):
                self.npc_buy[cid] = int(i['buy']) if cid not in self.npc_buy else min(self.npc_buy[cid], int(i['buy']))
            if POTION_RE.search(str(i.get('name') or '')):
                self.potion_ids.add(cid)
                self.potion_names[cid] = str(i.get('name'))

    def learn_rows(self, rows):
        for r in rows or []:
            name = str((r or {}).get('name') or '')
            if (r or {}).get('cat') == 'orb' or name.lower().endswith(' orb'):
                self.orb_names.add(name)

    # -- sale notices
    def expect_notice(self, seller, oid, name, now):
        self.notices.append({'seller': seller, 'offer': oid, 'name': name, 'at': now})
        del self.notices[:-200]

    def noticed(self, seller, text=None):
        """the seller got a sale line or toast: the oldest notice of that seller (its item's name in the text when given) is met"""
        for i, n in enumerate(self.notices):
            if n['seller'] == seller and (text is None or n['name'].lower() in str(text).lower()):
                del self.notices[i]
                return True
        return False

    def due_notices(self, now, online):
        out, keep = [], []
        for n in self.notices:
            if now - n['at'] <= NOTICE_WAIT:
                keep.append(n)
            elif online(n['seller']):
                out.append(n)
        self.notices = keep
        return out

    # -- deals
    def deal_of(self, name):
        d = self.deals.get(self.of.get(name))
        return d if d is not None and d.is_open() else None

    def may_deal(self, name, now):
        return self.deal_of(name) is None and now - self.last_deal.get(name, -1e9) >= TRADE_GAP and \
            len([d for d in self.deals.values() if d.is_open()]) < DEALS_MAX

    def start(self, kind, seller, buyer, item, now, ask=0):
        if self.deal_of(seller) is not None or self.deal_of(buyer) is not None:
            return None
        self.deal_seq += 1
        d = Deal(self.deal_seq, kind, seller, buyer, item, now, ask)
        self.deals[d.id] = d
        self.of[seller] = self.of[buyer] = d.id
        self.last_deal[seller] = now
        t = self.stats['trades']
        t['started'] += 1
        count(t['kinds'], kind)
        return d

    def end(self, d, state, now, why=''):
        if not d.is_open():
            return
        d.go(state, now, why)
        t = self.stats['trades']
        if state == 'done':
            t['done'] += 1
            t['items'] += d.count
            t['gold'] += d.pay_gold
        elif state == 'declined':
            t['declined'] += 1
            count(t['why_no'], (why or 'no').split(':')[0])
        else:
            t['failed'] += 1
            count(t['why_no'], (why or 'failed').split(':')[0])
        for n in (d.seller, d.buyer):
            if self.of.get(n) == d.id:
                self.of.pop(n, None)
        if len(self.deals) > 400:
            for k in sorted(k for k, v in self.deals.items() if not v.is_open())[:200]:
                self.deals.pop(k, None)

    def drop(self, name, now, why):
        """`name` logged out or a check took it: its open deal ends"""
        d = self.deal_of(name)
        if d is not None:
            self.end(d, 'failed', now, why)

    def finding(self, kind, bot, detail, pos=None):
        TE.add_finding(self.stats, kind, pos, detail, bot)


# ------------------------------------------------------------------------------------------------ needs
def needs(state, persona):
    """{behaviour: (score, why)} of the market and trades, added to tester_explore.needs. state: deal_turn (a deal waits for this bot's
    move), deal_label, market_ok (level and the book allow it), since_market (seconds), bag (0..1), unusable (pieces its class cannot
    wear), sellable (rows worth listing, a guess from the bag), potions_low, gift_to (a party member that ran out of potions), near
    (testers near), in_town"""
    m = (persona or {}).get('mix') or {'trader': 0.25, 'social': 0.25}
    trader = float(m.get('trader', 0.25))
    social = float(m.get('social', 0.25))
    s = dict(state or {})
    out = {}
    if s.get('deal_turn'):
        out['trade'] = (93.0, 'a trade waits for its move: %s' % (s.get('deal_label') or ''))
    elif s.get('gift_to'):
        out['trade'] = (70.0, '%s ran out of potions: gives some' % s['gift_to'])
    elif s.get('unusable') and int(s.get('near') or 0) > 0:
        out['trade'] = (20.0 + 35.0 * trader + 10.0 * social, '%d pieces its class cannot wear and a tester near: offers one' % s['unusable'])
    elif int(s.get('near') or 0) > 0 and s.get('in_town'):
        out['trade'] = (3.0 + 20.0 * trader, 'a tester near in town: a trade (trader share %d %%)' % round(100 * trader))
    if s.get('market_ok'):
        since = s.get('since_market')
        ago = 25.0 if since is None else min(25.0, float(since) / 40.0)
        out['market'] = (5.0 + 55.0 * trader + ago + 15.0 * float(s.get('bag') or 0) + (12.0 if s.get('potions_low') else 0.0),
                         'the market at the depot (trader share %d %%, bag %d %%%s)' % (
                             round(100 * trader), round(100 * float(s.get('bag') or 0)), ', short of potions' if s.get('potions_low') else ''))
    return {k: (round(v, 2), why) for k, (v, why) in out.items()}


# ------------------------------------------------------------------------------------------------ chat of a deal
LINES = {
    'sell_offer': {'pt': ['vendo {item}', 'alguem quer {item}?', 'to vendendo {item}'], 'en': ['selling {item}', 'wts {item}', 'anyone want {item}?']},
    'ask_price': {'pt': ['quanto?', 'qnto?', 'quanto custa?'], 'en': ['how much?', 'price?', 'how much for it?']},
    'price': {'pt': ['{price} gold', 'faco por {price}', '{price} e seu'], 'en': ['{price} gold', '{price} and it is yours', 'for {price}']},
    'deal': {'pt': ['fechado', 'fechou', 'bora, abre o trade'], 'en': ['deal', 'ok deal', 'open trade']},
    'no_deal': {'pt': ['caro, passo', 'agora nao, vlw', 'passo dessa'], 'en': ['too much, pass', 'no thanks', 'pass']},
    'gift': {'pt': ['toma pot', 'pega umas pot', 'segura essas pot'], 'en': ['here, pots', 'take some pots', 'pots for you']},
    'thanks_trade': {'pt': ['valeu', 'vlw', 'tmj'], 'en': ['ty', 'thanks', 'thx']},
}
DEAL_TEXTS = {t.lower() for k in LINES.values() for lang in k.values() for t in lang if '{' not in t}
DEAL_RX = re.compile(r'^(vendo|to vendendo|alguem quer|selling|wts|anyone want|faco por|for \d|\d+ gold|\d+ e seu|\d+ and it is)', re.I)


def deal_line(kind, lang, rng, **kw):
    rows = (LINES.get(kind) or {}).get(lang) or (LINES.get(kind) or {}).get('en') or []
    if not rows:
        return None
    t = rng.choice(rows)
    for k, v in kw.items():
        t = t.replace('{%s}' % k, str(v))
    return re.sub(r'\s+', ' ', t).strip()[:60]


def is_deal_line(text):
    """True for a line of a deal: no other bot answers it (the partner answers by the deal, not by tester_social.reply_to)"""
    t = str(text or '').strip().lower()
    return t in DEAL_TEXTS or DEAL_RX.search(t) is not None


# ------------------------------------------------------------------------------------------------ packets
def pkt_request(slot, client_id, partner_cid):
    """0x7D: the item at backpack slot `slot` (container 0) to the partner"""
    return b'\x7d' + struct.pack('<HHB', 0xFFFF, 0x40, int(slot)) + struct.pack('<HB', int(client_id), int(slot)) + struct.pack('<I', int(partner_cid))


def pkt_look(counter, index=0):
    return b'\x7e' + bytes([1 if counter else 0, int(index)])


PKT_ACCEPT = b'\x7f'
PKT_CLOSE = b'\x80'
NAME_RX = rb'[A-Za-z][A-Za-z \'-]{1,29}'


def parse_trade(plain, names):
    """the trade windows of a decrypted message: [('own' | 'counter', trader name, item count, first client id)] for the names given
    (the testers of the run; a name keeps a stray byte from matching)"""
    out = []
    for name in names or ():
        b = name.encode('latin-1', 'replace')
        for op, kind in ((b'\x7d', 'own'), (b'\x7e', 'counter')):
            key = op + struct.pack('<H', len(b)) + b
            i = plain.find(key)
            while i >= 0:
                j = i + len(key)
                if j + 3 <= len(plain) and 1 <= plain[j] <= 36:
                    out.append((kind, name, plain[j], plain[j + 1] | plain[j + 2] << 8))
                i = plain.find(key, i + 1)
    return out


WANTS_RE = re.compile(r'^(.+?) wants to trade with you\.?$', re.I)
CANCEL_RE = re.compile(r'^Trade cancelled\.?$|^Troca cancelada\.?$', re.I)
SOLD_RE = re.compile(r'bought your|comprou (?:seu|sua|o seu|a sua)', re.I)


def trade_text(text):
    """('wants', name) | ('cancelled', None) | ('sold', None) | None of a server text"""
    t = str(text or '').strip()
    m = WANTS_RE.match(t)
    if m:
        return 'wants', m.group(1).strip()
    if CANCEL_RE.match(t):
        return 'cancelled', None
    if SOLD_RE.search(t):
        return 'sold', None
    return None


# ------------------------------------------------------------------------------------------------ the clean-up
def clean_statements(present):
    """the testers' market book (offer modifiers, offers, buy orders, price history) of realm REALM, as tester_closed.clean_statements
    removes it; nothing else (a walking run makes no guild, war or arena row)"""
    present = set(present)
    st = []
    if 'chaos_market_offers' in present:
        if 'chaos_market_offer_mods' in present:
            st.append("DELETE FROM `chaos_market_offer_mods` WHERE `offer_id` IN (SELECT `id` FROM `chaos_market_offers` "
                      "WHERE `realm` = %d);" % REALM)
        st.append("DELETE FROM `chaos_market_offers` WHERE `realm` = %d;" % REALM)
    if 'chaos_market_orders' in present:
        st.append("DELETE FROM `chaos_market_orders` WHERE `realm` = %d;" % REALM)
    for t in ('chaos_market_history', 'chaos_market_history_daily'):
        if t in present:
            st.append("DELETE FROM `%s` WHERE `realm` = %d;" % (t, REALM))
    return st


# ------------------------------------------------------------------------------------------------ the report
def report_lines(trade):
    """the section "Market and trades (O805)" (trade: run.json `trade`)"""
    if not trade:
        return []
    m = trade.get('market') or {}
    t = trade.get('trades') or {}
    out = ['== Market and trades (O805)']
    if trade.get('closed') is False:
        out.append('  closed test mode was off: the bots browsed and read prices only (the server refuses a tester\'s list, buy, order and'
                   ' fill without it); admin app Comandos > Ações rápidas > Testers e bots > Testers > Modo fechado > Ligar')
    out.append('  market visits %d: offers listed %d (coin prices %d), sold %d, bought %d, cancelled %d; buy orders %d (cancelled %d);'
               ' browse pages %d, price looks %d' % (m.get('visits', 0), m.get('listed', 0), m.get('coin_offers', 0), m.get('sold', 0),
                                                     m.get('bought', 0), m.get('cancelled', 0), m.get('orders', 0), m.get('order_cancels', 0),
                                                     m.get('browsed', 0), m.get('priced', 0)))
    out.append('  gold through the market: %d paid for offers, %d received by sellers; listing fees %d, sales tax %d (rules: %s)' % (
        m.get('gold_out', 0), m.get('gold_in', 0), m.get('fees', 0), m.get('taxes', 0), trade.get('rules', '?')))
    held = m.get('held') or {}
    if held:
        out.append('  held back: ' + ', '.join('%s %d' % (k, held[k]) for k in sorted(held, key=lambda k: (-held[k], k))))
    rf = m.get('refused') or {}
    if rf:
        out.append('  refusals of the server: ' + ', '.join('%s %d' % (k, rf[k]) for k in sorted(rf, key=lambda k: (-rf[k], k))[:8]))
    kinds = t.get('kinds') or {}
    out.append('  trades between bots: started %d (%s), done %d, declined %d, failed %d; items moved %d, gold paid %d' % (
        t.get('started', 0), ', '.join('%s %d' % (k, kinds[k]) for k in sorted(kinds)) or 'none', t.get('done', 0), t.get('declined', 0),
        t.get('failed', 0), t.get('items', 0), t.get('gold', 0)))
    wn = t.get('why_no') or {}
    if wn:
        out.append('  why not done: ' + ', '.join('%s %d' % (k, wn[k]) for k in sorted(wn, key=lambda k: (-wn[k], k))[:8]))
    fs = trade.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
