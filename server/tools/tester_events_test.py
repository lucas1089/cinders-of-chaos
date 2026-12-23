#!/usr/bin/env python3
"""Tests of tester_events.py (O817, server/README.md "Bots in events and invasions (O817)"): the event templates held to the Lua files, the
pt-BR lines, hearing a line in English and pt-BR and its facts, the rules read from the configs, the schedule and reset checks in Brasilia
time, the decision (players only, level, band, busy, real players and the closed switch, party, personality), the invasion watch (waves,
stuck and missing waves, invaders out of the area, a tester credited), the reward, text, chest and board checks, the needs, the staff map
words and the report; the public results the server keeps the testers out of; then the wiring in testers.py on fake bots: a line heard,
an invasion played on foot, a step back for the players, a skip with its reason, an unreachable area, the weekly windows, the staff map
and the report.

Run: python3 -I server/tools/tester_events_test.py (standard library only; no server)."""
import asyncio
import calendar
import glob
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_events as EV  # noqa: E402
import tester_social as SOC  # noqa: E402

FAILS = []
CHECKS = [0]
ROOT = os.path.join(HERE, '..', '..')


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


def kinds(found):
    return sorted({k for k, _ in found})


def src(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as fh:
        return fh.read()


def brt(y, mo, d, h, mi=0):
    """unix time of a Brasilia clock time"""
    return calendar.timegm((y, mo, d, h, mi, 0, 0, 0, 0)) + 3 * 3600


# ---------------------------------------------------------------- the templates are the server's own lines
LUA = ''
for _f in sorted(glob.glob(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', '*.lua'))):
    with open(_f, encoding='utf-8', errors='replace') as _fh:
        LUA += _fh.read()
for _k, _p, _t in EV.TEMPLATES:
    ok(_t in LUA, 'template of %s %s is in the Lua files: %s' % (_k, _p, _t[:50]))
ok(set(EV.PLAYERS_ONLY) <= set(EV.LABELS) and set(EV.SKIP_ONLY) <= set(EV.LABELS), 'every event has a label')
for _k in ('event_go', 'event_done'):
    ok(_k in SOC.LINES and SOC.LINES[_k]['pt'] and SOC.LINES[_k]['en'], 'the talk line %s in both languages' % _k)

PT = EV.load_pt()
ok(len(PT) > 1000, 'the pt-BR table read')
GAPS = EV.pt_gaps(PT)
ok(all(g in [t for _, _, t in EV.TEMPLATES] for g in GAPS), 'the gaps are templates')
ok(len(GAPS) <= 3, 'almost every event line has its pt-BR (%d gaps)' % len(GAPS))

# ---------------------------------------------------------------- hearing
h = EV.hear('INVASION! The Ashen Horde attacks Cinderhold! Defend Cinderhold: 5 waves in 20 minutes, the last one led by their warlord.')
eq((h['kind'], h['phase'], h['lang']), ('invasion', 'start', 'en'), 'an invasion start')
eq(EV.facts(h), {'area': 'Cinderhold', 'waves': 5}, 'its area and waves')
h = EV.hear('The Ashen Horde gathers: Thornmere will be invaded in 10 minutes!')
eq(EV.facts(h), {'area': 'Thornmere', 'minutes': 10}, 'a warning: area and minutes')
h = EV.hear('The Ashen Horde and the Rot Brood gather: both will fall on Mirewake in 1 minute!')
eq(EV.facts(h), {'area': 'Mirewake', 'minutes': 1}, 'a clash warning')
h = EV.hear('Wave 2 of 5: 14 ghouls reach Cinderhold!')
eq((h['phase'], EV.facts(h)), ('wave', {'wave': 2, 'waves': 5, 'area': 'Cinderhold'}), 'a wave')
eq(EV.hear('The invasion of Cinderhold was called off.')['phase'], 'cancel', 'a cancel')
eq(EV.facts(EV.hear('The Ashen Horde withdraws from Thornmere.')), {'area': 'Thornmere'}, 'a withdrawal names its area')
eq(EV.hear('A Treasure Goblin appears!')['kind'], 'goblin', 'a goblin')
eq(EV.hear('A Bone Wraith appears!'), None, 'another monster that appears is no event')
eq(EV.hear('A world boss awakens in 10 minute(s)! Portals will open next to the temples.')['kind'], 'worldboss', 'the world boss warning')
eq(EV.facts(EV.hear('A world boss awakens in 10 minute(s)! Portals will open next to the temples.')), {'minutes': 10}, 'its minutes')
eq(EV.hear("The world boss is the players' event: the testers do not enter it.")['phase'], 'refused', 'the portal refusal')
eq(EV.facts(EV.hear('Golden Hour in Thornmere until 20:00: +50% loot from every monster there.')), {'area': 'Thornmere'}, 'golden hour')
eq(EV.hear('[tester-invasion] {"x":1}'), None, 'a helper answer is not an event line')
eq(EV.hear('You gained 120 experience points.'), None, 'an ordinary line')
_pt_start = PT.get(EV.TEMPLATES[2][2])
if _pt_start:
    _line = _pt_start.replace('%s', 'Cinderhold', 3).replace('%d', '5', 1).replace('%d', '20', 1)
    _h = EV.hear(_line, PT)
    eq((_h or {}).get('lang'), 'pt', 'a pt-BR invasion start is heard')
    eq(EV.facts(_h).get('waves'), 5, 'and its facts')
eq(EV.hear('x', {}), None, 'nothing in a word')

# ---------------------------------------------------------------- the rules from the configs
CFG = EV.load_config()
inv = CFG['invasion']
ok(inv['schedule'] and inv['minLevel'] > 0, 'the invasion schedule and level')
A = EV.area_of(CFG, 'Cinderhold')
ok(A and A['x1'] <= A['x2'] and A['y1'] <= A['y2'] and A['level'] > 0, 'an area with its box and level')
eq(EV.area_of(CFG, 'cinderhold'), A, 'by name in any case')
eq(EV.area_of(CFG, 'Nowhere'), None, 'an unknown area')
eq((CFG['worldboss']['interval'], CFG['worldboss']['offset']), (6, 3), 'the world boss hours')
eq(CFG['xmas'], (12, 1, 1, 6), 'the Christmas window (1 Dec to 6 Jan)')
eq(EV.load_config('/nonexistent')['invasion']['areas'], {}, 'no server: no rules, no crash')

# ---------------------------------------------------------------- the schedule in Brasilia time
_row = inv['schedule'][0]
_wd = _row['weekdays'][0]   # Lua weekday (1 = Sunday)
_d = next(d for d in range(1, 8) if (calendar.weekday(2026, 11, d) + 1) % 7 + 1 == _wd)
eq(EV.schedule_problem('invasion', brt(2026, 11, _d, _row['hour'], _row['minute'] + 1), CFG), None, 'a scheduled invasion')
_r = inv['random']
eq(EV.schedule_problem('invasion', brt(2026, 11, 3, _r['hours'][0], 2), CFG), None, 'a surprise one at its hour')
ok(EV.schedule_problem('invasion', brt(2026, 11, 7, _r['hours'][0], 2), CFG), 'no surprise invasion on a Saturday')
ok(EV.schedule_problem('invasion', brt(2026, 11, 3, _r['hours'][0], 40), CFG), 'and none off the full hour')
_bad = EV.schedule_problem('invasion', brt(2026, 11, 3, 4, 7), CFG)
eq(_bad[0], 'an event started outside its schedule', 'an invasion at 04:07 Brasilia')
ok('staff' in _bad[1] and '04:07 Brasilia' in _bad[1], 'the detail names the clock and a staff start')
eq(EV.schedule_problem('worldboss', brt(2026, 11, 3, 9, 1), CFG), None, 'the world boss at 09:01')
ok(EV.schedule_problem('worldboss', brt(2026, 11, 3, 10, 0), CFG), 'the world boss at 10:00 is out of its hours')
eq(EV.schedule_problem('xmas', brt(2026, 12, 1, 0, 2), CFG), None, 'Christmas opens on 1 Dec')
eq(EV.schedule_problem('xmas', brt(2027, 1, 6, 20), CFG), None, 'and is open on 6 Jan')
ok(EV.schedule_problem('xmas', brt(2026, 11, 30, 23, 50), CFG), 'not on 30 Nov at 23:50 Brasilia')
# O923: the Ember Carnival from Easter (Carnival Tuesday = Easter - 47 days), Friday 00:00 to Ash Wednesday 14:00 Brasilia
eq(EV.easter(2027), (3, 28), 'Easter 2027')
eq(EV.easter(2028), (4, 16), 'Easter 2028')
eq(CFG['carnaval'], (-4, 0, 1, 14), 'the carnival window from carnaval_config.lua')
eq(EV.carnaval_range(2027, CFG['carnaval']), (brt(2027, 2, 5, 0), brt(2027, 2, 10, 14)), 'Carnival 2027: 5 to 10 Feb')
eq(EV.carnaval_range(2028, CFG['carnaval']), (brt(2028, 2, 25, 0), brt(2028, 3, 1, 14)), 'Carnival 2028: 25 Feb to 1 Mar')
eq(EV.schedule_problem('carnaval', brt(2027, 2, 5, 0, 1), CFG), None, 'the carnival opens on Friday 00:00')
eq(EV.schedule_problem('carnaval', brt(2027, 2, 10, 13, 59), CFG), None, 'and is open on Ash Wednesday morning')
ok(EV.schedule_problem('carnaval', brt(2027, 2, 10, 14, 5), CFG), 'not after Ash Wednesday 14:00')
ok(EV.schedule_problem('carnaval', brt(2027, 2, 4, 23, 50), CFG), 'not on Thursday night')
eq(EV.hear("The Ember Carnival is the players' event: the testers stay out of it.")['kind'], 'carnaval', 'the carnival refusal heard')
ok(EV.schedule_problem('harvest', brt(2026, 7, 1, 12), CFG), 'the harvest in July')
eq(EV.schedule_problem('storm', brt(2026, 7, 1, 12), CFG), None, 'a world event has no fixed schedule')
eq(EV.local(brt(2026, 11, 30, 23, 50)).tm_hour, 23, 'the Brasilia clock')

# ---------------------------------------------------------------- resets
_t = brt(2026, 11, 25, 12)   # a Wednesday, noon
eq(EV.next_reset(_t, 6, weekly=True) - _t, (4 * 24 + 18) * 3600, 'the next Monday 06:00')
eq(EV.next_reset(_t, 0) - _t, 12 * 3600, 'the next midnight')
eq(EV.next_reset(brt(2026, 11, 30, 5), 6, weekly=True) - brt(2026, 11, 30, 5), 3600, 'Monday 05:00: an hour to the reset')
eq(EV.reset_problem('the weekly chest', (4 * 24 + 18) * 3600 + 60, _t, 6, weekly=True), None, 'a reset on its rule')
eq(EV.reset_problem('the weekly chest', 3 * 86400, _t, 6, weekly=True)[0], 'a weekly reset not at its time', 'a reset a day early')
eq(EV.reset_problem('x', 'soon', _t, 6)[0], 'a weekly reset not at its time', 'a reset that is not a number')
eq(EV.reset_problem('x', None, _t, 6), None, 'no reset in the answer: nothing')

# ---------------------------------------------------------------- deciding
R = random.Random(3)
HUNTER = {'hunter': 0.7, 'social': 0.1, 'explorer': 0.1, 'trader': 0.1}
TRADER = {'hunter': 0.0, 'social': 0.0, 'explorer': 0.0, 'trader': 1.0}
BOT = {'level': 100, 'mix': HUNTER, 'busy': None, 'party': None}
INV = {'kind': 'invasion', 'area_level': 80, 'min_level': 30, 'players': 0, 'closed': False, 'running': True}
for k in EV.PLAYERS_ONLY:
    eq(EV.decide({'kind': k}, BOT, R), ('skip', EV.PLAYERS_ONLY[k]), '%s: the players\' event' % k)
eq(EV.decide({'kind': 'goblin', 'closed': True, 'players': 0}, BOT, random.Random(1))[0], 'join', 'closed mode: the testers\' own goblin')
eq(EV.decide({'kind': 'merchant'}, BOT, R)[0], 'skip', 'the merchant is a shop: not here')
eq(EV.decide(dict(INV, min_level=300), BOT, R)[0], 'skip', 'below the event level')
ok('below the event level' in EV.decide(dict(INV, min_level=300), BOT, R)[1], 'with the reason')
eq(EV.decide(dict(INV, area_level=500), BOT, R)[0], 'skip', 'below the band of the area')
ok('above the band' in EV.decide(dict(INV, area_level=10), BOT, R)[1], 'far above the band')
eq(EV.decide(dict(INV, running=False), BOT, R)[0], 'skip', 'not running')
ok('busy' in EV.decide(INV, dict(BOT, busy='in a group run'), R)[1], 'a bot in a group run is left alone')
eq(EV.decide(dict(INV, players=2), BOT, R)[0], 'back', 'real players at the invasion: the bot steps back')
eq(EV.decide(dict(INV, players=2, closed=True), dict(BOT, party={'leader': False, 'leader_in': True}), R)[0], 'join',
   'closed mode: the bots play on')
eq(EV.decide(INV, dict(BOT, party={'leader': False, 'leader_in': True}), R), ('join', 'its party leader went: it goes with its party'),
   'a member goes with its leader')
eq(EV.decide(INV, dict(BOT, party={'leader': False, 'leader_in': False}), R)[0], 'skip', 'and stays with it')
_j = [EV.decide(INV, BOT, random.Random(i))[0] for i in range(200)]
_t2 = [EV.decide(INV, dict(BOT, mix=TRADER), random.Random(i))[0] for i in range(200)]
ok(_j.count('join') > 120 and _t2.count('join') < 30, 'a hunter mostly goes, a trader seldom (%d / %d)' % (_j.count('join'), _t2.count('join')))
eq(EV.decide(INV, BOT, random.Random(5)), EV.decide(INV, BOT, random.Random(5)), 'seeded: the same decision')
eq(EV.decide({'kind': 'storm', 'in_area': True}, BOT, R)[0], 'join', 'a storm where it hunts')
eq(EV.decide({'kind': 'storm', 'in_area': False}, BOT, R)[0], 'skip', 'a storm elsewhere')
_b = [EV.budget(HUNTER, random.Random(i)) for i in range(50)]
ok(all(EV.BUDGET[0] <= x <= EV.BUDGET[1] for x in _b), 'the budget in its bounds')
ok(sum(EV.budget(HUNTER, random.Random(i)) for i in range(50)) > sum(EV.budget(TRADER, random.Random(i)) for i in range(50)),
   'a hunter stays longer')

# ---------------------------------------------------------------- the invasion watch
W = EV.InvasionWatch(A, CFG, 0.0)
eq(W.see({'running': True, 'wave': 0, 'cancelled': 4}, 0.0), False, 'running')
W.see({'running': True, 'wave': 0, 'cancelled': 4}, 30.0 + EV.WAVE_GRACE + 5)
eq(kinds(W.findings), ['a wave that never spawns'], 'no first wave past its time and the grace')
W = EV.InvasionWatch(A, CFG, 0.0)
W.see({'running': True, 'wave': 1, 'waves': 5, 'alive': 3, 'cancelled': 4}, 10.0)
W.see({'running': True, 'wave': 1, 'waves': 5, 'alive': 3, 'cancelled': 6}, 10.0 + 150 + EV.WAVE_GRACE + 1)
eq(kinds(W.findings), ['a wave that never ends'], 'a wave with invaders past its time')
eq(W.cancelled, 2, 'the hits cancelled at this invasion only')
W.see({'running': True, 'wave': 2, 'waves': 5, 'alive': 3,
       'invader': {'x': A['x2'] + 40, 'y': A['y1'], 'z': A['z'], 'name': 'Ghoul'}}, 200.0)
ok('monsters out of the event area' in kinds(W.findings), 'an invader far outside the area')
_n = len(W.findings)
W.see({'running': True, 'wave': 2, 'waves': 5, 'alive': 3,
       'invader': {'x': A['x2'] + 2, 'y': A['y1'], 'z': A['z'], 'name': 'Ghoul'}}, 201.0)
eq(len(W.findings), _n, 'two tiles past the edge: a step, not a finding')
W.see({'running': True, 'credited': True}, 202.0)
ok('a tester credited at a players\' event' in kinds(W.findings), 'a tester in the book')
eq(W.see({'running': False}, 300.0), True, 'over')
eq((W.ended, sorted(W.seen_waves)), (True, [1, 2]), 'the waves it saw')
eq(W.see(None, 1.0), False, 'no answer: no change')

# ---------------------------------------------------------------- rewards, texts, windows
eq(EV.reward_problems('invasion', []), [], 'no reward to a tester: right')
eq(kinds(EV.reward_problems('invasion', ['a', 'b'])), ['a reward given twice', 'a reward to a tester at a players\' event'], 'two rewards')
eq(EV.reward_problems('goblin', ['a'], players_event=False), [], 'the testers\' own event: one reward is fine')
eq(kinds(EV.text_problems('Wave nil of 5', None)), ['event text with nil / %s / {name}'], 'a nil in the text')
eq(kinds(EV.text_problems('The {name} gathers', None)), ['event text with nil / %s / {name}'], 'a placeholder')
eq(kinds(EV.text_problems('x', {'lang': 'en'}, pt_bot=True)), ['event text without pt-BR'], 'English to a pt-BR bot')
eq(EV.text_problems('fine', {'lang': 'pt'}, pt_bot=True), [], 'a pt-BR line')
eq(EV.chest_problems({'got': 0, 'acts': [{'k': 'rift', 'done': False}]}), [], 'a tester with nothing in the chest')
eq(kinds(EV.chest_problems({'got': 1, 'acts': [{'k': 'rift', 'done': True}]})), ['a tester credited at a players\' event'], 'credited')
eq(EV.board_problems({'key': 'weekly_xp', 'rows': [{'name': 'Ana'}], 'own': None}, 'Tester Aaa'), [], 'a board of players')
eq(kinds(EV.board_problems({'key': 'weekly_xp', 'rows': [{'name': 'Tester Bbb'}], 'own': 3}, 'Tester Aaa')),
   ['a tester listed on a public board'], 'a tester on the board')

# ---------------------------------------------------------------- needs and words
_pend = {'kind': 'invasion', 'at': 1000.0}
ok('event' in EV.needs({'free': True, 'now': 950.0, 'pending': _pend}, {'mix': HUNTER}), 'a heard invasion a minute before its start')
ok('event' not in EV.needs({'free': True, 'now': 500.0, 'pending': _pend}, {'mix': HUNTER}), 'not ten minutes before it')
ok('event' not in EV.needs({'free': True, 'now': 1000.0, 'pending': _pend, 'fight': True}, {}), 'not in a fight')
eq(EV.needs({'free': False, 'pending': _pend}, {}), {}, 'not free: nothing')
ok('weekly' in EV.needs({'free': True, 'now': 10.0, 'since_login': 300.0}, {}), 'the weekly windows after the login')
ok('weekly' not in EV.needs({'free': True, 'now': 100.0, 'since_login': 300.0, 'weekly_at': 50.0}, {}), 'not again soon')
ok(EV.needs({'free': True, 'now': 1000.0, 'pending': _pend}, {'mix': HUNTER})['event'][0] >
   EV.needs({'free': True, 'now': 1000.0, 'pending': _pend}, {'mix': TRADER})['event'][0], 'a hunter wants it more than a trader')
eq(EV.live_words({'kind': 'invasion', 'area': 'Cinderhold', 'wave': 2, 'waves': 5, 'state': 'the fight'}),
   'event: Invasion of Cinderhold, wave 2/5 (the fight)', 'the staff map words')
eq(EV.live_words(None), None, 'nothing played')

# ---------------------------------------------------------------- the report
_st = EV.new_stats()
EV.note_heard(_st, EV.hear('The invasion of Cinderhold was called off.'), 'text', brt(2026, 11, 3, 20), 'Tester Aaa')
EV.note_heard(_st, EV.hear('The invasion of Cinderhold was called off.'), 'toast', brt(2026, 11, 3, 20), 'Tester Bbb')
eq((_st['heard'], _st['heard_by']), ({'invasion': 1}, {'text': 1, 'toast': 1}), 'one event, two bots, two ways')
EV.skip(_st, 'worldboss', 'x')
_lines = EV.report_lines(_st)
eq(_lines[0], '== Events and invasions (O817)', 'the report section')
ok(any('Invasion 1' in x for x in _lines) and any('World boss: x' in x for x in _lines), 'heard and skipped in the report')
eq(EV.report_lines(None), [], 'no numbers: no section')

# ---------------------------------------------------------------- public results leave testers out (item 2)
_inv = src('server/data/scripts/chaos/invasion.lua')
ok('playersNear' in _inv and 'Chaos.isTester' in _inv, 'the invasion size counts no tester and its probe names the real players')
ok('Chaos.isTester(player)' in src('server/data/scripts/chaos/community.lua'), 'the community goal takes no tester points')
ok("players' event: the testers do not enter it" in src('server/data/scripts/chaos/worldboss.lua'), 'the world boss portal turns testers back')
ok('isTesterGuid' in src('server/data/scripts/chaos/leaderboard.lua'), 'the leaderboards skip testers')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

EV.REWARD_WAIT = 0.0
EV.CHALLENGE_CHANCE = 0.0
T.TE.human_pause = lambda rng, lo=0.3, hi=2.0: 0.0


class Args:
    host = '10.0.0.1'
    ops = {'notifications': 79, 'invasion': 251, 'weeklyChest': 117, 'leaderboard': 229, 'lootfilter': 238, 'displayScale': 157}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    checks = False
    keystones = False
    server_dir = os.path.join(HERE, '..')
    events_cfg = CFG
    events_pt = PT


class Conn:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


T.ONLINE.clear()
T.PARTY_BUSY.clear()
res = T.Results(3)


def mk(i, name, level=100):
    b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                    {'rotation': [], 'heal': None})
    b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, (1000, 1000, 7)
    b.persona = dict(T.TE.personality(i), mix=dict(HUNTER))
    b.talk = lambda kind, channel='say', to=None, **kw: SAID.append((b.name, kind, kw.get('what'))) or 'x'
    return b


SAID = []
REQS = {}


async def fake_request(self, opname, action, data, expect, timeout):
    REQS.setdefault(self.bot.name, []).append((opname, action, data))
    f = self.bot.__dict__.get('fake_answers', {}).get((opname, action))
    return f(data) if callable(f) else f


T.KeyIO.request = fake_request
clock = {'stop': False, 'until': time.monotonic() + 60}
TGT = A['target'] or {'x': A['x1'], 'y': A['y1'], 'z': A['z']}


def helper_for(bot, answers):
    async def says(command, kind, wait=4.0):
        bot.said_cmds = getattr(bot, 'said_cmds', []) + [command]
        a = answers.get(command)
        return a() if callable(a) else a
    bot.helper_says = says


# the bots hear the start at a fixed 15:00 Brasilia (inside the random window 12-23 h): the run's own clock would find a start
# outside the schedule after midnight (CI 2026-12-01 00:08)
_event_heard = T.TesterBot.event_heard


def _heard_at_three(self, *a, **k):
    real = time.time
    time.time = lambda: brt(2026, 11, 3, 19, 0)
    try:
        return _event_heard(self, *a, **k)
    finally:
        time.time = real


T.TesterBot.event_heard = _heard_at_three
START = 'INVASION! The Ashen Horde attacks Cinderhold! Defend Cinderhold: 5 waves in 20 minutes, the last one led by their warlord.'
B = mk(1, 'Tester Aaa', max(30, A['level']))
B.on_text(START)
eq((B.events['pending'] or {}).get('kind'), 'invasion', 'a broadcast line: the invasion is pending')
ok('event' in B.event_needs(time.monotonic()), 'and a need')
ok('event' in [B.decide(time.monotonic())[0] for _ in range(30)], 'the act loop picks it')
eq(res.d['events']['heard'], {'invasion': 1}, 'heard once')

PROBES = [{'running': True, 'wave': 1, 'waves': 5, 'alive': 6, 'cancelled': 2, 'area': {'name': 'Cinderhold'}},
          {'running': True, 'wave': 2, 'waves': 5, 'alive': 4, 'cancelled': 5, 'area': {'name': 'Cinderhold'}},
          {'running': False, 'cancelled': 5}]


async def fake_chase(io, r, trace, c):
    eq(c['cmd'], 'invasion', 'the checks\' chase loop on the invasion')
    ok(EV.BUDGET[0] <= c['budget'] <= EV.BUDGET[1], 'within its budget')
    for s in PROBES:
        B.event_ext(238, {'action': 'kill', 'data': {'m': 'Ghoul'}})
        trace['fought'] = 40.0
        if c['look'](s, trace):
            break
    trace['secs'] = 30


T.TX.chase_play = fake_chase
WALKS = []


async def walk_to(args, clk):
    WALKS.append(args)
    return 'foot'
B.walk_to = walk_to
helper_for(B, {'closed': {'on': False}, 'invasion state': lambda: {'running': True, 'phase': 'running', 'players': 0, 'cancelled': 2,
                                                                  'area': {'name': 'Cinderhold', 'level': A['level'], 'inArea': False},
                                                                  'target': TGT, 'wave': 0, 'waves': 5}})
B.rng = lambda: random.Random(1)
eq(asyncio.run(B.do_event(clock)), True, 'an invasion played')
eq(WALKS, ['pos %d %d %d' % (TGT['x'], TGT['y'], TGT.get('z', 7))], 'on foot to the breach point')
st = res.d['events']
eq((st['joined'], st['invasion']['played'], st['invasion']['waves'], st['invasion']['kills']), ({'invasion': 1}, 1, 2, 3),
   'joined, played, two waves, its kills')
eq(st['invasion']['cancelled'], 3, 'its hits cancelled at this invasion (O650)')
eq(st['rewards']['none_due'], 1, 'it ended with no reward to the tester')
eq(st['findings'], {}, 'no finding on a clean run')
eq([k for _, k, _ in SAID], ['event_go', 'event_done'], 'it says it goes and that it is over')
eq((B.events['cur'], B.events['playing'], B.want_back), (None, False, True), 'back to its hunt after')
eq(B.events['decided'], {'invasion': 'join'}, 'the decision is kept for its party')

# a reward line to a tester, and the clean answer once more
C = mk(2, 'Tester Bbb', max(30, A['level']))
C.on_text(START)
C.walk_to = walk_to
helper_for(C, {
    'closed': {'on': False}, 'invasion state': {'running': True, 'players': 0, 'cancelled': 0, 'target': TGT,
                                                'area': {'name': 'Cinderhold', 'level': A['level'], 'inArea': True}}})
C.rng = lambda: random.Random(1)


async def chase_reward(io, r, trace, c):
    trace['fought'] = 40.0
    c['look']({'running': True, 'wave': 1, 'waves': 5, 'cancelled': 2}, trace)
    C.on_text('Invasion reward (rank 1, 40% of the defence): 900 gold to your bank.')
    C.on_text('Invasion reward (rank 1, 40% of the defence): 900 gold to your bank.')
    c['look']({'running': False, 'cancelled': 2}, trace)


T.TX.chase_play = chase_reward
asyncio.run(C.do_event(clock))
_k = set(res.d['events']['findings'])
ok({'a reward to a tester at a players\' event', 'a reward given twice'} <= _k, 'a reward to a tester, twice: findings (%s)' % sorted(_k))

# real players there: the bot steps back
D = mk(3, 'Tester Ccc', max(30, A['level']))
D.on_text(START)
helper_for(D, {'closed': {'on': False}, 'invasion state': {'running': True, 'players': 2, 'area': {'name': 'Cinderhold',
                                                                                                    'level': A['level']}}})
_n = res.d['events']['stepped_back']
eq(asyncio.run(D.do_event(clock)), True, 'decided')
eq(res.d['events']['stepped_back'], _n + 1, 'stepped back for the players, counted')
ok(any('stepped back' in k for k in res.d['events']['skipped']), 'with its reason')

# the world boss: heard and skipped with the server's reason
D.on_text('A world boss awakens in 1 minute(s)! Portals will open next to the temples.')
eq((D.events['pending'] or {}).get('kind'), 'worldboss', 'the world boss warning pending')
D.events['pending']['at'] = 0
asyncio.run(D.do_event(clock))
ok(any(k.startswith('World boss: the world boss is the players') for k in res.d['events']['skipped']), 'skipped: the players\' event')

# a toast and a HUD: heard the same way
E = mk(4, 'Tester Ddd', max(30, A['level']))
E.event_ext(79, {'action': 'invasion', 'message': 'The Ashen Horde gathers: Thornmere will be invaded in 10 minutes!'})
eq((E.events['pending'] or {}).get('area'), 'Thornmere', 'a toast of the notification opcode')
ok(E.events['pending']['at'] > time.monotonic() + 500, 'its start ten minutes ahead')
ok('event' not in E.event_needs(time.monotonic()), 'not yet a need')
E.on_text('The invasion of Thornmere was called off.')
eq(E.events['pending'], None, 'called off: nothing pending')
E.event_ext(251, {'action': 'hud', 'data': {'phase': 'running', 'area': 'Mirewake', 'wave': 2, 'waves': 5}})
eq((E.events['pending'] or {}).get('area'), 'Mirewake', 'the HUD of a running invasion (it logged in during it)')
_by = res.d['events']['heard_by']
ok(_by.get('toast') and _by.get('hud'), 'counted by the way it was heard')
E.on_text('Wave nil of 5: 3 ghouls reach Mirewake!')
E.on_text('The {name} gathers: Thornmere will be invaded in 10 minutes!')
ok('event text with nil / %s / {name}' in res.d['events']['findings'], 'a broken event line')

# no path even from the temple: a finding
F = mk(5, 'Tester Eee', max(30, A['level']))
F.on_text(START)


async def no_path(args, clk):
    return 'no path (blocked)'


async def go_town(clk, why):
    return True
F.walk_to, F.go_town = no_path, go_town
helper_for(F, {'closed': {'on': False}, 'invasion state': {'running': True, 'players': 0, 'target': TGT,
                                                           'area': {'name': 'Cinderhold', 'level': A['level'], 'inArea': False}}})
F.rng = lambda: random.Random(1)
eq(asyncio.run(F.do_event(clock)), False, 'not reachable')
ok('an event announced and not reachable' in res.d['events']['findings'], 'a finding')
eq(res.d['events']['invasion']['unreachable'], 1, 'counted')

# a bot a party check holds: left alone
T.PARTY_BUSY.update(['Tester Eee'])
F.on_text(START)
eq(F.event_needs(time.monotonic()), {}, 'held by a check: no event need')
T.PARTY_BUSY.clear()

# not a walking run: nothing
G = T.TesterBot(9, {'account': 'x', 'password': 'x', 'name': 'Tester Fff', 'level': 100, 'class': 'Ranger'},
                type('AT', (Args,), {'walk': False})(), 1, res, {'rotation': [], 'heal': None})
G.conn, G.alive = Conn(), True
G.on_text(START)
eq(G.events, None, 'a --teleports run hears no event')

# the weekly windows
WK = mk(6, 'Tester Ggg', 100)
_now = time.time()
_chest_ends = EV.next_reset(_now, CFG['resetHour']['chest'], weekly=True) - _now
WK.fake_answers = {('weeklyChest', 'open'): {'action': 'state', 'data': {'got': 1, 'acts': [{'k': 'rift', 'done': True}],
                                                                        'endsIn': _chest_ends}},
                   ('leaderboard', 'get'): {'action': 'board', 'data': {'key': 'weekly_xp', 'rows': [{'name': 'Tester Zed'}],
                                                                       'resetIn': 3600}},
                   ('invasion', 'calendar'): {'action': 'calendar', 'data': {'list': [{'kind': 'invasion', 'at': int(brt(2026, 11, 3, 4, 7))}]}}}
WK.rng = lambda: random.Random(1)
WK.event_of()['login_at'] = time.monotonic() - 400
ok('weekly' in WK.event_needs(time.monotonic()), 'after the login: the weekly windows')
eq(asyncio.run(WK.do_weekly(clock)), True, 'a look at the weekly windows')
eq([r[:2] for r in REQS['Tester Ggg']], [('weeklyChest', 'open'), ('weeklyChest', 'close'), ('leaderboard', 'get'),
                                          ('invasion', 'calendar')], 'the windows a person opens (no season pass: O818)')
_f = res.d['events']['findings']
ok('a tester credited at a players\' event' in _f and 'a tester listed on a public board' in _f, 'the chest and the board findings')
ok('weekly class board' in ((_f.get('a weekly reset not at its time') or {}).get('first') or {}).get('detail', ''),
   'the board resets an hour from now, not on Monday 06:00')
ok('events window' in ((_f.get('an event started outside its schedule') or {}).get('first') or {}).get('detail', ''),
   'an invasion listed at 04:07 Brasilia')
eq(res.d['events']['weekly']['looks'], 1, 'counted')
ok('weekly' not in WK.event_needs(time.monotonic()), 'not again soon')

# the staff map and the report of the run
B.events['cur'] = {'kind': 'invasion', 'area': 'Cinderhold', 'wave': 3, 'waves': 5, 'state': 'the fight'}
_orig = T.BL.decision_view
_src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
ok('event=event' in _src and 'EV.live_words(self.events.get(\'cur\'))' in _src, 'the staff map shows the event')
ok('event=' in open(os.path.join(HERE, 'bot_live.py'), encoding='utf-8').read(), 'bot_live takes the event keyword')
_dv_out = _orig('event', 'heard: an invasion', event='event: Invasion of Cinderhold, wave 3/5 (the fight)')
ok('Invasion of Cinderhold' in str(_dv_out), 'decision_view writes the event')
ok("EV.report_lines(res['events'])" in _src, 'the report has the O817 section')
ok(any(x.startswith('== Events and invasions (O817)') for x in EV.report_lines(res.d['events'])), 'the section of this run')
ok("seasonPass" not in _src[_src.find('async def do_weekly'):_src.find('async def do_weekly') + 6000], 'no season pass here (O818)')

# ---------------------------------------------------------------- O829: the scheduled mini-events
h = EV.hear('Ember Rush in 10 minutes! A swarm of treasure goblins pours into Dragon Scar. Hit them, slay them: the hoard is shared by '
            'your part. Join from its window or walk in.')
eq((h['kind'], h['phase']), ('minievent', 'warn'), 'a mini-event warning')
eq(EV.facts(h), {'sub': 'emberrush', 'minutes': 10}, 'its kind and minutes')
h = EV.hear('Arena Free-for-all has begun! Free-for-all in the Scorched Marches: press Join in the event window, then every kill counts. '
            'No loss on death between the joined.')
eq((h['phase'], EV.facts(h)['sub']), ('start', 'ffa'), 'a mini-event start names its kind')
eq(EV.hear('The Gathering Race is over. Top: Ann (12). Players rewarded: 3.')['phase'], 'end', 'a mini-event end')
eq(EV.hear('The Champion Hunt is skipped: an invasion is running. The next one comes as planned.')['phase'], 'cancel', 'a skipped slot')
eq(EV.hear('Ember Rush reward (rank 1, 60% of the score): 12000 gold to your bank, 1x Orb of Upheaval.')['phase'], 'reward', 'a reward line')
eq(EV.hear("The mini-events are the players': the testers stay out of them.")['phase'], 'refused', 'the refusal')
eq(EV.hear('The Haunted Harvest has begun! Harvest Portals stand next to the temples.')['kind'], 'harvest', 'the harvest is no mini-event')
eq(EV.hear('Golden Hour has begun! x'), None, 'a line of the same form with another name is no mini-event')
eq(EV.hear('The Wolf Den is over.'), None, '"The %s is over." only for the five names')
# pt-BR: the same lines in Portuguese (i18n_strings.lua)
_ptw = PT.get('%s in %d minute%s! %s Join from its window or walk in.')
ok(_ptw, 'the mini-event warning has its pt-BR')
if _ptw:
    _h = EV.hear(_ptw.replace('%s', 'Champion Hunt', 1).replace('%d', '1', 1).replace('%s', '', 1).replace('%s', 'Um campeão.', 1), PT)
    eq(((_h or {}).get('lang'), EV.facts(_h).get('sub'), EV.facts(_h).get('minutes')), ('pt', 'champion', 1), 'a pt-BR warning is heard')
_pte = PT.get('The %s is over. Top: %s. Players rewarded: %d.')
if _pte:
    _h = EV.hear(_pte.replace('%s', 'Ember Rush', 1).replace('%s', 'Ann (10)', 1).replace('%d', '2', 1), PT)
    eq(((_h or {}).get('lang'), (_h or {}).get('phase')), ('pt', 'end'), 'a pt-BR end is heard')
for _t in ('%s has begun! %s', 'The %s is over.', 'The %s was stopped.', "The mini-events are the players': the testers stay out of them.",
           '%s reward (rank %d, %d%% of the score): %d gold to your bank%s%s.'):
    ok(_t in PT, 'pt-BR of the mini-event line: ' + _t)
ok('minievent' in EV.LABELS, 'the mini-event label')
# the schedule: the slots of minievents_config.lua in Brasilia time
mc = CFG['minievent']
eq(len(mc['slots']), 9, 'nine mini-event slots read')
eq((mc['minLevel'], mc['ffaLevel']), (20, 150), 'the levels read')
eq(EV.schedule_problem('minievent', brt(2026, 12, 1, 23, 1), CFG), None, 'a mini-event at 23:01 Brasilia is on time')
eq(EV.schedule_problem('minievent', brt(2026, 12, 2, 0, 0), CFG), None, 'and at 00:00')
ok(EV.schedule_problem('minievent', brt(2026, 12, 2, 3, 30), CFG), 'not at 03:30 (the quiet night)')
ok(EV.schedule_problem('minievent', brt(2026, 12, 1, 23, 20), CFG), 'not 20 minutes late')
eq(EV.schedule_problem('minievent', 0, {}), None, 'no config: no finding')
# deciding: the players' outside closed mode, by level and personality inside it
MBOT = {'level': 300, 'mix': HUNTER, 'busy': None, 'party': None}
eq(EV.decide({'kind': 'minievent', 'sub': 'champion', 'closed': False}, MBOT, R), ('skip', EV.MINI_PLAYERS), 'the players\' outside closed mode')
eq(EV.decide({'kind': 'minievent', 'sub': 'surge', 'closed': True}, MBOT, R)[0], 'skip', 'the surge needs no joining')
eq(EV.decide({'kind': 'minievent', 'sub': None, 'closed': True}, MBOT, R)[0], 'skip', 'no kind: skip')
eq(EV.decide({'kind': 'minievent', 'sub': 'ffa', 'closed': True, 'min_level': 150}, dict(MBOT, level=100), R)[1],
   'below the event level (100 < 150)', 'the free-for-all needs its level')
eq(EV.decide({'kind': 'minievent', 'sub': 'champion', 'closed': True}, dict(MBOT, busy='a dungeon run'), R)[0], 'skip', 'busy: skip')
eq(EV.decide({'kind': 'minievent', 'sub': 'gathering', 'closed': True}, dict(MBOT, party={'leader': False, 'leader_in': True}), R)[0],
   'join', 'with its party leader')


def _share(mix, sub, n=400):
    r = random.Random(11)
    return sum(EV.decide({'kind': 'minievent', 'sub': sub, 'closed': True}, dict(MBOT, mix=mix), r)[0] == 'join' for _ in range(n)) / n


ok(_share(HUNTER, 'champion') > 0.5, 'a hunter takes the Champion Hunt (%.2f)' % _share(HUNTER, 'champion'))
ok(_share(TRADER, 'champion') < 0.2, 'a trader seldom does (%.2f)' % _share(TRADER, 'champion'))
ok(_share(TRADER, 'gathering') > 0.6, 'a trader takes the Gathering Race (%.2f)' % _share(TRADER, 'gathering'))
ok(_share(HUNTER, 'gathering') < _share(TRADER, 'gathering'), 'a hunter less than a trader')
ok(_share(HUNTER, 'ffa') > _share(TRADER, 'ffa'), 'the free-for-all pulls a hunter more than a trader')
_d1 = [EV.decide({'kind': 'minievent', 'sub': 'emberrush', 'closed': True}, MBOT, random.Random(5)) for _ in range(3)]
eq(len(set(_d1)), 1, 'seeded: the same decision')
ok("info['closed'] = await self.event_closed()" in _src and "'minievent'" in _src[_src.find('async def do_event'):_src.find('async def event_invasion')]
   and "'action': 'minijoin'" in _src, 'testers.py asks the closed switch and joins by the HUD opcode')

for f in FAILS:
    print('FAIL ' + f)
print('tester_events_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
