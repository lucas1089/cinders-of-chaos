#!/usr/bin/env python3
"""Tests of tester_codex.py (O813, server/README.md "Bots use the Codex and achievements (O813)"): the Lua literal reader on the real Codex,
achievement list and pt-BR tables, the Codex pick by need and its text, link and pt-BR rules, the Bestiary watch (own kills against the
`kill` pushes, discoveries, backwards), the achievement book (own counts, at target and not granted, granted twice, backwards, broken and
English texts to a pt-BR bot), the goal pick and its score bonus, titles, rewards, the needs, the lines and the report; the public lists
that leave testers out; then the wiring in testers.py on fake bots: a look at the achievements with a goal and a title, an unlock in chat,
own kills against the Bestiary, a Codex look, the decision, the staff map and the report.

Run: python3 -I server/tools/tester_codex_test.py (standard library only; no server)."""
import asyncio
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_codex as CDX  # noqa: E402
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


# ---------------------------------------------------------------- the Lua literal reader
eq(CDX.lua_table('return {a = 1, b = "x\\"y", [3] = true, ["k k"] = {1, 2.5, -3}, c = nil}'),
   {'a': 1, 'b': 'x"y', 3: True, 'k k': [1, 2.5, -3], 'c': None}, 'names, quoted keys, lists, numbers, escapes')
eq(CDX.lua_table('local X = 3\nreturn { -- c\n items = orbs(5, 1), n = X, s = "a" .. "b", t = {1, 2} }'),
   {'items': None, 'n': None, 's': None, 't': [1, 2]}, 'a call, a local and an expression are no literal; comments skipped')
eq(CDX.lua_table('x = 1'), None, 'no table: None')
d = CDX.load_codex()
ok(isinstance(d, dict), 'the real codex_data.lua reads')
ES = CDX.codex_entries(d)
ok(len(ES) > 200 and {'orbs', 'uniques', 'rift', 'lore'} <= {e['tab'] for e in ES}, 'the real Codex: %d entries over its tabs' % len(ES))
IDS = {e['id'] for e in ES}
eq([k for e in ES for k, _ in CDX.codex_problems(e, IDS)], [], 'the real Codex has no broken text or dead link')
PTK = CDX.pt_keys(CDX.CLIENT_PT_FILE)
ok(len(PTK) > 1000 and PTK.get('Powers') == 'Poderes', 'the client pt_br.lua keys')
eq([x for e in ES for x in CDX.codex_pt_problems(e, PTK)], [], 'the real Codex headings and tabs have pt-BR')
DEFS = CDX.load_achievements(os.path.join(HERE, '..'))
ok(len(DEFS) > 150 and DEFS['level_50']['stat'] == 'level' and DEFS['level_50']['target'] == 50, 'the real achievement list (%d)' % len(DEFS))
ok(DEFS['level_500']['reward'] and not DEFS['level_50']['reward'], 'which ones carry a reward')
SPT = CDX.pt_keys(os.path.join(HERE, '..', CDX.SERVER_PT_FILE))
eq([i for i, x in DEFS.items() if x['name'] not in SPT], [], 'every achievement name has pt-BR')
eq(CDX.load_achievements('/nonexistent'), {}, 'no server folder: no list')
eq(CDX.load_codex('/nonexistent/codex_data.lua'), None, 'no client file: no Codex')

# ---------------------------------------------------------------- the Codex rules
E1 = {'tab': 'orbs', 'tab_name': 'Orbs', 'id': 'orb:x', 'name': 'Orb of X', 'items': [29856],
      'sections': [{'h': 'Orbs', 'p': ['Rolls %s modifiers.'], 'links': ['orb:y']}, {'missing': 'orbs:gone'}]}
eq(kinds(CDX.codex_problems(E1, {'orb:x'})), ['a Codex page that names something missing', 'a Codex text with a template left in it'],
   'a template, a dead link and a missing shared section')
eq(CDX.codex_problems(dict(E1, sections=[{'h': 'Orbs', 'p': ['Nil damage is fine? no: nothing']}]), {'orb:x'}), [], 'a plain text passes')
eq(kinds(CDX.codex_problems(dict(E1, name=None, sections=[]), set())), ['a Codex entry without a name'], 'no name')
eq(CDX.codex_key('Cap: at most 15% from 3 items.'), 'Cap: at most %s%% from %s items.', 'the tr() key of codextext.lua')
eq(kinds(CDX.codex_pt_problems({'tab': 'x', 'tab_name': 'Zzz Tab', 'id': 'a', 'sections': [{'h': 'Em português'}]}, {})),
   ['a Codex text without pt-BR'], 'an English heading with no pt-BR key; one already in pt-BR passes')
rng = random.Random(3)
eq(CDX.codex_pick(ES, ('item', 29856), rng)['items'].count(29856), 1, 'the entry of the item it found (by server id)')
ok(CDX.codex_pick(ES, ('system', 'rift'), rng)['tab'] == 'rift', 'a system: its tab')
_m = CDX.codex_pick(ES, ('class', 'Ranger'), rng)
ok(_m is None or 'ranger' in CDX.entry_text(_m), 'its class: an entry that names it')
eq(CDX.codex_pick(ES, ('monster', 'Zzyzx Qwerty'), rng), None, 'nothing for an unknown monster')
_one = [e for e in ES if e['tab'] == 'gems'][:2]
_read = [(_one[0]['tab'], _one[0]['id'])]
eq(CDX.codex_pick(_one, ('system', 'gem'), rng, _read)['id'], _one[1]['id'], 'an entry not read yet first')
eq(CDX.broken('Deals {damage} fire'), '{damage}', 'a {name} left')
eq(CDX.broken('Vanilla'), None, 'a word with nil inside is no nil')

# ---------------------------------------------------------------- the Bestiary watch
W = CDX.BestiaryWatch()
ok(not W.on_list({'first': True, 'last': False, 'rows': [[1, 'Ghoul', 'undead', 'easy', 30, 4, 0, 0]]}), 'a first chunk: not complete')
ok(W.on_list({'first': False, 'last': True, 'rows': [[2, 'Rat', 'beast', 'easy', 5, 30, 2, 21]]}), 'the last chunk: complete')
eq((W.by_name['ghoul'], W.kills[2], W.stage[2]), (1, 30, 2), 'the rows by name')
W.on_own_kill('Ghoul', 100.0)
eq(W.on_push({'id': 1, 'kills': 5, 'stage': 0, 'next': 10}, 101.0), [], 'its kill counted')
eq(W.due(200.0), [], 'nothing pending after the push')
W.on_own_kill('Ghoul', 300.0)
eq(kinds(W.due(300.0 + CDX.KILL_WAIT + 1)), ['a Bestiary kill not counted'], 'no push for its own kill: a finding')
eq(W.on_own_kill('Renamed Rift Thing', 400.0), None, 'a name the Bestiary does not list: no expectation')
eq(kinds(W.on_push({'id': 1, 'kills': 10, 'stage': 0, 'next': 10}, 402.0)), ['a Bestiary entry not discovered at its stage'], 'kills at the first stage, undiscovered')
eq(W.on_push({'id': 1, 'kills': 11, 'stage': 1, 'next': 50}, 403.0), [], 'discovered')
eq(W.discovered, 1, 'the bot counted a discovery')
eq(kinds(W.on_push({'id': 2, 'kills': 3, 'stage': 1, 'next': 9}, 404.0)), ['progress going backwards'], 'kills and stage went down')
eq(kinds(W.on_push({'id': 'x'}, 405.0)), ['a Bestiary answer that is not readable'], 'a broken push')
# O823: the server sends the push at the death, the loot filter's `kill` after the loot: the push comes first
W2 = CDX.BestiaryWatch()
W2.on_list({'first': True, 'last': True, 'rows': [[7, 'Urzog', 'humanoid', 'hard', 90, 9, 1, 0]]})
eq(W2.on_push({'id': 7, 'kills': 10, 'stage': 1, 'next': 50}, 500.0), [], 'O823: the push before the own kill')
eq(W2.on_own_kill('Urzog', 500.3), 7, 'O823: the own kill after its push')
eq(W2.due(500.3 + CDX.KILL_WAIT + 1), [], 'O823: a push that came first counts the kill (was: "stays at 10 kills")')
W2.on_push({'id': 7, 'kills': 11, 'stage': 1, 'next': 50}, 600.0)   # a party member's kill: no own kill follows
W2.on_own_kill('Urzog', 600.0 + CDX.KILL_WAIT + 5)                  # an own kill much later: that push is too old
eq(kinds(W2.due(600.0 + 2 * CDX.KILL_WAIT + 6)), ['a Bestiary kill not counted'], 'O823: an old push does not cover a later kill')
# O823: goblin_kills counts the treasure goblins of the config only (achievements.lua isGoblinName)
ok(CDX.is_goblin('Treasure Goblin') and CDX.is_goblin('gem goblin') and CDX.is_goblin('Shard Goblin'), 'O823: the treasure goblins')
ok(not CDX.is_goblin('Mountain Goblin') and not CDX.is_goblin('Mechanic Goblin') and not CDX.is_goblin('Goblin Leader'), 'O823: a hunt goblin is not one')

# ---------------------------------------------------------------- the achievement book
B = CDX.AchBook()
eq(B.on_list({'first': True, 'last': False, 'rows': [{'i': 'level_50', 'v': 40, 't': 50, 'u': 0, 'n': 'Blooded'}]}), None, 'chunks wait for the last')
ROWS = B.on_list({'first': False, 'last': True, 'rows': [{'i': 'deaths_50', 'v': 2, 't': 50, 'u': 0, 'n': 'Death Is a Teacher', 'c': 'secrets'}]})
eq(sorted(ROWS), ['deaths_50', 'level_50'], 'the complete rows')
B.level_at[40] = 0.0
eq(CDX.read_problems(B, ROWS, DEFS, 10.0, 40), [], 'a first read: nothing')
R2 = {'level_50': {'i': 'level_50', 'v': 50, 't': 50, 'u': 0, 'n': 'Blooded', 'c': 'combat'},
      'deaths_50': {'i': 'deaths_50', 'v': 1, 't': 50, 'u': 0, 'n': 'Death Is a Teacher %s', 'c': 'secrets'}}
B.level_at[50] = 20.0
B.own['deaths'] = 3
f = CDX.read_problems(B, R2, DEFS, 30.0, 50)
eq(kinds(f), ['an achievement text with a template left in it', 'progress going backwards'], 'backwards and a %s, the grace still running')
f = CDX.read_problems(B, R2, DEFS, 30.0 + CDX.GRANT_GRACE + CDX.OWN_GRACE, 50)
ok('an achievement condition met but not granted' in kinds(f), 'at its target past the grace, and its own level past it: not granted')
ok('an achievement counter behind the bot\'s own count' in kinds(f), 'it died 3 times, the server counted less')
f2 = CDX.read_problems(B, R2, DEFS, 500.0, 50)
eq([k for k in kinds(f2) if 'not granted' in k or 'behind' in k], [], 'each such finding once')
eq(CDX.server_stats({'level_50': {'v': 3, 'u': 9}}, DEFS), {'level': 50}, 'an unlocked row says at least its target')
# O832: bestiary_known shows at most its largest target: a bot past it counts on, the server value stays; no finding
_bk = [i for i, d in DEFS.items() if d.get('stat') == 'bestiary_known']
ok(_bk, 'an achievement counts bestiary_known')
_top = CDX.stat_top(DEFS, 'bestiary_known')
eq(_top, max(DEFS[i]['target'] for i in _bk), 'the largest target of the stat')
B3 = CDX.AchBook()
_r3 = {i: {'i': i, 'v': _top - 1, 't': DEFS[i]['target'], 'u': 0, 'n': DEFS[i]['name']} for i in _bk}
CDX.read_problems(B3, _r3, DEFS, 0.0, 50)
B3.own['bestiary_known'] = 9
_r3b = {i: dict(r, v=min(_top, DEFS[i]['target']), u=0) for i, r in _r3.items()}
eq([k for k in kinds(CDX.read_problems(B3, _r3b, DEFS, CDX.OWN_GRACE + 1, 50)) if 'behind' in k], [], 'O832: the server at the cap is no counter behind')
B4 = CDX.AchBook()
CDX.read_problems(B4, _r3, DEFS, 0.0, 50)
B4.own['bestiary_known'] = 9
_r4 = {i: dict(r, v=_top - 1) for i, r in _r3.items()}
ok('an achievement counter behind the bot\'s own count' in kinds(CDX.read_problems(B4, _r4, DEFS, CDX.OWN_GRACE + 1, 50)), 'below the cap a counter that did not move is still a finding')
# O832: a push before the list was read: the bot does not know the stage before, no discovery counted
W5 = CDX.BestiaryWatch()
W5.on_push({'id': 9, 'kills': 300, 'stage': 3, 'next': 0}, 1.0)
eq(W5.discovered, 0, 'O832: a push before the list counts no discovery')
W5.on_list({'first': True, 'last': True, 'rows': [[9, 'Bat', 'beast', 'easy', 5, 300, 3, 0], [10, 'Wolf', 'beast', 'easy', 9, 0, 0, 0]]})
W5.on_push({'id': 10, 'kills': 1, 'stage': 1, 'next': 25}, 2.0)
eq(W5.discovered, 1, 'an entry the list showed undiscovered: one discovery')
# granted twice, reward texts
B2 = CDX.AchBook()
B2.rows = {'level_50': {'i': 'level_50', 'u': 123}}
eq(kinds(B2.on_unlock({'id': 'level_50', 'name': 'Blooded'}, 0)), ['an achievement granted twice'], 'an unlock of one it has')
eq(B2.on_unlock({'id': 'level_100', 'name': 'X'}, 0), [], 'a first unlock')
eq(kinds(B2.on_unlock({'id': 'level_100', 'name': 'X'}, 0)), ['an achievement granted twice'], 'the same unlock twice')
eq(kinds(CDX.reward_problems(['Achievement unlocked: X (+5 points). The reward could not be given; tell the staff.'])),
   ['a reward claimed but not given'], 'the server says it could not give the reward')
eq(CDX.reward_problems(['Conquista desbloqueada: X. Recompensa: 5 orbes.']), [], 'a reward given')
# pt-BR
B3 = CDX.AchBook()
f = CDX.read_problems(B3, {'level_50': {'i': 'level_50', 'v': 1, 't': 50, 'u': 0, 'n': 'Blooded', 'd': 'Alcance o nível 50.'}}, DEFS, 0.0, 1,
                      True, SPT)
eq(kinds(f), ['a pt-BR text shown in English'], 'a pt-BR bot sees the English name although pt-BR has one')
f = CDX.read_problems(CDX.AchBook(), {'level_50': {'i': 'level_50', 'v': 1, 't': 50, 'u': 0, 'n': 'Blooded', 'd': 'Reach level 50.'}},
                      DEFS, 0.0, 1, True, {})
eq(kinds(f), ['an achievement text without pt-BR'], 'no pt-BR key at all')
eq(CDX.read_problems(CDX.AchBook(), {'x': {'i': 'x', 'h': 1, 'n': '???', 'v': 0, 't': 0}}, DEFS, 0.0, 1, True, SPT), [], 'a hidden row says nothing')

# ---------------------------------------------------------------- goals, titles, needs
eq(CDX.stat_need('kills_rare'), 'hunt', 'kills: the hunt')
eq((CDX.stat_need('party_kills'), CDX.stat_need('arena1v1_wins'), CDX.stat_need('raid_clears'), CDX.stat_need('bestiary_tasks')),
   ('party', 'pvp', 'grouprun', 'quest'), 'the needs that move the counters')
eq(CDX.stat_need('season_hc_level'), None, 'a season mode counter: no need moves it')
_rows = {'level_100': {'i': 'level_100', 'c': 'combat', 'v': 90, 't': 100, 'u': 0, 'n': 'Threshold'},
         'arena_1': {'i': 'arena_1', 'c': 'pvp', 'v': 0, 't': 50, 'u': 0, 'n': 'Gladiator'},
         'level_50': {'i': 'level_50', 'c': 'combat', 'v': 50, 't': 50, 'u': 7, 'n': 'Blooded'}}
_defs = {'level_100': {'stat': 'level'}, 'arena_1': {'stat': 'arena1v1_wins'}, 'level_50': {'stat': 'level'}}
_g = [CDX.pick_goal(_rows, _defs, {'main': 'hunter'}, random.Random(i)) for i in range(20)]
eq({g[0] for g in _g}, {'level_100'}, 'a near one: never one unlocked, never one at 0 of a big target')
eq(_g[0][2], 'hunt', 'it is worked toward by hunting')
eq(CDX.pick_goal(_rows, _defs, {'main': 'hunter'}, random.Random(1), ('level_100', 'Threshold', 'hunt', 0, 100))[3], 90, 'the goal is kept, its numbers fresh')
eq(CDX.pick_goal({}, _defs, None, random.Random(1)), None, 'nothing to chase')
_s = {'hunt': (50.0, 'at its hunt'), 'shop': (10.0, 's')}
CDX.goal_boost(_s, _g[0])
eq(_s['hunt'][0], 50.0 + CDX.GOAL_BONUS, 'the hunt scores more')
ok('toward the achievement Threshold' in _s['hunt'][1], 'and says why')
ok('Threshold' in CDX.goal_words(_g[0]), 'the staff map words')
_st = {'heldTitles': [{'text': 'Veteran'}, {'text': 'Bossbreaker'}], 'titles': [{'text': 'Veteran'}], 'activeTitle': ''}
eq(CDX.title_pick(_st, None, random.Random(1)), 'Veteran', 'an achievement title it holds first')
eq(CDX.title_pick(dict(_st, activeTitle='Veteran'), None, random.Random(1)), 'Bossbreaker', 'not the one it wears')
eq(CDX.title_pick({'heldTitles': []}, None, random.Random(1)), None, 'no title held')
eq(CDX.title_problems('Veteran', {'activeTitle': 'Veteran'}, []), [], 'worn')
eq(kinds(CDX.title_problems('Veteran', {'activeTitle': ''}, ['You do not hold the title "Veteran".'])), ['a title refused although earned'], 'refused')
eq(CDX.title_problems('Veteran', None, []), [], 'no answer: no verdict')
_p = {'main': 'explorer', 'mix': {'explorer': 0.7, 'hunter': 0.1, 'trader': 0.1, 'social': 0.1}}
_h = {'main': 'hunter', 'mix': {'explorer': 0.1, 'hunter': 0.7, 'trader': 0.1, 'social': 0.1}}
eq(CDX.needs({'free': False}), {}, 'held by a check: nothing')
eq(CDX.needs({'fight': True}), {}, 'in a fight: nothing')
n1 = CDX.needs({'now': 1000, 'since_login': 10, 'news': 'monster'}, _p)
ok(n1['codex'][0] > CDX.needs({'now': 1000, 'since_login': 10, 'news': 'monster'}, _h)['codex'][0], 'an explorer reads more')
ok('achieve' not in n1, 'no look at the achievements right after the login')
ok(CDX.needs({'now': 1000, 'since_login': 200}, _h)['achieve'][0] >= 40, 'the first look after the login')
ok(CDX.needs({'now': 1000, 'ach_at': 900, 'level_up': True, 'codex_at': 999}, _h)['achieve'][0] >= 35, 'a level up: a look again')
eq(CDX.needs({'now': 1000, 'ach_at': 990, 'codex_at': 999}, _h), {}, 'both looked at just now')
eq(CDX.needs({'now': 1000, 'ach_at': 990, 'codex_at': None, 'has_codex': False}, _h), {}, 'no Codex file: no Codex need')
for k in CDX.LINES:
    ok(k in SOC.LINES and SOC.LINES[k]['pt'] and SOC.LINES[k]['en'], 'the line %s is a line of the talk' % k)

# ---------------------------------------------------------------- the public lists leave testers out (item 4)
def src(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as fh:
        return fh.read()


ok('isTesterGuid' in src('server/data/scripts/chaos/leaderboard.lua'), 'the leaderboards skip tester characters')
ok('isTester' in src('server/data/scripts/chaos/records.lua'), 'records and their firsts skip tester characters')
ok('isTesterGuid' in src('server/data/scripts/chaos/chronicle.lua'), 'the Chronicle skips tester characters')
ok('chaos_tester_sql' in src('website/overlay/plugins/chaos/character_lib.php'), 'the character page (its achievements) hides tester characters')
_ach = src('server/data/scripts/chaos/achievements.lua')
ok('broadcast' not in _ach.lower(), 'an unlock is told to the player alone (no broadcast)')
ok("LIKE '%\\\\_player\\\\_id'" in src('server/tools/testers.py') or 'player_id' in src('server/tools/testers.py'), 'the cleanup takes every player_id table')

# ---------------------------------------------------------------- the report
_st = CDX.new_stats()
_st['bots'], _st['ach']['earned'] = 2, 1
CDX.count(_st['ach']['goals'], 'Threshold')
_lines = CDX.report_lines(_st)
eq(_lines[0], '== Codex and achievements (O813)', 'the report section')
ok(any('Threshold 1' in x for x in _lines) and any('earned 1' in x for x in _lines), 'goals and unlocks in the report')
eq(CDX.report_lines(None), [], 'no numbers: no section')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

CDX.LIST_WAIT = 0.4
CDX.TITLE_CHANCE = 1.0
T.TE.human_pause = lambda rng, lo=0.3, hi=2.0: 0.0


class Args:
    host = '10.0.0.1'
    ops = {'achievements': 250, 'bestiary': 253, 'lootfilter': 238, 'displayScale': 157}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    checks = False
    keystones = False
    server_dir = os.path.join(HERE, '..')
    ach_defs = DEFS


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

A = mk(1, 'Tester Aaa', 60)
ok(A.codex_free(), 'a walking bot opens its windows')
T.PARTY_BUSY.update(['Tester Aaa'])
ok(not A.codex_free(), 'a bot a party check holds: left alone')
T.PARTY_BUSY.clear()
for flag in ('closed', 'journey', 'video'):
    ok(not mk(20, 'Tester Zzz').__class__(20, {'account': 'x', 'password': 'x', 'name': 'Tester Zzz', 'level': 1, 'class': 'Ranger'},
                                           type('AX', (Args,), {flag: True})(), 1, res, {'rotation': [], 'heal': None}).codex_free(),
       '%s run: no Codex, no achievements' % flag)
ok(not T.TesterBot(21, {'account': 'x', 'password': 'x', 'name': 'Tester Yyy', 'level': 1, 'class': 'Ranger'},
                   type('AT', (Args,), {'walk': False})(), 1, res, {'rotation': [], 'heal': None}).codex_free(), 'a --teleports run: none')

ACH_ROWS = [{'i': 'level_50', 'c': 'combat', 'v': 60, 't': 50, 'u': 0, 'n': 'Blooded', 'd': 'Reach level 50.'},
            {'i': 'level_100', 'c': 'combat', 'v': 60, 't': 100, 'u': 0, 'n': "Ascendant's Threshold", 'd': 'Reach level 100.'},
            {'i': 'level_300', 'c': 'combat', 'v': 300, 't': 300, 'u': 5, 'n': 'Veteran of the Wastes', 'ti': 'Veteran'}]
STATE = {'heldTitles': [{'text': 'Veteran'}], 'titles': [{'text': 'Veteran'}], 'activeTitle': ''}
BEAST = [[1, 'Ghoul', 'undead', 'easy', 30, 4, 0, 0]]


def ach_get(d, bot):
    bot.codex_ext(250, {'action': 'state', 'data': dict(STATE)})
    bot.codex_ext(250, {'action': 'list', 'data': {'first': True, 'last': True, 'rows': [dict(r) for r in ACH_ROWS]}})
    return {'action': 'state', 'data': STATE}


def beast_list(d, bot):
    bot.codex_ext(253, {'action': 'list', 'data': {'first': True, 'last': True, 'rows': [list(r) for r in BEAST]}})


def title(d):
    STATE['activeTitle'] = d['title']


A.fake_answers = {('achievements', 'get'): lambda d: ach_get(d, A), ('bestiary', 'list'): lambda d: beast_list(d, A),
                  ('achievements', 'title'): title}
said = []
A.talk = lambda kind, channel='say', to=None, **kw: said.append((kind, kw.get('what'))) or 'x'
A.codex_of()['login_at'] = time.monotonic() - 200
ok('achieve' in A.codex_needs(time.monotonic()), 'after the login: a look at the achievements is a need')
ok('achieve' in [A.decide(time.monotonic())[0] for _ in range(40)], 'the act loop picks it')
A.codex['ach_at'] = None
A.talker_of().lang = 'en'
A.rng = lambda: random.Random(2)
eq(asyncio.run(A.do_achieve(clock)), True, 'a look at the achievements')
eq([r[:2] for r in REQS['Tester Aaa'][:2]], [('bestiary', 'list'), ('achievements', 'get')], 'the Bestiary list, then the achievement list')
st = res.d['codex']
eq((st['bots'], st['ach']['looks']), (1, 1), 'counted')
ok(A.codex_goal() and A.codex_goal()[0] == 'level_100' and A.codex_goal()[2] == 'hunt', 'it chases level 100 by hunting')
ok(('achievements', 'title', {'title': 'Veteran'}) in REQS['Tester Aaa'], 'the title it earned is worn')
eq((st['titles']['worn'], A.codex['book'].title), (1, 'Veteran'), 'and read back')
ok(('title_on', 'Veteran') in said, 'said in chat')
# the decision: the hunt scores more while it chases; the staff map names the goal
_sc = {'hunt': (40.0, 'at its hunt')}
T.CDX.goal_boost(_sc, A.codex_goal())
eq(_sc['hunt'][0], 40.0 + CDX.GOAL_BONUS, 'the goal adds to the hunt')
v = T.BL.decision_view('hunt', 'at its hunt', 50, chase=CDX.goal_words(A.codex_goal()))
ok("Ascendant's Threshold" in v['why'], 'the staff map shows the achievement it chases')
eq(T.BL.decision_view('achieve', '', 40)['goal'], 'Achievements', 'the staff map goal')
# level 50 at its target and not granted: a finding after the grace
A.codex['book'].level_at = {60: time.monotonic() - 999}
A.codex['book'].at_target['level_50'] = time.monotonic() - 999
asyncio.run(A.do_achieve(clock))
ok('an achievement condition met but not granted' in st['findings'], 'level 60, Blooded still locked: a finding')
# an unlock: said in chat, the reward text, granted twice
A.recent, A.recent_n = ['Achievement unlocked: Hardened (+10 points). The reward could not be given; tell the staff.'], 1
A.codex_ext(250, {'action': 'unlock', 'data': {'id': 'level_200', 'name': 'Hardened', 'points': 10}})
eq(st['ach']['earned'], 1, 'the unlock counted')
A.codex['unlock_at'] = time.monotonic() - 10
A.codex_tick(time.monotonic())
ok('a reward claimed but not given' in st['findings'], 'the reward the server could not give: a finding')
A.codex_ext(250, {'action': 'unlock', 'data': {'id': 'level_200', 'name': 'Hardened', 'points': 10}})
ok('an achievement granted twice' in st['findings'], 'the same unlock twice: a finding')
ok(A.codex['unlocked'], 'an unlock brings the next look forward')
# its own kills against the Bestiary
A.codex_ext(238, {'action': 'kill', 'data': {'k': 1, 'm': 'Ghoul', 'items': [{'n': 1, 'nm': 'gold coin'}]}})
eq((st['bestiary']['own_kills'], A.codex['news'] in ('monster', 'item')), (1, True), 'its own kill: something new for the Codex')
A.codex_ext(253, {'action': 'kill', 'data': {'id': 1, 'kills': 5, 'stage': 0, 'next': 10}})
A.codex_tick(time.monotonic() + 60)
ok('a Bestiary kill not counted' not in st['findings'], 'the kill was counted')
A.codex_ext(238, {'action': 'kill', 'data': {'k': 2, 'm': 'Ghoul', 'items': []}})
A.codex_tick(time.monotonic() + 60)
ok('a Bestiary kill not counted' in st['findings'], 'a kill with no push: a finding')
A.codex_ext(253, {'action': 'kill', 'data': {'id': 1, 'kills': 10, 'stage': 1, 'next': 50}})
eq((st['bestiary']['discovered'], A.codex['book'].own['bestiary_known']), (1, 1), 'a discovery seen and counted by the bot')
A.codex_event('death')
eq(A.codex['book'].own['deaths'], 1, 'its own deaths counted')
# a Codex look after a new monster: the item Codex and the Bestiary entry
A.codex['news'], A.codex['monster'] = 'monster', 'Ghoul'
A.fake_answers[('bestiary', 'entry')] = {'action': 'entry', 'data': {'id': 1, 'name': 'Ghoul', 'diffName': 'Easy', 'loot': [{'name': None}]}}
eq(asyncio.run(A.do_codex(clock)), True, 'a look in the Codex')
ok(('bestiary', 'entry', {'id': 1}) in REQS['Tester Aaa'], 'the Bestiary entry of the new monster')
ok('a Bestiary entry that names something missing' in st['findings'], 'a loot row without a name: a finding')
eq(st['codex']['looks'], 1, 'counted')
# a pt-BR bot asks in pt-BR and goes back to English
P = mk(2, 'Tester Bbb', 60)
P.fake_answers = {('achievements', 'get'): lambda d: ach_get(d, P), ('bestiary', 'list'): lambda d: beast_list(d, P)}
P.talker_of().lang = 'pt'
P.rng = lambda: random.Random(0)
asyncio.run(P.do_achieve(clock))
_hellos = [b for b in P.conn.out if b[:2] == b'\x32\x9d']
ok(len(_hellos) == 2 and b'pt-BR' in _hellos[0] and b'"en"' in _hellos[1], 'the hello in pt-BR, then English')
ok('a pt-BR text shown in English' in st['findings'], 'the English name to a pt-BR bot: a finding')
eq(st['ach']['pt_reads'], 1, 'one look in pt-BR')
# no answer: a failure, no crash
E = mk(3, 'Tester Ccc')
E.fake_answers = {}
eq(asyncio.run(E.do_achieve(clock)), False, 'no achievement list: a failure')
ok(any(k.startswith('achieve:') for k in res.d['failures']), 'counted with its reason')
# the report of the run
_src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
ok("CDX.report_lines(res['codex'])" in _src, 'the report has the O813 section')
ok(any(x.startswith('== Codex and achievements (O813)') for x in CDX.report_lines(res.d['codex'])), 'the section of this run')

for f in FAILS:
    print('FAIL ' + f)
print('tester_codex_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
