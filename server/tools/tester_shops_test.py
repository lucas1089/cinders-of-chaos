#!/usr/bin/env python3
"""Tests of tester_shops.py (O814: the tester bots use the NPC shops and the exchange NPCs) and its wiring in testers.py on fake bots.
Run: python3 -I server/tools/tester_shops_test.py"""
import asyncio
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_shops as SH  # noqa: E402

CHECKS, FAILS = [0], []


def ok(cond, label):
    CHECKS[0] += 1
    if not cond:
        FAILS.append(label)


def eq(a, b, label):
    ok(a == b, '%s (%r != %r)' % (label, a, b))


HUNTER = {'main': 'hunter', 'mix': {'hunter': 1.0, 'trader': 0.0, 'explorer': 0.0, 'social': 0.0}}
TRADER = {'main': 'trader', 'mix': {'hunter': 0.0, 'trader': 1.0, 'explorer': 0.0, 'social': 0.0}}

# ---------------------------------------------------------------- what the NPCs trade
XML = '''<?xml version="1.0"?>
<npc name="Test Seller" script="x.lua">
  <parameters>
    <parameter key="shop_buyable" value="health potion,7618,45;rope,2120,50;bad,x,1" />
    <parameter key="shop_sellable" value="empty potion flask,7636,5" />
    <parameter key="message_greet" value="Hello, |PLAYERNAME|." />
  </parameters>
</npc>'''
row = SH.parse_npc_xml(XML)
eq(row['name'], 'Test Seller', 'the NPC name')
eq(row['buy'], {'health potion': (7618, 45), 'rope': (2120, 50)}, 'the buy list, a broken row skipped')
eq(row['sell'], {'empty potion flask': (7636, 5)}, 'the sell list')
eq(row['msgs'], {'greet': 'Hello, |PLAYERNAME|.'}, 'the messages')
eq(SH.parse_npc_xml('<x/>'), None, 'not an NPC file')

cat = SH.read_catalog(None)
for n in (SH.LOOT_BUYER, SH.APOTHECARY, SH.CONQUEST, SH.GAMBLER, SH.BROKER):
    ok(n in cat, 'the repository NPC files hold ' + n)
eq(SH.server_id(cat, 'health potion'), 7618, "Veyra's list names the health potion's server id")
ok(SH.sells_item(cat[SH.APOTHECARY], 'Rope') and not SH.sells_item(cat[SH.LOOT_BUYER], 'rope'), 'who sells a rope')
SH.learn_window(cat, 'Window Npc', [{'id': 266, 'name': 'Health Potion', 'buy': 44, 'sell': 0}])
ok(SH.sells_item(cat['Window Npc'], 'health potion'), 'a window a bot read joins the catalog')
del cat['Window Npc']

POS = {SH.APOTHECARY: {'x': 32372, 'y': 32245, 'z': 7}, SH.LOOT_BUYER: {'x': 32365, 'y': 32240, 'z': 7},
       'Far Seller': {'x': 33000, 'y': 33000, 'z': 7}}
eq(SH.nearest(['Far Seller', SH.APOTHECARY, 'Unknown'], POS, (32369, 32241, 7)), [SH.APOTHECARY, 'Far Seller', 'Unknown'], 'nearest first')
eq(SH.reach_findings(POS), [], 'the hub shops stand by the temple')
far = SH.reach_findings({SH.GAMBLER: {'x': 32369, 'y': 32400, 'z': 7}, SH.CONQUEST: {'x': 32370, 'y': 32241, 'z': 6}})
eq([k for k, _ in far], [SH.F_REACH, SH.F_REACH], 'a hub shop far away or on another floor: out of reach')

# ---------------------------------------------------------------- the wants and the needs
eq(SH.potion_mark(HUNTER), 90, 'a hunter keeps 90 potions')
eq(SH.potion_mark(TRADER), 20, 'a trader keeps 20')
w = SH.wants({'potions': {'health': 30, 'mana': 95}, 'tools': {2120: 1, 2554: 0}, 'level': 60, 'gaps': ['Boots'], 'bag': 0.7, 'sells': 3}, HUNTER)
eq([x[0] for x in w], ['potion', 'sell', 'tool', 'piece'], 'potions first, then the sale, a tool, a piece')
eq(w[0][1:3], ('health potion', 30), 'up to POTION_BUY')
eq(w[2][1], 'shovel', 'the missing tool')
eq(SH.wants({'potions': {'health': 30, 'mana': 30}}, TRADER), [], 'a trader with 30 potions wants none')
eq(SH.wants({'level': 30, 'gaps': ['Boots']}, HUNTER), [], 'no Gambler piece under level 40')
eq(SH.wants({'bag': 0.9, 'sells': 0}, HUNTER), [], 'a full bag with nothing the Loot Buyer buys: no sale')

n = SH.needs({'wants': w, 'level': 10}, HUNTER)
ok(n['shops'][0] >= 70 and 'potions' in n['shops'][1], 'low potions press a hunter: %r' % (n,))
ok('exchange' not in n, 'no exchange under the lowest exchange level')
ok(SH.needs({'wants': [('sell', None, 0, 'x')]}, TRADER)['shops'][0] > SH.needs({'wants': [('sell', None, 0, 'x')]}, HUNTER)['shops'][0],
   'a trader sells more readily')
eq(SH.needs({'busy': True, 'wants': w}, HUNTER), {}, 'a bot a check holds: no need')
eq(SH.needs({'free': False, 'wants': w}, HUNTER), {}, 'not free: no need')
eq(SH.needs({'wants': w, 'since_shops': 30}, HUNTER).get('shops'), None, 'right after a visit: no shop need, urgent or not')
ok(SH.needs({'wants': [], 'since_shops': 100}, TRADER).get('shops') is None, 'nothing wanted, a visit lately: no look')
ex = SH.needs({'level': 120, 'exchange_due': '300 Conquest Tokens buy X', 'exchange_min': 50}, TRADER)['exchange']
ok(ex[0] >= 44 and 'Conquest' in ex[1], 'an exchange due weighs: %r' % (ex,))
ok(SH.needs({'level': 120, 'exchange_min': 50, 'since_exchange': 30}, TRADER).get('exchange') is None, 'the exchange gap')

rng = random.Random(1)
npc, served = SH.pick_npc(w, cat, POS, (32369, 32241, 7), rng)
eq(npc, SH.APOTHECARY, 'potions: the Apothecary')
ok(all(x[0] in ('potion', 'tool') for x in served) and any(x[0] == 'tool' for x in served), 'the shovel bought on the same visit')
eq(SH.pick_npc([('sell', None, 0, 'x')], cat, POS, None, rng)[0], SH.LOOT_BUYER, 'a sale: the Loot Buyer')
eq(SH.pick_npc([('piece', 'Boots', 1, 'x')], cat, POS, None, rng)[0], SH.GAMBLER, 'a basic piece: the Gambler')
ok(SH.pick_npc([], cat, POS, None, random.Random(3))[0] in (SH.LOOT_BUYER, SH.APOTHECARY), 'a look: a hub shop')
ok(all(SH.pick_npc([('potion', 'health potion', 5, 'x')], cat, {}, None, random.Random(s))[0] != SH.MERCHANT for s in range(5)),
   'never the Wandering Merchant when nobody saw where he stands')

# ---------------------------------------------------------------- the gold
eq(SH.reserve(100), 3000, 'the reserve grows with the level')
eq(SH.reserve(100000), SH.RESERVE_MAX, 'capped')
eq(SH.budget(2000, 100, HUNTER), 0, 'under the reserve: nothing to spend')
eq(SH.budget(13000, 100, HUNTER), 6000, 'a hunter spends 60 % of what is above the reserve')
WIN = [{'id': 266, 'sub': 0, 'name': 'health potion', 'buy': 45, 'sell': 0},
       {'id': 268, 'sub': 0, 'name': 'mana potion', 'buy': 50, 'sell': 0},
       {'id': 3003, 'sub': 0, 'name': 'rope', 'buy': 50, 'sell': 8},
       {'id': 9, 'sub': 0, 'name': 'odd thing', 'buy': 0, 'sell': 0, 'unset': True}]
plan = SH.buy_plan(WIN, [('potion', 'health potion', 60, 'a'), ('potion', 'mana potion', 60, 'b'), ('tool', 'rope', 1, 'c')], 13000, 100, HUNTER)
eq([(r['name'], k) for r, k, _ in plan], [('health potion', 60), ('mana potion', 60), ('rope', 1)], 'the whole list inside 6000 gold')
plan = SH.buy_plan(WIN, [('potion', 'health potion', 60, 'a'), ('potion', 'mana potion', 60, 'b')], 3000 + 1000, 100, HUNTER)
eq([(r['name'], k) for r, k, _ in plan], [('health potion', 13)], 'a small budget: as many as it pays, the reserve kept')
eq(SH.buy_plan(WIN, [('potion', 'odd thing', 5, 'x')], 99999, 1, HUNTER), [], 'never an unset price')

REPORT = {'rows': [{'id': 5001, 'cid': 3003, 'n': 2, 'k': 'sell'}, {'id': 7618, 'cid': 266, 'n': 40, 'k': 'supply'},
                   {'id': 29851, 'cid': 9001, 'n': 1, 'k': 'sell'}, {'id': 5000, 'cid': 9002, 'n': 1, 'k': 'locked'}]}
SELLW = WIN + [{'id': 9001, 'sub': 0, 'name': 'orb', 'buy': 0, 'sell': 900}, {'id': 9002, 'sub': 0, 'name': 'relic', 'buy': 0, 'sell': 99}]
sp = SH.sell_plan(SELLW, REPORT, {29851}, TRADER, random.Random(1))
eq([(r['name'], k, n, sid) for r, k, n, sid in sp], [('rope', 1, 2, 5001)], 'only loot rows; never a supply, a locked item or a protected orb')
ok(len(SH.sell_plan(SELLW, REPORT, set(), HUNTER, random.Random(5))) <= 2, 'a hunter sells a share')

# ---------------------------------------------------------------- the verdicts
row = {'name': 'health potion', 'buy': 45}
eq(SH.buy_verdict('V', row, 10, 1000, 550, 0, 10, ['Bought 10x health potion for 450 gold.']), ('bought', []), 'a clean buy')
k, f = SH.buy_verdict('V', row, 10, 1000, 500, 0, 10, ['Bought 10x health potion for 500 gold.'])
eq([x[0] for x in f], [SH.F_PRICE], 'charged more than shown')
k, f = SH.buy_verdict('V', row, 10, 1000, 550, 0, 10, ['Bought 10x health potion for 400 gold.'])
eq([x[0] for x in f], [SH.F_PRICE], 'the line names another sum than was taken')
eq(SH.buy_verdict('V', row, 10, 1000, 550, 4, 4, [])[1][0][0], SH.F_NO_ITEM, 'gold taken, no item')
eq(SH.buy_verdict('V', row, 10, 1000, 1000, 0, 10, [])[1][0][0], SH.F_FREE, 'an item, no gold')
eq(SH.buy_verdict('V', row, 10, 10, 10, 0, 0, ['You do not have enough money.']), ('refused', []), 'no money: a refusal a player meets')
eq(SH.buy_verdict('V', row, 10, 9999, 9999, 0, 0, ['Hm.'])[1][0][0], SH.F_REFUSED, 'listed and refused with the gold there')

plan = [({'name': 'rope', 'sell': 8}, 1, 2, 5001)]
eq(SH.sell_verdict('Shop', plan, 100, 116, {5001: 2}, {5001: 0}, ['Sold 2x rope for 16 gold.'])[:2], (1, 16), 'a clean sale')
eq([x[0] for x in SH.sell_verdict('Shop', plan, 100, 110, {5001: 2}, {5001: 0}, ['Sold 2x rope for 10 gold.'])[2]], [SH.F_SOLD_PRICE],
   'another price than shown')
eq(SH.sell_verdict(SH.LOOT_BUYER, plan, 100, 140, {5001: 2}, {5001: 0}, ['Sold 2x rope for 40 gold.'])[2], [],
   'the Loot Buyer pays a rare copy more than the list: no finding')
eq([x[0] for x in SH.sell_verdict('Shop', plan, 100, 100, {5001: 2}, {5001: 0}, [])[2]], [SH.F_SOLD_NOGOLD], 'taken and nothing paid')
eq([x[0] for x in SH.sell_verdict('Shop', plan, 100, 130, {5001: 2}, {5001: 0}, ['Sold 2x rope for 16 gold.'])[2]], [SH.F_SOLD_PRICE],
   'the gold moved by another sum than the lines')

loop = SH.loop_findings('A', [{'name': 'rope', 'buy': 5, 'sell': 9}, {'name': 'x', 'buy': 0, 'sell': 0, 'unset': True}], {})
eq([k for k, _ in loop], [SH.F_LOOP, SH.F_UNSET], 'a sell price above the buy price, the unset price')
cross = SH.loop_findings('A', [{'name': 'health potion', 'buy': 0, 'sell': 60}], cat)
ok(cross and cross[0][0] == SH.F_LOOP and SH.APOTHECARY in cross[0][1], 'a buyer that pays more than another NPC asks: %r' % cross)
# O821: the report of 30 Nov ("Cuthwin buys bow for 75, Hedtor sells it for 4"): Hedtor's list names item 2684 (a carrot)
# "bow"; with the installed items.xml the entries are keyed by the item's own name, so no false loop
import shutil  # noqa: E402
import tempfile  # noqa: E402
_srv = tempfile.mkdtemp(prefix='chaos_shops_')
try:
    os.makedirs(os.path.join(_srv, 'data', 'npc'))
    os.makedirs(os.path.join(_srv, 'data', 'items'))
    with open(os.path.join(_srv, 'data', 'items', 'items.xml'), 'w') as f:
        f.write('<items>\n<item id="2455" article="a" name="crossbow">\n</item>\n<item id="2456" article="a" name="bow" />\n'
                '<item fromid="2683" toid="2684" article="a" name="carrot" />\n<item id="2696" name="cheese" />\n</items>\n')
    with open(os.path.join(_srv, 'data', 'npc', 'Hedtor.xml'), 'w') as f:
        f.write('<npc name="Hedtor"><parameters><parameter key="shop_buyable" value="\n\t\t\tbow,2684,4;\n\t\t\tcrossbow,2696,5;'
                '\n\t\t\tDagger,2455,20" /></parameters></npc>\n')
    with open(os.path.join(_srv, 'data', 'npc', 'Cuthwin.xml'), 'w') as f:
        f.write('<npc name="Cuthwin"><parameters><parameter key="shop_sellable" value="bow,2456,75;crossbow,2455,90" /></parameters></npc>\n')
    eq(SH.item_names(_srv).get(2684), 'carrot', 'items.xml names, a fromid / toid range')
    cat2 = SH.read_catalog(_srv)
    eq(cat2['Hedtor']['buy'].get('carrot'), (2684, 4), "Hedtor's list keyed by the item's own name")
    win = [{'name': 'bow', 'buy': 0, 'sell': 75}, {'name': 'crossbow', 'buy': 0, 'sell': 90}]
    got = SH.loop_findings('Cuthwin', win, {'Hedtor': cat2['Hedtor']})
    ok(any('crossbow' in d and 'Hedtor sells it for 20' in d for _, d in got) and not any(' bow ' in d for _, d in got),
       'by the item names: no bow loop, the real crossbow entry (2455 at 20) is one: %r' % got)
    plain = {'Hedtor': SH.parse_npc_xml(open(os.path.join(_srv, 'data', 'npc', 'Hedtor.xml')).read())}
    ok(any(' bow ' in d for _, d in SH.loop_findings('Cuthwin', win, plain)), 'by the list names alone the bow looks like a loop (the old false finding)')
finally:
    shutil.rmtree(_srv, ignore_errors=True)
eq(SH.floor_rule(os.path.join(HERE, '..', SH.MARKET_FILE)), None, 'market_config.lua has no NPC price floor today')
eq(SH.floor_findings('A', WIN, None), [], 'no rule: the check is off')
eq([k for k, _ in SH.floor_findings('A', WIN, 48)], [SH.F_FLOOR], 'under a floor: a finding')

# ---------------------------------------------------------------- text
eq([k for k, _ in SH.text_findings('V', ['You owe nil gold.', 'Hello %s.', 'Fine, {name}.', 'Fine.', '[tester-x] nil'], False, None)],
   [SH.F_TEXT] * 3, 'Lua values and placeholders')
TABLE = ({'Drink before the dark does, friend.'}, [('I can turn your flask', __import__('re').compile(r'^I can turn your flask into an .+$'))])
eq([k for k, _ in SH.text_findings('V', ['Drink before the dark does, friend.', 'I can turn your flask into an Everfull Draught.',
                                         'Pronto, amigo, aqui está.'], True, TABLE)], [SH.F_PT, SH.F_PT], 'English to a pt-BR bot')
eq(SH.text_findings('V', ['Drink before the dark does, friend.'], False, TABLE), [], 'English to an English bot: fine')
real_pt = SH.pt_table(os.path.join(HERE, '..', SH.PT_FILE))
ok(isinstance(real_pt[0], set), 'the pt-BR table reads')

# ---------------------------------------------------------------- the exchange: Iselde Varrow
STATE = {'bal': 500, 'offers': [{'k': 'u:1', 'id': 100, 'n': 'Ash Helm', 'p': 300, 'l': 100, 's': 'helmet', 'ok': True},
                                {'k': 'u:2', 'id': 101, 'n': 'Ash Boots', 'p': 400, 'l': 100, 's': 'boots', 'ok': True},
                                {'k': 'u:3', 'id': 102, 'n': 'Big Thing', 'p': 900, 'l': 100, 's': 'armor', 'ok': True},
                                {'k': 'omen:x', 'p': 10, 'ok': True}, {'k': 'u:4', 'p': 10, 'l': 900, 'ok': True}, {'k': 'u:5', 'p': 10, 'ok': False}],
         'cinder': {'convert': {'shards': 2, 'fee': 0}, 'shards': {'ember': 5, 'frost': 0, 'void': 1}}}
p = SH.conquest_pick(STATE, 200, ['Boots'])
eq((p['k'], p['gap']), ('u:2', True), 'the piece that fills an empty slot first')
eq(SH.conquest_pick(STATE, 200)['k'], 'u:1', 'else the cheapest it may wear')
eq(SH.conquest_pick(STATE, 200, fits=lambda i: i == 101)['k'], 'u:2', 'its class rule')
conv = SH.conquest_pick(dict(STATE, bal=0), 200)
eq((conv['k'], conv['need']), ('conv:shards:ember:frost', 2), 'no tokens: shards of the richest kind into the scarcest')
eq(SH.conquest_pick(dict(STATE, bal=0, cinder={'convert': {'shards': 2}, 'shards': {'ember': 2, 'frost': 0}}), 200), None,
   'a shard pile it would empty: none')
ok('Conquest Tokens' in SH.conquest_due(STATE, 200), 'the why of the exchange')

B = dict(STATE, bal=200)
eq(SH.conquest_verdict(p, STATE, dict(STATE, bal=100), {'ok': True, 'text': 'x'}, 0, 1), ('traded', []), 'a clean purchase')
eq([k for k, _ in SH.conquest_verdict(p, STATE, B, {'ok': True}, 0, 1)[1]], [SH.F_EX_PRICE], 'another token price than shown')
eq([k for k, _ in SH.conquest_verdict(p, STATE, dict(STATE, bal=100), {'ok': True, 'text': 'x'}, 0, 0)[1]], [SH.F_EX_NOTHING], 'tokens, no piece')
eq(SH.conquest_verdict(p, STATE, dict(STATE, bal=100), {'ok': True, 'text': 'It went to your inbox.'}, 0, 0)[1], [], 'a piece to the inbox')
eq([k for k, _ in SH.conquest_verdict(p, STATE, dict(STATE, bal=100), {'ok': True}, 0, 2)[1]], [SH.F_EX_COUNT], 'two for one')
eq(SH.conquest_verdict(p, STATE, STATE, {'ok': False, 'text': 'Visit the Conquest vendor from a protection zone.'}, 0, 0), ('refused', []),
   'a refusal a player meets')
eq([k for k, _ in SH.conquest_verdict(p, STATE, STATE, {'ok': False, 'text': 'No.'}, 0, 0)[1]], [SH.F_EX_REFUSED], 'refused with all held')
after = dict(STATE, cinder={'shards': {'ember': 3, 'frost': 1, 'void': 1}})
eq(SH.conquest_verdict(conv, STATE, after, {'ok': True}, None, None), ('traded', []), 'two shards for one')
bad = dict(STATE, cinder={'shards': {'ember': 3, 'frost': 0, 'void': 1}})
eq([k for k, _ in SH.conquest_verdict(conv, STATE, bad, {'ok': True}, None, None)[1]], [SH.F_EX_NOTHING], 'shards taken, none given')
bad = dict(STATE, cinder={'shards': {'ember': 2, 'frost': 1, 'void': 1}})
eq([k for k, _ in SH.conquest_verdict(conv, STATE, bad, {'ok': True}, None, None)[1]], [SH.F_EX_COUNT], 'three taken for one')

# ---------------------------------------------------------------- the exchange: the Everfull flask
eq(SH.flask_answer(['I have no upgrade for your flask now. Come back later.']), ('none', None), 'nothing due')
eq(SH.flask_answer(['I can turn your flask into an Everfull Draught. Bring me 40 great health potions and keep your flask on you. Say {yes}.']),
   ('offer', (40, 'great health potion')), 'one line: the count and the potion')
eq(SH.flask_answer(['Posso transformar seu frasco em uma X. Traga-me 40 great health potions e deixe o frasco comigo.']),
   ('offer', (40, 'great health potion')), 'in pt-BR')
eq(SH.flask_answer(['Your flask can go 2 ways: {health} (level 80, 40 great health potions) / {mana} (level 80, 40 great mana potions). Which one?']),
   ('choose', [('health', 40, 'great health potion'), ('mana', 40, 'great mana potion')]), 'several lines')
eq(SH.flask_answer(['Hm.']), (None, None), 'no answer of hers')
eq(SH.flask_verdict(40, 50, 10, ['Done. Your flask is now an Everfull Draught.']), ('upgraded', []), 'a clean upgrade')
eq([k for k, _ in SH.flask_verdict(40, 50, 0, ['Done. Your flask is now an Everfull Draught.'])[1]], [SH.F_EX_COUNT], 'took 50 for 40')
eq([k for k, _ in SH.flask_verdict(40, 50, 10, ['Hm.'])[1]], [SH.F_EX_NOTHING], 'potions taken, no flask')
eq([k for k, _ in SH.flask_verdict(40, 50, 50, ['Hm.'])[1]], [SH.F_EX_REFUSED], 'nothing done with all held')
eq(SH.exchange_pick(60, 50, TRADER, random.Random(1)), SH.CONQUEST, 'level 60: only the Conquest vendor')
eq(SH.exchange_pick(10, 50, TRADER, random.Random(1)), None, 'level 10: none')
eq(SH.exchange_pick(10, 50, TRADER, random.Random(1), SH.CONQUEST), SH.CONQUEST, 'the due one')

# ---------------------------------------------------------------- the report
st = SH.new_stats()
SH.npc_row(st, SH.APOTHECARY).update(visits=2, windows=2, bought=61, gold_out=2750)
SH.add_finding(st, SH.F_PRICE, 'Tester Aaa', 'detail 1')
SH.add_finding(st, SH.F_PRICE, 'Tester Bbb', 'detail 2')
lines = SH.report_lines(st)
eq(lines[0], '== Shops and exchange (O814)', 'the section title')
ok(any('Veyra the Apothecary: 2 visits, 2 windows read; bought 61 items for 2750 gold' in x for x in lines), 'visits per NPC')
ok(any(x.startswith('exchange: Iselde Varrow') for x in lines), 'the exchange line names the exchange NPCs')
ok(any('none in market_config.lua' in x for x in lines), 'the market floor rule said')
ok(any(SH.F_PRICE + ': 2 (first Tester Aaa' in x for x in lines) and any('also Tester Bbb' in x for x in lines), 'the findings')
eq(SH.report_lines(SH.new_stats())[-1], 'findings: none', 'no findings')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

ok('shops' not in T.TC.BEHAVIOURS and 'exchange' not in T.TC.BEHAVIOURS, 'shops and exchange only by need: the --teleports scheduler never picks them')
ok('shops' in T.BL.GOALS and 'exchange' in T.BL.GOALS, 'the staff map names the errands')
v = T.BL.decision_view('shops', 'potions under its mark', None, ['Walk to Veyra'], errand='potions at Veyra the Apothecary')
ok(v['goal'] == 'Shops' and v['why'].endswith('; potions at Veyra the Apothecary'), 'the staff map shows the errand: %r' % v)


class Args:
    host = '10.0.0.1'
    ops = {'conquest': 167, 'gamble': 199}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    orb_ids = {29851}
    server_dir = os.path.join(HERE, '..')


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
    res = T.Results(1)

    def mk(i, name, level):
        bot = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                          {'rotation': [], 'heal': None})
        bot.conn, bot.cid, bot.alive, bot.last_pos = Conn(bot), 0x10000000 + i, True, (32369, 32241, 7)
        bot.chan_open, bot.chan_asked, bot.chan_failed = set(), {}, set()
        T.ONLINE[bot.cid] = bot
        bot.answers, bot.cmds, bot.said = {}, [], []
        bot.persona = HUNTER

        async def says(command, kind, wait=4.0):
            bot.cmds.append(command)
            a = bot.answers.get(command)
            if isinstance(a, list):
                return a.pop(0) if len(a) > 1 else a[0]
            return a
        bot.helper_says = says

        async def reach_npc(clock, name, why):
            bot.cmds.append('walk npc ' + name)
            return True
        bot.reach_npc = reach_npc
        bot.npc = {}

        def say(text, kind=1):
            bot.said.append((kind, text))
            for t in bot.npc.get(text, []):
                bot.on_text(t)
        bot.say = say
        return bot

    clock = {'until': time.monotonic() + 3600, 'stop': False}
    A = mk(1, 'Tester Aaa', 60)
    NPCS = {'npcs': [{'n': SH.APOTHECARY, 'x': 32372, 'y': 32245, 'z': 7}, {'n': SH.LOOT_BUYER, 'x': 32365, 'y': 32240, 'z': 7},
                     {'n': SH.CONQUEST, 'x': 32375, 'y': 32238, 'z': 7}, {'n': SH.GAMBLER, 'x': 32363, 'y': 32246, 'z': 7}], 'pages': 1}
    A.answers['npcs list 1'] = NPCS
    A.answers['found'] = {'worn': [{'s': 1}, {'s': 4}, {'s': 7}, {'s': 8}]}
    A.answers['count 7618 7620 2120 2554'] = {'money': 20000, 'bank': 0, 'n': [{'id': 7618, 'n': 5}, {'id': 7620, 'n': 95},
                                                                                {'id': 2120, 'n': 1}, {'id': 2554, 'n': 1}]}
    A.answers['count'] = {'money': 20000, 'bank': 0, 'n': []}
    A.answers['count 7618'] = [{'money': 20000, 'bank': 0, 'n': [{'id': 7618, 'n': 5}]}, {'money': 17525, 'bank': 0, 'n': [{'id': 7618, 'n': 60}]}]
    BAG = {'gold': 20000, 'used': 3, 'size': 20, 'sell': 0, 'rows': [{'id': 7618, 'cid': 266, 'n': 5, 'k': 'supply'}]}
    A.answers['bag'] = BAG
    A.bag_report = BAG
    WINDOW = [{'id': 266, 'sub': 0, 'name': 'health potion', 'buy': 45, 'sell': 0, 'unset': False},
              {'id': 268, 'sub': 0, 'name': 'mana potion', 'buy': 50, 'sell': 0, 'unset': False},
              {'id': 7636, 'sub': 0, 'name': 'empty potion flask', 'buy': 0, 'sell': 5, 'unset': False}]

    async def open_trade():
        A.say('hi')
        A.say('trade', 12)
        A.shop = [dict(x) for x in WINDOW]
        return True
    A.open_trade = open_trade

    def shop_server(pkt):
        if pkt[:1] == b'\x7a':   # a buy: 55 health potions for 45 each
            A.on_text('Bought 55x health potion for 2475 gold.')
    A.conn.server = shop_server

    # --- the facts: potions counted, the slots looked at, then the need
    sc = asyncio.run(A.shops_look(time.monotonic()))
    eq(sorted(sc), sorted(n['n'] for n in NPCS['npcs']), 'the map NPCs known')
    eq(A.shops_of()['potions'], {'health': 5, 'mana': 95}, 'the potions counted (not the bag report, which tops them up)')
    eq(A.shops_of()['gaps'], [], 'every basic slot worn')
    need = A.shops_needs(time.monotonic())
    ok(need.get('shops') and need['shops'][0] >= 70, 'a hunter with 5 health potions: the shop presses: %r' % need)

    # --- the visit: on foot to Veyra, hi, trade, 55 potions bought, bye, the gold proved
    okv = asyncio.run(A.do_shops(clock))
    S = res.d['shops']
    ok(okv, 'the visit went')
    ok('walk npc ' + SH.APOTHECARY in A.cmds, 'on foot to the Apothecary: %r' % A.cmds)
    ok((1, 'hi') in A.said and (12, 'trade') in A.said and (12, 'bye') in A.said, 'hi, trade, bye: %r' % A.said)
    buys = [b for b in A.conn.out if b[:1] == b'\x7a']
    eq(len(buys), 1, 'one buy packet')
    ok(b'\x7c' in A.conn.out, 'the window closed')
    r = S['npcs'][SH.APOTHECARY]
    eq((r['visits'], r['windows'], r['bought'], r['gold_out']), (1, 1, 55, 2475), 'the visit row')
    eq(S['findings'], {}, 'no finding on a clean buy')
    ok(S['wants'].get('potion'), 'the want that sent it')
    ok(not [c for c in A.cmds if c.startswith('give') or c.startswith('gold ')], 'no gold or item grant asked')

    # --- a buy charged more than the window shows
    A.answers['count 7618'] = [{'money': 20000, 'bank': 0, 'n': [{'id': 7618, 'n': 5}]}, {'money': 17000, 'bank': 0, 'n': [{'id': 7618, 'n': 60}]}]
    A.shops_of()['shops_at'] = None
    asyncio.run(A.do_shops(clock))
    ok(SH.F_PRICE in S['findings'] and '2475' in S['findings'][SH.F_PRICE]['first']['detail'], 'the price finding: %r' % S['findings'])

    # --- the sale at the Loot Buyer when the bag is heavy, never the protected orb
    A.persona = TRADER
    A.answers['count 7618 7620 2120 2554'] = {'money': 20000, 'bank': 0, 'n': [{'id': 7618, 'n': 50}, {'id': 7620, 'n': 50},
                                                                                {'id': 2120, 'n': 1}, {'id': 2554, 'n': 1}]}
    A.shops_of()['potions'] = {'health': 50, 'mana': 50}
    HEAVY = {'gold': 20000, 'used': 18, 'size': 20, 'sell': 2, 'rows': [{'id': 5001, 'cid': 3100, 'n': 3, 'k': 'sell'},
                                                                         {'id': 29851, 'cid': 3101, 'n': 1, 'k': 'sell'}]}
    A.answers['bag'] = HEAVY
    A.bag_report = HEAVY
    A.answers['count 5001'] = [{'money': 20000, 'bank': 0, 'n': [{'id': 5001, 'n': 3}]}, {'money': 20090, 'bank': 0, 'n': [{'id': 5001, 'n': 0}]}]

    async def open_buyer():
        A.say('hi')
        A.say('trade', 12)
        A.shop = [{'id': 3100, 'sub': 0, 'name': 'ash fang', 'buy': 0, 'sell': 30, 'unset': False},
                  {'id': 3101, 'sub': 0, 'name': 'orb', 'buy': 0, 'sell': 999, 'unset': False}]
        return True
    A.open_trade = open_buyer
    sales = []

    def buyer_server(pkt):
        if pkt[:1] == b'\x7b':
            sales.append(pkt)
            A.on_text('Sold 3x ash fang for 90 gold.')
    A.conn.server = buyer_server
    A.shops_of()['shops_at'] = None
    need = A.shops_needs(time.monotonic())
    ok('backpack' in need['shops'][1], 'a heavy bag sends a trader to sell: %r' % need)
    A._rng = random.Random(1)
    asyncio.run(A.do_shops(clock))
    r = S['npcs'][SH.LOOT_BUYER]
    eq((r['visits'], r['sold'], r['kinds_sold'], r['gold_in']), (1, 3, 1, 90), 'three sold for 90 gold, proved')
    eq(len(sales), 1, 'one sale packet: the orb kept')
    eq(sales[0][1:3], (3100).to_bytes(2, 'little'), 'the loot sold, not the orb')

    # --- the exchange: Iselde Varrow's window, a piece for tokens
    A.level = 120
    st_a = {'bal': 500, 'offers': [{'k': 'u:9', 'id': 4242, 'n': 'Ash Helm', 'p': 300, 'l': 100, 's': 'helmet', 'ok': True}],
            'cinder': {'convert': {'shards': 2, 'fee': 0}, 'shards': {}}}
    st_b = dict(st_a, bal=200)
    states = [st_a, st_b]
    A.npc = {'wares': ['Here is what I trade for Conquest Tokens.']}
    A.answers['count 4242'] = [{'money': 0, 'bank': 0, 'n': [{'id': 4242, 'n': 0}]}, {'money': 0, 'bank': 0, 'n': [{'id': 4242, 'n': 1}]}]

    def conquest_server(pkt):
        if pkt[:2] == b'\x32' + bytes([167]):
            req = json.loads(pkt[4:].decode())
            if req['action'] == 'open':
                A.on_extended(167, json.dumps({'action': 'state', 'data': states.pop(0) if len(states) > 1 else states[0]}))
            elif req['action'] == 'buy':
                A.on_extended(167, json.dumps({'action': 'result', 'data': {'ok': True, 'text': 'The Ash Helm is yours.'}}))
    A.conn.server = conquest_server
    A.shops_of()['exchange_at'] = None
    A.shops_of()['conquest'] = st_a
    need = A.shops_needs(time.monotonic())
    ok(need.get('exchange') and 'Conquest Tokens' in need['exchange'][1], 'tokens for a piece: the exchange is due: %r' % need)
    oke = asyncio.run(A.do_exchange(clock))
    E = S['exchange']
    ok(oke and 'walk npc ' + SH.CONQUEST in A.cmds, 'on foot to Iselde Varrow')
    ok((12, 'wares') in A.said and (12, 'bye') in A.said, 'her keyword, bye')
    eq((E['conquest_looks'], E['conquest_trades'], E['tokens']), (1, 1, 300), 'one piece for 300 tokens, proved')
    eq([k for k in S['findings'] if k.startswith('an exchange')], [], 'no exchange finding')

    # --- the exchange: Veyra's flask, she names 40 potions, the bot holds 50, yes, done
    A.level = 90
    A._rng = random.Random(0)
    A.npc = {'upgrade': ['I can turn your flask into an Everfull Draught. Bring me 40 great health potions and keep your flask on you. Say {yes}.'],
             'yes': ['Done. Your flask is now an Everfull Draught.']}
    A.answers['count 7591'] = [{'money': 0, 'bank': 0, 'n': [{'id': 7591, 'n': 50}]}, {'money': 0, 'bank': 0, 'n': [{'id': 7591, 'n': 50}]},
                               {'money': 0, 'bank': 0, 'n': [{'id': 7591, 'n': 10}]}]
    A.cmds.clear()
    m = A.shops_of()
    m['exchange_at'], m['conquest'] = None, None
    for seed in range(40):
        if SH.exchange_pick(90, 50, A.persona, random.Random(seed)) == SH.APOTHECARY:
            break
    A._rng = random.Random(seed)
    asyncio.run(A.do_exchange(clock))
    eq((E['flask_looks'], E['flask_upgrades']), (1, 1), 'the flask upgraded for 40 potions')
    ok((12, 'upgrade') in A.said and (12, 'yes') in A.said, 'upgrade, yes')

    # --- the exchange keyword with no answer
    A.npc = {}
    m['exchange_at'] = None
    A._rng = random.Random(seed)
    asyncio.run(A.do_exchange(clock))
    ok(SH.F_EX_SILENT in S['findings'], 'a keyword with no answer: a finding')

    # --- who runs no errand
    T.PARTY_BUSY.update(['Tester Aaa'])
    eq((asyncio.run(A.do_shops(clock)), asyncio.run(A.do_exchange(clock))), (None, None), 'a bot a check holds runs no errand')
    eq(A.shops_needs(time.monotonic()), {}, 'and has no need')
    T.PARTY_BUSY.clear()
    pick = A.decide(time.monotonic())
    ok(pick[0] is not None, 'decide picks with the O814 needs merged: %r' % (pick,))
    old = T.TesterBot.__new__(T.TesterBot)
    old.args = type('A', (), {'walk': False})()
    old.name = 'Tester Old'
    eq((asyncio.run(old.do_shops(clock)), asyncio.run(old.do_exchange(clock))), (None, None), '--teleports: no errand')
    for mode in ('closed', 'journey', 'video'):
        old.args = type('A', (), {'walk': True, mode: True})()
        eq((asyncio.run(old.do_shops(clock)), asyncio.run(old.do_exchange(clock))), (None, None), '%s: no errand' % mode)
    text = '\n'.join(SH.report_lines(res.d['shops']))
    ok('Shops and exchange (O814)' in text and 'Loot Buyer: 1 visits' in text and '1 trades for 300 tokens' in text, 'the report section: ' + text)
    ok('SH.report_lines(res[\'shops\'])' in open(T.__file__, encoding='utf-8').read(), 'report_text prints the section')
finally:
    asyncio.sleep, T.KeyIO.sleep = _real_sleep, _real_io_sleep
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_shops_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
