#!/usr/bin/env python3
"""Tests of tester_trade.py (O805, server/README.md "Bots use the market and trade (O805)"): the market numbers read from the server, fee and
tax, the budget, prices from the history, what a bot buys and lists, stale offers, buy orders, every finding rule, deals and their turns,
the receiver of a piece another class can wear, the coin stack a buyer puts, the run's book (room, claims, notices, deals), the needs, the
deal lines, the packets and texts of the trade window, the clean-up, the report, determinism; then the wiring in testers.py on fake bots:
a market visit that lists and one that buys on a fake market (the fee, the seller's wallet, the sale toast, the history), a fee that
differs from market_config, a whole trade between two bots on a fake trade window, an item the server duplicates, the staff map, the
needs in decide.

Run: python3 -I server/tools/tester_trade_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_trade as TT  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


class Rng:
    """a fixed rng: random() returns `v`, choice the first"""

    def __init__(self, v=0.5):
        self.v = v

    def random(self):
        return self.v

    def choice(self, rows):
        return rows[0]

    def randint(self, a, b):
        return a

    def sample(self, rows, k):
        return list(rows)[:k]


# ---------------------------------------------------------------- the server's numbers
R = TT.market_rules()
eq((R['fee_pct'], R['min_fee'], R['max_fee'], R['tax_gold'], R['price_min'], R['max_active'], R['min_level'], R['page_size']),
   (1, 100, 1000000, 5, 100, 20, 8, 10), 'market_config.lua: fee 1 % (100 to 1,000,000), tax 5 %, floor 100, 20 active, level 8, page 10')
eq(R['durations'], [1, 3, 7], 'durations of market_config.lua')
ok(R['source'].endswith('market_config.lua'), 'read from the server file')
eq(TT.market_rules('/nonexistent/market_config.lua')['source'], TT.STOCK_MARKET['source'], 'no file: the stock numbers, named')
eq(TT.history_rules()['min_samples'], 5, 'market_history_config.lua minSamples')
eq(TT.fee(R, 5000), 100, 'fee: 1 % of 5000 is 50, the minimum is 100')
eq(TT.fee(R, 250000), 2500, 'fee: 1 % of 250000')
eq(TT.fee(R, 10 ** 9), 1000000, 'fee: the maximum')
eq(TT.fee(R, 0, 30), 100, 'a coin-only offer: 30 x 100 gold = 3000, 1 % is 30, the minimum 100')
eq(TT.tax(R, 'gold', 1999), (99, 1900), 'tax 5 % rounded down')

# ---------------------------------------------------------------- gold and prices
eq(TT.budget(10000, 100), (7000, 1500), 'reserve 3000 + 40 x 100, half the rest')
eq(TT.budget(1000, 100), (7000, 0), 'under the reserve: nothing to spend')
eq(TT.budget(10 ** 9, 10)[1], 3 * TT.BUY_CAP, 'a visit spends at most three purchases')
eq(TT.typical({'typical': 0, 'median7': 480, 'last': 300}), 480.0, 'no typical price: the 7 day median')
eq(TT.typical({'last': 300}), 300.0, 'then the last sale')
eq(TT.typical(None), None, 'no history')
eq((TT.nice(87), TT.nice(1234), TT.nice(98765)), (87, 1200, 98000), 'prices a person types')
g, why = TT.price_offer({'typical': 1000}, None, Rng(0.5), R)
eq(g, 950, 'history 1000, 5 % under')
ok('history' in why, 'why names the history')
g, why = TT.price_offer({'typical': 100}, 300, Rng(0.5), R, 2)
eq(g, 600, 'never under the NPC sell price of the stack')
ok('floor' in why, 'why names the floor')
g, _ = TT.price_offer(None, 200, Rng(0.0), R)
eq(g, 260, 'no history: the NPC price x 1.3')
g, _ = TT.price_offer(None, None, Rng(0.5), R)
eq(g, TT.NO_PRICE_GOLD[0], 'nothing known: a plain price')
ok(TT.price_offer(None, None, Rng(0.5), R)[0] >= R['price_min'], 'never under the market floor')
eq(TT.fair(1100, {'typical': 1000}, None, 0)[0], True, '10 % over the history is fair')
eq(TT.fair(1200, {'typical': 1000}, None, 0)[0], False, '20 % over is not')
eq(TT.fair(90, None, 100, 0)[0], True, 'under the shop price')
eq(TT.fair(100, None, 100, 0)[0], False, 'the shop price itself: buy at the shop')
eq(TT.fair(300, None, None, 1000)[0], False, 'nothing known: at most a quarter of the budget')

# ---------------------------------------------------------------- what a bot wants
names = ['Ember Orb', 'Frost Orb', 'Void Orb', 'Storm Orb']
eq(TT.orbs_used(3, names), TT.orbs_used(3, list(reversed(names))), 'the orbs a bot uses: seeded, not by order')
eq(len(TT.orbs_used(3, names)), TT.ORBS_USED, 'two kinds')
eq(TT.orbs_used(1, ['Ember Orb']), {'Ember Orb'}, 'fewer kinds than it uses: all')
me = {'name': 'Tester Bbb', 'cls': 'Ranger', 'level': 100, 'potions_low': True, 'orbs': {'Ember Orb'}}
eq(TT.wants({'name': 'great health potion', 'gold': 900}, me)[1], 'potion', 'short of potions: a potion')
eq(TT.wants({'name': 'great health potion', 'gold': 900}, dict(me, potions_low=False)), None, 'not short: no potion')
eq(TT.wants({'name': 'Ember Orb', 'cat': 'orb'}, me)[1], 'orb', 'an orb it uses')
eq(TT.wants({'name': 'Frost Orb', 'cat': 'orb'}, me), None, 'an orb it does not use')
eq(TT.wants({'name': 'Leather Armor', 'cat': 'armor', 'ilvl': 80, 'sid': 1}, me)[1], 'gear', 'a piece of its level')
eq(TT.wants({'name': 'Leather Armor', 'cat': 'armor', 'ilvl': 30, 'sid': 1}, me), None, 'a piece far under its level')
eq(TT.wants({'name': 'Leather Armor', 'cat': 'armor', 'ilvl': 80, 'sid': 1}, me, lambda i, c, l: False), None, 'a piece its class cannot wear')
eq(TT.wants({'name': 'great health potion', 'seller': 'Tester Bbb'}, me), None, 'never its own offer')
eq(TT.wants({'name': 'great health potion', 'mine': True}, me), None, 'never a row marked mine')

hub = TT.TradeHub(rng=random.Random(1))
rows = [{'id': 1, 'name': 'great health potion', 'gold': 900, 'count': 10, 'seller': 'Tester Ccc'},
        {'id': 2, 'name': 'Ember Orb', 'cat': 'orb', 'gold': 500, 'count': 1, 'seller': 'Tester Ccc'},
        {'id': 3, 'name': 'Leather Armor', 'cat': 'armor', 'ilvl': 90, 'sid': 7, 'gold': 2000, 'count': 1, 'seller': 'Tester Ccc'}]
stats = {1: {'typical': 100}, 2: {'typical': 500}, 3: {'typical': 2000}}
got = TT.pick_buys(rows, me, hub, 10000, lambda r: stats[r['id']], lambda r: None, None, 0.0, random.Random(2))
eq([r['id'] for r, _ in got], [1, 3], 'the best two: the potion first, then the gear piece (BUY_MAX 2)')
got = TT.pick_buys(rows, me, hub, 1000, lambda r: stats[r['id']], lambda r: None, None, 0.0, random.Random(2))
eq([r['id'] for r, _ in got], [1], 'the budget holds the rest back')
hub.claim(1, 'Tester Ddd', 0.0)
got = TT.pick_buys(rows, me, hub, 10000, lambda r: stats[r['id']], lambda r: None, None, 1.0, random.Random(2))
ok(1 not in [r['id'] for r, _ in got], 'an offer another bot went to buy is left to it')
got = TT.pick_buys(rows, me, hub, 10000, lambda r: {'typical': 50}, lambda r: None, None, 1.0, random.Random(2))
eq(got, [], 'dear against the history: nothing')

sell = [{'ref': 'a', 'name': 'great mana potion', 'item': 7590, 'sid': 7590},
        {'ref': 'b', 'name': 'Platinum Coin', 'sid': 2152},
        {'ref': 'c', 'name': 'Crown Armor', 'sid': 2487, 'why': 'bound'},
        {'ref': 'd', 'name': 'Orc Tooth', 'sid': 11113},
        {'ref': 'e', 'name': 'Bow', 'sid': 2456},
        {'ref': 'f', 'name': 'Strange Thing', 'item': 9000, 'sid': 9001}]
got = TT.pick_listings(sell, me, Rng(0.99), 10, lambda i, c, l: False if i == 2456 else None, potion_ids={9000})
eq([r['ref'] for r in got], ['e', 'd'][:len(got)], 'never a potion, a coin or a refused row; the piece its class cannot wear first')
eq(len(TT.pick_listings(sell, me, Rng(0.99), 10)), 3, 'at most LIST_MAX (three)')
eq(TT.pick_listings(sell, me, Rng(0.99), 0), [], 'no room: nothing')
eq(len(TT.pick_listings(sell, me, Rng(0.0), 10)), 1, 'one to three')
act = [{'id': 10, 'left': 7 * 86400 - 60}, {'id': 11, 'left': 6 * 86400}, {'id': 12, 'left': 100}]
eq(TT.stale(act, {10: 0.0}, 1000.0, R), [10, 11, 12], 'listed by the run 1000 s ago, or older by their time left')
eq(TT.stale(act, {10: 900.0, 11: 900.0, 12: 900.0}, 1000.0, R), [], 'all fresh')
p = TT.order_plan({'sid': 7590}, 200, 100000, Rng(0.0), R)
eq((p['price'], p['quantity'], p['cur'], p['days']), (160, 5, 'gold', 1), 'a buy order 20 % under the shop price')
eq(TT.order_plan({'sid': 7590}, 100, 100000, Rng(0.0), R), None, 'the floor is not under the shop price: no order')
eq(TT.order_plan({'sid': 7590}, 1000, 100, Rng(0.0), R), None, 'no money: no order')
eq(TT.order_plan(None, 1000, 10 ** 6, Rng(0.0), R), None, 'nothing found: no order')

# ---------------------------------------------------------------- findings
eq(TT.fee_finding(10000, 9900, 5000, R), None, 'the fee as the config says')
ok('fee is 100' in TT.fee_finding(10000, 9950, 5000, R), 'a fee that differs')
eq(TT.fee_finding(None, 9950, 5000, R), None, 'no wallet read: not judged')
eq(TT.tax_finding(2000, 100, R), None, 'tax as the config says')
ok(TT.tax_finding(2000, 0, R), 'no tax taken: a finding')
eq(TT.sale_moved_finding(1000, 1950, 1000, R), None, 'the seller got the price less the tax')
ok(TT.sale_moved_finding(1000, 1000, 1000, R), 'the seller got nothing')
ok(TT.sale_moved_finding(1000, None, 1000, R), 'the seller\'s wallet never came')
eq(TT.buy_moved_finding(5000, 4000, 1000), None, 'the buyer paid the price')
ok(TT.buy_moved_finding(5000, 5000, 1000), 'the buyer paid nothing')
eq(TT.browse_finding(5, [{'id': 5}], 0, 10), None, 'the offer is on the page')
ok(TT.browse_finding(5, [{'id': 4}], 0, 10), 'a new offer missing from the newest page')
eq(TT.browse_finding(5, [{'id': 4}], 10, 10), None, 'a page of newer offers: not judged')
ok(TT.refused_finding('Something went wrong.', 5000, 1000), 'refused with the gold in the bank')
eq(TT.refused_finding('That offer is no longer on the market.', 5000, 1000), None, 'a race with another buyer')
eq(TT.refused_finding('Something went wrong.', 500, 1000), None, 'not enough gold: no finding')
ok(TT.history_finding({'n7': 3}, {'n7': 3}), 'history not updated')
eq(TT.history_finding({'n7': 3}, {'n7': 4}), None, 'history updated')


def deal_of(kind='sale', before=None, after=None, pay_gold=0, pay_item=None):
    d = TT.Deal(1, kind, 'Tester Aaa', 'Tester Bbb', {'i': 2, 'id': 3031, 'cid': 3031, 'n': 1, 'name': 'Orc Tooth'}, 0.0, 300)
    d.pay_gold, d.pay_item = pay_gold, pay_item
    d.before, d.after = before or {}, after or {}
    return d


A0, B0 = {3031: 1, 'money': 0}, {3031: 0, 'money': 500}
eq(TT.trade_findings(deal_of(before={'Tester Aaa': A0, 'Tester Bbb': B0}, after={'Tester Aaa': {3031: 0, 'money': 500},
                                                                                 'Tester Bbb': {3031: 1, 'money': 0}}, pay_gold=500)),
   [], 'item and gold moved: nothing')
f = TT.trade_findings(deal_of(before={'Tester Aaa': A0, 'Tester Bbb': B0}, after={'Tester Aaa': A0, 'Tester Bbb': B0}, pay_gold=500))
eq([k for k, _ in f], ['an item not moved after a trade', 'gold not moved after a trade'], 'nothing moved')
f = TT.trade_findings(deal_of(before={'Tester Aaa': A0, 'Tester Bbb': B0}, after={'Tester Aaa': {3031: 0, 'money': 500},
                                                                                  'Tester Bbb': {3031: 2, 'money': 0}}, pay_gold=500))
eq([k for k, _ in f], ['an item duplicated in a trade'], 'the buyer got two')
f = TT.trade_findings(deal_of(before={'Tester Aaa': A0, 'Tester Bbb': B0}, after={'Tester Aaa': {3031: 0, 'money': 500},
                                                                                  'Tester Bbb': {3031: 0, 'money': 0}}, pay_gold=500))
eq([k for k, _ in f], ['an item lost in a trade'], 'the item vanished')
f = TT.trade_findings(deal_of(before={'Tester Aaa': A0, 'Tester Bbb': B0}, after={'Tester Aaa': {3031: 0, 'money': 900},
                                                                                  'Tester Bbb': {3031: 1, 'money': 0}}, pay_gold=500))
eq([k for k, _ in f], ['gold duplicated or lost in a trade'], 'more gold came than went')
f = TT.trade_findings(deal_of(before={'Tester Aaa': {3031: 1, 99: 0}, 'Tester Bbb': {3031: 0, 99: 1}},
                              after={'Tester Aaa': {3031: 0, 99: 0}, 'Tester Bbb': {3031: 1, 99: 0}}, pay_item=99))
eq([k for k, _ in f], ['an item lost in a trade'], 'the buyer\'s item vanished')
eq(TT.trade_findings(deal_of(before={'Tester Aaa': A0}, after={'Tester Aaa': A0})), [], 'a side not read: not judged')

# ---------------------------------------------------------------- deals
d = deal_of()
eq([d.turn(n) for n in ('Tester Aaa', 'Tester Bbb')], [False, True], 'proposed: the buyer asks')
for st, who in (('asked', 'Tester Aaa'), ('priced', 'Tester Bbb'), ('agreed', 'Tester Aaa'), ('offered', 'Tester Bbb')):
    d.go(st, 1.0)
    ok(d.turn(who) and not d.turn(d.other(who)), '%s: the move of %s' % (st, who))
d.go('countered', 1.0)
d.accepted['Tester Aaa'] = 1.0
eq([d.turn(n) for n in ('Tester Aaa', 'Tester Bbb')], [False, True], 'countered: who has not accepted')
eq((d.role('Tester Aaa'), d.role('Tester Bbb'), d.role('x')), ('seller', 'buyer', None), 'roles')
ok(d.late(TT.DEAL_BUDGET + 1), 'over its time')
ok('Orc Tooth' in d.label() and '300 gold' in d.label(), 'label for the staff map')
eq(TT.buyer_says_yes(deal_of('gift'), 0, None, Rng(0.0)), (True, 'a gift'), 'a gift is taken')
eq(TT.buyer_says_yes(deal_of(), 10000, None, Rng(0.0))[0], False, 'no now and then')
eq(TT.buyer_says_yes(deal_of(), 100, None, Rng(0.9))[0], False, 'over its budget')
eq(TT.buyer_says_yes(deal_of(), 10000, 100, Rng(0.9))[0], False, 'dear against the worth')
eq(TT.buyer_says_yes(deal_of(), 10000, 300, Rng(0.9)), (True, 'fair'), 'fair')
fits = lambda item, cls, level: {('Ranger', 1): False, ('Knight', 1): True}.get((cls, item))  # noqa: E731
others = [{'name': 'Tester Kkk', 'cls': 'Knight', 'level': 50, 'pos': (1004, 1000, 7), 'free': True},
          {'name': 'Tester Kk2', 'cls': 'Knight', 'level': 50, 'pos': (1001, 1000, 7), 'free': True},
          {'name': 'Tester Far', 'cls': 'Knight', 'level': 50, 'pos': (1100, 1000, 7), 'free': True},
          {'name': 'Tester Up', 'cls': 'Knight', 'level': 50, 'pos': (1000, 1000, 6), 'free': True}]
eq(TT.pick_receiver(1, {'name': 'Tester Rrr', 'cls': 'Ranger', 'level': 50, 'pos': (1000, 1000, 7)}, others, fits), 'Tester Kk2',
   'the nearest class that can wear it')
eq(TT.pick_receiver(2, {'name': 'Tester Rrr', 'cls': 'Ranger', 'pos': (1000, 1000, 7)}, others, fits), None, 'no rule: none')
eq(TT.pick_receiver(1, {'name': 'Tester Kkk', 'cls': 'Knight', 'pos': (1000, 1000, 7)}, others, fits), None, 'it can wear it itself')
coins = [{'i': 0, 'id': 2148, 'n': 50}, {'i': 1, 'id': 2152, 'n': 5}, {'i': 2, 'id': 3031, 'n': 1}]
eq((TT.pay_stack(coins, 300)[0]['id'], TT.pay_stack(coins, 300)[1]), (2152, 500), 'the smallest stack worth the price')
eq((TT.pay_stack(coins, 40)[0]['id'], TT.pay_stack(coins, 40)[1]), (2148, 50), 'gold coins for a small price')
eq(TT.pay_stack(coins, 9999)[1], 500, 'none enough: the biggest')
eq(TT.pay_stack([{'id': 3031}], 10), (None, 0), 'no coins')
bag = [{'i': 3, 'id': 5, 'k': 'sell'}, {'i': 4, 'id': 6, 'k': 'junk'}, {'i': 1, 'id': 7, 'k': 'supply'}, {'i': 0, 'id': 8, 'k': 'container'}]
eq(TT.cheapest(bag)['id'], 6, 'junk first')
eq(TT.cheapest(bag, keep=(6,))['id'], 5, 'then a sell row')
eq(TT.cheapest([{'id': 7, 'k': 'supply'}]), None, 'never a supply or container')

# ---------------------------------------------------------------- the run's book
cap = TT.WriteCap(rate=60, burst=2)
eq([cap.take(0.0), cap.take(0.0), cap.take(0.0), cap.take(1.0)], [True, True, False, True], 'the run\'s write cap')
h = TT.TradeHub(rng=random.Random(3))
eq(h.room('Tester Aaa'), TT.ACTIVE_MAX, 'room of a bot')
for i in range(TT.ACTIVE_MAX):
    h.listed(100 + i, 'Tester Aaa', float(i), 500, 'x')
eq(h.room('Tester Aaa'), 0, 'its offers in the book: no room')
eq(h.newer_than(100), TT.ACTIVE_MAX - 1, 'offers listed after one')
h.gone(100)
eq(h.room('Tester Aaa'), 1, 'one gone: room for one')
eq(h.stats['market']['listed'], TT.ACTIVE_MAX, 'listings counted')
ok(h.claim(5, 'A', 0.0) and not h.claim(5, 'B', 1.0) and h.claim(5, 'B', TT.CLAIM_S + 1), 'a claim holds CLAIM_S')
h.learn_shop([{'id': 7590, 'name': 'great mana potion', 'sell': 0, 'buy': 120}, {'id': 3031, 'name': 'orc tooth', 'sell': 150, 'buy': 0}])
eq((h.npc_buy[7590], h.npc_sell[3031], 7590 in h.potion_ids), (120, 150, True), 'the shop prices learned')
h.learn_rows([{'name': 'Ember Orb', 'cat': 'orb'}, {'name': 'Bow', 'cat': 'weapon'}])
eq(h.orb_names, {'Ember Orb'}, 'orb names seen')
h.expect_notice('Tester Aaa', 9, 'Orc Tooth', 0.0)
h.expect_notice('Tester Aaa', 10, 'Bow', 0.0)
ok(h.noticed('Tester Aaa', 'Market: Tester Bbb bought your Bow for 500 gold.'), 'the sale line names the item')
eq(h.due_notices(1.0, lambda n: True), [], 'within its time')
eq([n['offer'] for n in h.due_notices(TT.NOTICE_WAIT + 1, lambda n: True)], [9], 'the notice that never came')
h.expect_notice('Tester Off', 11, 'x', 0.0)
eq(h.due_notices(TT.NOTICE_WAIT + 1, lambda n: False), [], 'a seller that logged out: not judged')
ok(h.may_deal('Tester Aaa', 0.0), 'may deal')
d = h.start('sale', 'Tester Aaa', 'Tester Bbb', {'id': 1, 'n': 2}, 0.0, 300)
ok(d is not None and h.deal_of('Tester Bbb') is d, 'a deal of both')
eq(h.start('sale', 'Tester Ccc', 'Tester Bbb', {'id': 1}, 0.0), None, 'one open deal a bot')
ok(not h.may_deal('Tester Aaa', 10.0), 'not while one is open')
h.end(d, 'done', 5.0)
eq((h.stats['trades']['done'], h.stats['trades']['items'], h.deal_of('Tester Aaa')), (1, 2, None), 'done: counted, closed')
ok(not h.may_deal('Tester Aaa', 10.0) and h.may_deal('Tester Aaa', TT.TRADE_GAP + 1), 'TRADE_GAP between two deals a bot starts')
d = h.start('gift', 'Tester Ccc', 'Tester Ddd', {'id': 1}, 0.0)
h.drop('Tester Ddd', 1.0, 'logged out')
eq((d.state, h.stats['trades']['why_no']), ('failed', {'logged out': 1}), 'a logout ends its deal')
h.finding('an item lost in a trade', 'Tester Aaa', 'x', (1, 2, 7))
eq(h.stats['findings']['an item lost in a trade']['n'], 1, 'findings in the run book')

# ---------------------------------------------------------------- needs
mix = {'mix': {'trader': 1.0, 'social': 0.0}}
eq(TT.needs({'deal_turn': True, 'deal_label': 'x'}, mix)['trade'][0], 93.0, 'a deal waiting: before nearly everything')
eq(TT.needs({'gift_to': 'Tester Bbb'}, mix)['trade'][0], 70.0, 'a party member out of potions')
ok(TT.needs({'unusable': 2, 'near': 1}, mix)['trade'][0] > TT.needs({'unusable': 2, 'near': 1}, {'mix': {'trader': 0.0}})['trade'][0],
   'a trader offers more')
ok('trade' not in TT.needs({'unusable': 2, 'near': 0}, mix), 'nobody near: no trade')
ok('market' not in TT.needs({'market_ok': False}, mix), 'under the market level: no market')
lo = TT.needs({'market_ok': True, 'since_market': 0}, mix)['market'][0]
hi = TT.needs({'market_ok': True, 'since_market': 3600, 'potions_low': True, 'bag': 1.0}, mix)['market'][0]
ok(hi > lo, 'the market grows with time, a full bag and few potions')
eq(TT.needs({'market_ok': True}, mix), TT.needs({'market_ok': True}, mix), 'the same state, the same scores')

# ---------------------------------------------------------------- chat, packets, texts
for kind in TT.LINES:
    for lang in ('pt', 'en'):
        for t in TT.LINES[kind][lang]:
            line = t.replace('{item}', 'Orc Tooth').replace('{price}', '300')
            ok(TT.is_deal_line(line) or kind == 'gift' or kind == 'thanks_trade' or kind == 'no_deal',
               'a deal line no bot answers: %s' % line)
ok(TT.is_deal_line('fechado') and TT.is_deal_line('300 gold') and TT.is_deal_line('vendo Orc Tooth'), 'deal lines')
ok(not TT.is_deal_line('bora hunt?'), 'other talk is answered as before')
eq(TT.deal_line('price', 'pt', Rng(), price=300), '300 gold', 'a line with its price')
eq(TT.deal_line('nothing', 'pt', Rng()), None, 'an unknown kind')
pk = TT.pkt_request(4, 3031, 0x10000002)
eq(pk, b'\x7d' + struct.pack('<HHB', 0xFFFF, 0x40, 4) + struct.pack('<HB', 3031, 4) + struct.pack('<I', 0x10000002),
   '0x7D: backpack slot 4, the client id, the partner')
eq((TT.PKT_ACCEPT, TT.PKT_CLOSE, TT.pkt_look(True, 0)), (b'\x7f', b'\x80', b'\x7e\x01\x00'), 'accept, close, look')


def win(op, name, cid):
    b = name.encode()
    return op + struct.pack('<H', len(b)) + b + b'\x01' + struct.pack('<H', cid) + b'\xff'


eq(TT.parse_trade(win(b'\x7d', 'Tester Aaa', 3031), ['Tester Aaa', 'Tester Bbb']), [('own', 'Tester Aaa', 1, 3031)], 'own offer')
eq(TT.parse_trade(win(b'\x7e', 'Tester Bbb', 3035), ['Tester Aaa', 'Tester Bbb']), [('counter', 'Tester Bbb', 1, 3035)], 'counter offer')
eq(TT.parse_trade(win(b'\x7e', 'Tester Zzz', 3035), ['Tester Aaa']), [], 'a name not asked for')
eq(TT.trade_text('Tester Aaa wants to trade with you.'), ('wants', 'Tester Aaa'), 'the trade request text')
eq(TT.trade_text('Trade cancelled.'), ('cancelled', None), 'cancelled')
eq(TT.trade_text('Market: Tester Bbb bought your Bow for 500 gold.'), ('sold', None), 'a sale line')
eq(TT.trade_text('hello'), None, 'other text')

# ---------------------------------------------------------------- clean-up and report
st = TT.clean_statements({'chaos_market_offers', 'chaos_market_offer_mods', 'chaos_market_orders', 'chaos_market_history', 'players'})
eq(len(st), 4, 'mods, offers, orders, history')
ok(all('900000001' in s for s in st), 'only the testers\' book')
ok(not any('players' in s for s in st), 'nothing else')
eq(TT.clean_statements(set()), [], 'no table: nothing')
trade = TT.new_trade(R, closed_on=False)
trade['market']['visits'] = 3
TT.count(trade['market']['held'], 'closed test mode off (browse only)', 3)
lines = TT.report_lines(trade)
eq(lines[0], '== Market and trades (O805)', 'the section heading')
ok(any('Modo fechado > Ligar' in x for x in lines), 'closed mode off: the admin app path')
ok(any('findings (0 kinds): none' in x for x in lines), 'no findings')
eq(TT.report_lines(None), [], 'no section without data')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

ok(T.TC.BEHAVIOURS['market'][0] == 0 and T.TC.BEHAVIOURS['trade'][0] == 0, 'market and trade: picked by need only (weight 0)')
ok('market' in T.BL.GOALS and 'trade' in T.BL.GOALS, 'goals on the staff map')
v = T.BL.decision_view('trade', 'a trade waits', 93, trade='sale Orc Tooth x1 Tester Aaa -> Tester Bbb for 300 gold (offered)')
ok('trade: sale Orc Tooth' in v['why'], 'the staff map shows the trade in progress')


class Args:
    host = '10.0.0.1'
    ops = {'market': 221, 'notifications': 79}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    server_dir = ''
    trade_equip = None


class Conn:
    def __init__(self, hook=None):
        self.out = []
        self.hook = hook

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)
        if self.hook:
            self.hook(b)


_real_sleep = asyncio.sleep


async def _yield(*a, **k):
    await _real_sleep(0)
asyncio.sleep = _yield


class Market:
    """a fake market (opcode 221) for the testers' book: banks, offers, history, the fee and the tax of market_config"""

    def __init__(self, fee_extra=0):
        self.bank = {}
        self.offers = {}
        self.seq = 0
        self.n7 = {}
        self.fee_extra = fee_extra
        self.sellable = {}
        self.sold = {}

    def handle(self, bot, action, data):
        n = bot.name
        if action == 'open':
            return {'action': 'meta', 'data': {}}
        if action == 'wallet':
            return {'action': 'wallet', 'data': {'gold': self.bank[n], 'coins': 0}}
        if action == 'sellable':
            return {'action': 'sellable', 'data': {'items': self.sellable.get(n, [])}}
        if action == 'browse':
            rows = [dict(o, id=k, mine=o['seller'] == n) for k, o in sorted(self.offers.items(), reverse=True)]
            return {'action': 'page', 'data': {'rows': rows[:10]}}
        if action == 'mine':
            return {'action': 'mine', 'data': {'active': [], 'closed': []}}
        if action == 'prices':
            key = data.get('id') or data.get('sid')
            key = self.offers[key]['sid'] if key in self.offers else self.sold.get(key, key)
            return {'action': 'prices', 'data': {'gold': {'typical': 1000, 'n7': self.n7.get(key, 5)}}}
        if action == 'list':
            if data.get('coins'):
                return {'action': 'error', 'data': {'text': 'This item is not sold for that currency here.'}}
            row = [r for r in self.sellable[n] if r['ref'] == data['ref']][0]
            self.bank[n] -= TT.fee(R, data['gold']) + self.fee_extra
            self.seq += 1
            self.offers[self.seq] = {'seller': n, 'gold': data['gold'], 'count': data['count'], 'name': row['name'], 'cat': row.get('cat'),
                                     'ilvl': row.get('ilvl'), 'sid': row['sid'], 'item': row['item']}
            return {'action': 'done', 'data': {'what': 'list', 'id': self.seq}}
        if action == 'buy':
            o = self.offers.pop(data['id'])
            self.sold[data['id']] = o['sid']
            self.bank[n] -= o['gold']
            _, net = TT.tax(R, 'gold', o['gold'])
            self.bank[o['seller']] += net
            self.n7[o['sid']] = self.n7.get(o['sid'], 5) + 1
            seller = BOTS[o['seller']]
            seller.on_text('Market: %s bought your %s for %d gold.' % (n, o['name'], o['gold']))
            seller.trade_ext(221, {'action': 'wallet', 'data': {'gold': self.bank[o['seller']]}})
            return {'action': 'done', 'data': {'what': 'buy'}}
        return {'action': 'error', 'data': {'text': 'unknown'}}


BOTS = {}
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(2)
    market = Market()

    def mk(i, name, level, pos, cls='Ranger'):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': cls}, Args(), 1, res,
                        {'rotation': [], 'heal': None})
        b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, pos
        b.chan_open, b.chan_asked, b.chan_failed = set(), {}, set()
        b.mk_closed, b.mk_closed_at = True, time.monotonic() + 3600
        T.ONLINE[b.cid] = b
        BOTS[name] = b
        b.answers = {}
        b.counts = {}

        async def says(command, kind, wait=4.0):
            if command.startswith('count'):
                ids = [int(x) for x in command.split()[1:]]
                return {'money': b.counts.get('money', 0), 'bank': 0, 'n': [{'id': x, 'n': b.counts.get(x, 0)} for x in ids]}
            return b.answers.get(command)
        b.helper_says = says

        async def walk_depot(clock):
            return True
        b.walk_depot = walk_depot

        async def mreq(action, data, expect, timeout=6.0, bot=None):
            who = bot or b
            return market.handle(who, action, data)
        b.mreq = mreq
        return b

    A = mk(1, 'Tester Aaa', 100, (1000, 1000, 7))
    B = mk(2, 'Tester Bbb', 100, (1003, 1000, 7))
    ok(A.thub() is B.thub(), 'one trade hub for the bots of a run')
    market.bank = {'Tester Aaa': 50000, 'Tester Bbb': 80000}
    market.sellable['Tester Aaa'] = [{'ref': 'r1', 'name': 'Leather Armor', 'cat': 'armor', 'ilvl': 90, 'sid': 2467, 'item': 2467, 'count': 1}]
    A.rng()._rng = None
    A._rng = Rng(0.5)
    ok(asyncio.run(A.do_market({'stop': False})), 'A visits the market')
    t = res.d['trade']
    eq((t['market']['listed'], t['market']['fees']), (1, 100), 'A listed one item, the fee of market_config')
    eq(market.offers[1]['gold'], 950, 'priced from the history, 5 % under')
    eq(t['findings'], {}, 'the fee as the config says, the offer in browse: no finding')
    B._rng = Rng(0.5)
    asyncio.run(B.do_market({'stop': False}))
    eq((t['market']['bought'], market.bank['Tester Aaa'], market.bank['Tester Bbb']), (1, 50000 - 100 + 903, 80000 - 950),
       'B bought it: the gold moved less the tax')
    eq(t['findings'], {}, 'wallet push, sale line and history all came: no finding')
    eq(A.thub().notices, [], 'the sale line met the notice')
    eq(t['market']['taxes'], 47, 'the tax counted')
    # a server that takes a fee other than market_config's
    market.fee_extra = 7
    A.thub().listings.clear()
    A.thub().cap = TT.WriteCap()
    A.mk_listed.clear()
    asyncio.run(A.do_market({'stop': False}))
    ok('a listing fee not as market_config says' in t['findings'], 'a fee that differs: a finding')
    market.fee_extra = 0
    # closed test mode off: browse only
    A.mk_closed = False
    n_list = t['market']['listed']
    asyncio.run(A.do_market({'stop': False}))
    eq((t['market']['listed'], t['closed']), (n_list, False), 'closed mode off: nothing listed, the report says so')
    ok(any('Ligar' in x for x in TT.report_lines(t)), 'the report names the switch')

    # ------------------------------------------------ a trade between two bots on a fake trade window
    world = {'A': {3031: 1, 2152: 0, 'money': 0}, 'B': {3031: 0, 2152: 5, 'money': 500}}
    accepts = set()
    dup = [False]

    def server(sender):
        def hook(pkt):
            other = B if sender is A else A
            if pkt[:1] == b'\x7d':
                cid = struct.unpack('<H', pkt[6:8])[0]
                sender.read(win(b'\x7d', sender.name, cid))
                if sender is A:
                    B.on_text('%s wants to trade with you.' % A.name)
                else:
                    B.read(win(b'\x7e', A.name, 3031))
                    A.read(win(b'\x7e', B.name, cid))
            elif pkt[:1] == b'\x7f':
                accepts.add(sender.name)
                if len(accepts) == 2:
                    wa, wb = world['A'], world['B']
                    wa[3031] -= 1
                    wb[3031] += 2 if dup[0] else 1
                    wa['money'] += 500
                    wb['money'] -= 500
                    A.counts.update({3031: wa[3031], 'money': wa['money']})
                    B.counts.update({3031: wb[3031], 'money': wb['money']})
                    A.read(b'\x7f')
                    B.read(b'\x7f')
        return hook
    A.conn.hook, B.conn.hook = server(A), server(B)
    A.counts.update({3031: 1, 'money': 0})
    B.counts.update({3031: 0, 'money': 500})
    A.bag_report = {'bagClientId': 1988, 'rows': [{'i': 2, 'id': 3031, 'cid': 3031, 'n': 1, 'k': 'sell'}]}
    B.answers['bag'] = {'bagClientId': 1988, 'gold': 100000, 'rows': [{'i': 0, 'id': 2152, 'cid': 3035, 'n': 5, 'k': 'currency'}]}
    A.talker_of().rng = Rng(0.5)
    B.talker_of().rng = Rng(0.5)
    h = A.thub()
    h.last_deal.clear()
    d = h.start('sale', A.name, B.name, dict(A.bag_report['rows'][0], name='Orc Tooth'), time.monotonic(), 300)
    eq(B.decide(time.monotonic())[0], 'trade', 'the buyer\'s needs pick the waiting deal')

    async def both():
        return await asyncio.wait_for(asyncio.gather(A.deal_play(d, {'stop': False}), B.deal_play(d, {'stop': False})), 20)
    got = asyncio.run(both())
    eq((d.state, got), ('done', [True, True]), 'the deal went through the window on both sides')
    eq((d.pay_gold, t['trades']['done'], t['trades']['gold']), (500, 1, 500), 'B put a platinum stack of 500 for 300')
    ok(any(p[:1] == b'\x7f' for p in A.conn.out) and any(p[:1] == b'\x7f' for p in B.conn.out), 'both accepted')
    ok(not any(k.endswith('in a trade') for k in t['findings']), 'nothing lost or duplicated')
    ok(any(p[:1] == b'\x96' for p in A.conn.out + B.conn.out), 'they agreed in chat (say)')
    # the server duplicates the item
    dup[0] = True
    accepts.clear()
    world = {'A': {3031: 1, 2152: 0, 'money': 0}, 'B': {3031: 0, 2152: 5, 'money': 500}}
    A.counts.update({3031: 1, 'money': 0})
    B.counts.update({3031: 0, 'money': 500})
    h.last_deal.clear()
    d = h.start('sale', A.name, B.name, dict(A.bag_report['rows'][0], name='Orc Tooth'), time.monotonic(), 300)
    asyncio.run(both())
    ok('an item duplicated in a trade' in t['findings'], 'an item duplicated: a finding')
    # a decline
    h.last_deal.clear()
    B.talker_of().rng = Rng(0.0)
    d = h.start('sale', A.name, B.name, dict(A.bag_report['rows'][0], name='Orc Tooth'), time.monotonic(), 300)
    asyncio.run(both())
    eq((d.state, t['trades']['declined']), ('declined', 1), 'B said no now and then')
    # a trade text and a logout
    h.last_deal.clear()
    d = h.start('sale', A.name, B.name, {'id': 1}, time.monotonic(), 300)
    d.go('countered', time.monotonic())
    A.deal_closed_sent = False
    A.on_text('Trade cancelled.')
    ok(d.cancelled and d.closed_at, 'a cancel text the bot did not ask for')
    B.alive = False
    A.trade_tick(time.monotonic() + 5)
    eq(d.state, 'failed', 'the partner logged out: the deal ends')
    B.alive = True
    # a bot a check took is left alone
    T.PARTY_BUSY.update([A.name])
    eq(asyncio.run(A.do_trade({'stop': False})), None, 'a check holds A: no trade')
    eq(asyncio.run(A.do_market({'stop': False})), None, 'a check holds A: no market')
    T.PARTY_BUSY.clear()
    # the report
    text = '\n'.join(TT.report_lines(t))
    ok('trades between bots: started 4' in text, 'the report counts the deals')
    # --teleports: no market, no trade needs
    A.args.walk = False
    eq(A.walking(), False, 'the run of before')
    A.args.walk = True
finally:
    asyncio.sleep = _real_sleep
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_trade_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
