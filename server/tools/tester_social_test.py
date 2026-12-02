#!/usr/bin/env python3
"""Tests of tester_social.py (O804, server/README.md "Bots in parties and talking (O804)"): the shared experience rule read from the server,
the partner pick by level and distance, the run's parties (invites and their delivery, joins, leaves, the leader handover, the end of a
party), the leave rules, the needs, the lines by context and personality, the pace and the run's cap, the answers and their chance, the
deliveries and refusals, the packets the client gets, the report, the names rule; then the wiring in testers.py on fake bots: an invite,
its text, the join read back, the shared experience switch, a party line heard, the logout handover.

Run: python3 -I server/tools/tester_social_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_social as SOC  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the shared experience rule
rule = SOC.share_rule()
eq((rule['num'], rule['den'], rule['range'], rule['floors']), (2, 3, 30, 1), 'the rule of party_xp_core.lua: two thirds, 30 tiles, 1 floor')
ok(rule['source'].endswith('party_xp_core.lua'), 'read from the server file, not assumed')
eq(SOC.share_rule('/nonexistent/party_xp_core.lua')['source'], SOC.STOCK_SHARE['source'], 'no file: the stock rule, named as such')
eq(SOC.min_level(100, rule), 67, 'ceil(100 x 2 / 3)')
eq(SOC.level_window(100, rule), (67, 150), 'a level 100 shares with 67 to 150')
ok(SOC.shares([100, 150], rule) and not SOC.shares([100, 151], rule) and not SOC.shares([66, 100], rule), 'the window ends where the rule ends')
eq(SOC.level_window(1, rule), (1, 1), 'level 1 shares with level 1 only')
ok(SOC.in_range((100, 100, 7), (130, 70, 8), rule) and not SOC.in_range((100, 100, 7), (131, 100, 7), rule)
   and not SOC.in_range((100, 100, 7), (100, 100, 9), rule), 'the range: 30 tiles each axis, 1 floor')

# ---------------------------------------------------------------- the partner pick
me = {'name': 'Tester Aaa', 'level': 100, 'pos': (1000, 1000, 7), 'hunt': 'h1'}
rows = [
    {'name': 'Tester Far', 'level': 100, 'pos': (1300, 1300, 7), 'hunt': 'h9', 'free': True},
    {'name': 'Tester Low', 'level': 50, 'pos': (1001, 1001, 7), 'hunt': 'h1', 'free': True},
    {'name': 'Tester Bsy', 'level': 100, 'pos': (1002, 1000, 7), 'hunt': 'h1', 'free': False},
    {'name': 'Tester Mid', 'level': 120, 'pos': (1020, 1000, 7), 'hunt': None, 'free': True},
    {'name': 'Tester Nea', 'level': 105, 'pos': (1005, 1000, 7), 'hunt': None, 'free': True},
]
rng = random.Random(1)
eq(SOC.pick_partner(me, rows, rng, rule), 'Tester Nea', 'the nearest of a close level; not one far, out of the window or busy')
eq(SOC.pick_partner(me, rows, random.Random(1), rule, prefer='Tester Mid'), 'Tester Mid', 'a tester that asked first')
eq(SOC.pick_partner(me, rows[:3], random.Random(1), rule), None, 'nobody near, free and in the window: none')
eq(SOC.pick_partner(me, [dict(rows[0], hunt='h1')], random.Random(1), rule), 'Tester Far', 'the same hunt counts as near')
eq(SOC.pick_partner(me, [dict(rows[4], pos=(1005, 1000, 8))], random.Random(1), rule), None, 'another floor out of the region is not near')
eq([SOC.pick_partner(me, rows, random.Random(s), rule) for s in range(5)], [SOC.pick_partner(me, rows, random.Random(s), rule) for s in range(5)],
   'seeded: the same pick again')
sizes = [SOC.party_size(random.Random(s)) for s in range(400)]
ok(set(sizes) <= {2, 3, 4} and sizes.count(2) > sizes.count(3) > sizes.count(4), 'party size 2 to 4, mostly 2')
lens = [SOC.session_length(random.Random(s)) for s in range(200)]
ok(min(lens) >= 300 and max(lens) <= 1500, 'a party lasts 5 to 25 minutes')

# ---------------------------------------------------------------- the run's parties
stats = SOC.new_social(rule)
P = SOC.Parties(stats, random.Random(3))
online = {'A', 'B', 'C', 'D'}
g = P.invite('A', 'B', 0.0)
eq((g.leader, P.free('A'), P.free('B')), ('A', False, True), 'an invite makes the leader a party; the invited one is free until it joins')
eq(P.waiting_for('B', 1.0), [], 'an invite that did not reach B yet is not waiting')
ok(P.seen('B', 'A', 2.0) and not P.seen('B', 'A', 3.0), 'the invite reached B (once)')
eq(P.waiting_for('B', 3.0), ['A'], 'B has an invite waiting')
P.joined('B', 'A', 4.0)
eq((P.group_of('B').leader, P.group_of('A').names(), stats['parties']['formed']), ('A', ['A', 'B'], 1), 'B joined: a party of two formed')
P.invite('A', 'C', 5.0)
eq(P.expire(5.0 + SOC.INVITE_SEEN + 1, lambda n: n in online), [('unseen', 'A', 'C')], 'an invite that never reached an online tester: a finding')
P.invite('A', 'C', 30.0)
eq(P.expire(30.0 + SOC.INVITE_SEEN + 1, lambda n: n != 'C'), [], 'the invited tester logged out: no finding')
P.invite('A', 'D', 50.0)
P.seen('D', 'A', 51.0)
eq(P.expire(50.0 + SOC.INVITE_ANSWER + 1, lambda n: True), [('unanswered', 'A', 'D')], 'seen, no join: unanswered (the leader takes it back)')
P.invite('A', 'C', 200.0)
P.seen('C', 'A', 201.0)
P.joined('C', 'A', 202.0)
eq(P.group_of('A').size(), 3, 'three')
eq(P.left('A', 300.0, 'logout'), ('handover', 'B'), 'the leader logs out: the first member to join leads (the engine rule)')
eq((P.group_of('C').leader, P.group_of('B').names(), P.free('A')), ('B', ['B', 'C'], True), 'the bots follow the handover')
eq(P.left('C', 400.0, 'the session is over'), ('ended', None), 'the last member leaves: a party of one with no invite ends')
eq((P.free('B'), stats['parties']['ended'], stats['parties']['size_sum']), (True, 1, 3), 'its size and length go to the report')
ok(abs(stats['parties']['dur_sum'] - 396.0) < 1e-6, 'its length runs from the first join')
eq(stats['parties']['leaves'], {'logout': 1, 'the session is over': 1}, 'leaves by reason')
eq(P.left('Z', 1.0, 'x'), (None, None), 'one in no party')
# a leader with one member and an invite pending keeps the party going under the member
P2 = SOC.Parties(SOC.new_social(), random.Random(4))
P2.invite('A', 'B', 0.0)
P2.joined('B', 'A', 1.0)
P2.invite('A', 'C', 2.0)
eq(P2.left('A', 3.0, 'logout'), ('handover', 'B'), 'one member and an invite: the member leads')
eq(P2.invited('B'), ['C'], 'the invite stays with the party')
# compare and far
P3 = SOC.Parties(SOC.new_social(), random.Random(5))
P3.invite('A', 'B', 0.0)
P3.joined('B', 'A', 1.0)
g3 = P3.group_of('A')
eq(P3.compare(g3, 'A', ['B']), None, 'the helper sees what the bots see')
eq(P3.compare(g3, 'A', []), None, 'one look that differs is the engine lagging a tick')
ok('does not list B' in (P3.compare(g3, 'A', []) or ''), 'two looks in a row: the difference is a finding')
eq(P3.compare(g3, 'B', ['A']), None, 'the counter restarted after the finding')
ok('leader B, the bots think A' in (P3.compare(g3, 'B', ['A']) or ''), 'another leader than the bots think')
pos = {'A': (100, 100, 7), 'B': (100, 140, 7)}
eq(P3.far(g3, pos, 10.0), [], 'out of range: the clock starts')
eq(P3.far(g3, pos, 10.0 + SOC.FAR_FINDING + 1), [('B', 61, (100, 140, 7))], 'over 60 s out of the share range: a finding')
eq(P3.far(g3, pos, 80.0), [], 'reported once, then the clock restarts')
eq(P3.far(g3, {'A': (100, 100, 7), 'B': (100, 110, 7)}, 200.0), [], 'back in range: no finding')

# ---------------------------------------------------------------- leave and share rules
gl = SOC.Group('A', 0.0, 600.0, 2)
eq(SOC.leave_reason(gl, 10.0, [100, 110], True, rule), None, 'a party in its time with levels that share stays')
ok(SOC.leave_reason(gl, 601.0, [100, 110], True, rule).startswith('the session is over'), 'its session is over')
ok(SOC.leave_reason(gl, 10.0, [100, 200], True, rule).startswith('the level gap grew'), 'the level gap grew')
eq(SOC.leave_reason(gl, 10.0, [100, 110], False, rule), 'the leader logged out', 'the leader is gone')
eq(SOC.share_reason({'shareEnabled': True, 'shareActive': True}), ('working', ''), 'working')
eq(SOC.share_reason({'shareActive': False}), ('off', 'the leader has not switched it on'), 'off: not switched on')
eq(SOC.share_reason({'shareActive': True, 'problems': [{'name': 'B', 'kind': 'range'}, {'name': 'C', 'kind': 'idle'}]}),
   ('off', 'inactivity: C; distance: B'), 'off: the members and the rules')
eq(SOC.share_reason({'shareActive': True, 'problems': []}), ('off', ''), 'off with no reason the helper sees')

# ---------------------------------------------------------------- needs
social = {'main': 'social', 'mix': {'explorer': 0.15, 'hunter': 0.15, 'trader': 0.15, 'social': 0.55}}
hunter = {'main': 'hunter', 'mix': {'explorer': 0.15, 'hunter': 0.55, 'trader': 0.15, 'social': 0.15}}
eq(SOC.needs({'invite_from': 'Tester Aaa'}, hunter)['party'][0], 92.0, 'an invite waiting comes first')
ok(SOC.needs({'role': 'member', 'leader_far': 20}, hunter)['party'][0] > 80, 'a member far from the leader walks to it')
ok('another floor' in SOC.needs({'role': 'member', 'leader_far': None}, hunter)['party'][1], 'the leader on another floor')
ok(SOC.needs({'role': 'member', 'leave_why': 'the session is over'}, hunter)['party'][0] == 86.0, 'leave when it is over')
ok('waits for B' in SOC.needs({'role': 'leader', 'member_far': 'B'}, hunter)['party'][1], 'the leader waits for one that fell back')
ok(SOC.needs({'role': 'leader', 'since_look': 90}, hunter)['party'][0] > SOC.needs({'role': 'leader', 'since_look': 5}, hunter)['party'][0],
   'a party look grows with the time since the last')
ok(SOC.needs({'near': 2, 'others': 5}, social)['party'][0] > SOC.needs({'near': 2, 'others': 5}, hunter)['party'][0],
   'a social bot wants a party more')
ok(SOC.needs({'near': 2, 'others': 5}, hunter)['party'][0] > SOC.needs({'near': 0, 'others': 5}, hunter)['party'][0],
   'testers near: more than testers far')
eq(SOC.needs({}, hunter), {}, 'nobody online: no party, no word')
ok(SOC.needs({'friends': 2, 'others': 3}, social)['pm'][0] > SOC.needs({'others': 3}, social)['pm'][0], 'a friend online: a private word')

# ---------------------------------------------------------------- talk
t = SOC.Talker('Tester Aaa', 0, social, seed=11)
eq(t.lang, SOC.Talker('Tester Aaa', 0, social, seed=11).lang, 'the language is seeded')
langs = [SOC.Talker('x', i, social).lang for i in range(200)]
ok(150 * 0.8 < langs.count('pt') < 200, 'mostly pt-BR, some English')
first = t.line('pull', 100.0)
ok(first in SOC.LINES['pull'][t.lang], 'a line of its kind in its language')
eq(t.line('pull', 101.0), None, 'one line per gap')
ok(t.next_ok - 100.0 >= SOC.GAP * 0.5 and t.next_ok - 100.0 <= SOC.GAP * 1.5, 'the gap is 0.5 to 1.5 x GAP')
gaps = []
tg = SOC.Talker('g', 3, social, seed=5)
now = 0.0
for _ in range(300):
    now = tg.next_ok
    tg.line('ack', now)
    gaps.append(tg.next_ok - now)
ok(abs(sum(gaps) / len(gaps) - SOC.GAP) < 1.5, 'one line per 20 s on average')
tf = SOC.Talker('f', 1, social, seed=2)
eq(tf.line('greet', 0.0, fighting=True), None, 'no greeting in a fight')
ok(tf.line('pull', 0.0, fighting=True), 'a short call in a fight')
tr = SOC.Talker('r', 1, social, seed=2)
seen = []
for i in range(40):
    x = tr.line('bye', i * 100.0)
    if x:
        seen.append(x)
ok(all(seen[i] not in seen[max(0, i - len(SOC.LINES['bye'][tr.lang]) + 1):i] for i in range(len(seen))), 'no line twice while another is left')
eq(len(seen), 40, 'a kind is never used up: the oldest line comes back once the others were said')
eq(SOC.fill('lf party {hunt}', hunt=''), 'lf party', 'an unknown hunt leaves no gap')
eq(SOC.fill('eae {name}', name='Tester Bbb'), 'eae Tester Bbb', 'a name')
# the run's cap
cap = SOC.ChatCap(rate=60, burst=5)
took = [cap.take(0.0, 'l%d' % i) for i in range(8)]
eq(took, [True] * 5 + [False] * 3, 'a burst of 5, then the cap')
ok(cap.take(1.01, 'l9') and not cap.take(1.02, 'l10'), 'one more each second (60 a minute)')
cap2 = SOC.ChatCap(rate=6000, burst=100)
eq([cap2.take(i * 0.1, 'oi') for i in range(5)], [True, True, True, False, False], 'the same line at most 3 times a minute over all bots')
ok(cap2.take(61.0, 'oi'), 'a minute later it may come again')
cap3 = SOC.ChatCap()
said = 0
talkers = [SOC.Talker('b%d' % i, i, social) for i in range(100)]
for sec in range(600):
    for tk in talkers:
        if tk.line('friend' if sec % 2 else 'pull', float(sec), cap=cap3):
            said += 1
ok(said <= SOC.BURST + SOC.RATE * 10, '100 bots for 10 minutes stay under the run\'s cap (%d lines)' % said)
ok(said > SOC.RATE * 5, 'and still talk (%d lines)' % said)
# answers
tt = SOC.Talker('a', 2, social, seed=9)
eq(SOC.reply_to('bora party?', 'say', tt, free=True, fits=True)[0], 'yes_party', 'a party ask: yes when free and the level fits')
eq(SOC.reply_to('lf party crypt', 'say', tt, free=False)[0], 'no_party', 'in a party: no')
eq(SOC.reply_to('morri kkk', 'party', tt)[0], 'rip', 'a death')
eq(SOC.reply_to('upei', 'party', tt)[0], 'grats', 'a level')
eq(SOC.reply_to('boa drop', 'party', tt)[0], 'grats', 'a drop')
eq(SOC.reply_to('to sem pot', 'party', tt)[0], 'tip_pot', 'no potions')
eq(SOC.reply_to('eae Tester Aaa', 'say', tt, mentioned=True)[0], 'greet_back', 'a greeting')
eq(SOC.reply_to('flw galera', 'party', tt)[0], 'bye_back', 'a goodbye')
eq(SOC.reply_to('onde vc ta?', 'pm', tt)[0], 'unsure', 'a question')
eq(SOC.reply_to('', 'pm', tt), None, 'nothing')
lo_t = SOC.Talker('h', 1, hunter, seed=1)
ok(SOC.reply_to('oi', 'pm', tt)[1] > SOC.reply_to('oi', 'pm', lo_t)[1], 'a social bot answers more often')
ok(SOC.reply_to('oi', 'pm', tt)[1] > SOC.reply_to('oi', 'say', tt)[1], 'a private message more than a line in the air')
ok(SOC.reply_to('oi', 'say', tt, mentioned=True)[1] > SOC.reply_to('oi', 'say', tt)[1], 'its name: more')
ok(SOC.reply_to('hmm', 'pm', tt)[1] < 0.5, 'a plain line seldom')
ok(all(SOC.reply_to(x, 'pm', tt)[1] <= 0.95 for x in ('oi', 'bora party?', 'upei')), 'never sure: sometimes no answer')
runs = [SOC.answers('upei', 'party', SOC.Talker('s', 4, social, seed=s)) for s in range(200)]
ok(0 < runs.count(None) < 200, 'some answer, some do not')
eq([SOC.answers('upei', 'party', SOC.Talker('s', 4, social, seed=s)) for s in range(20)], runs[:20], 'seeded answers')
ok(SOC.is_answer('vlw') and SOC.is_answer('OK') and not SOC.is_answer('bora party?'), 'an answer gets no answer (no endless loop)')
ts = SOC.Talker('q', 1, social, seed=3)
w1 = ts.schedule(10.0, 'pm', 'B', 'grats')
ok(11.0 <= w1 <= 16.0, 'typing 1 to 6 s')
eq(ts.due(10.5), [], 'not before the typing time')
eq(len(ts.due(16.1)), 1, 'then due once')
for i in range(6):
    ts.schedule(20.0, 'say', 'B', 'ack')
eq(len(ts.queue), 4, 'no more than 4 answers waiting')
ok(SOC.rare_drop('Loot of a dragon: a unique ember blade, 20 gold coins') and not SOC.rare_drop('Loot of a rat: 3 gold coins'), 'a drop worth a word')

# ---------------------------------------------------------------- deliveries and refusals
D = SOC.Deliveries()
D.expect('pm', 'A', ['B'], 'oi', 0.0)
D.expect('party', 'A', ['A', 'B', 'C'], 'puxa mais', 0.0)
eq(len(D.pending), 3, 'the sender itself is not waited for')
ok(D.heard('B', 'A', 'oi', 'pm') and not D.heard('B', 'A', 'oi', 'pm'), 'the message arrived (once)')
D.heard('B', 'A', 'puxa mais', 'party')
eq(D.due(5.0, lambda n: True), [], 'within the wait: nothing due')
due = D.due(20.0, lambda n: True)
eq([(d['kind'], d['to']) for d in due], [('party', 'C')], 'a party line C never saw: a finding')
D.expect('pm', 'A', ['C'], 'oi', 30.0)
eq(D.due(60.0, lambda n: n != 'C'), [], 'the receiver logged out: no finding')
D.spoke('A', 'say', 'bora party?', 100.0)
eq(D.refused('A', 'You are muted for 30 seconds.', 101.0), ('muted', 'say', 'bora party?'), 'a mute right after a line: that line\'s')
eq(D.refused('A', 'You are muted.', 200.0), None, 'a mute long after: not this line\'s')
eq(D.refused('A', 'You see a sword.', 101.0), None, 'not a refusal')
eq(SOC.refusal('A player with this name is not online.'), 'not online', 'a private message to nobody')
eq(SOC.refusal('O jogador Tester Abc não está online.'), 'not online', 'the pt-BR line')
eq(SOC.refusal('You may only place one offer in two minutes.'), 'spam guard', 'the trade channel guard')

# ---------------------------------------------------------------- packets
s = SOC.pstr


def talk_pkt(name, kind, tail, text, level=100):
    return b'\xaa' + struct.pack('<I', 7) + s(name) + struct.pack('<H', level) + bytes([kind]) + tail + s(text)


msg = (b'\x8c\x01\x02\x03\x04\x50' + talk_pkt('Tester Bbb', SOC.SAY, struct.pack('<HHB', 1000, 1000, 7), 'oi')
       + talk_pkt('Tester Ccc', SOC.CHANNEL_Y, struct.pack('<H', 1), 'puxa mais') + talk_pkt('Tester Ddd', SOC.PRIVATE_FROM, b'', 'eae, upou?')
       + talk_pkt('Rat', SOC.MONSTER_SAY, struct.pack('<HHB', 1, 2, 7), 'Meep!') + talk_pkt('Ana', SOC.PRIVATE_NP, struct.pack('<HHB', 100, 100, 7), 'Welcome!'))
rows_ = SOC.parse_talk(msg)
eq([(r['name'], SOC.channel_of(r), r['text']) for r in rows_],
   [('Tester Bbb', 'say', 'oi'), ('Tester Ccc', 'party', 'puxa mais'), ('Tester Ddd', 'pm', 'eae, upou?'), ('Rat', None, 'Meep!'),
    ('Ana', None, 'Welcome!')], 'say, party channel, private message; a monster and an NPC are no tester line')
eq(SOC.parse_talk(b'\xaa\x00\x01'), [], 'a cut message: nothing')
# O823: an NPC's answer (type 10) carries the NPC's position like a say (the engine's sendCreatureSay): read without it, the text
# was taken from the position bytes and the bots heard no NPC
_npc = talk_pkt('Osric the Chandler', SOC.PRIVATE_NP, struct.pack('<HHB', 32960, 32081, 7), 'Welcome, Tester Adb! I sell {candles}.', level=0)
eq([(r['name'], r['text']) for r in SOC.parse_talk(_npc)], [('Osric the Chandler', 'Welcome, Tester Adb! I sell {candles}.')],
   'O823: an NPC answer with its position is read')
eq([r['text'] for r in SOC.parse_talk(talk_pkt('Tester Bbb', 9, struct.pack('<HHB', 1, 2, 7), 'kah dhun'))], ['kah dhun'], 'O823: a spell words line')
eq(SOC.parse_talk(b'\x10\xaa' + talk_pkt('Tester Bbb', SOC.CHANNEL_Y, struct.pack('<H', 6), 'vendo loot'))[0]['channel'], 6,
   'a stray 0xAA byte before the speech is skipped')
eq(SOC.pkt_say('oi'), b'\x96\x01\x02\x00oi', 'say')
eq(SOC.pkt_channel(1, 'oi'), b'\x96\x07\x01\x00\x02\x00oi', 'a channel line')
eq(SOC.pkt_pm('Tester Bbb', 'oi'), b'\x96\x05\x0a\x00Tester Bbb\x02\x00oi', 'a private message')
eq(SOC.pkt_open(1), b'\x98\x01\x00', 'open a channel')
eq(SOC.pkt_open_asked(1), b'\x97\x98\x01\x00', 'O832: the party channel: the channel list first (the engine makes the channel there)')
eq(SOC.pkt_open_asked(0), b'\x97\x98\x00\x00', 'O832: the guild channel too')
eq(SOC.pkt_open_asked(5), b'\x98\x05\x00', 'O832: a public channel: 0x98 alone')
chans = b'\xab\x03' + struct.pack('<H', 6) + s('Trade') + struct.pack('<H', 7) + s('Help') + struct.pack('<H', 21) + s('Drops')
eq(SOC.parse_channels(chans), {6: 'Trade', 7: 'Help', 21: 'Drops'}, 'the channel list')
eq(SOC.trade_channel(SOC.parse_channels(chans)), 6, 'the trade channel')
eq(SOC.trade_channel({7: 'Help', 9: 'Trade Help'}), None, 'never the Help channel (its assistant answers every line)')
eq(SOC.parse_opened(b'\x00\xac\x01\x00\x05\x00Party\x00\x00', [1, 6]), {1}, 'the party channel opened')
eq(SOC.invite_seen('Tester Aaa has invited you to his party.'), 'Tester Aaa', 'the invite text')
eq(SOC.invite_seen('Tester Aaa convidou você para a party.'), 'Tester Aaa', 'the invite text in pt-BR')
eq(SOC.invite_seen('Tester Aaa has joined the party.'), None, 'not an invite')
ok(SOC.shield_invited(b'\x91' + struct.pack('<I', 0x10000001) + b'\x01', 0x10000001), 'the invite shield on the leader')
ok(not SOC.shield_invited(b'\x91' + struct.pack('<I', 0x10000001) + b'\x03', 0x10000001), 'another shield')

# ---------------------------------------------------------------- the report
st = SOC.new_social(rule)
st['parties'].update(formed=3, ended=2, size_sum=5, dur_sum=1200.0, invites=6, joins=4, unseen=1, handovers=1, leaves={'logout': 2})
st.update(hunt_s=600.0, hunt_party_s=300.0, lines={'say': 4, 'party': 9, 'pm': 2}, heard={'party': 7}, replies=3)
st['share'].update(looks=10, working=7, off={'distance': 3})
st['findings'] = {'a join the server refused': {'n': 1, 'first': {'bot': 'Tester Bbb', 'detail': 'x'}, 'examples': []}}
txt = '\n'.join(SOC.report_lines(st))
for want in ('== Parties and talk (O804)', 'parties formed 3 (ended 2): mean size 2.5, mean length 10.0 min', 'never reached the tester 1',
             'hunting time in a party: 50 %', 'shared experience working in 70 % of 10 party looks', 'off: distance 3',
             'lines said: party 9, pm 2, say 4', 'answers 3', '1x a join the server refused'):
    ok(want in txt, 'report: ' + want)
eq(SOC.report_lines(None), [], 'no table: no section')

# ---------------------------------------------------------------- the rules of the words
try:
    import check_names as CN
except ImportError:
    CN = None
allw = [x for k in SOC.LINES.values() for lang in k.values() for x in lang]
if CN is not None:
    eq([x for x in allw if CN.name_hit(x)], [], 'no line names another game or server (check_names.py)')
BAD = ('idiota', 'burro', 'noob', 'lixo', 'merda', 'porra', 'caralho', 'fdp', 'stupid', 'idiot', 'trash', 'damn', 'hell')
eq([x for x in allw if any(b in x.lower().split() for b in BAD)], [], 'no offensive word')
ok(all(len(x) <= 40 for x in allw), 'short lines')
ok(all(x.encode('latin-1', 'replace').decode('latin-1') == x for x in allw), 'every line fits the protocol (latin-1)')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402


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


async def _no_sleep(*a, **k):
    return None
_real_sleep = asyncio.sleep
asyncio.sleep = _no_sleep
try:
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()
    res = T.Results(2)

    def mk(i, name, level, pos):
        b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': level, 'class': 'Ranger'}, Args(), 1, res,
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

    A = mk(1, 'Tester Aaa', 100, (1000, 1000, 7))
    B = mk(2, 'Tester Bbb', 110, (1003, 1000, 7))
    ok(A.walking() and A.hub() is B.hub(), 'one hub for the bots of a run')
    eq(A.social_state(0.0)['near'], 1, 'B is near and its level shares')
    # A invites B
    ok(asyncio.run(A.party_life({'stop': False})), 'A looks for a party and invites B')
    inv = [p for p in A.conn.out if p[:1] == b'\xa3']
    eq(inv, [b'\xa3' + struct.pack('<I', B.cid)], 'the invite packet names B')
    _i = A.conn.out.index(inv[0])
    eq(A.conn.out[_i - 1], b'\xa5' + struct.pack('<I', B.cid), 'O832: a revoke of an engine invite that may still stand goes right before it')
    P = A.hub().parties
    eq(P.invited('Tester Aaa'), ['Tester Bbb'], 'the bots note the invite')
    # the invite reaches B (its text), B joins and the helper lists it
    B.on_text('Tester Aaa has invited you to his party.')
    now_ = time.monotonic()
    eq(P.waiting_for('Tester Bbb', now_), ['Tester Aaa'], 'the invite text: it reached B')
    eq(B.social_state(now_).get('invite_from'), 'Tester Aaa', 'B\'s needs see the invite')
    pick = B.decide(now_)
    eq((pick[0], round(pick[2])), ('party', 92), 'the act loop picks the answer to the invite (score 92, no cooldown)')
    B.answers['party'] = {'leader': 'Tester Aaa', 'size': 2, 'members': ['Tester Bbb']}
    B.talker_of().rng = random.Random(0)   # 0.84 < 0.85: it joins
    ok(asyncio.run(B.party_life({'stop': False})), 'B answers the invite')
    eq([p for p in B.conn.out if p[:1] == b'\xa4'], [b'\xa4' + struct.pack('<I', A.cid)], 'the join packet names the leader')
    eq((P.group_of('Tester Bbb').leader, res.d['social']['parties']['formed']), ('Tester Aaa', 1), 'a party formed')
    ok('Tester Aaa' in B.talker_of().friends and 'Tester Bbb' in A.talker_of().friends, 'they are friends now')
    ok(SOC.pkt_open_asked(1) in B.conn.out and SOC.pkt_open_asked(1) in A.conn.out, 'O832: each asks the channel list right before the party channel')
    # the server confirms the channel; a party line is heard by the other
    for bot in (A, B):
        bot.read(b'\xac\x01\x00\x05\x00Party\x00\x00')
    ok(1 in A.chan_open and 1 in B.chan_open, '0xAC: the party channel is open')
    A.talker_of().next_ok = 0.0
    line = A.talk('pull', 'party')
    ok(line and SOC.pkt_channel(1, line) in A.conn.out, 'A says a line in the party channel')
    eq(len(A.hub().deliveries.pending), 1, 'B is waited for')
    B.read(talk_pkt('Tester Aaa', SOC.CHANNEL_Y, struct.pack('<H', 1), line, 100))
    eq((len(A.hub().deliveries.pending), res.d['social']['heard'].get('party')), (0, 1), 'B saw it')
    # the leader reads its party: the shared experience switch
    A.answers['party'] = {'leader': 'Tester Aaa', 'size': 2, 'members': ['Tester Bbb'], 'shareActive': False, 'shareEnabled': False,
                          'problems': []}
    asyncio.run(A.party_look(P.group_of('Tester Aaa')))
    ok(b'\xa8\x01' in A.conn.out, 'the leader switches shared experience on')
    eq(res.d['social']['share']['off'], {'the leader has not switched it on': 1}, 'why it is off')
    A.answers['party'] = {'leader': 'Tester Aaa', 'size': 2, 'members': [], 'shareActive': True, 'shareEnabled': True}
    asyncio.run(A.party_look(P.group_of('Tester Aaa')))
    asyncio.run(A.party_look(P.group_of('Tester Aaa')))
    ok("the party the helper sees differs from the bots' own view" in res.d['social']['findings'], 'two looks without B: a finding')
    eq(res.d['social']['share']['working'], 2, 'working looks counted')
    # a private message that the server refuses
    B.talker_of().next_ok = 0.0
    ok(B.talk('friend', 'pm', to='Tester Aaa'), 'a word to a friend')
    B.on_text('A player with this name is not online.')
    ok(any(k.startswith('a line the server refused') for k in res.d['social']['findings']), 'the refusal is a finding')
    # the staff map
    v = T.BL.decision_view('party', 'x', 50, party='in a party of 2, leader Tester Aaa', said=('party', 'puxa mais'))
    ok('leader Tester Aaa' in v['why'] and v['plan'][-1] == 'Last line (party): puxa mais', 'the staff map shows the party and the last line')
    # the logout: the party ends (one member, no invite)
    A.alive = False
    eq(P.left('Tester Aaa', 1.0, 'logout'), ('ended', None), 'the leader of a party of two logs out: it ends')
    ok(P.free('Tester Bbb'), 'B is free again')
    # a bot of the run of before keeps its random party step
    T.PARTY_BUSY.clear()
    old = T.TesterBot.__new__(T.TesterBot)
    old.name, stepped = 'Tester Old', []
    old.party_step = lambda: stepped.append(1)
    eq((asyncio.run(old.do_party(None)), stepped), (True, [1]), '--teleports: the random party step as before')
finally:
    asyncio.sleep = _real_sleep
    T.ONLINE.clear()
    T.PARTY_BUSY.clear()

print('tester_social_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
