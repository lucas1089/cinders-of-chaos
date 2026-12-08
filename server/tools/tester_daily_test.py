#!/usr/bin/env python3
"""Tests of tester_daily.py (O818, server/README.md "Bots use the season pass and the daily rewards (O818)"): the config readers on the real
season pass, daily and bounty files, the pt-BR of the texts it reads, Brasilia time (day key, midnight, Monday, the bounty roll), the daily
window against the bot's own memory (streak kept, reset early, not reset after a missed day, grace, a claim offered again), the claim and a
second claim, the season pass state against the config (tier, challenges, resets, caps, texts), two states of one bot (backwards, a
challenge without its XP, its own kills not counted), claimAll and a premium claim without the premium track, the bounty board (roll, kills
not counted, the pick), the tasks it chases and their bonus, the needs and the report; the tester guard of daily.lua; then the wiring in
testers.py on fake bots: a look with a claim, the pass, the board and a contract, the book in the state folder, a second look with the
second claim, the decision, the staff map and the report.

Run: python3 -I server/tools/tester_daily_test.py (standard library only; no server)."""
import asyncio
import datetime
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_daily as DLY  # noqa: E402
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


def ts_of(y, mo, d, h=0, mi=0):
    """a Unix time of a Brasilia wall clock"""
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=datetime.timezone(datetime.timedelta(hours=-3))).timestamp())


# ---------------------------------------------------------------- the configs
PASS = DLY.load_pass()
ok(PASS and PASS['tierXp'] == {'base': 1000, 'step': 25} and PASS['maxTier'] == 50, 'seasonpass_config.lua: tierXp and maxTier')
eq((PASS['dailyXp'], PASS['weeklyXp'], PASS['minLevel']), (250, 1200, 10), 'challenge XP and the level of the window')
eq(PASS['challenges']['d_kill300'], {'stat': 'kill', 'target': 300, 'text': 'Slay 300 monsters', 'kind': 'daily'}, 'a daily challenge')
eq(PASS['challenges']['w_rift8']['stat'], 'rift8', 'a weekly challenge')
DAILY = DLY.load_daily()
eq((DAILY['graceMax'], DAILY['graceMaxMissed'], len(DAILY['rewards'])), (2, 1, 7), 'daily_config.lua and the seven rewards of Chaos.daily')
eq(DAILY['rewards'][0], {'itemId': 29856, 'count': 1}, 'day 1 reward (the reward wall, O929)')
eq(DLY.load_bounty(), {'rollHour': 6, 'maxActive': 3}, 'bounty_config.lua')
eq(DLY.missing_pt(pass_cfg=PASS), [], 'every text it reads and every challenge text has pt-BR')
_save = dict(DLY._CACHE)
DLY._CACHE[('pt', 'X')] = {'Slay 300 monsters': 'Mate 300 monstros'}
eq(kinds(DLY.missing_pt('X', PASS)), ['a text without pt-BR'], 'a text without pt-BR is a finding')
DLY._CACHE.clear()
DLY._CACHE.update(_save)
for k in ('d_kill300', 'd_rift1', 'w_rift8', 'w_goblin1', 'd_bounty2'):
    eq(DLY._stat_of(k), PASS['challenges'][k]['stat'], 'the stat of %s from its key' % k)

# ---------------------------------------------------------------- Brasilia time
T0 = ts_of(2026, 11, 30, 23, 0)   # a Monday, 23:00 in Brasilia (02:00 UTC of Tuesday)
eq(DLY.day_key(T0), 20261130, 'the day key is the Brasilia date, not the UTC one')
eq(DLY.to_midnight(T0), 3600, 'an hour to midnight')
eq(DLY.to_monday(T0), 3600 + 6 * 86400, 'the weekly reset: next Monday 00:00')
eq(DLY.to_roll(T0, 6), 7 * 3600, 'the bounty roll at 06:00')
eq(DLY.to_roll(ts_of(2026, 12, 1, 5, 0), 6), 3600, 'an hour to the roll')
eq(DLY.day_gap(20261130, 20261202), 2, 'days between two keys')
eq(DLY.reset_problems('x', 3600 + 60, 3600), [], 'a minute off: fine')
eq(kinds(DLY.reset_problems('x', 3600 + 3 * 3600, 3600)), ['a reset at the wrong time'], 'three hours off (UTC midnight): a finding')

# ---------------------------------------------------------------- texts
eq(DLY.match_text(['Daily reward (day 3, streak 10): 50x platinum coin.'], 'daily_paid'), [('en', ('3', '10', '50', 'platinum coin'))], 'the reward text read')
PT = DLY.pt_map()
_pt_paid = PT[DLY.TEXTS['daily_paid']]
_ptext = _pt_paid.replace('%d', '3', 1).replace('%d', '10', 1).replace('%d', '50', 1).replace('%s', 'moeda', 1)
eq([x[0] for x in DLY.match_text([_ptext], 'daily_paid', PT)], ['pt'], 'and its pt-BR')
eq(kinds(DLY.text_problems(['You got nil coins'], False, None, ())), ['a text with a template left in it'], 'nil in a text')
eq(kinds(DLY.text_problems(['Daily reward (day 3, streak 10): 50x platinum coin.'], True, PT, ('daily_paid',))), ['a pt-BR text shown in English'],
   'the English reward text to a pt-BR bot')

# ---------------------------------------------------------------- the daily window
eq([DLY.claim_value(s) for s in range(1, 8)], [6, 7, 1, 2, 3, 4, 5], "the claim value is the client's map of the slot")
eq([DLY.slot_of(s) for s in (1, 7, 8, 15)], [1, 7, 1, 1], 'the slot follows the streak')


def win(streak, taken=0, broken=0, grace=0, use=0, next_in=3600, day=None):
    nxt = streak if taken else streak + 1
    return {'Day': (day if day is not None else DLY.slot_of(nxt)) - 2, 'TakenReward': taken, 'Streak': streak, 'Broken': broken, 'Grace': grace,
            'GraceUse': use, 'NextIn': next_in, 'DAILY_REWARDS': [{'ClientID': 1, 'Count': r['count']} for r in DAILY['rewards']]}


V = DLY.window_view(win(4))
eq((V['slot'], V['next'], V['taken']), (5, 5, False), 'streak 4, not taken: day 5 is next')
eq(DLY.window_view({'x': 1}), None, 'no Day: no window')
TODAY = 20261130
eq(DLY.window_problems(V, {'last': 20261129, 'streak': 4}, TODAY, T0, DAILY), [], 'claimed yesterday at 4, the window offers day 5: fine')
eq(kinds(DLY.window_problems(DLY.window_view(win(4, next_in=3600 + 10800)), {}, TODAY, T0, DAILY)), ['a reset at the wrong time'],
   'NextIn to UTC midnight: a finding')
eq(kinds(DLY.window_problems(DLY.window_view(win(4, day=2)), {'last': 20261129, 'streak': 4, 'wall': 4}, TODAY, T0, DAILY)),
   ['a reward wall day out of order'], 'wall day 4 yesterday, day 2 shown')
# the reward wall (O929): its own count, back to day 1 on any missed day (a grace charge too)
eq(DLY.window_problems(DLY.window_view(win(11, day=5)), {'last': 20261129, 'streak': 11, 'wall': 4}, TODAY, T0, DAILY), [],
   'wall day 4 yesterday at streak 11: day 5 today')
eq(DLY.window_problems(DLY.window_view(win(9, day=1)), {'last': 20261129, 'streak': 9, 'wall': 7}, TODAY, T0, DAILY), [], 'day 1 after day 7')
eq(DLY.window_problems(DLY.window_view(win(7, use=1, day=1)), {'last': 20261128, 'streak': 7, 'wall': 7}, TODAY, T0, DAILY), [],
   'a missed day with a charge: the streak goes on, the wall is on day 1')
eq(kinds(DLY.window_problems(DLY.window_view(win(7, use=1, day=4)), {'last': 20261128, 'streak': 7, 'wall': 3}, TODAY, T0, DAILY)),
   ['a reward wall day out of order'], 'a missed day: the wall must start again')
eq(kinds(DLY.window_problems(DLY.window_view(win(0, broken=1, day=3)), {}, TODAY, T0, DAILY)), ['a reward wall day out of order'],
   'a broken streak shows day 1')
eq(DLY.window_problems(DLY.window_view(win(4, day=2)), {}, TODAY, T0, DAILY), [], 'no memory of the wall: no check')
eq(DLY.wall_expected({'taken': True, 'broken': False, 'streak': 5}, {'last': TODAY, 'streak': 5, 'wall': 6}, 0), 6, 'taken today: the same day')
eq(kinds(DLY.window_problems(DLY.window_view(win(0, broken=1)), {'last': 20261129, 'streak': 4}, TODAY, T0, DAILY)), ['a streak reset early'],
   'claimed yesterday, the window says broken')
eq(kinds(DLY.window_problems(DLY.window_view(win(4)), {'last': 20261126, 'streak': 4}, TODAY, T0, DAILY)), ['a streak not reset after a missed day'],
   'three days missed, no grace, the streak kept')
eq(DLY.window_problems(DLY.window_view(win(0, broken=1)), {'last': 20261126, 'streak': 4}, TODAY, T0, DAILY), [], 'three days missed: broken is right')
eq(DLY.window_problems(DLY.window_view(win(7, grace=0, use=1)), {'last': 20261128, 'streak': 7}, TODAY, T0, DAILY), [], 'one day missed, a charge used')
eq(kinds(DLY.window_problems(DLY.window_view(win(0, broken=1, grace=1)), {'last': 20261128, 'streak': 7}, TODAY, T0, DAILY)), ['a streak reset early'],
   'one day missed with a charge: broken is early')
eq(kinds(DLY.window_problems(DLY.window_view(win(4)), {'last': TODAY, 'streak': 5}, TODAY, T0, DAILY)), ['a claim given twice'],
   'claimed today, the window offers the day again')

# the claim
B, A_ = DLY.window_view(win(4)), DLY.window_view(win(5, taken=1))
eq(DLY.claim_problems(B, A_, ['Daily reward (day 5, streak 5): 2x Orb of Fate.'], DAILY), ([], True), 'day 5 paid as shown')
eq(kinds(DLY.claim_problems(B, DLY.window_view(win(4)), [], DAILY)[0]), ['a claim refused when due'], 'still open after the claim')
eq(DLY.claim_problems(B, DLY.window_view(win(4)), [DLY.TEXTS['daily_room']], DAILY), ([], False), 'no room: the server said so')
eq(kinds(DLY.claim_problems(B, DLY.window_view(win(1, taken=1)), [], DAILY)[0]), ['a streak different after a claim'], 'streak 1 after 4')
eq(kinds(DLY.claim_problems(B, A_, ['Daily reward (day 5, streak 5): 3x Orb of Fate.'], DAILY)[0]), ['a reward shown different from given'],
   '3 given, 2 in the config and the window')
eq(kinds(DLY.claim_problems(B, A_, ['Daily reward (day 2, streak 5): 2x Orb of Fate.'], DAILY)[0]), ['a reward shown different from given'],
   'another day in the text')
eq(kinds(DLY.claim_problems(B, A_, ['Daily reward (day 5, streak 5): 2x Orb of Fate.'], DAILY, True, PT)[0]), ['a pt-BR text shown in English'],
   'English to a pt-BR bot')
eq(DLY.claim_problems(B, None, [], DAILY)[1], False, 'no window after the claim: not paid')
eq(DLY.book_after_claim({'claims': 2}, TODAY, 5), {'last': TODAY, 'streak': 5, 'claims': 3}, 'the book after a claim')
eq(DLY.book_after_claim({'claims': 2}, TODAY, 5, 3)['wall'], 3, 'the book keeps the wall day')
eq(DLY.twice_problems(["Your account already collected today's daily reward."]), [], 'a second claim refused')
eq(kinds(DLY.twice_problems(['Daily reward (day 5, streak 5): 2x Orb of Fate.'])), ['a claim given twice'], 'a second claim paid')

# ---------------------------------------------------------------- the season pass
eq([DLY.tier_of(PASS, x) for x in (0, 999, 1000, 2024, 2025, 10 ** 9)], [(0, 0, 1000), (0, 999, 1000), (1, 0, 1025), (1, 1024, 1025), (2, 0, 1050), (50, 0, 0)],
   'tiers as seasonpass_core.lua P.tierOf')
eq(DLY.xp_for_tier(PASS, 50), 80625, '50 tiers = 80 625 pass XP (the config comment)')


def pstate(xp=1500, claimed_free='00' + '0' * 48, claimed_prem='0' * 50, premium=False, kill=10, done=False, exp=3, reset=3600, week=3600 + 6 * 86400):
    t, into, need = DLY.tier_of(PASS, xp)
    return {'season': {'id': 1, 'status': 'active'}, 'tier': t, 'into': into, 'need': need, 'maxTier': 50, 'xp': xp, 'premium': premium,
            'claimed': [claimed_free, claimed_prem],
            'daily': {'resetIn': reset, 'list': [{'key': 'd_kill300', 'text': 'Slay 300 monsters', 'target': 300, 'progress': kill, 'done': done, 'xp': 250},
                                                 {'key': 'd_exp30', 'text': 'Gain 30% of a level', 'target': 30, 'progress': exp, 'done': False, 'xp': 250}]},
            'weekly': {'resetIn': week, 'list': [{'key': 'w_rift8', 'text': PASS['challenges']['w_rift8']['text'], 'target': PASS['challenges']['w_rift8']['target'], 'progress': 0, 'done': False, 'xp': 1200}]},
            'sources': [{'key': 'exp', 'today': 10, 'cap': 300}]}


PS = pstate()
eq(DLY.pass_problems(PS, PASS, T0), [], 'a state as the config says')
_bad = dict(PS, tier=3)
eq(kinds(DLY.pass_problems(_bad, PASS, T0)), ['pass experience different from the config'], 'tier 3 for 1500 pass XP')
_bad = pstate()
_bad['daily']['list'][0]['xp'] = 100
eq(kinds(DLY.pass_problems(_bad, PASS, T0)), ['pass experience different from the config'], 'a daily challenge worth 100')
_bad = pstate()
_bad['daily']['list'][0]['target'] = 30
eq(kinds(DLY.pass_problems(_bad, PASS, T0)), ['a reward shown different from given'], 'a target other than the config')
_bad = pstate()
_bad['daily']['list'][1]['text'] = 'Gain {n}% of a level'
ok('a text with a template left in it' in kinds(DLY.pass_problems(_bad, PASS, T0)), 'a template in a challenge text')
eq(kinds(DLY.pass_problems(pstate(reset=3600 + 10800), PASS, T0)), ['a reset at the wrong time'], 'the daily challenges reset at UTC midnight')
eq(kinds(DLY.pass_problems(pstate(week=3600), PASS, T0)), ['a reset at the wrong time'], 'the weekly ones reset tonight')
_bad = pstate()
_bad['sources'][0]['today'] = 400
eq(kinds(DLY.pass_problems(_bad, PASS, T0)), ['pass experience different from the config'], 'a source over its cap')
eq(kinds(DLY.pass_problems(PS, PASS, T0, True, {'Slay 300 monsters': 'x'})), ['a text without pt-BR'], 'a challenge text without pt-BR to a pt-BR bot')
eq(DLY.pass_problems({'season': {}}, PASS, T0), [], 'no season: nothing')
eq((DLY.claimable(PS, 0), DLY.claimable(PS, 1)), ([1], [1]), 'tier 1 reached: open on both tracks')

# two states
eq(DLY.progress_problems(pstate(kill=10), pstate(xp=1600, kill=40), PASS, {'kills': 30, 'age': 60}, 0), [], 'its 30 kills counted')
eq(kinds(DLY.progress_problems(pstate(kill=10), pstate(kill=12), PASS, {'kills': 30, 'age': 60}, 0)), ['a task done but not counted'],
   '30 own kills, 2 counted')
eq(DLY.progress_problems(pstate(kill=10), pstate(kill=12), PASS, {'kills': 30, 'age': 5}, 0), [], 'not before the grace')
eq(kinds(DLY.progress_problems(pstate(xp=1600), pstate(xp=1500), PASS, {}, 0)), ['progress going backwards'], 'pass XP down')
eq(kinds(DLY.progress_problems(pstate(kill=290), pstate(xp=1600, kill=300, done=True), PASS, {'kills': 10, 'age': 60}, 0)),
   ['pass experience different from the config'], 'a challenge done and 100 pass XP, not 250')
eq(DLY.progress_problems(pstate(kill=290), pstate(xp=1750, kill=300, done=True), PASS, {'kills': 10, 'age': 60}, 0), [], 'done with its 250')

# claims
ROWS = DLY.tier_rows([{'rows': [{'tier': 1, 'free': {'text': '20 platinum coins'}, 'premium': {'text': 'Title: Ashborn'}}], 'last': 1, 'total': 50}])
eq(ROWS, {1: {'free': '20 platinum coins', 'premium': 'Title: Ashborn'}}, 'the tier rows')
AFTER = pstate(claimed_free='1' + '0' * 49)
eq(DLY.pass_claim_problems(PS, AFTER, ['Season pass: claimed 1 reward: 20 platinum coins.'], ROWS), ([], [1]), 'tier 1 claimed as shown')
eq(kinds(DLY.pass_claim_problems(PS, PS, [], ROWS)[0]), ['a claim refused when due'], 'claimAll left tier 1 open')
eq(DLY.pass_claim_problems(PS, PS, ['You do not have enough room or capacity for 20 platinum coins.'], ROWS)[0], [], 'no room: no finding')
eq(kinds(DLY.pass_claim_problems(PS, AFTER, ['Season pass: claimed 1 reward: 2 platinum coins.'], ROWS)[0]), ['a reward shown different from given'],
   'another reward in the claim text')
eq(DLY.pass_claim_problems(PS, AFTER, [], ROWS, track=1), ([], []), 'no premium: the premium track stays open, no finding')
eq(DLY.premium_probe_problems(PS, pstate(), 1), [], 'a premium claim without the track: refused')
eq(kinds(DLY.premium_probe_problems(PS, pstate(claimed_prem='1' + '0' * 49), 1)), ['a premium reward claimable without the premium track'], 'given')
eq(DLY.premium_probe_problems(dict(PS, premium=True), pstate(claimed_prem='1' + '0' * 49), 1), [], 'an owner of the track: no probe')

# ---------------------------------------------------------------- the bounty board
BOARD = {'day': 20261130, 'nextIn': 7 * 3600, 'active': 0, 'maxActive': 3, 'bands': [
    {'own': True, 'contracts': [{'key': 'b1', 'type': 'hunt', 'name': 'Ghoul', 'count': 40, 'state': 'open', 'progress': 0},
                                {'key': 'b2', 'type': 'elite', 'name': 'Ghoul', 'count': 5, 'state': 'open', 'progress': 0},
                                {'key': 'b3', 'type': 'hunt', 'name': 'Dragon', 'count': 30, 'state': 'open', 'progress': 0}]},
    {'own': False, 'contracts': [{'key': 'c1', 'type': 'hunt', 'name': 'Rat', 'count': 50, 'state': 'open'}]}]}
eq(DLY.bounty_problems(BOARD, {}, 0, T0, 6), [], 'the roll at 06:00 Brasilia')
eq(kinds(DLY.bounty_problems(dict(BOARD, nextIn=4 * 3600), {}, 0, T0, 6)), ['a reset at the wrong time'], 'the roll three hours early')
_b = {'bands': [{'own': True, 'contracts': [dict(BOARD['bands'][0]['contracts'][0], state='active', progress=3)]}], 'nextIn': 7 * 3600}
_w = {'b1': {'name': 'ghoul', 'kills': 12, 'at': 0}}
eq(kinds(DLY.bounty_problems(_b, _w, 60, T0, 6)), ['a task done but not counted'], '12 own kills, 3 on the board')
eq(DLY.bounty_problems(_b, _w, 60, T0, 6), [], 'once')
_w = {'b1': {'name': 'ghoul', 'kills': 4, 'at': 0}}
eq(DLY.bounty_problems(_b, _w, 60, T0, 6), [], 'one kill behind: within the slack')
rng = random.Random(1)
eq(DLY.pick_bounty(BOARD, {'ghoul'}, {'main': 'trader'}, 100, random.Random(0))['key'], 'b1', 'a hunt contract of a monster it kills, in its band')
eq(DLY.pick_bounty(BOARD, {'rat'}, {'main': 'hunter'}, 100, rng), None, 'a monster of another band: none')
eq(DLY.pick_bounty(BOARD, set(), {'main': 'hunter'}, 100, rng), None, 'nothing it kills: none')
eq(DLY.pick_bounty(dict(BOARD, active=3), {'ghoul'}, {'main': 'hunter'}, 100, rng), None, 'the board is full: none')
ok(DLY.pick_bounty(BOARD, {'ghoul'}, {'main': 'hunter'}, 100, random.Random(5))['key'] in ('b1', 'b2'), 'a hunter may take the elite one')

# ---------------------------------------------------------------- the tasks
TASKS = DLY.pick_tasks(PS, {'main': 'hunter'}, 100, random.Random(3), cfg=PASS)
eq(sorted(t[0] for t in TASKS), ['d_exp30', 'd_kill300', 'w_rift8'], 'the open challenges it can do')
ok(all(t[2] in ('hunt', 'grouprun') for t in TASKS), 'each with the need that moves it')
eq([t[0] for t in DLY.pick_tasks(PS, {'main': 'hunter'}, 30, random.Random(3), cfg=PASS)].count('w_rift8'), 0, 'no rift task below level 50')
eq(DLY.pick_tasks(pstate(done=True), {'main': 'trader'}, 30, random.Random(3), cfg=PASS)[0][0], 'd_exp30', 'a done one is not chased')
eq(DLY.pick_tasks(None, {}, 100, rng), [], 'no pass: no task')
_sc = {'hunt': (40.0, 'at its hunt')}
DLY.task_boost(_sc, [('d_kill300', 'Slay 300 monsters', 'hunt', 10, 300)])
eq(_sc['hunt'][0], 40.0 + DLY.TASK_BONUS, 'the task adds to the hunt')
ok('Slay 300 monsters' in _sc['hunt'][1], 'its why names the task')
eq(DLY.task_words([('d_kill300', 'Slay 300 monsters', 'hunt', 10, 300)]), 'task Slay 300 monsters (10/300, by hunt)', 'the task in words')
eq(DLY.task_words([]), None, 'no task: no words')

# ---------------------------------------------------------------- when
eq(DLY.needs({'free': True, 'since_login': 5, 'now': 5, 'now_ts': T0}), {}, 'right after the login: not yet (the login windows first)')
eq(list(DLY.needs({'free': True, 'since_login': 30, 'now': 30, 'now_ts': T0})), ['daily'], 'then a look')
eq(DLY.needs({'free': False, 'since_login': 30}), {}, 'held: no look')
eq(DLY.needs({'free': True, 'fight': True, 'since_login': 30}), {}, 'in a fight: no look')
_new = DLY.needs({'free': True, 'now': 100, 'look_at': 90, 'look_day': 20261130, 'now_ts': T0 + 7200})
ok(_new.get('daily') and 'new day' in _new['daily'][1], 'after Brasilia midnight: the new day is a need at once')
eq(DLY.needs({'free': True, 'now': 100, 'look_at': 90, 'look_day': 20261130, 'now_ts': T0}), {}, 'the same day, just looked: none')
ok(DLY.needs({'free': True, 'now': 5000, 'look_at': 90, 'look_day': 20261130, 'now_ts': T0}).get('daily'), 'a look now and then')
ok(all(k in SOC.LINES for k in DLY.LINES), 'its lines are in the talk of O804')

# ---------------------------------------------------------------- the report
_st = DLY.new_stats()
_st['bots'], _st['daily']['claims'], _st['daily']['streaks'] = 2, 2, {'5': 1, '1': 1}
DLY.count(_st['tasks']['chased'], 'd_kill300')
_lines = DLY.report_lines(_st)
eq(_lines[0], '== Season pass and daily rewards (O818)', 'the report section')
ok(any('claims 2' in x and '1 1, 5 1' in x for x in _lines) and any('d_kill300 1' in x for x in _lines), 'claims, streaks and tasks in the report')
eq(DLY.report_lines(None), [], 'no numbers: no section')

# ---------------------------------------------------------------- public lists: a tester's title milestone is announced to nobody
_daily_lua = open(os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'daily.lua'), encoding='utf-8').read()
ok('not (Chaos.isTester and Chaos.isTester(player))' in _daily_lua, 'daily.lua: no broadcast of a tester (server/tests/daily_test.lua runs it)')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

T.TE.human_pause = lambda rng, lo=0.3, hi=2.0: 0.0
STATE_DIR = tempfile.mkdtemp(prefix='o818_')


class Args:
    host = '10.0.0.1'
    ops = {'daily': 207, 'seasonPass': 227, 'bounty': 223, 'lootfilter': 238, 'displayScale': 157, 'achievements': 250, 'bestiary': 253}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    checks = False
    keystones = False
    server_dir = os.path.join(HERE, '..')
    ach_defs = {}
    state = STATE_DIR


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
res = T.Results(2)


def mk(i, name, level=100):
    b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                    {'rotation': [], 'heal': None})
    b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, (1000, 1000, 7)
    return b


REQS = {}


async def fake_request(self, opname, action, data, expect, timeout):
    REQS.setdefault(self.bot.name, []).append((opname, action, data))
    f = self.bot.__dict__.get('fake_answers', {}).get((opname, action))
    return f(data) if callable(f) else f


T.KeyIO.request = fake_request
clock = {'stop': False, 'until': time.monotonic() + 60}


class Server:
    """the windows of one account as the server answers them"""

    def __init__(self, bot):
        self.bot, self.streak, self.taken, self.xp, self.claimed = bot, 4, False, 1500, ['0' * 50, '0' * 50]
        self.paid = 0
        self.board = {'day': 20261130, 'nextIn': DLY.to_roll(time.time(), 6), 'active': 0, 'maxActive': 3, 'bands': [
            {'own': True, 'contracts': [{'key': 'b1', 'type': 'hunt', 'name': 'Ghoul', 'count': 40, 'state': 'open', 'progress': 0}]}]}

    def say(self, text):
        self.bot.recent.append(text)
        self.bot.recent_n += 1

    def window(self):
        nxt = self.streak if self.taken else self.streak + 1
        return {'action': 'OpenDailyWindow', 'data': {'Day': DLY.slot_of(nxt) - 2, 'TakenReward': 1 if self.taken else 0, 'Streak': self.streak,
                                                      'Broken': 0, 'Grace': 0, 'GraceUse': 0, 'NextIn': DLY.to_midnight(time.time()),
                                                      'DAILY_REWARDS': [{'ClientID': 1, 'Count': r['count']} for r in DAILY['rewards']]}}

    def calim(self, v):
        if self.taken:
            self.say("Your account already collected today's daily reward.")
            return self.window()
        self.taken, self.streak = True, self.streak + 1
        slot = DLY.slot_of(self.streak)
        self.paid += 1
        self.say('Daily reward (day %d, streak %d): %dx item.' % (slot, self.streak, DAILY['rewards'][slot - 1]['count']))
        return self.window()

    def state(self):
        t, into, need = DLY.tier_of(PASS, self.xp)
        return {'action': 'state', 'data': {
            'season': {'id': 1, 'status': 'active'}, 'tier': t, 'into': into, 'need': need, 'maxTier': 50, 'xp': self.xp, 'premium': False,
            'claimed': list(self.claimed),
            'daily': {'resetIn': DLY.to_midnight(time.time()), 'list': [{'key': 'd_kill300', 'text': 'Slay 300 monsters', 'target': 300, 'progress': 10,
                                                                         'done': False, 'xp': 250}]},
            'weekly': {'resetIn': DLY.to_monday(time.time()), 'list': []}, 'sources': []}}

    def tiers(self, d):
        self.bot.daily_ext(227, {'action': 'tiers', 'data': {'season': 1, 'first': 1, 'last': 50, 'total': 50,
                                                             'rows': [{'tier': 1, 'free': {'text': '20 platinum coins'}, 'premium': {'text': 'Title: Ashborn'}}]}})

    def claim_all(self, d):
        self.claimed[0] = '1' + self.claimed[0][1:]
        self.say('Season pass: claimed 1 reward: 20 platinum coins.')
        return self.state()

    def accept(self, d):
        c = self.board['bands'][0]['contracts'][0]
        c['state'] = 'active'
        self.board['active'] = 1
        return {'action': 'board', 'data': self.board}

    def answers(self):
        return {('daily', 'open'): lambda d: self.window(), ('daily', 'calim'): self.calim, ('daily', 'closed'): None,
                ('seasonPass', 'open'): lambda d: self.state(), ('seasonPass', 'tiers'): self.tiers, ('seasonPass', 'claimAll'): self.claim_all,
                ('seasonPass', 'claim'): lambda d: self.state(), ('bounty', 'open'): lambda d: {'action': 'board', 'data': self.board},
                ('bounty', 'accept'): self.accept}


A = mk(1, 'Tester Ddd', 100)
ok(A.codex_free(), 'a walking bot opens its windows')
SRV = Server(A)
A.fake_answers = SRV.answers()


async def helper_says(command, kind, wait=4.0):
    return {'today': DLY.day_key(time.time()), 'taken': SRV.taken}
A.helper_says = helper_says
A.talker_of().lang = 'en'
A.rng = lambda: random.Random(4)
A.persona = {'main': 'hunter', 'mix': {'hunter': 0.4, 'explorer': 0.2, 'trader': 0.2, 'social': 0.2}}
A.daily_of()['login_at'] = time.monotonic() - 200
ok('daily' in A.daily_needs(time.monotonic()), 'after the login: the daily look is a need')
A.hunt_since = time.monotonic()   # at its hunt: no walk back outweighs it
ok('daily' in [A.decide(time.monotonic())[0] for _ in range(40)], 'the act loop picks it')
A.hunt_since = None
A.daily['look_at'] = None
# its own kills at the hunt (the loot filter's `kill`): the bounty of that monster can be done
A.daily_ext(238, {'action': 'kill', 'data': {'k': 1, 'm': 'Ghoul', 'items': []}})
eq(asyncio.run(A.do_daily(clock)), True, 'a daily look')
_r = [r[:2] for r in REQS['Tester Ddd']]
eq(_r[:3], [('daily', 'open'), ('daily', 'calim'), ('daily', 'closed')], 'the window opened, the day claimed, the window closed')
ok(('daily', 'calim', DLY.claim_value(5)) in REQS['Tester Ddd'], 'the claim sends the value of day 5 as the window would')
ok(_r.index(('seasonPass', 'claimAll')) > _r.index(('seasonPass', 'tiers')), 'the tier rows, then claimAll')
ok(('seasonPass', 'claim', {'tier': 1, 'track': 1}) in REQS['Tester Ddd'], 'one premium claim without the track (it must be refused)')
ok(('bounty', 'accept', {'key': 'b1'}) in REQS['Tester Ddd'], 'the bounty of a monster it kills')
st = res.d['daily']
eq((st['bots'], st['daily']['claims'], st['daily']['streak_max'], st['pass']['tiers_claimed'], st['pass']['premium_probes'],
    st['tasks']['bounties_taken']), (1, 1, 5, 1, 1, 1), 'counted')
eq(st['findings'], {}, 'nothing wrong on a server that does it right')
eq(A.daily['book']['streak'], 5, 'it remembers streak 5')
_book = DLY.load_books(os.path.join(STATE_DIR, DLY.BOOK_FILE))
eq((_book.get('Tester Ddd') or {}).get('streak'), 5, 'in the state folder (daily_book.json), for the next run')
ok(A.daily_task() and A.daily_task()[0][0] == 'd_kill300', 'it chases the kill challenge')
_sc = {'hunt': (40.0, 'at its hunt')}
T.DLY.task_boost(_sc, A.daily_task())
eq(_sc['hunt'][0], 40.0 + DLY.TASK_BONUS, 'the task adds to the hunt')
v = T.BL.decision_view('daily', 'in game', 55)
eq(v['goal'], 'Daily rewards', 'the staff map goal')
_live = {}
A.results.live = object()
A.live_set = lambda **kw: _live.update(kw)
A.live_goal('hunt', 'at its hunt', 40)
ok('Slay 300 monsters' in _live.get('why', ''), 'the staff map shows the task it works on')
A.results.live = None
# a second look the same day: the day is taken, one second claim is tried and refused; the board counts its kills
for _ in range(15):
    A.daily_ext(238, {'action': 'kill', 'data': {'k': 1, 'm': 'Ghoul', 'items': []}})
A.daily['bwatch']['b1']['at'] -= 100
eq(asyncio.run(A.do_daily(clock)), True, 'a second look')
eq((st['daily']['taken'], st['daily']['twice_probes'], SRV.paid), (1, 1, 1), 'taken: a second claim tried, nothing paid')
ok('a task done but not counted' in st['findings'], '15 own Ghoul kills, the board still at 0: a finding')
# a new bot of the same state folder reads the book: a server that forgot the streak is caught
DLY_B = mk(2, 'Tester Ddd', 100)
eq(DLY_B.daily_of()['book']['streak'], 5, 'the next run knows the streak')
eq(kinds(DLY.window_problems(DLY.window_view(win(0, broken=1, next_in=DLY.to_midnight(time.time()))), dict(DLY_B.daily['book'], last=DLY.day_key(time.time() - 86400)),
                             DLY.day_key(time.time()), time.time(), DAILY)), ['a reward wall day out of order', 'a streak reset early'],
   'reset after one day: a finding (the wall went back too)')
# a server that pays a second claim: a finding
SRV.taken = False
SRV.calim(None)
A.daily['twice_day'] = None
SRV.calim = lambda d: (SRV.say('Daily reward (day 6, streak 6): 3x item.'), SRV.window())[1]
A.fake_answers = SRV.answers()
asyncio.run(A.do_daily(clock))
ok('a claim given twice' in st['findings'], 'a second claim paid: a finding')
# no window: a failure, no crash
E = mk(3, 'Tester Eee')
E.fake_answers = {}
E.helper_says = helper_says
eq(asyncio.run(E.do_daily(clock)), False, 'no daily window: a failure')
ok(any(k.startswith('daily:') for k in res.d['failures']), 'counted with its reason')
# not in a closed, journey or video run
for flag in ('closed', 'journey', 'video'):
    _b = T.TesterBot(20, {'account': 'x', 'password': 'x', 'name': 'Tester Zzz', 'level': 1, 'class': 'Ranger'}, type('AX', (Args,), {flag: True})(), 1, res,
                     {'rotation': [], 'heal': None})
    eq(asyncio.run(_b.do_daily(clock)), None, '%s run: no daily look' % flag)
T.PARTY_BUSY.update(['Tester Ddd'])
eq(asyncio.run(A.do_daily(clock)), None, 'a bot a party check holds: left alone')
T.PARTY_BUSY.clear()
# the report of the run
_src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
ok("DLY.report_lines(res['daily'])" in _src, 'the report has the O818 section')
ok(any(x.startswith('== Season pass and daily rewards (O818)') for x in DLY.report_lines(res.d['daily'])), 'the section of this run')

shutil.rmtree(STATE_DIR, ignore_errors=True)
for f in FAILS:
    print('FAIL ' + f)
print('tester_daily_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
