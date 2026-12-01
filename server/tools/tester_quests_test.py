#!/usr/bin/env python3
"""Tests of tester_quests.py (O806, server/README.md "Bots do quests and talk with NPCs (O806)"): the quest log (the pick by level and
personality, a started quest looked at again, the put-aside rules and their reasons, no loop of the same refusal), the needs, the NPC talk
(the greeting, the keywords followed, the turn cap, the yes / no answers, the loop), the text, window, trip, step and reward findings, the
NPCs shared out by region, the report and the names rule; then the wiring in testers.py on fake bots: a talk with a fake NPC (its lines in
talk packets, a window that never closes, a trip that charges and does not move), the next NPC picked, a main quest step played at its NPC,
a step the NPC accepts and the quest does not count, a quest put aside for its level, the act loop's scores and the staff map.

Run: python3 -I server/tools/tester_quests_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_quests as TQ  # noqa: E402
import tester_explore as TE  # noqa: E402
import tester_social as SOC  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


HUNTER = {'main': 'hunter', 'mix': {'explorer': 0.05, 'hunter': 0.85, 'trader': 0.05, 'social': 0.05}}
EXPLORER = {'main': 'explorer', 'mix': {'explorer': 0.85, 'hunter': 0.05, 'trader': 0.05, 'social': 0.05}}
SOCIAL = {'main': 'social', 'mix': {'explorer': 0.05, 'hunter': 0.05, 'trader': 0.05, 'social': 0.85}}

# ---------------------------------------------------------------- the quest log: level, pick by personality, determinism
q = TQ.QuestLog('Tester Aaa', 0)
eq([k for k in TQ.ORDER if q.available(k, 1, 0.0)], ['main', 'daily'], 'level 1: the main quest and the daily reward')
eq([k for k in TQ.ORDER if q.available(k, 100, 0.0)], ['main', 'tales', 'kill_task', 'daily', 'faction', 'ascension'], 'level 100: the ascension opens')
eq([k for k in TQ.ORDER if q.available(k, 500, 0.0)], list(TQ.ORDER), 'level 500: the spell quest too')
ok(all(TQ.QUESTS[k][1] is None or TQ.QUESTS[k][1][0].isupper() for k in TQ.ORDER), 'each quest names its NPC or a window')


def picks(persona, n=2000, level=100, member=False, seed=5):
    log = TQ.QuestLog('Tester X', 1, seed=seed)
    out = {}
    for _ in range(n):
        k = log.pick(level, persona, 0.0, member)
        out[k] = out.get(k, 0) + 1
    return out


h, e = picks(HUNTER), picks(EXPLORER)
ok(h['kill_task'] > max(v for k, v in h.items() if k != 'kill_task'), 'a hunter takes kill tasks most')
ok(e['kill_task'] < h['kill_task'] / 2, 'an explorer takes far fewer kill tasks')
ok(e['main'] > e['kill_task'] and e['tales'] > e['kill_task'], 'an explorer takes the story quests')
eq('kill_task' in picks(HUNTER, member=True), False, 'a party member leaves kill work to its leader')
eq(picks(HUNTER), picks(HUNTER), 'seeded: the same picks twice')
ok(picks(HUNTER, seed=6) != picks(HUNTER), 'another seed, other picks')
eq(TQ.QuestLog('A', 3).rng.random(), TQ.QuestLog('B', 3).rng.random(), 'the seed follows the bot index')

# ---------------------------------------------------------------- started, looked at again, put aside, never a loop
q = TQ.QuestLog('Tester Aaa', 0)
q.started('main', 4, 'kill 10 wolves', now=100.0)
ok(not q.available('main', 50, 100.0 + TQ.LOOK_S - 1) and q.available('main', 50, 100.0 + TQ.LOOK_S), 'a started quest: looked at after LOOK_S')
eq(q.due(), ['main'], 'it is due for a look')
log2 = TQ.QuestLog('Tester Y', 2, seed=1)
log2.started('tales', None, '', now=0.0)
log2.rows['tales']['look_at'] = 0.0
c = {}
for _ in range(2000):
    k = log2.pick(100, EXPLORER, 0.0)
    c[k] = c.get(k, 0) + 1
c2 = picks(EXPLORER, seed=1)
ok(c['tales'] / 2000.0 > c2['tales'] / 2000.0 + 0.05, 'a started quest counts double in the pick')
q.stepped('main', 5, 'step done')
eq((q.row('main')['state'], q.row('main')['steps'], q.row('main')['tries']), ('open', 1, 0), 'a step done: open again, tries reset')
q.aside('spell', 'needs level 500', 10.0, 'level', 500)
ok(not q.available('spell', 499, 10.0 ** 6) and q.available('spell', 500, 11.0), 'put aside for its level: opens again with the level')
eq(q.row('spell')['tries'], 0, 'a level wait is no failed try')
q.aside('tales', 'no answer', 10.0)
ok(not q.available('tales', 100, 10.0 + TQ.ASIDE_S - 1) and q.available('tales', 100, 10.0 + TQ.ASIDE_S), 'put aside: back after ASIDE_S')
for i in range(TQ.TRIES_MAX - 1):
    q.aside('tales', 'no answer', 10.0 + i)
ok(not q.available('tales', 100, 10.0 ** 9), 'TRIES_MAX failed tries: aside for the session, never a loop')
eq(q.row('tales')['why'], 'no answer', 'the reason is kept')
q.done('daily', 'claimed')
ok(not q.available('daily', 100, 10.0 ** 9), 'done: not taken again')
eq(q.open_count(100, 0.0), 4, 'open count: main (started, due), kill task, faction, ascension')
eq(TQ.QuestLog('Z', 0).pick(0, HUNTER, 0.0), None, 'level 0: no quest')

# ---------------------------------------------------------------- needs
st = {'open': 3, 'due': 0, 'since_quest': None, 'since_npc': None, 'npcs_left': 5}
nh, ne, ns = TQ.needs(st, HUNTER), TQ.needs(st, EXPLORER), TQ.needs(st, SOCIAL)
ok(ne['quest'][0] > nh['quest'][0] and ns['quest'][0] > nh['quest'][0], 'explorers and social bots score quests higher')
ok(ns['npc'][0] > nh['npc'][0], 'social bots talk to NPCs more')
eq(TQ.needs(dict(st, resting=True), SOCIAL), {}, 'resting: no quest, no talk')
eq(TQ.needs(dict(st, busy=True), SOCIAL), {}, 'a check holds the bot: nothing')
ok(TQ.needs(dict(st, member=True), SOCIAL)['quest'][0] < ns['quest'][0], 'a party member: half')
ok(TQ.needs(dict(st, due=1), HUNTER)['quest'][0] > nh['quest'][0], 'a started quest waiting raises the score')
eq('quest' in TQ.needs(dict(st, open=0), HUNTER), False, 'no open quest: no quest need')
eq('npc' in TQ.needs(dict(st, npcs_left=0, since_npc=10.0), HUNTER), False, 'every NPC of its share talked to: no talk need')
ok('npc' in TQ.needs(dict(st, npcs_left=0, since_npc=4 * TQ.NPC_EVERY), HUNTER), 'but now and then a greeting all the same')
ok(TQ.needs(dict(st, since_quest=10.0), HUNTER)['quest'][0] < TQ.needs(dict(st, since_quest=1000.0), HUNTER)['quest'][0], 'time raises it')
ok(max(v[0] for v in ns.values()) < 92, 'below an invite answer (92) of the party life')

# ---------------------------------------------------------------- what an NPC says
eq(TQ.keywords_of('Hello |PLAYERNAME|. I can tell you about the {oath}, {Quest} or {trade}. {oath}'), ['oath', 'quest', 'trade'], 'keywords')
eq(TQ.keywords_of('Bring {count} of them, {player}.'), [], 'placeholder names are no keywords')
eq(TQ.npc_text_finding('Welcome, Tester Aaa!'), None, 'a good line')
eq(TQ.npc_text_finding('You owe me nil gold.')[0], 'an NPC answer shows a Lua value', 'nil')
eq(TQ.npc_text_finding('table: 0x55d1c0a8')[0], 'an NPC answer shows a Lua value', 'a table')
eq(TQ.npc_text_finding('Bring me %s skins.')[0], 'an NPC answer shows a format placeholder', '%s')
eq(TQ.npc_text_finding('Hello |PLAYERNAME|!')[0], 'an NPC answer shows an unfilled name tag', '|PLAYERNAME|')
eq(TQ.npc_text_finding('Hello {name}!'), None, '{name} as a keyword is fine (an NPC offers "name")')
eq(TQ.npc_text_finding('Hello {player}!')[0], 'an NPC answer shows a template placeholder', '{player}')
eq(TQ.npc_text_finding("data/npc/lib/npc.lua:42: attempt to index a nil value")[0], 'an NPC answer shows a Lua error', 'a Lua error')
eq(TQ.npc_text_finding('The night is long and dark.'), None, 'no false hit on a plain word')
ok(TQ.question('Do you want to travel to Emberfall for 120 gold?'), 'a yes / no question')
ok(TQ.question('Will you take the oath? {yes}'), '{yes} offered')
ok(not TQ.question('What is your name?'), 'not a yes / no question')
eq(TQ.cost_of('It costs 1.200 gold.'), 1200, 'a price with a thousands dot')
r1 = random.Random(1)
eq(TQ.answer_to('Do you want to travel to Emberfall for 120 gold?', r1, gold=50)[0], 'no', 'a trip the bot cannot pay: no')
eq(TQ.answer_to('Do you accept the mission?', r1)[0], 'yes', 'a quest offer: yes')
eq(TQ.answer_to('Do you want to buy a lamp for 300 gold?', r1)[0], 'no', 'a price that is no trip: no')
eq(TQ.answer_to('Are you ready?', r1)[0], 'yes', 'a question with no price: yes')
yes = sum(TQ.answer_to('Do you want me to take you to the isle for 10 gold?', random.Random(i), gold=100)[0] == 'yes' for i in range(200))
ok(60 < yes < 140, 'a trip it can pay: about TRAVEL_P of the time (%d of 200)' % yes)
eq(TQ.answer_to('Do you want me to take you there?', random.Random(0), 100, trips=False)[0], 'no', 'a quest talk takes no trip')

# ---------------------------------------------------------------- the talk
t = TQ.Talk('Warden Ysolde', random.Random(3), want=TQ.QUEST_WORDS['main'], turns=3)
ok(t.greet() in ('hi', 'oi'), 'a greeting')
eq(sum(TQ.Talk('N', random.Random(i)).greet() == 'oi' for i in range(500)) in range(60, 140), True, 'oi about GREET_OI of the time')
t.hear(['Hail, Tester Aaa. Ask me about the {oath}, {travel} or {job}.'])
ok(t.answered and t.offered == ['oath', 'travel', 'job'], 'the keywords offered')
eq(t.next_word(), ('oath', 'the quest word'), 'the quest word first')
t.hear(['Will you swear the oath? {yes}'], 'oath')
eq(t.next_word()[0], 'yes', 'a yes to the quest offer')
eq(t.yes_said, 'Will you swear the oath? {yes}', 'the question it said yes to')
t.hear(['So be it. Seek the {ashes}.'], 'yes')
eq(t.next_word(), ('job', 'a keyword it offered'), 'then a keyword it offered, by the FOLLOW order')
t.hear(['I keep the gate.'], 'job')
eq(t.next_word(), (None, 'enough for one talk (3 words)'), 'the turn cap ends the talk')
eq(t.followed, 2, 'two offered keywords followed (the yes is an answer)')
t2 = TQ.Talk('Ferryman Ulf', random.Random(1))
t2.hear(['Hello. I can tell you about {fish} and my {job}.'])
eq(t2.next_word()[0], 'job', 'the FOLLOW order: a job before a word it does not know')
new = t2.hear([], 'job')
eq(new, [('a keyword the NPC offered gets no answer', 'Ferryman Ulf: "job"')], 'an offered keyword with no answer')
eq(TQ.Talk('N', random.Random(1)).hear([], 'trade', False), [], 'not a keyword it never offered')
t3 = TQ.Talk('Shopkeep', random.Random(1))
t3.hear(['Hi! See my {trade}.'])
eq(t3.hear([], 'trade', True), [], 'a window keyword answered by a window: no finding')
t4 = TQ.Talk('Echo', random.Random(1))
for _ in range(3):
    t4.hear(['I have nothing to say about {that}.'], 'that')
ok(t4.loop and any(k.startswith('a dialogue loop') for k, _ in t4.findings), 'the same answer 3 times: a loop')
eq(t4.next_word()[0], None, 'a loop ends the talk')
eq(len([k for k, _ in t4.findings if k.startswith('a dialogue loop')]), 1, 'one loop finding per talk')
t5 = TQ.Talk('Silent', random.Random(1))
t5.hear([])
ok(not t5.answered and t5.findings == [], 'silent to the greeting: not answered, the O803 rule counts it')
t6 = TQ.Talk('Broken', random.Random(1))
t6.hear(['Hello %s, I sell {lamps}.'])
ok(('an NPC answer shows a format placeholder', 'Broken: Hello %s, I sell {lamps}.') in t6.findings, 'a text finding of the talk')
t7 = TQ.Talk('N', random.Random(2), want=('quest',))
t7.hear(['Hi.'])
eq(t7.next_word(), ('quest', 'the quest word'), 'a quest word said even when not offered (first word)')
t7.hear(['What?'], 'quest')
eq(t7.next_word(), (None, 'no keyword left'), 'nothing more offered: bye')

# ---------------------------------------------------------------- windows


def pstr(x):
    b = x.encode('latin-1')
    return struct.pack('<H', len(b)) + b


def modal_pkt(wid, title, message, buttons, choices, esc=1, enter=0):
    out = b'\xfa' + struct.pack('<I', wid) + pstr(title) + pstr(message) + bytes([len(buttons)])
    for bid, txt in buttons:
        out += pstr(txt) + bytes([bid])
    out += bytes([len(choices)])
    for cid, txt in choices:
        out += pstr(txt) + bytes([cid])
    return out + bytes([esc, enter])


m = TQ.parse_modals(b'\x01\x02' + modal_pkt(9001, 'Ferry', 'Where to?', [(0, 'Travel'), (1, 'Cancel')], [(1, 'Isle'), (2, 'Port')]) +
                    modal_pkt(9002, 'Note', 'Read me', [(0, 'Ok')], []))
eq([(w['id'], w['title'], w['choices']) for w in m], [(9001, 'Ferry', [(1, 'Isle'), (2, 'Port')]), (9002, 'Note', [])], 'two windows read')
eq(TQ.parse_modals(b'\xfa\x01\x02'), [], 'a stray byte is no window')
eq(TQ.parse_modals(b'\xfa' + struct.pack('<I', 1) + pstr('')), [], 'no title: no window')
eq(TQ.modal_finding(m[1]), None, 'a plain note is fine')
eq(TQ.modal_finding(dict(m[1], buttons=[]))[0], 'a modal window with no buttons', 'no buttons')
eq(TQ.modal_finding(dict(m[0], choices=[]))[0], 'a modal window offers a choice with no choices', 'a choice button and no choice')
eq(TQ.modal_finding(dict(m[0], choices=[], message='There is no trip now.')), None, 'it says why there is none')
eq(TQ.modal_reply(m[0], random.Random(1), 'chat'), (1, 255), 'a chat window: read and closed by escape')
eq(TQ.modal_reply(m[0], random.Random(1), 'quest'), (0, 1), 'a quest window: the first choice, enter')

# ---------------------------------------------------------------- trips, steps, rewards, missing NPCs
w0 = {'wallet': True, 'bank': 1000, 'money': 50, 'exp': 500, 'level': 20, 'pos': {'x': 100, 'y': 100, 'z': 7}, 'ground': True}
eq(TQ.travel_finding(w0, dict(w0, bank=900))[0], 'a travel offer charged and did not move the bot', 'paid, still there')
eq(TQ.travel_finding(w0, dict(w0, bank=900, pos={'x': 400, 'y': 100, 'z': 7})), None, 'paid and moved: fine')
eq(TQ.travel_finding(w0, dict(w0, pos={'x': 400, 'y': 100, 'z': 7}, ground=False))[0], 'a travel moved the bot nowhere (no ground)', 'nowhere')
eq(TQ.travel_finding(w0, dict(w0)), None, 'a no: nothing paid, nothing moved')
eq(TQ.travel_finding(w0, None), None, 'no wallet after: no judgement')
ok(TQ.quest_moved({'step': 1, 'progress': 0}, {'step': 1, 'progress': 1}) and not TQ.quest_moved({'step': 1}, {'step': 1}), 'quest state moved')
eq(TQ.step_finding('talk', True, False)[0], 'a quest step the NPC accepts and the quest state does not move', 'accepted, not counted')
eq(TQ.step_finding('talk', True, True), None, 'counted')
eq(TQ.step_finding('bring', True, False, ready=False), None, 'a bring step without the drops: no finding')
eq(TQ.step_finding('talk', False, False), None, 'a silent NPC is the other finding')
eq(TQ.reward_finding(w0, dict(w0))[0], 'a quest step was credited and no reward came', 'nothing rose')
eq(TQ.reward_finding(w0, dict(w0, exp=600)), None, 'experience rose')
eq(TQ.reward_seen(w0, dict(w0, bank=1100, exp=650)), (100, 150), 'reward seen')
eq(TQ.missing_npcs(600, ['Warden Ysolde', 'Archivist Maelis', 'Ascendant Oracle']), [('spell', 'Archivist Odrenna')], 'the spell NPC missing')
eq(TQ.missing_npcs(50, ['Warden Ysolde', 'Archivist Maelis']), [], 'below the level: not offered yet')
eq(TQ.missing_npcs(600, []), [], 'no list read: no finding')

# ---------------------------------------------------------------- the run's table: NPCs shared by region, seen list
W = TQ.new_world()
rows = [{'n': 'Ana', 'x': 100, 'y': 100, 'z': 7}, {'n': 'Bo', 'x': 900, 'y': 900, 'z': 7}, {'n': 'Cy', 'x': 105, 'y': 100, 'z': 6},
        {'n': '', 'x': 1, 'y': 1, 'z': 7}, {'n': 'Dee'}]
eq(TQ.set_npcs(W, rows), 3, 'three NPCs with a name and a place')
eq(len(W['regions']), 3, 'their regions')
shares = [TQ.share(W, i, 3) for i in range(3)]
eq(sorted(r for s in shares for r in s), sorted(W['regions']), 'three bots share the regions out')
ok(all(len(s) == 1 for s in shares), 'one region each')
eq(TQ.npcs_left(W, set()), 3, 'none talked to yet')
rr = random.Random(0)
p = TQ.pick_npc(W, (100, 101, 7), set(), set(), rr)
eq(p['n'], 'Ana', 'the nearest NPC no bot talked to')
ta = TQ.Talk('Ana', random.Random(0))
ta.hear(['Hi! Ask me about {travel}.'])
TQ.note_talk(W, ta, 'Tester Aaa', (100, 100, 7))
eq((W['talks'], W['offered'], W['npcs']['Ana']['keywords']), (1, 1, ['travel']), 'the seen list in the shared table')
eq(TQ.npcs_left(W, set()), 2, 'Ana is talked to')
eq(TQ.pick_npc(W, (100, 101, 7), set(), set(), random.Random(0))['n'], 'Cy', 'next: one no bot talked to, before Ana again')
eq(TQ.pick_npc(W, (500, 500, 7), set(), {TE.region_key((105, 100, 6))}, random.Random(0))['n'], 'Cy', 'its own region first (Cy)')
eq(TQ.pick_npc(W, (500, 500, 7), set(), {TE.region_key((900, 900, 7))}, random.Random(0))['n'], 'Bo', 'its own region first (Bo)')
eq(TQ.pick_npc(W, (100, 101, 7), {'Ana', 'Bo', 'Cy'}, set(), random.Random(0)), None, 'talked to every NPC it knows: none')
ts = TQ.Talk('Bo', random.Random(0))
ts.hear([])
TQ.note_talk(W, ts, 'Tester Bbb')
eq((W['silent'], W['npcs']['Bo']['silent']), (1, 1), 'a silent greeting counted')
tb = TQ.Talk('Cy', random.Random(0))
tb.hear(['Hello %s!'])
TQ.note_talk(W, tb, 'Tester Ccc', (105, 100, 6))
ok('an NPC answer shows a format placeholder' in W['findings'], 'a talk finding in the table')
TQ.note_quest(W, 'main', 'started')
TQ.note_quest(W, 'main', 'step')
TQ.note_quest(W, 'main', 'turned')
TQ.note_quest(W, 'spell', 'aside', 'level: needs level 500')
TQ.note_quest(W, 'spell', 'aside', 'level: needs level 500')
TQ.note_reward(W, 100, 250)
TQ.note_reward(W, 0, 0)
W['together'] = 2
eq(TQ.live_text('main', {'text': 'step 3 talk'}, 'Warden Ysolde'), 'The Ember Oath (main quest): step 3 talk; talking to Warden Ysolde', 'staff map words')
txt = '\n'.join(TQ.report_lines(W))
for want in ('== Quests and NPCs (O806)', 'NPCs talked to: 2 of 3 on the map', 'silent greetings 1', 'keywords offered 1',
             'NPCs no bot talked to: Bo', 'The Ember Oath (main quest): started 1, steps done 1, turned in 1',
             'the line spell quest: started 0, steps done 0, turned in 0; put aside: level: needs level 500 2',
             'rewards seen: 1 steps paid, 100 gold, 250 experience; kill steps done in a party 2', 'findings (1 kinds)',
             '1x an NPC answer shows a format placeholder; first: Tester Ccc at 105,100,6'):
    ok(want in txt, 'report: ' + want)
eq(TQ.report_lines(None), [], 'no table: no section')
eq(TQ.report_lines(TQ.new_world())[-1], '  findings (0 kinds): none', 'an empty run')

# ---------------------------------------------------------------- the rules of the words
try:
    import check_names as CN
except ImportError:
    CN = None
words = [v[0] for v in TQ.QUESTS.values()] + [v[1] for v in TQ.QUESTS.values() if v[1]] + list(TQ.FOLLOW) + txt.split('\n')
if CN is not None:
    eq([x for x in words if CN.name_hit(x)], [], 'no quest, NPC or report line names another game or server (check_names.py)')
ok(all(x.encode('latin-1', 'replace').decode('latin-1') == x for x in TQ.FOLLOW + TQ.BYE + TQ.YES_WORDS + TQ.NO_WORDS), 'latin-1 words')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402
import tester_checks as TX  # noqa: E402


class Args:
    host = '10.0.0.1'
    ops = {'goals': 50, 'daily': 51, 'bestiary': 52}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False


class Conn:
    def __init__(self, bot):
        self.out = []
        self.bot = bot
        self.on_send = None

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)
        if self.on_send:
            self.on_send(b)


def talk_pkt(name, text):
    return b'\xaa' + struct.pack('<I', 7) + SOC.pstr(name) + struct.pack('<H', 0) + bytes([SOC.PRIVATE_NP]) + struct.pack('<HHB', 32960, 32081, 7) + SOC.pstr(text)   # O823: with the NPC's position


async def _no_sleep(*a, **k):
    return None
_real_sleep = asyncio.sleep
asyncio.sleep = _no_sleep
_quiet, _wait = TQ.QUIET, TQ.ANSWER_WAIT
TQ.QUIET, TQ.ANSWER_WAIT = 0.0, 0.02
TX.MQ_STEP_WAIT, _mqw = 0.0, TX.MQ_STEP_WAIT
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(2)

    def mk(i, name, level, pos):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
                        {'rotation': [], 'heal': None})
        b.conn, b.cid, b.alive, b.last_pos = Conn(b), 0x10000000 + i, True, pos
        b.answers, b.cmds, b.npc_script, b.said = {}, [], {}, []

        async def says(command, kind, wait=4.0):
            b.cmds.append(command)
            a = b.answers.get(command)
            if a is None:
                a = b.answers.get(command.split(' ')[0])
            return a() if callable(a) else a
        b.helper_says = says
        real_say = b.say

        def say(text, kind=1):
            real_say(text, kind)
            b.said.append((kind, text))
            for item in b.npc_script.get(text, []):   # the fake NPC answers in talk packets and windows, read as the bot reads
                b.quest_read(item if isinstance(item, bytes) else talk_pkt(b.npc_listen or '?', item))
        b.say = say
        return b

    A = mk(1, 'Tester Aaa', 120, (1000, 1000, 7))
    A.persona = SOCIAL
    A.answers['path'] = {'here': True}
    A.answers['npcs wallet'] = {'wallet': True, 'bank': 500, 'money': 0, 'exp': 1000, 'level': 120, 'pos': {'x': 1000, 'y': 1000, 'z': 7},
                                'ground': True}
    A.answers['npcs list 1'] = {'npcs': [{'n': 'Ferryman Ulf', 'x': 1003, 'y': 1000, 'z': 7}, {'n': 'Warden Ysolde', 'x': 1010, 'y': 1000, 'z': 7},
                                         {'n': 'Archivist Maelis', 'x': 1020, 'y': 1000, 'z': 7}], 'page': 1, 'pages': 1, 'total': 3}
    # a talk with a fake ferryman: greeting, keywords, a trip that charges and does not move, bye
    A.npc_script = {'hi': ['Ahoy |PLAYERNAME|. I offer {passage} and know the {job}.'],
                    'oi': [],
                    'passage': ['Do you want me to take you to the isle for 100 gold?'],
                    'job': ['I row the boat.'],
                    'yes': [modal_pkt(9100, 'Ferry', 'Pick', [(0, 'Ok')], [])]}
    paid = dict(A.answers['npcs wallet'], bank=400)
    A.qlog_of().rng = random.Random(4)   # 'hi', then the trip yes
    seq = iter([A.answers['npcs wallet'], paid, paid, paid])
    A.answers['npcs wallet'] = lambda: next(seq)
    A.conn.on_send = lambda b: A.quest_read(modal_pkt(9100, 'Ferry', 'Pick', [(0, 'Ok')], [])) if b[:1] == b'\xf9' else None
    talk = asyncio.run(A.npc_talk({'stop': False}, 'Ferryman Ulf', (), 'chat', (1003, 1000, 7)))
    kinds = [k for k, _ in talk.findings]
    ok(talk.answered and talk.offered[:2] == ['passage', 'job'], 'the fake NPC answered and offered its keywords')
    ok('an NPC answer shows an unfilled name tag' in kinds, 'its |PLAYERNAME| line is a finding')
    ok(('passage' in talk.said) and ('yes' in talk.said), 'the bot followed passage and said yes to the trip')
    ok('a travel offer charged and did not move the bot' in kinds, 'paid 100 gold and did not move: a finding')
    ok('a modal window that never closes' in kinds, 'the window came back after each close: never closes')
    eq(A.said[-1], (T.NPC_CHANNEL, 'bye'), 'the talk ends with bye in the NPC channel')
    eq(A.said[0][1] in ('hi', 'oi'), True, 'a greeting first')
    W = res.d['quests']
    eq((W['trips']['asked'], W['trips']['taken'], W['modals'] >= 1), (1, 1, True), 'the trip and the window counted')
    ok('Ferryman Ulf' in A.qlog_of().mine and W['npcs']['Ferryman Ulf']['talks'] == 1, 'the seen list')
    ok(not TX.NPC_TALK['Ferryman Ulf'].locked(), 'the NPC is free for the next bot')
    eq(A.npc_listen, None, 'listening ends with the talk')
    # a silent NPC twice: the O803 finding
    B = mk(2, 'Tester Bbb', 30, (1000, 1000, 7))
    B.persona = HUNTER
    B.npc_script = {}
    for _ in range(2):
        tk = asyncio.run(B.npc_talk({'stop': False}, 'Mute Mo', (), 'chat', (1000, 1001, 7)))
    ok(not tk.answered and 'an NPC did not answer hi' in B.world()['findings'], 'silent to hi twice: the O803 finding')
    ok(all(t_[1] != 'bye' for t_ in B.said), 'no bye to an NPC that never answered')
    # the next NPC: the map's list read once, a quest NPC of the level missing
    A.answers['npcs wallet'] = {'wallet': True, 'bank': 400, 'money': 0, 'exp': 1000, 'level': 120, 'pos': {'x': 1000, 'y': 1000, 'z': 7},
                                'ground': True}
    asyncio.run(A.npcs_known())
    eq(sorted(W['npcs_all']), ['Archivist Maelis', 'Ferryman Ulf', 'Warden Ysolde'], 'the map list read')
    ok(any('Ascendant Oracle' in (f['first'] or {}).get('detail', '') for f in W['findings'].values()), 'level 120 and no Oracle: a finding')
    n_list = len([c for c in A.cmds if c.startswith('npcs list')])
    asyncio.run(A.npcs_known())
    eq(len([c for c in A.cmds if c.startswith('npcs list')]), n_list, 'read once a run')
    A.npc_script = {'hi': ['Greetings.']}
    ok(asyncio.run(A.do_npc({'stop': False})) is True, 'do_npc: walked and talked')
    ok(W['npcs'].get('Warden Ysolde', {}).get('talks') == 1, 'the nearest NPC it had not talked to: Warden Ysolde')
    ok(any(c == 'path npc Warden Ysolde' for c in A.cmds), 'walked there by the engine path')
    # the main quest: a talk step counted, then a talk step the NPC accepts and the quest does not count
    C = mk(3, 'Tester Ccc', 20, (1000, 1000, 7))
    C.persona = EXPLORER
    C.answers['path'] = {'here': True}
    C.answers['npcs wallet'] = {'wallet': True, 'bank': 0, 'money': 0, 'exp': 10, 'level': 20, 'pos': {'x': 1, 'y': 1, 'z': 7}, 'ground': True}
    QW = res.d['quests']
    QW['npcs_all']['Warden Ysolde'] = {'x': 1010, 'y': 1000, 'z': 7}
    state = {'active': True, 'running': True, 'step': 2, 'key': 'oath', 'plan': {'action': 'talk', 'label': 'Warden Ysolde'}}
    after = dict(state, step=3, key='wolves')
    looks = iter([state, after, after])
    C.answers['mainquest'] = lambda: next(looks)
    wallets = iter([C.answers['npcs wallet'], dict(C.answers['npcs wallet'], exp=60)])
    C.answers['npcs wallet'] = lambda: next(wallets)
    C.npc_script = {'hi': ['Welcome. Speak of the {oath}.'], 'oi': [], 'oath': ['The oath is sworn. Well done.']}
    clock = {'stop': False}
    out = asyncio.run(C.quest_main(clock, T.CheckIO(C, clock), C.qlog_of()))
    eq(out[0], 'step', 'the talk step counted')
    eq((QW['rewards']['n'], QW['rewards']['exp']), (1, 50), 'the reward seen')
    stuck = iter([state, state, state, state])
    C.answers['mainquest'] = lambda: next(stuck)
    C.answers['npcs wallet'] = {'wallet': True, 'bank': 0, 'money': 0, 'exp': 60, 'level': 20, 'pos': {'x': 1, 'y': 1, 'z': 7}, 'ground': True}
    out = asyncio.run(C.quest_main(clock, T.CheckIO(C, clock), C.qlog_of()))
    eq(out[:2], ('fail', 'other'), 'answered and not counted: a failed try')
    ok('a quest step the NPC accepts and the quest state does not move' in QW['findings'], 'the step finding')
    # do_quest: a quest put aside for its level, with its reason; not taken again until the level
    D = mk(4, 'Tester Ddd', 1, (1000, 1000, 7))
    D.persona = EXPLORER
    D.answers['npcs list 1'] = {'npcs': [], 'pages': 1}
    D.answers['mainquest'] = {'active': True, 'running': False, 'step': 5, 'key': 'deep', 'stepLevel': 30}
    D.answers['daily'] = {'taken': True, 'slot': 1, 'streak': 2}
    for _ in range(4):
        asyncio.run(D.do_quest({'stop': False}))
        D.qlog_of().last = None
    row = D.qlog_of().row('main')
    eq((row['state'], row['kind'], row['need']), ('aside', 'level', 30), 'the main quest waits for level 30')
    eq(D.qlog_of().row('daily')['state'], 'done', 'the daily reward taken today: done')
    eq(D.qlog_of().pick(1, EXPLORER, 0.0), None, 'nothing left at level 1: no loop')
    eq(len([c for c in D.cmds if c == 'mainquest state']), 1, 'the main quest asked once, not in a loop')
    ok('level: step deep needs level 30' in QW['quests']['main']['aside'], 'the reason in the report table')
    # the act loop: quest and npc scores; a party check holds the bot
    sc = A.quest_state(0.0)
    eq((sc['member'], sc['busy']), (False, False), 'A is free')
    T.PARTY_BUSY.update(['Tester Aaa'])
    eq(TQ.needs(A.quest_state(0.0), A.persona), {}, 'a bot a check holds: no quest, no talk')
    T.PARTY_BUSY.clear()
    name, why, score = A.decide(0.0)
    ok(name in ('quest', 'npc', 'party', 'wander', 'hunt', 'back', 'rest', 'explore', 'talk', 'shop', 'sell', 'keep', 'bank', 'gear'),
       'the act loop picks a behaviour')
    picked = set()
    for i in range(40):
        A._rng = random.Random(i)
        picked.add(A.decide(0.0)[0])
    ok('quest' in picked or 'npc' in picked, 'a social bot picks quests or NPC talks (%s)' % sorted(picked))
    ok(hasattr(T.TesterBot, 'do_quest') and hasattr(T.TesterBot, 'do_npc'), 'the behaviours exist')
    # the staff map
    v = T.BL.decision_view('quest', 'x', 40, quest='The Ember Oath (main quest): step 2; talking to Warden Ysolde')
    eq(v['plan'][0], 'Now: The Ember Oath (main quest): step 2; talking to Warden Ysolde', 'the staff map shows the step and the NPC')
    ok('quest' in T.BL.GOALS and 'npc' in T.BL.GOALS, 'the goals of the staff map')
    # the report
    import json
    import shutil
    import tempfile
    d = tempfile.mkdtemp()
    try:
        with open(os.path.join(d, 'state.json'), 'w') as f:
            json.dump({'bots': [], 'run': {'started': 1, 'minutes': 5, 'count': 1}}, f)
        with open(os.path.join(d, 'run.json'), 'w') as f:
            json.dump({'quests': res.d['quests'], 'bots': 1, 'behaviours': {}, 'failures': {}, 'lua_errors': {}, 'kicks': {}, 'anomalies': [],
                       'first': {}, 'coverage': {}}, f)
        ra = T.Args()
        ra.state, ra.log, ra.scenarios = d, '', ''
        rep = T.report_text(ra)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    ok('== Quests and NPCs (O806)' in rep and 'Ferryman Ulf' not in rep.split('NPCs no bot talked to')[-1].split('\n')[0],
       'the report section of run.json')
    ok('a travel offer charged and did not move the bot' in rep, 'the trip finding in the report')
    # a bot of the old run never asks
    old = T.TesterBot.__new__(T.TesterBot)
    eq((old.npc_listen, old.qlog), (None, None), 'a bare test double: no talk')
finally:
    asyncio.sleep = _real_sleep
    TQ.QUIET, TQ.ANSWER_WAIT = _quiet, _wait
    TX.MQ_STEP_WAIT = _mqw
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_quests_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
