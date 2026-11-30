#!/usr/bin/env python3
"""Tests of tester_groupcontent.py (O809, server/README.md "Bots run dungeons and raids (O809)"): the server's numbers read from its files,
the time bands of the models, the class roles, when a bot wants a run (gap, caps, health, a hold), the difficulty ladder, the dungeon and the
content pick, the group with a tank and a healer, how a run ended, every finding rule, the boss watch, the report; then the wiring in
testers.py on fake bots: a member held waits, the leader takes a dungeon run through the checks' loop with its group, the hold is let go, the
ladder climbs, rewards and deaths are counted, the findings are kept; a refused run; the raid's slot of the checks is left as it was.

Run: python3 -I server/tools/tester_groupcontent_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct  # noqa: F401  (the fake bots' packets)
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_groupcontent as GC  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the server's numbers
cfg = GC.read_config()
d = cfg['dungeon']
eq((d['maxTime'], d['failCooldown'], d['cooldownOnFail'], d['maxDifficulty']), (900, 300, True, 6), 'Chaos.dungeons of chaos_constants.lua')
eq(d['model'], (570.0, 822.0), 'the run model of its comment: 9.5 min at difficulty 1, 13.7 at 6')
eq((cfg['raid']['minLevel'], cfg['raid']['testerSlot']), (800, 3), 'raid_config.lua: level 800, the testers\' own slot 3')
eq(cfg['roles'].get(4), ['tank', 'dps'], 'party_finder_config.lua classRoles by vocation id')
eq(cfg['descent']['room'], (8.0, 60.0), 'descent_balance_config.lua room 1 clear band')
ok(isinstance(cfg['beta'], bool), 'beta_mode_config.lua enabled read as a flag')
eq(GC._bool('-- enabled = true lifts the limits\n\tenabled = false,\n', 'enabled'), False, 'a Lua comment that names the field is not read')
eq(GC._num('-- maxTimeSeconds = 5\nmaxTimeSeconds = 900,', 'maxTimeSeconds'), 900.0, 'nor for a number')
eq(GC.read_config('/nonexistent')['dungeon']['maxTime'], GC.DEFAULTS['dungeon']['maxTime'], 'no files: the defaults')

# ---------------------------------------------------------------- the time bands
lo, hi, src = GC.model_band('dungeon', cfg, 1)
eq((lo, hi), (285, 900), 'difficulty 1: half of 9.5 min to the server\'s limit')
eq(GC.model_band('dungeon', cfg, 6)[0], 411, 'difficulty 6: half of 13.7 min')
eq(GC.model_band('descent', cfg, rooms=3)[:2], (24, 240), 'the Descent: rooms x the room band plus a minute')
eq(GC.model_band('pocket', cfg)[:2], (150, 600), 'a pocket boss: half to twice 300 s')
eq(GC.model_band('tower', cfg), None, 'the tower has no model: times only')
eq(GC.model_band('descent', cfg), None, 'a Descent with no room: no band')

# ---------------------------------------------------------------- roles
eq(GC.roles_of('Juggernaut', 4, cfg), ['tank', 'dps'], 'by vocation id')
eq(GC.roles_of('Sentinel', None, {}), ['tank', 'dps'], 'by the class name when the id is unknown')
eq(GC.main_role('Iron Sage', None, {}), 'healer', 'a healer')
eq(GC.main_role('Ranger', None, {}), 'dps', 'else dps')

# ---------------------------------------------------------------- when a bot wants a run
hunter = {'main': 'hunter', 'mix': {'hunter': 0.7, 'social': 0.2, 'explorer': 0.1}}
trader = {'main': 'trader', 'mix': {'trader': 0.8, 'explorer': 0.2}}
ok(GC.rate_of(hunter) > 1.0 > GC.rate_of(trader), 'hunters run more often, traders less')
eq(GC.caps_left({}, {}, hunter)['dungeon'], round(5 * GC.rate_of(hunter)), 'the daily cap scales with the rate')
eq(GC.caps_left({'raid': 0}, {'raid': 9}, hunter)['raid'], 0, 'the weekly raid cap')
eq(GC.caps_left({'tower': 99}, {}, trader)['tower'], 0, 'a cap used up')
base = {'health': 100, 'since_run': 99999, 'done_day': {}, 'done_week': {}, 'level': 300, 'free_near': 2}
got = GC.needs(base, hunter)
ok('grouprun' in got and got['grouprun'][0] > 18, 'a rested hunter wants a run')
for key, val, what in (('held', True, 'held by another run'), ('busy', True, 'a check holds it'), ('member', True, 'a party member follows'),
                       ('resting', True, 'it rests'), ('health', 50, 'low health'), ('since_run', 10, 'right after a run')):
    eq(GC.needs(dict(base, **{key: val}), hunter), {}, 'no run: ' + what)
eq(GC.needs(dict(base, done_day={c: 99 for c in GC.CONTENTS}), hunter), {}, 'no run: every cap used')
ok(GC.needs(dict(base, party=3), hunter)['grouprun'][0] > got['grouprun'][0], 'a party leader wants it more')

# ---------------------------------------------------------------- the ladder
st = {}
L = GC.Ladder(st, 3)
eq(L.at(7), 1, 'it starts easy')
eq([L.after(7, r) for r in ('cleared', 'cleared', 'cleared', 'abandoned', 'wiped')], [2, 3, 3, 3, 2], 'up after a clear, kept, down after a wipe')
eq(st['7'], {'at': 2, 'clears': 3, 'wipes': 1}, 'JSON-safe state')
eq([GC.Ladder({}, 6).after(1, 'wiped')], [1], 'never under 1')
dg = {'id': 7, 'level': 100, 'max': 6}
eq(GC.pick_difficulty(250, dg, L), 2, 'the ladder\'s 2 at level 250')
eq(GC.pick_difficulty(90, dg, L), 1, 'under the margin of difficulty 2 (level 100)')
eq(GC.pick_difficulty(9999, dict(dg, max=1), L), 1, 'no higher than the one unlocked')
eq(GC.pick_difficulty(10, dict(dg, fixed=4), L), 4, 'the Weekly Challenge\'s fixed one stands')

listing = [{'id': 1, 'level': 50}, {'id': 2, 'level': 200}, {'id': 3, 'level': 250}, {'id': 4, 'level': 900}, {'id': 9, 'level': 10, 'weekly': True}]
dgp, diff, why = GC.pick_dungeon(listing, 300, None, (), None)
eq((dgp['id'], diff), (3, 1), 'the highest of its level')
eq(GC.pick_dungeon(listing, 300, None, {3}, None)[0]['id'], 2, 'not one another tester run holds')
eq(GC.pick_dungeon(listing, 20, None, (), None)[:2], (None, None), 'none of its level')
eq(GC.pick_dungeon([], 300)[2], 'no dungeon list', 'no list')
picks = {GC.pick_dungeon(listing, 300, None, (), random.Random(s))[0]['id'] for s in range(30)}
eq(picks, {2, 3}, 'one of the top two, by chance')

# ---------------------------------------------------------------- the content pick
left = GC.caps_left({}, {}, hunter)
cs = {'closed_on': True, 'level': 900, 'left': left, 'dungeon_fit': True, 'raid': {'minLevel': 800, 'minPlayers': 1}, 'free_raid': 1,
      'raid_busy': False, 'solo_ok': {}}
seen = {GC.pick_content(cs, hunter, random.Random(s))[0] for s in range(200)}
eq(seen, set(GC.CONTENTS), 'every content can be picked')
eq(GC.pick_content(cs, hunter, random.Random(5)), GC.pick_content(cs, hunter, random.Random(5)), 'seeded: the same pick')
off = {GC.pick_content(dict(cs, closed_on=False), hunter, random.Random(s))[0] for s in range(200)}
ok(not off & {'dungeon', 'raid'}, 'closed switch off: no dungeon, no raid')
eq({GC.pick_content(dict(cs, level=500), hunter, random.Random(s))[0] for s in range(200)} & {'raid'}, set(), 'under the raid level: no raid')
eq({GC.pick_content(dict(cs, raid_busy=True), hunter, random.Random(s))[0] for s in range(200)} & {'raid'}, set(), 'the raid slot taken')
eq({GC.pick_content(dict(cs, solo_ok={'tower': False}), hunter, random.Random(s))[0] for s in range(200)} & {'tower'}, set(), 'refused at the last try')
none = GC.pick_content(dict(cs, left={c: 0 for c in GC.CONTENTS}), hunter, random.Random(1))
eq(none[0], None, 'nothing left')
ok('cap' in none[1], 'the why names the cap')
soc = {'main': 'social', 'mix': {'social': 0.9, 'hunter': 0.1}}
n_soc = sum(1 for s in range(400) if GC.pick_content(cs, soc, random.Random(s))[0] in ('dungeon', 'raid'))
n_hun = sum(1 for s in range(400) if GC.pick_content(cs, hunter, random.Random(s))[0] in ('dungeon', 'raid'))
ok(n_soc > n_hun, 'a social bot picks group content more than a hunter')

# ---------------------------------------------------------------- the group
eq(GC.group_aim(random.Random(1), party=4), 4, 'its party\'s size')
ok(all(1 <= GC.group_aim(random.Random(s)) <= 5 for s in range(50)), 'else 1 to 5')
lead = {'name': 'L', 'level': 300, 'cls': 'Ranger'}
cands = [{'name': 'A', 'level': 305, 'cls': 'Ranger'}, {'name': 'T', 'level': 400, 'cls': 'Sentinel'}, {'name': 'H', 'level': 380, 'cls': 'Iron Sage'},
         {'name': 'P', 'level': 600, 'cls': 'Ranger'}, {'name': 'Low', 'level': 50, 'cls': 'Juggernaut'}]
grp = GC.form_group(lead, cands, 3, 100, {})
eq([(r['name'], r['role']) for r in grp], [('L', 'dps'), ('T', 'tank'), ('H', 'healer')], 'a tank and a healer first')
eq([r['name'] for r in GC.form_group(lead, cands, 2, 100, {})], ['L', 'A'], 'two: the nearest level')
eq([r['name'] for r in GC.form_group(lead, cands, 2, 100, {}, party=['P'])], ['L', 'P'], 'its own party first')
ok('Low' not in [r['name'] for r in GC.form_group(lead, cands, 5, 100, {})], 'none under the content\'s level')
eq(GC.roles_text(grp), '1 tank, 1 healer, 1 dps', 'the roles in words')

# ---------------------------------------------------------------- how a run ended
eq(GC.attacker_of('You lose 812 hitpoints due to an attack by a Dragon.'), 'Dragon', 'the attacker of a damage line')
eq(GC.attacker_of('Você perde 10 pontos de vida por um ataque de uma Aranha.'), 'Aranha', 'pt-BR')
eq(GC.attacker_of('Hello'), None, 'not a damage line')
eq(GC.wipe_cause(['Rat', 'Vael'], 'vael'), 'the boss (Vael)', 'the boss')
eq(GC.wipe_cause(['Rat']), 'a monster (Rat)', 'a monster')
ok(GC.wipe_cause([]).startswith('unknown'), 'no line')
eq(GC.outcome('dungeon', 'skip', None, 0, 1), 'refused', 'no trace: refused')
eq(GC.outcome('dungeon', 'pass', {'won': True}, 0, 2), 'cleared', 'won')
eq(GC.outcome('raid', 'pass', {'bosses': 3, 'killed': 3}, 0, 2), 'cleared', 'every raid boss')
eq(GC.outcome('raid', 'pass', {'bosses': 3, 'killed': 1}, 2, 2), 'wiped', 'all inside died')
eq(GC.outcome('tower', 'fail', {'died': True}, 0, 1), 'wiped', 'a solo death')
eq(GC.outcome('dungeon', 'skip', {'won': False, 'gone': True}, 1, 3), 'abandoned', 'left')
eq(GC.left_why({'gone': True}), 'retreated home (the second retreat, O659)', 'the second retreat')

# ---------------------------------------------------------------- the findings
eq(GC.refusal_finding('You need level 300 to enter.', 400, 300)[0], 'the entrance refused a tester whose level is right', 'level right')
eq(GC.refusal_finding('You need level 300 to enter.', 200, 300), None, 'level wrong: no finding')
eq(GC.refusal_finding('Testers and players are never mixed.', 1, None)[0], 'the entrance called an all-tester group mixed', 'all testers')
eq(GC.refusal_finding('Closed test mode is off.', 1, None, closed_on=False), None, 'it is off')
ok(GC.refusal_finding('Closed test mode is off.', 1, None, closed_on=True), 'it reads on')
sq = [{'name': 'a'}, {'name': 'b'}, {'name': 'c'}]
eq(len(GC.member_findings('dungeon', sq, {'members': 2})), 1, 'a member not taken in')
eq(GC.member_findings('dungeon', sq, {'members': 3}), [], 'all in')
eq(GC.member_findings('tower', sq, {'members': 1}), [], 'solo content: no rule')
eq(len(GC.stuck_findings('dungeon', {'stuck': (1, 2, 7)})), 1, 'a blocked way')
eq(len(GC.stuck_findings('dungeon', {'unlocked': True, 'percent': 90, 'left': 'the time of the run'})), 1, 'the boss never came')
eq(len(GC.stuck_findings('raid', {'fought': 200})), 1, 'a fight with no end')
eq(GC.stuck_findings('dungeon', {'won': True}), [], 'a clear')
kinds = [k for k, _ in GC.fault_findings('dungeon', {'faults': ['the bot is still inside after the close', 'a player may be in it', 'other']})]
eq(kinds, ['a run left open after the bots left (the slot is not freed)', 'the queue or the entrance put a tester with someone not of its group',
           'a fault of the run (the checks\' rules)'], 'the checks\' faults sorted into kinds')
eq(len(GC.level_findings('dungeon', [{'name': 'x', 'level': 90}, {'name': 'y', 'level': 120}], 100)), 1, 'a tester under the level')
eq(GC.reward_findings('dungeon', 'cleared', {'gold': 5}, {'gold': 5}, 0, 0, [])[0][0], 'a reward not given', 'nothing given')
eq(GC.reward_findings('dungeon', 'cleared', {'gold': 5}, {'gold': 9}, 0, 0, []), [], 'gold given')
eq(GC.reward_findings('dungeon', 'wiped', {'gold': 5}, {'gold': 5}, 0, 0, []), [], 'a wipe gives nothing')
eq(GC.reward_findings('raid', 'cleared', None, None, 9, 0, [(1.0, 'Raid spoils: x'), (2.0, 'Raid spoils: x')])[0][0], 'a reward given twice', 'twice')
eq(GC.reward_findings('raid', 'cleared', None, None, 9, 0, [(1.0, 'Raid spoils: x'), (20.0, 'Raid spoils: x')]), [], 'apart: two rewards')
eq([k for k, _ in GC.chest_findings('dungeon', 'cleared', ['Boss chest of Crypt: 0 gold to your bank.'])], ['a loot chest empty'], 'empty')
eq(GC.chest_findings('dungeon', 'cleared', ['Boss chest of Crypt: 0 gold to your bank, 1 Ruby.']), [], 'an item: not empty')
eq([k for k, _ in GC.chest_findings('dungeon', 'cleared', ['Boss chest of A: 5 gold', 'Boss chest of A: 5 gold'])], ['a loot chest given twice'], 'twice')
eq([k for k, _ in GC.chest_findings('dungeon', 'wiped', ['Boss chest of A: 5 gold'])], ['a loot chest given for a run that was not cleared'], 'no clear')
cd = {'dungeon': dict(GC.DEFAULTS['dungeon'], failCooldown=300, cooldownOnFail=True, cooldownOnSuccess=False, cooldown=900)}
eq(GC.cooldown_finding('wiped', True, '', cd)[0], 'the cooldown or lockout was not set', 'a failed run, the queue took it again')
eq(GC.cooldown_finding('wiped', True, '', cd, beta=True), None, 'the beta mode lifts it')
eq(GC.cooldown_finding('wiped', False, 'You are in cooldown for dungeons. Wait 5 minute(s).', cd), None, '5 minutes: right')
eq(GC.cooldown_finding('wiped', False, 'You are in cooldown for dungeons. Wait 60 minute(s).', cd)[0], 'the cooldown was set wrong', 'too long')
eq(GC.cooldown_finding('cleared', False, 'You are in cooldown for dungeons. Wait 15 minute(s).', cd)[0],
   'the cooldown was set where the config sets none', 'a clear sets none here')
eq(GC.cooldown_finding('refused', True, '', cd), None, 'not a run')
eq(GC.raid_week_finding(2, 0)[0], 'the raid lost its progress of the week (lockout not kept)', 'progress lost')
eq(GC.raid_week_finding(2, 2), None, 'kept')
eq(GC.raid_week_finding(None, 0), None, 'no run before')
eq(GC.time_finding('dungeon', 100, (285, 900, 'm'), 'cleared')[0], 'a run time outside the model\'s band', 'too fast')
eq(GC.time_finding('dungeon', 400, (285, 900, 'm'), 'cleared'), None, 'in the band')
eq(GC.time_finding('dungeon', 100, (285, 900, 'm'), 'wiped'), None, 'only a clear is timed')
w = GC.BossWatch()
eq([w.feed(t, 80) for t in (0, 60, 119)], [None, None, None], 'not yet stuck')
eq(w.feed(121, 80)[0], 'a boss stuck: no damage reaches it', 'stuck after BOSS_STUCK s')
eq(w.feed(130, 80), None, 'once')
w = GC.BossWatch()
w.feed(0, 40)
eq(w.feed(5, 90)[0], 'a boss reset with players inside', 'a reset')
w = GC.BossWatch()
w.feed(0, 40)
eq(w.feed(5, 90, wiped=True), None, 'after a wipe the boss heals: no finding')
eq(GC.stage_text('dungeon', {'inside': True, 'run': {'percent': 40, 'unlocked': True, 'bossHp': 70}}),
   '40 % of the monsters dead, boss unlocked, boss at 70 %', 'the stage of a dungeon')
eq(GC.stage_text('raid', {'inside': False, 'queued': True}), 'queued', 'queued')
eq(GC.stage_text('descent', {'inside': True, 'run': {'room': 3}}), 'room 3', 'a Descent room')
eq(GC.stage_text('tower', None), 'on the way', 'no answer')

# ---------------------------------------------------------------- the report
s = GC.new_stats()
GC.record_run(s, 'dungeon', 2, 'cleared', 400, (285, 900, 'm'), [], {'gold': 100, 'xp': 50, 'loot': 3}, 12.0, 'Crypt')
GC.record_run(s, 'dungeon', 2, 'wiped', 200, None, ['the boss (Vael)', 'the boss (Vael)'])
GC.record_run(s, 'raid', None, 'refused', 0)
eq(s['runs']['dungeon 2']['started'], 2, 'two started')
eq(s['runs']['raid']['started'], 0, 'a refusal is not a start')
eq(s['deaths'], {'the boss (Vael)': 2}, 'deaths by cause')
eq(s['rewards']['gold'], 100, 'the gold')
ok(GC.add_finding(s, 'k', 'x', 'bot'), 'a finding')
lines = GC.report_lines(s)
eq(lines[1], 'Dungeons and raids (O809)', 'the section heading')
txt = '\n'.join(lines)
for part in ('Dungeon d2', ' 300 ', '285-900 s', 'the boss (Vael) 2', 'Queue waits: 1', 'k: 1 (bot)', 'never take a real player'):
    ok(part in txt, 'the report shows ' + part)
eq(GC.report_lines(None)[1], 'Dungeons and raids (O809)', 'no stats: the empty report')
ok('No run was started.' in GC.report_lines(GC.new_stats()), 'no run')
import bot_live as BL  # noqa: E402
v = BL.group_run_view('Dungeon', 'Ashen Crypt', 3, '40 % of the monsters dead, boss at 70 %', '1 tank, 1 dps', 'Tester Aaa', 'test')
eq(v['goal'], 'Dungeon: Ashen Crypt (difficulty 3)', 'the staff map: the content and its difficulty')
ok('boss at 70 %' in v['why'] and 'led by Tester Aaa' in v['why'], 'the stage, the boss and the leader')
eq(v['plan'][0], 'Now: 40 % of the monsters dead, boss at 70 %', 'the plan starts where the run is')
eq(BL.GOALS.get('grouprun') is not None and BL.GOALS.get('groupwait') is not None, True, 'both behaviours have a goal')
try:
    import check_names as CN  # noqa: E402
except ImportError:
    CN = None
if CN is not None:
    src = open(os.path.join(HERE, 'tester_groupcontent.py'), encoding='utf-8').read()
    eq([ln for ln in src.splitlines() if CN.name_hit(ln)], [], 'no other game or server named (check_names.py)')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402
import tester_checks as TX  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {}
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


_real_sleep = asyncio.sleep


async def _yield(*a, **k):
    await _real_sleep(0)
asyncio.sleep = _yield
saved_play, saved_pick, saved_aim, saved_gather = TX.dungeon_play, GC.pick_content, GC.group_aim, GC.GATHER_WAIT
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(3)

    def mk(i, name, level, cls, pos):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': cls}, Args(), 1, res,
                        {'rotation': [], 'heal': None})
        b.conn, b.cid, b.alive, b.last_pos = Conn(), 0x10000000 + i, True, pos
        b.chan_open, b.chan_asked, b.chan_failed = set(), {}, set()
        T.ONLINE[b.cid] = b
        b.answers = {}
        b.cmds = []

        async def says(command, kind, wait=4.0):
            b.cmds.append(command)
            return b.answers.get(command.split(' #')[0])
        b.helper_says = says

        async def stroll(clock, seconds, why):
            return True
        b.stroll = stroll
        return b

    A = mk(1, 'Tester Aaa', 300, 'Ranger', (1000, 1000, 7))
    B = mk(2, 'Tester Bbb', 310, 'Sentinel', (1003, 1000, 7))
    C = mk(3, 'Tester Ccc', 290, 'Iron Sage', (1004, 1000, 7))
    hub = A.group_hub()
    ok(hub is B.group_hub(), 'one hub for the bots of a run')
    st0 = A.group_state(time.monotonic())
    ok(0 <= st0['since_run'] <= GC.GAP + 1, 'the first run falls somewhere in a gap')
    eq(st0['free_near'], 2, 'two free testers of its level')
    eq({r['name'] for r in A.group_free_bots(100)}, {'Tester Bbb', 'Tester Ccc'}, 'both may be taken')
    hub.held['Tester Bbb'] = 'Tester Aaa'
    eq(B.decide(time.monotonic())[0], 'groupwait', 'a held member waits for its leader')
    ok('Tester Bbb' not in {r['name'] for r in A.group_free_bots(0)}, 'a held bot is not free')
    hub.held.clear()
    T.PARTY_BUSY.update(['Tester Ccc'])
    ok(C.group_busy(), 'a party check holds it')
    T.PARTY_BUSY.clear()
    ok(GC.needs(dict(A.group_state(time.monotonic()), since_run=99999), A.persona), 'a rested bot wants a run (its needs)')
    hub.counts('Tester Aaa')['last'] = time.monotonic() - 99999
    hub.counts('Tester Bbb')['last'] = time.monotonic()
    ok(B.group_state(time.monotonic())['since_run'] < 5, 'right after a run: the gap')

    # a dungeon run of three: the checks' loop is faked, the rest is the wiring
    dgl = [{'id': 5, 'level': 200, 'size': 3, 'title': 'Ashen Crypt', 'max': 1}]
    for b in (A, B, C):
        b.answers['dungeon state'] = {'on': True, 'level': b.level, 'list': dgl}
        b.answers['gold'] = {'bank': 1000, 'money': 0, 'level': b.level}
        b.answers['party leave'] = {'ok': True}
    GC.pick_content = lambda state, persona, rng: ('dungeon', 'test pick')
    GC.group_aim = lambda rng, party=0: 3
    B.last = C.last = 'groupwait'
    seen = {}

    async def fake_play(io, name, cls, a, dg, partners, key='closed_dungeon', difficulty=1, title=None):
        seen.update(name=name, partners=list(partners), key=key, difficulty=difficulty, busy=dict(TX.DUNGEON_BUSY),
                    held=dict(hub.held), members=dict(TX.DUNGEON_MEMBERS), grun=B.grun is A.grun is not None,
                    hold=all(n in T.PARTY_BUSY for n in ('Tester Aaa', 'Tester Bbb', 'Tester Ccc')))
        A.helper['dungeon'] = {'inside': True, 'run': {'percent': 30}}
        await _real_sleep(0)
        B.on_text('You lose 300 hitpoints due to an attack by a Bone Knight.')
        B.deaths_at.append(time.monotonic())
        A.on_text('You gained 500 experience points.')
        B.on_text('Boss chest of Ashen Crypt: 0 gold to your bank.')
        A.on_text('Boss chest of Ashen Crypt: 900 gold to your bank, 1 Ruby.')
        A.answers['gold'] = {'bank': 1900, 'money': 0, 'level': 301}
        io.run_trace = {'won': True, 'members': 3, 'secs': 400, 'faults': [], 'title': 'Ashen Crypt'}
        return TX.Result(key, name, cls, TX.PASS, 'cleared')
    TX.dungeon_play = fake_play
    clock = {'until': time.monotonic() + 60, 'stop': False}
    eq(asyncio.run(A.do_grouprun(clock)), True, 'the run was played')
    eq((seen['name'], seen['partners'], seen['key'], seen['difficulty']), ('Tester Aaa', ['Tester Bbb', 'Tester Ccc'], 'closed_dungeon', 1),
       'the checks\' loop with its group, the retreat rules of closed_dungeon, the ladder\'s difficulty')
    eq(seen['busy'], {5: 'Tester Aaa'}, 'the dungeon held for the run')
    eq(seen['held'], {'Tester Bbb': 'Tester Aaa', 'Tester Ccc': 'Tester Aaa'}, 'its members held by it')
    eq(seen['members'], {'Tester Bbb': 'Tester Aaa', 'Tester Ccc': 'Tester Aaa'}, 'the checks know the members')
    ok(seen['grun'] and seen['hold'], 'the run\'s texts shared, PARTY_BUSY holds all three')
    eq((hub.held, dict(TX.DUNGEON_BUSY), A.grun, B.grun), ({}, {}, None, None), 'all let go after the run')
    ok(not any(n in T.PARTY_BUSY for n in ('Tester Aaa',)), 'the leader is free')
    ok(B.want_back and A.want_back, 'back to a hunt after it')
    gs = res.d['groupruns']
    row = gs['runs']['dungeon 1']
    eq((row['started'], row['cleared']), (1, 1), 'a cleared run')
    eq(gs['deaths'], {'a monster (Bone Knight)': 1}, 'the member\'s death by its cause')
    eq((gs['rewards']['gold'], gs['rewards']['xp'], gs['rewards']['levels']), (900, 500, 1), 'the rewards before and after')
    ok('a loot chest empty' in gs['findings'], 'the member\'s empty chest is a finding')
    eq(gs['roles'], {'dps': 1, 'tank': 1, 'healer': 1}, 'a tank and a healer')
    eq(hub.ladder('Tester Aaa').at(5), 2, 'the ladder climbs after a clear')
    eq(hub.ladder('Tester Bbb').at(5), 2, 'the members\' too')
    eq(hub.counts('Tester Bbb')['day'].get('dungeon'), 1, 'the run counts for each bot')
    ok(any(p[:1] == b'\xa7' for p in A.conn.out), 'the party is left after the run')
    ok("GC.report_lines(res['groupruns'])" in open(T.__file__, encoding='utf-8').read(), 'the report of testers.py adds the section')

    # a refused run: the queue said no, nothing was started
    async def refused_play(io, name, cls, a, dg, partners, key='closed_dungeon', difficulty=1, title=None):
        A.recent.append('You need level 200 to enter.')
        return TX.Result(key, name, cls, TX.SKIP, 'the queue refused the bot (level, a cooldown, a fight or the dungeon\'s own rule)')
    TX.dungeon_play = refused_play
    GC.group_aim = lambda rng, party=0: 1
    eq(asyncio.run(A.do_grouprun(clock)), None, 'not judged: nothing ran')
    eq(gs['runs']['dungeon 1']['refused'], 1, 'counted as refused')
    ok('the entrance refused a tester whose level is right' in gs['findings'], 'a level 300 bot refused by a level 200 dungeon')
    ok(any('queue refused' in k for k in gs['skips']), 'the skip reason kept')

    # closed switch off: no dungeon, the pick says why
    GC.pick_content = saved_pick
    for b in (A,):
        b.answers['dungeon state'] = {'on': False, 'level': 300, 'list': dgl}
    A.persona = {'main': 'social', 'mix': {'social': 1.0}}
    hub.counts('Tester Aaa')['day'].update({'rift': 99, 'tower': 99, 'descent': 99, 'pocket': 99})
    eq(asyncio.run(A.do_grouprun(clock)), None, 'nothing to run')
    ok(gs['closed_off'] >= 1, 'the closed switch off is counted')
    ok(any('closed switch is off' in k for k in gs['skips']), 'and named')

    # a late member is left out
    GC.pick_content = lambda state, persona, rng: ('dungeon', 'test pick')
    GC.group_aim = lambda rng, party=0: 3
    GC.GATHER_WAIT = 0.05
    A.answers['dungeon state'] = {'on': True, 'level': 300, 'list': dgl}
    B.last, C.last = 'groupwait', 'hunt'
    TX.dungeon_play = fake_play
    asyncio.run(A.do_grouprun(clock))
    eq(seen['partners'], ['Tester Bbb'], 'a member that did not come is left out')

    # the raid: the checks' one raid slot is left as it was
    TX.RAID_TURN.update({'by': None, 'done': 'Someone'})
    for b in (A, B):
        b.level = 900
        b.answers['raid state'] = {'on': True, 'level': 900, 'minLevel': 800, 'minPlayers': 1, 'portal': {'x': 1, 'y': 1, 'z': 7}, 'bosses': 3}
    A.answers['dungeon state'] = {'on': True, 'level': 900, 'list': dgl}
    GC.pick_content = lambda state, persona, rng: ('raid', 'test pick')
    saved_raid = TX.raid_play
    raid_seen = {}

    async def fake_raid(io, name, cls, a, partners):
        raid_seen.update(turn=dict(TX.RAID_TURN), partners=list(partners))
        TX.RAID_TURN['done'] = name
        io.run_trace = {'bosses': 3, 'killed': 1, 'members': 2, 'faults': [], 'secs': 300}
        return TX.Result('closed_raid', name, cls, TX.PASS, 'played')
    TX.raid_play = fake_raid
    B.last = 'groupwait'
    try:
        asyncio.run(A.do_grouprun(clock))
    finally:
        TX.raid_play = saved_raid
    eq(raid_seen['turn'], {'by': 'Tester Aaa', 'done': None}, 'the raid slot taken for the run')
    eq(raid_seen['partners'], ['Tester Bbb'], 'two bots at most')
    eq(TX.RAID_TURN, {'by': None, 'done': 'Someone'}, 'the checks\' raid slot as it was')
    eq(gs['runs']['raid']['abandoned'], 1, 'one of three bosses: abandoned')

    # a member waits while held and is free when its leader is gone
    hub.held['Tester Ccc'] = 'Nobody Online'
    eq(asyncio.run(C.do_groupwait(clock)), None, 'not judged')
    ok('Tester Ccc' not in hub.held, 'a leader gone: the member is free')
finally:
    asyncio.sleep = _real_sleep
    TX.dungeon_play, GC.pick_content, GC.group_aim, GC.GATHER_WAIT = saved_play, saved_pick, saved_aim, saved_gather
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

for f in FAILS:
    print('FAIL ' + f)
print('tester_groupcontent_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
