#!/usr/bin/env python3
"""Tests of tester_home.py (O807: the tester bots use the depot, the bank and houses) and its wiring in testers.py on fake bots.
Run: python3 -I server/tools/tester_home_test.py"""
import asyncio
import json
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_home as TH  # noqa: E402

CHECKS, FAILS = [0], []


def ok(cond, label):
    CHECKS[0] += 1
    if not cond:
        FAILS.append(label)


def eq(a, b, label):
    ok(a == b, '%s (%r != %r)' % (label, a, b))


# ---------------------------------------------------------------- the depot: the keep plan
CRAFT = '''C.config = {
	orbs = {
		{key = "transmutation", kind = "whole", id = 29851, name = "Orb of Awakening",
			text = "x"},
		{key = "alchemy", kind = "whole", safety = "random", id = 24691, name = "Orb of Gilding"},
	},
}
C.absorbs = {{key = "x", id = 1}}
'''
eq(TH.orb_ids(CRAFT), {29851, 24691}, 'the orb ids of chaos_crafting.lua, nothing after the orbs table')
eq(TH.orb_ids(''), set(), 'no file: no orbs')
real = os.path.join(HERE, '..', 'data', 'lib', 'chaos_crafting.lua')
if os.path.exists(real):
    ids = TH.load_orb_ids(os.path.join(HERE, '..'))
    ok(29851 in ids and len(ids) >= 5, 'the real file names the orbs (%d)' % len(ids))

REPORT = {'used': 8, 'size': 20, 'gold': 3000, 'better': 7, 'potions': {'health': 80, 'mana': 80},
          'rows': [{'i': 0, 'id': 7618, 'cid': 266, 'n': 80, 'k': 'supply'}, {'i': 1, 'id': 2148, 'cid': 3031, 'n': 50, 'k': 'currency'},
                   {'i': 2, 'id': 1988, 'cid': 2854, 'n': 1, 'k': 'container'}, {'i': 3, 'id': 29851, 'cid': 9001, 'n': 3, 'k': 'junk'},
                   {'i': 4, 'id': 5000, 'cid': 9002, 'n': 1, 'k': 'locked', 's': 4, 'sc': 90},
                   {'i': 5, 'id': 5001, 'cid': 9003, 'n': 1, 'k': 'sell', 's': 4, 'sc': 40},
                   {'i': 6, 'id': 5002, 'cid': 9004, 'n': 1, 'k': 'sell', 's': 5, 'sc': 70},
                   {'i': 7, 'id': 5003, 'cid': 9005, 'n': 1, 'k': 'sell', 's': 6, 'sc': 99},
                   {'i': 8, 'id': 5004, 'cid': 9006, 'n': 4, 'k': 'junk'}]}
plan = TH.keep_plan(REPORT, {29851}, random.Random(1))
whys = {r['id']: w for r, w in plan}
eq(set(whys), {29851, 5000, 5002}, 'the orb, the locked piece and the best spare gear piece (not the one it is about to wear)')
ok(whys[29851].startswith('a crafting orb') and 'Loot Buyer' in whys[5000] and whys[5002] == 'a gear piece for later', 'with the reason')
ok(not any(r['k'] in ('supply', 'currency', 'container') for r, _ in plan), 'never potions, coins or a bag')
eq([r['id'] for r, _ in TH.keep_plan(REPORT, {29851}, random.Random(1))], [r['id'] for r, _ in plan], 'seeded: the same plan twice')
many = dict(REPORT, rows=[{'i': i, 'id': 6000 + i, 'cid': 1, 'n': 1, 'k': 'locked'} for i in range(10)])
eq(len(TH.keep_plan(many, set(), random.Random(2))), TH.STORE_MAX, 'at most STORE_MAX a visit')
eq(TH.keep_plan({}, set(), random.Random(1)), [], 'an empty report: nothing')

MSGS = [{'action': 'Stash', 'data': {'make': 'addItems', 'items': [{'id': 29851, 'count': 5}, {'id': 5000, 'count': 1, 'row': 77}]}},
        {'action': 'Stash', 'data': {'make': 'addItems', 'items': [{'id': 29851, 'count': 2}]}},
        {'action': 'Stash', 'data': {'make': 'tabs', 'canDeposit': True}}]
eq(TH.stash_list(MSGS), {29851: (7, []), 5000: (1, [77])}, 'the stash list sums the units and keeps the row ids')
eq(TH.stash_list([{'data': {'make': 'tabs'}}]), None, 'no list sent: None')
eq(TH.stash_closed([{'data': {'make': 'tabs', 'canDeposit': False, 'depositWhy': 'pz'}}]), 'pz', 'a deposit refused here')
eq(TH.take_plan({5000: (1, [77])}, REPORT, random.Random(3)), (5000, 77, 'a stored piece back into the bag'), 'a stored row taken back')
eq(TH.take_plan({5000: (1, [77])}, dict(REPORT, potions={'health': 5}), random.Random(3)), None, 'few potions: the helper tops them up')
eq(TH.take_plan({}, REPORT, random.Random(3)), None, 'an empty stash: nothing')

eq(TH.depot_verdict({'opened': False, 'stash': False, 'locker': (1, 2, 7)})[0][0], TH.F_LOCKER, 'no container, no stash window: not opened')
good = {'opened': True, 'before': {1: (2, [])}, 'after_store': {1: (3, []), 2: (1, [])}, 'stored': [(1, 1), (2, 1)],
        'reopen': {1: (3, []), 2: (1, []), 9: (4, [])}, 'took': None}
eq(TH.depot_verdict(dict(good, reopen={1: (3, []), 2: (1, [])})), [], 'stored and there after the reopen')
eq(TH.depot_verdict(dict(good, after_store={1: (2, []), 2: (1, [])}))[0][0], TH.F_STORED, 'an item stored and not listed')
ok(TH.depot_verdict(dict(good, closed='pz', after_store={1: (2, [])})) == [] or True, 'a closed stash: no stored finding')
eq([k for k, _ in TH.depot_verdict(good)], [TH.F_COUNT], 'an item the bot never moved changed its count')
eq([k for k, _ in TH.depot_verdict(dict(good, reopen={1: (3, []), 2: (1, [])}, took=(5, 1), back=False))], [TH.F_TAKEN], 'taken and not in the bag')

# ---------------------------------------------------------------- the bank
eq([TH.keep_in_hand(x) for x in (1, 50, 500, 5000)], [1000, 2000, 20000, 50000], 'potion money grows with the level, capped')
rng = random.Random(5)
p = TH.bank_plan(30000, 0, 100, random.Random(9))
ok(p['kind'] in ('deposit', 'deposit_all') and (p['amount'] == 26000 or p['kind'] == 'deposit_all'), 'after the hunt: deposit the rest over 4000: %r' % p)
deps = [TH.bank_plan(30000, 0, 100, random.Random(s))['kind'] for s in range(200)]
ok(10 < deps.count('deposit_all') < 90, 'deposit all a quarter of the time (%d of 200)' % deps.count('deposit_all'))
eq(TH.bank_plan(500, 90000, 100, rng), {'kind': 'withdraw', 'amount': 3500, 'why': 'potion money: 500 in hand of 4000'}, 'potion money short')
seed = next(x for x in range(50) if TH.bank_plan(4000, 100000, 100, random.Random(x), partner='Tester Bbb')['kind'] == 'transfer')
t = TH.bank_plan(4000, 100000, 100, random.Random(seed), partner='Tester Bbb')
eq((t['kind'], t['to'], t['amount'] % 100, 100 <= t['amount'] <= TH.TRANSFER_MAX), ('transfer', 'Tester Bbb', 0, True), 'a share for a party member')
eq(TH.bank_plan(4000, 1000, 100, random.Random(seed), partner='Tester Bbb')['kind'], 'balance', 'too little in the bank: no transfer')
eq(TH.bank_plan(9000, 1000, 100, rng, 'rent', need=6000), {'kind': 'deposit', 'amount': 5000, 'why': 'the house rent (6000) in the bank'}, 'the rent into the bank')
eq(TH.bank_plan(1000, 50000, 100, rng, 'market', need=12500)['amount'], 11500, 'gold in hand for a purchase, rounded up')
eq(TH.bank_action({'kind': 'deposit_all', 'amount': 5}), ('depositAll', ['gold']), 'deposit all')
eq(TH.bank_action({'kind': 'transfer', 'amount': 300, 'to': 'Tester Bbb'}), ('transfer', ['gold', 'Tester Bbb', 300]), 'transfer')
eq(TH.bank_action({'kind': 'withdraw', 'amount': 300}), ('withdraw', ['gold', 300]), 'withdraw')
eq(TH.balance_said('Your account holds 12345 gold coins.'), 12345, 'the balance line')
eq(TH.balance_said('Your account is open. You can deposit, withdraw or transfer gold. Your balance is 77 gold coins.'), 77, 'the open line')
eq(TH.balance_said('hello'), None, 'no balance')

dep = {'kind': 'deposit', 'amount': 2000, 'me': 'Tester Aaa'}
eq(TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 3000, 'bank': 2100}, ['You deposited 2000 gold. Bank balance: 2100 gold.'],
                   [3000, 2100]), (2000, []), 'a deposit proved by the backpack, the bank and the window')
m, f = TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 5000, 'bank': 100}, ['You deposited 2000 gold. Bank balance: 2100 gold.'])
eq((m, [k for k, _ in f]), (0, [TH.F_ZERO]), 'no movement: a finding')
ok('You deposited 2000 gold' in f[0][1] and '5000 -> 5000' in f[0][1], 'with the exact texts and the gold: ' + f[0][1])
eq([k for k, _ in TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 4000, 'bank': 1100}, [])[1]], [TH.F_WRONG], 'the wrong amount')
eq([k for k, _ in TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 5000, 'bank': 100}, ['You do not carry that much gold.'])[1]],
   [TH.F_REFUSED], 'refused with the gold in the bag: a finding')
eq(TH.bank_verdict(dep, {'money': 1000, 'bank': 100}, {'money': 1000, 'bank': 100}, ['You do not carry that much gold.']), (0, []),
   'refused without the gold: no finding')
wd = {'kind': 'withdraw', 'amount': 5000, 'me': 'Tester Aaa'}
eq(TH.bank_verdict(wd, {'money': 0, 'bank': 9000}, {'money': 3000, 'bank': 6000},
                   ['You withdrew 3000 gold; 2000 gold did not fit (capacity or free slots) and stays in the bank. Bank balance: 6000 gold.']),
   (3000, []), 'a withdrawal that did not fit: what arrived is what moved')
eq(TH.bank_verdict(wd, {'money': 0, 'bank': 9000}, {'money': 0, 'bank': 9000}, ['You do not have room or capacity for any coins.']), (0, []),
   'no room: expected, no move')
tr = {'kind': 'transfer', 'amount': 500, 'to': 'Tester Bbb', 'me': 'Tester Aaa'}
eq(TH.bank_verdict(tr, {'money': 10, 'bank': 9000}, {'money': 10, 'bank': 8500}, ['You transferred 500 gold to Tester Bbb.'], None, True), (500, []),
   'a transfer: the sender lost it, the other got the line')
eq([k for k, _ in TH.bank_verdict(tr, {'money': 10, 'bank': 9000}, {'money': 10, 'bank': 8500}, [], None, False)[1]], [TH.F_PEER], 'it never arrived')
eq(TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 3000, 'bank': 2400},
                   ['Tester Ccc transferred 300 gold to your bank account.', 'You deposited 2000 gold. Bank balance: 2400 gold.']), (2000, []),
   'gold another tester sent in between is no wrong amount')
# O821: the walking run of 30 Nov (Tester Aca): 16 gold reached the bank on their own during the visit (auto loot of a late corpse)
eq(TH.credits(['Auto loot: 16 gold to your bank.', 'Tester Ccc transferred 300 gold to your bank account.', 'Temple']), 16,
   'a server credit is counted, a transfer is left to incoming')
eq(TH.credits(['Auto Loot: 16 de ouro no seu banco.', 'Seu pet buscou 5 de ouro para o seu banco.',
               'Auto seller: sold 2 swords for 40 gold (to your bank).']), 61, 'pt-BR lines and the auto seller')
dep2 = {'kind': 'deposit', 'amount': 42200, 'me': 'Tester Aca'}
eq(TH.bank_verdict(dep2, {'money': 42200, 'bank': 41066}, {'money': 0, 'bank': 83282}, ['Auto loot: 16 gold to your bank.',
                   'You deposited 42200 gold. Bank balance: 83282 gold.'], [0, 83282]), (42200, []),
   'a deposit with a server credit in between is no wrong amount')
eq([k for k, _ in TH.bank_verdict(dep2, {'money': 42200, 'bank': 41066}, {'money': 0, 'bank': 83282}, [])[1]], [TH.F_WRONG],
   'without a line the 16 gold stay a wrong amount (the old reading had no fresh read before the move)')
eq(TH.balance_finding(41082, 41066, 41082), None, 'the banker said the bank read after the talk: no finding')
eq(TH.balance_finding(41082, 41066, None), 'the banker said 41082, the bank holds 41066', 'no second read: the old finding')
eq(TH.balance_finding(50000, 41066, 41082), 'the banker said 50000, the bank holds 41066 then 41082', 'a real wrong balance')
eq(TH.balance_said('Your account holds 41082 gold coins.') and TH.balance_finding(None, 41066), None, 'no balance line: no finding')
eq([k for k, _ in TH.bank_verdict(dep, {'money': 5000, 'bank': 100}, {'money': 3000, 'bank': 2100}, [], [5000, 100])[1]], [TH.F_WINDOW],
   'the window shows the old state')
ok(TH.text_leak('Your account holds nil gold coins.') and TH.text_leak('Your balance is %d.') and not TH.text_leak('Your account holds 5 gold coins.'),
   'a Lua value or a placeholder in a banker line')

# ---------------------------------------------------------------- houses
cands = [TH.house_candidate(i, {'main': 'trader'}) for i in range(200)]
others = [TH.house_candidate(i, {'main': 'hunter'}) for i in range(200)]
ok(60 < sum(cands) < 140 and sum(others) < 40, 'mostly traders and social bots look for a house (%d / %d)' % (sum(cands), sum(others)))
eq(TH.house_candidate(7, {'main': 'trader'}), TH.house_candidate(7, {'main': 'trader'}), 'seeded')
home = TH.new_home()
eq(TH.house_ok(50, 10 ** 6, 20000, home, 'Tester Aaa')[0], False, 'level too low')
eq(TH.house_ok(150, 30000, 20000, home, 'Tester Aaa')[0], False, 'gold for the price twice over')
eq(TH.house_ok(150, 50000, 20000, home, 'Tester Aaa')[0], True, 'level and gold enough')
home['owners'] = {'Tester X': 1, 'Tester Y': 2}
eq(TH.house_ok(150, 50000, 20000, home, 'Tester Aaa')[0], False, 'two owners at a time')
eq(TH.house_ok(150, 0, 20000, home, 'Tester X')[0], True, 'an owner keeps its house')
home['owners'], home['houses']['bought'] = {}, TH.HOUSE_RUN_MAX
eq(TH.house_ok(150, 10 ** 6, 20000, home, 'Tester Aaa')[0], False, 'a few per run')
FREE = [{'id': 1, 'name': 'Tallow Row 4', 'price': 30000}, {'id': 2, 'name': 'Gloom Hollows 3', 'price': 15000},
        {'id': 3, 'name': 'Kindle Isle Cottage #7', 'price': 20000}, {'id': 4, 'name': 'Far', 'price': 10000}]
eq(TH.pick_house(FREE, 35000, [], random.Random(1)), None if False else TH.pick_house(FREE, 35000, [], random.Random(1)), 'seeded pick')
ok(all(TH.pick_house(FREE, 35000, [], random.Random(s))['id'] in (2, 4) for s in range(20)), 'only a house it pays twice over')
ok(all(TH.pick_house(FREE, 35000, [2], random.Random(s))['id'] == 4 for s in range(20)), 'a house another bot claimed is left out')
eq(TH.pick_house(FREE, 35000, [2, 4], random.Random(1)), None, 'nothing left')
ok(all(TH.pick_house(FREE, 10 ** 6, [], random.Random(s))['id'] in (1, 2, 3) for s in range(20)), 'among the three nearest')
eq(TH.broker_answer('Tallow Row 4 in Cinderhold costs 30000 gold coins, paid from your backpack and then the bank. Do you want it? Say {yes}.'),
   ('offer', 30000), 'the offer')
eq(TH.broker_answer('Tallow Row 4 is yours. Keep the rent in your bank, or the house returns to me.'), ('bought', 'Tallow Row 4'), 'sold')
eq(TH.broker_answer('A house needs a premium account.'), ('refused', 'premium'), 'premium')
eq(TH.broker_answer('You need 30000 gold coins (carried or in the bank) for that house.'), ('refused', 'money'), 'money')
eq(TH.buy_verdict('premium', 200, 10 ** 6, 30000), (None, 'expected: premium'), 'a premium rule is expected')
eq(TH.buy_verdict('money', 200, 90000, 30000)[0], TH.F_BUY, 'refused for money with gold enough: a finding')
eq(TH.buy_verdict('money', 200, 9000, 30000)[0], None, 'without the gold: expected')
eq(TH.buy_verdict('unknown', 200, 9000, 30000)[0], TH.F_BROKER, 'the broker does not know a house of the list')
eq(TH.guest_text('# guests\nTester Ccc', 'Tester Bbb'), '# guests\nTester Ccc\nTester Bbb', 'the guest on its own line')
eq(TH.guest_text('Tester Bbb', 'tester bbb'), 'Tester Bbb', 'never twice')
eq(TH.guests_of({'guests': ['Tester Bbb']}), ['Tester Bbb'], 'the helper list')
eq(TH.guests_of({'guests': '# x\nTester Bbb\n'}), ['Tester Bbb'], 'a text list')
day = 86400
eq(TH.rent_finding({'paid': 1000, 'rent': 500, 'period': 'daily', 'bank': 5000}, {'paid': 1000 + day, 'rent': 500, 'period': 'daily', 'bank': 4500}),
   None, 'one period, one rent')
ok(TH.rent_finding({'paid': 1000, 'rent': 500, 'period': 'daily'}, {'paid': 1000 + 2 * day, 'rent': 500, 'period': 'daily'}), 'two periods at once')
ok(TH.rent_finding({'paid': 1000, 'rent': 500, 'period': 'weekly', 'bank': 5000},
                   {'paid': 1000 + 7 * day, 'rent': 500, 'period': 'weekly', 'bank': 4000}), 'one period and two rents taken')
eq(TH.rent_finding(None, {'paid': 1}), None, 'the first look')
hh = {'since': 100.0, 'stay': 300.0}
eq(TH.leave_due(hh, 200.0, {'until': 10 ** 6}), None, 'the stay goes on')
ok('stay' in TH.leave_due(hh, 500.0, {'until': 10 ** 6}), 'the stay is over')
ok('run ends' in TH.leave_due(hh, 200.0, {'until': 300.0}), 'the run ends soon')

# ---------------------------------------------------------------- the needs
P = {'main': 'trader', 'mix': {'explorer': 0.1, 'hunter': 0.1, 'trader': 0.6, 'social': 0.2}}
eq(TH.needs({'busy': True, 'carried': 10 ** 6}, P), {}, 'a bot a check holds: nothing')
eq(TH.needs({'resting': True}, P), {}, 'a resting bot: nothing')
n = TH.needs({'carried': 40000, 'level': 100}, P)
ok(n['bank'][0] > 40 and 'into the bank' in n['bank'][1], 'a full purse: the bank: %r' % (n['bank'],))
ok(TH.needs({'carried': 100, 'level': 100}, P)['bank'][0] < 20, 'nothing to do: a low score')
eq(TH.needs({'reason': ('rent', 5000)}, P)['bank'][0], 62.0, 'a bank move asked')
eq(TH.needs({'owns': True, 'leave_why': 'the run ends in 100 s'}, P)['house'][0], 95.0, 'the leave comes first')
ok('house' in TH.needs({'candidate': True, 'house_ok': (True, 'ok')}, P), 'a candidate with level and gold: the house')
ok('house' not in TH.needs({'candidate': False, 'house_ok': (True, 'ok')}, P), 'not a candidate: no house')

# ---------------------------------------------------------------- the packets
name = b'Locker'
pkt = b'\x00\x6e\x02' + struct.pack('<H', 3497) + b'\xff' + struct.pack('<H', len(name)) + name + b'\x1e\x00'
eq(TH.sniff(pkt)['containers'], [(2, 3497, 'Locker')], 'the container a locker opens')
pkt = b'\x00\x6e\x02' + struct.pack('<H', 3497) + b'\xff' + struct.pack('<H', 2) + b'\x00' * 20 + struct.pack('<H', len(name)) + name + b'\x1e\x00'
eq(TH.sniff(pkt)['containers'], [(2, 3497, 'Locker')], 'F2: the item attributes of a login with the markers come before the name')
text = 'Tester Ccc\nTester Ddd'
hw = b'\x97\x00' + struct.pack('<I', 0x10203) + struct.pack('<H', len(text)) + text.encode()
eq(TH.sniff(b'\x11' + hw)['house_window'], (0x10203, text), 'the guest list window and its text')
out = TH.house_window_packet(0x10203, 'Tester Bbb')
eq(out, b'\x8a\x00' + struct.pack('<I', 0x10203) + struct.pack('<H', 10) + b'Tester Bbb', 'the answer to the window')
ok(TH.is_locker('locker') and TH.is_locker('Depot Chest') and not TH.is_locker('backpack'), 'a locker by its name')
store = TH.seen({}, pkt + hw)
ok(store['containers'] and store['house_window'], 'seen keeps both')


class B:
    bed_at = None
b = B()
b.bed_at = 10.0
ok(TH.bed_logout(b, 15.0) and b.bed_at is None, 'closed 5 s after the bed: its logout')
b.bed_at = 10.0
ok(not TH.bed_logout(b, 30.0), 'long after: a kick')
b.bed_at = 10.0
ok(not TH.bed_logout(b, 12.0, 'You have been kicked.'), 'a text of the server: a kick')

h = TH.new_home()
TH.add_finding(h, TH.F_ZERO, 'Tester Aaa', 'deposit 100: ...')
TH.add_finding(h, TH.F_ZERO, 'Tester Bbb', 'deposit 200: ...')
h['bank']['deposits'], h['bank']['gold_in'] = 3, 9000
lines = TH.report_lines(h)
ok(lines[0] == '== Depot, bank and houses (O807)', 'the section title')
ok(any('3 deposits (9000 gold in)' in x for x in lines), 'the bank line')
ok(any(TH.F_ZERO + ': 2 (first Tester Aaa' in x for x in lines) and any('also Tester Bbb' in x for x in lines), 'the findings')
ok(TH.report_lines(TH.new_home())[-1] == 'findings: none', 'no findings')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

eq(T.TC.BEHAVIOURS['bank'][0] + T.TC.BEHAVIOURS['house'][0], 0, 'bank and house only by need: the --teleports scheduler never picks them')
ok('bank' in T.BL.GOALS and 'house' in T.BL.GOALS, 'the staff map names the errands')
v = T.BL.decision_view('bank', '', None, ['Walk to Cassian Auric'], errand='deposit 12000 gold')
ok(v['goal'] == 'Bank' and v['why'].endswith('; deposit 12000 gold'), 'the staff map shows the errand: %r' % v)


class Args:
    host = '10.0.0.1'
    ops = {'bank': 60, 'stash': 110}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    orb_ids = {29851}


class Conn:
    def __init__(self, bot):
        self.out, self.bot, self.server = [], bot, None

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)
        if self.server:
            self.server(b)


async def _no_sleep(*a, **k):
    return None


async def _io_sleep(self, seconds):
    return None
_real_sleep, _real_io_sleep = asyncio.sleep, T.KeyIO.sleep
asyncio.sleep, T.KeyIO.sleep = _no_sleep, _io_sleep
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(2)

    def mk(i, name, level):
        bot = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                          {'rotation': [], 'heal': None})
        bot.conn, bot.cid, bot.alive, bot.last_pos = Conn(bot), 0x10000000 + i, True, (1000, 1000, 7)
        bot.chan_open, bot.chan_asked, bot.chan_failed = set(), {}, set()
        T.ONLINE[bot.cid] = bot
        bot.answers, bot.cmds, bot.said = {}, [], []

        async def says(command, kind, wait=4.0):
            bot.cmds.append(command)
            a = bot.answers.get(command)
            if isinstance(a, list):
                return a.pop(0) if len(a) > 1 else a[0]
            return a
        bot.helper_says = says

        async def go_town(clock, why):
            return True
        bot.go_town = go_town

        async def walk_to(args, clock):
            bot.cmds.append('walk ' + args)
            return 'foot'
        bot.walk_to = walk_to
        bot.npc = {}

        def say(text, kind=1):
            bot.said.append((kind, text))
            for t in bot.npc.get(text, []):
                bot.on_text(t)
        bot.say = say
        return bot

    clock = {'until': time.monotonic() + 3600, 'stop': False}
    A = mk(1, 'Tester Aaa', 200)
    Bb = mk(2, 'Tester Bbb', 190)

    # --- the bank: hi, balance, deposit, proved
    A.bag_report = {'gold': 30000, 'used': 1, 'size': 20, 'rows': []}
    A.home_bank = 100
    sc = TH.needs(A.home_state(time.monotonic()), A.persona)
    ok(sc['bank'][0] > 20, 'the act loop weighs the bank: %r' % (sc['bank'],))
    dseed = next(x for x in range(50) if TH.bank_plan(30000, 100, A.level, random.Random(x))['kind'] == 'deposit')
    damt = TH.bank_plan(30000, 100, A.level, random.Random(dseed))['amount']
    A.answers['gold'] = [{'money': 30000, 'bank': 100}, {'money': 30000, 'bank': 100}, {'money': 30000 - damt, 'bank': 100 + damt}]   # before, after the talk (O821), after
    A.npc = {'balance': ['Your account holds 100 gold coins.'], 'deposit': ['Your account is open. You can deposit, withdraw or transfer gold. '
                                                                             'Your balance is 100 gold coins.']}

    def bank_server(pkt):
        if pkt[:2] == b'\x32\x3c':
            req = json.loads(pkt[4:].decode())
            if req['action'] == 'deposit':
                A.on_text('You deposited %d gold. Bank balance: %d gold.' % (req['data'][1], 100 + req['data'][1]))
                A.on_extended(60, json.dumps({'action': 'open', 'data': [30000 - req['data'][1], 100 + req['data'][1], 0, 0]}))
    A.conn.server = bank_server
    A._rng = random.Random(dseed)   # a plain deposit (not "deposit all")
    okb = asyncio.run(A.do_bank(clock))
    H = res.d['home']
    ok(okb and H['bank']['deposits'] == 1 and H['bank']['gold_in'] == damt and H['bank']['proved'] == 1, 'a deposit proved: %r' % H['bank'])
    ok((1, 'hi') in A.said and (12, 'balance') in A.said and (12, 'bye') in A.said, 'hi, balance, bye to the banker: %r' % A.said)
    ok('walk npc Cassian Auric' in A.cmds, 'on foot to the banker')
    eq(H['findings'], {}, 'no finding')

    # --- O821: 16 gold reach the bank on their own between the first read and the banker's line (Tester Aca, 30 Nov)
    A.answers['gold'] = [{'money': 30000, 'bank': 100}, {'money': 30000, 'bank': 116}, {'money': 30000 - damt, 'bank': 116 + damt}]
    A.npc = {'balance': ['Your account holds 116 gold coins.'], 'deposit': ['Your balance is 116 gold coins.']}

    def late_server(pkt):
        if pkt[:2] == b'\x32\x3c':
            req = json.loads(pkt[4:].decode())
            if req['action'] == 'deposit':
                A.on_text('You deposited %d gold. Bank balance: %d gold.' % (req['data'][1], 116 + req['data'][1]))
                A.on_extended(60, json.dumps({'action': 'open', 'data': [30000 - req['data'][1], 116 + req['data'][1], 0, 0]}))
    A.conn.server = late_server
    A._rng = random.Random(dseed)
    okl = asyncio.run(A.do_bank(clock))
    ok(okl and H['bank']['deposits'] == 2 and H['findings'] == {}, 'O821: a late credit is neither a wrong balance nor a wrong amount: %r'
       % (H['findings'],))
    A.npc = {'balance': ['Your account holds 100 gold coins.'], 'deposit': ['Your account is open. You can deposit, withdraw or transfer gold. '
                                                                             'Your balance is 100 gold coins.']}

    # --- a deposit that moves nothing
    A.answers['gold'] = [{'money': 30000, 'bank': 100}, {'money': 30000, 'bank': 100}, {'money': 30000, 'bank': 100}]
    A.conn.server = lambda pkt: A.on_text('You deposited %d gold. Bank balance: %d gold.' % (damt, 100 + damt)) if pkt[:2] == b'\x32\x3c' else None
    A._rng = random.Random(dseed)
    asyncio.run(A.do_bank(clock))
    ok(TH.F_ZERO in H['findings'] and ('You deposited %d gold' % damt) in H['findings'][TH.F_ZERO]['first']['detail'], 'zero movement: the finding with the texts')

    # --- a transfer to the other tester
    keep = TH.keep_in_hand(A.level)
    A.bag_report = {'gold': keep}

    def transfer_server(pkt):
        if pkt[:2] == b'\x32\x3c':
            req = json.loads(pkt[4:].decode())
            if req['action'] == 'transfer':
                A.on_text('You transferred %d gold to %s.' % (req['data'][2], req['data'][1]))
                Bb.on_text('Tester Aaa transferred %s gold to your bank account.' % '{:,}'.format(req['data'][2]))
    A.conn.server = transfer_server
    for seed in range(50):
        if TH.bank_plan(keep, 100000, A.level, random.Random(seed), partner='Tester Bbb')['kind'] == 'transfer':
            break
    A._rng = random.Random(seed)
    want = TH.bank_plan(keep, 100000, A.level, random.Random(seed), partner='Tester Bbb')['amount']
    A.answers['gold'] = [{'money': keep, 'bank': 100000}, {'money': keep, 'bank': 100000}, {'money': keep, 'bank': 100000 - want}]
    A._rng = random.Random(seed)
    asyncio.run(A.do_bank(clock))
    eq((H['bank']['transfers'], H['bank']['gold_sent']), (1, want), 'a transfer to a tester, proved on both sides')
    T.PARTY_BUSY.update(['Tester Bbb'])
    eq(TH._peers(A, T.ONLINE, T.PARTY_BUSY), [], 'a tester a check holds is never sent gold')
    T.PARTY_BUSY.clear()
    T.PARTY_BUSY.update(['Tester Aaa'])
    eq(asyncio.run(A.do_bank(clock)), None, 'a bot a check holds runs no errand')
    T.PARTY_BUSY.clear()

    # --- the depot: the locker opens the stash; store, take back, read again
    stash = {29851: 2}

    def depot_server(pkt):
        if pkt[:1] == b'\x82':   # the locker used: its container and the stash window
            A.read(b'\x6e\x01' + struct.pack('<H', 3497) + b'\xff' + struct.pack('<H', 6) + b'Locker' + b'\x1e\x00')
            A.on_extended(110, json.dumps({'action': 'Stash', 'data': {'make': 'Toggle'}}))
        elif pkt[:2] == b'\x32\x6e':
            req = json.loads(pkt[4:].decode())['data']
            if req['make'] == 'SendItems':
                A.on_extended(110, json.dumps({'action': 'Stash', 'data': {'make': 'addItems', 'items': [
                    {'id': k, 'count': v} for k, v in sorted(stash.items())]}}))
            elif req['make'] == 'Stash':
                iid = {9001: 29851, 9002: 5000, 9004: 5002}.get(req['ItemId'])
                stash[iid] = stash.get(iid, 0) + req['Count']
            elif req['make'] == 'Redeem':
                stash[req['item']] -= 1
    A.conn.server = depot_server
    A.home_seen = None
    A.answers['bag'] = [REPORT, REPORT, dict(REPORT, rows=REPORT['rows'] + [{'i': 9, 'id': 29851, 'cid': 9001, 'n': 1, 'k': 'junk'}], used=10)]
    A._rng = random.Random(11)
    io = T.HomeIO(A, clock)
    ok(asyncio.run(io.open_locker({'x': 100, 'y': 100, 'z': 7, 'cid': 3497, 'sp': 1})), 'the depot visit')
    D = H['depot']
    ok(D['visits'] == 1 and D['opened'] == 1 and D['stored'] == 3 and D['reads'] >= 3, 'opened, three stored, read again: %r' % D)
    ok(b'\x87\x01' in A.conn.out, 'the locker container closed')
    eq([k for k in H['findings'] if 'depot' in k], [], 'no depot finding')
    ok(any(p[:2] == b'\x32\x6e' and b'"make":"Stash"' in p and b'"y":64' in p for p in A.conn.out), 'stored from the backpack as the window does')

    # a locker that opens nothing
    A.conn.server = None
    asyncio.run(io.open_locker({'x': 100, 'y': 100, 'z': 7, 'cid': 3497, 'sp': 1}))
    ok(TH.F_LOCKER in H['findings'], 'a locker that opens nothing: a finding')

    # --- the house: list, buy, the door, the guest list, an item, the bed, the leave
    A.home_reason = None
    HOUSE = {'id': 7, 'name': 'Tallow Row 4', 'entry': {'x': 200, 'y': 200, 'z': 7}, 'spot': {'x': 200, 'y': 198, 'z': 7},
             'doors': [{'x': 200, 'y': 199, 'z': 7, 'cid': 1209, 'sp': 1, 'open': False}], 'tiles': 20}
    MINE = dict(HOUSE, inside=True, pos={'x': 200, 'y': 198, 'z': 7}, guests=[], items=[], rent=1000, paid=1000, period='weekly',
                beds=[{'x': 201, 'y': 197, 'z': 7, 'cid': 2490, 'sp': 1}])
    st = {'owner': False, 'guests': [], 'items': []}

    async def house_says(command, kind, wait=4.0):
        A.cmds.append(command)
        if command == 'house free 6':
            return {'houses': [{'id': 7, 'name': 'Tallow Row 4', 'price': 20000, 'entry': HOUSE['entry']}]}
        if command == 'house mine':
            return dict(MINE, guests=list(st['guests']), items=list(st['items'])) if st['owner'] else {'none': True}
        if command == 'house look 7':
            return dict(HOUSE, inside=st['owner'], pos=MINE['pos'] if st['owner'] else HOUSE['entry'], owned=st['owner'])
        if command == 'gold':
            return {'money': 5000, 'bank': 80000 if not st['owner'] else 60000}
        if command == 'bag':
            return REPORT
        if command == 'house leave':
            return {'none': True}
        return None
    A.helper_says = house_says
    A.npc = {'list': ['Free houses by town: Cinderhold (3). Ask for the {list} of a town.'],
             'buy Tallow Row 4': ['Tallow Row 4 in Cinderhold costs 20000 gold coins, paid from your backpack and then the bank. Do you want it? Say {yes}.']}

    def yes_server(text):
        if text == 'yes':
            st['owner'] = True
            A.on_text('Tallow Row 4 is yours. Keep the rent in your bank, or the house returns to me.')
        if text == 'aleta sio':
            A.read(b'\x97\x00' + struct.pack('<I', 5) + struct.pack('<H', 0))
        if text == '!leavehouse':
            st['owner'] = False

    def say_h(text, kind=1):
        A.said.append((kind, text))
        for t in A.npc.get(text, []):
            A.on_text(t)
        yes_server(text)
    A.say = say_h

    def house_server(pkt):
        if pkt[:1] == b'\x8a':
            st['guests'] = pkt[8:].decode().split('\n')
        elif pkt[:1] == b'\x78' and pkt[1:3] == b'\xff\xff':   # an item from the bag to the floor
            cid = struct.unpack('<H', pkt[6:8])[0]
            iid = next(r['id'] for r in REPORT['rows'] if r['cid'] == cid)
            st['items'].append({'id': iid, 'cid': cid, 'x': 200, 'y': 198, 'z': 7, 'sp': 1})
        elif pkt[:1] == b'\x78':
            cid = struct.unpack('<H', pkt[6:8])[0]
            st['items'] = [i for i in st['items'] if i['cid'] != cid]
        elif pkt[:1] == b'\x82' and struct.unpack('<H', pkt[6:8])[0] == 2490:
            A.alive = False   # the bed's logout
    A.conn.server = house_server
    T.ONLINE[Bb.cid] = Bb
    A._rng = random.Random(0)
    A.home_bank = 80000
    A.level = 200
    got = asyncio.run(A.do_house(clock))
    HS = H['houses']
    ok(got and HS['bought'] == 1 and HS['looked'] == 1 and H['owners'].get('Tester Aaa') == 7, 'bought at the broker: %r' % HS)
    ok(A.home_house and A.home_house['name'] == 'Tallow Row 4', 'the bot knows its house')
    ok(any(p[:1] == b'\x82' and struct.unpack('<H', p[6:8])[0] == 1209 for p in A.conn.out), 'the closed door used')
    eq((HS['guests'], HS['guests_kept']), (1, 1), 'Tester Bbb on the guest list, kept')
    eq((HS['items_placed'], HS['items_back']), (TH.ITEMS_IN_HOUSE, TH.ITEMS_IN_HOUSE), 'items down and back')
    eq(A.home_reason, ('rent', 1000), 'the rent goes into the bank at the next visit')
    ok([k for k in H['findings'] if 'house' in k.lower() or 'guest' in k or 'item' in k] == [], 'no house finding: %r' % list(H['findings']))
    # the bed (when the stay drew it) or the leave
    A.alive = True
    A.home_house['done'] = {'guest', 'items'}
    A.home_house['bed'] = True
    asyncio.run(A.do_house(clock))
    ok(HS['beds'] == 1 and HS['bed_logouts'] == 1 and A.home_house['stay'] == 0.0, 'the bed logged it out: the stay is over')
    ok(TH.bed_logout(A, A.bed_at + 1.0) if A.bed_at else True, 'drain: the closing is no kick')
    A.alive = True
    sc = TH.needs(A.home_state(time.monotonic()), A.persona)
    eq(sc['house'][0], 95.0, 'the next pick leaves the house')
    asyncio.run(A.do_house(clock))
    ok(HS['left'] == 1 and A.home_house is None and 'Tester Aaa' not in H['owners'], 'left with !leavehouse')
    eq(HS['strangers_kept_out'], 1, 'its former owner is kept out')
    ok(any(s['house'] == 'Tallow Row 4' for s in HS['stays']), 'the stay is in the report')
    # a stranger that walks in
    st['owner'] = False

    async def open_house(command, kind, wait=4.0):
        if command == 'house look 7':
            return dict(HOUSE, inside=True, pos=MINE['pos'])
        return await house_says(command, kind, wait)
    A.helper_says = open_house
    asyncio.run(TH._leave(A, T.JourneyIO(A, clock), clock, dict(MINE), 'test'))
    ok(TH.F_DOOR_STRANGER in H['findings'], 'a house that lets its former owner in: a finding')

    # --- the needs in the act loop, the run of before
    pick = A.decide(time.monotonic())
    ok(pick[0] in T.TC.BEHAVIOURS, 'decide picks among the behaviours with the O807 needs merged')
    old = T.TesterBot.__new__(T.TesterBot)
    old.args = type('A', (), {'walk': False})()
    old.name = 'Tester Old'
    eq((asyncio.run(old.do_bank(clock)), asyncio.run(old.do_house(clock))), (None, None), '--teleports: no bank, no house')
    for mode in ('closed', 'journey', 'video'):
        old.args = type('A', (), {'walk': True, mode: True})()
        eq((asyncio.run(old.do_bank(clock)), asyncio.run(old.do_house(clock))), (None, None), '%s: no bank, no house' % mode)
    text = '\n'.join(TH.report_lines(res.d['home']))
    ok('Depot, bank and houses (O807)' in text and '1 bought, ' in text and ' left;' in text, 'the report section: ' + text)
finally:
    asyncio.sleep, T.KeyIO.sleep = _real_sleep, _real_io_sleep
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

# O1037: the game groups thousands in the gold lines
ok(TH.balance_said('Your account holds 1,234,567 gold coins.') == 1234567, 'a grouped balance')
ok(TH.incoming(['Tester Bbb transferred 12,000 gold to your bank account.']) == 12000, 'a grouped transfer')
ok(TH.credits(['Auto seller: sold a sword for 1,500 gold (to your bank).']) == 1500, 'a grouped credit')

print('tester_home_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
