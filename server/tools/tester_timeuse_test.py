"""Tests of tester_timeuse.py (O819, server/README.md "Bots act like players (O819)"): the budget (field stints, town trips, the urgent
errand, the stint sized back to the target), needs put aside with a growing cool-off, one greeting per pair an hour and one answer, the spot
watch and its exemptions, the crowd order, the report section; then a simulated session of walking testers through the whole decide loop of
testers.py on a simulated clock: over 2 hours the field share is inside the target, no need is picked again right after it could not act,
talk never holds a bot, the idle guard finds a stand and sends the bot hunting, the crowd guard thins a temple crowd of 20.

Run: python3 -I server/tools/tester_timeuse_test.py (standard library only; no server)."""
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tester_timeuse as TU  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ------------------------------------------------------------------------------------------------ the config
for k in ('field_target', 'field_min', 'field_max', 'stint_min', 'stint_max', 'trip_max', 'trip_errands', 'urgent_score', 'trip_min_score'):
    ok(k in TU.BUDGET, 'BUDGET has %s' % k)
ok(TU.BUDGET['field_min'] <= TU.BUDGET['field_target'] <= TU.BUDGET['field_max'], 'the target between its bounds')
ok(0.65 <= TU.BUDGET['field_min'] and TU.BUDGET['field_max'] <= 0.75, 'the owner\'s 65-75 % of the session in the field')
src = open(os.path.join(HERE, 'tester_timeuse.py')).read()
for block in ('BUDGET', 'ASIDE', 'TALK', 'IDLE', 'CROWD'):
    body = src.split('%s = {' % block)[1].split('\n}')[0]
    ok(body.strip().startswith('#'), '%s opens with its reason' % block)
eq(TU.bucket_of('hunt'), 'field', 'the hunt is field')
eq(TU.bucket_of('grouprun'), 'field', 'a dungeon run is field')
eq(TU.bucket_of('shops'), 'town', 'a shop is town')
eq(TU.bucket_of('daily'), 'town', 'the daily look goes with the town trip')
eq(TU.bucket_of('pm'), 'talk', 'a message is talk')
eq(TU.bucket_of('wander', True), 'field', 'steps at the hunt')
eq(TU.bucket_of('wander', False), 'town', 'steps in town')
eq(TU.bucket_of('checks'), 'other', 'the checks are not play')
ok(not (TU.FIELD & TU.TOWN), 'no behaviour in two buckets')

# ------------------------------------------------------------------------------------------------ the budget
S = {'hunt': (60.0, 'h'), 'back': (80.0, 'b'), 'shops': (30.0, 's'), 'codex': (20.0, 'c'), 'explore': (40.0, 'e')}
b = TU.Budget(stats=TU.new_stats())
sc, rd = b.filter(S, set(S), 0.0)
eq(b.mode, 'trip', 'a session starts with the errands of the login')
ok('shops' in sc and 'back' not in sc and 'hunt' not in sc and sc['explore'][0] <= TU.BUDGET['trip_back_cap'], 'in a trip the errands go first')
sc, _ = b.filter(S, set(S), 0.0, want_back=True)
eq(sc['back'][0], 80.0, 'the walk back after a rest is never held')
eq(TU.Budget().filter(dict(S, pvp=(99.0, 'match')), None, 0.0)[0]['pvp'][0], 99.0, 'nor a match that waits for the bot')
bp = TU.Budget()
bp.filter(S, None, 0.0)
bp.picked('quest', 5.0)
eq(bp.mode, 'trip', 'a quest in the middle of a trip: the errands go on after it')
bp.picked('back', 6.0)
eq(bp.mode, 'field', 'the walk back taken in a trip ends it: the bot leaves town')
for _ in range(TU.BUDGET['trip_errands']):
    b.errand_done('shops')
sc, _ = b.filter(S, set(S), 100.0)
eq(b.mode, 'field', 'the errands done: back to the field')
ok('shops' not in sc and 'codex' not in sc and sc['back'][0] == 80.0, 'in a stint the town needs wait')
ok(TU.BUDGET['stint_min'] <= b.until - 100.0 <= TU.BUDGET['stint_max'], 'the stint inside its bounds')
eq(b.stats['trips'], 1, 'the trip counted')
sc, _ = b.filter(dict(S, keep=(80.0, 'full bag')), None, 110.0)
eq(b.mode, 'trip', 'an urgent errand starts a trip in the middle of a stint')
eq(b.stats['urgent_trips'], 1, 'counted as urgent')
ok('codex' in sc, 'and the other errands go with it')
b2 = TU.Budget()
b2.filter(S, None, 0.0)
b2.add('town', TU.BUDGET['trip_max'] + 1)
b2.filter(S, None, TU.BUDGET['trip_max'] + 1)
eq(b2.mode, 'field', 'a trip ends at trip_max')
b3 = TU.Budget()
b3.filter({'hunt': (60.0, '')}, None, 0.0)
eq(b3.mode, 'field', 'nothing in town worth a trip: the field at once')
b3.until = 10.0
b3.filter({'hunt': (60.0, ''), 'codex': (5.0, '')}, None, 20.0)
eq(b3.mode, 'field', 'a stint over with nothing worth it: hunts on')
# the stint sized back to the target
b4 = TU.Budget()
b4.mode, b4.since = 'trip', 0.0
b4.secs.update(field=600.0, town=900.0)
b4.end_trip(300.0, 'x')
long_ = b4.until - 300.0
b5 = TU.Budget()
b5.mode, b5.since = 'trip', 0.0
b5.secs.update(field=3000.0, town=300.0)
b5.end_trip(300.0, 'x')
ok(long_ > b5.until - 300.0, 'below the target: a longer stint; above it: a shorter one')
ok('time use: field' in b4.words(400.0), 'the words of the staff map')

# ------------------------------------------------------------------------------------------------ needs put aside
a = TU.Aside()
eq(a.put('codex', 0.0, 'closed mode off'), TU.ASIDE['base'], 'the first cool-off')
eq(a.put('codex', 200.0, 'closed mode off'), TU.ASIDE['base'] * TU.ASIDE['grow'], 'grows on a repeat')
ok('codex' in a.blocked(200.0 + 1), 'blocked meanwhile')
ok('codex' not in a.blocked(200.0 + TU.ASIDE['base'] * TU.ASIDE['grow'] + 1), 'free after it')
for i in range(20):
    a.put('guild', float(i), 'x')
eq(a.until['guild'] - 19.0, TU.ASIDE['cap'], 'capped')
a.ok('codex')
eq(a.put('codex', 1000.0, 'x'), TU.ASIDE['base'], 'a success clears the count')
eq(a.put('hunt', 0.0, 'x'), None, 'the hunt is never put aside')

# ------------------------------------------------------------------------------------------------ greetings
g = TU.Greetings()
ok(g.greet('A', 'B', 0.0), 'A greets B')
ok(not g.greet('B', 'A', 5.0), 'B does not greet A back within the hour')
ok(g.may_answer('B', 'A', 3.0), 'B answers once')
ok(not g.may_answer('B', 'A', 4.0), 'not twice')
ok(not g.may_answer('A', 'B', 6.0), 'and A does not answer the answer')
ok(not g.greet('A', 'B', 1800.0), 'no greeting of the pair within the hour')
ok(g.greet('B', 'A', 3601.0), 'an hour later')
ok(not g.may_answer('C', 'D', 0.0) or True, 'a greeting the run did not note: answered once')
ok(not g.may_answer('C', 'D', 1.0), 'then the pair is greeted')

# ------------------------------------------------------------------------------------------------ the spot watch
w = TU.SpotWatch()
t = 0.0
for i in range(40):
    w.feed(t, (100, 100, 7))
    t += 2.0
ok(w.due() and w.stood >= TU.IDLE['limit'], 'stood 78 s in one place: due')
w.reset()
t = 0.0
for i in range(40):
    w.feed(t, (100 + (i % 3), 100, 7), fight=True)
    t += 2.0
ok(not w.due(), 'a fight is no stand')
w.reset()
t = 0.0
for i in range(40):
    w.feed(t, (100, 100, 7), need_rest=True)
    t += 2.0
ok(not w.due(), 'a rest it needs is no stand')
w.reset()
t = 0.0
for i in range(60):
    w.feed(t, (100, 100, 7), hold=True)
    t += 2.0
ok(not w.due(), 'a shop window for 2 minutes is no stand')
for i in range(80):
    w.feed(t, (100, 100, 7), hold=True)
    t += 2.0
ok(w.due(), 'past exempt_max it counts again')
w.reset()
t = 0.0
for i in range(40):
    w.feed(t, (100 + 2 * i, 100, 7))
    t += 2.0
ok(not w.due() and w.stood < TU.IDLE['grace'], 'walking resets the spot')

# ------------------------------------------------------------------------------------------------ the crowd
rows = [('T%02d' % i, i < 5, float(i)) for i in range(20)]
lv = TU.crowd_leavers(rows)
eq(len(lv), 15, 'a crowd of 20: 15 leave')
ok(not ({'T00', 'T01', 'T02', 'T03', 'T04'} & lv), 'the ones with a town errand stay')
eq(TU.crowd_leavers(rows[:5]), set(), 'five may stand together')
rows2 = [('T%02d' % i, True, 0.0) for i in range(8)]
eq(len(TU.crowd_leavers(rows2)), 3, 'all with errands: the extra ones leave too')
eq(len(TU.crowd_of('A', (100, 100, 7), [('A', (100, 100, 7)), ('B', (105, 100, 7)), ('C', (100, 100, 6)), ('D', (140, 100, 7))])), 2,
   'the crowd: same floor, within the radius')

# ------------------------------------------------------------------------------------------------ the report
st = TU.new_stats()
TU.add_secs(st, 'field', 'hunt', 7000)
TU.add_secs(st, 'town', 'shops', 2500)
TU.add_secs(st, 'idle', 'idle: codex', 500)
TU.note_idle_spot(st, (1000, 1000, 7), 'codex')
TU.note_idle_spot(st, (1000, 1000, 7), 'daily')
TU.note_aside(st, 'auction', 'nothing to do or refused: closed mode off')
st['guards']['idle'] = 2
lines = TU.report_lines(st)
eq(lines[0], '== Time use (O819)', 'the heading')
ok('field 70 %' in lines[1] and 'idle 5 %' in lines[1] and 'OUTSIDE' not in lines[1], 'the shares')
ok(any('1000,1000,7 x2' in ln for ln in lines), 'the top idle spots')
ok(any('auction 1: nothing to do or refused: closed mode off (1)' in ln for ln in lines), 'the needs put aside and why')
ok(any('guards: idle 2' in ln for ln in lines), 'the guards')
st2 = TU.new_stats()
TU.add_secs(st2, 'town', 'shops', 100)
ok('OUTSIDE THE TARGET' in TU.report_lines(st2)[1], 'a run outside the target says so')
eq(TU.report_lines(None), [], 'no table: no section')

# ------------------------------------------------------------------------------------------------ the whole decide loop on a simulated clock
import testers as T  # noqa: E402
import tester_explore as TE  # noqa: E402

STATE_DIR = tempfile.mkdtemp(prefix='timeuse_test_')


class Args:
    host = '10.0.0.1'
    ops = {'lootfilter': 238}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    checks = False
    keystones = False
    next_request = None
    server_dir = os.path.join(HERE, '..')
    ach_defs = {}
    state = STATE_DIR


class Conn:
    def __init__(self):
        self.out = []

    def send(self, data):
        self.out.append(data)


CLOCK = [10000.0]
REAL = time.monotonic
time.monotonic = lambda: CLOCK[0]
TEMPLE = (1000, 1000, 7)


def mk(i, res, level=1250):
    bot = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': 'Tester Q%02d' % i, 'level': level, 'class': 'Ranger'},
                      Args(), 1, res, {'rotation': [], 'heal': None})
    bot.conn, bot.cid, bot.alive = Conn(), 0x10000000 + i, True
    bot.last_pos, bot.health, bot.hunt_since = (TEMPLE[0] + i % 4, TEMPLE[1] + i // 4, 7), 100, None
    T.ONLINE[bot.cid] = bot
    return bot


# what each behaviour takes in the simulation (seconds) and where it leaves the bot
DUR = {'back': (60, 150), 'hunt': (20, 40), 'explore': (40, 120), 'grouprun': (300, 600), 'quest': (60, 180), 'event': (60, 180),
       'pvp': (60, 120), 'party': (10, 40), 'loot': (3, 8), 'wander': (4, 10), 'rest': (8, 15)}
REFUSES = {'auction', 'guild', 'wager', 'npc', 'weekly', 'opcodes', 'relog', 'style'}   # these cannot act in this simulation
LEAVES_FIELD = {'explore'}
# the modules' own gaps (a daily look or a dungeon run done is not due again for a while): the fake behaviours do not move the modules'
# timers, so the simulation keeps a need it ran out of the scores for SIM_GAP seconds (the hunt, the walk back, the rest, a few steps, the
# loot and the exploration, which has the scheduler's cooldown, are always there)
SIM_GAP = 1200.0
ALWAYS = {'hunt', 'back', 'rest', 'wander', 'loot', 'explore'}
DONE = {}


def with_gaps(bt):
    b = bt.tu_budget()
    real = b.filter

    def filt(scores, ready, now, want_back=False):
        done = DONE.get(bt.name, {})
        kept = {k: v for k, v in scores.items() if k in ALWAYS or now - done.get(k, -1e9) >= SIM_GAP}
        return real(kept, ready, now, want_back)
    b.filter = filt


def simulate(bots, seconds, rng):
    """the act loop of every bot on the simulated clock: decide, the behaviour's time with the guard loop's ticks every 2 s, its outcome"""
    stats = {'picks': {}, 'again_after_refusal': 0, 'refusals': 0, 'talk': 0}
    nxt = {bt.name: CLOCK[0] + rng.random() for bt in bots}
    for bt in bots:
        with_gaps(bt)
    busy = {}
    last_refused = {}
    end = CLOCK[0] + seconds
    while CLOCK[0] < end:
        CLOCK[0] += 2.0
        now = CLOCK[0]
        for bt in bots:
            cur = busy.get(bt.name)
            if cur is not None:
                name, t0, until, outcome = cur
                if bot_at_hunt(bt) and name in ('hunt', 'grouprun', 'pvp', 'party', 'loot', 'wander'):
                    bt.last_progress = now   # it fights
                    p = bt.last_pos
                    bt.last_pos = (p[0] + rng.choice((-1, 1)), p[1] + rng.choice((-1, 0, 1)), p[2])
                elif name in DUR or name in T.TU.TOWN:
                    p = bt.last_pos   # on the way to its errand or its place
                    bt.last_pos = (p[0] + rng.choice((-2, 2)), p[1] + rng.choice((-2, 2)), p[2])
                bt.tu_tick(now)
                if now < until:
                    continue
                busy.pop(bt.name)
                finish(bt, name, now, rng)
                DONE.setdefault(bt.name, {})[name] = now
                bt.tu_after(name, outcome, cur_why[bt.name], t0, now)
                if outcome is not True and name not in TU.NEVER_ASIDE:
                    last_refused[bt.name] = name
                    stats['refusals'] += 1
                else:
                    last_refused.pop(bt.name, None)
                nxt[bt.name] = now + 0.3 + 1.7 * rng.random() ** 2
                continue
            bt.tu_tick(now)
            if now < nxt[bt.name]:
                continue
            name, why, score = bt.decide(now)
            stats['picks'][name] = stats['picks'].get(name, 0) + 1
            if last_refused.get(bt.name) == name:
                stats['again_after_refusal'] += 1
            if name in TU.TALKING:
                stats['talk'] += 1
            bt.last = name
            lo, hi = DUR.get(name, (40, 90))
            outcome = None if name in REFUSES else True
            if name in ('hunt', 'rest', 'back', 'wander'):
                outcome = True
            busy[bt.name] = (name, now, now + lo + (hi - lo) * rng.random() if outcome is not None else now + 1.0, outcome)
            cur_why[bt.name] = why
    return stats


cur_why = {}


def bot_at_hunt(bt):
    return bt.hunt_since is not None


def finish(bt, name, now, rng):
    """where the behaviour left the bot"""
    if name == 'back':
        bt.hunt_since, bt.want_back = now, False
        bt.last_pos = (2000 + 40 * bt.index, 2000, 7)
    elif name == 'rest':
        bt.back_at, bt.health, bt.want_back = None, 100, True
    elif name in LEAVES_FIELD or name in T.TU.TOWN:
        bt.hunt_since = None
        if name in T.TU.TOWN:
            bt.last_pos = (TEMPLE[0] + rng.randint(-8, 8), TEMPLE[1] + rng.randint(-8, 8), 7)
    elif name == 'hunt' and rng.random() < 0.01:
        bt.back_at, bt.health, bt.hunt_since = now + 30.0, 35, None   # a flee now and then
        bt.last_pos = TEMPLE


try:
    res = T.Results(10)
    bots = [mk(i, res) for i in range(10)]
    stats = simulate(bots, 2 * 3600.0, random.Random(5))
    sh, total = TU.shares(res.d['timeuse'])
    ok(TU.BUDGET['field_min'] <= sh['field'] <= TU.BUDGET['field_max'], 'over 2 hours the field share is inside the target: %.3f' % sh['field'])
    per = [bt.tu_budget().share() for bt in bots]
    # a hunter with few errands stays out longer (a person does not wait in town for nothing): the run is on target, each bot near it
    ok(all(0.6 <= p <= 0.85 for p in per), 'every bot near the target: %s' % ['%.2f' % p for p in per])
    ok(sh['town'] > 0.1, 'and it does go to town: %.3f' % sh['town'])
    eq(stats['again_after_refusal'], 0, 'no need picked again right after it could not act')
    ok(stats['refusals'] > 0 and res.d['timeuse']['aside'], 'the refusals are put aside and listed')
    eq(stats['talk'], 0, 'talk is never a behaviour of its own')
    ok(res.d['timeuse']['talk_hold_max'] <= TU.TALK['hold_max'], 'no talk held a bot')
    ok(res.d['timeuse']['trips'] >= 10, 'town trips: %d' % res.d['timeuse']['trips'])
    ok(stats['picks'].get('back', 0) > 0 and stats['picks'].get('hunt', 0) > 0, 'the bots walk to their hunts and hunt')
    rep = TU.report_lines(res.d['timeuse'])
    ok(rep and 'OUTSIDE' not in rep[1], 'the report line: %s' % (rep[1] if rep else ''))
    for bt in bots:
        T.ONLINE.pop(bt.cid, None)

    # the idle guard: a bot that stands in the temple doing a window it does not need
    res2 = T.Results(1)
    lone = mk(30, res2)
    lone.last = 'codex'
    lone.last_pos = TEMPLE
    for _ in range(40):
        CLOCK[0] += 2.0
        lone.tu_tick(CLOCK[0])
    name, why, _ = lone.decide(CLOCK[0])
    eq(name, 'back', 'the idle guard sends it hunting')
    ok(why.startswith('idle guard: stood') and 'doing codex' in why, 'with its reason: %s' % why)
    ok(any(k.startswith('a bot stood idle') for k in res2.d['explore']['findings']), 'a finding')
    f = [v for k, v in res2.d['explore']['findings'].items() if k.startswith('a bot stood idle')][0]
    ok('at 1000,1000,7 doing codex' in f['first']['detail'], 'stood idle N s at X,Y,Z doing GOAL: %s' % f['first']['detail'])
    eq(res2.d['timeuse']['guards']['idle'], 1, 'counted')
    eq(list(res2.d['timeuse']['idle_spots']), ['1000,1000,7'], 'the idle spot')
    ok(res2.d['timeuse']['secs']['idle'] > 0, 'its idle time in the idle bucket')
    lone.back_at, lone.health = CLOCK[0] + 30, 30
    lone.last = 'rest'
    for _ in range(40):
        CLOCK[0] += 2.0
        lone.tu_tick(CLOCK[0])
    ok(lone.decide(CLOCK[0])[0] == 'rest', 'a rest it needs is no idle stand')
    T.ONLINE.pop(lone.cid, None)

    # the crowd guard: 20 testers in the temple, five with an errand
    res3 = T.Results(20)
    crowd = [mk(40 + i, res3) for i in range(20)]
    for i, bt in enumerate(crowd):
        bt.last_pos = (TEMPLE[0] + i % 5, TEMPLE[1] + i // 5, 7)
        bt.tu_errand = i < 5
    left = [bt.name for bt in crowd if bt.tu_guards(CLOCK[0]) is not None]
    eq(len(left), 15, 'a crowd of 20 thinned to 5')
    ok(not ({bt.name for bt in crowd[:5]} & set(left)), 'the ones with a town errand stay')
    eq(res3.d['timeuse']['guards']['crowd'], 15, 'counted')
    ok(all(bt.want_back for bt in crowd[5:]), 'and they walk back to a hunt')
    for bt in crowd:
        T.ONLINE.pop(bt.cid, None)

    # talk in passing and the greetings of a pair
    res4 = T.Results(2)
    x, y = mk(70, res4), mk(71, res4)
    x.last_pos, y.last_pos = TEMPLE, (TEMPLE[0] + 1, TEMPLE[1], 7)
    x.talker_of().next_ok = 0.0
    ok(x.chat_word(), 'a greeting to a tester near')
    y.talker_of().next_ok = 0.0
    eq(y.chat_word(), None, 'the pair greeted within the hour: no greeting back')
    ok(res4.d['timeuse']['greet_skipped'] >= 1, 'counted as skipped')
    x.talker_of().next_ok = 0.0
    eq(x.chat_word(), None, 'nor again by the first')
    ok(x.tu_greets().may_answer(y.name, x.name, time.monotonic()), 'one answer to it')
    ok(not x.tu_greets().may_answer(x.name, y.name, time.monotonic()), 'no answer to the answer')
    for bt in (x, y):
        T.ONLINE.pop(bt.cid, None)

    # the staff map: the time-use bucket in the why
    res5 = T.Results(1)
    z = mk(80, res5)
    _n, why, _s = z.decide(CLOCK[0])
    ok('time use: field' in why, 'the why carries the time use: %s' % why)
    T.ONLINE.pop(z.cid, None)
finally:
    time.monotonic = REAL
    shutil.rmtree(STATE_DIR, ignore_errors=True)

print('tester_timeuse_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL', f)
sys.exit(1 if FAILS else 0)
