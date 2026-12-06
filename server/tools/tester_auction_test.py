#!/usr/bin/env python3
"""Tests of tester_auction.py (O815, server/README.md "Bots use the Character Bazaar and auctions (O815)"): the bazaar numbers read from
bazaar_config.lua, the fee and the next bid as bazaar_core.lua, the spare names and the ring, the listing plan, budgets and bids by
personality, every bazaar finding rule (the lock, a bid under the minimum or after the end, the settle, a double settlement, the account,
a public listing), the market rules (floor, undercut, fill, expiry of an offer and an order, cancel, coins, history), the login answer,
the needs, the hub, the clean-up by exact names, the report, determinism; then the wiring in testers.py on fake bots: a whole auction on a
fake bazaar (sold: the coins, the fee, the logins), a bazaar that breaks every rule, an auction without coins (expired), the market steps
on a fake market (undercut war, cancel and relist, expiry by the helper, a fill, a coin offer), the closed switch off, a check holding the
bot, --teleports, the staff map, the needs in decide, the cleanup by exact names.

Run: python3 -I server/tools/tester_auction_test.py (standard library only; no server, no php)."""
import asyncio
import os
import random
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_auction as TA  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


class Rng:
    def __init__(self, v=0.5):
        self.v = v

    def random(self):
        return self.v

    def choice(self, rows):
        return rows[0]


# ---------------------------------------------------------------- the bazaar's numbers
R = TA.bazaar_rules()
eq(R['source'], 'data/scripts/chaos/bazaar_config.lua', 'the rules come from the server file')
eq(R['enabled'], False, 'O868: the shipped bazaar is closed')
eq((R['fee_pct'], R['min_price'], R['min_step'], R['min_step_pct'], R['min_level']), (10, 100, 10, 5, 50), 'bazaar_config numbers')
eq(TA.bazaar_rules('/nonexistent/x.lua')['source'], TA.STOCK_BAZAAR['source'], 'a missing file: the stock numbers, named')
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, 'c.lua')
    with open(p, 'w') as f:
        f.write('return {\n  enabled = false,\n  feePct = 25, -- feePct = 7\n  minPrice = 300,\n}\n')
    r2 = TA.bazaar_rules(p)
    eq((r2['enabled'], r2['fee_pct'], r2['min_price']), (False, 10, 300), 'the fee held to 5..10, comments skipped')
eq(TA.fee(1000, R), 100, 'fee 10 %')
eq(TA.fee(5, R), 1, 'at least one coin')
eq(TA.fee(0, R), 0, 'no sale, no fee')
eq(TA.min_next_bid(0, 150, R), 150, 'the first bid: the listing minimum')
eq(TA.min_next_bid(0, 50, R), 100, 'never under the bazaar minimum')
eq(TA.min_next_bid(100, 100, R), 110, 'the step of 10 coins')
eq(TA.min_next_bid(1000, 100, R), 1050, 'the step of 5 %')
eq(TA.low_bid(0, 150, R), 149, 'one coin under the minimum')

# ---------------------------------------------------------------- the ring and the spares
eq(TA.index_name(0), 'Tester Aaa', 'the first name')
eq(TA.spare_names([], 2), ['Tester Zzz', 'Tester Zzy'], 'spares from Tester Zzz down')
eq(TA.spare_names(['Tester Zzz'], 1), ['Tester Zzy'], 'a taken name skipped')
ok(all(TA.NAME_RE.match(n) for n in TA.spare_names([], 30)), 'every spare name is a tester name')
cands = [('Tester Aaa', 'hunter', True), ('Tester Bbb', 'trader', True), ('Tester Ccc', 'social', False), ('Tester Ddd', 'explorer', True),
         ('Tester Eee', 'social', True)]
eq(TA.pick_ring(cands), ['Tester Bbb', 'Tester Eee', 'Tester Ddd'], 'free bots, traders and socials first')
eq(TA.pick_ring(cands[:2]), [], 'fewer than RING free bots: no ring')
ok(TA.spare_ok('Tester Zzz', 'tstbot0123456789'), 'a spare and its account')
ok(not TA.spare_ok('Zzz', 'tstbot0123456789') and not TA.spare_ok('Tester Zzz', 'player1'), 'anything else is not one')

# ---------------------------------------------------------------- decisions
trader = {'main': 'trader', 'mix': {'trader': 1.0, 'social': 0, 'hunter': 0, 'explorer': 0}}
hunter = {'main': 'hunter', 'mix': {'trader': 0, 'social': 0, 'hunter': 1.0, 'explorer': 0}}
lp = TA.listing_plan(trader, Rng(0.5), R)
eq(lp, {'min': 160, 'buyout': 0, 'days': 1}, 'a trader asks more, no buyout, the shortest duration')
eq(TA.listing_plan(hunter, Rng(0.0), R)['min'], 100, 'the bazaar minimum at least')
eq(TA.bid_budget(trader, 1000, Rng(0.0)), 600, 'a trader puts 60 % of its coins')
eq(TA.bid_budget(None, 0, Rng(0.5)), 0, 'no coins, no budget')
eq(TA.next_bid(0, 170, R, 600, Rng(0.0), trader), 170, 'the lowest allowed')
eq(TA.next_bid(170, 170, R, 600, Rng(1.0), hunter), 216, 'a hunter jumps 20 %')
eq(TA.next_bid(170, 170, R, 100, Rng(0.0)), None, 'over its budget: no bid')
eq(TA.next_bid(170, 170, R, 185, Rng(1.0), hunter), 185, 'a jump held to its budget')

# ---------------------------------------------------------------- bazaar findings
eq(TA.lock_finding({'result': 'refused', 'text': 'listed on the bazaar'}), None, 'refused: the lock holds')
ok(TA.lock_finding({'result': 'in', 'text': 'in game for 4 s'}), 'in game: the lock does not hold')
eq(TA.lock_finding({'result': 'error'}), None, 'an error is not judged')
eq(TA.bid_refusal_finding({'ok': False, 'text': 'too low'}, 99, 'x'), None, 'refused: fine')
ok('taken under the minimum' in TA.bid_refusal_finding({'ok': True, 'text': 'Bid placed'}, 99, 'under the minimum'), 'taken: a finding')
accs = {'s': 1000, 'b1': 1000, 'b2': 1000}
sold = {'status': 'sold', 'current_bid': 300, 'fee': 30}
eq(TA.settle_findings(accs, {'s': 1270, 'b1': 700, 'b2': 1000}, sold, R, 's', 'b1', ['b1', 'b2']), [], 'the sale as the config says')
fs = TA.settle_findings(accs, {'s': 1300, 'b1': 700, 'b2': 1000}, dict(sold, fee=0), R, 's', 'b1', ['b1', 'b2'])
eq([k for k, _ in fs], ['gold or fee wrong', 'gold or fee wrong'], 'no fee taken: the fee and the seller are wrong')
fs = TA.settle_findings(accs, {'s': 1270, 'b1': 400, 'b2': 1000}, sold, R, 's', 'b1', ['b1', 'b2'])
ok(any('the winner paid 600' in d for _, d in fs), 'gold moved twice from the winner')
fs = TA.settle_findings(accs, {'s': 1270, 'b1': 700, 'b2': 900}, sold, R, 's', 'b1', ['b1', 'b2'], escrow_left=100)
eq(len(fs), 2, 'an outbid bidder not refunded, escrow left')
eq(TA.settle_findings(accs, dict(accs), {'status': 'expired'}, R, 's', None, ['b1', 'b2']), [], 'no bid: expired, nothing moved')
eq(TA.settle_findings(accs, dict(accs), {'status': 'active'}, R, 's', None, ['b1'])[0][0], 'an auction without a bid not expired',
   'still active after the settle')
eq(TA.settle_findings(accs, dict(accs), {'status': 'failed', 'reason': 'online'}, R, 's', 'b1', ['b1'])[0][0], 'an auction with a bid not sold',
   'a bid and no sale')
eq(TA.double_settle_finding({'ok': False}, {'s': 1}, {'s': 1}), None, 'the second settle moved nothing')
ok(TA.double_settle_finding({'ok': True}, {'s': 1}, {'s': 1}), 'the second settle settled again')
ok('+5' in TA.double_settle_finding({'ok': False}, {'s': 1}, {'s': 6}), 'coins moved by the second settle')
eq(TA.account_findings('b1', 'b1', {'result': 'not listed', 'names': ['x'], 'listed': False}, {'result': 'in', 'names': ['Tester Zzz'],
                                                                                              'listed': True}), [], 'the character moved')
fs = TA.account_findings('s', 'b1', {'result': 'listed', 'names': ['Tester Zzz'], 'listed': True}, {'result': 'not listed', 'names': [],
                                                                                                  'listed': False})
eq([k for k, _ in fs], ['character on the wrong account'] * 3, 'on the seller still: three findings')
eq(TA.account_findings('b1', 'b1', None, {'result': 'refused', 'text': 'You may only login with one character of your account at the same time.'}),
   [], 'the one-character refusal is not the transfer')
eq(TA.account_findings('b1', 'b1', None, {'result': 'refused', 'text': 'Character locked'})[0][0], 'the buyer cannot log the character in',
   'the buyer refused')
eq(TA.public_finding({'public': False}), None, 'not on the public page')
ok(TA.public_finding({'public': True, 'id': 7}), 'on the public page')

# ---------------------------------------------------------------- the market deeper
M = {'price_min': 100, 'tax_gold': 5}
eq(TA.floor_price(M, 40, 5), 200, 'the NPC price of the stack')
eq(TA.floor_price(M, 10, 1), 100, 'the market minimum')
eq(TA.undercut(1000, 100, Rng(0.0)), 970, '3 % under')
eq(TA.undercut(1000, 100, Rng(1.0)), 900, '10 % under')
eq(TA.undercut(105, 100, Rng(0.5)), None, 'under the floor: the war stops')
eq(TA.war_rounds(Rng(0.0)), 2, 'two listings at least')
eq(TA.war_rounds(Rng(0.99)), 4, 'four at most')
eq(TA.tax(M, 1000), (50, 950), 'the gold tax')
eq(TA.fill_findings(M, 1000, 1095, 100, 1, {'filled': 0}, {'filled': 1}), [], 'a fill paid less the tax')
eq([k for k, _ in TA.fill_findings(M, 1000, 1000, 100, 1, {'filled': 0}, {'filled': 0})], ['a filled order not paying'] * 2,
   'no pay, no count')
eq(TA.fill_findings(M, None, None, 100, 1, None, None), [], 'nothing read: nothing judged')
eq(TA.expiry_finding({'state': 'expired'}, 0), None, 'expired and given back')
eq(TA.expiry_finding({'state': 'active'}, 0)[0], 'expiry not returning the item', 'still active')
ok('owed' in TA.expiry_finding({'state': 'expired'}, 1)[1], 'a delivery still owed')
eq(TA.expiry_finding(None, 0)[0], 'expiry not returning the item', 'gone from My Offers')
eq(TA.order_expiry_finding({'state': 'expired'}, 900, 1000, 100), None, 'the escrow back')
eq(TA.order_expiry_finding({'state': 'expired'}, 900, 900, 100)[0], 'an expired order not refunding', 'no refund')
eq(TA.cancel_finding({'state': 'cancelled'}, 0), None, 'cancelled and back')
ok(TA.cancel_finding({'state': 'active'}, 0), 'still active after a cancel')
ok(TA.cancel_finding({'state': 'cancelled'}, 2), 'still owed after a cancel')
eq(TA.coin_finding({'action': 'error', 'data': {'text': 'not sold for that currency'}}, 'x'), None, 'coins refused')
ok(TA.coin_finding({'action': 'done', 'data': {}}, 'an offer'), 'coins taken')
eq(TA.history_finding({'n7': 5}, {'n7': 6, 'last': 300}, 300), None, 'one sale more, its price')
ok(TA.history_finding({'n7': 5}, {'n7': 8, 'last': 300}, 300), 'more sales than the deal')
ok(TA.history_finding({'n7': 5}, {'n7': 6, 'last': 999}, 300), 'another price')
eq(TA.history_finding(None, {'n7': 6}, 300), None, 'not read')
eq(TA.find_row([{'id': 1}, {'id': 2}], 2), {'id': 2}, 'find a row')


# ---------------------------------------------------------------- the login answer
def s16(t):
    return struct.pack('<H', len(t)) + t.encode('latin-1')


msg = b'\x28' + s16('SESS') + b'\x64' + b'\x01' + b'\x00' + s16('Cinders') + s16('127.0.0.1') + struct.pack('<H', 7172) + b'\x00' + \
    b'\x02' + b'\x00' + s16('Tester Zzz') + b'\x00' + s16('Tester Zzy')
cl = TA.parse_charlist(msg)
eq((cl['error'], cl['session'], cl['world'], cl['names']), (None, 'SESS', ('127.0.0.1', 7172), ['Tester Zzz', 'Tester Zzy']), 'the list')
eq(TA.parse_charlist(b'\x0b' + s16('Account name or password is not correct.'))['error'], 'Account name or password is not correct.', 'refused')
eq(TA.parse_charlist(b'\x64\x05')['error'], 'unreadable answer', 'a cut answer')

# ---------------------------------------------------------------- needs
eq(TA.needs({'on': False, 'ring_open': True}, trader), {}, 'off: nothing')
eq(TA.needs({'on': True, 'busy': True, 'ring_open': True}, trader), {}, 'a check or a party holds it')
eq(TA.needs({'on': True, 'ring_open': True}, trader)['auction'][0], 50.0, 'a trader wants the bazaar')
eq(TA.needs({'on': True, 'turn': 'bid'}, None)['auction'][0], 88.0, 'its turn waits')
eq(TA.needs({'on': True, 'market_due': 'fill', 'in_town': True}, trader)['auction'][0], 40.0, 'the market deeper')
eq(TA.needs({'on': True}, trader), {}, 'nothing due')

# ---------------------------------------------------------------- the hub
h = TA.AuctionHub(R, M)
ok(h.auction_due(1000.0), 'the first auction is due')
h.auction_at, h.auctions = 1000.0, 1
ok(not h.auction_due(1500.0) and h.auction_due(1000.0 + TA.AUCTION_GAP), 'the gap between auctions')
h.auctions = TA.MAX_AUCTIONS
ok(not h.auction_due(1e9), 'at most MAX_AUCTIONS')
eq(h.market_due('A', 0.0), 'undercut', 'the first market step')
h.market_done('A', 0.0)
eq(h.market_due('A', 10.0), None, 'the gap between market steps')
eq(h.market_due('A', TA.MARKET_GAP), 'fill', 'then the next step')
h.ring = {'B': {}, 'A': {}, 'C': {}}
eq(h.roles(0), ('A', ['B', 'C']), 'the ring turns: first A')
eq(h.roles(1), ('B', ['A', 'C']), 'then B')
h.finding('the bazaar lock not held', 'A', 'x')
eq(h.stats['findings']['the bazaar lock not held']['n'], 1, 'a finding counted')

# ---------------------------------------------------------------- the clean-up by exact names
present = {'chaos_bazaar_listings', 'chaos_bazaar_bids', 'chaos_bazaar_log', 'chaos_shop_coins'}
cs = TA.clean_statements(present, ['Tester Zzz', "Robert'); DROP", 'Tester Zzy'], ['tstbot0123456789', 'admin'])
eq(len(cs), 4, 'bids, log, listings, coins')
ok(all("Robert" not in s and 'admin' not in s for s in cs), 'a name that is not a tester\'s is dropped')
ok("`player_name` IN ('Tester Zzy', 'Tester Zzz')" in cs[2], 'the listings by exact names')
ok(cs[0].startswith('DELETE FROM `chaos_bazaar_bids` WHERE `listing_id` IN (SELECT'), 'the bids by the listings of those names')
eq(TA.clean_statements(set(), ['Tester Zzz'], ['tstbot0123456789']), [], 'no tables: nothing')
eq(TA.clean_statements(present, [], []), [], 'no spares: nothing')

# ---------------------------------------------------------------- the report
st = TA.new_stats(R)
st['closed'] = False
lines = TA.report_lines(st)
eq(lines[0], '== Bazaar and auctions (O815)', 'the section heading')
ok(any('Modo fechado > Ligar' in x for x in lines), 'closed mode off: the admin app path')
ok(any('findings (0 kinds): none' in x for x in lines), 'no findings')
eq(TA.report_lines(None), [], 'no section without data')
st['site'], st['site_why'] = False, 'no php CLI on the server'
ok(any('skipped: no php CLI' in x for x in TA.report_lines(st)), 'the bazaar skipped, why')

# determinism: the same seed, the same decisions
a1 = [TA.listing_plan(trader, random.Random(7), R), TA.bid_budget(trader, 5000, random.Random(7)), TA.undercut(1000, 100, random.Random(7))]
a2 = [TA.listing_plan(trader, random.Random(7), R), TA.bid_budget(trader, 5000, random.Random(7)), TA.undercut(1000, 100, random.Random(7))]
eq(a1, a2, 'the same seed, the same decisions')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

ok('auction' in T.BL.GOALS, 'the goal on the staff map')
v = T.BL.decision_view('auction', 'the Character Bazaar', 50, auction='Tester Zzz sold to Tester Bbb for 300 coins')
ok('auction: Tester Zzz sold' in v['why'], 'the staff map shows the auction')
ok('--site' not in ' '.join(T.parse(['report']).__dict__.keys()) and T.parse(['report']).site, 'a --site default')
eq(T.parse(['report', '--site', '/srv/site']).site, '/srv/site', '--site')
ent = T.spare_statements([{'account': 'tstbot0123456789', 'password': 'pw', 'name': 'Tester Zzz', 'vocation': 1, 'level': 60, 'hp': 500,
                           'mana': 500, 'ml': 10, 'skill': 30, 'town': 1, 'pos': [100, 100, 7]}], iterations=1)
ok(any('`lastlogin`' in s for s in ent) and not any('UNIX_TIMESTAMP() - 86400' in s for s in ent), 'a spare never logged in (lastlogin 0)')
ok(any('7102900' in s for s in ent), 'the spare has the tester storage')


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
    site = '/fake/site'
    hash_iterations = 1


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


_real_sleep = asyncio.sleep


async def _yield(*a, **k):
    await _real_sleep(0)


class Bazaar:
    """a fake of bazaar_testers.php over ChaosBazaar: coins, one listing at a time, the escrow, the settle; `broken` breaks the rules"""

    def __init__(self, coins, broken=False, public=False):
        self.coins = dict(coins)
        self.owner = {}
        self.online = set()
        self.listings = {}
        self.seq = 0
        self.broken = broken
        self.public = public
        self.calls = []

    def call(self, path, site, server_dir, req):
        self.calls.append(req)
        a = req['action']
        if a == 'state':
            out = {'ok': True, 'coins': {n: self.coins.get(n, 0) for n in req.get('accounts', [])},
                   'players': {n: {'account': self.owner.get(n), 'online': n in self.online} for n in req.get('players', [])}}
            if 'listing' in req:
                l = self.listings[req['listing']]
                out['listing'] = dict(l)
                out['escrow'] = l['current_bid'] if l['status'] == 'active' else 0
                out['public'] = self.public
            return out
        if a == 'list':
            self.owner.setdefault(req['player'], req['seller'])   # the ring's spare on its account (the fake learns it)
            if self.owner.get(req['player']) != req['seller']:
                return {'ok': False, 'refused': 'not its character'}
            self.seq += 1
            self.listings[self.seq] = {'status': 'active', 'min_price': req['min'], 'current_bid': 0, 'fee': 0, 'bidder': None, 'player':
                                       req['player'], 'seller': req['seller'], 'ended': False, 'reason': ''}
            return {'ok': True, 'id': self.seq, 'text': 'Listed.'}
        l = self.listings.get(req.get('listing'))
        if a == 'bid':
            need = TA.min_next_bid(l['current_bid'], l['min_price'], R)
            if not self.broken and (l['ended'] or req['amount'] < need):
                return {'ok': False, 'text': 'Your bid must be at least %d coins.' % need if not l['ended'] else 'This auction has ended.'}
            if self.coins.get(req['bidder'], 0) < req['amount']:
                return {'ok': False, 'text': 'Not enough Chaos Coins.'}
            if l['bidder']:
                self.coins[l['bidder']] += l['current_bid']
            self.coins[req['bidder']] -= req['amount']
            l['current_bid'], l['bidder'] = req['amount'], req['bidder']
            return {'ok': True, 'text': 'Bid placed.'}
        if a == 'shorten':
            l['ended'] = True
            return {'ok': True}
        if a == 'settle':
            if l['status'] != 'active' and not self.broken:
                return {'ok': False}
            if l['bidder'] is None:
                l['status'] = 'expired'
                return {'ok': True}
            fee = 0 if self.broken else TA.fee(l['current_bid'], R)
            self.coins[l['seller']] += l['current_bid'] - fee
            l['status'], l['fee'] = 'sold', fee
            if not self.broken:
                self.owner[l['player']] = l['bidder']
            return {'ok': True}
        return {'ok': False, 'refused': 'unknown action'}


class Market:
    """a fake market for the deeper steps: offers, orders, deliveries, the sweep after `!tester auction expire`"""

    def __init__(self, lose_cancel=False):
        self.bank = {}
        self.sellable = {}
        self.offers = {}
        self.orders = {}
        self.seq = 0
        self.n7 = 5
        self.last = None
        self.lose_cancel = lose_cancel
        self.coins_taken = False

    def handle(self, bot, action, data):
        n = bot.name
        if action == 'open':
            return {'action': 'meta', 'data': {}}
        if action == 'wallet':
            return {'action': 'wallet', 'data': {'gold': self.bank[n]}}
        if action == 'sellable':
            return {'action': 'sellable', 'data': {'items': list(self.sellable.get(n, []))}}
        if action == 'list':
            if data.get('coins') and not self.coins_taken:
                return {'action': 'error', 'data': {'text': 'This item is not sold for that currency here.'}}
            rows = self.sellable[n]
            row = [r for r in rows if r['ref'] == data['ref']][0]
            rows.remove(row)
            self.seq += 1
            self.offers[self.seq] = {'id': self.seq, 'seller': n, 'gold': data['gold'], 'row': row, 'state': 'active'}
            return {'action': 'done', 'data': {'what': 'list', 'id': self.seq}}
        if action == 'cancel':
            o = self.offers[data['id']]
            o['state'] = 'cancelled'
            if not self.lose_cancel:
                self.sellable[o['seller']].append(o['row'])
            return {'action': 'done', 'data': {'what': 'cancel'}}
        if action == 'mine':
            mine = [o for o in self.offers.values() if o['seller'] == n]
            return {'action': 'mine', 'data': {'active': [{'id': o['id'], 'state': o['state']} for o in mine if o['state'] == 'active'],
                                               'closed': [{'id': o['id'], 'state': o['state']} for o in mine if o['state'] != 'active'],
                                               'owed': 1 if self.lose_cancel else 0}}
        if action == 'prices':
            return {'action': 'prices', 'data': {'gold': {'n7': self.n7, 'last': self.last}}}
        if action == 'buy':
            o = self.offers[data['id']]
            o['state'] = 'sold'
            self.bank[n] -= o['gold']
            self.bank[o['seller']] += TA.tax(M, o['gold'])[1]
            self.n7 += 1
            self.last = o['gold']
            return {'action': 'done', 'data': {'what': 'buy'}}
        if action == 'orderPost':
            self.seq += 1
            self.bank[n] -= data['price'] * data['quantity'] + 100
            self.orders[self.seq] = {'id': self.seq, 'buyer': n, 'sid': data['sid'], 'price': data['price'], 'filled': 0, 'state': 'active',
                                     'escrow': data['price'] * data['quantity']}
            return {'action': 'done', 'data': {'what': 'orderPost', 'id': self.seq}}
        if action == 'orderCancel':
            self.orders[data['id']]['state'] = 'cancelled'
            return {'action': 'done', 'data': {}}
        if action == 'myOrders':
            mine = [o for o in self.orders.values() if o['buyer'] == n]
            return {'action': 'myOrders', 'data': {'active': [dict(o) for o in mine if o['state'] == 'active'],
                                                   'closed': [dict(o) for o in mine if o['state'] != 'active']}}
        if action == 'fillable':
            o = self.orders[data['id']]
            items = [{'ref': r['ref'], 'sid': r['sid'], 'iid': '0', 'fill': 1} for r in self.sellable.get(n, []) if r['sid'] == o['sid']]
            return {'action': 'fillable', 'data': {'id': o['id'], 'items': items}}
        if action == 'fill':
            o = self.orders[data['id']]
            o['filled'] += data['count']
            o['state'] = 'filled'
            self.bank[n] += TA.tax(M, o['price'])[1]
            return {'action': 'done', 'data': {'what': 'fill'}}
        return {'action': 'error', 'data': {'text': 'unknown'}}

    def expire(self, kind, oid):
        if kind == 'offer':
            o = self.offers[oid]
            o['state'] = 'expired'
            self.sellable[o['seller']].append(o['row'])
        else:
            o = self.orders[oid]
            o['state'] = 'expired'
            self.bank[o['buyer']] += o['escrow']


BOTS = {}
saved = {}
real = {k: getattr(T, k) for k in ('bazaar_call', 'bazaar_cli', 'sql_rows_try', 'sql_try', 'spare_entries', 'load_state', 'save_state')}
real_probe = T.TesterBot.auction_probe
real_rules = TA.bazaar_rules
asyncio.sleep = _yield
try:
    # the bots' bazaar run is tested with the bazaar open (the code stays for a bazaar that opens again; O868 closed it)
    TA.bazaar_rules = lambda path=None: dict(real_rules(path) if path else real_rules(), enabled=True)
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    probes = []
    lock_open = [False]

    async def fake_probe(self, account, password, name, k, enter=True):
        baz = CUR[0]
        probes.append((account, name, enter))
        on = baz.owner.get(name) == account
        listed_now = any(l['player'] == name and l['status'] == 'active' for l in baz.listings.values())
        if not on:
            return {'result': 'not listed', 'text': '', 'names': [], 'listed': False}
        if not enter:
            return {'result': 'listed', 'text': '', 'names': [name], 'listed': True}
        if listed_now and not lock_open[0]:
            return {'result': 'refused', 'text': 'This character is listed on the Character Bazaar.', 'names': [name], 'listed': True}
        return {'result': 'in', 'text': 'in game for 4 s', 'names': [name], 'listed': True}
    T.TesterBot.auction_probe = fake_probe
    CUR = [None]
    T.bazaar_cli = lambda site: ('/fake/site/plugins/chaos/bazaar_testers.php', None)
    T.bazaar_call = lambda path, site, sd, req: CUR[0].call(path, site, sd, req)
    T.sql_rows_try = lambda st: [['Tester Aaa'], ['Tester Bbb'], ['Tester Ccc']]
    T.sql_try = lambda st: saved.setdefault('sql', []).extend(st) or True
    T.spare_entries = lambda names, classes, sd: [{'account': 'tstbot%010x' % (0xa0 + i), 'password': 'pw%d' % i, 'name': n, 'class': c,
                                                   'vocation': 1, 'level': 60, 'hp': 1, 'mana': 1, 'ml': 1, 'skill': 1, 'town': 1,
                                                   'pos': [1, 1, 7]} for i, (n, c) in enumerate(zip(names, classes))]
    T.load_state = lambda folder: dict(saved.get('state') or {'bots': []})
    T.save_state = lambda folder, st: saved.__setitem__('state', st)
    res = T.Results(3)
    market = Market()

    def mk(i, name, persona):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': 100, 'class': 'Ranger'}, Args(), 1, res,
                        {'rotation': [], 'heal': None})
        b.args.state = '/fake/state'
        b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, (1000 + i, 1000, 7)
        b.mk_closed, b.mk_closed_at = True, time.monotonic() + 3600
        b.persona = persona
        T.ONLINE[b.cid] = b
        BOTS[name] = b

        async def walk_depot(clock):
            return True
        b.walk_depot = walk_depot

        async def mreq(action, data, expect, timeout=6.0, bot=None):
            return market.handle(bot or b, action, data)
        b.mreq = mreq

        async def says(command, kind, wait=4.0):
            parts = command.split()
            if parts[0] == 'auction' and parts[1] == 'expire':
                market.expire(parts[2], int(parts[3]))
                return {'what': 'expire', 'kind': parts[2], 'id': int(parts[3])}
            return None
        b.helper_says = says
        return b

    A = mk(1, 'Tester Aaa', trader)
    B = mk(2, 'Tester Bbb', {'main': 'social', 'mix': {'trader': 0.5, 'social': 0.5, 'hunter': 0, 'explorer': 0}})
    C = mk(3, 'Tester Ccc', hunter)
    D = mk(4, 'Tester Ddd', {'main': 'explorer', 'mix': {'trader': 0.25, 'social': 0.25, 'hunter': 0.25, 'explorer': 0.25}})
    ok(A.ahub() is B.ahub(), 'one auction hub for the bots of a run')

    # the needs in decide: a free walking bot in closed mode may take the ring
    s = A.auction_state(time.monotonic())
    ok(s['on'] and s.get('ring_open'), 'closed mode on, walking: the ring is open')
    ok('auction' in TA.needs(s, A.persona), 'the need')

    # a whole auction: sold
    def ring_coins():
        h = A.ahub()
        return {h.ring[n]['account']: 5000 for n in h.ring}
    CUR[0] = Bazaar({})
    ok(asyncio.run(A.do_auction({'stop': False})), 'the first auction runs')
    h = A.ahub()
    eq(sorted(h.ring), ['Tester Aaa', 'Tester Bbb', 'Tester Ddd'], 'the ring: free walking bots, traders and socials first')
    eq(sorted(e['name'] for e in saved['state']['spares']), ['Tester Zzx', 'Tester Zzy', 'Tester Zzz'], 'the spares in the state first')
    ok(any('`lastlogin`' in x for x in saved['sql']), 'the spares written')
    st = res.d['auction']
    eq(st['bazaar']['first_logins'], 0, 'the fake ring had no owner yet at the first logins')
    # the first auction ran without coins: expired
    eq((st['bazaar']['listed'], st['bazaar']['expired'], st['bazaar']['bids']), (1, 1, 0), 'no coins: no bid, the auction expired')
    eq(st['findings'], {}, 'no finding on an expired auction')
    ok('the lock' not in str(st['findings']), 'the lock held')
    # coins come (the beta's starter coins) and the second auction sells
    CUR[0].coins = ring_coins()
    for sp, acc in h.owner.items():
        CUR[0].owner[sp] = acc
    h.auction_at = -1e9
    ok(asyncio.run(B.do_auction({'stop': False})), 'the second auction runs')
    eq(st['bazaar']['sold'], 1, 'sold')
    ok(st['bazaar']['bids'] >= 2, 'a bid war')
    eq(st['bazaar']['low_bids'], 2, 'a bid under the minimum each auction')
    eq(st['bazaar']['late_bids'], 2, 'a bid after the end each auction')
    ok(st['bazaar']['fees'] > 0 and st['bazaar']['fees'] == TA.fee(st['bazaar']['coins_paid'], R), 'the fee as bazaar_config')
    eq(st['findings'], {}, 'the sale by every rule: no finding')
    ok(any(p[2] is False for p in probes), 'the seller\'s list read after the sale')
    eq(st['bazaar']['settles'], 2, 'the worker\'s settle once per auction (and once more for the double)')
    ok(not A.ahub().auction_due(time.monotonic() + 10 ** 6), 'MAX_AUCTIONS reached')
    ok(any(c.get('action') == 'shorten' for c in CUR[0].calls), 'the test end')

    # a bazaar that breaks every rule: the lock, the minimum, the end, the fee, the transfer, the public page, the double settle
    res2 = T.Results(3)
    for b in (A, B, C, D):
        b.results = res2
    CUR[0] = Bazaar({}, broken=True, public=True)
    lock_open[0] = True
    h2 = A.ahub()
    h2.ring = {n: dict(h.ring[n]) for n in h.ring}
    h2.owner = dict(h.owner)
    CUR[0].owner = dict(h.owner)
    CUR[0].coins = {h2.ring[n]['account']: 5000 for n in h2.ring}
    ok(asyncio.run(A.do_auction({'stop': False})), 'the broken auction runs')
    kinds = set(res2.d['auction']['findings'])
    for k in ('the bazaar lock not held', 'a bid accepted under the minimum', 'a bid accepted after the end', 'gold or fee wrong',
              'character on the wrong account', 'a tester listing on the public page', 'a double settlement'):
        ok(k in kinds, 'finding: ' + k)
    lock_open[0] = False

    # the market deeper on a fake market
    res3 = T.Results(3)
    for b in (A, B, C, D):
        b.results = res3
    market.bank = {n: 100000 for n in BOTS}
    stone = {'ref': 's3.0', 'name': 'Small Stone', 'sid': 1781, 'item': 1781, 'count': 1}
    market.sellable = {'Tester Aaa': [dict(stone), dict(stone, ref='s3.1')], 'Tester Ccc': [dict(stone, ref='s3.0')],
                       'Tester Bbb': [], 'Tester Ddd': []}
    hm = A.ahub()
    hm.ring = {'Tester Bbb': {}, 'Tester Ddd': {}}   # Ccc is not in the ring: the partner
    A._rng = Rng(0.5)
    eq(asyncio.run(A.auction_market({'stop': False}, 'undercut')), True, 'the undercut war')
    m = res3.d['auction']['market']
    ok(m['wars'] == 1 and m['war_listings'] >= 2, 'two bots listed the same kind')
    eq(m['history_checks'], 1, 'the history read around the one deal')
    eq(res3.d['auction']['findings'], {}, 'the war by the rules')
    market.sellable['Tester Aaa'] = [dict(stone, ref='s3.5')]
    eq(asyncio.run(A.auction_market({'stop': False}, 'cancel')), True, 'cancel and relist')
    eq((m['relists'] >= 1, m['cancels'] >= 2), (True, True), 'cancelled, listed again, cancelled')
    eq(asyncio.run(A.auction_market({'stop': False}, 'expire')), True, 'expiry by the helper')
    eq((m['expired'], m['order_expired']), (1, 1), 'an offer and an order expired')
    eq(res3.d['auction']['findings'], {}, 'the item and the escrow came back')
    market.sellable['Tester Aaa'] = [dict(stone, ref='s3.7')]
    eq(asyncio.run(A.auction_market({'stop': False}, 'fill')), True, 'a fill of another bot\'s order')
    eq(m['fills'], 1, 'filled')
    eq(res3.d['auction']['findings'], {}, 'the fill paid')
    market.sellable['Tester Aaa'] = [dict(stone, ref='s3.8')]
    eq(asyncio.run(A.auction_market({'stop': False}, 'coins')), True, 'a coin offer')
    eq(res3.d['auction']['findings'], {}, 'the coin offer refused')
    market.coins_taken, market.lose_cancel = True, True
    market.sellable['Tester Aaa'] = [dict(stone, ref='s3.9')]
    asyncio.run(A.auction_market({'stop': False}, 'coins'))
    kinds = set(res3.d['auction']['findings'])
    ok('a coin offer taken in the testers\' book' in kinds and 'a cancel losing the item' in kinds, 'coins taken, a cancel that loses the item')

    # the gates: closed switch off, a check holding the bot, --teleports
    A.mk_closed = False
    eq(asyncio.run(A.do_auction({'stop': False})), None, 'closed mode off: nothing written')
    eq(res3.d['auction']['closed'], False, 'the report says closed mode was off')
    A.mk_closed = True
    T.PARTY_BUSY.update([A.name])
    eq(asyncio.run(A.do_auction({'stop': False})), None, 'a check holds A: no auction')
    ok(not TA.needs(A.auction_state(time.monotonic()), A.persona), 'and no need')
    T.PARTY_BUSY.clear()
    A.args.walk = False
    eq(asyncio.run(A.do_auction({'stop': False})), None, '--teleports: no auction')
    A.args.walk = True
    text = '\n'.join(TA.report_lines(res.d['auction']))
    ok('sold 1' in text and 'Bazaar and auctions (O815)' in text, 'the report section')
    # O868: the bazaar closed: a bot runs no ring and no auction, and the report says why
    TA.bazaar_rules = real_rules
    res_closed = T.Results(3)
    Bc = mk(9, 'Tester Iii', 'trader')
    Bc.results = res_closed
    eq(asyncio.run(Bc.auction_bazaar()), None, 'O868: no auction while the bazaar is closed')
    hc = T.auction_hub(res_closed)
    ok(hc.stats.get('site') is False and 'closed' in (hc.stats.get('site_why') or ''), 'O868: the run says the bazaar is closed')
    ok(hc.ring_failed and not hc.ring, 'O868: no ring made')
finally:
    TA.bazaar_rules = real_rules
    asyncio.sleep = _real_sleep
    for k, v in real.items():
        setattr(T, k, v)
    T.TesterBot.auction_probe = real_probe
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

# the cleanup by exact names: the spares' bazaar rows before the characters
calls = []


def fake_sql(stmts, db=None):
    calls.append(list(stmts))
    q = stmts[0]
    if 'FROM `players` p JOIN' in q:
        return '901\tTester Zzz\t801\ttstbot00000000a0\t1\n'
    if 'information_schema`.`TABLES` WHERE `TABLE_SCHEMA` = DATABASE() AND (' in q:
        return 'chaos_bazaar_listings\nchaos_bazaar_bids\nchaos_bazaar_log\nchaos_shop_coins\n'
    return ''


real_sql, real_load = T.sql, T.load_state
try:
    T.sql = fake_sql
    T.load_state = lambda folder: {'bots': [], 'spares': [{'account': 'tstbot00000000a0', 'password': 'x', 'name': 'Tester Zzz'},
                                                          {'account': 'evil', 'password': 'x', 'name': 'Player One'}]}

    class CA:
        state = '/fake'
        dry = True
        server_dir = ''
        kick_wait = 0
    import io
    import contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        T.cleanup(CA())
    text = out.getvalue()
    ok("DELETE FROM `chaos_bazaar_listings` WHERE `player_name` IN ('Tester Zzz');" in text, 'the cleanup removes the spares\' listings by name')
    ok('Player One' not in text and "'evil'" not in text, 'a row of the state that is not a tester\'s is never named')
finally:
    T.sql, T.load_state = real_sql, real_load

print('tester_auction_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
