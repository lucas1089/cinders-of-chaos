#!/usr/bin/env python3
"""Tests of tester_craft.py (O810, server/README.md "Bots craft and use professions (O810)"): the server's numbers read from its files, the
profession pick by personality, the gather spot pick, the need and the step of a visit, the gold budget, the base crafting tables (pages
joined from their pieces, the recipe pick by use and gold, the findings of a craft), the orb plan, the fusion's plain-copy rule, the Gambler,
the Orb Exchange, the gather and skill findings, the text rule, determinism and the report; then the wiring in testers.py on fake bots: the
need in the act loop's scores, no visit while a check or a party check holds the bot, a visit that spends an orb (read back on a fake bench),
an orb that does nothing found, the Orb Exchange in the testers' book, the staff map and the report section.

Run: python3 -I server/tools/tester_craft_test.py (standard library only; no server)."""
import asyncio
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_craft as CR  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the server's numbers
book = CR.read_professions()
eq(book['source'], 'professions_config.lua', 'read from the server file')
eq(book['min_level'], 20, 'professions open at level 20')
ok(len(book['materials']) >= 20 and len(book['areas']) >= 8 and len(book['refine']) >= 15, 'materials, gathering grounds and recipes read')
eq(book['tools'], {2553: 50, 2405: 20, 5908: 600, 2580: 150}, 'the broker\'s tools and prices')
eq({CR.TOOL_IDS[p] for p in CR.PROFESSIONS}, set(book['tools']), 'one broker tool per profession')
stock = CR.read_professions('/nonexistent/professions_config.lua')
ok(stock['source'].startswith('the stock numbers') and stock['tools'][2553] == 50, 'no file: the stock numbers, named as such')
allow = CR.read_fusion_allow()
ok(len(allow) >= 150 and all(isinstance(i, int) for i in allow), 'the fusion allowlist read')
eq(CR.read_fusion_allow('/nonexistent.lua'), set(), 'no file: nothing fuses')
eq((CR.char_tier(1, book), CR.char_tier(40, book), CR.char_tier(2000, book)), (1, 2, 5), 'the tier a character level gathers')
eq((CR.prof_tier(1, book), CR.prof_tier(60, book)), (1, 4), 'the tier a profession level opens')

# ---------------------------------------------------------------- the profession pick
import tester_explore as TE  # noqa: E402
twos = {'explorer': 0, 'trader': 0, 'hunter': 0, 'social': 0}
seen = {'explorer': 0, 'trader': 0, 'hunter': 0, 'social': 0}
for i in range(400):
    for main in seen:
        got = CR.pick_professions({'main': main}, i)
        ok(1 <= len(got) <= 2 and len(set(got)) == len(got) and set(got) <= set(CR.PROFESSIONS), 'one or two professions, no repeat')
        seen[main] += 1
        twos[main] += len(got) == 2
share = {k: twos[k] / float(seen[k]) for k in seen}
ok(share['trader'] > share['hunter'] + 0.3 and share['explorer'] > share['social'] + 0.25, 'traders and explorers take two more often: %r' % share)
eq(CR.pick_professions({'main': 'hunter'}, 7), CR.pick_professions({'main': 'hunter'}, 7), 'seeded by the bot\'s index')
firsts = {}
for i in range(300):
    p = CR.pick_professions({'main': 'hunter'}, i)[0]
    firsts[p] = firsts.get(p, 0) + 1
ok(max(firsts, key=firsts.get) == 'flaying', 'a hunter flays first most often')
persona = TE.personality(3)
ok(CR.pick_professions(persona, 3), 'a tester_explore personality is taken as it is')

# ---------------------------------------------------------------- the gather spot pick
mini = {'tiers': CR.STOCK['tiers'], 'areas': [
    {'key': 'near1', 'name': 'Near One', 'tier': 1, 'pos': (1010, 1000, 7), 'fishing': False, 'nodes': {'delving': 10}},
    {'key': 'near2', 'name': 'Near Two', 'tier': 2, 'pos': (1030, 1000, 7), 'fishing': True, 'nodes': {'wortcunning': 10}},
    {'key': 'far', 'name': 'Far', 'tier': 1, 'pos': (1200, 1000, 7), 'fishing': False, 'nodes': {'delving': 10}},
    {'key': 'below', 'name': 'Below', 'tier': 1, 'pos': (1000, 1000, 8), 'fishing': False, 'nodes': {'delving': 10}},
    {'key': 'high', 'name': 'High', 'tier': 5, 'pos': (1005, 1000, 7), 'fishing': False, 'nodes': {'delving': 10}}]}
here = (1000, 1000, 7)
eq(CR.spot_pick('flaying', 300, mini, here, random.Random(1))['kind'], 'hunt', 'flaying: the corpses of its own kills')
eq(CR.spot_pick('delving', 300, mini, None, random.Random(1))['kind'], 'hunt', 'no position: at its hunt')
keys = set()
for s in range(200):
    keys.add(CR.spot_pick('delving', 300, mini, here, random.Random(s), 1.0)['key'])
eq(keys, {'near1', 'hunt'}, 'delving: the near ground of its tier and floor, never one far, below or of a higher tier, else its hunt')
eq({CR.spot_pick('angling', 50, mini, here, random.Random(s), 1.0)['key'] for s in range(200)}, {'near2', 'hunt'},
   'angling: a ground with water')
ex = sum(CR.spot_pick('delving', 300, mini, here, random.Random(s), 1.0)['kind'] == 'area' for s in range(400))
hu = sum(CR.spot_pick('delving', 300, mini, here, random.Random(s), 0.0)['kind'] == 'area' for s in range(400))
ok(ex > hu + 100, 'an explorer walks to a ground more often (%d / %d)' % (ex, hu))
sp = CR.spot_pick('delving', 300, mini, here, random.Random(3), 1.0)
ok(sp['kind'] == 'hunt' or (sp['pos'] == [1010, 1000, 7] and 'tier 1' in sp['why']), 'a ground names its place and why')

# ---------------------------------------------------------------- the need and the step
base = {'level': 100, 'min_level': 20, 'busy': False, 'party': False, 'since': None, 'held': 0, 'orbs': 0, 'junk': 0, 'plain': False}
mix = {'main': 'trader', 'mix': {'trader': 0.6, 'explorer': 0.2, 'hunter': 0.1, 'social': 0.1}}
n = CR.needs(base, mix)
ok('craft' in n and n['craft'][0] > 20, 'a trader that never crafted wants to')
eq(CR.needs(dict(base, level=10), mix), {}, 'under the professions\' level: no need')
eq(CR.needs(dict(base, busy=True), mix), {}, 'a check or a party check holds the bot: no need')
eq(CR.needs(dict(base, resting=True), mix), {}, 'resting: no need')
eq(CR.needs(dict(base, since=60.0), mix), {}, 'inside the cooldown: no need')
ok(CR.needs(dict(base, held=30, orbs=3), mix)['craft'][0] > n['craft'][0] + 20, 'materials and orbs raise the need')
ok(CR.needs(dict(base, party=True), mix)['craft'][0] < n['craft'][0], 'in a party: later')
hun = CR.needs(base, {'main': 'hunter', 'mix': {'hunter': 0.7, 'trader': 0.1, 'explorer': 0.1, 'social': 0.1}})['craft'][0]
ok(hun < n['craft'][0], 'a hunter wants it less than a trader')
f0 = {'profs': ['delving'], 'held': 0, 'refine_ok': True, 'orbs': 0, 'gems': 0, 'runes': 0, 'junk': 0, 'plain': False, 'gold': 5000,
      'budget': 1000, 'gamble_left': 0, 'gamble_due': False, 'extra_orbs': 0, 'done': {}}
eq(CR.next_step(dict(f0, held=30), random.Random(1))[0], 'sell', 'a full bag of materials: sell')
eq(CR.next_step(dict(f0, held=5), random.Random(1))[0], 'refine', 'some materials and a recipe: refine')
eq(CR.next_step(dict(f0, held=5, budget=0), random.Random(1))[0], 'gather', 'no crafting gold left: no recipe')
eq(CR.next_step(dict(f0, held=13, refine_ok=False), random.Random(1))[0], 'sell', 'no recipe takes them: sell')
eq(CR.next_step(dict(f0, orbs=2), random.Random(1))[0], 'orbs', 'orbs: on its pieces')
eq(CR.next_step(dict(f0, orbs=2, done={'orbs': 2}), random.Random(1))[0], 'gather', 'twice in a session is enough')
eq(CR.next_step(dict(f0, junk=2), random.Random(1))[0], 'salvage', 'junk: salvage')
eq(CR.next_step(dict(f0, profs=[]), random.Random(1)), (None, 'nothing to craft, gather or spend'), 'nothing to do')
got = {CR.next_step(dict(f0, plain=True, gems=1, extra_orbs=3, gamble_due=True, gamble_left=500), random.Random(s))[0] for s in range(300)}
eq(got, {'gather', 'gems', 'fuse', 'exchange', 'gamble'}, 'the weighted pick reaches every step')
eq('gamble' in {CR.next_step(dict(f0, gamble_due=True, gamble_left=0), random.Random(s))[0] for s in range(100)}, False,
   'no gamble gold left: no gamble')

# ---------------------------------------------------------------- the budget
b = CR.Budget(100, 40000)
eq((b.craft, b.gamble), (8000, 4000), 'crafting: a quarter of the gold, capped at level x 60 + 2000; the Gambler a tenth')
eq(CR.Budget(10, 1000000).craft, 2600, 'the level cap')
ok(b.spend('craft', 7000) and not b.spend('craft', 1001) and b.left('craft') == 1000, 'spend() refuses what goes past')
ok(b.can('gamble', 4000) and not b.can('gamble', 4001), 'the gamble budget')
eq(CR.Budget(100, -5).craft, 0, 'no gold, no budget')

# ---------------------------------------------------------------- the base crafting tables
page = {'category': 'herbalist', 'page': 1, 'totalPages': 1, 'crafts': [
    {'index': 1, 'name': 'strong health potion', 'id': 7588, 'level': 0, 'cost': 100, 'count': 1, 'storage': 0, 'materials': [
        {'id': 30001, 'count': 2, 'player': 5}]},
    {'index': 2, 'name': 'iron plate', 'id': 9001, 'level': 0, 'cost': 50, 'count': 1, 'storage': 0, 'materials': [
        {'id': 30002, 'count': 1, 'player': 3}]},
    {'index': 3, 'name': 'ember sword', 'id': 9002, 'level': 50, 'cost': 10, 'count': 1, 'storage': 0, 'materials': []},
    {'index': 4, 'name': 'sealed rune', 'id': 9003, 'level': 0, 'cost': 10, 'count': 1, 'storage': 7000, 'playerStorage': 0, 'materials': []},
    {'index': 5, 'name': 'refined ore', 'id': 9004, 'level': 0, 'cost': 300, 'count': 1, 'storage': 0, 'materials': [
        {'id': 31000, 'count': 3, 'player': 4}]}]}
text = json.dumps({'action': 'fetch', 'data': page})
pieces = [text[i:i + 512] for i in range(0, len(text), 512)]
msgs = [{'action': 'chunkedFetch', 'chunkData': {'msgID': 7, 'index': i + 1, 'count': len(pieces), 'payload': p}} for i, p in enumerate(pieces)]
ok(len(pieces) >= 2, 'the page comes in pieces')
pages, broken = CR.join_all(msgs)
eq((len(pages), broken), (1, None), 'the pieces joined')
eq(len(CR.join_all(msgs[:1] + msgs)[0]), 1, 'a page that starts again (after a craft): its pieces start over')
eq(CR.join_all(msgs[:-1]), ([], None), 'a page with a piece missing: nothing yet')
eq([c['index'] for c in CR.crafts_of(pages + pages)], [1, 2, 3, 4, 5], 'each recipe once')
eq(CR.join_fetch(msgs)[0]['category'], 'herbalist', 'join_fetch: the newest page')
bad = [{'action': 'chunkedFetch', 'chunkData': {'msgID': 8, 'index': 1, 'count': 1, 'payload': '{"action": "fetch", "data": {'}}]
eq(CR.join_all(bad)[1][:10], '{"action":', 'a broken page is named')
crafts = CR.crafts_of(pages)
eq(CR.can_craft(crafts[2], 10, 999), (False, 'skill 10 of 50'), 'the skill')
eq(CR.can_craft(crafts[3], 10, 999)[0], False, 'a locked recipe')
eq(CR.can_craft(crafts[0], 0, 50)[0], False, 'the gold')
mats = set(book['materials']) | {31000}
eq(CR.recipe_pick(crafts, 0, 1000, 1000, mats, random.Random(1))['index'], 5, 'its own gathered materials first')
eq(CR.recipe_pick(crafts, 0, 1000, 200, mats, random.Random(1))['index'], 1, 'inside the budget: the potion it uses')
eq(CR.recipe_pick(crafts, 0, 1000, 60, mats, random.Random(1))['index'], 2, 'the cheap plate when the potion is over the budget')
eq(CR.recipe_pick(crafts, 0, 1000, 0, mats, random.Random(1)), None, 'no budget: no recipe')
r = crafts[0]
after = [dict(r, materials=[dict(r['materials'][0], player=3)])]
eq(CR.craft_findings(r, [{'action': 'craft', 'data': {'success': True}}], crafts, after, 0, 1, 0, 1000), ('ok', []), 'a craft that worked')
eq(CR.craft_findings(r, [{'action': 'craft', 'data': {'success': True}}], crafts, after, 0, 0, 0, 1000)[1][0][0],
   'materials taken but no product', 'materials gone, no product')
eq(CR.craft_findings(r, [{'action': 'craft', 'data': {'success': True}}], crafts, after, 0, 3, 0, 1000)[1][0][0],
   'an item duplicated in a craft', 'three made of a recipe of one')
eq(CR.craft_findings(r, [{'action': 'craft', 'data': {'success': True}}], crafts, crafts, 0, 1, 0, 1000)[1][0][0],
   'materials not taken by a craft', 'the product came and the materials stayed')
eq(CR.craft_findings(r, [{'action': 'message', 'data': {'kind': 'error', 'text': 'You cannot do that.'}}], crafts, crafts, 0, 0, 0, 1000)[1][0][0],
   'a recipe refused with materials, skill and gold enough', 'a refusal with everything at hand')
eq(CR.craft_findings(r, [{'action': 'message', 'data': {'kind': 'error', 'text': 'Not enough free space.'}}], crafts, crafts, 0, 0, 0, 1000),
   ('refused', []), 'a full bag is no fault')
eq(CR.craft_findings(r, [{'action': 'message', 'data': {'kind': 'error', 'text': 'You cannot do that.'}}], crafts, crafts, 0, 0, 0, 10),
   ('refused', []), 'refused without the gold: no fault')
eq(CR.craft_findings(r, [], crafts, crafts, 0, 0, 0, 1000)[1][0][0], 'a crafting window did not answer', 'no answer')

# ---------------------------------------------------------------- the orb plan
counts = {'alchemy': 1, 'transmutation': 1, 'exalted': 1, 'chaos': 1, 'divine': 1, 'whetstone': 1, 'sockets': 1}
eq(CR.orb_plan({'rarity': 0}, counts)[0], 'alchemy', 'a normal piece: Gilding first')
eq(CR.orb_plan({'rarity': 0}, {'transmutation': 1})[0], 'transmutation', 'else Awakening')
eq(CR.orb_plan({'rarity': 0}, {'exalted': 1}), None, 'a normal piece takes no Grafting')
eq(CR.orb_plan({'rarity': 3, 'maxMods': 3, 'mods': [{'tier': 5}]}, counts)[0], 'exalted', 'room for a modifier: Grafting')
low = {'rarity': 3, 'maxMods': 2, 'mods': [{'tier': 1}, {'tier': 2}]}
eq(CR.orb_plan(low, counts)[0], 'chaos', 'modifiers of low tier: a reroll')
eq(CR.orb_plan(dict(low, mods=[{'tier': 6}, {'tier': 5}]), counts)[0], 'divine', 'good modifiers below Legendary: a step up')
eq(CR.orb_plan(dict(low, mods=[{'tier': 6}, {'tier': 5, 'bound': True}]), counts), None, 'never Fate on a bound modifier')
leg = {'rarity': 5, 'maxMods': 2, 'mods': [{'tier': 6}, {'tier': 6}], 'quality': 2, 'qualityCap': 20, 'sockets': {'count': 0, 'max': 2}}
eq(CR.orb_plan(leg, counts)[0], 'whetstone', 'a Legendary: quality')
eq(CR.orb_plan(dict(leg, quality=20), counts)[0], 'sockets', 'then a socket')
eq(CR.orb_plan(dict(leg, quality=20, sockets={'count': 2, 'max': 2}), counts), None, 'nothing left to do')
eq(CR.orb_plan(dict(low, unique=True), counts), None, 'never on a unique')
eq(CR.orb_plan(dict(low, corrupted=True), counts), None, 'never on a corrupted piece')
eq(CR.orb_plan(low, counts, used_on_piece=CR.ORBS_PER_PIECE), None, 'at most ORBS_PER_PIECE a piece')
bud = CR.Budget(100, 1000)
bud.orbs = CR.ORBS_PER_SESSION
eq(CR.orb_plan(low, counts, 0, bud), None, 'at most ORBS_PER_SESSION a session')
eq(CR.orb_plan(low, {}), None, 'no orbs: nothing')
eq(CR.orb_findings('Orb of Gilding', {'ok': True}, 'a', 'b', 'x', 'x', 3, 2), [], 'an orb that worked')
eq(CR.orb_findings('Orb of Gilding', {'ok': True}, 'a', 'a', None, None, 3, 2)[0][0], 'an orb that does nothing', 'the tooltip as before')
eq(CR.orb_findings('Orb of Sockets', {'ok': True}, 'a', 'a', None, None, 3, 2), [], 'a socket may leave the tooltip')
eq(CR.orb_findings('Orb of Fate', {'ok': True}, 'a', 'b', 'x', 'y', 3, 2)[0][0], 'an orb that changed the wrong item', 'another piece changed')
eq(CR.orb_findings('Orb of Fate', {'ok': True}, 'a', 'b', None, None, 3, 3)[0][0], 'an orb not counted off', 'the orb stayed')
eq(CR.orb_findings('Orb of Fate', {'ok': True}, 'a', 'b', None, None, 3, 0)[0][0], 'orbs lost in a craft', 'three orbs went')
eq(CR.orb_findings('Orb of Fate', {'ok': False}, 'a', 'a', 'x', 'y', 3, 3), [], 'a refused orb is judged elsewhere')
eq(CR.orb_findings('Orb of Fate', {'ok': True}, 'a', 'b', None, None, 3, 2, ['rarity 3 -> 3'])[0][0], 'an orb did not do what its text says',
   'tester_checks.orb_problems is a finding')

# ---------------------------------------------------------------- the fusion's plain-copy rule
listed = sorted(allow)[0]
items = [{'path': '0', 'id': 1, 'clientId': listed}, {'path': '1', 'id': 1, 'clientId': listed}, {'path': '2', 'id': 1, 'clientId': listed}]
eq(CR.fusion_pick(items, allow), listed, 'three plain copies of a listed item')
eq(CR.fusion_pick(items[:2], allow), None, 'two are not enough')
eq(CR.fusion_pick(items, set()), None, 'not on the allowlist: never')
for bad_one, what in ((dict(items[0], rarity=3), 'a rolled copy'), (dict(items[0], unique=True), 'a unique'),
                      (dict(items[0], locked=True), 'a locked copy'), (dict(items[0], key='riftkey'), 'a rift key')):
    eq(CR.fusion_pick([bad_one] + items[1:], allow), None, 'never offers %s' % what)
eq(CR.fusion_pick(items, allow, {'0': {'set': 'Ashen'}}), None, 'never a set piece (the found row names the set)')
eq(CR.fusion_pick(items + [dict(items[0], path='3')], allow, {'0': {'set': 'Ashen'}}), listed, 'three others still fuse')
kept = {'path': '9', 'id': 5, 'clientId': listed, 'rarity': 4}
before = items + [kept]
eq(CR.fusion_findings(listed, True, {'action': 'fused_success'}, before, [kept, {'path': '0', 'id': 2, 'clientId': 777}]), [],
   'a fusion that took the three plain copies')
eq(CR.fusion_findings(listed, False, {'action': 'fused_success'}, before, [kept])[0][0], 'a fusion broke the allowlist', 'off the list and fused')
eq(CR.fusion_findings(listed, True, {'action': 'fused_success'}, before, [])[0][0], 'a fusion took a unique, set or rolled copy',
   'the rolled copy went')
eq(CR.fusion_findings(listed, True, {'action': 'fused_success'}, before, [kept] + items[:1])[0][0], 'an item lost or duplicated in a fusion',
   'a copy too few went')
eq(CR.fusion_findings(listed, True, {'action': 'invalid_item'}, before, before), [], 'a refusal changes nothing')

# ---------------------------------------------------------------- the Gambler and the exchange
eq(CR.gamble_findings(100, [{'i': 1, 'l': 90}], None, [], []), [], 'offers of its level')
eq(CR.gamble_findings(100, [{'i': 1, 'l': 150, 'n': 'Helm'}], None, [], [])[0][0], 'a Gambler offer above the character level', 'above it')
eq(CR.gamble_findings(100, [], {'i': 1, 'n': 'Helm'}, [], [{'unique': True}])[0][0], 'the Gambler sold a unique', 'a unique from a purchase')
ok(CR.gamble_due(None, 5.0) and not CR.gamble_due(100.0, 200.0) and CR.gamble_due(0.0, CR.GAMBLE_EVERY), 'the Gambler now and then')
eq(CR.extra_orbs({'alchemy': 5, 'annulment': 2, 'chaos': 1}), {'alchemy': 3, 'annulment': 2}, 'the orbs beyond its plan')
eq(CR.exchange_plan({}, None, 0)[0], None, 'nothing to sell')
eq(CR.exchange_plan({'annulment': 2}, {'bids': [], 'last': None}, 0)[0], None, 'no price yet: looked only')
o, why = CR.exchange_plan({'annulment': 2}, {'bids': [{'p': 2000, 'q': 1}], 'last': 2100}, 0)
eq(o, {'give': 'annulment', 'giveQty': 1, 'want': 'gold', 'wantQty': 2000, 'days': 1}, 'a fair bid: sold at it')
eq(CR.exchange_plan({'annulment': 2}, {'bids': [{'p': 1000, 'q': 1}], 'last': 2100}, 0)[0], None, 'a bid far under the last price: not fair')
eq(CR.exchange_plan({'annulment': 2}, {'bids': [], 'last': 300}, 0)[0]['wantQty'], CR.EXCHANGE_MIN_GOLD, 'never under the smallest gold leg')

# ---------------------------------------------------------------- gathering, skill, texts
st = CR.new_stats()
for _ in range(CR.EMPTY_TRIES - 1):
    eq(CR.gather_note(st, 'delving', 'near1', 'skip', 'the channel started and nothing came'), None, 'not yet')
eq(CR.gather_note(st, 'delving', 'near1', 'skip', 'the node said: nothing here')[0], 'a gather spot that gives nothing', 'six uses, nothing')
eq(CR.gather_note(st, 'delving', 'near1', 'skip', 'the node said: nothing here'), None, 'reported once')
eq(CR.gather_note(st, 'delving', 'hunt', 'skip', 'no pick and no gold'), None, 'no use of the tool: no count')
eq(st['gathers']['delving|hunt'], {'tries': 1, 'used': 0, 'got': 0}, 'tries and uses counted apart')
eq(CR.gather_note(st, 'angling', 'hunt', 'pass', 'caught'), None, 'a catch')
a_ = {'held': 2, 'prof': {'delving': {'level': 3, 'xp': 40}}}
eq(CR.skill_finding('delving', a_, {'held': 4, 'prof': {'delving': {'level': 3, 'xp': 55}}}, 'pass'), None, 'the experience rose')
eq(CR.skill_finding('delving', a_, {'held': 4, 'prof': {'delving': {'level': 3, 'xp': 40}}}, 'pass')[0], 'profession skill not rising',
   'gathered and the profession stood still')
eq(CR.skill_finding('delving', a_, {'held': 4, 'prof': {'delving': {'level': 100, 'xp': 0}}}, 'pass'), None, 'at the top level')
eq(CR.skill_finding('delving', a_, {'held': 4, 'prof': {}}, 'pass'), None, 'the look has no profession')
eq(CR.skill_finding('delving', a_, a_, 'skip'), None, 'nothing gathered: no judgement')
for t in ('You gathered nil.', 'You got %s ore.', 'Reward: {amount} gold'):
    eq((CR.text_finding(t) or ('',))[0], 'a profession or crafting text with nil or a placeholder', 'a bad text: ' + t)
for t in ('You gathered 2 iron ore.', 'Nile herb', '100% done', None):
    eq(CR.text_finding(t), None, 'a good text: %r' % t)

# ---------------------------------------------------------------- determinism and the report
runs = []
for _ in range(2):
    rng = random.Random(42)
    runs.append([CR.next_step(dict(f0, plain=True, gems=1, extra_orbs=3), rng) for _ in range(20)]
                + [CR.pick_professions({'main': 'explorer'}, i) for i in range(10)]
                + [CR.spot_pick('delving', 300, mini, here, random.Random(i), 0.5)['key'] for i in range(10)])
eq(runs[0], runs[1], 'the same seeds, the same choices')
st = CR.new_stats()
CR.note_bot(st, 'Tester Aaa', ['delving', 'angling'], {'delving': 4})
CR.note_bot(st, 'Tester Bbb', ['flaying'], {'flaying': 9})
CR.gather_note(st, 'delving', 'near1', 'pass', 'ok')
CR.count(st['crafts'].setdefault('strong health potion', {}), 'ok')
CR.count(st['orbs'], 'Orb of Gilding')
CR.count(st['salvage'], 'pass')
st['gambles'] = {'bought': 1, 'gold': 900}
CR.count(st['fusions'], 'fused_success')
CR.count(st['exchange'], 'placed')
CR.note_gold(st, 'recipes', 100)
CR.note_gold(st, 'gamble', 900)
CR.note_step(st, 'gather', 'ok')
CR.add_finding(st, 'an orb that does nothing', 'Orb of Gilding: as before', 'Tester Aaa')
CR.add_finding(st, 'an orb that does nothing', 'again', 'Tester Bbb')
lines = CR.report_lines(st)
eq(lines[0], '== Crafting and professions (O810)', 'the section header')
body = '\n'.join(lines)
for want in ('professions taken: ', 'delving 1', 'delving 4/4', 'delving at near1 1/1/1', 'strong health potion 1/0/0', 'Orb of Gilding 1',
             'gambles: 1 bought for 900 gold', 'fusions: fused_success 1', 'orb exchange: placed 1', 'gold spent: 1000',
             '2x an orb that does nothing; first: Tester Aaa', 'also: Tester Bbb: again'):
    ok(want in body, 'the report names: ' + want)
eq(CR.report_lines({}), [], 'no stats: no section')
eq(CR.live_steps('gather delving', 'its hunt', {'name': 'Near One'}, None)[:2], ['Now: gather delving (its hunt)', 'Where: Near One'],
   'the staff map lines')

# ---------------------------------------------------------------- the wiring in testers.py (fake bots, no server)
import testers as T  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {'crafting': 232, 'itemTooltip': 242, 'orbExchange': 209, 'gamble': 199}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


class Bench:
    """a fake crafting bench and tooltip: one piece, the orbs it holds; `idle` makes an accepted orb change nothing"""

    def __init__(self):
        self.item = {'rarity': 0, 'mods': [], 'maxMods': 3}
        self.counts = {'alchemy': 1}
        self.idle = False
        self.wrong = False
        self.other = {'rarity': 4, 'mods': [{'k': 'other'}]}
        self.sent = []
        self.realm = 900000001

    async def request(self, io, opname, action, data, expect, timeout):
        self.sent.append((opname, action, data))
        if opname == 'crafting' and action == 'select':
            return {'action': 'state', 'data': {'item': dict(self.item), 'counts': dict(self.counts)}}
        if opname == 'itemTooltip' and data['items'][0]['pos']['z'] != 0:
            return {'action': 'tips', 'data': {'items': [{'tip': dict(self.other)}]}}   # the other piece of the bag
        if opname == 'itemTooltip':
            tip = {'rarity': self.item['rarity'], 'mods': [{'k': m['key']} for m in self.item['mods']]}
            return {'action': 'tips', 'data': {'items': [{'tip': tip}]}}
        if opname == 'crafting' and action == 'apply':
            self.counts[data['orb']] -= 1
            if self.wrong:
                self.other = {'rarity': 4, 'mods': [{'k': 'other'}, {'k': 'new'}]}
            if not self.idle:
                self.item = {'rarity': 3, 'mods': [{'key': 'life', 'tier': 4}], 'maxMods': 3}
            return {'action': 'result', 'data': {'ok': True, 'text': 'The orb takes hold.'}}
        if opname == 'orbExchange' and action == 'open':
            return {'action': 'meta', 'data': {'realm': self.realm, 'realmName': 'Testers' if self.realm == 900000001 else 'Season 3',
                                                'gold': 50000, 'have': {'annulment': 3}}}
        if opname == 'orbExchange' and action == 'book':
            return {'action': 'book', 'data': {'asks': [], 'bids': [{'p': 2500, 'q': 1}], 'last': 2600}}
        if opname == 'orbExchange' and action == 'place':
            return {'action': 'done', 'data': {'text': 'Order placed.'}}
        if opname == 'orbExchange' and action == 'wallet':
            return {'action': 'wallet', 'data': {'have': {'annulment': 2}}}
        return None


async def _no_sleep(*a, **k):
    return None
_real_sleep = asyncio.sleep
_real_request = T.CheckIO.request
asyncio.sleep = _no_sleep
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(1)
    bench = Bench()

    async def fake_request(self, opname, action, data, expect, timeout):
        return await bench.request(self, opname, action, data, expect, timeout)
    T.CheckIO.request = fake_request

    b = T.TesterBot(1, {'account': 'x', 'password': 'x', 'name': 'Tester Ccc', 'level': 120, 'class': 'Ranger'}, Args(), 1, res,
                    {'rotation': [], 'heal': None})
    b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000001, True, (1000, 1000, 7)
    T.ONLINE[b.cid] = b
    b.answers = {'found': {'orbs': {'alchemy': 1}, 'drops': [], 'bagClientId': 1988,
                           'pieces': [{'i': 0, 'id': 2000, 'cid': 3000, 'chase': 5}, {'i': 1, 'id': 2001, 'cid': 3001, 'chase': 1}]},
                 'gather state': {'held': 0, 'levelOk': True, 'prof': {'delving': {'level': 2, 'xp': 10}}, 'tools': {}, 'buy': []},
                 'craft': {'money': 30000, 'bank': 10000, 'skills': {'herbalist': 0}}}
    b.cmds = []

    async def says(command, kind, wait=4.0):
        b.cmds.append(command)
        return b.answers.get(command.split(' #')[0])
    b.helper_says = says
    ok(b.walking(), 'a walking run')
    st0 = b.craft_state(0.0)
    eq((st0['busy'], st0['since'], st0['min_level']), (False, None, 20), 'the craft state of a free bot')
    ok(b.craft_ready(0.0) == {'craft'}, 'ready: it never crafted')
    scores = T.CR.needs(b.craft_state(0.0), b.persona)
    ok('craft' in scores, 'the craft need is in the scores')
    T.PARTY_BUSY.update(['Tester Ccc'])
    eq((b.craft_busy(), T.CR.needs(b.craft_state(0.0), b.persona)), (True, {}), 'PARTY_BUSY holds the bot: no craft need')
    eq(asyncio.run(b.do_craft({'stop': False, 'until': 1e12})), None, 'and no visit')
    T.PARTY_BUSY.discard('Tester Ccc')
    b.args.closed = True
    eq((b.walking(), b.craft_busy()), (False, True), 'closed test mode: no craft visit (the checks hold the bot)')
    b.args.closed = False
    b.args.walk = False
    eq(asyncio.run(b.do_craft({'stop': False, 'until': 1e12})), None, '--teleports: no craft visit')
    b.args.walk = True
    # a visit: it holds an orb and a normal piece: the Orb of Gilding on it, read back on the bench and the tooltip
    got = asyncio.run(b.do_craft({'stop': False, 'until': 1e12}))
    eq(got, True, 'the orb on its own piece')
    eq((b.args.ops.get('craftingTable'), b.args.ops.get('itemFusion')), (91, 67), 'the base windows\' opcodes')
    ok(('crafting', 'apply', {'orb': 'alchemy', 'path': '0', 'id': 2000, 'sig': None}) in bench.sent, 'the apply names the piece and the orb')
    cs = res.d['craft']
    eq((cs['orbs'], cs['steps'].get('orbs'), cs['findings']), ({'Orb of Gilding': 1}, {'ok': 1}, {}), 'counted, no finding')
    ok(cs['bots']['Tester Ccc']['profs'] == b.craft_mem['profs'] and b.craft_mem['profs'], 'its professions noted')
    ok(b.craft_ready(T.time.monotonic()) == set(), 'the cooldown after a visit')
    ok(b.want_back is False, 'an orb on the bench is no walk: it stays at its hunt')
    # an orb that does nothing: the bench accepts it and the piece is as before
    bench.item, bench.counts, bench.idle = {'rarity': 0, 'mods': [], 'maxMods': 3}, {'alchemy': 1}, True
    b.craft_mem['last'] = None
    eq(asyncio.run(b.do_craft({'stop': False, 'until': 1e12})), False, 'an orb that changed nothing')
    ok('an orb that does nothing' in cs['findings'], 'the finding: an orb that does nothing')
    bench.item, bench.counts, bench.idle, bench.wrong = {'rarity': 0, 'mods': [], 'maxMods': 3}, {'alchemy': 1}, False, True
    b.craft_mem['last'], b.craft_mem['done'] = None, {}   # a new session (two orb visits a session at most)
    eq(asyncio.run(b.do_craft({'stop': False, 'until': 1e12})), False, 'an orb that changed another piece')
    ok('an orb that changed the wrong item' in cs['findings'], 'the finding: an orb that changed the wrong item')
    # the Orb Exchange in the testers' book
    io = T.CheckIO(b, {'stop': False, 'until': 1e12})
    eq(asyncio.run(b.craft_exchange(io, {})), True, 'a fair bid: one Orb of Annulment sold')
    ok(('orbExchange', 'place', {'give': 'annulment', 'giveQty': 1, 'want': 'gold', 'wantQty': 2500, 'days': 1}) in bench.sent,
       'the order at the best bid')
    bench.realm = 0
    eq(asyncio.run(b.craft_exchange(io, {})), False, 'a tester in a player\'s book')
    ok('a tester trades in a player book of the Orb Exchange' in cs['findings'], 'the finding: the testers\' own book is broken')
    # a fusion never offers a rolled copy (no raw packet sent)
    listed = sorted(T.craft_allow())[0]
    plain_items = [{'path': str(i), 'id': 9, 'clientId': listed} for i in range(2)] + [{'path': '2', 'id': 9, 'clientId': listed, 'rarity': 3}]

    async def bench_open(self, opname, action, data, expect, timeout):
        return {'action': 'state', 'data': {'items': plain_items}}
    T.CheckIO.request = bench_open
    n0 = len(b.conn.out)
    eq(asyncio.run(b.craft_fuse(io, {'rep': {}})), None, 'two plain copies and a rolled one: no fusion')
    eq(len(b.conn.out), n0, 'nothing sent to the fusion window')
    eq(cs['fusions'].get('nothing to fuse'), 1, 'counted as nothing to fuse')
    # the staff map and the report section
    v = T.BL.decision_view('craft', 'orbs: 1 orbs', None, steps=T.CR.live_steps('orbs', '1 orbs'))
    eq((v['goal'], v['plan'][0]), ('Craft and gather', 'Now: orbs (1 orbs)'), 'the staff map shows the craft')
    ok(T.CR.report_lines(cs)[0] == '== Crafting and professions (O810)', 'the report section from the run')
    src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
    ok("if res.get('craft'):" in src and 'CR.report_lines(res[\'craft\'])' in src, 'report_text writes the section')
finally:
    asyncio.sleep = _real_sleep
    T.CheckIO.request = _real_request

print('tester_craft_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
