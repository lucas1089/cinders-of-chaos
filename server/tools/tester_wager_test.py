#!/usr/bin/env python3
"""Tests of tester_wager.py (O816, server/README.md "Bots use the roulettes and the Gambler (O816)"): the four roulette configs and the
Gambler's numbers read from their files, the draw ported from ChaosPrizesCore.odds and the refresh price of ChaosGambleCore.rerollPrice
(held equal to the Lua when luajit or lua5.3 is there), the statistics rule (a fair synthetic sample passes, a skewed one fails, a small one
says too few), the spins a personality wants, the need, the piece the bot buys, the findings of a spin, a probe, a purchase, a refresh, the
stock watch across a relog, the text rule and the report; then the wiring in testers.py on fake bots: the need in the scores only while closed
test mode is on, no visit while a check or PARTY_BUSY holds the bot or with --teleports, the spins at a fake lever read back, a token taken with
no prize found, the Gambler purchase read back, the staff map and the report section.

Run: python3 -I server/tools/tester_wager_test.py (standard library only; no server)."""
import asyncio
import os
import random
import subprocess
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_wager as WG  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


def draw(probs, n, rng):
    keys = sorted(probs)
    out = {}
    for _ in range(n):
        x, acc = rng.random() * sum(probs.values()), 0.0
        for k in keys:
            acc += probs[k]
            if x < acc:
                out[k] = out.get(k, 0) + 1
                break
    return out


# ---------------------------------------------------------------- the server's numbers
books = WG.read_roulettes()
eq(sorted(books), ['boss', 'crystal', 'exercise', 'premium'], 'the four roulettes read')
eq(books['boss']['aids'], [18562], 'the boss lever')
eq(sorted(books['crystal']['aids']), [18565, 18566], 'two crystal levers')
eq(books['crystal']['need'], 15, 'the crystal roulette asks 15 tokens a spin')
for t, r in books.items():
    ok(r['token'] and r['pool'], '%s: a token and a pool' % t)
    ok(abs(sum(WG.odds(r['pool'])) - 1.0) < 1e-9, '%s: the odds add up to one' % t)
g = WG.read_gamble()
eq(g['min_level'], 40, 'the Gambler opens at level 40')
eq((WG.reroll_price(g, 50, 0), WG.reroll_price(g, 50, 2), WG.reroll_price(g, 50, 3)), (36300, 145200, None), 'the refresh prices at gate 50')
hunting = WG.read_hunting()
eq(WG.gold_for(2, 300, hunting), 350000, 'two crystal coins of the roulette at level 300')
lua = testskip.which('luajit', 'lua5.3')
if lua:
    code = ('dofile("data/scripts/chaos/prizes_core.lua") dofile("data/scripts/chaos/gamble_core.lua") '
            'local g = dofile("data/scripts/chaos/gamble_config.lua") '
            'for _, n in ipairs({"boss_roulette_config", "roulette_exercise_config", "roulette_premium_config", "roulette_crystal_config"}) do '
            'local c = dofile("data/scripts/chaos/" .. n .. ".lua") local o = ChaosPrizesCore.odds(c.pool) local t = {} '
            'for i = 1, #o do t[i] = string.format("%.12f", o[i]) end print(c.title .. " " .. table.concat(t, " ")) end '
            'for _, gate in ipairs({20, 50, 120}) do for d = 0, 2 do print("reroll " .. gate .. " " .. d .. " " .. ChaosGambleCore.rerollPrice(g, gate, d)) end end')
    out = subprocess.run([lua, '-e', code], cwd=os.path.join(HERE, '..'), capture_output=True, text=True, timeout=60).stdout.split('\n')
    for line in out:
        parts = line.split()
        if not parts:
            continue
        if parts[0] == 'reroll':
            eq(WG.reroll_price(g, int(parts[1]), int(parts[2])), int(parts[3]), 'rerollPrice gate %s, %s done, as the Lua' % (parts[1], parts[2]))
        elif parts[0] in books:
            mine = WG.odds(books[parts[0]]['pool'])
            eq(len(mine), len(parts) - 1, '%s: as many entries as the Lua pool' % parts[0])
            ok(all(abs(a - float(b)) < 1e-9 for a, b in zip(mine, parts[1:])), '%s: the odds equal ChaosPrizesCore.odds' % parts[0])
    ok(any(line.startswith('boss ') for line in out), 'the Lua side answered')
eq(WG.prize_key(books['boss']['pool'], 1, 1), None, 'an item not in the pool')

# ---------------------------------------------------------------- the statistics rule
probs = WG.shares(books['boss']['pool'])
rng = random.Random(816)
fair = draw(probs, 2000, rng)
f = WG.fit(fair, probs)
eq(f['verdict'], 'ok', 'a fair sample of 2000 boss spins passes')
ok(f['buckets'] >= 3 and f['df'] == f['buckets'] - 1, 'buckets of at least five expected')
ok(all(WG.fit(draw(probs, 600, random.Random(s)), probs)['verdict'] == 'ok' for s in range(20)), 'twenty fair samples of 600 pass')
top = max(probs, key=probs.get)
skew = dict(probs)
skew[top] = probs[top] * 2.0
f = WG.fit(draw(skew, 2000, rng), probs)
eq(f['verdict'], 'off', 'a sample with the commonest prize twice as often fails')
eq(f['worst']['key'], top, 'and names it')
few = WG.fit(draw(probs, 12, rng), probs)
eq(few['verdict'], 'few', 'a sample of 12 spins: too few')
ok(WG.fit_text(few).startswith('too few (12 of the'), 'said in the report')
eq(WG.need({'a': 0.5, 'b': 0.5}), WG.MIN_SPINS, 'two even shares need the floor')
eq(WG.need({'a': 0.98, 'b': 0.02}), 250, 'a rare rest needs more spins')
eq(WG.fit({'a': 3}, {'a': 1.0})['verdict'], 'few', 'one category: no test')
eq(WG.fit({'a': 40, 'b': 0}, {'a': 0.99, 'b': 0.01})['verdict'], 'few', 'too few for the rare rest')
ok(abs(WG.chi2_p(3.841, 1) - 0.05) < 1e-3 and abs(WG.chi2_p(18.307, 10) - 0.05) < 1e-3, 'the p-value of the chi-square')
rar = {'Common': 0.6, 'Uncommon': 0.25, 'Rare': 0.1, 'Epic': 0.05}
eq(WG.fit(draw(rar, 400, random.Random(3)), rar)['verdict'], 'ok', 'fair Gambler rarities pass')
eq(WG.fit({'Common': 100, 'Uncommon': 100, 'Rare': 100, 'Epic': 100}, rar)['verdict'], 'off', 'even rarities fail')

# ---------------------------------------------------------------- the bot's choices
hunter, trader = {'main': 'hunter', 'mix': {'hunter': 1.0}}, {'main': 'trader', 'mix': {'trader': 1.0}}
eq(WG.spins_wanted(5, 1, hunter), 5, 'a hunter spins every token')
eq(WG.spins_wanted(5, 1, trader), 1, 'a trader keeps most')
eq(WG.spins_wanted(1, 1, trader), 0, 'a trader keeps its one token')
eq(WG.spins_wanted(40, 1, hunter), WG.SPIN_MAX, 'SPIN_MAX a visit')
eq(WG.spins_wanted(14, 15, hunter), 0, 'under the crystal price: no spin')
base = {'closed': True, 'busy': False, 'resting': False, 'since': None, 'spins': {'boss': 2}, 'level': 30, 'min_level': 40, 'gamble_due': True}
ok('wager' in WG.needs(base, hunter), 'tokens to spin: the need')
eq(WG.needs(dict(base, closed=False), hunter), {}, 'closed test mode off: no need')
eq(WG.needs(dict(base, busy=True), hunter), {}, 'held by a check: no need')
eq(WG.needs(dict(base, since=60.0), hunter), {}, 'inside its gap: no need')
eq(WG.needs(dict(base, spins={}), hunter), {}, 'no token and under the Gambler level: no need')
ok('wager' in WG.needs(dict(base, spins={}, level=60), hunter), 'the Gambler due at level 60')
eq(WG.next_step({'spins': {'boss': 0}, 'gamble_due': True, 'level': 60, 'min_level': 40}, random.Random(1))[0], 'gamble', 'no spins: the Gambler')
eq(WG.next_step({'spins': {'boss': 1, 'premium': 3}, 'gamble_due': False}, random.Random(1))[:2], ('spin', 'premium'), 'the most spins first')
eq(WG.visit_budget({'main': 'social', 'mix': {'social': 1.0}}, 100, 100000, hunting), 12000, 'a social bot: 12 % of its gold')
ok(WG.visit_budget(hunter, 100, 10 ** 9, hunting) <= WG.BUDGET_HOURS * WG.curve(hunting, 100), 'at most part of an hour of hunting gold')
rows = [{'i': 1, 'id': 10, 's': 'helmet', 'p': 900, 'l': 50}, {'i': 2, 'id': 11, 's': 'boots', 'p': 500, 'l': 40},
        {'i': 3, 'id': 12, 's': 'boots', 'p': 800, 'l': 55}, {'i': 4, 'id': 13, 's': 'ring', 'p': 5000, 'l': 60},
        {'i': 5, 'id': 14, 's': 'legs', 'p': 400, 'l': 50, 'sold': True}]
found = {'worn': [{'s': 1, 'sc': 30}, {'s': 4, 'sc': 20}, {'s': 7, 'sc': 25}, {'s': 2, 'sc': 5}, {'s': 9, 'sc': 5}],
         'hands': {'worn': [{'wt': 1, 'sc': 40}]}}
row, why = WG.pick_piece(rows, found, 1000)
eq((row['i'], why), (2, 'a gap: no boots worn'), 'a gap first, the cheapest of it')
found['worn'].append({'s': 8, 'sc': 50})
row, why = WG.pick_piece(rows, found, 1000)
eq((row['i'], why.split(':')[0]), (1, 'its worst piece'), 'then the slot it wears worst the budget pays (the ring is too dear)')
eq(WG.pick_piece(rows, found, 300)[0], None, 'nothing inside the budget')
eq(WG.pick_piece(rows, found, 1000, {'helmet'})[0]['i'], 3, 'not the same slot twice a visit')
social = {'main': 'social', 'mix': {'social': 1.0}}
ok(WG.refresh_wanted({'reroll': 4000}, 9000, social, False), 'a refresh inside half the budget left')
ok(not WG.refresh_wanted({'reroll': 4000}, 9000, social, True), 'once a visit')
ok(not WG.refresh_wanted({'reroll': 4000}, 9000, trader, False), 'a trader does not bet on it')
ok(not WG.refresh_wanted({'reroll': None}, 9000, social, False), 'no refresh left')

# ---------------------------------------------------------------- the findings
boss = books['boss']
item = next(e for e in boss['pool'] if e['kind'] not in ('gold', 'unique', 'chest') and e['id'] not in [x['id'] for x in boss['pool'] if x is not e])
rec = {'ok': True, 'aid': 18562, 'title': 'boss', 'level': 300, 'shown': {'id': item['id'], 'count': item['cmin']},
       'gives': [{'id': item['id'], 'n': item['cmin']}]}
eq(WG.spin_findings(rec, boss, 300, hunting, 3, 2), ('spin', item['name'], []), 'a fair spin')
out, key, fs = WG.spin_findings(dict(rec, gives=[]), boss, 300, hunting, 3, 2)
eq([k for k, _ in fs], ['a prize shown different from the prize given'], 'the prize shown and nothing given')
eq(WG.spin_findings(None, boss, 300, hunting, 3, 2)[2][0][0], 'a roulette took the token and gave no prize', 'a token taken and no record')
eq(WG.spin_findings(None, boss, 300, hunting, 3, 3)[:2], ('refused', None), 'no token taken, no record: refused')
eq([k for k, _ in WG.spin_findings(rec, boss, 300, hunting, 3, 3)[2]], ['a spin allowed without a token'], 'a spin that took no token')
eq(WG.spin_findings(rec, boss, 300, hunting, 3, 3, free=True)[2], [], 'unless the server kept it free')
eq(WG.spin_findings(dict(rec, ok=False), boss, 300, hunting, 3, 2)[0], 'lost', 'a reward with no prize on the tile')
eq(WG.spin_findings(dict(rec, shown={'id': 1, 'count': 1}), boss, 300, hunting, 3, 2)[2][0][0], 'a roulette prize not in its pool', 'not in the pool')
gold = next((e for e in boss['pool'] if e['kind'] == 'gold'), None)
if gold:
    want = WG.gold_for(gold['cmin'], 300, hunting, boss['per_unit'])
    grec = dict(rec, shown={'id': gold['id'], 'count': gold['cmin']}, gives=[{'id': 2160, 'n': want // 10000}, {'id': 2152, 'n': want % 10000 // 100}])
    eq(WG.spin_findings(grec, boss, 300, hunting, 3, 2)[2], [], 'gold paid by the hunting curve')
    grec['gives'] = [{'id': 2160, 'n': 1}]
    ok(WG.spin_findings(grec, boss, 300, hunting, 3, 2)[2], 'gold other than the curve')
eq(WG.probe_finding(None, False), None, 'the probe refused')
eq(WG.probe_finding(rec, False)[0], 'a spin allowed without a token', 'the probe paid')
eq(WG.probe_finding(rec, True), None, 'a free spin is no finding')
r = {'i': 2, 'id': 11, 'n': 'Sealed Boots', 'p': 500, 'l': 40}
a, b = {'money': 10000}, {'money': 9500}
res = {'ok': True, 'reveal': {'id': 11, 'l': 40, 'rn': 'Rare'}}
eq(WG.buy_findings(r, a, b, res, [{'il': 40, 'r': 3, 'rn': 'Rare'}]), [], 'a fair purchase')
eq(WG.buy_findings(r, a, b, {'ok': False, 'text': 'No.'}, None)[0][0], 'gold taken without a piece', 'gold gone, refused')
eq(WG.buy_findings(r, a, b, res, [])[0][0], 'gold taken without a piece', 'paid, nothing held')
eq(WG.buy_findings(r, a, b, res, [{'il': 30}])[0][0], 'the item level shown is not the item received', 'another item level')
eq(WG.buy_findings(r, a, {'money': 9000}, res, None)[0][0], 'the Gambler took other gold than the price', 'another price')
eq(WG.buy_findings(r, a, b, dict(res, reveal={'id': 12, 'l': 40}), None)[0][0], 'a piece received different from the piece shown', 'another piece')
w = WG.StockWatch()
st1 = {'w': 7, 'rerolls': 0, 'items': [{'i': 1, 'id': 10, 'l': 50, 'p': 900}]}
eq(w.note('A', st1, 1), None, 'the first look')
eq(w.note('A', dict(st1, items=[dict(st1['items'][0], sold=True)]), 1), None, 'a sold mark is the same stock')
f = w.note('A', dict(st1, items=[{'i': 1, 'id': 99, 'l': 50, 'p': 900}]), 2)
ok(f and f[0] == 'a stock that changes inside a window' and 'after a relog' in f[1], 'another stock after a relog')
eq(w.note('A', dict(st1, w=8, items=[{'i': 1, 'id': 5}]), 2), None, 'a new window: a new stock')
eq(w.note('A', dict(st1, w=8, rerolls=1, items=[{'i': 1, 'id': 6}]), 2), None, 'a refresh: a new stock')
a = {'gate': 50, 'rerolls': 0, 'reroll': 36300, 'money': 100000}
eq(WG.refresh_findings(g, a, {'rerolls': 1}, {'ok': True}, 100000, 63700), [], 'a fair refresh')
eq(WG.refresh_findings(g, dict(a, reroll=30000), {'rerolls': 1}, {'ok': True}, 100000, 70000)[0][0], 'a refresh priced different from the config',
   'the window asks another price')
eq(WG.refresh_findings(g, a, {'rerolls': 0}, {'ok': False}, 100000, 90000)[0][0], 'gold taken without a piece', 'a refused refresh took gold')
eq(WG.rarity_shares({'odds': [{'r': 1, 'n': 'Common', 'p': 60}, {'r': 2, 'n': 'Rare', 'p': 40}, {'r': 0, 'n': 'None', 'p': 0}]}),
   {'Common': 0.6, 'Rare': 0.4}, 'the window\'s odds as shares')
formats, pt = WG.text_formats(), WG.pt_map()
ok(len(formats) >= 10, 'the roulette and Gambler sentences read')
ok(all(fmt in pt for fmt, _ in formats), 'every one has its pt-BR line')
eq(WG.text_findings('You won nil gold.', formats, pt)[0][0], 'a roulette or Gambler text with nil or a placeholder', 'nil in a text')
eq(WG.text_findings('Prize: {name}', formats, pt)[0][0], 'a roulette or Gambler text with nil or a placeholder', '{name} in a text')
eq(WG.text_findings('You won 5 gold.', formats, pt), [], 'a clean text')
fmt0 = formats[0][0]
sample = fmt0.replace('%s', 'X').replace('%d', '3')
eq(WG.text_findings(sample, formats, set()), [('a roulette or Gambler text without pt-BR', fmt0[:100])], 'an English sentence with no pt-BR')

# ---------------------------------------------------------------- the report
stats = WG.new_stats()
for k, n in draw(probs, 40, random.Random(5)).items():
    for _ in range(n):
        WG.note_spin(stats, 'boss', 'spin', k, 1)
WG.note_spin(stats, 'premium', 'refused', None)
stats['gamble'].update(visits=2, pieces=3, gold=2400, odds=rar, rarities={'Common': 2, 'Rare': 1})
stats['helper'] = 53
lines = WG.report_lines(stats, books)
eq(lines[0], '== Roulettes and the Gambler (O816)', 'the section')
ok('helper: v53;' in lines[1], 'the helper version of the run')
ok(any(line.startswith('  boss roulette: 40 spins') for line in lines), 'spins per roulette')
ok(any('shares (seen / configured)' in line for line in lines), 'shares against the weights')
ok(any('rarities: ' in line and 'too few' in line for line in lines), 'too few Gambler pieces said')
ok(any('Gambler: 2 visits, 3 pieces for 2400 gold' in line for line in lines), 'the Gambler gold')
skewed = WG.new_stats()
skewed['roulettes']['boss'] = {'spins': 400, 'refused': 0, 'lost': 0, 'tokens': 400, 'kept': 0, 'prizes': {top: 400}, 'unknown': 0}
ok(any('a prize share outside its band' in line for line in WG.report_lines(skewed, books)), 'a skewed run is a finding')
eq(WG.live_words({'tokens': {'boss': 2, 'premium': 0}, 'spent': 900}), 'tokens: boss 2; Gambler gold 900', 'the bet in words')
eq(WG.live_words({}), None, 'nothing held, nothing spent')

# ---------------------------------------------------------------- the wiring in testers.py (fake bots, no server)
import testers as T  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {'gamble': 199}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    server_dir = ''


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, data):
        self.out.append(data)


class _Clock:
    """testers.py's time module with a monotonic clock a sleep moves on at once: CheckIO.sleep waits on time.monotonic,
    and with real time a no-op sleep spun ~50 s of waits"""
    ahead = 0.0

    def __getattr__(self, name):
        return getattr(_real_time, name)

    def monotonic(self):
        return _real_time.monotonic() + self.ahead


async def _no_sleep(delay=0, *a, **k):
    _clock.ahead += max(0.0, delay)
    return None
_real_sleep = asyncio.sleep
_real_request = T.CheckIO.request
_real_time, _clock = T.time, _Clock()
asyncio.sleep, T.time = _no_sleep, _clock
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(1)
    b = T.TesterBot(1, {'account': 'x', 'password': 'x', 'name': 'Tester Www', 'level': 120, 'class': 'Ranger'}, Args(), 1, res,
                    {'rotation': [], 'heal': None})
    b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000002, True, (1000, 1000, 7)
    T.ONLINE[b.cid] = b
    b.persona = {'main': 'hunter', 'mix': {'hunter': 1.0}}
    lever = {'aid': 18562, 'title': 'boss', 'pos': {'x': 1001, 'y': 1000, 'z': 7}, 'clientId': 9826, 'stackpos': 2}
    world = {'tokens': 2, 'pending': [], 'give': True, 'money': 50000}

    def look():
        spins, world['pending'] = world['pending'], []
        return {'v': 53, 'pos': {'x': 1000, 'y': 1000, 'z': 7}, 'level': 120, 'money': world['money'], 'bank': 0,
                'tokens': {'boss': {'token': 28033, 'need': 1, 'n': world['tokens']}}, 'levers': [lever], 'spins': spins}
    b.cmds = []

    async def says(command, kind, wait=4.0):
        b.cmds.append(command)
        c = command.split(' #')[0]
        if c == 'wager':
            return look()
        if c.startswith('path pos'):
            return {'here': True}
        if c == 'found':
            return {'worn': [], 'hands': {'worn': []}}
        return None
    b.helper_says = says

    def pull(data):
        # the server side of a pull: a token goes and the record of the spin comes (or not)
        if world['tokens'] > 0:
            world['tokens'] -= 1
            if world['give']:
                world['pending'].append(dict(rec, title='boss'))
    b.conn.send = lambda data: (b.conn.out.append(data), pull(data))
    closed = [False]
    b.market_on = lambda: closed[0]
    ok(b.walking(), 'a walking run')
    eq(T.WG.needs(b.wager_state(0.0), b.persona), {}, 'closed test mode off: no wager need')
    eq(asyncio.run(b.do_wager({'stop': False, 'until': 1e12})), None, 'and no visit')
    eq(res.d['wager']['steps'].get('none'), {'closed mode off': 1}, 'noted')
    closed[0] = True
    b.wager_mem['last'] = None
    b.wager_mem['tokens'] = {'boss': 2}
    ok('wager' in T.WG.needs(b.wager_state(0.0), b.persona), 'closed mode on, two tokens: the need is in the scores')
    ok(b.wager_ready(0.0) == {'wager'}, 'ready: it never bet')
    T.PARTY_BUSY.update(['Tester Www'])
    eq((b.wager_busy(), asyncio.run(b.do_wager({'stop': False, 'until': 1e12}))), (True, None), 'PARTY_BUSY holds the bot: no visit')
    T.PARTY_BUSY.discard('Tester Www')
    b.args.walk = False
    eq(asyncio.run(b.do_wager({'stop': False, 'until': 1e12})), None, '--teleports: no visit')
    b.args.walk = True
    b.wager_mem['last'] = None
    got = asyncio.run(b.do_wager({'stop': False, 'until': 1e12}))
    ws = res.d['wager']
    eq(got, True, 'two spins at the boss lever')
    eq(ws['roulettes']['boss']['spins'], 2, 'both counted')
    eq(ws['roulettes']['boss']['prizes'], {item['name']: 2}, 'the prize of each')
    eq(ws['probes'], {'tried': 1, 'refused': 1}, 'one pull after its last token, refused')
    eq(ws['findings'], {}, 'no finding')
    eq(ws['helper'], 53, 'the helper version noted')
    eq(len(b.conn.out), 3, 'three use packets on the lever')
    ok(b.wager_ready(T.time.monotonic()) == set(), 'its gap after a visit')
    ok(b.want_back, 'it walked to a lever: back to its hunt next')
    # a token taken and no prize
    world['tokens'], world['give'] = 1, False
    b.wager_mem['last'], b.wager_mem['tokens'] = None, {'boss': 1}
    ws['probed'] = ['boss']
    asyncio.run(b.do_wager({'stop': False, 'until': 1e12}))
    ok('a roulette took the token and gave no prize' in ws['findings'], 'the finding: a token taken and no prize')
    # the Gambler: no token, level 120: a sealed piece bought and read back
    world['tokens'] = 0
    state = {'w': 7, 'rerolls': 0, 'reroll': None, 'gate': 120, 'money': 50000,
             'items': [{'i': 1, 'id': 11, 'n': 'Sealed Boots', 's': 'boots', 'p': 400, 'l': 110, 'sn': 'Boots'}],
             'odds': [{'r': 1, 'n': 'Common', 'p': 70}, {'r': 3, 'n': 'Rare', 'p': 30}]}
    sent = []

    async def fake_request(self, opname, action, data, expect, timeout):
        sent.append((opname, action, data))
        if action == 'open':
            return {'action': 'state', 'data': dict(state)}
        if action == 'buy':
            state['money'] -= 400
            state['items'] = [dict(state['items'][0], sold=True)]
            return {'action': 'result', 'data': {'ok': True, 'text': 'You bought it.', 'reveal': {'id': 11, 'l': 110, 'rn': 'Rare'}}}
        return None
    T.CheckIO.request = fake_request

    async def says2(command, kind, wait=4.0):
        c = command.split(' #')[0]
        if c == 'wager piece 11':
            return {'id': 11, 'pieces': [{'il': 110, 'r': 3, 'rn': 'Rare'}]}
        if c.startswith('path npc'):
            return {'here': True}
        return await says(command, kind, wait)
    b.helper_says = says2
    b.wager_mem['last'], b.wager_mem['tokens'] = None, {}
    got = asyncio.run(b.do_wager({'stop': False, 'until': 1e12}))
    eq(got, True, 'a piece from the Gambler')
    ok(('gamble', 'buy', {'i': 1, 'w': 7, 'id': 11}) in sent, 'the purchase names the stock row')
    ok(sent[-1][:2] == ('gamble', 'close'), 'the window closed')
    eq((ws['gamble']['pieces'], ws['gamble']['gold'], ws['gamble']['rarities']), (1, 400, {'Rare': 1}), 'the gold and the rarity counted')
    eq(ws['gamble']['why'], {'a gap': 1}, 'a gap filled')
    eq(b.wager_mem['spent'], 400, 'its Gambler gold')
    # the staff map and the report section
    v = T.BL.decision_view('wager', 'spin: two', None, steps=T.WG.live_steps('spin', 'two', 'boss'), bet=T.WG.live_words(b.wager_mem))
    eq(v['goal'], 'Bet', 'the staff map shows the bet')
    ok('Gambler gold 400' in v['why'], 'its Gambler gold in the why')
    ok(T.WG.report_lines(ws, books)[0] == '== Roulettes and the Gambler (O816)', 'the report section from the run')
    src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
    ok("if res.get('wager'):" in src and "WG.report_lines(res['wager']" in src, 'report_text writes the section')
    ok('scores.update(WG.needs(self.wager_state(now), self.persona))' in src, 'decide() weighs the need')
    ok('bet=bet) if why else' in src, 'live_goal shows the bet')
finally:
    asyncio.sleep, T.time = _real_sleep, _real_time
    T.CheckIO.request = _real_request

print('tester_wager_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
