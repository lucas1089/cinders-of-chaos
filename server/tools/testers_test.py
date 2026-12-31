#!/usr/bin/env python3
"""Tests of the tester bots (tester_core.py, testers.py; server/README.md "Tester bots"): the behaviour scheduling, the
anomaly rules, the texts the bots read, the server log parsing and the report, the client key file rules, the setup
rows and the cleanup that deletes only testers by exact ids, a bot's reading of health, death and shop packets.

Run: python3 -I server/tools/testers_test.py (standard library only; no database, no server)."""
import asyncio
import contextlib
import io
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time as _time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402
import loadtest as LT  # noqa: E402
import tester_core as TC  # noqa: E402
import testers as T  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- scheduling
eq(TC.pick({'a': 1, 'b': 0}, random.Random(1), {'a', 'b'}), 'a', 'a zero weight is never picked')
eq(TC.pick({'a': 5}, random.Random(1), set()), None, 'nothing ready: None')
s = TC.Scheduler(7)
seen = {}
now = 0.0
for _ in range(4000):
    name = s.next(now)
    seen[name] = seen.get(name, 0) + 1
    now += 10
ok(set(seen) == {k for k, (w, _) in TC.BEHAVIOURS.items() if w > 0}, 'every weighted behaviour runs in a long run (O803: rest and back are picked by need only)')
ok(seen['hunt'] > seen['town'] * 3, 'hunting is far more common than going to town')
eq(seen['relog'] <= 4000 * 10 // 600 + 1, True, 'relog honours its cooldown')
s = TC.Scheduler(1, {'relog': (1, 600)})
eq([s.next(0), s.next(1), s.next(599), s.next(600)], ['relog', None, None, 'relog'], 'cooldowns')
first = (lambda sc: [sc.next(0), sc.next(30), sc.next(60)])
eq(first(TC.Scheduler(3)), first(TC.Scheduler(3)), 'a seed gives the same choices')

# ---------------------------------------------------------------- texts and anomaly rules
eq(TC.classify('[tester-helper] info {"cid":5,"level":30}'), ('helper', ('info', {'cid': 5, 'level': 30})), 'helper')
# O821: a helper answer over 8000 bytes comes in pieces (textsplit.lua cuts after a space, else at the size); joined again
_long = '[tester-helper] npcs ' + json.dumps({'rows': ['npc %d stands here' % i for i in range(900)]})
_pieces, _rest = [], _long
while len(_rest) > 8000:
    _cut = _rest[:8000].rfind(' ') + 1 or 8000
    _pieces.append(_rest[:_cut])
    _rest = _rest[_cut:]
_pieces.append(_rest)
_buf, _out = None, []
for _p in _pieces:
    _buf, _t = TC.helper_join(_buf, _p)
    if _t is not None:
        _out.append(_t)
eq((len(_pieces) > 2, _out, _buf), (True, [_long], None), 'a split helper answer is joined to one line')
eq(TC.classify(_out[0])[1][1]['rows'][899], 'npc 899 stands here', 'the joined answer parses')
eq(TC.helper_join(None, 'You are exhausted.'), (None, 'You are exhausted.'), 'another text passes')
eq(TC.helper_join(None, '[tester-helper] bag {"used":'), (None, '[tester-helper] bag {"used":'), 'a short broken helper line passes as before')
_b, _t = TC.helper_join(None, _pieces[0])
eq(TC.helper_join(_b, 'x' * (TC.HELPER_JOIN_MAX + 1)), (None, None), 'a buffer that never parses is dropped')
eq(TC.classify('Lua Script Error: [Action Interface] data/x.lua:12: attempt to index a nil value')[0], 'lua_error',
   'a Lua error text')
eq(TC.classify('You are exhausted.'), ('failure', 'exhausted'), 'a failure text')
eq(TC.classify('You gained 1500 experience points.'), ('xp', 1500), 'experience')
eq(TC.classify('Loot of a dragon: 120 gold coins, 3 platinum coins, a dragon shield'), ('loot', ('dragon', 420)),
   'loot gold')
eq(TC.classify('You advanced from Level 30 to Level 31.'), ('advance', (30, 31)), 'level up')
eq(TC.classify('You are dead.'), ('death', None), 'death text')
eq(TC.classify('Hello there'), (None, None), 'any other text')
eq(TC.xp_anomaly(100, -3), 'negative experience gain', 'negative xp')
eq(TC.xp_anomaly(100, 10 ** 12), 'absurd experience gain', 'absurd xp')
eq(TC.xp_anomaly(100, 5000), None, 'normal xp')
eq(TC.gold_anomaly(100, -1), 'negative gold', 'negative gold')
eq(TC.gold_anomaly(100, 10 ** 9), 'absurd gold in one corpse', 'absurd gold')
eq(TC.gold_anomaly(100, 300), None, 'normal gold')
eq(TC.health_anomaly(100, 0, True, 0.1), 'death within one hit from full health', 'one hit from full')
eq(TC.health_anomaly(100, 0, True), None, 'no health ever seen (age unknown): the 100 is the start value, no anomaly')
eq(TC.health_anomaly(100, 0, True, 0.1, seen=False), None, 'not seen: none')
eq(TC.health_anomaly(100, 0, True, 12.0), None, 'full health seen 12 s ago says nothing about the last hit')
eq(TC.health_anomaly(60, 0, True, 0.1), None, 'a death after damage')
eq(TC.health_anomaly(100, 70, False, 0.1), None, 'a hit')
eq(TC.health_anomaly(100, 0, False, 0.1), 'death within one hit from full health', 'the update to 0 %')

# where a tester hunts: the whole band (the marks print hunting levels since 2026-10-27) at or under the level
HUNTS = [(1, 20, 1, 1, 7), (20, 40, 2, 2, 7), (40, 60, 3, 3, 7), (40, 180, 4, 4, 7), (80, 120, 5, 5, 7), (1, 40, 6, 6, 7)]
eq([h[:2] for h in TC.safe_hunts(HUNTS, 30)], [(1, 20)], 'level 30: bands up to 30 (not 20-40, not 40-180)')
eq([h[:2] for h in TC.safe_hunts(HUNTS, 45)], [(20, 40), (1, 40)], 'level 45: bands up to 45, the highest ones')
eq([h[:2] for h in TC.safe_hunts(HUNTS, 100)], [(40, 60)], 'level 100: up to 100, the highest top')
eq([h[:2] for h in TC.safe_hunts(HUNTS, 4)], [(1, 20)], 'nothing that low: the lowest band')
eq(all(h[1] <= 45 for h in TC.safe_hunts(HUNTS, 45)), True, 'never a band over the level (no second doubling)')

# resting in the temple after a death: 20 s, doubled for each death in a row, at most 5 minutes, forgotten after 5 minutes
eq(TC.death_rest([100.0], 100.0), 20.0, 'first death: 20 s')
eq(TC.death_rest([100.0, 130.0], 130.0), 40.0, 'second within 5 minutes: 40 s')
eq(TC.death_rest([100.0, 130.0, 170.0, 200.0], 200.0), 160.0, 'fourth: 160 s')
eq(TC.death_rest([0.0] + [float(i) for i in range(100, 110)], 110.0), 300.0, 'at most 300 s')
eq(TC.death_rest([0.0, 1000.0], 1000.0), 20.0, 'a death long ago is not in a row')


t = b'Hello world'
msg = b'\xb4\x16' + struct.pack('<H', len(t)) + t + b'\x8c\x01\x02'
eq(TC.strings_of(msg), ['Hello world'], 'protocol strings by their length')
eq(TC.strings_of(b'\x41\x00' + b'x' * 10), [], 'a length that does not fit is not a string')

# ---------------------------------------------------------------- the server log and the report
log = [
    '[2026-10-20 10:00:00] Lua Script Error: [Scripts Interface]',
    'data/scripts/chaos/x.lua:callback',
    'data/scripts/chaos/x.lua:5: attempt to index a nil value',
    'some info line',
    '[2026-10-20 10:00:05] Lua Script Error: [Scripts Interface]',
    'data/scripts/chaos/x.lua:callback',
    'data/scripts/chaos/x.lua:5: attempt to index a nil value',
    '[2026-10-20 10:00:06] [Warning - Npc::loadFromXml] something odd',
    '[tester-anomaly] {"rule":"hit taken over 3x max health","who":"Tester Abc","damage":130000000}',
    '[tester-event] {"kind":"death","who":"Tester Abc"}',
    '[tester-anomaly] {broken',
    '[Error - mysql_real_query] Query: SELECT 1',
]
p = TC.parse_log(log)
eq(p['errors'], {'Lua Script Error: [Scripts Interface] | data/scripts/chaos/x.lua:callback | '
                 'data/scripts/chaos/x.lua:5: attempt to index a nil value': 2,
                 '[Error - mysql_real_query] Query: SELECT 1': 1}, 'errors grouped as chaos-ctl errors')
eq(list(p['warnings'].values()), [1], 'a warning')
eq([a['rule'] for a in p['anomalies']], ['hit taken over 3x max health'], 'the anomaly line (a broken one skipped)')
eq(p['anomalies'][0]['line'], 9, 'with its line')
eq(p['events'][0]['kind'], 'death', 'the death event')
run = {'started': 'a', 'ended': 'b', 'bots': 3, 'logins': 4, 'deaths': 1,
       'behaviours': {'shop': {'tried': 2, 'ok': 1, 'failed': 1}},
       'failures': {'exhausted': 9, 'cannot use object': 2}, 'lua_errors': {'x.lua:5: boom': 1},
       'kicks': {'You have been idle': 1},
       'anomalies': [{'rule': 'death within one hit from full health', 'who': 'Tester Abd'}],
       'first': {'fail:cannot use object': {'bot': 'Tester Abd', 'did': 'depot'},
                 'lua:x.lua:5: boom': {'bot': 'Tester Abe', 'did': 'opcodes'}},
       'coverage': {'autoloot': {'tried': 3, 'ok': 3, 'errors': 0}, 'arena': {'why': 'needs two parties'},
                    'bazaar': {'why': 'out of scope: trades with real players'},
                    'charms': {'tried': 29, 'ok': 0, 'errors': 0},
                    'veiled': {'tried': 4, 'ok': 0, 'errors': 0, 'refused': 2}}}
r = TC.build_report(run, p)
for want in ('2x Lua Script Error', 'Anomalies (2)', 'hit taken over 3x max health', '9x exhausted (expected in play)',
             '2x cannot use object (first: Tester Abd after depot)', '1x x.lua:5: boom (first: Tester Abe after opcodes)',
             '1x You have been idle', 'shop', 'never reached: needs two parties'):
    ok(want in r, 'the report has %r' % want)
ok('autoloot' not in r, 'fine systems are not listed')
ok('no answer, no error: charms' in r, 'sent but never answered: one line')
ok('veiled' in r and 'veiled' not in r.split('no answer, no error:')[1], 'a refused system keeps its own line')
ok('never reached: out of scope: trades with real players: bazaar' in r, 'out of scope systems share one line per reason')
ok('charms' in r and '(1 systems fine: not listed)' in r, 'a system never ok is; the count')

# a monster named "Terror Bird" is no error; the bots' own records stay out of the error list; a guard warning keeps
# its stack traceback; the deaths the server logged, by killer, beside the bots' own count
p2 = TC.parse_log([
    '[tester-event] {"kind":"death","who":"Tester Aad","level":30,"killer":"Terror Bird"}',
    '[tester-event] {"kind":"death","who":"Tester Aas","level":30,"killer":"Terror Bird"}',
    '[2026-10-22 21:00:00] [Warning - Chaos] Position:sendMagicEffect with effect nil refused',
    'stack traceback:',
    '\t[C]: in function \'sendMagicEffect\'',
    '\tdata/scripts/chaos/raid.lua:907: in function \'fxAt\'',
    '\tdata/scripts/chaos/raid.lua:950: in function <x>',
    'Loading map done',
    '> Warning: run as root',
    'Server online',
])
eq(p2['errors'], {}, 'no error in death records of a "Terror" monster')
eq(len(p2['events']), 2, 'both deaths are events')
ok(any('raid.lua:907' in w for w in p2['warnings']), 'the warning keeps its traceback')
ok(not any('raid.lua:950' in w for w in p2['warnings']), 'three lines of it')
ok('> Warning: run as root' in p2['warnings'], 'a warning without a traceback stands alone')
eq(TC.is_error('[Error - mysql_real_query] x'), True, 'Error is an error')
eq(TC.is_error('Terror Bird killed Tester Aad'), False, 'Terror is not')
r2 = TC.build_report({'deaths': 9}, p2)
ok('== Deaths on the server (2; the bots counted 9)' in r2, 'server deaths beside the bots count')
ok('by killer: Terror Bird 2' in r2 and 'by tester: Tester Aad 1, Tester Aas 1' in r2, 'deaths by killer and tester')

# O802: the TFS 1.4 timer error prints the interface, the caller and "(Unknown scriptfile)" before its message; the report
# names the script and the error, the stack traceback is skipped (a frame "in function 'error'" is no new error)
p3 = TC.parse_log([
    '[2026-11-29 23:00:00] Lua Script Error: [Main Interface] ',
    'in a timer event called from: ',
    '(Unknown scriptfile)',
    'data/scripts/x.lua:12: attempt to index a nil value',
    'stack traceback:',
    "\t[C]: in function 'error'",
    '\tdata/scripts/x.lua:12: in function <data/scripts/x.lua:10>',
    '[2026-11-29 23:00:01] Lua Script Error: [Main Interface] ',
    'in a timer event called from: ',
    '(Unknown scriptfile)',
    'data/scripts/x.lua:12: attempt to index a nil value',
    'stack traceback:',
    "\t[C]: in function 'error'",
    'Server online',
])
eq(p3['errors'], {'Lua Script Error: [Main Interface] | in a timer event called from: | (Unknown scriptfile) | '
                  'data/scripts/x.lua:12: attempt to index a nil value': 2},
   'a timer error is joined up to its message line, its traceback skipped')

# ---------------------------------------------------------------- names, accounts, the key file
eq([T.tester_name(i) for i in (0, 1, 26, 150)], ['Tester Aaa', 'Tester Aab', 'Tester Aba', 'Tester Afu'], 'names')
ok(all(T.safe_name(T.tester_name(i)) for i in range(T.TC.MAX_BOTS * 3)), 'every generated name fits the pattern')
ok(T.safe_account(T.new_account_name()) and T.new_account_name() != T.new_account_name(), 'random account names')
ok(not T.safe_account('tstbot') and not T.safe_account('tstbot0123456789x') and not T.safe_account("tstbot' OR 1"),
   'account name pattern')
ok(not T.safe_name("Tester A'b") and not T.safe_name('Ana'), 'name pattern')
eq(T.dev_key_allowed('clientGuardAllowDevKey = true\n'), True, 'dev key on')
eq(T.dev_key_allowed('-- clientGuardAllowDevKey = true\nclientGuardAllowDevKey = false\n'), False, 'dev key off')
eq(T.dev_key_allowed(''), False, 'no setting')
eq(T.binds_only_global('bindOnlyGlobalAddress = true'), True, 'bind only global')

# the client build the bots announce (the engine's ClientGuard::gateReason refuses a build below min_package)
MAN = '{"payload": "{\\"version\\": 9, \\"min_package\\": 16, \\"files\\": []}", "signature": "ab"}'
eq(T.manifest_floor(MAN), 16, 'min_package inside the escaped payload')
eq(T.manifest_floor('{"min_package": 3}'), 3, 'plain min_package')
eq(T.manifest_floor('{}'), None, 'no min_package')
reader = lambda path: {'/m.json': MAN}[path]  # noqa: E731
eq(T.guard_build('', reader), 1, 'no guard settings: build 1')
eq(T.guard_build('clientGuardManifest = "/m.json"\n', reader), 16, 'the manifest floor')
eq(T.guard_build('-- clientGuardManifest = "/m.json"\n', reader), 1, 'a comment is no setting')
eq(T.guard_build('clientGuardManifest = "/missing.json"\n', lambda p: open(p).read()), 1, 'unreadable manifest: build 1')
eq(T.guard_build('clientGuardBuilds = "14, 15,17"\nclientGuardManifest = "/m.json"\n', reader), 17,
   'the newest listed build at or above the floor')
eq(T.guard_build('clientGuardBuilds = "12 13"\n', reader), 13, 'the newest listed build')
eq(T.guard_build('clientGuardManifest = os.getenv("X") or ""\n', reader), 1, 'an expression is no path')

# the login key: rsaKeyFile as the engine reads it (patch 0046), not always key.pem
PROD = 'rsaKeyFile = os.getenv("CHAOS_RSA_KEY_FILE") or "key.pem"\n'
eq(T.login_key_file('', '/srv', {}), ('/srv/key.pem', False), 'no setting: key.pem of the server folder')
eq(T.login_key_file(PROD, '/srv', {'CHAOS_RSA_KEY_FILE': '/etc/chaos/rsa/login.pem'}),
   ('/etc/chaos/rsa/login.pem', True), 'the chaos.env key')
eq(T.login_key_file(PROD, '/srv', {'CHAOS_RSA_KEY_FILE': ' /k/new.pem , /k/old.pem'}), ('/k/new.pem', True),
   'a rotation: the first key')
eq(T.login_key_file(PROD, '/srv', {'CHAOS_RSA_KEY_FILE': ''}), ('/srv/key.pem', False), 'empty env: key.pem')
eq(T.login_key_file(PROD, '/srv', {}), ('/srv/key.pem', False), 'no env: key.pem')
eq(T.login_key_file('rsaKeyFile = "keys/a.pem"\n', '/srv', {}), ('/srv/keys/a.pem', True), 'a relative path')
eq(T.login_key_file('-- rsaKeyFile = "/x.pem"\n', '/srv', {}), ('/srv/key.pem', False), 'a comment is no setting')

tmp = tempfile.mkdtemp()
key = os.path.join(tmp, 'key')


def key_error(text, mode=0o600):
    with open(key, 'w') as f:
        f.write(text)
    os.chmod(key, mode)
    try:
        T.read_key_file(key)
    except SystemExit as e:
        return str(e)
    return None


eq(key_error('ab' * 32), None, 'a 64 hex key in a 0600 file')
ok('group or others' in key_error('ab' * 32, 0o644), 'a readable file is refused')
ok('not 64 hex' in key_error('abc'), 'a short key is refused')
ok('development key' in key_error(LT.GUARD_DEV_KEY.hex()), 'the dev key is refused')
try:
    T.read_key_file(os.path.join(tmp, 'none'))
    eq(True, False, 'a missing key file is refused')
except SystemExit as e:
    ok('README' in str(e), 'a missing key file points to the README')
for flag in ('--client-key', '--dev-key'):
    try:
        T.parse(['run', flag, 'ab' * 32])
        eq(True, False, '%s is refused' % flag)
    except SystemExit as e:
        ok('never the command line' in str(e), '%s: the key never on the command line' % flag)
try:
    T.parse(['run', '--server-dir', tmp])
    eq(True, False, 'run needs --key-file')
except SystemExit as e:
    ok('--key-file' in str(e), 'run needs --key-file')

# ---------------------------------------------------------------- password hashes: salted PBKDF2 only
h = T.pbkdf2_hash('pw', 1000)
ok(h.startswith('pbkdf2-sha256$1000$'), 'a tester password is PBKDF2')
ok(h != T.pbkdf2_hash('pw', 1000), 'with its own salt')
try:
    T.parse(['setup', '--server-dir', '/x', '--hash-iterations', '0'])
    ok(False, '--hash-iterations 0 is refused')
except SystemExit as e:
    ok('SHA-1' in str(e), '--hash-iterations 0 is refused')

# ---------------------------------------------------------------- setup rows
bot = {'account': 'tstbot0123456789', 'password': 'x', 'name': 'Tester Aaa', 'vocation': 4, 'level': 100, 'hp': 900,
       'mana': 400, 'ml': 9, 'skill': 70, 'town': 1, 'pos': [100, 200, 7]}
st = T.setup_statements([bot], lambda b: 'HASH')
ok("VALUES ('tstbot0123456789', 'HASH', '', 1)" in st[0], 'the account: type 1 (a player)')
ok("SELECT 'Tester Aaa', `id`, 1, 4, 100" in st[1], 'the character: group 1 (a player), never staff')
ok("SELECT `id`, 7102900, 1 FROM `players` WHERE `name` = 'Tester Aaa'" in st[2], 'the tester storage')
eq(len(st), 6, 'account, character, marker and hunt spot rows')
ok(', 3000, 1, 100, 200, 7' in st[1], 'O656: a bot with no cap keeps the old 3000')
# O822: the character is male, the sex of its look 128 (the column's default 0 made a female in a male look: the engine's mount
# toggle refuses silently for a look of the other sex, Player::toggleMount, and the outfit window is the female one)
ok("`looktype`, `sex`)" in st[1] and "86400, 128, 1 FROM" in st[1], 'O822: a male tester in the male look 128')
st2 = T.setup_statements([dict(bot, cap=17970 + 92 * 25)], lambda b: 'HASH')
ok(', 20270, 1, 100, 200, 7' in st2[1], 'O656: the capacity of the bot is the real one of its level (17970 + gaincap a level)')
st3 = T.setup_statements([dict(bot, balance=52000)], lambda b: 'HASH')
eq((len(st3), st3[2]), (7, "UPDATE `players` SET `balance` = 52000 WHERE `name` = 'Tester Aaa';"), 'setup --story-act: the bank gold of the acts before')
for _bad in (['setup', '--server-dir', '/s', '--story-act', '2'], ['run', '--server-dir', '/s', '--key-file', '/k', '--closed', '--worldwalk',
                                                                     '--story-end', '2']):
    try:
        T.parse(_bad)
        ok(False, 'refused: %s' % _bad)
    except SystemExit:
        ok(True, 'refused: %s' % _bad)
eq(T.parse(['setup', '--server-dir', '/s', '--worldwalk', '--story-act', '3']).story_act, 3, '--story-act with --worldwalk')
try:
    T.setup_statements([dict(bot, name="Tester A'a")], lambda b: 'HASH')
    eq(True, False, 'a bad name never reaches SQL')
except AssertionError:
    pass

# ---------------------------------------------------------------- cleanup: exact ids of testers only
cand = [
    ('10', 'Tester Aaa', '5', 'tstbot0123456789', '1'),   # a tester
    ('11', 'Tester Aab', '6', 'tstbotabcdefabcd', '1'),   # a tester the state lost (orphan)
    ('12', 'Tester Aac', '7', 'realplayer', '1'),         # storage and name, a real account: kept
    ('13', 'Ana', '8', 'tstbot0123456788', '1'),          # a real name: kept
    ('14', 'Tester Aad', '9', 'tstbot0123456787', '0'),   # no marker: kept
]
players, accounts = T.cleanup_targets([], cand)
eq(sorted(players), [10, 11], 'only rows that pass every rule')
eq(sorted(accounts), [5, 6], 'their accounts')
stmts = T.cleanup_statements([('player_deaths', 'player_id'), ('chaos_bank', 'account_id'),
                              ('chaos_x', 'buyer_account_id'), ('chaos_y', 'gift_player_id'), ('bad`t', 'player_id'),
                              ('chaos_z', 'player_name')], players, accounts, True)
eq(stmts[0], 'DELETE FROM `player_deaths` WHERE `player_id` IN (10,11);', 'child rows by player id')
eq(stmts[1], 'DELETE FROM `chaos_bank` WHERE `account_id` IN (5,6);', 'child rows by account id')
eq(stmts[2], 'DELETE FROM `chaos_x` WHERE `buyer_account_id` IN (5,6);', 'an *_account_id column')
eq(stmts[3], 'DELETE FROM `chaos_y` WHERE `gift_player_id` IN (10,11);', 'a *_player_id column')
ok(not any('bad' in x or 'player_name' in x for x in stmts), 'odd table or column names are skipped')
ok('UPDATE `houses` SET `owner` = 0 WHERE `owner` IN (10,11);' in stmts, 'a house of a tester goes back')
ok(any(x.startswith('UPDATE `houses` SET `bid` = 0') and 'WHERE `highest_bidder` IN (10,11)' in x for x in stmts),
   'a bid of a tester is dropped, the owner of that house kept')
eq(stmts[-2], 'DELETE FROM `players` WHERE `id` IN (10,11);', 'the characters')
ok(stmts[-1].startswith('DELETE FROM `accounts` WHERE `id` IN (5,6) AND NOT EXISTS'), 'the accounts, when empty')
ok(not any('LIKE' in x for x in stmts), 'no LIKE in the cleanup')
eq(T.cleanup_statements([], set(), set())[0], 'DELETE FROM `players` WHERE `id` IN (NULL);', 'nothing: deletes nothing')

# a tester still in game is kicked (and saved) before its rows go: a deleted `players` row makes the engine's save fail
eq(T.kick_lines(['Tester Aab', "Tester A'a", 'Ana', 'Tester Aaa', 'Tester Aab']), ['kick Tester Aaa', 'kick Tester Aab'],
   'only exact tester names, once, sorted')
eq(T.kick_online('', ['Tester Aaa'], 0), 0, 'no server folder: nothing written')
with tempfile.TemporaryDirectory() as d:
    eq(T.kick_online(d, ['Tester Aaa', 'Ana'], 0), 1, 'one kick queued')
    with open(os.path.join(d, 'remote.cmd')) as f:
        eq(f.read(), 'kick Tester Aaa\n', 'remote.cmd line')
    eq(T.kick_online(d, [], 0), 0, 'no names: nothing')

# ---------------------------------------------------------------- the private state file
sp = os.path.join(tmp, 'state')
T.save_state(sp, {'bots': [bot]})
eq(oct(os.stat(T.state_path(sp)).st_mode & 0o777), '0o600', 'state.json is 0600')
eq(T.load_state(sp)['bots'][0]['name'], 'Tester Aaa', 'the state reads back')
eq(T.load_state(os.path.join(tmp, 'nothing')), {'bots': []}, 'no state: no bots')

# ---------------------------------------------------------------- what a bot reads
shop = (b'\x7a' + LT.string('Ulla') + struct.pack('<H', 2) + struct.pack('<HB', 7876, 0) + LT.string('health potion')
        + struct.pack('<III', 50, 45, 0) + struct.pack('<HB', 3000, 1) + LT.string('rope') + struct.pack('<III', 100, 0, 8))
items = T.parse_shop(b'\x10' + shop + b'\x00', 'Ulla')
eq([(i['id'], i['name'], i['buy'], i['sell']) for i in items], [(7876, 'health potion', 45, 0), (3000, 'rope', 0, 8)],
   'the NPC trade window')
eq(T.parse_shop(shop, 'Other'), None, 'another NPC')
# -1 as u32 is no price: not bought / not sold; flagged so the visit reports the unpatched server
shop2 = (b'\x7a' + LT.string('Ulla') + struct.pack('<H', 2) + struct.pack('<HB', 2553, 0) + LT.string('pick')
         + struct.pack('<III', 50, 50, 0xFFFFFFFF) + struct.pack('<HB', 3000, 0) + LT.string('rope') + struct.pack('<III', 100, 0xFFFFFFFF, 8))
items2 = T.parse_shop(shop2, 'Ulla')
eq([(i['buy'], i['sell'], i['unset']) for i in items2], [(50, 0, True), (0, 8, True)], '4294967295 is no price')
eq([i['unset'] for i in items], [False, False], 'a clean window is not flagged')
payload = json.dumps({'action': 'kill', 'data': {'k': 3, 'items': [{'id': 1, 'n': 1}]}})
eq(T.extended_messages(b'\x32\xee' + LT.string(payload)), [(0xee, payload)], 'an extended opcode message')
# O661: a 0x32 byte that ends a map update (an item id) right before a real message must not swallow its header
res = json.dumps({'action': 'result', 'data': {'ok': True, 'text': 'Ashen Throne placed.'}})
eq(T.extended_messages(b'\x6a\x10\x00\x20\x00\x07\x01\x55\x32' + b'\x32\xc0' + LT.string(res)), [(0xc0, res)],
   'a real extended message right after a stray 0x32 byte is found')
eq(T.extended_messages(b'\x32\x32\x32\xc0' + LT.string(res)), [(0xc0, res)], 'two stray 0x32 bytes before it')
two = json.dumps({'action': 'state', 'data': {'n': 2}})
eq(T.extended_messages(b'\x32\xc0' + LT.string(res) + b'\x32\xc0' + LT.string(two)), [(0xc0, res), (0xc0, two)], 'two messages in one packet')
eq(T.extended_messages(b'\x32\xc0\xff\x7f{'), [], 'a header whose length runs past the packet is no message')


class A:
    host = '10.0.0.1'
    ops = {'lootfilter': 238}
    after_login = ''
    on_answer = None


res = T.Results(1)
b = T.TesterBot(0, dict(bot), A(), 1, res, {'rotation': [], 'heal': None})
b.cid = 0x10000001
b.read(b'\x8c' + struct.pack('<I', b.cid) + b'\x64')
eq(b.health, 100, 'health from the creature health packet')
b.read(b'\x28\x00')
eq(res.d['deaths'], 1, 'the death window counts a death')
eq(res.d['anomalies'][0]['rule'], 'death within one hit from full health', 'dead from full health')
b.read(b'\xb4\x16' + LT.string('You are dead.'))

# a death at once after the login, health never seen: no anomaly (the first run filed 500 of them)
res0 = T.Results(1)
b0 = T.TesterBot(5, dict(bot), A(), 1, res0, {'rotation': [], 'heal': None})
b0.read(b'\x28\x00')
eq(res0.d['anomalies'], [], 'dead one second after the login: no anomaly from the bot (the helper has the exact rule)')
eq(len(b0.deaths_at), 1, 'the death time is kept')
b0.after_death = True
eq(round(TC.death_rest(b0.deaths_at, _time.monotonic())), 20, 'and the rest it asks for')

# the bot learns its own creature id from the helper's info (the login answer may come after the guard's challenge)
b2 = T.TesterBot(1, dict(bot), A(), 1, res, {'rotation': [], 'heal': None})
eq(b2.cid, 0, 'no creature id before the info')
b2.on_text('[tester-helper] info {"cid":268435999,"level":30}')
eq((b2.cid, T.ONLINE.get(268435999)), (268435999, b2), 'the creature id from the info, online under it')
b2.read(b'\x8c' + struct.pack('<I', 268435999) + b'\x37')

# O1303: one console line at the first login; with --need-unique a bot without the expected unique stops the run
def _login_bot(need, *infos, kit=False):
    args, res1 = A(), T.Results(1)
    args.need_unique, args.need_kit = need, kit
    b = T.TesterBot(7, dict(bot), args, 1, res1, {'rotation': [], 'heal': None})
    b.clock = {'stop': False}
    with contextlib.redirect_stdout(io.StringIO()) as said:
        for i in infos:
            b.login_told() if i is None else b.on_text('[tester-helper] info ' + json.dumps(dict(i, level=15)))
    return said.getvalue(), b.clock['stop'], res1.d.get('no_unique', 0)


_lu = {'id': 8601, 'name': 'Hatchet of the First Winter', 'worn': True}
_with = {'hand': {'id': 8601, 'name': 'Hatchet of the First Winter', 'unique': True}, 'supply': {'weapon': _lu}}
_without = {'hand': {'id': 8602, 'name': 'jagged sword', 'unique': False}, 'supply': {'weapon': dict(_lu, worn=False, why='not worn: 9')}}
_said, _stop, _n = _login_bot(True, _with, _without)
eq((_said.count('\n'), 'expected unique: yes' in _said, _stop, _n), (1, True, False, 0), 'the unique in the hand: one line, at the first answer only, and the run goes on')
_said, _stop, _n = _login_bot(True, _without)
eq((_said.startswith('bot login FAIL: '), _stop, _n), (True, True, 1), 'no unique in the hand: the run stops')
_said, _stop, _n = _login_bot(True, None)
eq(('not told by the helper' in _said, _stop), (True, True), 'a helper that never answers is no proof: the run stops')
_said, _stop, _n = _login_bot(False, _without)
eq((_said.startswith('bot login: '), _stop, _n), (True, False, 0), 'without --need-unique the line is only told')
for _argv, _good in ((['setup', '--worldwalk', '--story-act', '1'], True), (['setup', '--worldwalk', '--story-act', '2'], False), (['run', '--worldwalk', '--only', 'story', '--closed'], True),
                     (['run', '--closed'], False)):   # O1308
    try:
        eq((T.parse(_argv[:1] + ['--server-dir', '/s', '--key-file', '/k', '--own-gold'] + _argv[1:]).own_gold, _good), (True, True), '--own-gold with ' + ' '.join(_argv))
    except SystemExit as _e:
        eq((_good, '--own-gold' in str(_e)), (False, True), '--own-gold refused with ' + ' '.join(_argv))
_run = ['run', '--server-dir', '/s', '--key-file', '/k', '--worldwalk', '--only', 'story', '--closed', '--own-loot']
eq((T.parse(_run + ['--own-gold']).own_loot, T.parse(_run[:-1] + ['--own-gold']).own_loot), (True, False), '--own-loot is off by default')
try:
    T.parse(_run)
    ok(False, '--own-loot without --own-gold')
except SystemExit as _e:
    ok('--own-gold' in str(_e), '--own-loot goes with --own-gold')
for _argv, _cap in ((['setup', '--worldwalk', '--story-act', '4', '--real-cap', '30'], 30), (['run', '--worldwalk', '--only', 'story', '--closed', '--real-cap', '0'], 0),
                    (['run', '--worldwalk', '--only', 'story', '--closed'], -1), (['setup', '--worldwalk', '--story-act', '1', '--real-cap', '30'], None),
                    (['setup', '--worldwalk', '--story-act', '4', '--real-cap', '91'], None), (['setup', '--worldwalk', '--story-act', '4', '--real-cap', '-2'], None),
                    (['run', '--worldwalk', '--only', 'story', '--closed', '--story-end', '1', '--real-cap', '30'], None), (['run', '--worldwalk', '--only', 'story', '--closed', '--story-end', '2', '--real-cap', '30'], 30),
                    (['run', '--closed', '--real-cap', '30'], None), (['run', '--worldwalk', '--only', 'story', '--closed', '--own-gold', '--real-cap', '30'], None)):   # O1340
    try:
        _a = T.parse(_argv[:1] + ['--server-dir', '/s', '--key-file', '/k'] + _argv[1:])
        eq((_a.real_cap, T.players_cap(_a)), (_cap, _cap is not None and _cap >= 0), '--real-cap with ' + ' '.join(_argv))
    except SystemExit as _e:
        eq((_cap, '--real-cap' in str(_e)), (None, True), '--real-cap refused with ' + ' '.join(_argv))
_gha = os.environ.pop('GITHUB_ACTIONS', None)   # O1343: a staged scenario: one Mystic on its own gold, never in the official run
_stg = ['--own-gold', '--staged', 'poor']
for _argv, _ci, _want in ((['setup', '--worldwalk', '--story-act', '1', '--count', '1', '--classes', 'Mystic'] + _stg, None, 'poor'), (['run', '--worldwalk', '--only', 'story', '--closed', '--count', '1'] + _stg, None, 'poor'),
                          (['run', '--worldwalk', '--only', 'story', '--closed', '--count', '1'] + _stg, 'true', None), (['setup', '--worldwalk', '--story-act', '1', '--count', '1', '--classes', 'Mystic'] + _stg, 'true', None),
                          (['setup', '--worldwalk', '--story-act', '1', '--count', '3', '--classes', 'Mystic'] + _stg, None, None), (['setup', '--worldwalk', '--story-act', '1', '--count', '1', '--classes', 'Warrior'] + _stg, None, None),
                          (['run', '--worldwalk', '--only', 'story', '--closed', '--count', '1', '--staged', 'poor'], None, None), (['run', '--worldwalk', '--only', 'story', '--closed', '--count', '1', '--own-gold', '--staged', 'rich'], None, None)):
    if _ci:
        os.environ['GITHUB_ACTIONS'] = _ci
    try:
        eq(T.parse(_argv[:1] + ['--server-dir', '/s', '--key-file', '/k'] + _argv[1:]).staged, _want, '--staged with ' + ' '.join(_argv))
    except SystemExit as _e:
        eq((_want, '--staged' in str(_e), 'CENÁRIO MONTADO, não vale como Ato I' in str(_e)), (None, True, bool(_ci)), '--staged refused with ' + ' '.join(_argv))
    os.environ.pop('GITHUB_ACTIONS', None)
for _n, _want in (('poor', (True, False)), ('stocked', (True, False)), ('geared', (False, True))):   # O1344: a bot in the set is stopped for a missing piece, not for the unique
    _a = T.parse(['run', '--server-dir', '/s', '--key-file', '/k', '--worldwalk', '--only', 'story', '--closed', '--count', '1', '--need-unique', '--own-gold', '--staged', _n])
    eq((_a.need_unique, _a.need_kit), _want, '--staged ' + _n)
if _gha is not None:
    os.environ['GITHUB_ACTIONS'] = _gha
_sb = [{'name': 'Tester Aaa', 'story_act': 1, 'staged': 'poor'}]
eq([T.staged_fault(_b, _s) is None for _b, _s in ((_sb, 'poor'), (_sb, 'stocked'), (_sb, ''), ([{'name': 'Tester Aaa'}], 'poor'), ([{'name': 'Tester Aaa'}], ''))], [True, False, False, False, True], 'the set-up and the run play the same scenario')
_two = [{'name': 'Tester Aaa', 'story_act': 2, 'real_cap': True}, {'name': 'Tester Aab', 'story_act': 6, 'real_cap': True}]   # O1340: the run reads the act its bots began in from the set-up
eq([T.roster_fault(_b, _on) is None for _b, _on in ((_two, 30), (_two, 0), ([dict(_two[0], story_act=1), _two[1]], 30), ([dict(_two[0], story_act=0)], 30), ([{'name': 'Tester Aaa', 'real_cap': True}], 30),
                                                   ([{'name': 'Tester Aaa', 'story_act': 2}], 30), ([{'name': 'Tester Aaa', 'story_act': 1}], -1), ([{'name': 'Tester Aaa'}], -1), (_two, -1))],
   [True, True, False, False, False, False, True, True, False], 'the roster of Acts II to VI made with --real-cap, with the option only')
_fb = T.TesterBot(8, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_asked = []
_fb.say, _fb.tally, _fb.own_read = _asked.append, {'potion:health': 12, 'potion:mana': 3}, (10, 5, 2, 3)
_fb.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
_fb.own_flask(100), _fb.own_flask(101)
eq(_asked, ['!tester purse', '!tester info'], 'ten health potions drunk since the read: the helper names the next one, asked once in 5 s')
_fb.helper['info'] = {'potions': {'health': 38645, 'mana': 268}}
_fb.own_flask(110)
eq(_asked.count('!tester info'), 1, 'on the Everfull it asks no more')
# O1315: a gift of potions while it drinks from the flask: the next look at the purse sees them, the helper names the potion to drink; asked once in 10 s, not without potions
_asked.clear()
_fb.conn, _fb.flask_at = SimpleNamespace(send=lambda b: None), 0
for _hp, _mp, _pots, _n in ((0, 5, {'health': 38645, 'mana': 268}, 0), (50, 5, {'health': 38645, 'mana': 268}, 1), (50, 5, {'health': 38645, 'mana': 268}, 1)):
    _fb.helper['info'] = {'potions': _pots}
    _fb.own_purse({'gold': 5, 'hp': _hp, 'mp': _mp})
    eq(_asked.count('!tester info'), _n, 'a purse with %d health potions, on the flask' % _hp)
eq(_fb.own_read, (50, 5, 12, 3), 'and the count goes on from there')
_fb.flask_at, _fb.helper['info'] = 0, {'potions': {'health': 266, 'mana': 268}}
_fb.own_purse({'gold': 5, 'hp': 50, 'mp': 5})
eq(_asked.count('!tester info'), 1, 'off the flask nothing is asked')
# O1343: on a trip to the shop from the way to a boss: the act's record asked every 3 s, and the server's answer tells the walk
_asked.clear()
_fb.ask_boss(200)
eq(_asked, [], 'no trip from a boss: nothing asked')
_fb.boss_ask = {'kind': 'boss', 'key': 'act:ato1:boss', 'act_index': 1}
_fb.ask_boss(200), _fb.ask_boss(202), _fb.ask_boss(203)
eq(_asked, ['!tester campaign state'] * 2, 'at 200 and 203 s')
for _bosses, _dead in ((1, False), (3, True)):
    _fb.on_text('[tester-helper] campaign ' + json.dumps({'active': True, 'quests': True, 'acts': 3, 'bosses': _bosses, 'step': 1}))
    eq((bool(getattr(_fb, 'boss_dead', None)), T.TWW.supplies_low(SimpleNamespace(bot=_fb))), (_dead, _dead), 'acts 3, bosses %d: the walk to the shop %s' % (_bosses, 'ends' if _dead else 'goes on'))
_fb.boss_ask = _fb.boss_dead = None


# ... and in the open trade window: what was sent stays, nothing more is sent
async def _counter_cut(told, refused=False):
    out, bot = [], SimpleNamespace(boss_dead=None, conn=None, say=lambda *a: None, results=SimpleNamespace(keep=lambda k: None, count=lambda *a: None), buy_too_soon=False)
    async def drain():
        return None
    bot.conn = SimpleNamespace(send=out.append, w=SimpleNamespace(drain=drain))
    async def nap(s):
        if s == 1.5:
            bot.shop = [dict(id=1, sub=0, buy=50, sell=0, name='health potion'), dict(id=2, sub=0, buy=50, sell=0, name='mana potion')]
        elif sum(1 for p in out if p[:1] == b'\x7a') == told:
            bot.boss_dead, bot.buy_too_soon = {'acts': 3}, refused
    io = SimpleNamespace(bot=bot, alive=lambda: True, sleep=nap)
    await T.JourneyIO.shop_here(io, 'Veyra', (150, 150), ('health potion', 'mana potion'))
    return sum(1 for p in out if p[:1] == b'\x7a')
eq([asyncio.run(_counter_cut(n)) for n in (99, 1, 3)] + [asyncio.run(_counter_cut(1, True))], [4, 1, 3, 1], 'the act done with the window open: no further purchase, no refused one again')
_sent, _fb.conn = [], SimpleNamespace(send=lambda b: _sent.append(b))   # the loot filter of a player who sells its loot, once
_fb.args.ops = {'lootfilter': 41}
_fb.own_flask(120)
eq(_sent, [], "the game's default filter stays")
T.TWW.OWN_LOOT[0] = True
_fb.own_flask(125), _fb.own_flask(130)
T.TWW.OWN_LOOT[0] = False
eq((len(_sent), _sent[0][:2], T.json.loads(_sent[0][4:])['data']['s']['routes']['common']), (1, b'\x32\x29', 'loot'), 'every item that fits goes to the backpack')
# O1311: run 52664176438: after its death the Warrior's full bag sent it to the Loot Buyer by the helper, 200 free potions in the bag. Not on its own gold
for _own, _want in ((True, 0), (False, 1)):
    T.TWW.OWN_GOLD[0] = _own
    _kbag = T.TesterBot(9, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
    _kbag.args.only, _kbag.args.foot_campaign, _kbag.args.worldwalk = 'story', True, True
    _kbag.alive, _kbag.died, _kbag.cid, _kbag.room_fails, _kept = True, False, 5, T.ROOM_FAILS_BAG, []

    async def _drain():
        pass
    _kbag.conn = SimpleNamespace(send=lambda b: None, w=SimpleNamespace(drain=_drain))

    async def _keep(clock, k=_kept):
        k.append(1)
        return True

    async def _walk(clock, b=_kbag):
        b.alive = False
        return True
    _kbag.do_keep, _kbag.do_worldwalk = _keep, _walk
    asyncio.run(_kbag.act({'until': T.time.monotonic() + 30, 'stop': False}))
    eq(len(_kept), _want, 'a full bag %s' % ('sends no bot on its own gold anywhere' if _own else 'of any other story bot is kept as before'))
T.TWW.OWN_GOLD[0] = False
eq([T.parse(_run[:-1] + ['--own-gold'] + _x).own_flee for _x in ([], ['--own-flee', 'act'], ['--own-flee', 'note'])], ['', 'act', 'note'], '--own-flee')
for _bad in (_run[:-1] + ['--own-flee', 'note'], _run[:-1] + ['--own-gold', '--own-flee', 'no']):
    try:
        T.parse(_bad)
        ok(False, '--own-flee refused: %s' % _bad[-2:])
    except SystemExit as _e:
        ok('--own-flee' in str(_e), '--own-flee refused')
eq([T.parse(_run[:-1] + ['--own-gold'] + _x).own_boss for _x in ([], ['--own-boss', '150'])], [0, 150], 'O1326: --own-boss, off without it')
for _bad in (_run[:-1] + ['--own-boss', '150'], _run[:-1] + ['--own-gold', '--own-boss', '-1']):
    try:
        T.parse(_bad)
        ok(False, '--own-boss refused: %s' % _bad[-2:])
    except SystemExit as _e:
        ok('--own-boss' in str(_e), '--own-boss refused')
# O1308: the first unique at its kill, the purse read every OWN_PURSE_EVERY seconds and once more before the logout
def _unique_bot(need, *firsts):
    args, res1 = A(), T.Results(1)
    args.need_unique = need
    b = T.TesterBot(9, dict(bot), args, 1, res1, {'rotation': [], 'heal': None})
    b.clock = {'stop': False}
    T.TWW.OWN_GOLD[0] = True
    try:
        with contextlib.redirect_stdout(io.StringIO()) as said:
            for f in firsts:
                b.on_text('[tester-helper] purse ' + json.dumps({'start': 5300, 'gold': 77, 'hp': 1, 'mp': 2, 'at': 9, 'by': [], 'flask': {}, 'first': f}))
    finally:
        T.TWW.OWN_GOLD[0] = False
    return said.getvalue(), b.clock['stop'], res1.d.get('no_unique', 0), b


_fu = {'kills': 150, 'need': 150, 'id': 8601, 'name': 'Hatchet', 'worn': True, 'kill': 150, 'secs': 60, 'level': 20}
_said, _stop, _n, _ub = _unique_bot(True, {'kills': 149, 'need': 150}, _fu, dict(_fu, kills=151))
eq((_said.startswith('bot unique: '), _said.count('\n'), _stop, _n, T.TWW.own_stock(_ub)), (True, 1, False, 0, {'hp': 1, 'mp': 2, 'gold': 77}), 'told once, at its kill, and the run goes on')
_said, _stop, _n, _ = _unique_bot(True, {'kills': 150, 'need': 150, 'why': 'x'})
eq((_said.startswith('bot unique FAIL: '), _stop, _n), (True, True, 1), 'its kill came without the piece: the run stops')
_said, _stop, _n, _ = _unique_bot(False, dict(_fu, worn=False))
eq((_said.startswith('bot unique FAIL: '), _stop, _n), (True, False, 0), 'without --need-unique it is only told')
# end to end (QA of #1073): what the helper tells after kill 149, 150 and 151, played to the bot. A piece that fails at the 150th and comes at the 151st is no pass
_lua = testskip.which('luajit', 'lua5.3', part='the end-to-end check of the first unique')
if _lua:
    _p = subprocess.run([_lua, 'tests/tester_helper_test.lua', 'unique'], cwd=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'), capture_output=True, text=True)
    eq(_p.returncode, 0, 'the helper test itself: ' + _p.stdout[-300:])
    _cases = {c.split('\n', 1)[0]: [json.loads(r.split(' purse ', 1)[1])['first'] for r in c.split('\n') if ' purse ' in r] for c in _p.stdout.split('case ')[1:]}
    eq({k: len(v) for k, v in _cases.items()}, {'normal': 3, 'create': 3, 'error': 3, 'wear': 3}, 'the helper told the four cases: ' + _p.stderr[-300:])
    for _case, _firsts in _cases.items():
        for _reads in (_firsts, _firsts[::2]):   # the purse is read every 10 s: the bot may see kill 149 and then 151
            _said, _stop, _n, _ = _unique_bot(True, *_reads)
            eq((_said.startswith('bot unique: ' if _case == 'normal' else 'bot unique FAIL: '), _said.count('\n'), _stop, _n),
               (True, 1, _case != 'normal', int(_case != 'normal')), 'case %s, reads of kills %s: %s' % (_case, [f['kills'] for f in _reads], _said))
_said, _stop, _n, _ = _unique_bot(True, dict(_fu, kill=151, kills=151))
eq((_said.startswith('bot unique FAIL: '), _stop, _n), (True, True, 1), 'a piece of any other kill is a failure')
_asked, _ub.alive = [], True


def _told(gold, seq=None, **more):
    """one purse answer as the helper says it: numbered only for a numbered command"""
    _ub.on_text('[tester-helper] purse ' + json.dumps(dict({'start': 1, 'gold': gold, 'hp': 0, 'mp': 0, 'by': [], 'at': 10}, **dict(more, **({'seq': seq} if seq else {})))))


def _answer(text):
    _asked.append(text)
    _told(5, int(text.rsplit('#', 1)[1]))


_ub.say = _answer
asyncio.run(_ub.own_last())
eq((_asked, T.TWW.own_stock(_ub)['gold']), (['!tester purse #%d' % _ub.helper_seq], 5), 'the last read is the one before the logout')
eq(_ub.own_final, True, 'O1311: and is told as the last')
_wait, T.OWN_LAST_WAIT = T.OWN_LAST_WAIT, 0.2
def _last(*answers):
    """own_last with these answers to it, in this order, a moment apart: (gold, what is added to its number, or None for no number)"""
    def said(text):
        n = int(text.rsplit('#', 1)[1])
        for i, (gold, add) in enumerate(answers):
            asyncio.get_running_loop().call_later(0.02 * i, _told, gold, None if add is None else n + add)
    _ub.say, _ub.own_final = said, True
    asyncio.run(_ub.own_last())
    return _ub.own_final, T.TWW.own_stock(_ub)['gold']


# QA of #1077 (4e63043a6): any answer counted, also a periodic one that was under way when the last read was asked
eq(_last(), (False, 5), 'no answer is no last read')
eq(_last((70, None)), (False, 5), 'an old answer after the last request, and no more: no last read')
eq(_last((71, -1)), (False, 5), 'nor one with an older number')
eq(_last((72, None), (8, 0)), (True, 8), 'the old answer, then the right one')
eq(_last((9, 0), (73, None), (74, -1)), (True, 9), 'the right one first: an old one after it neither counts nor takes its place')
_told(75)
eq((_ub.own_final, T.TWW.own_stock(_ub)['gold']), (True, 9), 'nor when it comes after the wait')
_ub.say = lambda text: (setattr(_ub, 'helper_seq', _ub.helper_seq + 1), _told(10, int(text.rsplit('#', 1)[1])))
asyncio.run(_ub.own_last())
eq((_ub.own_final, T.TWW.own_stock(_ub)['gold']), (True, 10), 'its number counts, also when a newer command went out meanwhile')
_ub.say = lambda text: _ub.on_text('[tester-helper] purse ' + json.dumps({'err': 'not a run on its own gold', 'seq': int(text.rsplit('#', 1)[1])}))
asyncio.run(_ub.own_last())
eq(_ub.own_final, False, 'an error is no last read')


# a new login: the bot goes on, so the read before the last logout is no longer the last one
class _Wire:
    w = property(lambda self: self)

    def send(self, data):
        pass

    async def drain(self):
        pass

    def close(self):
        pass


async def _relog():
    async def nothing(*a):
        return 1, 2

    async def wire(*a):
        return _Wire()

    async def forever():
        await asyncio.sleep(60)

    async def act(clock):
        seen.append((_ub.purse_ask, _ub.own_final))
        _told(80)
        seen.append((T.TWW.own_stock(_ub)['gold'], _ub.own_final))
        _ub.alive = False   # it dies: no last read of this session
    seen, _ub.say = [], lambda text: None
    _ub.login_server, _ub.enter_game, _ub.drain, _ub.guard, _ub.act = nothing, wire, forever, forever, act
    await _ub.session({'stop': False, 'until': 0})
    return seen, _ub.own_final


eq((_last((11, 0)), _ub.purse_ask is None), ((True, 11), False), 'the last read of the first session')
eq(asyncio.run(_relog()), ([(None, False), (80, False)], False), 'a new login: not made yet, periodic answers count again, and a death leaves it unmade')


# O1325: the run is over and the bot dead: one login more, only to read
async def _dead_read(fails=0, died=True, own=True, answers=()):
    sent, logins = [], []

    async def nothing(*a):
        logins.append(1)
        if len(logins) <= fails:
            raise ConnectionError('Connection refused')
        return 1, 2

    async def wire(*a):
        return _Wire()

    async def forever():
        await asyncio.sleep(60)

    def said(text):
        sent.append(text)
        more = answers[len(sent) - 1] if len(sent) <= len(answers) else {}
        if more is not None:
            _ub.own_purse({k: v for k, v in dict(_purse_dead, seq=int(text.split('#')[1]), **more).items() if v != 'gone'})
    _ub.login_server, _ub.enter_game, _ub.drain, _ub.say = nothing, wire, forever, said
    _ub.died, _ub.alive, _ub.own_final, _ub.purse_ask, _ub.stage = died, False, False, None, 'login'
    T.TWW.OWN_GOLD[0] = own
    await _ub.run({'stop': True, 'until': 0})
    return len(logins), [t.split('#')[0] for t in sent], _ub.own_final, _ub.alive


_purse_dead = dict(dict.fromkeys(('start', 'hp', 'mp', 'at'), 1), by=[], came=[], went=[], odd=[], gone={}, flasks=[[32085, 'health', 1, 1], [32086, 'mana', 1, 1]], flask_odd=[], flask_ok=True, gold=77)
_ub.purse = None
_saved_1325, T.OWN_DEAD_WAIT = (T.TWW.OWN_GOLD[0], T.OWN_DEAD_WAIT), 0
eq(asyncio.run(_dead_read()), (1, ['!tester purse '], True, False), 'dead at the end: it logs in, asks for the purse and nothing else, and leaves')
eq(T.TWW.own_stock(_ub)['gold'], 77, 'and that read is the last of the report')
_books_1325 = T.TWW.own_books(_ub)
ok(_books_1325['after_death'] and 'left 77 (balance and ledger read together at ' in T.TWW.own_text(_books_1325) and ', after the last death)' in T.TWW.own_text(_books_1325), 'the report says it is of after the death')
_ub.own_dead_read = False
ok(', after the last death' not in T.TWW.own_text(T.TWW.own_books(_ub)), 'and no other read says so')
eq(asyncio.run(_dead_read(1)), (2, ['!tester purse '], True, False), 'a login that fails is tried again')
eq(asyncio.run(_dead_read(9)), (T.OWN_DEAD_TRIES, [], False, False), 'and given up: the read stays unmade')
eq((asyncio.run(_dead_read(died=False)), asyncio.run(_dead_read(own=False))), ((0, [], False, False),) * 2, 'alive at the end, or not on its own gold: no login')
# QA of 05ccf7758: a read that is not whole is no last read; what it proved is never lost
_ask, _bad_read, _more = '!tester purse ', {'flask_ok': False, 'flask_why': 'the count of item 32085 failed'}, [32264, 'health', 3, 1, 90, 31]


def _dead_story(*answers):
    _ub.purse, _ub.own_dead_read = None, False
    n, sent, final, _ = asyncio.run(_dead_read(answers=answers))
    return n, len(sent), final, _ub.own_dead_read, T.TWW.own_faults({'own_gold': T.TWW.own_books(_ub)})


eq(_dead_story(_bad_read), (2, 2, True, True, []), 'flasks not counted: asked again, and the whole one is the last')
eq(_dead_story({'odd': 'gone'}), (2, 2, True, True, []), 'half a statement: asked again')
eq(_dead_story(_bad_read, {'err': 'x'}), (3, 3, True, True, []), 'then an error: asked again')
_n = _dead_story(*[_bad_read] * 9)
eq(_n, (T.OWN_DEAD_TRIES, T.OWN_DEAD_TRIES, True, True, ['Everfull flasks not measured: the count of item 32085 failed (frascos sem medida)']), 'never counted: given up, no pass')
eq(_dead_story(dict(_bad_read, flask_odd=[_more], odd=[['health', 20, 60, 30]])), (2, 2, True, True, [
    '20 health potions with no source in the game (20 at level 30, minute 1.0)', '1 Everfull flask(s) more than the two of tier 1: item 32264, health, tier 3, at level 31, minute 1.5']),
   'what the first one proved stays although the second is clean')
eq(_dead_story(dict(_bad_read, odd=[['health', 20, 60, 30]], flask_odd=[_more]), {'odd': [['health', 25, 60, 30]], 'flask_odd': [_more]})[4][0], '25 health potions with no source in the game (25 at level 30, minute 1.0)', 'the same entry is told once, as large as it grew')
eq(_dead_story({'flask_odd': [_more]})[:3], (1, 1, True), 'a whole read that proves one too many is the last: no second try for a pass')
T.OWN_LAST_WAIT = 0.2
_n = _dead_story(dict(_bad_read, flask_odd=[_more]), None, None)
eq((_n[:3], 'last purse read missing' in _n[4][0], len(_n[4])), ((3, 3, False), True, 3), 'then silence: no last read, and what was proved is still told')
_ub.purse = None
eq((asyncio.run(_dead_read(9))[2], _ask), (False, _ask), 'and given up again')
T.TWW.OWN_GOLD[0], T.OWN_DEAD_WAIT = _saved_1325
_ub.alive = True
_state = {'planned': 1, 'rows': [{'result': 'ok', 'kind': 'boss'}], 'story': {_ub.name: {'own_gold': T.TWW.own_books(_ub)}}}
T.TWW.OWN_GOLD[0] = True
eq((T.TWW.verdict(_state)[0], 'extrato ausente' in str(T.TWW.verdict(_state)[1])), ('FAIL', True), 'and the run fails for it')
T.TWW.OWN_GOLD[0] = False
T.OWN_LAST_WAIT = _wait

_ks = {'act': 4, 'rows': [['weapon', 26757, 'venom rod', 26757]]}   # O1307
_said, _stop, _n = _login_bot(False, {'set': _ks}, kit=True)
eq(('complete: yes' in _said, _stop, _n), (True, False, 0), 'the whole set of the act: the run goes on')
for _info in ({'set': dict(_ks, rows=[['weapon', 26757, 'venom rod', 2190]])}, {}, None):
    _said, _stop, _n = _login_bot(False, _info, kit=True)
    eq((_said.startswith('bot login FAIL: '), _stop, _n), (True, True, 1), 'a piece missing, no set or no helper: the run stops: %s' % _info)
for _argv, _good in ((['--worldwalk', '--only', 'story', '--closed'], True), (['--worldwalk', '--only', 'foot', '--closed'], False), (['--closed'], False)):
    try:
        T.parse(['run', '--server-dir', '/s', '--key-file', '/k', '--need-unique'] + _argv)
        eq(_good, True, '--need-unique with ' + ' '.join(_argv))
    except SystemExit as _e:
        eq((_good, '--need-unique' in str(_e)), (False, True), '--need-unique refused with ' + ' '.join(_argv))
    try:
        eq((T.parse(['run', '--server-dir', '/s', '--key-file', '/k', '--need-kit'] + _argv).need_kit, _good), (True, True), '--need-kit with ' + ' '.join(_argv))
    except SystemExit as _e:
        eq((_good, '--need-kit' in str(_e)), (False, True), '--need-kit refused with ' + ' '.join(_argv))
eq(b2.health, 55, 'and its health packets are read')
T.ONLINE.pop(268435999, None)
eq(res.d['deaths'], 1, 'the death text after the window is the same death')
b.on_extended(238, payload)
eq(b.kills[0]['k'], 3, 'a loot filter kill is kept for a take')
b.on_extended(238, 'S{"action":"kill","data":')
b.on_extended(238, 'E{"k":4,"items":[{"id":2}]}}')
eq(b.kills[-1]['k'], 4, 'a chunked message is joined')
b.read(b'\xb4\x16' + LT.string('You gained -50 experience points.'))
eq(res.d['anomalies'][-1]['rule'], 'negative experience gain', 'negative xp seen by a bot')
b.read(b'\xb4\x16' + LT.string('You cannot use this object.'))
eq(res.d['failures'], {'cannot use object': 1}, 'a failure text counted')
eq(res.d['first']['fail:cannot use object']['bot'], 'Tester Aaa', 'with its first bot')
eq(b.source, None, 'no loopback source address for another host')
A.host = '127.0.0.1'
eq(T.TesterBot(260, dict(bot), A(), 1, res, {'rotation': [], 'heal': None}).source, '127.1.2.11', 'its own 127.1.x.y')

# ---------------------------------------------------------------- keep alive: heal, potion, flee
class C:
    def __init__(self):
        self.sent = []

    def send(self, data):
        self.sent.append(data)


heal = {'words': 'exura x', 'group': 'healing', 'cooldown': 1000, 'groupcooldown': 1000}
hit = {'words': 'exori x', 'group': 'attack', 'cooldown': 2000, 'groupcooldown': 2000}
r3 = T.Results(1)
k = T.TesterBot(2, dict(bot), A(), 1, r3, {'rotation': [hit], 'heal': heal})
k.conn, k.cid = C(), 0x10000002
k.helper['info'] = {'potions': {'health': 266}}
said = []
k.say = lambda text, kind=1: said.append(text)
k.read(b'\x8c' + struct.pack('<I', k.cid) + b'\x2d')  # 45 % (O802: over FLEE_AT 40)
k.keep_alive(100.0)
eq(said, ['exura x'], 'under 50 %: the heal, no attack spell (mana for the heal)')
eq(len(k.conn.sent), 1, 'under 40 %: a potion')
eq(sorted(k.pending), ['heal_spell', 'potion'], 'both wait for a health rise')
k.read(b'\x8c' + struct.pack('<I', k.cid) + b'\x41')  # 65 %
eq((r3.d['behaviours']['heal_spell']['ok'], r3.d['behaviours']['potion']['ok']), (1, 1), 'the rise counts both ok')
eq(k.pending, {}, 'nothing pending after it')
k.keep_alive(100.5)
eq(said[-1], 'exori x', 'over 50 %: the rotation')
k.read(b'\x8c' + struct.pack('<I', k.cid) + b'\x0f')  # 15 %
k.keep_alive(100.6)
eq(said[-1], '!tester town', 'at 15 % with the heal and the potion on cooldown: flee to the temple')
eq(r3.d['behaviours']['flee']['tried'], 1, 'a flee counted')
k.keep_alive(101.2)
eq(said[-1], 'exura x', 'the heal again once its cooldown is over')
k.keep_alive(104.5)
eq(r3.d['behaviours']['heal_spell']['failed'], 1, 'no rise within 3 seconds: the heal failed')
k.keep_alive(115.7)
eq('!tester hunt' in said, False, 'O800: the rest is over but the health is still 15 %: the bot waits in the temple')
k.read(b'\x8c' + struct.pack('<I', k.cid) + b'\x55')  # 85 %
k.keep_alive(115.8)
eq('!tester hunt' in said, True, 'back to the hunt after the rest, once the health is back')
eq(said.count('!tester town'), 1, 'one flee a minute')

# O1007 (live run 49094677243): in a world walk the back rule sent `!tester hunt` 15-120 s after every flee (429 of them), a teleport to
# the hunt spot behind the walk's back; the walk of the next target went on from there. The walk steps back by itself (go_back)
eq((TC.back_move(False, True, False), TC.back_move(True, False, False), TC.back_move(False, False, True), TC.back_move(False, False, False)),
   ('stay', 'walk', 'easier', 'hunt'), 'back_move: a world walk stays, a walking bot walks, else the helper\'s hunt')


class AWW(A):
    worldwalk = True


rw = T.Results(1)
kw = T.TesterBot(3, dict(bot), AWW(), 1, rw, {'rotation': [hit], 'heal': heal})
kw.conn, kw.cid = C(), 0x10000003
kw.helper['info'] = {'potions': {'health': 266}}
saidw = []
kw.say = lambda text, kind=1: saidw.append(text)
kw.read(b'\x8c' + struct.pack('<I', kw.cid) + b'\x0f')  # 15 %
kw.ready.update(heal=999.0, potion=999.0)
kw.keep_alive(100.0)
eq(saidw[-1], '!tester town', 'a world walk bot flees to the temple too')
kw.read(b'\x8c' + struct.pack('<I', kw.cid) + b'\x5a')  # 90 %
kw.keep_alive(100.0 + T.FLEE_REST + 1)
kw.keep_alive(100.0 + TC.BACK_WAIT_MAX + 5)
ok(not any(x.startswith('!tester hunt') for x in saidw), 'O1007: no `!tester hunt` after the rest in a world walk (the walk steps back)')
eq(kw.back_at, None, 'the rest is over all the same')
ok(kw.errand_rests(), 'O1007: an errand in a world walk ends without its `!tester hunt`')

# O977 (fifth live run 2026-12-11): a check that holds a Wandering Path sets the flee to `paths camp`: the retreat to the path's arrival,
# inside its area; the temple flee left the area for leaveSeconds and the server ended the path. No rest in the temple: a second retreat
# 30 s later; judged by the helper's `camp` answer
eq((TC.flee_kind(None), TC.flee_kind('town'), TC.flee_kind('paths camp')), ('town', 'town', 'camp'), 'flee_kind: the answer kind of each flee')
rf = T.Results(1)
kf = T.TesterBot(4, dict(bot), A(), 1, rf, {'rotation': [hit], 'heal': heal})
kf.conn, kf.cid = C(), 0x10000004
kf.helper['info'] = {'potions': {'health': 266}}
saidf = []
kf.say = lambda text, kind=1: saidf.append(text)
kf.stay = True   # a check holds the bot: the old last-resort rule (FLEE_LAST with the heal and the potion on cooldown)
kf.flee_cmd = 'paths camp'
kf.read(b'\x8c' + struct.pack('<I', kf.cid) + b'\x09')  # 9 %
kf.ready.update(heal=999.0, potion=999.0)
kf.keep_alive(300.0)
eq(saidf[-1], '!tester paths camp', 'a path held: the flee goes to the path\'s camp, not the temple')
ok('!tester town' not in saidf, 'no temple flee while the path runs')
eq(kf.back_at, None, 'no rest in the temple: the check\'s loop goes on')
eq([c for _t, _h, c in kf.flee_log], ['paths camp'], 'the flee is logged for the check')
kf.helper['camp'] = {'camp': {'x': 1, 'y': 1, 'z': 7}, 'inside': True}
kf.keep_alive(300.0 + TC.FLEE_LOOK + 0.1)
eq(rf.d['behaviours']['flee'].get('ok'), 1, 'judged by the camp answer')
kf.keep_alive(320.0)
eq(saidf.count('!tester paths camp'), 1, 'one retreat in 30 s')
kf.keep_alive(331.0)
eq(saidf.count('!tester paths camp'), 2, 'a second retreat 30 s on (no temple rest holds it)')
kf.flee_cmd = None
kf.ready['flee'] = 0
kf.keep_alive(400.0)
eq(saidf[-1], '!tester town', 'the check over: the temple flee again')

# O979 (live run 6, 2026-12-11): the bot died in the path check; the check's `finally` took the camp flee back through `_bot`, which skips a dead
# bot, so `paths camp` stayed: 8 flees after the check were refused ("no path runs") and the bot stood in the pack. A death forgets the camp
# flee, CheckIO.flee_to / flees reach a dead bot, and a refused camp retreat flees to the temple
eq(TC.flee_fallback('paths camp', {'err': 'no path runs'}), 'town', 'flee_fallback: a refused camp retreat goes to the temple')
eq((TC.flee_fallback('paths camp', {'camp': {}}), TC.flee_fallback('town', {'err': 'x'}), TC.flee_fallback(None, None)), (None, None, None),
   'flee_fallback: nothing more for a camp answer or a temple flee')
rd = T.Results(1)
kd = T.TesterBot(5, dict(bot), A(), 1, rd, {'rotation': [hit], 'heal': heal})
kd.conn, kd.cid = C(), 0x10000005
kd.say = lambda text, kind=1: None
T.ONLINE[kd.cid] = kd
kdio = T.CheckIO(kd, {'stop': False})
kdio.flee_to([kd.name], 'paths camp')
eq(kd.flee_cmd, 'paths camp', 'flee_to sets the camp flee')
kd.flee_log.append((1.0, 20, 'paths camp'))
kd.on_death()
eq(kd.flee_cmd, None, 'a death forgets the camp flee (the path ended with it)')
kd.flee_cmd = 'paths camp'   # as if set again before the death was seen
kdio.flee_to([kd.name], None)
eq(kd.flee_cmd, None, 'flee_to reaches a dead bot: the check\'s finally takes the camp flee back')
eq([c for _t, _h, c in kdio.flees(kd.name)], ['paths camp'], 'flees: a dead bot\'s flees count for the check')
del T.ONLINE[kd.cid]
rg = T.Results(1)
kg = T.TesterBot(6, dict(bot), A(), 1, rg, {'rotation': [hit], 'heal': heal})
kg.conn, kg.cid = C(), 0x10000006
saidg = []
kg.say = lambda text, kind=1: saidg.append(text)
kg.stay = True
kg.flee_cmd = 'paths camp'
kg.read(b'\x8c' + struct.pack('<I', kg.cid) + b'\x09')  # 9 %
kg.ready.update(heal=999.0, potion=999.0)
kg.keep_alive(500.0)
eq(saidg[-1], '!tester paths camp', 'the camp retreat is tried first')
kg.helper['camp'] = {'err': 'no path runs'}
kg.keep_alive(500.0 + TC.FLEE_LOOK + 0.1)
eq(saidg[-1], '!tester town', 'the camp refused: the bot flees to the temple')
eq(kg.flee_cmd, None, 'and forgets the camp')
ok(kg.back_at is not None, 'a rest in the temple before the hunt')

# O983 (live run 7, 2026-12-11): a level 984 Mystic died 11 times with 8,092 health; the survival model counts Ward of the Mind up (the mana in
# the pool, the mana potion its potion), the bot cast it only before a pinnacle boss. A shield class keeps it up in every fight, drinks mana
# potions under 75 %, leaves at 15 % mana and goes back only with 70 % of its mana
shield = {'words': 'tor ael', 'group': 'support', 'cooldown': 14000, 'groupcooldown': 2000, 'mana': 50, 'needlearn': False}
eq(TC.shield_spell([hit, dict(shield, needlearn=True)]), None, 'shield_spell: one a quest teaches is not cast')
eq(TC.shield_spell([hit, shield])['words'], 'tor ael', 'shield_spell: Ward of the Mind by its words')
ok(TC.shield_due(shield, {}, 1.0, None) and TC.shield_due(shield, {}, 1.0, 50), 'shield_due: ready, the mana unknown or enough')
ok(not TC.shield_due(shield, {}, 1.0, 49), 'shield_due: not with less mana than it costs')
ok(not TC.shield_due(shield, {'shield': 5.0}, 1.0) and not TC.shield_due(shield, {'support': 5.0}, 1.0), 'shield_due: the refresh or the group waits')
ok(not TC.shield_due(None, {}, 1.0), 'shield_due: a class without it')
eq((TC.shield_flee_due(True, 15, 100), TC.shield_flee_due(True, 16, 100), TC.shield_flee_due(False, 1, 100), TC.shield_flee_due(True, None, None)),
   ('mana', None, None, None), 'shield_flee_due: at FLEE_MANA of a shield bot only')
eq((TC.mana_potion_due(90, 70, 100), TC.mana_potion_due(90, 70, 100, TC.SHIELD_MANA_POTION_AT)), (False, True),
   'mana_potion_due: a shield bot drinks under 75 %')
eq((TC.back_due(30.0, 20.0, 100, 0.0, 40), TC.back_due(30.0, 20.0, 100, 0.0, 70), TC.back_due(130.0, 20.0, 100, 0.0, 10)), (False, True, True),
   'back_due: a shield bot waits for BACK_MANA, BACK_WAIT_MAX still ends it')
rs = T.Results(1)
ks = T.TesterBot(7, dict(bot), A(), 1, rs, {'rotation': [hit], 'heal': heal, 'all': [hit, heal, shield]})
ks.conn, ks.cid = C(), 0x10000007
saids = []
ks.say = lambda text, kind=1: saids.append(text)
ok(ks.shield_on() and ks.shield['words'] == 'tor ael', 'a Mystic bot has its shield')
ks.keep_alive(600.0)
eq(saids, ['tor ael'], 'the shield goes first, before any attack')
ks.keep_alive(603.0)
eq(saids[-1], 'exori x', 'then the rotation')
ks.keep_alive(600.0 + TC.SHIELD_EVERY + 15)
eq(saids.count('tor ael'), 2, 'and again after SHIELD_EVERY')
ks.mana, ks.mana_max = 10, 100
ks.keep_alive(699.0)
ok('!tester town' not in saids, 'O1009: at 10 % mana and full health with nothing hitting it: no flee')
ks.on_text('You lose 312 mana due to an attack by a Dragon.')   # O1009: a hit taken, the shield holds it
ks.hit_at = 700.0   # on_text stamps the real monotonic clock; this test runs on its own clock (passed only on hosts up over 700 s)
ks.keep_alive(700.0)
ok('!tester town' not in saids, 'O1010: hit at 10 % mana and full health, the mana sinking slowly: no flee (live ltww6: 353 such flees)')
ks.mana_hist = [(696.0, 60.0), (700.5, 10.0)]   # O1010: 60 % to 10 % in 4.5 s, the O983 burst
ks.keep_alive(701.0)
eq(saids[-1], '!tester town', 'a shield bot leaves at 15 % mana when the shield empties faster than it lasts')
eq(ks.shield_mana_pct(), 10, 'shield_mana_pct: the mana percent of a shield bot')
ks.on_death()
ok('shield' not in ks.ready, 'a death takes the shield: cast again after the login')
kn = T.TesterBot(8, dict(bot), A(), 1, T.Results(1), {'rotation': [hit], 'heal': heal, 'all': [hit, heal]})
ok(not kn.shield_on() and kn.shield_mana_pct() is None, 'a class without the shield: no cast, no mana rule')

# O802: every potion try is judged (the old setdefault judged one of two drunk 1.1 s apart); the drinker's own "Aaaah..." proves
# the drink under steady damage (no rise seen); a neighbour's does not; a session end leaves the waiting tries expected
def speech(name, text):
    nm, tx = name.encode(), text.encode()
    return (b'\xaa' + struct.pack('<I', 7) + struct.pack('<H', len(nm)) + nm + struct.pack('<HB', 30, 36)
            + struct.pack('<HHB', 1000, 1000, 7) + struct.pack('<H', len(tx)) + tx)

ok(TC.own_speech(speech('Tester Aac', 'Aaaah...'), 'Tester Aac', b'Aaaah...'), 'own_speech: the bot itself')
ok(not TC.own_speech(speech('Tester Aad', 'Aaaah...'), 'Tester Aac', b'Aaaah...'), 'own_speech: a neighbour is not')
# O983 (live run 8, 2026-12-12): the coordinator read "no shield cast" in a run where the bot cast it: the cast had no line of its own
# (only a tally), and a check held the bot with the old last-resort flee only, so three deaths in checks came with the mana drained. Now
# every cast is a log line, the server's words as the bot's own speech confirm it (the engine says a spell's words only when the cast went
# through), a cast with no words within SHIELD_HEARD is "not confirmed", the report and the console have a section, and a held bot leaves
# on its mana too
rsh = T.Results(1)
sh = T.TesterBot(9, dict(bot), A(), 1, rsh, {'rotation': [hit], 'heal': heal, 'all': [hit, heal, shield]})
sh.conn, sh.cid = C(), 0x10000009
said_sh, logged_sh = [], []
sh.say = lambda text, kind=1: said_sh.append(text)
rsh.log = lambda b, kind, text: logged_sh.append(text)
sh.mana, sh.mana_max = 900, 1000
sh.keep_alive(800.0)
eq(said_sh, ['tor ael'], 'shield log: cast')
ok(any(l == 'mana shield: cast tor ael at 90 % mana' for l in logged_sh), 'shield log: the cast is a line of the activity log')
sh.read(speech('Tester Zzz', 'tor ael'))
ok(sh.shield_sent is not None, 'shield log: a neighbour saying the words confirms nothing')
sh.read(speech(sh.name, 'tor ael'))
ok(sh.shield_sent is None and any(l.startswith('mana shield: up') for l in logged_sh), 'shield log: its own words confirm the cast')
sh.keep_alive(800.0 + TC.SHIELD_EVERY + 1)
eq(said_sh.count('tor ael'), 2, 'shield log: cast again')
sh.on_text('You do not have enough mana.')
sh.keep_alive(800.0 + TC.SHIELD_EVERY + 1 + TC.SHIELD_HEARD + 0.5)
ok(any(l.startswith('mana shield: cast not confirmed by the server') for l in logged_sh), 'shield log: no words: not confirmed, with the refusal')
eq(rsh.d['shield'][sh.name], {'cast': 2, 'up': 1, 'unheard': 1}, 'shield log: the run table')
lines = TC.shield_report_lines(rsh.d['shield'])
ok(lines[1].startswith('Mana shield (O983)') and '2 cast(s), 1 confirmed by the server, 1 not confirmed, 0 flee(s) on mana' in lines[2],
   'shield report: the section: %s' % lines)
eq(TC.shield_report_lines({}), [], 'shield report: no shield bot, no section')
# a check holds the bot (stay): the old last-resort rule and the mana rule of a shield bot
eq((TC.stay_flee_due(15, False, False, False, None, None), TC.stay_flee_due(15, True, False, False, None, None),
    TC.stay_flee_due(90, True, True, True, 20, 1000), TC.stay_flee_due(90, True, True, True, 150, 1000),
    TC.stay_flee_due(90, True, True, False, 20, 1000)),
   ('low', None, 'mana', 'mana', None), 'stay_flee_due: low as before, mana for a shield bot only')
sh.stay = True
sh.back_at = 10.0   # an earlier flee of the check: the check never clears it
sh.mana = 20
sh.hit_at = None
sh.keep_alive(899.0)
ok('!tester town' not in said_sh, 'O1009: held at 2 % mana with nothing hitting it (the temple): no flee (live ltww4: 245 flees, most from the temple)')
sh.on_text('You lose 250 mana due to an attack by a Saltkin Raider.')
sh.hit_at = 899.5   # the clock of the test, not the monotonic one
sh.mana_hist = [(887.0, 72.0), (895.0, 30.0), (899.5, 2.0)]   # live run 8: 72 % to 2 % in 13 s
sh.keep_alive(900.0)
eq(said_sh[-1], '!tester town', 'a check holds the shield bot: it leaves at 2 % mana all the same (live run 8: 72 % to 2 % in 13 s, then dead)')
eq(rsh.d['shield'][sh.name].get('flee'), 1, 'the flee on mana is counted')
sh.hit_at = 904.5
sh.keep_alive(905.0)
eq(said_sh.count('!tester town'), 1, 'and not again within 30 s')

# O1009 (live campaign world walks ltww3 / ltww4 of 2026-12-13): 291 of 444 flees at 97-100 % health "(mana)"; the Illusionist fled every
# 30 s from the temple at 11-19 % mana with no potion left, the Deadeye drank 1364 mana potions. The mana rules go by the class role
# (MANA_ROLE, MANA_RULES): flee on mana only in a fight, a caster only with the health falling or under its mark, the melee and hybrid
# lines never; the potion mark lower out of a fight; no attack spell in the temple while the bot rests and nothing hits it
import re as _re  # noqa: E402
_cls_md = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'CLASSES.md'), encoding='utf-8').read()
_names = set()
for _row in _cls_md.split('## Roles in a group')[0].splitlines():
    if _row.startswith('| **'):
        _names.update(_re.findall(r'\*\*([A-Z][A-Za-z ]+?)\*\*', _row))
eq(sorted(_names), sorted(TC.MANA_ROLE), 'MANA_ROLE: every base and ascended class of docs/CLASSES.md, nothing else')
eq(sorted(set(TC.MANA_ROLE.values()) | {'shield'}), sorted(TC.MANA_RULES), 'MANA_RULES: a rule for every role')
eq([TC.MANA_ROLE[c] for c in ('Warrior', 'Juggernaut', 'Templar', 'Sentinel', 'Monk', 'Ninja', 'Illusionist', 'Lich')],
   ['melee', 'melee', 'melee', 'melee', 'hybrid', 'hybrid', 'caster', 'caster'], 'MANA_ROLE: the shield and melee lines barely care')
eq((TC.mana_role('Illusionist', True), TC.mana_role('Illusionist'), TC.mana_role('Juggernaut'), TC.mana_role('Nobody')),
   ('shield', 'caster', 'melee', 'caster'), 'mana_role: the shield first, else the class, a careful default')
h_fall = [(10.0, 90), (12.0, 70)]
eq((TC.health_falling(h_fall, 13.0), TC.health_falling([(10.0, 90), (12.0, 89)], 13.0), TC.health_falling(h_fall, 30.0)),
   (True, False, False), 'health_falling: 3 points within the window')
eq((TC.in_fight(13.0, 10.0, []), TC.in_fight(30.0, 10.0, []), TC.in_fight(13.0, None, h_fall), TC.in_fight(13.0, None, [])),
   (True, False, True, False), 'in_fight: a hit within FIGHT_WINDOW or the health falling')
eq([TC.mana_flee_due('shield', 100, 10, 100, f, False, True) for f in (True, False)], ['mana', None],
   'mana_flee_due: a shield bot at full health leaves on its mana in a fight only, the shield emptied fast (O1010)')
eq([TC.mana_flee_due('shield', hp, 10, 100, True, fall) for hp, fall in ((100, False), (100, True), (60, False))], [None, None, 'mana'],
   'mana_flee_due O1010: a shield bot at full health with the mana sinking slowly stays; both pools low: it leaves')
eq([TC.mana_flee_due('caster', hp, 5, 100, True, fall) for hp, fall in ((100, False), (100, True), (55, False))], [None, 'mana', 'mana'],
   'mana_flee_due: a caster leaves on its mana with the health falling or under 60 %')
eq(TC.mana_flee_due('caster', 30, 5, 100, False, True), None, 'mana_flee_due: never outside a fight')
eq((TC.mana_flee_due('caster', 30, 11, 100, True, True), TC.mana_flee_due('melee', 30, 0, 100, True, True),
    TC.mana_flee_due('hybrid', 30, 0, 100, True, True), TC.mana_flee_due('shield', 30, None, None, True, True)),
   (None, None, None, None), 'mana_flee_due: over the mark, a melee or hybrid class, the mana unknown')
eq([TC.mana_potion_at(r, f) for r in ('shield', 'caster', 'melee') for f in (True, False)], [75, 50, 40, 30, 20, 0],
   'mana_potion_at: lower out of a fight, a melee class never out of one')
eq((TC.mana_potion_due(100, 60, 100, TC.mana_potion_at('shield', False)), TC.mana_potion_due(100, 49, 100, TC.mana_potion_at('shield', False)),
    TC.mana_potion_due(100, 1, 100, TC.mana_potion_at('melee', False))), (False, True, False),
   'mana_potion_due: a shield bot in the temple at 60 % regenerates (the Deadeye drank 14 in a row there)')
eq((TC.rotation_quiet(True, False), TC.rotation_quiet(True, True), TC.rotation_quiet(False, False)), (True, False, False),
   'rotation_quiet: no attack spell while resting with nothing hitting')
eq((TC.shield_flee_due(True, 10, 100, False), TC.stay_flee_due(100, True, True, True, 10, 100, False)), (None, None),
   'shield_flee_due / stay_flee_due: no mana flee outside a fight')
# the temple loop of ltww4: a held shield bot at full health, 12 % mana, an earlier flee, no potion, nothing hitting it
rt = T.Results(1)
tb = T.TesterBot(10, dict(bot), A(), 1, rt, {'rotation': [hit], 'heal': heal, 'all': [hit, heal, shield]})
tb.conn, tb.cid = C(), 0x1000000A
said_t = []
tb.say = lambda text, kind=1: said_t.append(text)
tb.stay, tb.mana, tb.mana_max = True, 12, 100
tb.ready['shield'] = 10 ** 9
tb.back_at, tb.rest_since = 1000.0, 1000.0
for t in range(0, 117, 3):
    tb.keep_alive(1000.0 + t)
eq(said_t, [], 'O1009: two minutes in the temple at 12 %% mana and full health: no flee and no attack spell (said %r)' % said_t[:4])
tb.hit_at = 1121.0
tb.read(b'\x8c' + struct.pack('<I', tb.cid) + b'\x5a')  # 90 %
tb.mana_hist = [(1118.0, 40.0), (1121.0, 12.0)]   # O1010: 40 % to 12 % in 3 s
tb.keep_alive(1121.5)
eq(said_t[-1:], ['!tester town'], 'O1009: the same bot hit at 12 % mana, the shield emptied fast: it leaves')
# a melee class: never on its mana, even in a fight
rm = T.Results(1)
mb = T.TesterBot(11, dict(bot, **{'class': 'Juggernaut'}), A(), 1, rm, {'rotation': [hit], 'heal': heal})
mb.conn, mb.cid = C(), 0x1000000B
said_m = []
mb.say = lambda text, kind=1: said_m.append(text)
mb.mana, mb.mana_max, mb.hit_at = 0, 100, 2000.0
mb.read(b'\x8c' + struct.pack('<I', mb.cid) + b'\x5a')  # 90 %
mb.keep_alive(2000.5)
ok('!tester town' not in said_m, 'O1009: a Juggernaut at 0 %% mana in a fight keeps fighting (said %r)' % said_m)

# O1010 (live campaign world walk 49163868206, ltww6, 5 h): 353 of 418 flees "at 100 % health (mana, 10-14 % mana)"; the Illusionist ran
# out of its 100 stock mana potions at 21:28:25 (222 drunk in 9 min against about 800 damage a second the shield took), the restock
# put nothing into its full backpack, and from then on it rested 40 s to about 25 %, walked on, was hit down to 13 % and fled, every
# 36-50 s for hours. A shield bot stays while only its mana is low and sinks slowly, lets the shield lapse with no mana potion, leaves when
# both pools are low or the shield empties faster than it lasts, and the flee line names who hit it and how hard
eq(TC.mana_push([], 1.0, 250, 1000), [(1.0, 25.0)], 'mana_push: the percent')
eq(TC.mana_push([(1.0, 25.0)], 100.0, None, None), [], 'mana_push: an unknown mana adds nothing, the old ones go')
eq((TC.mana_falling_fast([(10.0, 25.0), (14.0, 20.0)], 15.0), TC.mana_falling_fast([(10.0, 40.0), (14.0, 13.0)], 15.0),
    TC.mana_falling_fast([(1.0, 90.0), (14.0, 5.0)], 15.0), TC.mana_falling_fast([(14.0, 0.0)], 15.0)),
   (False, True, False, False), 'mana_falling_fast: lost within the window at least what is left')
eq((TC.shield_keep(200, 1000, False), TC.shield_keep(400, 1000, False), TC.shield_keep(100, 1000, True), TC.shield_keep(None, None, False)),
   (False, True, True, True), 'shield_keep: no mana potion and under SHIELD_DROP: the shield lapses')
hh = []
for i, (t, txt) in enumerate(((1.0, 'You lose 812 mana due to an attack by a Thokkar.'), (2.0, 'You lose 300 hitpoints due to an attack by an Ember Hound.'),
                               (3.0, 'You lose 600 mana due to an attack by a Thokkar.'), (3.5, 'You see a fire field.'))):
    hh = TC.hit_push(hh, t, txt)
eq([w for _, _, w in hh], ['Thokkar', 'Ember Hound', 'Thokkar'], 'hit_push: the damage lines, the article off')
eq(TC.hit_summary(hh, 5.0), '3 hit(s) in 10 s, 171 a second, by Thokkar 2, Ember Hound 1', 'hit_summary: count, damage a second, attackers')
eq(TC.hit_summary(hh, 30.0), 'no hit in 10 s', 'hit_summary: nothing recent')
rw = T.Results(1)
wb = T.TesterBot(12, dict(bot, **{'class': 'Illusionist'}), A(), 1, rw, {'rotation': [hit], 'heal': heal, 'all': [hit, heal, shield]})
wb.conn, wb.cid = C(), 0x1000000C
said_w, logged_w = [], []
wb.say = lambda text, kind=1: said_w.append(text)
rw.log = lambda b, kind, text: logged_w.append(text)
wb.helper['info'] = {'potions': {'health': 266, 'mana': 0}}   # out of mana potions, as from 21:28:25
wb.mana_max = 25000
wb.read(b'\x8c' + struct.pack('<I', wb.cid) + b'\x64')  # 100 %
for i in range(12):   # back on the road at 25 %: hit every 1.5 s, the mana sinks a point a second to 13 %
    t = 3000.0 + 1.5 * i
    wb.mana = int(25000 * (25 - i) / 100)
    wb.mana_hist = TC.mana_push(wb.mana_hist, t, wb.mana, wb.mana_max)
    wb.hits = TC.hit_push(wb.hits, t, 'You lose 1200 mana due to an attack by a Thokkar.')
    wb.hit_at = t
    wb.keep_alive(t + 0.1)
ok('!tester town' not in said_w, 'O1010: the ltww6 road at 100 %% health, the mana down to 14 %% slowly: no flee (said %r)' % said_w[-4:])
ok(any(l.startswith('mana shield: let lapse at') for l in logged_w), 'O1010: no mana potion, under 30 %: the shield lapses (logged once)')
eq(sum(1 for l in logged_w if l.startswith('mana shield: let lapse')), 1, 'O1010: the lapse is one line, not one a beat')
eq(said_w.count('tor ael'), 0, 'O1010: back at 25 %% with no potion: the shield is not cast again under 30 %% (said %r)' % said_w[:6])
for hp, t in ((80, 3020.0), (62, 3022.0), (55, 3024.0)):   # the mana ran dry: the health takes the hits now
    wb.read(b'\x8c' + struct.pack('<I', wb.cid) + bytes([hp]))
    wb.health_hist = TC.health_push(wb.health_hist, t, hp)
    wb.hits = TC.hit_push(wb.hits, t, 'You lose 900 hitpoints due to an attack by a Thokkar.')
    wb.hit_at = t
    wb.keep_alive(t + 0.1)
eq(said_w[-1], '!tester town', 'O1010: both pools low (14 %% mana, 55 %% health): it leaves (said %r)' % said_w[-3:])
fl = [l for l in logged_w if l.startswith('flee at')]
ok(fl and fl[-1].startswith('flee at 55 % health (mana, 14 % mana; ') and 'by Thokkar' in fl[-1] and 'a second' in fl[-1],
   'O1010: the flee line names the mana, the hits and the attacker: %r' % fl[-1:])
wb.helper['info']['potions']['mana'] = 268   # a mana potion again (the helper's Everfull flask)
wb.ready.pop('shield', None)
wb.ready.pop('tor ael', None)
wb.ready.pop('support', None)
wb.ready['potion'] = 10 ** 9   # the potion waits: the shield goes this beat
wb.ready['flee'] = 10 ** 9
wb.keep_alive(3100.0)
ok(any(l.startswith('mana shield: kept up again') for l in logged_w) and said_w[-1] == 'tor ael',
   'O1010: with a mana potion the shield is cast again (said %r)' % said_w[-2:])

rp = T.Results(1)
pb = T.TesterBot(2, dict(bot), A(), 1, rp, {'rotation': [], 'heal': None})
pb.conn, pb.cid = C(), 0x10000002
pb.helper['info'] = {'potions': {'health': 266}}
pb.say = lambda text, kind=1: None
pb.read(b'\x8c' + struct.pack('<I', pb.cid) + b'\x1e')  # 30 %
pb.keep_alive(200.0)
pb.keep_alive(201.2)
eq(rp.d['behaviours']['potion']['tried'], 2, 'two potions 1.2 s apart')
pb.read(speech(pb.name, 'Aaaah...'))
eq(rp.d['behaviours']['potion']['ok'], 2, 'its own speech: both drinks went through, no health rise needed')
eq(pb.pending, {}, 'nothing waits')
pb.keep_alive(202.4)
pb.read(speech('Tester Zzz', 'Aaaah...'))
eq(rp.d['behaviours']['potion']['ok'], 2, 'a neighbour drinking proves nothing')
pb.keep_alive(205.5)
eq(rp.d['behaviours']['potion']['failed'], 1, 'no speech, no rise within 3 s: failed')
pb.keep_alive(205.6)
pb.keep_alive(206.8)
pb.settle('potion', 'expected')
eq(rp.d['behaviours']['potion']['expected'], 2, 'a session end: the waiting tries are expected')
pb.walk_until = 0.0
pb.mark_act('use key 5')
pb.on_text('Sorry, not possible.')
eq(rp.d['failures'].get('not possible (after use key 5)'), 1, 'O802: a "not possible" names the action just sent')
pb.acted = ('use key 5', _time.monotonic() - 10)
pb.on_text('Sorry, not possible.')
eq(rp.d['failures'].get('not possible'), 1, 'O802: long after any action it stays plain')
# O823: a "not possible" right after a potion: the engine found no such potion in the bags; that kind is not drunk again until `info`
pb.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
pb.mark_act('mana potion')
pb.on_text('Sorry, not possible.')
eq(rp.d['failures'].get('not possible (after mana potion)'), 1, 'O823: named after the mana potion')
eq(pb.helper['info']['potions'], {'health': 266, 'mana': 0}, 'O823: no mana potion until the next info names one it carries')
# PR 815: a stronger tier ran out while a weaker one is in the bag: the bot asks `info` once (helper v78 names the next tier)
_said, _say = [], pb.say
pb.say = lambda text, *a, **k: _said.append(text)
pb.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
pb.mark_act('mana potion')
pb.on_text('Sorry, not possible.')
pb.mark_act('mana potion')
pb.on_text('Sorry, not possible.')
pb.say = _say
eq((_said.count('!tester info'), pb.helper['info']['potions']['mana']), (1, 0), 'one info asked when a potion kind runs out, not one a refusal')
b_ = rp.d['behaviours']['potion']
eq(b_['tried'], b_['ok'] + b_['failed'] + b_['expected'], 'every try is judged once')

# O686 phase 8: a check that casts a pair of spells itself pauses the rotation: no attack spell while it is paused, the heal and the potion still go
r4 = T.Results(1)
pz = T.TesterBot(3, dict(bot), A(), 1, r4, {'rotation': [hit], 'heal': heal})
pz.conn, pz.cid = C(), 0x10000003
pz.helper['info'] = {'potions': {'health': 266}}
said4 = []
pz.say = lambda text, kind=1: said4.append(text)
pz.read(b'\x8c' + struct.pack('<I', pz.cid) + b'\x64')  # 100 %
eq(pz.rotation_paused, False, 'the rotation runs by default')
pz.rotation_paused = True
pz.keep_alive(10.0)
eq(said4, [], 'paused: no attack spell')
pz.read(b'\x8c' + struct.pack('<I', pz.cid) + b'\x2d')  # 45 %
pz.health_hist = []   # O800: no fall measured (a fall from 100 to 35 at once is a flee, tested below)
pz.keep_alive(10.1)
eq(said4, ['exura x'], 'paused: the heal still goes at 45 %')
pz.rotation_paused = False
pz.read(b'\x8c' + struct.pack('<I', pz.cid) + b'\x64')
pz.keep_alive(10.2)
eq(said4[-1], 'exori x', 'resumed: the rotation casts again')

# O695: the bot counts what it cast and what the server refused; a boss fight reads the tally through CheckIO.fight_tally
k.tally.clear()
k.ready.clear()
k.read(b'\x8c' + struct.pack('<I', k.cid) + b'\x2d')  # 45 %
k.health_hist, k.back_at = [], None   # O800: no fall measured, out of the temple (the flee rule is tested apart)
k.keep_alive(700.0)
eq((k.tally.get('cast:heal'), k.tally.get('cast:attack'), k.tally.get('potion:health')), (1, None, 1), 'tally: the heal and the potion the bot sent, no attack under 50 %')
eq(k.tally.get('beat:held'), 1, 'tally: the beat that went to the heal is a held attack beat')
k.keep_alive(700.01)
eq((k.tally.get('cast:attack'), k.tally.get('beat:held')), (1, 1), 'tally: with the heal on cooldown the attack goes, no second held beat')
k.on_text('You are exhausted.')
k.on_text('You do not have enough mana.')
k.on_text('You are exhausted.')
eq((k.tally.get('refused:exhausted'), k.tally.get('refused:no mana')), (2, 1), 'tally: the refusals of the server by kind')
k.mana, k.mana_max = 300, 1000
k.keep_alive(120.0)
eq(k.mana_low, 30, 'tally: the lowest mana percent seen')
_kio = T.CheckIO.__new__(T.CheckIO)
_kio.bot, _kio.clock = k, {'stop': False}
_snap = _kio.fight_tally()
eq((_snap['cast:heal'], _snap['refused:exhausted'], _snap['mana_low']), (1, 2, 30), 'fight_tally: a copy of the counts and the lowest mana')
_snap['cast:heal'] = 99
eq(k.tally['cast:heal'], 1, 'fight_tally: a copy, not the bot\'s own table')
_kio.fight_tally(reset=True)
eq((k.tally, k.mana_low), ({}, None), 'fight_tally: reset starts the count again')
k.cast_until = 0.0
eq(_kio.casting(), False, 'casting: no cast on the bar')
k.cast_until = _time.monotonic() + 5
eq(_kio.casting(), True, 'casting: a cast-time spell on the bar')
k.cast_until = 0.0
k.health = 100
k.ready.clear()
k.tally.clear()
k.keep_alive(500.0)
eq(k.tally.get('cast:attack'), 1, 'tally: a rotation cast is an attack cast')
k.ready.clear()
k.rotation = [dict(hit, mana=5000)]
k.mana = 100
k.keep_alive(600.0)
eq(k.tally.get('beat:no_spell'), 1, 'tally: a beat with the attack group ready and no spell it can pay')

# the shop failure says whether the NPC answered at all (a creature speak packet with its name)
k.shop_npc, k.npc_spoke = 'Material Broker', False
k.read(b'\x61' + LT.string('Material Broker'))
eq(k.npc_spoke, False, 'its name in a creature update is no answer')
k.read(b'\xaa' + struct.pack('<I', 7) + LT.string('Material Broker') + b'\x0c' + LT.string('Ore, herbs...'))
eq(k.npc_spoke, True, 'its speech is an answer')
k.shop_npc = None

# ---------------------------------------------------------------- first live run: what is expected in play (O262)
r5 = T.Results(1)
q = T.TesterBot(3, dict(bot), A(), 1, r5, {'rotation': [], 'heal': heal})
q.conn, q.cid = C(), 0x10000003
q.pending = {'heal_spell': 1e12, 'potion': 1e12 + 1}
q.on_text('You do not have enough mana.')
eq(sorted(q.pending), ['potion'], 'no mana: the heal spell was not cast, the potion still waits')
eq(r5.d['behaviours']['heal_spell']['expected'], 1, 'the heal spell: expected, not failed')
q.on_text('You are exhausted.')
eq(q.pending, {}, 'exhausted: the newest pending one was not used')
eq(r5.d['behaviours']['potion']['expected'], 1, 'the potion: expected')
q.pending = {'heal_spell': 1e12, 'potion': 1e12}
q.on_death()
eq((r5.d['behaviours']['heal_spell']['expected'], r5.d['behaviours']['potion']['expected']), (2, 2),
   'dead before the heal or the potion could work: expected')
q.died = False
q.walk(2)
q.on_text('Sorry, not possible.')
eq(r5.d['failures'].get(T.WALKED_INTO), 1, 'a "not possible" after a blind walk is the step into an obstacle')
q.walk_until = 0.0
q.on_text('Sorry, not possible.')
eq(r5.d['failures'].get('not possible'), 1, 'any other "not possible" stays')
ok(T.WALKED_INTO in TC.EXPECTED and 'not enough room' in TC.EXPECTED, 'both are expected in play')
ok(T.ROOM_AFTER_BAG not in TC.EXPECTED, 'no room right after the bag was emptied is not')
q.on_text('There is not enough room.')
eq(q.room_fails, 1, 'a missing room is counted for the clean-up')
q.bag_at = __import__('time').monotonic()
q.on_text('There is not enough room.')
eq(r5.d['failures'].get(T.ROOM_AFTER_BAG), 1, 'right after the clean-up it is a finding')
_rf, _wr = q.room_fails, q.walk_refused
q.walk(1)
q.on_text('There is not enough room.')
eq((q.room_fails, q.walk_refused), (_rf, _wr + 1), 'run 50917783128: a step into an occupied tile is a refused step, no missing bag room')
q.walk_until = 0.0
eq(T.start_stats('\t\t[1] = {health = 150, mana = 90, cap = 400, soul = 100, gainhp = 5, gainmana = 30, gaincap = 10}, -- Mystic\n'),
   {1: (150, 90, 5, 30)}, 'start_stats.lua rows by vocation id')
eq((T.ramp_pause(1.0), T.ramp_pause(0)), (1.0, 0), 'a short ramp keeps its step')
_rp = [T.ramp_pause(6.0, random.Random(k)) for k in range(50)]
ok(all(3.0 <= v <= 9.0 for v in _rp) and len(set(_rp)) > 40, 'a ramp of 6 s: 3 to 9 s, never in step (review of #826)')
eq(T.start_hp_mana((150, 90, 5, 30), 8), (185, 300), 'a Mystic of level 8: 185 health, 300 mana (start_stats.lua, not 185 / 90)')
_ss = T.start_stats(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'start_stats.lua'),
                         encoding='utf-8').read())
eq((len(_ss), _ss.get(1)), (22, (150, 90, 5, 30)), 'every class row of the real start_stats.lua is read')
_sc = T.start_caps(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'start_stats.lua'), encoding='utf-8').read())   # O1327
eq(sorted(_sc), sorted(_ss), 'a capacity for every class row')
eq([T.start_cap({1: (400, 10), 4: (470, 25)}, v, lv) for v, lv in ((1, 1), (1, 8), (1, 78), (4, 79))], [400, 470, 1170, 2420], 'the level 1 row plus the gains, as the engine adds them')
try:
    T.start_cap(_sc, 999, 15)
    ok(False, 'a class without a row')
except SystemExit as _e:
    ok('999' in str(_e), 'a class without a row stops the set-up')

# the bag clean-up asks the helper and resets the count; a dead bot's missing answer is not a failure
q.alive, q.died = True, False
q.say = lambda text, kind=1: said.append((text, kind))
q.helper['bag'] = {'removed': 3, 'topped': 1}


async def _says_q(command, kind, wait=4.0):
    return q.helper.get(kind)
q.helper_says = _says_q
q.room_fails = 5
eq(asyncio.run(q.tidy_bag()), True, 'the clean-up worked')
eq((q.room_fails, r5.d['behaviours']['bag']['ok']), (5, 1), 'the look does not clear the count of missing room: only a keep round does (O584)')
q.helper = {}
q.died = True
eq(asyncio.run(q.tidy_bag()), False, 'the helper did not answer a dead bot')
eq(r5.d['behaviours']['bag']['expected'], 1, 'expected, not failed')
eq(r5.d['failures'].get('bag: no helper answer'), None, 'no failure counted for a dead bot')

# the shop: "hi" is a plain say; "trade" and "bye" go in the NPC channel (a focused NPC hears only that); amounts are bytes
q2 = T.TesterBot(4, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
q2.conn, q2.cid, q2.alive = C(), 0x10000004, True
q2.helper['shop'] = {'npc': 'Material Broker'}


async def _says_q2(command, kind, wait=4.0):
    return q2.helper.get(kind)
q2.helper_says = _says_q2
sleeps = []


class _Clock:
    """testers.py's time module with a monotonic clock the naps below move on at once: wait_until waits on
    time.monotonic, and with real time the no-op naps spun ~9 s of waits"""
    ahead = 0.0

    def __getattr__(self, name):
        return getattr(T_time, name)

    def monotonic(self):
        return T_time.monotonic() + self.ahead


T_time, _clock = T.time, _Clock()


async def _nap(t):
    _clock.ahead += t
    sleeps.append(t)
    if len(sleeps) == 2:  # the window arrives after "trade"
        q2.shop = [{'id': 7618, 'sub': 0, 'name': 'health potion', 'buy': 45, 'sell': 0},
                   {'id': 2553, 'sub': 0, 'name': 'pick', 'buy': 0, 'sell': 10}]
T_sleep, T.asyncio.sleep, T.time = T.asyncio.sleep, _nap, _clock
try:
    random_state = T.random.getstate()
    T.random.seed(1)
    eq(asyncio.run(q2.do_shop({})), True, 'a shop visit with a trade window')
finally:
    T.asyncio.sleep, T.time = T_sleep, T_time
sent_ = q2.conn.sent
eq(sent_[0], b'\x96\x01' + LT.string('hi'), 'hi: a plain say')
eq(sent_[1], b'\x96\x0c' + LT.string('trade'), 'trade: in the NPC channel (TALKTYPE_PRIVATE_PN)')
eq(sent_[-1], b'\x96\x0c' + LT.string('bye'), 'bye: in the NPC channel')
eq(q2.results.d['failures'], {}, 'a clean window: no failure')
buys = [m for m in sent_ if m[:1] == b'\x7a']
eq(buys, [b'\x7a' + struct.pack('<HBBBB', 7618, 0, 1, 0, 0)], 'the purchase: u16 id, sub type, u8 amount, two flags')
# an unpatched server (prices -1 as 4294967295): no purchase of a sell-only item, no sale of a buy-only one, one failure
q2b = T.TesterBot(7, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
q2b.conn, q2b.cid, q2b.alive = C(), 0x10000007, True
q2b.helper['shop'] = {'npc': 'Loot Buyer'}


async def _says_q2b(command, kind, wait=4.0):
    return q2b.helper.get(kind)
q2b.helper_says = _says_q2b
naps = []


async def _nap3(t):
    _clock.ahead += t
    naps.append(t)
    if len(naps) == 2:
        q2b.shop = T.parse_shop(b'\x7a' + LT.string('Loot Buyer') + struct.pack('<H', 1) + struct.pack('<HB', 3000, 0)
                                + LT.string('rope') + struct.pack('<III', 100, 0xFFFFFFFF, 8), 'Loot Buyer')
T.asyncio.sleep, T.time = _nap3, _clock
try:
    asyncio.run(q2b.do_shop({}))
finally:
    T.asyncio.sleep, T.time = T_sleep, T_time
eq([m for m in q2b.conn.sent if m[:1] == b'\x7a'], [], 'no purchase of an item with no buy price')
eq(q2b.results.d['failures'], {T.SHOP_UNSET: 1}, 'the unpatched window is one failure')
# the Loot Buyer without anything to buy: his answer is the right one
q3 = T.TesterBot(5, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
q3.conn, q3.cid, q3.alive = C(), 0x10000005, True
q3.helper['shop'] = {'npc': 'Loot Buyer'}


async def _says_q3(command, kind, wait=4.0):
    return q3.helper.get(kind)
q3.helper_says = _says_q3


async def _nap2(t):
    _clock.ahead += t
    q3.nothing_to_sell = True
T.asyncio.sleep, T.time = _nap2, _clock
try:
    eq(asyncio.run(q3.do_shop({})), True, 'the Loot Buyer has nothing to buy of a tester: fine')
finally:
    T.asyncio.sleep, T.time = T_sleep, T_time
eq(q3.results.d['failures'], {T.SHOP_NOTHING: 1}, 'counted under its own (expected) key')
ok(T.SHOP_NOTHING in TC.EXPECTED, 'and it is expected in play')

# the pings of a session are sent by the guard task too (the engine logs out 60 s after the last one, no message)
q4 = T.TesterBot(6, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
q4.conn, q4.alive = C(), True


async def _guard_once():
    task = asyncio.ensure_future(q4.guard())
    await T_sleep(0.1)
    q4.alive = False
    await task
asyncio.run(_guard_once())
eq(q4.conn.sent[:1], [b'\x1E'], 'the guard pings while a long behaviour runs')

# ---------------------------------------------------------------- healing spells
spells = [{'words': 'heal a', 'group': 'healing', 'level': 10, 'needlearn': False, 'params': False, 'vocations': set()},
          {'words': 'heal b', 'group': 'healing', 'level': 50, 'needlearn': False, 'params': False,
           'vocations': {'Knight'}},
          {'words': 'heal c', 'group': 'healing', 'level': 80, 'needlearn': False, 'params': False, 'vocations': set()}]
eq(T.class_spells(spells, {}, 'Knight', 60)['heal']['words'], 'heal b', 'the best healing spell of the level')
eq(T.class_spells(spells, {}, 'Mystic', 60)['heal']['words'], 'heal a', 'of the class')
eq(T.class_spells([dict(spells[0], name='Breath of the Mountain'), dict(spells[2], words='saen qhal', name='Kindled Breath', level=40)], {}, 'Monk', 60)
   ['heal']['name'], 'Breath of the Mountain', 'F2: a chi finisher heals only when no other heal is there')
eq(TC.classify('You have no chi. Build it with your strikes first.'), ('failure', 'no chi'), 'F2: a Monk finisher at 0 chi is a known refusal')

# ---------------------------------------------------------------- level bands
eq(T.LEVELS, (30, 100, 250, 500, 750, 1000, 1250, 1500, 1750, 2000), 'the level bands up to 2000')
eq(T.parse(['setup', '--server-dir', '/x']).levels, '30,100,250,500,750,1000,1250,1500,1750,2000',
   'setup: every band by default')
cls15 = [('C%d' % k, 1) for k in range(15)]
plan = T.plan_bots(100, cls15, list(T.LEVELS))
for lv in T.LEVELS:
    band = [c for c, l in plan if l == lv]
    eq(len(band), 10, 'band %d: 10 of 100 testers' % lv)
    ok(len(set(band)) == 10, 'band %d: 10 different classes' % lv)
eq(len({c for c, _ in plan}), 15, 'every class plays')
eq(T.plan_bots(3, [('A', 1)], [30, 100]), [('A', 30), ('A', 100), ('A', 30)], 'one class: the bands in turn')
for _n in (3, 5, 6, 9, 15):   # O1266: the story's bots
    _got = [c for c, _ in T.plan_bots(_n, [('M', 1), ('W', 1), ('R', 1)], [150, 500, 1000, 1800], True)]
    ok(max(map(_got.count, 'MWR')) - min(map(_got.count, 'MWR')) <= 1, 'the story bots share the classes out evenly: %s' % _got)
cls21 = [('K%d' % k, 1) for k in range(21)]
plan = T.plan_bots(21, cls21, [250, 500, 1000, 1500, 2000])
eq(sorted(c for c, _ in plan), sorted(c for c, _ in cls21), '21 testers over 21 classes: every class once')
eq([l for _, l in plan], [[250, 500, 1000, 1500, 2000][i % 5] for i in range(21)], 'the bands still in turn')

# ---------------------------------------------------------------- the activity log of a run

_d = tempfile.mkdtemp()
_path = os.path.join(_d, 'runs', 'run-20261022-120000.log')
_r = T.Results(2, _path)


class _B:
    name, level, cls, last = 'Tester Aaa', 750, 'Knight', 'hunt'


_r.log(_B(), 'login', 'in game')
_r.behaviour('hunt', 'tried', _B())
_r.behaviour('hunt', 'ok', _B())
_r.count('lua_errors', 'Lua Script Error: boom', _B())
_r.anomaly('one_shot', _B(), health_before=100)
_r.close()
_lines = open(_path).read().splitlines()
eq(len(_lines), 4, 'activity: login, the outcome (not the try), the error, the anomaly')
ok('Tester Aaa (L750 Knight) login' in _lines[0] and _lines[0].endswith('in game'), 'who, level, class: ' + _lines[0])
ok(_lines[1].endswith('hunt ok'), 'the outcome: ' + _lines[1])
ok('LUAERROR' in _lines[2] and 'boom' in _lines[2], 'the error: ' + _lines[2])
ok('ANOMALY' in _lines[3] and 'one_shot while hunt' in _lines[3] and '"health_before": 100' in _lines[3], _lines[3])
eq(oct(os.stat(_path).st_mode & 0o777), '0o600', 'activity log: owner only')
eq(oct(os.stat(os.path.dirname(_path)).st_mode & 0o777), '0o700', 'runs/: owner only')
_runs = os.path.join(_d, 'runs')
for _k in range(5):
    for _n in ('run-2026102%d-100000.log' % _k, 'run-2026102%d-100000-report.txt' % _k):
        open(os.path.join(_runs, _n), 'w').close()
open(os.path.join(_runs, 'notes.txt'), 'w').close()
T.prune_runs(_runs, 2)
eq(sorted(os.listdir(_runs)), ['notes.txt', 'run-20261023-100000-report.txt', 'run-20261023-100000.log',
                               'run-20261024-100000-report.txt', 'run-20261024-100000.log'],
   'prune: the newest runs kept, other files untouched')
_r2 = T.Results(1)
_r2.log(_B(), 'login', 'x')  # no activity path: nothing written, no error
eq(T.Results(1).lines, 0, 'no activity log without a path')

# online: save_results writes the count of testers in game; status shows it only while the run keeps saving
_sd = tempfile.mkdtemp()
_a = T.Args()
_a.state = _sd
_res = T.Results(3)
T.ONLINE.clear()
T.ONLINE.update({1: 'a', 2: 'b'})
T.save_results(_a, _res)
T.ONLINE.pop(2)
T.save_results(_a, _res)
T.ONLINE.clear()


def _status():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        T.status(_a)
    return dict(l.split('=', 1) for l in out.getvalue().splitlines())


_st = _status()
eq(_st['online'], '1', 'status: testers in game now')
eq(_st['online_peak'], '2', 'status: the peak of the run')
with open(os.path.join(_sd, 'run.json')) as _f:
    _j = json.load(_f)
_j['online_at'] = int(_time.time()) - T.ONLINE_FRESH - 5
T.write_private(os.path.join(_sd, 'run.json'), json.dumps(_j))
eq(_status()['online'], '0', 'status: a stale count (the run stopped saving) is 0')

# ---------------------------------------------------------------- placement and the death report (first live run, 2026-10-27)
POOL = 'return { hunt = {\n{name = "Rat", level = 5, exp = 1}, {name = "Terror Bird", level = 20, exp = 150},\n' \
       '{name = "Juggernaut", level = 284, exp = 1}, }, bosses = {{name = "Rat", level = 900}} }'
eq(LT.pool_levels(POOL), {'rat': 5, 'terror bird': 20, 'juggernaut': 284}, 'pool levels: the hunting part only')
SP = ('<spawn centerx="100" centery="100" centerz="7" radius="3">\n<monster name="Rat" x="1" y="1"/>\n</spawn>\n'
      '<spawn centerx="104" centery="100" centerz="7" radius="3">\n<monster name="Rat" x="1" y="1"/>'
      '<monster name="Terror Bird" x="2" y="2"/>\n</spawn>\n'
      '<spawn centerx="108" centery="100" centerz="7" radius="3">\n<monster name="Juggernaut" x="1" y="1"/>\n</spawn>\n'
      '<spawn centerx="112" centery="100" centerz="7" radius="3">\n<monster name="Nameless" x="1" y="1"/>\n</spawn>\n')
CL = LT.spawn_levels(SP, LT.pool_levels(POOL))
eq(CL, {(100, 100, 7): 5, (104, 100, 7): 20, (108, 100, 7): 284, (112, 100, 7): 10 ** 9},
   'a spawn centre counts at its highest monster, the pool level (baseLevelMult 1); an unknown monster never safe')
eq(LT.base_level_mult(), 1, 'baseLevelMult read from pace_config.lua (1 since 2026-10-28, O285)')
eq(LT.spawn_levels(SP, LT.pool_levels(POOL), 3)[(104, 100, 7)], 60, 'the multiplier is a parameter')
WCFG = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos',
                         'waystone_tiers_config.lua')).read()
WA = LT.waystone_areas(WCFG)
eq(len(WA), 12, 'the twelve waystone tier maps of waystone_tiers_config.lua')
ok((33124, 33376, 33395, 33582, 7) in WA, 'a map rect as (x1, y1, x2, y2, z): %r' % WA[-1:])
eq(LT.spawn_levels(SP, LT.pool_levels(POOL), blocked=[(103, 99, 105, 101, 7)])[(104, 100, 7)], 10 ** 9,
   'a centre inside a waystone map is never safe (its monsters count at the run tier, 1100+; live run 2026-11-01)')
eq(LT.spawn_levels(SP, LT.pool_levels(POOL), blocked=[(103, 99, 105, 101, 8)])[(104, 100, 7)], 20, 'another floor: as before')
IDX = LT.spawn_index(SP)
eq(LT.snap_to_spawn((107, 100, 7), IDX, reach=12, centre_levels=CL, max_level=15), (100, 100, 7),
   'level 15 passes the Terror Bird (20) and the Juggernaut (284): the quiet centre')
eq(LT.snap_to_spawn((107, 100, 7), IDX, reach=12, centre_levels=CL, max_level=30), (104, 100, 7), 'level 30: the Terror Bird one')
eq(LT.snap_to_spawn((107, 100, 7), IDX, reach=12), (108, 100, 7), 'no levels: the nearest, as before')
eq(LT.snap_to_spawn((107, 100, 7), IDX, reach=12, centre_levels=CL, max_level=30, clear=6), (100, 100, 7),
   'level 30, clear 6: the Terror Bird centre has the Juggernaut spawn 4 sqm away, so the Rat one (8 away from it)')
eq(LT.snap_to_spawn((101, 100, 7), IDX, reach=3, centre_levels=CL, max_level=30, clear=3), (100, 100, 7), 'a quiet corner passes the clearance')
HUNTS2 = [(1, 10, 100, 100, 7), (20, 30, 108, 100, 7)]
pos = T.place_testers([15, 30], HUNTS2, [(50, 50, 7)], IDX, CL)
ok(all(CL.get(p, 0) <= lv for p, lv in zip(pos, [15, 30])), 'no tester on a spawn above its level: %r' % pos)
eq(pos[1], (50, 50, 7), 'level 30: the Terror Bird centre has the Juggernaut spawn 4 sqm off, so the temple')
eq(T.place_testers([30], HUNTS2, [(50, 50, 7)], LT.spawn_index('<spawn centerx="108" centery="100" centerz="7" radius="3">'),
                   {(108, 100, 7): 284}), [(50, 50, 7)], 'no safe spawn within reach: the temple')
eq(T.place_testers([30], [], [(50, 50, 7)])[0][2], 7, 'no hunting marks: round the temple')
dead = [{'kind': 'death', 'who': 'Tester Aaa', 'level': 30, 'killer': 'Wiggler', 'hits': 4, 'damage': 300, 'damagePct': 75,
         'biggest': 90, 'biggestPct': 22, 'online': 3},
        {'kind': 'death', 'who': 'Tester Aab', 'level': 30, 'killer': 'Wiggler', 'hits': 1, 'damage': 700, 'damagePct': 140,
         'biggest': 700, 'biggestPct': 140, 'online': 90}]
rd = TC.build_report({'deaths': 2}, {'errors': {}, 'warnings': {}, 'anomalies': [], 'events': dead, 'first': {}})
ok('2 records' in rd and '1 deaths by one hit of 100% or more, 1 within 5 s of the login' in rd, 'the death record line: ' + rd[:700])

# the keystone scenario of a bot goes on after a death: results reach the run's results once, with the reason for the rest
resk = T.Results(1)
bk = T.TesterBot(7, dict(bot), A(), 1, resk, {'rotation': [], 'heal': None})
bk.keytest = T.TK.KeyTest({'classes': {'thief': [{'id': 1, 'kind': 'keystone', 'flag': 'ksX', 'path': []}]}}, bk.name, 0)
bk.flush_keytest()
eq(resk.d.get('keytest'), None, 'a KeyTest that is not through is not flushed without a reason')
bk.flush_keytest('the run ended')
eq([r['status'] for r in resk.d['keytest']], ['not tested'], 'flushed at the end of the run: not tested, with the reason')
bk.flush_keytest('again')
eq(len(resk.d['keytest']), 1, 'and only once')

# --checks (O110, tester_checks.py): the flag, the BUG line in the report, the waiter wildcard, the checks flush
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks']).checks, True, '--checks is a flag')
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k']).checks, False, 'off by default')
rc = TC.build_report({'checks': [{'check': 'beastmaster_wolf', 'bot': 'Tester Abc', 'class': 'Beastmaster', 'status': 'fail',
                                  'detail': 'war wolf #1 targets its owner'},
                                 {'check': 'pets', 'bot': 'Tester Abd', 'class': 'Ninja', 'status': 'skip', 'detail': 'the bot owns no pet'}]},
                     {'errors': {}, 'warnings': {}, 'anomalies': [], 'events': [], 'first': {}})
ok('BUG beastmaster_wolf: war wolf #1 targets its owner (Tester Abc, Beastmaster)' in rc, 'the report prints the BUG line')
ok('skip pets' in rc and '== System checks' in rc, 'and the skips with their reason')
resc = T.Results(1)
bc = T.TesterBot(8, dict(bot), A(), 1, resc, {'rotation': [], 'heal': None})
bc.checks = T.TX.CheckRun(bc.name, bc.cls, bc.level, only=['waystone'])
bc.flush_checks()
eq(resc.d.get('checks'), None, 'checks that are not through are not flushed')
bc.checks.done.add('waystone')
bc.checks.results.append(T.TX.Result('waystone', bc.name, bc.cls, T.TX.PASS, 'x'))
bc.flush_checks(); bc.flush_checks()
eq([r['status'] for r in resc.d['checks']], ['pass'], 'flushed once when through')
sp = T.load_check_spells(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'), {'Beastmaster': {'id': 15}, 'Ninja': {'id': 12}})
eq(sp.get(248, {}).get('name'), 'Wild Bond', 'load_check_spells: a Chaos spell by its spellid')
# a server folder without data/spells/stock_spells.csv (no install step copies it): the repo's table
_empty = tempfile.mkdtemp()
sp2 = T.load_check_spells(_empty, {'Ranger': {'id': 2}})
eq(sp2.get(111, {}).get('name'), 'Phantom Javelin', 'load_check_spells: a stock spell from the repo table when the server has none')
shutil.rmtree(_empty)
eq(sp.get(248, {}).get('vocations'), [15], 'its class')
ok(236 in sp and 12 in sp[236]['vocations'], 'Shuriken Toss is open to the Ninja')

# party partners: bots that start the party check together pick distinct free partners; leave frees both
class _PB:
    def __init__(self, cid, name):
        self.cid, self.name, self.alive, self.died = cid, name, True, False
T.ONLINE.clear(); T.PARTY_BUSY.clear()
_pbs = [_PB(i, 'P%d' % i) for i in (1, 2, 3, 4)]
T.ONLINE.update({b.cid: b for b in _pbs})
_ios = [T.CheckIO.__new__(T.CheckIO) for _ in _pbs]
for _io, _b in zip(_ios, _pbs):
    _io.bot, _io.clock = _b, {'stop': False}
_ios[1].formed = ('P1', 1, 2)
ok(_ios[1].partner_kept('P1'), 'partner_kept: both in game with the creature ids of the form')
_pbs[0].cid_was, _pbs[0].cid = _pbs[0].cid, 99
ok(not _ios[1].partner_kept('P1'), 'partner_kept: the partner logged in again (a new creature id)')
_pbs[0].cid = _pbs[0].cid_was
_pbs[0].died = True
ok(not _ios[1].partner_kept('P1'), 'partner_kept: the partner died')
_pbs[0].died = False
_wait = T.PARTNER_WAIT_S
T.PARTNER_WAIT_S = 0.0
_picks = [asyncio.run(_io.partner()) for _io in _ios]
eq(_picks, ['P2', None, 'P4', None], 'party partners: two pairs, nobody picked twice')
_snap = dict(T.PARTY_BUSY.until)


async def _freed_while_waiting():
    T.PARTY_BUSY.clear()
    T.PARTY_BUSY.update(('P1', 'P2', 'P3', 'P4'))
    T.PARTY_BUSY.discard('P1')
    asyncio.get_running_loop().call_later(0.1, T.release_party, 'P3')
    return await _ios[0].partner()

T.PARTNER_WAIT_S = 1.0
eq(asyncio.run(_freed_while_waiting()), 'P3', 'partner() waits for a bot that a party check frees (PARTNER_WAIT_S)')
T.PARTNER_WAIT_S = _wait
T.PARTY_BUSY.until = _snap
_ios[0].alive = lambda: False
eq(asyncio.run(_ios[0].party('leave', 'P2')), False, 'party leave of a dead bot sends nothing')
eq(sorted(T.PARTY_BUSY), ['P3', 'P4'], 'party leave frees both bots even when nothing was sent')
T.release_party('P3', 'P4')
eq(sorted(T.PARTY_BUSY), [], 'release_party frees the bots of a left party (called PARTY_RELEASE_S after a leave)')
_hold = T.PARTY_HOLD_S
T.PARTY_HOLD_S = -1.0
T.PARTY_BUSY.update(('P5', 'P6'))
ok('P5' not in T.PARTY_BUSY and list(T.PARTY_BUSY) == [], 'a busy name frees itself after PARTY_HOLD_S (a check cut off by a death)')
T.PARTY_HOLD_S = _hold
T.PARTY_BUSY.clear()
T.PARTY_BUSY.update(('P3', 'P4'))
_tb = T.TesterBot.__new__(T.TesterBot)
_tb.name, _stepped = 'P3', []
_tb.party_step = lambda: _stepped.append(1)
eq(asyncio.run(_tb.do_party(None)), False, 'a bot in a party check skips the random party behaviour')
_tb.name = 'P9'
eq((asyncio.run(_tb.do_party(None)), len(_stepped)), (True, 1), 'a free bot does its party step')
# O806: quests and NPC talk: behaviours of the walking run only; a bare test double never listens to an NPC
ok(hasattr(T.TesterBot, 'do_quest') and hasattr(T.TesterBot, 'do_npc'), 'the quest and NPC behaviours exist')
eq((_tb.npc_listen, _tb.qlog), (None, None), 'a bare bot: no NPC talk, no quest log')
eq(T.TQ.needs({'busy': True, 'open': 3}, None), {}, 'a bot a check holds (PARTY_BUSY): no quest, no talk')
T.ONLINE.clear(); T.PARTY_BUSY.clear()

# ---------------------------------------------------------------- numbered helper commands (O579)
# live run 2026-11-15: 4 % of the helper commands read "no answer" on a busy server, and a late answer was taken for the answer of
# the next command of the same kind ("spawned chest is 'none'"). Every command now ends in " #N"; an answer carries N.
r6 = T.Results(1)
h = T.TesterBot(4, dict(bot), A(), 1, r6, {'rotation': [], 'heal': heal})
h.conn, h.alive, h.died = C(), True, False
said6 = []
h.say = lambda text, kind=1: said6.append(text)


async def _answered(delay, text):
    await asyncio.sleep(delay)
    h.on_text(text)


async def _ask(command, kind, wait, *answers):
    tasks = [asyncio.ensure_future(_answered(d, t)) for d, t in answers]
    r = await h.helper_says(command, kind, wait)
    for t in tasks:
        await t
    return r


r = asyncio.run(_ask('chest spawn', 'chest', 2.0, (0.1, '[tester-helper] chest {"seq":1,"state":"idle"}')))
eq((said6[-1], r and r.get('state')), ('!tester chest spawn #1', 'idle'), 'the command carries its number, the answer with it is taken')
# the answer of command 2 comes after its wait; command 3 of the same kind must not take it
r = asyncio.run(_ask('chest use', 'chest', 0.3))
eq((said6[-1], r), ('!tester chest use #2', None), 'no answer in time: None')
r = asyncio.run(_ask('chest state', 'chest', 2.0, (0.1, '[tester-helper] chest {"seq":2,"state":"none"}'),
                     (0.5, '[tester-helper] chest {"seq":3,"state":"running"}')))
eq((said6[-1], r and r.get('state')), ('!tester chest state #3', 'running'), 'a late answer (older number) is dropped, not read as the new one')
eq(r6.d['helper']['late'], 1, 'and counted')
eq(r6.d['helper']['lost'], 1, 'the missing answer is counted as lost')
eq(r6.d['helper']['answered'], 2, 'answers counted')
# an answer with no number (an old helper, a command typed without one) is taken as before
r = asyncio.run(_ask('town', 'town', 2.0, (0.1, '[tester-helper] town {"pos":{"x":1,"y":2,"z":7}}')))
eq(r and r.get('pos', {}).get('x'), 1, 'an answer without a number is taken')
# the helper's error answer for this command is the answer: a failed command is not "no answer"
r = asyncio.run(_ask('spellquest kill 3', 'spellquest', 2.0, (0.1, '[tester-helper] error {"seq":5,"err":"boom","cmd":"spellquest"}')))
eq(r and r.get('err'), 'boom', 'the error answer of this command comes back')
eq(r6.d['failures'].get('helper: boom'), 1, 'and is counted as a failure with its reason')
eq(h.helper.get('error'), None, 'taken once')
# the login answer ("info") has no number to match and is always kept
h.on_text('[tester-helper] info {"cid":77,"level":9,"seq":1,"potions":{}}')
eq(h.helper['info']['level'], 9, 'a first info reply is still useful after unrelated commands')
rep6 = TC.build_report(r6.d, {'errors': {}, 'warnings': {}, 'events': [], 'anomalies': []})
ok('== Helper answers (' in rep6, 'the report has a helper answers line')
ok('1 late and dropped' in rep6 and 'slowest' in rep6, 'with the late answers and the slowest answer')

# A delayed info reply must not roll back either the position or the selected potion.
r = asyncio.run(_ask('info', 'info', 1.0,
                     (0.01, '[tester-helper] info {"seq":1,"level":10,"potions":{"mana":0}}'),
                     (0.3, '[tester-helper] info {"seq":6,"level":11,"potions":{"mana":268},"pos":[100,101,7]}')))
eq(r and r.get('level'), 11, 'a numbered refresh waits for the current info')
h.on_text('[tester-helper] info {"seq":5,"level":10,"potions":{"mana":0},"pos":[99,101,7]}')
eq((h.level, h.last_pos, h.helper['info']['potions']['mana']), (11, (100, 101, 7), 268), 'late info cannot rewind a step or disable mana')
h.helper_seq += 1
h.on_text('[tester-helper] tile {"seq":7,"pos":[101,101,7]}')
h.on_text('[tester-helper] info {"seq":6,"level":11,"potions":{"mana":237},"pos":[100,101,7]}')
eq((h.last_pos, h.helper['info']['potions']['mana']), ((101, 101, 7), 237), 'a later tile takes priority over the position in info')
h.on_text('[tester-helper] info {"level":12,"potions":{"mana":237}}')
eq(h.level, 12, 'the unsolicited login and stack refresh still work')

# ---------------------------------------------------------------- report v2 (O584 item 15)
W = TC.HUNT_WINDOW
eq(TC.hunt_outcome(100.0, None, None), 'expected', 'hunt: away from the hunt spot is not judged')
eq(TC.hunt_outcome(100.0, 50.0, None), 'expected', 'hunt: not there a window yet is not judged')
eq(TC.hunt_outcome(1000.0, 0.0, None), 'failed', 'hunt: a window at the spot and no experience is failed')
eq(TC.hunt_outcome(1000.0, 0.0, 950.0), 'ok', 'hunt: experience within the window is ok')
eq(TC.hunt_outcome(1000.0, 0.0, 100.0), 'failed', 'hunt: experience long ago is failed')
eq(TC.hunt_outcome(1000.0, 500.0, 400.0), 'failed', 'hunt: experience from before the return is not this hunt')
eq(TC.flee_outcome(30, 30, False, {'pos': {}}), ('ok', ''), 'flee: alive, health not lower, the helper answered')
eq(TC.flee_outcome(40, 10, False, {'pos': {}})[0], 'failed', 'flee: health fell by more than a quarter')
eq(TC.flee_outcome(40, 10, False, {'pos': {}})[1], 'health fell from 40 to 10 after the flee', 'with its reason')
eq(TC.flee_outcome(24, 23, False, {'pos': {}}), ('ok', ''), 'O802: a burn ticking in the temple (24 -> 23) is no failure')
eq(TC.flee_outcome(30, 6, False, {'pos': {}}, 100), ('ok', ''), 'O802: a fall of 24 of 100 is still none')
eq(TC.flee_outcome(300, 200, False, {'pos': {}}, 369)[0], 'failed', 'O802: the share is of the max health given')
eq(TC.flee_outcome(30, 30, True, {'pos': {}})[0], 'failed', 'flee: died')
eq(TC.flee_outcome(30, 30, False, None)[0], 'failed', 'flee: no helper answer')
eq(TC.flee_outcome(30, 30, False, {'err': 'x'})[0], 'failed', 'flee: the helper refused')

# a bot at its hunt: the experience message is progress, the hunt pick says so
rh = T.Results(1)
hb = T.TesterBot(6, dict(bot), A(), 1, rh, {'rotation': [], 'heal': None})
hb.alive, hb.died = True, False
hb.hunt_since = _time.monotonic() - 1000
_hb_cmds = []


async def _hb_says(command, kind, wait=4.0):
    _hb_cmds.append(command)
    return {'pos': {'x': 1, 'y': 2, 'z': 7}}
hb.helper_says = _hb_says
eq(asyncio.run(hb.do_hunt(None)), False, 'a bot that gained nothing for a window fails its hunt')
ok(any('hunt: no experience' in k for k in rh.d['failures']), 'and the failure says so')
eq(_hb_cmds, ['hunt move'], 'O800: after an empty window the bot asks for another spot of its level, it does not stand there again')
hb.on_text('You gained 120 experience points.')
hb.hunt_since = _time.monotonic() - 1000
eq(asyncio.run(hb.do_hunt(None)), True, 'experience since: the hunt is ok')
hb.hunt_since = _time.monotonic() - 3
eq(asyncio.run(hb.do_hunt(None)), None, 'just arrived: not judged')
hb.on_text('[tester-helper] town {"pos":{"x":1,"y":2,"z":7},"seq":0}')
eq(hb.hunt_since, None, 'the town answer ends the hunt stay')
hb.on_text('[tester-helper] hunt {"pos":{"x":1,"y":2,"z":7},"seq":0}')
ok(hb.hunt_since is not None, 'the hunt answer starts it')

# a flee is judged FLEE_LOOK seconds later; a death in between fails it
rf = T.Results(1)
fb = T.TesterBot(7, dict(bot), A(), 1, rf, {'rotation': [], 'heal': None})
fb.conn, fb.alive, fb.died, fb.cid = C(), True, False, 0
fb.say = lambda text, kind=1: None
fb.health, fb.heal = 20, None
fb.ready = {'heal': 9e9, 'potion': 9e9}
fb.keep_alive(1000.0)
eq(rf.d['behaviours']['flee']['tried'], 1, 'the flee is tried')
ok(fb.flee_check is not None, 'and waits to be judged')
fb.on_text('[tester-helper] town {"pos":{"x":1,"y":2,"z":7},"seq":0}')
fb.health = 25
fb.keep_alive(1000.0 + TC.FLEE_LOOK + 1)
eq(rf.d['behaviours']['flee'].get('ok'), 1, 'a flee that reached the temple alive counts ok (it read 0 before)')
fb.flee_check = (5000.0, 20)
fb.on_death()
eq(rf.d['behaviours']['flee'].get('failed'), 1, 'a death before the look fails the flee')
ok(any(k.startswith('flee: died') for k in rf.d['failures']), 'with its reason')

# the raid in closed test mode (O588): no flight to the temple inside it, the walk steps of a person, the loot, the party's level
class _W:
    async def drain(self):
        pass


class _CW(C):
    def __init__(self):
        super().__init__()
        self.w = _W()


rr = T.Results(1)
ri = T.TesterBot(8, dict(bot, name='Tester Rra'), A(), 1, rr, {'rotation': [], 'heal': None})
ri.conn, ri.alive, ri.died, ri.cid, ri.level = _CW(), True, False, 777, 900
said_r = []
ri.say = lambda text, kind=1: said_r.append(text)
ri.health, ri.heal = 20, None
ri.ready = {'heal': 9e9, 'potion': 9e9}
eq(ri.in_raid, False, 'a bot is not in the raid at first')
ri.in_raid = True
ri.keep_alive(1000.0)
ok('!tester town' not in said_r and ri.flee_check is None, 'inside the raid a bot does not flee to the temple (the engine catches a lethal hit)')
ri.in_raid = False
ri.keep_alive(1000.0)
ok('!tester town' in said_r, 'outside it, the flee at 20 percent is as before')
T.ONLINE.clear()
T.ONLINE[777] = ri
rio = T.CheckIO(ri, {'stop': False})
for step, byte in (((0, -1), 0x65), ((1, 0), 0x66), ((0, 1), 0x67), ((-1, 0), 0x68)):
    eq(asyncio.run(rio.step(*step)), True, 'step %s is sent' % (step,))
    eq(ri.conn.sent[-1], bytes([byte]), 'step %s is the client walk packet %#x' % (step, byte))
for step, byte in (((1, -1), 0x6A), ((1, 1), 0x6B), ((-1, 1), 0x6C), ((-1, -1), 0x6D)):   # O683: a dodge runs off a mark in a line
    eq(asyncio.run(rio.step(*step)), True, 'diagonal step %s is sent' % (step,))
    eq(ri.conn.sent[-1], bytes([byte]), 'diagonal step %s is the client walk packet %#x' % (step, byte))
n_sent = len(ri.conn.sent)
eq(asyncio.run(rio.step(2, 0)), False, 'two tiles in one step is no step of ours')
_before = len(ri.conn.sent)
asyncio.run(rio.chase(False))
eq(ri.conn.sent[-1], b'\xA0\x01\x00\x01\x00', 'O683: chase off keeps the fight mode and the secure mode')
asyncio.run(rio.chase(True))
eq(ri.conn.sent[-1], b'\xA0\x01\x01\x01\x00', 'chase on is the login packet')
eq(asyncio.run(rio.chase_of('Tester Nobody', False)), False, 'a bot that is not in game takes no chase switch')
n_sent = len(ri.conn.sent)
eq(asyncio.run(rio.step_of('Tester Nobody', 1, 0)), False, 'a bot that is not in game takes no step')
eq(len(ri.conn.sent), n_sent, 'and nothing was sent')
ok(ri.walk_until > _time.monotonic(), 'a step marks the walk, so "not possible" is a blocked step and not a failure')
rio.raid_mode(['Tester Rra', 'Tester Nobody'], True)
eq((ri.in_raid, ri.stay), (True, True), 'raid_mode on: no flight, stays out of the walk back to the hunt')
rio.raid_mode(['Tester Rra'], False)
eq((ri.in_raid, ri.stay), (False, False), 'raid_mode off')
ri.kills = [{'k': 3, 'items': [{'n': 1, 'id': 2160}]}]
ri.args.ops = {'lootfilter': 41}
ri.args.backpack_client_id = 0
asyncio.run(rio.loot())
ok(any(m[:2] == b'\x32\x29' for m in ri.conn.sent), 'the loot step takes the items of the last kill through the loot filter window')
T.ONLINE.clear()
_lo, _hi = _PB(31, 'Tester Lo1'), _PB(32, 'Tester Hi1')
_lo.level, _hi.level = 30, 900
_me = _PB(30, 'Tester Me1')
T.ONLINE.update({b.cid: b for b in (_me, _lo, _hi)})
_pio = T.CheckIO.__new__(T.CheckIO)
_pio.bot, _pio.clock = _me, {'stop': False}
_wait2, T.PARTNER_WAIT_S = T.PARTNER_WAIT_S, 0.0
T.PARTY_BUSY.clear()
eq(asyncio.run(_pio.partner(min_level=800)), 'Tester Hi1', 'partner(min_level): a bot of the level, not the first free one')
T.PARTY_BUSY.clear()
eq(asyncio.run(_pio.partner(min_level=1500)), None, 'partner(min_level): nobody of that level, no partner')
T.PARTY_BUSY.clear()
eq(asyncio.run(_pio.partner()), 'Tester Lo1', 'partner(): the old rule, the first free bot')
T.PARTNER_WAIT_S = _wait2
T.ONLINE.clear(); T.PARTY_BUSY.clear()

# O681: partners(n): several bots at once for a party fight, different classes first, all named busy with the leader
_five = []
for _i, (_n, _c, _l) in enumerate((('Tester Pa1', 'Warrior', 1900), ('Tester Pa2', 'Warrior', 1900), ('Tester Pa3', 'Mystic', 1900), ('Tester Pa4', 'Ranger', 1900),
                                    ('Tester Pa5', 'Samurai', 1900), ('Tester Pa6', 'Thief', 1200))):
    _b = _PB(70 + _i, _n)
    _b.cls, _b.level = _c, _l
    _five.append(_b)
T.ONLINE.update({b.cid: b for b in _five})
_lead_io = T.CheckIO.__new__(T.CheckIO)
_lead_io.bot, _lead_io.clock = _five[0], {'stop': False}
_wait3, T.PARTNER_WAIT_S = T.PARTNER_WAIT_S, 0.0
T.PARTY_BUSY.clear()
_got = asyncio.run(_lead_io.partners(4, min_level=1800))
eq(_got, ['Tester Pa3', 'Tester Pa4', 'Tester Pa5', 'Tester Pa2'], 'partners(4): three other classes first, then the second Warrior; the level 1200 bot is not asked')
eq(sorted(T.PARTY_BUSY), ['Tester Pa1', 'Tester Pa2', 'Tester Pa3', 'Tester Pa4', 'Tester Pa5'], 'partners: the leader and the four are named busy')
eq(asyncio.run(_lead_io.partners(4, min_level=1800)), [], 'partners: the leader is busy now: nobody, and no wait to the end of the other call')
T.PARTY_BUSY.clear()
T.PARTY_BUSY.update(('Tester Pa3', 'Tester Pa4'))
eq(asyncio.run(_lead_io.partners(4, min_level=1800)), ['Tester Pa5', 'Tester Pa2'], 'partners: what is free when the wait is over (two of four)')
T.PARTY_BUSY.clear()
_five[2].died = True
eq(asyncio.run(_lead_io.partners(2, min_level=1800)), ['Tester Pa4', 'Tester Pa5'], 'partners: a dead bot is not taken')
T.PARTY_BUSY.clear()
T.PARTNER_WAIT_S = _wait3
_pio2 = T.CheckIO.__new__(T.CheckIO)
_pio2.bot, _pio2.clock = _five[4], {'stop': False}
_five[4].helper = {}
_pio2.set_potions(38648, 38652)
eq(_five[4].helper['info']['potions'], {'health': 38648, 'mana': 38652}, 'set_potions: the potions the heal rule drinks')
_pio2.set_potions(0, 38700)
eq(_five[4].helper['info']['potions'], {'health': 38648, 'mana': 38700}, 'set_potions: a zero keeps the old id')
_five[0].heal_at = (60, 40)
_lead_io.heal_earlier(['Tester Pa1', 'Tester Pa2'], True)
eq((_five[0].heal_at, _five[1].heal_at if hasattr(_five[1], 'heal_at') else None), ((75, 55), (75, 55)), 'heal_earlier: the thresholds go up for the named bots')
_lead_io.heal_earlier(['Tester Pa1', 'Tester Pa2'], False)
eq(_five[0].heal_at, TC.HEAL_AT, 'heal_earlier off: the normal thresholds (O800: 70 / 50)')
# O684: heal first (under 40 % no attack while the heal or the potion is ready), the health of a bot by name, the healer's cast of the heal spell
_hk = T.TesterBot(9, dict(bot), A(), 1, T.Results(1), {'rotation': [hit], 'heal': heal})
_hk.conn, _hk.cid = C(), 0x10000009
_hk.helper['info'] = {'potions': {'health': 266}}
_hsaid = []
_hk.say = lambda text, kind=1: _hsaid.append(text)
_hk.heal_at = (90, 80)
_hk.ready['heal'] = 10 ** 9   # the heal spell is on cooldown
_hk.read(b'\x8c' + struct.pack('<I', _hk.cid) + b'\x2d')   # 45 %
_hk.keep_alive(100.0)
eq(_hsaid, ['exori x'], 'heal first off: the heal on cooldown, the attack goes while the potion is drunk')
_hk.heal_first = 40
_hk.ready['potion'] = 0
_hsaid.clear()
_hk.keep_alive(100.5)
eq(_hsaid, [], 'heal first on: under 40 % with the potion ready, no attack this beat')
eq(len(_hk.conn.sent), 2, 'and the potion is drunk')
_hk.ready.pop('exori x', None)
_hk.ready.pop('attack', None)
_hk.keep_alive(100.7)
eq(_hsaid, ['exori x'], 'the potion on cooldown (1.1 s) and the heal on cooldown: the attack goes')
_pio3 = T.CheckIO.__new__(T.CheckIO)
_pio3.bot, _pio3.clock = _five[0], {'stop': False}
T.ONLINE.clear()
T.ONLINE.update({b.cid: b for b in _five})
for _b in _five:
    _b.died, _b.alive, _b.health, _b.health_at, _b.heal, _b.ready, _b.pending, _b.results = False, True, 100, None, None, {}, {}, T.Results(1)
_five[1].health, _five[1].health_at = 55, 1.0
eq(_pio3.health_of(_five[1].name), 55, 'health_of: the health a bot saw of itself')
eq(_pio3.health_of(_five[2].name), None, 'health_of: none seen yet')
eq(_pio3.health_of('Tester Nobody'), None, 'health_of: no such bot')
_five[3].heal = dict(heal)
_five[3].conn, _five[3].say = C(), (lambda text, kind=1: _hsaid.append('five3:' + text))
_five[3].conn.w = type('W', (), {'drain': staticmethod(lambda: asyncio.sleep(0))})()
_hsaid.clear()
eq(asyncio.run(_pio3.heal_spell_of(_five[3].name)), True, 'heal_spell_of: the heal spell is cast')
eq(_hsaid, ['five3:exura x'], 'with its words')
eq(asyncio.run(_pio3.heal_spell_of(_five[3].name)), False, 'heal_spell_of: on cooldown, nothing')
eq(asyncio.run(_pio3.heal_spell_of(_five[4].name)) if _five[4].heal is None else False, False, 'heal_spell_of: a bot with no heal spell casts none')
_pio3.heal_earlier([_five[3].name], True, 90, 80, 40)
eq((_five[3].heal_at, _five[3].heal_first), ((90, 80), 40), 'heal_earlier: the third number is the heal-first percent')
_pio3.heal_earlier([_five[3].name], False)
eq((_five[3].heal_at, _five[3].heal_first), (TC.HEAL_AT, 0), 'heal_earlier off: both back')
T.ONLINE.clear(); T.PARTY_BUSY.clear()

# the proof table and the diff against the previous run
cov = {'bank': {'tried': 5, 'ok': 4, 'errors': 0, 'real': 2, 'ans': 2, 'help': 0, 'failed': 0, 'refused': 0},
       'rift': {'tried': 3, 'ok': 3, 'errors': 0, 'real': 0, 'ans': 0, 'help': 3, 'failed': 0, 'refused': 0},
       'charms': {'tried': 4, 'ok': 4, 'errors': 0, 'real': 0, 'ans': 4, 'help': 0, 'failed': 0, 'refused': 0},
       'daily': {'tried': 2, 'ok': 1, 'errors': 0, 'real': 0, 'ans': 0, 'help': 0, 'failed': 1, 'refused': 0}}
empty_log = {'errors': {}, 'warnings': {}, 'anomalies': [], 'events': [], 'first': {}}
run1 = {'logins': 100, 'deaths': 40, 'relogs': 2, 'reconnects': 0, 'coverage': cov, 'failures': {'depot: no locker': 5},
        'behaviours': {'hunt': {'tried': 500, 'ok': 400, 'failed': 50, 'expected': 50}},
        'effects': [{'effect': 'daily_claim_sets_day', 'step': 'calim', 'why': 'TakenReward is 0', 'bot': 'Tester Abc'}],
        'keep': {'sold_units': 9, 'sold_gold': 700, 'sell_visits': 3, 'equipped': 2, 'dropped': 1}}
rep1 = TC.build_report(run1, empty_log)
ok('== Proof by system' in rep1 and 'bank' in rep1.split('== Proof by system')[1], 'the proof table lists the systems reached')
ok('(4 systems reached: 1 with REAL proof, 1 with ANS only, 1 with HELP only)' in rep1, 'with the summary')
ok('== Effects that did not hold (1' in rep1 and 'FAIL daily_claim_sets_day calim' in rep1, 'failed effects are listed as FAIL')
ok('== Bag keeping (sold 9 items for 700 gold in 3 visits, equipped 2, dropped 1' in rep1, 'the bag keeping line')
eq(TC.report_diff('', rep1), [], 'no previous report: no diff section')
ok('Against the previous run' not in rep1, 'and none in the report')
back = TC.read_report(rep1)
eq(back['proof']['bank'], (2, 2, 0, 0), 'a report reads back: proof')
eq(back['behaviours']['hunt'], (500, 400, 50, 50), 'a report reads back: behaviours')
eq(back['failures']['depot: no locker'], 5, 'a report reads back: failures')
eq(back['head']['deaths'], 40, 'a report reads back: the head line')
cov2 = json.loads(json.dumps(cov))
cov2['bank']['real'] = 0
cov2['daily']['real'] = 3
cov2['daily']['failed'] = 0
cov2['charms']['failed'] = 2
run2 = dict(run1, deaths=10, coverage=cov2, failures={'shop: no window': 7}, effects=[],
            behaviours={'hunt': {'tried': 500, 'ok': 100, 'failed': 350, 'expected': 50}})
rep2 = TC.build_report(run2, empty_log, rep1, ' of 20261115-100000')
ok('== Against the previous run of 20261115-100000 (' in rep2, 'the diff names the previous run')
for want in ('deaths 40 -> 10', 'bank: REAL proof lost (was 2)', 'daily: REAL proof now (3)', 'charms: failed effects 0 -> 2',
             'new failure: 7x shop: no window', 'failure gone: depot: no locker', 'behaviour hunt ok 400 -> 100, failed 50 -> 350'):
    ok(want in rep2, 'the diff says %r' % want)
ok(rep2.index('Against the previous run') < rep2.index('== Server log: errors'), 'the diff comes first, after the header')
rep3 = TC.build_report(run1, empty_log, rep1, ' of x')
ok('nothing moved' in rep3, 'the same run twice: nothing moved')
# the previous report file: the newest one older than this run
_d = tempfile.mkdtemp()
os.makedirs(os.path.join(_d, 'runs'))
for st_, txt in (('20261101-000000', 'old'), ('20261110-000000', 'newer'), ('20261120-000000', 'later')):
    with open(os.path.join(_d, 'runs', 'run-%s-report.txt' % st_), 'w') as f_:
        f_.write(txt)
eq(T.previous_report(_d, '/x/runs/run-20261115-120000.log'), ('newer', ' of 20261110-000000'), 'the newest report older than the run')
eq(T.previous_report(_d, '/x/runs/run-20261101-000000.log'), ('', ''), 'no older report: none')
shutil.rmtree(_d)

# ---------------------------------------------------------------- keeping the drops (O584 item 2)
eq(TC.classify('Sold 3x item 5 for 1,200 gold.'), ('sold', (3, 1200)), 'the Loot Buyer sale text')
eq(TC.classify('Sold item 5 for 40 gold.'), ('sold', (1, 40)), 'a single copy')
eq(TC.move_packet((0xFFFF, 0x40, 2), 0x1234, 2, (0xFFFF, 1, 0), 1),
   b'\x78' + struct.pack('<HHB', 0xFFFF, 0x40, 2) + struct.pack('<HB', 0x1234, 2) + struct.pack('<HHB', 0xFFFF, 1, 0) + b'\x01',
   'the move packet: from the backpack slot to the equipment slot')
eq(len(TC.move_packet((1, 2, 3), 4, 5, (6, 7, 8), 300)), 1 + 5 + 3 + 5 + 1, 'the move packet is 15 bytes')
eq(TC.move_packet((1, 2, 3), 4, 5, (6, 7, 8), 300)[-1], 255, 'a count is one byte')
eq(TC.sale_packet(2400, 0, 100), b'\x7b' + struct.pack('<HBBB', 2400, 0, 100, 1), 'the sale packet')
eq(TC.use_packet((0xFFFF, 3, 0), 1988), b'\x82' + struct.pack('<HHB', 0xFFFF, 3, 0) + struct.pack('<HBB', 1988, 0, 0), 'the use packet')
rep0 = {'used': 16, 'size': 20, 'sell': 2, 'better': 3, 'junk': [5, 9, 11, 12, 13],
        'rows': [{'i': 3, 'id': 3001, 'cid': 13001, 'n': 1, 'k': 'sell', 's': 1, 'sc': 90},
                 {'i': 5, 'id': 3003, 'cid': 13003, 'n': 4, 'k': 'junk'}, {'i': 9, 'id': 3004, 'cid': 13004, 'n': 1, 'k': 'junk'},
                 {'i': 11, 'id': 3005, 'cid': 13005, 'n': 1, 'k': 'junk'}, {'i': 12, 'id': 3006, 'cid': 13006, 'n': 1, 'k': 'junk'}]}
pl = TC.keep_plan(rep0)
eq((pl['equip']['id'], pl['sell']), (3001, True), 'plan: a better piece to wear, a full bag to sell')
eq(TC.keep_plan(rep0, refused={3001})['equip'], None, 'plan: a refused piece is not tried again')
eq(TC.keep_plan(dict(rep0, used=5))['sell'], False, 'plan: an empty bag and two things to sell: no trip')
eq(TC.keep_plan(dict(rep0, used=5), room_fails=1)['sell'], True, 'plan: pickups with no room: sell')
eq(TC.keep_plan(dict(rep0, sell=0))['sell'], False, 'plan: nothing the Loot Buyer buys: no trip')
eq([r['i'] for r in TC.drop_rows(rep0)], [5, 9, 11, 12], 'drop: the junk rows (at most MAX_DROPS)')
eq(len(TC.drop_rows({'rows': [{'i': i} for i in range(20)], 'junk': list(range(20))})), TC.MAX_DROPS, 'drop: at most MAX_DROPS')
_sc = TC.sale_counts({'rows': [{'cid': 13003, 'n': 100}, {'cid': 13003, 'n': 150}, {'cid': 13004, 'n': 1}]},
                     [{'id': 13003, 'sub': 0, 'sell': 5}, {'id': 13004, 'sub': 0, 'sell': 9}, {'id': 13005, 'sub': 0, 'sell': 2},
                      {'id': 13006, 'sub': 0, 'sell': 0}])
eq([(i['id'], n) for i, n in _sc], [(13003, 3), (13004, 1), (13005, 1)], 'O802: sales: 250 held is three packets, a listed kind at least one')
eq(len(TC.sale_counts(None, [{'id': i, 'sub': 0, 'sell': 1} for i in range(60)])), TC.SELL_ITEMS, 'O802: at most SELL_ITEMS kinds')
eq(TC.drop_rows({'rows': [], 'junk': [4]}), [], 'drop: a junk index with no row')

class KC:
    def __init__(self):
        self.out = []

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)


# a bot keeps its bag: scripted reports, real packets
rk = T.Results(1)
kb = T.TesterBot(8, dict(bot), A(), 1, rk, {'rotation': [], 'heal': None})
kb.conn, kb.cid, kb.alive, kb.died = KC(), 0x10000008, True, False
kb.say = lambda text, kind=1: None
jam = {'used': 19, 'size': 20, 'sell': 0, 'better': 3, 'junk': [5], 'pos': {'x': 10, 'y': 20, 'z': 7}, 'bagClientId': 1988,
       'rows': [{'i': 3, 'id': 3001, 'cid': 13001, 'n': 1, 'k': 'sell', 's': 1, 'sc': 90},
                {'i': 5, 'id': 3003, 'cid': 13003, 'n': 4, 'k': 'junk'}]}
calm = {'used': 17, 'size': 20, 'sell': 0, 'better': None, 'junk': [], 'pos': jam['pos'], 'bagClientId': 1988, 'rows': []}
script = [jam, jam, calm]  # first look, after the wear (the piece is gone but one junk is left), after the drop
said_k = []


async def _says_k(command, kind, wait=4.0):
    said_k.append(command)
    if command.startswith('bag'):
        return script.pop(0) if script else calm
    return {'pos': {}}
kb.helper_says = _says_k
_sleep = asyncio.sleep


async def _fast(_s, *a, **k):
    return None
asyncio.sleep = _fast
try:
    jam['rows'][0]['i'] = 3
    after_wear = dict(jam, rows=[jam['rows'][1]], better=None)
    script[:] = [jam, after_wear, after_wear, calm]  # look, check of the wear, look after it, look after the drop
    eq(asyncio.run(kb.do_keep(None)), True, 'a keep round ends ok')
finally:
    asyncio.sleep = _sleep
sent_k = kb.conn.out
moves = [b for b in sent_k if b[:1] == b'\x78']
eq(moves[0], TC.move_packet((0xFFFF, 0x40, 3), 13001, 3, (0xFFFF, 1, 0), 1), 'the better piece is moved to its equipment slot')
eq(moves[1], TC.move_packet((0xFFFF, 0x40, 5), 13003, 5, (10, 20, 7), 4), 'the junk is moved to the floor of the own tile')
eq(sent_k[:17], TC.open_bag_messages(sent_k[16][-4] | sent_k[16][-3] << 8),
   'the backpack is opened first (close every container id, then the use packet, O832, O983)')
eq([m[:1] for m in sent_k[:17]], [b'\x87'] * 16 + [b'\x82'], 'one opcode a message: the engine reads no second one (O1134)')
eq((rk.d['keep'].get('equipped'), rk.d['keep'].get('dropped')), (1, 1), 'counted: one worn, one dropped')
ok(not any(c.startswith('bag wipe') for c in said_k), 'the helper did not wipe')
# a piece the server will not let it wear: remembered
rk2 = T.Results(1)
kc = T.TesterBot(9, dict(bot), A(), 1, rk2, {'rotation': [], 'heal': None})
kc.conn, kc.cid, kc.alive, kc.died = KC(), 0x10000009, True, False
kc.say = lambda text, kind=1: None
same = dict(jam, junk=[])
script2 = [same, same]


async def _says_c(command, kind, wait=4.0):
    return script2.pop(0) if script2 else same
kc.helper_says = _says_c
asyncio.sleep = _fast
try:
    asyncio.run(kc.do_keep(None))
finally:
    asyncio.sleep = _sleep
ok(3001 in kc.equip_refused and rk2.d['keep'].get('equip_refused') == 1, 'a piece still in its slot after the move is refused, and remembered')
# a bag jammed with what cannot go: three rounds, then the helper wipes it, as a counted failure
rk3 = T.Results(1)
kd = T.TesterBot(10, dict(bot), A(), 1, rk3, {'rotation': [], 'heal': None})
kd.conn, kd.cid, kd.alive, kd.died = KC(), 0x1000000a, True, False
kd.say = lambda text, kind=1: None
stuck = {'used': 19, 'size': 20, 'sell': 0, 'better': None, 'junk': [], 'pos': jam['pos'], 'bagClientId': 1988, 'rows': []}
cmds = []


async def _says_d(command, kind, wait=4.0):
    cmds.append(command)
    return stuck
kd.helper_says = _says_d
asyncio.sleep = _fast
try:
    for _ in range(3):
        asyncio.run(kd.do_keep(None))
finally:
    asyncio.sleep = _sleep
ok('bag wipe' in cmds and rk3.d['keep'].get('wiped') == 1, 'a bag jammed three rounds in a row is wiped by the helper')
ok(any(k.startswith('keep: the bag stayed jammed') for k in rk3.d['failures']), 'and the wipe is a counted failure')
# a calm bag does not touch anything
rk4 = T.Results(1)
ke = T.TesterBot(11, dict(bot), A(), 1, rk4, {'rotation': [], 'heal': None})
ke.conn, ke.cid, ke.alive, ke.died = KC(), 0x1000000b, True, False
ke.say = lambda text, kind=1: None


async def _says_e(command, kind, wait=4.0):
    return calm
ke.helper_says = _says_e
asyncio.sleep = _fast
try:
    asyncio.run(ke.do_keep(None))
finally:
    asyncio.sleep = _sleep
eq([b for b in ke.conn.out if b[:1] in (b'\x78', b'\x7b')], [], 'a calm bag: no move, no sale')
ok('keep' in TC.BEHAVIOURS, 'keep is a behaviour of the scheduler')

# the use-with packet and the check io's open_bag / use_with (O584 item 3)
eq(TC.use_with_packet((0xFFFF, 0x40, 1), 500, 1, (0xFFFF, 0x40, 2), 600, 2),
   b'\x83' + struct.pack('<HHB', 0xFFFF, 0x40, 1) + struct.pack('<HB', 500, 1) + struct.pack('<HHB', 0xFFFF, 0x40, 2) + struct.pack('<HB', 600, 2),
   'the use-with packet: item, then target')
rio = T.Results(1)
ib = T.TesterBot(12, dict(bot), A(), 1, rio, {'rotation': [], 'heal': None})
ib.conn, ib.cid, ib.alive, ib.died = KC(), 0x1000000c, True, False
cio = T.CheckIO(ib, {'stop': False, 'until': 1e12})
asyncio.run(cio.open_bag(1988))
asyncio.run(cio.use_with(0, 111, 1, 222))
eq(ib.conn.out[:17], [bytes([0x87, c]) for c in range(16)] + [TC.use_packet((0xFFFF, 3, 0), 1988)],
   'open_bag closes every container id, then uses the backpack slot (O832: a second use closed an open backpack; O983: open under id 1 or 2 too)')
eq(TC.close_container_packet(0), b'\x87\x00', 'close container 0')
eq(ib.conn.out[17][:1], b'\x83', 'use_with sends the use-with packet')
asyncio.run(cio.open_bag(0))
eq(len(ib.conn.out), 18, 'no client id: nothing sent')
# O592: an item used by its client id as a hotkey does (the rift key of the walked rift)
ok(asyncio.run(cio.use_item(20155)) is True, 'use_item: sent')
eq(ib.conn.out[18], TC.use_packet((0xFFFF, 0, 0), 20155), 'use_item: the hotkey packet (position 0xFFFF, slot 0)')
ok(asyncio.run(cio.use_item(0)) is False and len(ib.conn.out) == 19, 'use_item: no client id, nothing sent')

# ---------------------------------------------------------------- closed test mode (O582)
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--closed']).closed, True, '--closed is a flag of run')
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k']).closed, False, 'closed mode is off by default')
with tempfile.TemporaryDirectory() as _d:
    os.makedirs(os.path.join(_d, 'data'))
    _a = T.Args()
    _a.server_dir, _a.state = _d, os.path.join(_d, 'state')
    _entries = [{'player_id': 100 + i, 'name': 'Tester Aa%s' % c} for i, c in enumerate('bcdefg')]
    _ran, _real_sql, _real_rows = [], T.sql, T.rows
    T.sql = lambda statements, db=None: _ran.append(list(statements)) or ''
    T.rows = lambda out: [['guilds'], ['chaos_market_orders'], ['chaos_arena_matches'], ['chaos_arena_match_players']]
    try:
        try:
            T.closed_start(_a, _entries, {})
            ok(False, 'the switch off: the run is refused')
        except SystemExit as e:
            ok('closed test mode is off' in str(e.code), 'the switch off: the run is refused')
        eq(_ran, [], 'nothing was written with the switch off')
        with open(os.path.join(_d, 'data', 'chaos_testers_closed'), 'w') as f:
            f.write('on\n')
        _st = {}
        with contextlib.redirect_stdout(io.StringIO()):
            T.closed_start(_a, _entries, _st)
        ok(_a.closed_plan['guilds'] and len(_a.closed_plan['guilds']) == 2, 'with the switch on: two tester guilds are planned')
        _flat = '\n'.join('\n'.join(x) for x in _ran)
        ok('INSERT INTO `guilds`' in _flat and 'DELETE FROM `guilds`' in _flat, 'old leftovers go, then the guilds are made')
        ok(_flat.index('DELETE FROM `guilds`') < _flat.index('INSERT INTO `guilds`'), 'in that order')
        ok(_st['closed']['guilds'] == ['Tester Guild Alfa', 'Tester Guild Bravo'], 'the state remembers the guilds')
        _ran.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            T.closed_finish(_a, _entries)
        ok(any('DELETE FROM `chaos_market_orders`' in s for batch in _ran for s in batch), 'the end of a run removes the tester book')
        T.sql = lambda statements, db=None: (_ for _ in ()).throw(SystemExit('database: gone'))
        with contextlib.redirect_stdout(io.StringIO()) as _out:
            T.closed_finish(_a, _entries)
        ok('testers cleanup --yes' in _out.getvalue(), 'a failed clean-up says what removes it')
    finally:
        T.sql, T.rows = _real_sql, _real_rows
# the cleanup statements of closed mode come before the players go
_cs = T.cleanup_statements([('chaos_arena_ratings', 'player_id')], {5}, {7})
ok(_cs[0].startswith('DELETE FROM `chaos_arena_ratings`'), 'the generic cleanup is keyed by the ids (arena ratings)')
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
ok('stmts = closed_clean(players) + cleanup_statements(' in _src, 'cleanup removes the closed-mode rows first')

# ---------------------------------------------------------------- O589: the bot walks to a place by the engine path
class _WConn:
    def __init__(self):
        self.out = []

        class _Drain:
            async def drain(self):
                return None
        self.w = _Drain()

    def send(self, b):
        self.out.append(b)


def _walker(answers):
    """a TesterBot whose helper answers `path ...` from a list (None = no answer) and `enter ...` with a teleport"""
    b = T.TesterBot.__new__(T.TesterBot)
    b.conn, b.alive, b.died, b.helper, b.walk_until = _WConn(), True, False, {}, 0.0
    b.cmds, queue = [], list(answers)

    async def says(command, kind, wait=4.0):
        b.cmds.append(command)
        if command.startswith('path '):
            ans = queue.pop(0) if queue else None
            if ans is not None:
                b.helper['path'] = ans
            return ans
        ans = {'kind': 'x', 'pos': {'x': 1, 'y': 1, 'z': 7}}
        b.helper['enter'] = ans
        return ans
    b.helper_says = says
    return b


async def _no_sleep(*a, **k):
    return None
_real_sleep = asyncio.sleep
asyncio.sleep = _no_sleep
try:
    _clock = {'stop': False}
    _b = _walker([{'path': [1, 1, 2], 'dist': 3}, {'here': True, 'dist': 1}])
    eq(asyncio.run(_b.walk_to('depot', _clock)), 'foot', 'walk: asked again until the answer says it is there')
    eq(_b.conn.out, [bytes([0x66]), bytes([0x66]), bytes([0x67])], 'walk: the steps of the path as walk packets (east, east, south)')
    eq(asyncio.run(_walker([{'here': True}]).walk_to('depot', _clock)), 'foot', 'walk: already there')
    eq(asyncio.run(_walker([{'err': 'no path'}]).walk_to('depot', _clock)), 'no path', 'walk: the helper\'s reason')
    eq(asyncio.run(_walker([None]).walk_to('depot', _clock)), 'no answer', 'walk: no answer')
    eq(asyncio.run(_walker([{'path': [], 'dist': 5}]).walk_to('depot', _clock)), 'an empty path', 'walk: an empty path')
    eq(asyncio.run(_walker([{'path': [1], 'dist': 9}] * 5).walk_to('depot', _clock)), 'blocked', 'walk: the steps bring it no nearer: blocked')
    eq(asyncio.run(_walker([{'path': [1], 'dist': 50 - i} for i in range(20)]).walk_to('depot', _clock)), 'far',
       'walk: still on the way after the rounds')
    eq(asyncio.run(_walker([{'path': [1], 'dist': 9}]).walk_to('depot', {'stop': True})), 'gone', 'walk: the run is over')
    # O840 follow-up (helper v58): `path toward` to another floor: the walk to the stair, the step onto it, asked again on the new floor
    _stair = {'pos': {'x': 1, 'y': 1, 'z': 8}, 'path': [1], 'floor': -1, 'via': {'how': 'step', 'x': 3, 'y': 1, 'z': 8, 'last': 1}}
    _b = _walker([_stair, {'pos': {'x': 3, 'y': 1, 'z': 7}, 'here': True, 'dist': 0}])
    eq(asyncio.run(_b.walk_to('toward 3 1 7', _clock)), 'foot', 'walk: another floor: the stair taken, there on the new floor')
    eq(_b.conn.out, [bytes([0x66]), bytes([0x66])], 'walk: the path to the stair and the step onto it (east, east)')
    eq(asyncio.run(_walker([_stair, _stair, _stair]).walk_to('toward 3 1 7', _clock)), 'a floor change did not move it',
       'walk: a stair that leaves it on its floor twice: the walk ends there')
    _leg = {'pos': {'x': 1, 'y': 1, 'z': 7}, 'path': [1], 'dist': 40, 'via': {'x': 15, 'y': 1, 'z': 7}}
    eq(asyncio.run(_walker([_leg, {'here': True}]).walk_to('toward 41 1 7', _clock)), 'foot', 'walk: a leg\'s end tile is no floor change')
    _flat = [{'pos': {'x': 1, 'y': 1, 'z': 8}, 'path': [1], 'floor': -1, 'flat': 9}] * 5
    eq(asyncio.run(_walker(_flat).walk_to('toward 10 1 7', _clock)), 'blocked', 'walk: legs on another floor that bring it no nearer: blocked')
    # walk_to_place: on foot, no teleport; else the teleport with its reason
    _b = _walker([{'here': True}])
    ok(asyncio.run(_b.walk_to_place('depot', _clock)), 'place: done')
    eq(_b.helper['enter'], {'walked': True, 'kind': 'depot'}, 'place: a walked arrival is recorded as walked')
    ok(not any(c.startswith('enter ') for c in _b.cmds), 'place: no teleport on foot')
    _b = _walker([{'err': 'no path'}])
    ok(asyncio.run(_b.walk_to_place('npc Archivist Odrenna', _clock)), 'place: done by the fallback')
    eq(_b.cmds, ['path npc Archivist Odrenna', 'enter npc Archivist Odrenna'], 'place: the path first, then the teleport')
    eq(_b.helper['enter'].get('fallback'), 'enter npc Archivist Odrenna: no path', 'place: the teleport answer names its reason')
    ok(not _b.helper['enter'].get('walked'), 'place: not recorded as walked')
    eq(_b.helper.get('walk'), {'fallback': 'enter npc Archivist Odrenna: no path'}, 'place: the walk outcome is kept for a later step (the rift key, O592)')
    _b = _walker([{'here': True}])
    asyncio.run(_b.walk_to_place('temple', _clock))
    eq(_b.helper.get('walk'), {'foot': True}, 'place: a walked arrival is kept as walked too')
    _b = _walker([None])
    asyncio.run(_b.walk_to_place('boss', _clock))
    eq(_b.helper['enter'].get('fallback'), 'enter boss: no answer', 'place: no answer to the path asks for the teleport too')
    ok(not asyncio.run(_walker([{'path': [1], 'dist': 9}]).walk_to_place('boss', {'stop': True})), 'place: a stopped run does nothing more')
finally:
    asyncio.sleep = _real_sleep

# ---------------------------------------------------------------- O655: modal windows, the buy packet, the text lines a check reads
eq(TC.buy_packet(2405, 0, 1), b'\x7a' + struct.pack('<HBBBB', 2405, 0, 1, 0, 0), 'the buy packet')
eq(TC.buy_packet(2405, 0, 500)[4], 100, 'the buy amount is at most 100')
eq(TC.modal_answer_packet(7101, 1, 0), b'\xf9' + struct.pack('<IBB', 7101, 1, 0), 'the modal answer packet: window, button, choice')
eq(TC.modal_answer_packet(7170, 2, 255)[-1], 255, 'no choice is 255')


def modal_bytes(wid, title, message, buttons, choices, escape, enter):
    out = b'\xfa' + struct.pack('<I', wid) + LT.string(title) + LT.string(message) + bytes([len(buttons)])
    for bid, text in buttons:
        out += LT.string(text) + bytes([bid])
    out += bytes([len(choices)])
    for cid, text in choices:
        out += LT.string(text) + bytes([cid])
    return out + bytes([escape, enter, 0])


win = modal_bytes(7170, 'Tales', 'Pick one', [(1, 'Read'), (2, 'Close')], [(1, 'The Hollow Road'), (2, 'Ash')], 2, 1)
got = T.parse_modal(b'\x10\x20' + win + b'\x30', T.MODAL_IDS)
eq(len(got), 1, 'a modal window of a known id is found in the middle of a message')
eq((got[0]['id'], got[0]['title'], got[0]['message']), (7170, 'Tales', 'Pick one'), 'its id, title and text')
eq(got[0]['buttons'], [(1, 'Read'), (2, 'Close')], 'the buttons: id and text')
eq(got[0]['choices'], [(1, 'The Hollow Road'), (2, 'Ash')], 'the choices: id and text')
eq((got[0]['escape'], got[0]['enter']), (2, 1), 'the escape and the enter button')
eq(T.parse_modal(win, (7171,)), [], 'another id is not looked for')
eq(T.parse_modal(win[:-9], T.MODAL_IDS), [], 'a window cut short is no window')
two = modal_bytes(7101, 'Trial', 'x', [(1, 'Enter'), (2, 'Not yet')], [], 2, 1) + modal_bytes(7102, 'Choice', 'y', [(1, 'Choose')], [(1, 'A'), (2, 'B')], 1, 1)
eq([w['id'] for w in T.parse_modal(two, T.MODAL_IDS)], [7101, 7102], 'two windows of one message')
ok(7101 in T.MODAL_IDS and 7102 in T.MODAL_IDS and 7125 in T.MODAL_IDS and 7170 in T.MODAL_IDS and 7171 in T.MODAL_IDS and 7110 not in T.MODAL_IDS,
   'the ids: the Oracle trial, choice and confirm windows (7111-7149), the tales')

# the bot keeps the windows and the text lines for the checks
mb = T.TesterBot(0, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None, 'all': [{'words': 'exura', 'level': 1}]})
mb.read(win)
eq([w['id'] for w in mb.modals], [7170], 'the bot keeps the window the server opened')
n0 = mb.recent_n
for i in range(70):
    mb.on_text('line %d' % i)
eq((len(mb.recent), mb.recent[-1], mb.recent_n - n0), (60, 'line 69', 70), 'the last 60 text lines, and how many came in all')
eq(mb.all_spells, [{'words': 'exura', 'level': 1}], 'the spells of the class for the support check')
eq(T.TesterBot(1, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None}).all_spells, [], 'a bot made without the list has none')
eq([s['words'] for s in T.class_spells([{'words': 'a', 'name': 'a', 'group': 'support', 'level': 5, 'needlearn': False, 'params': False, 'vocations': {'Knight'}},
                                       {'words': 'b', 'name': 'b', 'group': 'support', 'level': 5, 'needlearn': False, 'params': False, 'vocations': {'Mystic'}},
                                       {'words': 'c', 'name': 'c', 'group': 'support', 'level': 500, 'needlearn': False, 'params': False, 'vocations': set()}],
                                      {}, 'Knight', 60)['all']], ['a'], 'class_spells: `all` holds the class\'s spells at the level (a spell of every vocation too)')

# ---------------------------------------------------------------- O657: a tool used on a thing of the map, the mount button
class _RB:
    """the part of a TesterBot the two IO calls use: the socket, the text lines, the state"""
    def __init__(self):
        self.conn, self.alive, self.died = _WConn(), True, False
        self.recent, self.recent_n = [], 0


_rb = _RB()
_rio = T.CheckIO(_rb, {'stop': False})
asyncio.sleep = _no_sleep
try:
    _texts = asyncio.run(_rio.use_item_with(5908, {'x': 100, 'y': 101, 'z': 7}, 2300, 2, 0.1))
    eq(_rb.conn.out[-1], TC.use_with_packet((0xFFFF, 0, 0), 5908, 0, (100, 101, 7), 2300, 2), 'a tool on the map: the use-with packet from the hotkey place')
    eq(_rb.conn.out[-1][:1], b'\x83', 'the use-with packet is 0x83')
    eq(_texts, [], 'no text line, no answer')
    eq(asyncio.run(_rio.use_item_with(0, {'x': 1, 'y': 1, 'z': 7}, 1, 0)), [], 'no tool, nothing is sent')
    eq(len(_rb.conn.out), 1, 'nothing was sent for it')
    eq(asyncio.run(_rio.use_item_with(5908, None, 1, 0)), [], 'no target place, nothing is sent')
    asyncio.run(_rio.toggle_mount(True, 0.1))
    eq(_rb.conn.out[-1], b'\xD4\x01', 'the mount button: mount')
    asyncio.run(_rio.toggle_mount(False, 0.1))
    eq(_rb.conn.out[-1], b'\xD4\x00', 'the mount button: dismount')
    _rb.alive = False
    eq(asyncio.run(_rio.toggle_mount(True, 0.1)), [], 'a bot that is gone sends nothing')
    eq(len(_rb.conn.out), 3, 'nothing more was sent')
finally:
    asyncio.sleep = _real_sleep

# ---------------------------------------------------------------- O671: another bot's hands (the stranger of the loot test)
class _OB:
    """a bot in game as the loot check sees the other one: a name, a socket, the text lines, the helper"""
    def __init__(self, name, cid):
        self.name, self.cid = name, cid
        self.conn, self.alive, self.died = _WConn(), True, False
        self.recent, self.recent_n = [], 0
        self.said = []

    async def helper_says(self, command, kind, wait=4.0):
        self.said.append((command, kind))
        return {'ok': command}


_ob_a, _ob_b = _OB('Tester Own', 7001), _OB('Tester Str', 7002)
_ob_io = T.CheckIO(_ob_a, {'stop': False})
T.ONLINE[7001], T.ONLINE[7002] = _ob_a, _ob_b
asyncio.sleep = _no_sleep
try:
    eq(asyncio.run(_ob_io.helper_of('Tester Str', 'explode join Tester Own', 'explode')), {'ok': 'explode join Tester Own'}, 'helper_of: the helper of the other bot answers')
    eq(_ob_b.said, [('explode join Tester Own', 'explode')], 'helper_of: it is the other bot that says it')
    eq(_ob_a.said, [], 'helper_of: not this one')
    eq(asyncio.run(_ob_io.helper_of('Tester Nobody', 'info', 'info')), None, 'helper_of: a bot that is not in game answers nothing')
    asyncio.run(_ob_io.open_bag_of('Tester Str', 2854))
    eq(_ob_b.conn.out[-17:], TC.open_bag_messages(2854), 'open_bag_of: the other bot opens its backpack as container 0')
    eq(len(_ob_a.conn.out), 0, 'open_bag_of: nothing is sent by this bot')
    lines = asyncio.run(_ob_io.drag_of('Tester Str', (800, 801, 7), 3043, 1, count=100, wait=0.2))
    eq(_ob_b.conn.out[-1], TC.move_packet((800, 801, 7), 3043, 1, (0xFFFF, 0x40, 0), 100), 'drag_of: the move item packet from the tile onto the first backpack slot')
    eq(lines, [], 'drag_of: no text line, no answer')
    _ob_b.recent, _ob_b.recent_n = ['That loot belongs to someone else for 42 more seconds.'], 1
    # the refusal arrives while the packet is being sent: the lines of the wait are the ones that came after it
    _real_drag_sleep = asyncio.sleep

    async def _arrive(seconds):
        _ob_b.recent = _ob_b.recent + ['That loot belongs to someone else for 42 more seconds.']
        _ob_b.recent_n += 1
    asyncio.sleep = _arrive
    lines = asyncio.run(_ob_io.drag_of('Tester Str', (1, 2, 7), 5, 1, wait=5.0, until_text='belongs to someone else'))
    eq(lines, ['That loot belongs to someone else for 42 more seconds.'], 'drag_of: the lines that came after the drag, and the wait ends at the text asked for')
    asyncio.sleep = _no_sleep
    eq(asyncio.run(_ob_io.drag_of('Tester Nobody', (1, 2, 7), 5, 1)), None, 'drag_of: a bot that is not in game sends nothing')
    T.PARTY_BUSY.update(('Tester Own', 'Tester Str'))
    ok('Tester Own' in T.PARTY_BUSY and 'Tester Str' in T.PARTY_BUSY, 'release_partner: both names are busy after partner()')
    _ob_io.release_partner('Tester Own', 'Tester Str')
    ok('Tester Own' not in T.PARTY_BUSY and 'Tester Str' not in T.PARTY_BUSY, 'release_partner: both names are free again')
finally:
    asyncio.sleep = _real_sleep
    T.ONLINE.pop(7001, None)
    T.ONLINE.pop(7002, None)

# ---------------------------------------------------------------- O658: the retreat's reads and heals, --no-gear
_r8 = T.Results(1)
_hb = T.TesterBot(13, dict(bot), A(), 1, _r8, {'rotation': [], 'heal': {'words': 'exura', 'group': 2, 'cooldown': 1000, 'groupcooldown': 1000}})
_hb.conn, _hb.cid, _hb.alive, _hb.died = KC(), 0x1000000d, True, False
_said = []
_hb.say = lambda text, kind=1: _said.append(text)
_hio = T.CheckIO(_hb, {'stop': False})
eq(_hio.health, None, 'health: none seen yet is None, not a full bar')
_hb.health, _hb.health_at = 22, _time.monotonic()
eq(_hio.health, 22, "health: the bot's own, in percent")
eq(asyncio.run(_hio.heal_now()), 'spell', 'heal_now: the heal spell first, whatever the health threshold of the rule')
eq(_said, ['exura'], 'heal_now: the words are said')
eq(asyncio.run(_hio.heal_now()), None, 'heal_now: the spell is on cooldown and there is no potion id: nothing')
_hb.helper['info'] = {'potions': {'health': 2160}}
eq(asyncio.run(_hio.heal_now()), 'potion', 'heal_now: then the stock health potion, the packet of the heal rule')
eq(_hb.conn.out[-1], b'\x84' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HB', 2160, 0) + struct.pack('<I', 0x1000000d),
   'heal_now: use on its own creature')
eq(asyncio.run(_hio.heal_now()), None, 'heal_now: both on cooldown')
ok(_hb.pending.get('heal_spell') and _hb.pending.get('potion'), 'heal_now: the bot counts the heal and the potion as the heal rule does')
_hb.alive = False
eq(asyncio.run(_hio.heal_now()), None, 'heal_now: a bot that is gone does nothing')
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks']).no_gear, False, 'the gear-up is on by default')
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks', '--no-gear']).no_gear, True, '--no-gear is a flag of run')
ok(T.TX.CheckRun('Tester Aaa', 'Warrior', 100).gear is True, 'a CheckRun gears up by default')

# ---------------------------------------------------------------- O981 b: --boss NAME, the boss of boss_copy_walk by name
_pb = T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks', '--only', 'boss_copy_walk', '--boss', 'caelith'])
eq((_pb.boss, T.TX.BOSS_ASK[0]), ('caelith', 'caelith'), '--boss: the name reaches boss_copy_walk')
eq(T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks']).boss, '', '--boss: none by default')
eq(T.TX.BOSS_ASK[0], None, '--boss: no name, the highest key boss of the level')
try:
    T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks', '--boss', 'cael;ith'])
    ok(False, '--boss: a name with another sign is refused')
except SystemExit as e:
    ok('--boss' in str(e), '--boss: a name with another sign is refused')
T.TX.set_boss(None)

# ---------------------------------------------------------------- O660: the checks run from the temple, a dead bot rests
class A660:
    host = '10.0.0.1'
    ops = {'lootfilter': 238}
    after_login = ''
    on_answer = None
    checks = True
    closed = False
    journey = False
    keystones = False


_b660 = T.TesterBot(14, dict(bot), A660(), 1, T.Results(1), {'rotation': [], 'heal': None})
ok(_b660.checks_stay(), 'a checks run keeps the bot in town while checks are left')
_b660.checks_done = True
ok(not _b660.checks_stay(), 'no checks left: the bot hunts again')
_b660.checks_done = False
A660.closed, A660.checks = True, False
ok(_b660.checks_stay(), 'a closed-only run is a checks run too')
A660.journey = True
ok(not _b660.checks_stay(), 'a journey is its own run: it walks, the checks do not hold the bot')
A660.journey, A660.keystones = False, True
ok(not _b660.checks_stay(), 'the keystone round keeps its own place first')
_b660.keytest_done = True
ok(_b660.checks_stay(), 'after the keystone round the checks hold the bot in town')
A660.worldwalk = True
ok(not _b660.checks_stay(), 'run 50917783128: a --closed world walk is no checks run (no `!tester town` at the login)')
A660.worldwalk = False
A660.closed, A660.checks, A660.keystones = False, True, False

_real_sleep660 = asyncio.sleep
_ticks660 = []


async def _fake_sleep660(seconds, *a, **k):
    _ticks660.append(seconds)
    _b660.back_at = None   # the rest is over after the first wait
    await _real_sleep660(0)

asyncio.sleep = _fake_sleep660
try:
    _b660.alive, _b660.died = True, False
    _b660.back_at = _time.monotonic() + 100
    asyncio.run(_b660.check_rest())
    eq(_ticks660, [1.0], 'a dead bot waits in the temple until its rest is over')
    _ticks660.clear()
    _b660.back_at = None
    asyncio.run(_b660.check_rest())
    eq(_ticks660, [], 'no rest: no wait')
    _b660.back_at = _time.monotonic() + 100
    _b660.died = True
    asyncio.run(_b660.check_rest())
    eq(_ticks660, [], 'a bot that died again does not wait here: the next login does')
finally:
    asyncio.sleep = _real_sleep660

# a request that follows another of the same window within the server's rate limit is dropped unanswered: the bot waits like a person
_b661 = T.TesterBot(15, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_b661.conn, _b661.cid, _b661.alive, _b661.died = KC(), 0x1000000e, True, False
_b661.args.ops = {'gamble': 240, 'hideout': 192}
_io661 = T.KeyIO(_b661, {'stop': False})
_slept661 = []
_real_sleep661 = asyncio.sleep


async def _fake_sleep661(seconds, *a, **k):
    _slept661.append(round(seconds, 2))
    await _real_sleep661(0)

asyncio.sleep = _fake_sleep661
try:
    asyncio.run(_io661.request('gamble', 'open', {}, [], 1.0))
    eq(_slept661, [], 'the first request of a window goes at once')
    asyncio.run(_io661.request('gamble', 'buy', {}, [], 1.0))
    ok(len(_slept661) == 1 and 0.0 < _slept661[0] <= T.REQUEST_GAP, 'the next request of the same window waits for the gap: %s' % _slept661)
    _slept661.clear()
    asyncio.run(_io661.request('hideout', 'open', {}, [], 1.0))
    eq(_slept661, [], 'another window is not held back')
    ok(T.REQUEST_GAP > 0.30, 'the gap is above the 300 ms rate limit of the Gambler')
finally:
    asyncio.sleep = _real_sleep661

# ---------------------------------------------------------------- the fight a person plays (O663): attack with the heal on cooldown, the mana potion, the mana read from the stats packet
_stats663 = b'\x00\x01' + b'\xa0' + struct.pack('<IIII', 150, 200, 12345, 40000) + struct.pack('<Q', 999) + struct.pack('<H', 30) + b'\x32' + bytes(10) \
    + struct.pack('<II', 70, 90) + bytes(20)
eq(TC.parse_stats(_stats663), (70, 90), 'the mana and the max mana of the stats packet (cast_relay.py op_stats layout)')
eq(TC.parse_stats(b'\xa0\x01\x02'), None, 'a short or foreign 0xA0 byte is not a stats packet')
eq(TC.parse_stats(b'\xa0' + struct.pack('<IIII', 300, 200, 1, 2) + bytes(40)), None, 'health above its maximum: not a stats packet')
eq(TC.hold_attack(35, {'words': 'x'}, True), True, 'under 50 % with the heal ready: the beat is the heal')
eq(TC.hold_attack(35, {'words': 'x'}, False), False, 'under 50 % with the heal on cooldown: the attack goes (two spell groups)')
eq(TC.hold_attack(35, None, True), False, 'no heal spell: the attack goes')
eq(TC.hold_attack(80, {'words': 'x'}, True), False, 'over 50 %: the attack')
# O684: under the heal-first percent (a pinnacle fight: 40) a bot casts no attack while its heal went this beat or its potion is ready
eq(TC.heal_first_hold(35, 40, {'words': 'x'}, True, False), True, 'heal first: under 40 % the heal went this beat, no attack')
eq(TC.heal_first_hold(35, 40, {'words': 'x'}, False, True), True, 'heal first: the heal on cooldown but the potion ready, no attack')
eq(TC.heal_first_hold(35, 40, {'words': 'x'}, False, False), False, 'heal first: both on cooldown, the attack goes')
eq(TC.heal_first_hold(45, 40, {'words': 'x'}, True, True), False, 'heal first: over 40 %, the attack')
eq(TC.heal_first_hold(35, 0, {'words': 'x'}, True, True), False, 'heal first: the rule is off outside a pinnacle fight')
eq(TC.heal_first_hold(None, 40, {'words': 'x'}, True, True), False, 'heal first: no health seen, no rule')
eq(TC.heal_first_hold(35, 40, None, True, False), False, 'heal first: no heal spell and no potion, the attack goes')
eq(TC.mana_potion_due(100, 30, 100), True, 'under 40 % mana: the potion')
eq(TC.mana_potion_due(100, 40, 100), False, 'at 40 % mana: not yet')
eq(TC.mana_potion_due(30, 10, 100), False, 'the health needs the potion first')
eq(TC.mana_potion_due(100, None, None), False, 'mana unknown: no mana rule (the old behaviour)')
_hit663 = {'words': 'exori big', 'group': 'attack', 'cooldown': 2000, 'groupcooldown': 2000, 'mana': 500}
_cheap663 = {'words': 'exori small', 'group': 'attack', 'cooldown': 2000, 'groupcooldown': 2000, 'mana': 20}
eq(LT.next_spell([_hit663, _cheap663], {}, 10.0, mana=100)['words'], 'exori small', 'a spell the mana cannot pay is left for a cheaper one')
eq(LT.next_spell([_hit663, _cheap663], {}, 10.0)['words'], 'exori big', 'mana unknown: the first ready spell as before')
_r663 = T.Results(1)
_k663 = T.TesterBot(16, dict(bot), A(), 1, _r663, {'rotation': [_hit663, _cheap663], 'heal': heal})
_k663.conn, _k663.cid = C(), 0x10000010
_k663.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
_said663 = []
_k663.say = lambda text, kind=1: _said663.append(text)
_k663.read(b'\x8c' + struct.pack('<I', _k663.cid) + b'\x2a')   # 42 % (O802: over FLEE_AT 40)
_k663.keep_alive(200.0)
eq(_said663, ['exura x'], 'under 50 %, the heal ready: the heal, no attack this beat')
_k663.read(b'\x8c' + struct.pack('<I', _k663.cid) + b'\x2d')   # 45 %: the heal is on cooldown for a second, the potion too
_k663.keep_alive(200.3)
eq(_said663[-1], 'exori big', 'the heal on cooldown at 45 %: the attack goes (before O663 the bot never attacked under 50 %)')
_k663.read(b'\x8c' + struct.pack('<I', _k663.cid) + b'\x64')
_k663.read(_stats663)   # 70 of 90 mana: 77 %
_k663.keep_alive(205.0)
eq(len(_k663.conn.sent), 1, 'mana at 77 %: no mana potion (the one packet is the health potion of the 30 % beat)')
_k663.mana, _k663.mana_max = 20, 100
_k663.ready.pop('potion', None)
_sent663 = len(_k663.conn.sent)
_k663.keep_alive(210.0)
eq(len(_k663.conn.sent), _sent663 + 1, 'mana at 20 %, health full: a mana potion')
eq(struct.unpack('<H', _k663.conn.sent[-1][6:8])[0], 268, 'it is the mana potion of the helper info')
_k663.ready.pop('potion', None)
_k663.mana, _k663.mana_max = 20, 100
_said663.clear()
_k663.ready.clear()
_k663.keep_alive(220.0)
eq(_said663[-1], 'exori small', 'with 20 mana the spell of 500 is left and the cheap one is cast')

# ---------------------------------------------------------------- the Auto setup rotation (O663): the bots cast the preset a player with Auto setup casts
def _sp663(words, name, level=1, group='attack', needlearn=False, cooldown=2000, mana=10):
    return {'words': words, 'name': name, 'group': group, 'level': level, 'needlearn': needlearn, 'params': False, 'cooldown': cooldown,
            'groupcooldown': 2000, 'mana': mana, 'needtarget': False, 'vocations': set()}


_spells663 = [_sp663('a', 'Area Slam', 20), _sp663('b', 'Single Cut', 8), _sp663('c', 'Big One', 300), _sp663('d', 'Learned Only', 100, needlearn=True),
              _sp663('e', 'Extra Jab', 10), _sp663('f', 'Rage Cry', 5, group='support'), _sp663('g', 'Ultimate', 1200, needlearn=True)]
_names663 = {1: 'Area Slam', 2: 'Single Cut', 3: 'Big One', 4: 'Learned Only', 5: 'Extra Jab', 6: 'Rage Cry', 7: 'Ultimate'}
_by_name663 = {s['name']: s for s in _spells663}
_base663 = [dict(_spells663[5], group='support'), dict(_spells663[0], t5=5.0), dict(_spells663[1], t5=1.0), dict(_spells663[4], t5=1.0)]
_row663 = {'presets': [{'level': 8, 'spells': [2]}, {'level': 20, 'spells': [1, 2]}, {'level': 300, 'spells': [3, 4, 1, 2]}], 'extras': [5], 'ultimate': 7}
_got663 = TC.preset_rotation(_row663, 20, _names663, _by_name663, _base663)
eq([s['name'] for s in _got663], ['Rage Cry', 'Area Slam', 'Single Cut', 'Extra Jab'], 'level 20: the support spell stays in front, the preset in its order, the extras last')
_got663 = TC.preset_rotation(_row663, 400, _names663, _by_name663, _base663)
eq([s['name'] for s in _got663], ['Rage Cry', 'Big One', 'Area Slam', 'Single Cut', 'Extra Jab'], 'level 400: a spell that must be learned (the quest spell, the ultimate under its level) is left out')
eq([s['name'] for s in TC.preset_rotation(_row663, 8, _names663, _by_name663, _base663)], ['Rage Cry', 'Single Cut'], 'level 8: the first preset (the extra of level 10 is not open yet)')
eq(TC.preset_rotation(_row663, 5, _names663, _by_name663, _base663), _base663, 'under the first preset: the old rotation')
eq(TC.preset_rotation(None, 400, _names663, _by_name663, _base663), _base663, 'a class with no row: the old rotation')
eq(TC.preset_rotation({'presets': [{'level': 1, 'spells': [99]}]}, 400, _names663, _by_name663, _base663), _base663, 'no spell of the preset on the server: the old rotation')
eq(_got663[2]['t5'], 5.0, 'a spell the old rotation held keeps its fields')
_cs663 = T.class_spells(_spells663, {}, 'Warrior', 400, ({'Warrior': _row663}, _names663))
eq([s['name'] for s in _cs663['rotation']][:3], ['Big One', 'Area Slam', 'Single Cut'], 'class_spells casts the preset when it has the table')
_cs663 = T.class_spells(_spells663, {}, 'Warrior', 400)
eq('Learned Only' in [s['name'] for s in _cs663['rotation']], False, 'class_spells without the table: the old rotation (a quest spell is left out as before)')

# ---------------------------------------------------------------- the rotation the helper builds and the cadence (O665)
# a Deadeye of level 574: the preset of level 500 holds a quest spell (Moonshard Rain, id 149) the bot has not learned
_sp665 = [_sp663('p', 'Area Big', 400), _sp663('q', 'Single Hit', 100), _sp663('r', 'Quest Spell', 500, needlearn=True), _sp663('s', 'Old Area', 200),
          _sp663('t', 'Old Single', 50), _sp663('u', 'Filler', 8), _sp663('v', 'Extra Jab', 10), _sp663('w', 'Ultimate', 1200, needlearn=True),
          _sp663('x', 'Rage Cry', 5, group='support')]
_names665 = {1: 'Area Big', 2: 'Single Hit', 3: 'Quest Spell', 4: 'Old Area', 5: 'Old Single', 6: 'Filler', 7: 'Extra Jab', 8: 'Ultimate', 9: 'Rage Cry'}
_by665 = {s['name']: s for s in _sp665}
_base665 = [dict(_sp665[8], group='support'), dict(_sp665[1], t5=1.0)]
_row665 = {'presets': [{'level': 8, 'spells': [6]}, {'level': 50, 'spells': [5, 6]}, {'level': 200, 'spells': [4, 5, 6]}, {'level': 300, 'spells': [2, 4, 5, 6]},
                       {'level': 500, 'spells': [3, 1, 2, 4, 6]}, {'level': 1000, 'spells': [3, 1, 2, 4, 5]}], 'extras': [7], 'ultimate': 8}
_area665 = {1: True, 4: True}
_got665 = TC.helper_rotation(_row665, 574, _names665, _by665, _base665, _area665)
eq([s['name'] for s in _got665], ['Rage Cry', 'Area Big', 'Old Area', 'Single Hit', 'Filler', 'Old Single'],
   'level 574: the quest spell is left out and the five are topped up from the earlier presets (newest first), the area spells first')
eq(len([s for s in _got665 if s['group'] == 'attack']), 5, 'five attack spells, as the button writes them')
_got665 = TC.helper_rotation(_row665, 1200, _names665, _by665, _base665, _area665)
eq([s['name'] for s in _got665][:2], ['Rage Cry', 'Area Big'], 'the ultimate that must be learned is left out')
_row665b = dict(_row665, presets=[{'level': 8, 'spells': [6]}, {'level': 50, 'spells': [5, 6]}])
_got665 = TC.helper_rotation(_row665b, 60, _names665, _by665, _base665, {})
eq([s['name'] for s in _got665], ['Rage Cry', 'Old Single', 'Filler', 'Extra Jab'], 'a short preset: the extras come last, only while there are fewer than five')
_row665c = dict(_row665b, ultimate=1, presets=[{'level': 8, 'spells': [6]}, {'level': 50, 'spells': [5, 6]}])
_got665 = TC.helper_rotation(_row665c, 450, _names665, _by665, _base665, {})
eq([s['name'] for s in _got665][1], 'Area Big', 'the class ultimate comes first when it can be cast (it takes no slot)')
eq(TC.helper_rotation(None, 574, _names665, _by665, _base665, _area665), _base665, 'a class with no row: the old rotation')
eq(TC.helper_rotation(_row665, 5, _names665, _by665, _base665, _area665), _base665, 'under the first preset: the old rotation')
eq(TC.helper_rotation({'presets': [{'level': 1, 'spells': [99]}]}, 574, _names665, _by665, _base665, {}), _base665, 'no spell of the preset on the server: the old rotation')
_data665 = tempfile.mkdtemp()
_file665 = os.path.join(_data665, 'autorotation_data.lua')
with open(_file665, 'w') as _f665:
    _f665.write('ChaosAutoRotationData = {\n  classes = {\n  },\n  spells = {\n    [2] = { name = "Gorehook", words = "kah sang hrak", cooldown = 12000, groupCooldown = 2000, '
                'secondaryGroup = "", secondaryCooldown = 0, cast = 0, area = false, chi = false },\n    [225] = { name = "Colossus Fall", words = "kah gal vas tyr", cooldown = 10000, '
                'groupCooldown = 2000, secondaryGroup = "", secondaryCooldown = 0, cast = 1000, area = true, chi = false },\n  }\n}\n')
eq(TC.load_area(_file665), {225: True}, 'load_area: the area spells of the data file')
eq(TC.load_area(os.path.join(_data665, 'nothing.lua')), {}, 'load_area: no file, no area spells')
shutil.rmtree(_data665)
_cs665 = T.class_spells(_sp665, {}, 'Warrior', 574, ({'Warrior': _row665}, _names665, _area665))
eq([s['name'] for s in _cs665['rotation']][:3], ['Area Big', 'Old Area', 'Single Hit'], 'class_spells with the area table builds the rotation of the button')
# state.json keeps the level of the setup (800 to 2000), the character has lost and won levels since: the rotation is rebuilt for the real level
_args665 = A()
_args665.rotation_ctx = (_sp665, {}, {7: 'Deadeye'}, ({'Deadeye': _row665}, _names665, _area665))
_entry665 = dict(bot, level=1200, vocation=7, **{'class': 'Deadeye'})
_r665 = T.TesterBot(19, _entry665, _args665, 1, T.Results(1), T.class_spells(_sp665, {}, 'Deadeye', 1200, ({'Deadeye': _row665}, _names665, _area665)))
eq([s['name'] for s in _r665.rotation if s['group'] == 'attack'], ['Area Big', 'Old Area', 'Single Hit', 'Old Single', 'Filler'],
   'the bot of the setup level 1200 starts with the rotation of the preset of level 1000 (the quest spell topped up from the earlier preset)')
eq(_r665.refresh_rotation(), False, 'the level is the one the rotation was built for: nothing changes')
_r665.on_text('[tester-helper] info {"cid":777,"level":300}')
eq(_r665.level, 300, 'the helper answer carries the level the character has now')
eq([s['name'] for s in _r665.rotation if s['group'] == 'attack'], ['Old Area', 'Single Hit', 'Old Single', 'Filler', 'Extra Jab'],
   'the rotation is the one of level 300 (Area Big needs level 400; the extras fill the fifth slot)')
eq(_r665.rotation_level, 300, 'and it is remembered')
_r665.on_text('[tester-helper] info {"cid":777,"level":300}')
eq(_r665.rotation_level, 300, 'a second answer of the same level rebuilds nothing')
eq(T.TesterBot(20, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None}).refresh_rotation(), False, 'no context (a mocked run): the rotation is left as it is')
# O685: an ascension in the run makes the bot the class it became (the helper's info carries the vocation id): its class, rotation and heal are the new class's
_args685 = A()
_args685.rotation_ctx = (_sp665, {}, {1: 'Mystic', 10: 'Illusionist'}, ({'Mystic': _row665}, _names665, _area665))
_r685 = T.TesterBot(21, dict(bot, level=1900, vocation=1, **{'class': 'Mystic'}), _args685, 1, T.Results(1), T.class_spells(_sp665, {}, 'Mystic', 1900, ({'Mystic': _row665}, _names665, _area665)))
eq((_r685.cls, _r685.vocation), ('Mystic', 1), 'O685: the bot starts as the Mystic of the state file')
eq(_r685.follow_vocation(1), False, 'the same vocation: nothing changes')
eq(_r685.follow_vocation(None), False, 'no vocation in the answer: nothing changes')
eq(_r685.follow_vocation(True), False, 'a boolean is no vocation id')
eq(_r685.follow_vocation(99), False, 'a vocation the run does not know: nothing changes')
_r685.on_text('[tester-helper] info {"cid":778,"level":1900,"voc":10}')
eq((_r685.cls, _r685.vocation), ('Illusionist', 10), 'O685: the info answer made the bot an Illusionist')
eq(_r685.rotation_level, 1900, 'and its rotation was built again for the new class')
# a healer class casts its heal spells by their words: the cooldown of the spell and of its group are the spell's
_mend = {'name': 'Mirror Mend', 'words': 'saen spek', 'group': 'healing', 'level': 60, 'cooldown': 2000, 'groupcooldown': 1000, 'needlearn': False, 'params': True}
_lucid = {'name': 'Lucid Reverie', 'words': 'reth vas spek', 'group': 'healing', 'level': 120, 'cooldown': 20000, 'groupcooldown': 1000, 'needlearn': False, 'params': False}
_h685 = T.TesterBot(22, dict(bot, level=1900), A(), 1, T.Results(1), {'rotation': [], 'heal': None, 'all': [_mend, _lucid]})
_h685.conn, _h685.cid, _h685.alive = C(), 0x10000016, True
_h685.conn.w = type('W', (), {'drain': staticmethod(lambda: asyncio.sleep(0))})()
_said685 = []
_h685.say = lambda text, kind=1: _said685.append(text)
T.ONLINE.clear()
T.ONLINE[_h685.cid] = _h685
_io685 = T.CheckIO.__new__(T.CheckIO)
_io685.bot, _io685.clock = _h685, {'stop': False}
eq(asyncio.run(_io685.cast_words_of(_h685.name, 'saen spek')), True, 'cast_words_of: Mirror Mend is cast by its words')
eq(_said685, ['saen spek'], 'with its words, no name')
eq(asyncio.run(_io685.cast_words_of(_h685.name, 'saen spek')), False, 'on cooldown (and the group): nothing')
eq(asyncio.run(_io685.cast_words_of(_h685.name, 'reth vas spek')), False, 'the group cooldown of the first cast holds the second')
_h685.ready.clear()
eq(asyncio.run(_io685.cast_words_of(_h685.name, 'reth vas spek')), True, 'Lucid Reverie when the group is ready')
eq(asyncio.run(_io685.cast_words_of(_h685.name, 'nothing here')), False, 'a spell the class does not list: nothing')
eq(asyncio.run(_io685.cast_words_of('Tester Nobody', 'saen spek')), False, 'a bot that is not in game: nothing')
T.ONLINE.clear()

# the cadence: an attack goes off when its group is ready (2.0 s + a hair), not on a 0.25 s grid
ok(abs(TC.beat_delay(100.0, {'attack': 100.1}) - 0.1) < 1e-9, 'the attack group is ready in 0.1 s: the guard wakes up then')
eq(TC.beat_delay(100.0, {'attack': 101.5}), TC.BEAT_MAX, 'the attack group is far off: the usual beat')
eq(TC.beat_delay(100.0, {}), TC.BEAT_MAX, 'no cast yet: the usual beat')
eq(TC.beat_delay(100.0, {'attack': 99.0}), TC.BEAT_MAX, 'the group is ready already (nothing to cast: no mana): the usual beat')
eq(TC.beat_delay(100.0, {'attack': 100.001}), TC.BEAT_MIN, 'never a busy loop')
_k665 = T.TesterBot(17, dict(bot), A(), 1, T.Results(1), {'rotation': [dict(_hit663, cooldown=9000), _cheap663], 'heal': None})
_k665.conn, _k665.cid = C(), 0x10000011
_said665 = []
_k665.say = lambda text, kind=1: _said665.append(text)
_k665.keep_alive(300.0)
eq(_said665, ['exori big'], 'the first attack of the rotation')
ok(abs(_k665.ready['attack'] - 302.03) < 1e-9, 'the attack group is ready 2.0 s + %.2f s later (it was 2.1 s before O665)' % TC.CAST_SLOP)
_k665.keep_alive(301.5)
eq(_said665, ['exori big'], 'nothing is cast inside the group cooldown')
_k665.keep_alive(302.04)
eq(_said665[-1], 'exori small', 'the next attack the moment the group allows it')
# the cast bar: a wandering bot does not step off its own cast-time spell
eq(TC.cast_bar('{"action":"start","data":{"ms":1000,"id":225,"s":10,"n":"Colossus Fall"}}'), ('start', 1000), 'the start message of the own cast bar')
eq(TC.cast_bar('{"data":{"n":"Doomtide","ms":1500,"id":152,"s":3},"action":"start"}'), ('start', 1500), 'the keys come in any order')
eq(TC.cast_bar('{"action":"end","data":{"r":"done","s":10}}'), ('end', 0), 'the end message')
eq(TC.cast_bar('{"data":{"ms":1500,"c":268435462,"n":"Primordial Squall"},"action":"other"}'), None, 'the cast of another player in view is not the bot\'s')
eq(TC.cast_bar('{"data":{"r":"done","c":268435462},"action":"otherEnd"}'), None, 'nor is the end of his')
eq(TC.cast_bar('{"action":"play","data":"heal_1.ogg"}'), None, 'a sound message')
eq(TC.cast_bar('You moved: the spell is interrupted.'), None, 'a plain text')
eq(TC.cast_bar('{"broken'), None, 'a broken line')
_w665 = T.TesterBot(18, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_w665.conn, _w665.cid = C(), 0x10000012
_w665.alive = True
eq(_w665.casting(_time.monotonic()), False, 'no cast on the bar at the start')
_w665.on_text('{"action":"start","data":{"ms":1500,"id":152,"s":3,"n":"Doomtide"}}')
eq(_w665.casting(_time.monotonic()), True, 'the bar is up')
_w665.on_text('{"action":"end","data":{"r":"done","s":3}}')
eq(_w665.casting(_time.monotonic()), False, 'the bar ended: the bot may walk')
_w665.on_text('{"action":"start","data":{"ms":1500,"id":152,"s":3,"n":"Doomtide"}}')
_walks665 = []
async def _wander665():
    _walks665.append(1)
    return True
_w665.wander_near = _wander665   # O800: the wander walks the helper's path (`path near`), tested below
_slept665 = []
_real_sleep665 = asyncio.sleep


async def _fake_sleep665(seconds, *a, **k):
    _slept665.append(round(seconds, 2))
    if len(_slept665) == 3:
        _w665.on_text('{"action":"end","data":{"r":"done","s":3}}')   # the cast ends while the bot waits
    await _real_sleep665(0)

asyncio.sleep = _fake_sleep665
try:
    asyncio.run(_w665.do_wander({}))
finally:
    asyncio.sleep = _real_sleep665
eq(_slept665, [0.1, 0.1, 0.1], 'a wandering bot waits (0.1 s a look) while its cast-time spell runs')
eq(len(_walks665), 1, 'and then takes its steps')
_walks665.clear()
_slept665.clear()
asyncio.run(_w665.do_wander({}))
eq((len(_walks665), _slept665), (1, []), 'no cast: no wait')

# ---------------------------------------------------------------- O678 the effects and items of the map around a loot burst
import struct as _st678
import types as _ty678


def _pos678(x, y, z):
    return _st678.pack('<HHB', x, y, z)


_box678 = (990, 991, 1010, 1009, 7)
_magic678 = b'\x83' + _pos678(1000, 1000, 7) + _st678.pack('<H', 3)
_dist678 = b'\x85' + _pos678(1000, 1000, 7) + _pos678(1002, 999, 7) + bytes([6])
_add678 = b'\x6a' + _pos678(1002, 999, 7) + bytes([1]) + _st678.pack('<H', 3043)
_upd678 = b'\x6b' + _pos678(1001, 1001, 7) + bytes([2]) + _st678.pack('<H', 3031)
_noise678 = b'\x00\x83' + _pos678(1000, 1000, 6) + _st678.pack('<H', 3) + b'\x6a' + _pos678(5, 5, 7) + bytes([1]) + _st678.pack('<H', 3043)
eq(TC.scan_world(_magic678, _box678), [('magic', (1000, 1000, 7), 3)], 'scan_world: a magic effect on a tile of the box')
eq(TC.scan_world(_dist678, _box678), [('distance', (1000, 1000, 7), ((1002, 999, 7), 6))], 'scan_world: a distance effect, from and to')
eq(TC.scan_world(_add678 + _upd678, _box678), [('item', (1002, 999, 7), 3043), ('item', (1001, 1001, 7), 3031)], 'scan_world: an add and an update of a tile thing')
eq(TC.scan_world(_noise678, _box678), [], 'scan_world: another floor or a tile outside the box is no packet of the burst')
eq(TC.scan_world(b'\x83' + _pos678(1000, 1000, 7), _box678), [], 'scan_world: a packet cut short is not read')
eq(TC.scan_world(b'\x4d' + _magic678[1:3], _box678), [], 'scan_world: a lead byte alone')
# O832: the effect is a u16 on the wire (src-patch 0060). Effect 3331 (0x0D03) has the low byte of the poff: never read as effect 3
eq(TC.scan_world(b'\x83' + _pos678(1000, 1000, 7) + _st678.pack('<H', 3331), _box678), [('magic', (1000, 1000, 7), 3331)], 'scan_world: a two byte effect id read whole (O832)')
_tap678 = TC.WorldTap(_box678)
_tap678.feed(5.0, _noise678 + _magic678)
_tap678.feed(5.2, _dist678)
eq(_tap678.events, [(5.0, 'magic', (1000, 1000, 7), 3), (5.2, 'distance', (1000, 1000, 7), ((1002, 999, 7), 6))], 'WorldTap: the events with the time of their message')


class _TB678(_OB):
    def __init__(self, name, cid):
        _OB.__init__(self, name, cid)
        self.tap, self.msgs = None, []


_tb_a, _tb_b = _TB678('Tester Own', 7101), _TB678('Tester Str', 7102)
_tb_io = T.CheckIO(_tb_a, {'stop': False})
T.ONLINE[7101], T.ONLINE[7102] = _tb_a, _tb_b
eq(_tb_io.tap_of('Tester Str', _box678), [], 'tap_of: a tap starts on another bot')
ok(_tb_b.tap is not None and _tb_a.tap is None, 'tap_of: only the bot asked reads the map')
_tb_b.tap.feed(1.0, _magic678)
eq(_tb_io.tap_of('Tester Str'), [(1.0, 'magic', (1000, 1000, 7), 3)], 'tap_of: stopping returns the events')
eq((_tb_b.tap, _tb_io.tap_of('Tester Str')), (None, None), 'tap_of: stopped, nothing more to return')
eq(_tb_io.tap_of('Tester Nobody', _box678), None, 'tap_of: a bot that is not in game')
_tb_a.msgs = [(1.0, 'groundLoot', 'explode', {'k': 1}), (2.0, 'groundLoot', 'tiles', {'t': []}), (3.0, 'groundLoot', 'explode', {'k': 2}),
              (3.5, 'lootfilter', 'beam', {'k': 3})]
eq(_tb_io.msgs_of('Tester Own', 'groundLoot', 'explode', 1.5), [(3.0, {'k': 2})], 'msgs_of: the messages of one window and action after a time')
eq(_tb_io.msgs_of('Tester Own', 'lootfilter', 'beam', 0), [(3.5, {'k': 3})], 'msgs_of: the beam of the loot filter')
eq(_tb_io.msgs_of('Tester Nobody', 'groundLoot', 'explode', 0), [], 'msgs_of: a bot that is not in game')

_fake678 = _ty678.SimpleNamespace(args=_ty678.SimpleNamespace(ops={'groundLoot': 230, 'lootfilter': 238}), chunks={}, kills=[], waiters=[], msgs=[])
T.TesterBot.on_extended(_fake678, 230, '{"action":"explode","data":{"o":[1,2,3],"f":[]}}')
T.TesterBot.on_extended(_fake678, 238, '{"action":"beam","data":{"k":1,"i":[]}}')
T.TesterBot.on_extended(_fake678, 99, '{"action":"x","data":{}}')
eq([(n, a) for _, n, a, _d in _fake678.msgs], [('groundLoot', 'explode'), ('lootfilter', 'beam')], 'on_extended keeps the messages of the loot windows, no other')
eq(_fake678.msgs[0][3], {'o': [1, 2, 3], 'f': []}, 'on_extended: the data of the message')

# ---------------------------------------------------------------- O689: the video run (testers.py --video): no hunt, no free activity, the killer in the death line
eq(TC.death_facts([], None, 0), 'no damage line seen', 'death_facts: a death with no damage line says so')
eq(TC.death_facts(['You lose 812 hitpoints due to an attack by a Dragon.', 'You lose 100 hitpoints due to an attack by a Dragon.',
                   'You lose 40 hitpoints due to an attack by a Dragon Hatchling.'], ('hunt', 10.0), 25.0),
   'killed by a Dragon 912, a Dragon Hatchling 40 (3 last hit(s)); last helper move hunt 15 s before', 'death_facts: attackers by damage, the last helper move')
ok('last lines: You are dead.' in TC.death_facts(['You are dead.'], None, 0), 'death_facts: a death line of the server is kept')
_vx = T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks', '--closed', '--only', 'pinnacle_party', '--video', '--prep-minutes', '90'])
ok(_vx.video and _vx.prep_minutes == 90, '--video and --prep-minutes parse')
eq((T.TX.PINNACLE_VIDEO['on'], T.TX.PINNACLE_VIDEO['prep_s']), (True, 5400.0), '--video switches the checks module into the video run')
for _bad in (['--checks', '--closed', '--video'], ['--checks', '--only', 'pinnacle_party', '--video'], ['--video']):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            T.parse(['run', '--server-dir', '/x', '--key-file', '/k'] + _bad)
        eq(0, 1, '--video needs --checks --closed --only pinnacle_party: ' + ' '.join(_bad))
    except SystemExit:
        eq(1, 1, 'refused')
T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--checks'])
eq(T.TX.PINNACLE_VIDEO['on'], False, 'a run with no --video switches it off again')


class AVideo:
    host = '10.0.0.1'
    ops = {'lootfilter': 238}
    after_login = ''
    on_answer = None
    checks = True
    closed = True
    journey = False
    keystones = False
    video = True
    only = 'pinnacle_party'


_bv = T.TesterBot(15, dict(bot), AVideo(), 1, T.Results(1), {'rotation': [], 'heal': None})
ok(_bv.video(), 'the bot reads the video flag')
ok(not T.TesterBot(16, dict(bot), A660(), 1, T.Results(1), {'rotation': [], 'heal': None}).video(), 'a plain checks run is no video run')
_said = []
_bv.say = lambda text, kind=1: _said.append(text)
_bv.stay, _bv.back_at, _bv.checks_done = False, _time.monotonic() - 1, True
_bv.alive, _bv.died, _bv.health = True, False, 100
_bv.keep_alive(_time.monotonic())
ok('!tester hunt' not in _said, 'video: the rest after a death never ends at the hunt (keep_alive)')
_bv.back_at = _time.monotonic() - 1
_bv.stay = False
A660.closed = False
_bn = T.TesterBot(17, dict(bot), A660(), 1, T.Results(1), {'rotation': [], 'heal': None})
_bn.say = lambda text, kind=1: _said.append(text)
_bn.stay, _bn.back_at, _bn.alive, _bn.died, _bn.health = False, _time.monotonic() - 1, True, False, 100
_bn.keep_alive(_time.monotonic())
ok('!tester hunt' in _said, 'a normal run: the rest ends at the hunt, as before')

_helper_calls = []


async def _fake_says(command, kind, wait=4.0):
    _helper_calls.append(command)
    _bv.helper[kind] = {}
    return {}

_bv.helper_says = _fake_says
_real_sleep689 = asyncio.sleep


async def _fast_sleep689(seconds, *a, **k):
    await _real_sleep689(0)

asyncio.sleep = _fast_sleep689
try:
    _bv.helper.pop('town', None)
    ok(asyncio.run(_bv.do_hold(None)), 'do_hold is a behaviour that succeeds')
finally:
    asyncio.sleep = _real_sleep689
eq(_helper_calls, ['town'], 'do_hold: the temple, nothing else (no hunt, no errand)')
ok(_bv.stay and _bv.back_at is None, 'do_hold keeps the bot in the temple')
ok(hasattr(T.TesterBot, 'do_hold'), 'the free loop of a finished run is a behaviour')

# the picking: a finished checks run in a video run asks for `hold`, never one of the free activities
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
_pick = _src[_src.index("name, why, score = None, None, None"):_src.index("self.last = name\n                self.results.behaviour(name, 'tried')")]
ok("elif self.video():" in _pick and "name = 'hold'" in _pick, 'act(): a video run that has no check left holds, the scheduler is not asked for anything else')
ok(_pick.index("'checks'") < _pick.index("'hold'"), 'the checks come first, the hold after')
ok(_src.count("!tester hunt") >= 1 and "and not self.stay and not self.video()" in _src, 'the rest of a death never sends a video bot to its hunt')

# the death line names the last hits and the last helper move, in the format the report of the video reads
_vres = T.Results(1)
_vres.activity = io.StringIO()
_bd = T.TesterBot(18, dict(bot), AVideo(), 1, _vres, {'rotation': [], 'heal': None})
_bd.recent = ['You lose 900 hitpoints due to an attack by a Dragon.', 'You lose 50 hitpoints due to an attack by a Dragon.']
_bd.last, _bd.last_move, _bd.died, _bd.health = 'town', ('hunt', _time.monotonic() - 12), False, 40
_bd.on_death()
_line = _vres.activity.getvalue().strip().splitlines()[0]
ok('DEATH    died while town; killed by a Dragon 950 (2 last hit(s)); last helper move hunt 1' in _line, 'the death line carries the killer and the move: ' + _line)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import boss_video_report as _BVR  # noqa: E402
_d = _BVR.death_facts([_line])
eq((_d['n'], _d['killers'], _d['while']), (1, {'a Dragon': 1}, {'town': 1}), 'the report of the video reads the line testers.py writes')

# ---------------------------------------------------------------- O800: play like a careful player (live run 2026-11-29)
# the pure rules
eq(TC.flee_due(25, [], 10.0), 'low', 'flee_due: at FLEE_AT the bot leaves, whatever is ready')
eq(TC.flee_due(45, [(9.0, 95), (10.0, 45)], 10.0), 'falling', 'flee_due: 50 points lost in a second at 45 %: it leaves')
eq(TC.flee_due(45, [(9.0, 60), (10.0, 45)], 10.0), None, 'flee_due: a slow fall at 45 %: it heals and stays')
eq(TC.flee_due(45, [(5.0, 95), (10.0, 45)], 10.0), None, 'flee_due: a fall older than the window does not count')
eq(TC.flee_due(70, [(9.0, 100), (10.0, 70)], 10.0), None, 'flee_due: over FLEE_SOFT it stays')
_hh = []
for _t in range(20):
    TC.health_push(_hh, float(_t), 50)
ok(len(_hh) <= 10 and _hh[-1] == (19.0, 50), 'health_push: the history stays short')
eq(TC.back_due(10.0, 20.0, 100, 0.0), False, 'back_due: not before the rest is over')
eq(TC.back_due(30.0, 20.0, 40, 0.0), False, 'back_due: the rest is over but the health is low: it waits')
eq(TC.back_due(30.0, 20.0, 85, 0.0), True, 'back_due: the health is back')
eq(TC.back_due(130.0, 20.0, 40, 0.0), True, 'back_due: BACK_WAIT_MAX at most')
eq(TC.back_due(30.0, None, 100, 0.0), False, 'back_due: no rest under way')
eq(TC.step_down_due([100.0], 200.0), False, 'step_down_due: one death is no pattern')
eq(TC.step_down_due([100.0, 500.0], 600.0), True, 'step_down_due: two within ten minutes')
eq(TC.step_down_due([0.0, 100.0], 900.0), False, 'step_down_due: old ones do not count')
eq(TC.keep_due({'used': 15, 'size': 20}), True, 'keep_due: 75 % full: keep it now')
eq(TC.keep_due({'used': 5, 'size': 20, 'junk': [3]}), True, 'keep_due: junk listed')
eq(TC.keep_due({'used': 5, 'size': 20, 'better': 2}), True, 'keep_due: a better piece')
eq(TC.keep_due({'used': 5, 'size': 20, 'junk': [], 'better': None}), False, 'keep_due: a light bag waits')
eq(TC.keep_due(None), False, 'keep_due: no report')
eq((TC.login_at_hunt(False, False), TC.login_at_hunt(True, False), TC.login_at_hunt(False, True)), (True, False, False),
   'login_at_hunt: only a login that is not after a death or a relog in the temple is at the hunt')
ok(TC.HEAL_AT[0] > 60 and TC.HEAL_AT[1] > 40, 'the heal and the potion go earlier than before (60 / 40)')
ok('if not TC.login_at_hunt(self.after_death, self.logout_town):' in _src, 'session(): the login after a death is not judged as a hunt')

# a bot whose health falls fast leaves at 45 %, before the heal and the potion are on cooldown
_r800 = T.Results(1)
_f8 = T.TesterBot(30, dict(bot), A(), 1, _r800, {'rotation': [hit], 'heal': heal})
_f8.conn, _f8.cid = C(), 0x10000030
_f8.helper['info'] = {'potions': {'health': 266}}
_f8said = []
_f8.say = lambda text, kind=1: _f8said.append(text)
_f8.read(b'\x8c' + struct.pack('<I', _f8.cid) + b'\x5f')  # 95 %
_f8.read(b'\x8c' + struct.pack('<I', _f8.cid) + b'\x2d')  # 45 % a moment later
_f8.keep_alive(_time.monotonic())
ok('!tester town' in _f8said, 'a fast fall at 45 %: the bot leaves (the heal went in the same beat)')
ok(any('(falling)' in str(x) for x in [_f8.flee_check, _r800.d]) or _f8.flee_check is not None, 'and the flee is judged 5 s later')
# two deaths or flees in a row: the rest ends with an easier hunt
_f8said.clear()
_f8.trouble = [_time.monotonic() - 100, _time.monotonic() - 50]
_f8.back_at, _f8.rest_since, _f8.health = _time.monotonic() - 1, _time.monotonic() - 30, 90
_f8.ready['flee'] = _time.monotonic() + 100
_f8.keep_alive(_time.monotonic())
eq(_f8said[:1], ['!tester hunt easier'], 'two in a row: back to an easier hunt')
eq(_f8.trouble, [], 'and the count starts again')

# the relog logs out in the temple (a logout in a fight leaves the character in the game)
_rl = T.TesterBot(31, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_rl.conn = _WConn()
_rl_cmds = []


async def _rl_says(command, kind, wait=4.0):
    _rl_cmds.append(command)
    return {'pos': {'x': 1, 'y': 1, 'z': 7}}
_rl.helper_says = _rl_says
asyncio.sleep = _no_sleep
try:
    asyncio.run(_rl.do_relog({}))
finally:
    asyncio.sleep = _real_sleep
eq((_rl_cmds, _rl.logout_town, _rl.conn.out[-1]), (['town'], True, b'\x14'), 'relog: the temple first, then the logout')

# the trade window: a second "trade" when the first one brought no window
_tw = T.TesterBot(32, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_tw.alive, _tw.died, _tw.shop, _tw.nothing_to_sell, _tw.npc_spoke = True, False, None, False, True
_tw_said = []


def _tw_say(text, kind=1):
    _tw_said.append(text)
    if _tw_said.count('trade') == 2:
        _tw.shop = [{'id': 1, 'buy': 5, 'sell': 0, 'name': 'pick'}]
_tw.say = _tw_say
_tw.TRADE_WAIT = 0.05
eq(asyncio.run(_tw.open_trade()), True, 'open_trade: the window that came after the second "trade"')
eq(_tw_said, ['hi', 'trade', 'trade'], 'open_trade: hi, then trade asked twice')

# a path walk stops at the first refused step; the wander walks the helper's path, no blind step
_wp = _walker([])
_wp.walk_refused = 0
_sent_before = len(_wp.conn.out)


async def _refuse_sleep(*a, **k):
    if len(_wp.conn.out) == _sent_before + 1:
        _wp.on_text('Sorry, not possible.') if hasattr(_wp, 'results') else setattr(_wp, 'walk_refused', _wp.walk_refused + 1)
asyncio.sleep = _refuse_sleep
try:
    eq(asyncio.run(_wp.walk_path([(1, 0), (1, 0), (0, 1)])), False, 'walk_path: a refused step ends the walk')
finally:
    asyncio.sleep = _real_sleep
eq(len(_wp.conn.out) - _sent_before, 1, 'walk_path: no step after the refused one')
_wn = _walker([{'path': [1, 2], 'dist': 2}])
_wn.walk_refused = 0
asyncio.sleep = _no_sleep
try:
    eq(asyncio.run(_wn.wander_near()), True, 'wander_near: walks the path the helper gave')
finally:
    asyncio.sleep = _real_sleep
eq((_wn.cmds, _wn.conn.out), (['path near'], [bytes([0x66]), bytes([0x67])]), 'wander_near: `path near`, then its steps (east, south)')
_wn2 = _walker([{'err': 'no free tile near', 'path': []}])
eq(asyncio.run(_wn2.wander_near()), False, 'wander_near: no path, no step at all')
eq(_wn2.conn.out, [], 'wander_near: never a blind step')

# a refusal text that came in one message with the extended answer is read first (the effect scenario judges the answer)
_ro = T.TesterBot(33, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None})
_ro_seen = []
_ro.args.on_answer = lambda b_, op, msg: _ro_seen.append(list(b_.recent))
_txt = b'You do not have room or capacity for any coins.'
_js = b'{"action":"open","data":[0,5000,0,0]}'
_ro.read(b'\xb4\x15' + struct.pack('<H', len(_txt)) + _txt + b'\x32\x6e' + struct.pack('<H', len(_js)) + _js)
ok(_ro_seen and any('room or capacity' in t for t in _ro_seen[0]), 'read(): the text of the message is known when its extended answer is handled')

# ---------------------------------------------------------------- O803: bots that walk, explore and decide by their needs
import tester_explore as TE  # noqa: E402

_a803 = T.parse(['run', '--server-dir', '/nonexistent', '--key-file', '/nonexistent/key'])
ok(_a803.walk, 'the default run walks (O803)')
ok(not T.parse(['run', '--server-dir', '/x', '--key-file', '/x/k', '--teleports']).walk, '--teleports is the run of before')


class AWalk(A):
    walk = True
    checks = False
    closed = False
    journey = False
    keystones = False
    video = False
    next_request = None


class AWalkClosed(AWalk):
    closed = True


_res803 = T.Results(4)
_w = T.TesterBot(2, dict(bot), AWalk(), 1, _res803, {'rotation': [], 'heal': None})
ok(_w.walking() and _w.idle_watch is not None, 'a walking bot watches its stands')
ok(not T.TesterBot(3, dict(bot), AWalkClosed(), 1, T.Results(1), {'rotation': [], 'heal': None}).walking(), 'closed test mode keeps its own rules')
ok(not T.TesterBot(4, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': None}).walking(), 'a bare test double does not walk')
eq(_w.persona, TE.personality(2), 'the personality by index')

_w.back_at, _w.health = _time.monotonic() + 30, 35
_picked = [_w.decide(_time.monotonic())[0] for _ in range(40)]
ok(_picked.count('rest') > 20 and not {'hunt', 'back', 'explore'} & set(_picked), 'resting: mostly the rest, never the hunt, the walk back or an exploration')
_n, _why, _sc = _w.decide(_time.monotonic())
ok(isinstance(_why, str) and _why and _sc is not None, 'a decision carries its reason and its score')
ok(_res803.d['explore']['picks'].get('rest', 0) > 20 and _res803.d['explore']['personas'] == {_w.persona['main']: 1},
   'the picks and the personality go into the report once')
_w.back_at, _w.want_back, _w.health = None, True, 100
_picked = [_w.decide(_time.monotonic())[0] for _ in range(40)]
ok(_picked.count('back') > 10 and 'rest' not in _picked, 'the rest is over: the walk back is a top need')

# keep_alive: the rest is over, the bot walks back (no `!tester hunt`)
_w.conn = C()
_w.cid, _w.want_back, _w.stay = 0, False, False
_w.back_at, _w.rest_since, _w.health = _time.monotonic() - 1, _time.monotonic() - 200, 100
_w.trouble = [_time.monotonic() - 5, _time.monotonic() - 2]
_w.keep_alive(_time.monotonic())
ok(_w.want_back and _w.back_at is None, 'keep_alive: the rest is over, the walk back is wanted')
ok(not any(b'!tester hunt' in x for x in _w.conn.sent), 'keep_alive: no helper teleport to the hunt in a walking run')
ok(_w.trouble == [], 'two deaths or flees in a row: the hunt it had is left out of the next walk')

# findings from the texts and the window answers
_w.last_pos = (100, 200, 7)
_w.on_text('Your reward: nil gold coins.')
_f = _res803.d['explore']['findings'].get('a Lua value in a text')
ok(_f and _f['first']['pos'] == [100, 200, 7] and _f['first']['bot'] == _w.name, 'a Lua value in a server text is a finding with the position')
_w.on_text('[tester-helper] info {"cid":5,"level":30}')
eq(_res803.d['explore']['findings']['a Lua value in a text']['n'], 1, 'the helper lines are no finding')
_w.on_extended(39, '{k\xffj.\x272\x27\x07\x00^k\xffj/')   # O823: map bytes after a false 0x32 header (x 10034): no window answer
ok('a window answer that is not JSON' not in _res803.d['explore']['findings'], 'O823: the bytes of another message are no finding')
_w.on_extended(238, '{"action":"open","data":{broken')   # an opcode of ours (args.ops)
_w.on_extended(238, '{"action":"open","data":{broken again')
eq(_res803.d['explore']['findings']['a window answer that is not JSON']['n'], 1, 'a window answer that does not parse: once per window')
_w.on_extended(78, 'plain text payload')
eq(_res803.d['explore']['findings']['a window answer that is not JSON']['n'], 1, 'a payload that is not meant as JSON is none')

# coverage from the helper answers, `hunt where` is no arrival
_w.hunt_since = None
_w.on_text('[tester-helper] hunt {"pos":{"x":300,"y":300,"z":7},"spot":{"x":310,"y":300,"z":7},"dist":10,"where":true}')
ok(_w.hunt_since is None, '`hunt where` does not put the bot at its hunt')
ok('18:18:7' in _res803.d['explore']['cells'], 'the position of a helper answer covers its cell')
_w.on_text('[tester-helper] hunt {"pos":{"x":300,"y":300,"z":7},"here":true,"state":"ok"}')
ok(_w.hunt_since is not None, '`hunt here`: the bot hunts where it stands')

# go_hunt: a near spot is walked to; no spot: the route by the hall, the helper's `hunt` after the budget (counted)
_gh = T.TesterBot(5, dict(bot), AWalk(), 1, T.Results(1), {'rotation': [], 'heal': None})
_gh.alive, _gh.died, _gh.conn = True, False, _WConn()
_gh_cmds = []
_gh_where = [{'pos': {'x': 1, 'y': 1, 'z': 7}, 'spot': {'x': 11, 'y': 1, 'z': 7}, 'dist': 10, 'where': True}]


async def _gh_says(command, kind, wait=4.0):
    _gh_cmds.append(command)
    if command == 'hunt where':
        return _gh_where[0]
    if command in ('hunt here', 'hunt'):
        return {'pos': {'x': 11, 'y': 1, 'z': 7}}
    return None


async def _gh_walk(args, clock):
    _gh_cmds.append('walk ' + args)
    return 'foot'
_gh.helper_says, _gh.walk_to = _gh_says, _gh_walk
_gclock = {'until': _time.monotonic() + 60, 'stop': False}
ok(asyncio.run(_gh.go_hunt(_gclock, 'back to a hunt')), 'go_hunt: the near spot')
eq(_gh_cmds, ['hunt where', 'walk pos 11 1 7', 'hunt here'], 'go_hunt: `hunt where`, the walk, `hunt here`; no teleport')
_gh_cmds.clear()
_gh_where[0] = {'pos': {'x': 1, 'y': 1, 'z': 7}, 'where': True}
ok(asyncio.run(_gh.go_hunt(_gclock, 'back to a hunt', budget=0)), 'go_hunt: the fallback answered')
eq(_gh_cmds, ['hunt where', 'hunt'], "go_hunt: no spot and no time left: the helper's `hunt`")
_fb = _gh.results.d['explore']['walks']['fallbacks']
ok(any(k.startswith('hunt: the walk by the hall did not arrive in 0 s') for k in _fb), 'the fallback counted with its reason')

# io.go walks in a walking run
_gio = T.TesterBot(6, dict(bot), AWalk(), 1, T.Results(1), {'rotation': [], 'heal': None})
_gio.alive, _gio.died = True, False
_gio_calls = []


async def _gio_town(clock, why):
    _gio_calls.append(('town', why))
    return True


async def _gio_hunt(clock, why, budget=0):
    _gio_calls.append(('hunt', budget))
    return True
_gio.go_town, _gio.go_hunt = _gio_town, _gio_hunt
_kio = T.KeyIO(_gio, _gclock)
ok(asyncio.run(_kio.go('town')) and _gio.stay, 'io.go(town) by the Town Portal; the bot stays')
ok(asyncio.run(_kio.go('hunt')) and not _gio.stay, 'io.go(hunt) on foot')
eq(_gio_calls, [('town', 'a check asked for the temple'), ('hunt', TE.CHECK_COMMUTE)], 'the checks walk, with their own budget')

# the stand watch: steps and casts are moves, a long gap is a stand counted by what the bot did
_iw = _w.idle_watch
_iw.last, _iw.over, _iw.by = _time.monotonic() - 30, 0, {}
_w.last = 'checks'
_w.mark_act('spell exori')
eq((_iw.over, _iw.by), (1, {'checks': 1}), 'a cast after 30 s of standing: one stand, while the checks ran')
_src803 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
ok("TE.report_lines(res['explore'])" in _src803, 'the report has the O803 sections')
for _name in ('rest', 'back', 'explore'):
    ok(hasattr(T.TesterBot, 'do_' + _name), 'the behaviour %s runs' % _name)

# ---------------------------------------------------------------- O985: the whole-world walk of the campaign map
_ww = T.parse(['run', '--server-dir', '/x', '--key-file', '/k', '--closed', '--worldwalk'])
eq((_ww.worldwalk, _ww.count), (True, T.TWW.BOTS), '--worldwalk: 4 bots unless --count N')
for _bad in (['--worldwalk'], ['--closed', '--worldwalk', '--guided'], ['--closed', '--worldwalk', '--checks']):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            T.parse(['run', '--server-dir', '/x', '--key-file', '/k'] + _bad)
        ok(False, '--worldwalk refused with %s' % _bad)
    except SystemExit:
        ok(True, '--worldwalk refused with %s' % _bad)
_wt = tempfile.mkdtemp(prefix='testers_ww_')
try:
    os.makedirs(os.path.join(_wt, 'data', 'world'))
    with open(os.path.join(_wt, 'config.lua'), 'w') as _f:
        _f.write('mapName = "w1"\n')
    with open(os.path.join(_wt, 'data', 'world', 'chaos_world.json'), 'w') as _f:
        json.dump({'schema': 'chaos-world-install/1', 'world': 'w1'}, _f)
    with open(os.path.join(_wt, 'data', 'world', 'w1.json'), 'w') as _f:
        json.dump({'mode': 'campaign', 'npcs': [], 'continents': []}, _f)
    with open(os.path.join(_wt, 'data', 'world', 'w1-campaign.json'), 'w') as _f:
        json.dump({'cities': [{'id': 'c', 'name': 'C', 'temple': [500, 600, 7], 'npcs': [{'kind': 'smith', 'npc': 'Orsa', 'at': [503, 600, 7]}]}],
                   'acts': [], 'zones': []}, _f)

    class _WB:
        def __init__(self, name):
            self.name = name
    _runner = _WB('Tester Aaa')
    _runner.alive, _runner.died = True, False
    _timer = {'stop': False, 'until': _time.monotonic() + 60}
    _io = T.ExploreIO(_runner, _timer)
    eq((_io.alive(), _io.run_ended()), (True, False), 'the tester has time left')
    _runner.died = True
    eq((_io.alive(), _io.run_ended()), (False, False), 'a death during play')
    _runner.died, _timer['stop'] = False, True
    eq((_io.alive(), _io.run_ended()), (False, True), 'the run was stopped')
    _timer.update(stop=False, until=_time.monotonic() - 1)
    eq((_io.alive(), _io.run_ended()), (False, True), 'the deadline expired')
    _res = T.Results(2, None) if hasattr(T, 'Results') else None
    _clock = {'stop': False}
    _wa = T.parse(['run', '--server-dir', _wt, '--key-file', '/k', '--closed', '--worldwalk'])
    with contextlib.redirect_stdout(io.StringIO()):
        T.worldwalk_setup(_wa, [_WB('Tester Aaa'), _WB('Tester Aab')], _res, _clock)
    _st = _res.d['worldwalk']
    eq((_st['world'], _st['planned']), ('w1', 2), 'the world walk plan of the installed world: the temple and the NPC')
    eq(sorted(r for v in _st['split'].values() for r in v), ['city:c'], 'every region to one bot')
    T.worldwalk_end([], _res)
    eq(_st['verdict'], 'INCOMPLETE', 'a run that walked nothing: INCOMPLETE, every target not reached')
    # Item 16: the story walk on many bots: each bot its own plan and state, no one-walker refusal, deaths per bot at the end
    with open(os.path.join(_wt, 'data', 'world', 'w1-campaign.json'), 'w') as _f:
        json.dump({'cities': [{'id': 'c', 'name': 'C', 'temple': [500, 600, 7], 'serves': ['p'],
                               'npcs': [{'kind': 'quest', 'npc': 'Guide', 'at': [503, 600, 7]}]}],
                   'acts': [{'id': 'p', 'zones': ['z1']}],
                   'zones': [{'id': 'z1', 'name': 'Z1', 'start': [520, 600, 7], 'box': [510, 590, 530, 610],
                              'boss': {'name': 'Boss', 'at': [525, 600, 7]}}]}, _f)
    _sa = T.parse(['run', '--server-dir', _wt, '--key-file', '/k', '--closed', '--worldwalk', '--only', 'story', '--story-end', '0'])
    _sres = T.Results(3, None)
    _sbots = [_WB('Tester Aaa'), _WB('Tester Aab'), _WB('Tester Aac')]
    with contextlib.redirect_stdout(io.StringIO()):
        T.worldwalk_setup(_sa, _sbots, _sres, {'stop': False})
    _sst = _sres.d['worldwalk']
    eq((sorted(T.WORLDWALK['foot']), _sst['planned']), (['Tester Aaa', 'Tester Aab', 'Tester Aac'], 9), 'three story walkers, 3 targets each')
    eq(len({id(m['state']) for m in T.WORLDWALK['foot'].values()}), 3, 'each walker its own state')
    _foot = T.WORLDWALK['foot']
    T.WORLDWALK['done'] = set()
    eq(T.story_all_through(), False, 'no bot started: not through (the run waits for the logins)')
    _foot['Tester Aaa']['started'] = True
    T.WORLDWALK['done'].add('Tester Aaa')
    T.WORLDWALK['ramped'] = -1e9   # the ramp and its login grace long over
    eq(T.story_all_through(), True, 'review of #820: bots that never logged in do not hold the others till the clock')
    _foot['Tester Aab'].update(started=True, outcome='walking')
    eq(T.story_all_through(), False, 'a started walker that is not through holds the end')
    _foot['Tester Aab']['outcome'] = 'interrupted'
    eq(T.story_all_through(), True, 'a walk cut by a death or a disconnect does not hold it')
    _foot['Tester Aab']['state']['current'] = _foot['Tester Aab']['region']['targets'][0]['key']
    _foot['Tester Aac'].update(outcome='stuck', deaths=2, level=30)   # the numbers taken when its story ended
    _sbots[0].deaths_at, _sbots[0].deaths_total = [1.0] * 20, 25   # deaths_at keeps 20: the count does not
    _sbots[2].deaths_at, _sbots[2].level = [1.0] * 9, 31   # deaths and a level after its story: not the story's
    T.worldwalk_end(_sbots, _sres)
    eq((_sst['deaths'], _sst['not_reached'], sorted(_sst['story']), _sst['story']['Tester Aac']['outcome']),
       (27, 8, ['Tester Aaa', 'Tester Aab', 'Tester Aac'], 'stuck'), 'the end folds every walker: deaths, not reached, outcome')
    eq((_sst['story']['Tester Aaa']['deaths'], _sst['story']['Tester Aac']['deaths'], _sst['story']['Tester Aac']['level']), (25, 2, 30),
       'review of #820: deaths uncapped, and the snapshot at the story\'s end over the wait after it')
    eq((_sst['story']['Tester Aab']['outcome'], _sst['story']['Tester Aab']['fail']), ('cut', 1),
       'a walk cut and never back: its target fails at the end (story_cut), not "not reached"')
    eq(_sst['verdict'], 'FAIL', 'a cut walk fails the run')
    # re-review of #820: 15 story bots; the first through (or failing fast) ends nothing while the others walk or still log in
    _fifteen = [_WB('Tester A%02d' % i) for i in range(15)]
    _fres = T.Results(15, None)
    with contextlib.redirect_stdout(io.StringIO()):
        T.worldwalk_setup(_sa, _fifteen, _fres, {'stop': False})
    _ff = T.WORLDWALK['foot']
    eq(T.story_all_through(), False, 'nobody logged in yet: not through')
    _ff['Tester A00'].update(started=True, outcome='refused')
    T.WORLDWALK['done'].add('Tester A00')
    eq(T.story_all_through(), False, 'bot 1 failed fast during the ramp: the 14 still to log in hold the end')
    T.WORLDWALK['ramped'] = 1000.0
    eq(T.story_all_through(1000.0 + T.STORY_LOGIN_GRACE - 1), False, '... and within the login grace after the ramp')
    eq(T.story_all_through(1000.0 + T.STORY_LOGIN_GRACE), True, 'after the grace a bot that never logged in holds no one')

    class _Walker:
        # what worldwalk_do needs of a bot; the walk itself is a stub that waits on `go` (bot 1 runs through at once)
        def __init__(self, name, results):
            self.name, self.results, self.args = name, results, A()
            self.args.foot_campaign, self.args.only = True, 'story'
            self.deaths_at, self.deaths_total, self.level, self.explorer = [], 0, 20, None
            self.alive, self.died, self.strolls = True, False, 0
        def explorer_of(self):
            return None
        def live_set(self, **kw):
            pass
        async def go_town(self, clock, why):
            return True
        async def stroll(self, clock, seconds, why):
            self.strolls += 1
            await asyncio.sleep(0)
            return True
    _go = {}
    async def _walk(io_, ex_, sub_, region_, *a_, **k_):
        ev = _go.get(io_.bot.name)
        if ev is not None:
            await ev.wait()
        return 'done'
    async def _open(io_, sub_, act_):
        return True
    _real = (T.TWW.story_walk, T.TWW.story_open)
    T.TWW.story_walk, T.TWW.story_open = _walk, _open
    try:
        async def _many():
            T.WORLDWALK['done'], T.WORLDWALK['ramped'] = set(), -1e9   # the ramp and its grace over: only the walk holds the end
            for m in _ff.values():
                m.update(started=False, outcome='not started')
            clock = {'stop': False, 'until': _time.monotonic() + 60}
            walkers = [_Walker(b.name, _fres) for b in _fifteen]
            for w in walkers[1:]:
                _go[w.name] = asyncio.Event()
            tasks = [asyncio.ensure_future(T.worldwalk_do(w, clock)) for w in walkers[1:]]
            await asyncio.sleep(0.01)   # the 14 are walking
            tasks.append(asyncio.ensure_future(T.worldwalk_do(walkers[0], clock)))
            await asyncio.sleep(0.05)
            first = (clock['stop'], walkers[0].name in T.WORLDWALK['done'], _ff[walkers[1].name]['outcome'])
            _first_outcome.append(await tasks.pop())   # bot 1's first look: through its story, its stroll done
            again = await T.worldwalk_do(walkers[0], clock)   # bot 1 looks again after its stroll
            second = clock['stop']
            for w in walkers[1:]:
                _go[w.name].set()
            await asyncio.gather(*tasks)
            return first, again, second, clock['stop']
        _first_outcome, walkers_names = [], [b.name for b in _fifteen]
        _first, _again, _second, _last = asyncio.run(_many())
        eq(_first, (False, True, 'walking'), 'CRITICAL of the re-review: bot 1 through, 14 walking ("walking", not "interrupted"): the run goes on')
        eq((_again, _second), (None, False), '... and still on when bot 1 looks again: its verdict is not counted twice (review of #826)')
        eq(_first_outcome[0], T.TWW.foot_outcome(_ff[walkers_names[0]]['state']), 'the first look gives the bot its own story verdict')
        ok(_first_outcome[0] is not True, 'run 50917783128: a bot whose story targets did not all pass is no "ok" (14 ok / 1 failed with 15 failed)')
        eq(_last, True, 'the last of the 15 through ends the run')
        _go.clear()
        async def _cut():
            T.WORLDWALK['done'], T.WORLDWALK['ramped'] = set(), -1e9
            for m in _ff.values():
                m.update(started=False, outcome='not started')
            w = _Walker('Tester A01', _fres)
            _go[w.name] = asyncio.Event()
            t = asyncio.ensure_future(T.worldwalk_do(w, {'stop': False, 'until': _time.monotonic() + 60}))
            await asyncio.sleep(0.01)
            t.cancel()   # a death or a disconnect
            try:
                await t
            except asyncio.CancelledError:
                pass
            return _ff[w.name]['outcome']
        eq(asyncio.run(_cut()), 'interrupted', 'a walk cancelled mid way is "interrupted" (the next login marks it cut)')
    finally:
        T.TWW.story_walk, T.TWW.story_open = _real
        _go.clear()
    _src820 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
    ok("mine['home'] = await self.go_town(" in _src820 and 'self.deaths_total = getattr(self' in _src820,
       'review of #820: a bot through its story waits in the temple; every death counted')
    ok("TWW.story_refused(sub, region, self.name)" in _src820, 'a refused `campaign act N` writes its fail row')
    ok("'town': (story or {}).get('town_id') or a.town" in _src820, 'run 50917783128: a story bot is at home in its act\'s quest town')
    ok("TWW.report_lines(res['worldwalk'])" in _src803, 'the report has the O985 section')
    ok(hasattr(T.TesterBot, 'do_worldwalk'), 'the behaviour worldwalk runs')
finally:
    shutil.rmtree(_wt)

# O990 (live run 48918307807): a scenario's closing `!tester hunt` does not send a resting bot back into the pack; a walking bot walks back
eq(TC.SCENARIO_HUNT, ('say', '!tester hunt'), 'the closing step of the scenarios')
eq((TC.scenario_hunt_step(True, True), TC.scenario_hunt_step(True, False), TC.scenario_hunt_step(False, True), TC.scenario_hunt_step(False, False)),
   ('rest', 'rest', 'walk', 'say'), 'scenario_hunt_step: the rest first, then the walk back, the teleport only for a bot that does not walk')
_src990 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
ok('TC.scenario_hunt_step(bool(self.back_at), self.walking())' in _src990, 'do_opcodes asks scenario_hunt_step before the closing teleport')
ok("quiet = TC.drag_hold(getattr(self, 'drag_quiet', False), self.health)" in _src990 and 'self.shield_on() and keep and not quiet and' in _src990,
   'keep_alive holds the mana potion and the shield while a check drags (O990)')

# O992 (live run 48955050691): a check's io.go('hunt') keeps a held bot held, and an errand does not teleport a resting bot into its pack
eq((TC.check_stay('town', False), TC.check_stay('hunt', False), TC.check_stay('hunt', True), TC.check_stay('town', True)),
   (True, False, True, True), 'check_stay: the temple holds, the hunt holds only while a check holds the bot')


class _Bot992:
    def __init__(self, held=False, back_at=None, walk=False, stay=False, health=100, mana=None):
        self.alive, self.died, self.held, self.back_at, self.stay, self.health = True, False, held, back_at, stay, health
        self.rest_since, self._walk, self._mana, self.said = None, walk, mana, []

    def walking(self):
        return self._walk

    def shield_mana_pct(self):
        return self._mana

    async def helper_says(self, command, kind, wait=4.0):
        self.said.append(command)
        return {'ok': True}


async def _go992(bot, place):
    return await T.CheckIO(bot, {'stop': False}).go(place)

_b = _Bot992(held=True)
asyncio.run(_go992(_b, 'hunt'))
eq((_b.stay, _b.said), (True, ['hunt']), 'a held check goes to the hunt and stays held (the free play back rule cannot send it off)')
_b = _Bot992(held=False, stay=True)
asyncio.run(_go992(_b, 'hunt'))
eq(_b.stay, False, 'a check that does not hold the bot lets it go at the hunt')
eq(T.TesterBot.errand_rests(_Bot992(back_at=5.0)), True, 'a bot resting after a flee is not teleported to its hunt by an errand')
eq(T.TesterBot.errand_rests(_Bot992()), False, 'a rested bot goes back to its hunt after an errand')
eq(T.TesterBot.errand_rests(_Bot992(back_at=5.0, walk=True)), True, 'a walking bot resting after a flee rests too')
eq(T.TesterBot.errand_rests(_Bot992(stay=True)), True, 'a held bot is never teleported by an errand')
_src992 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testers.py'), encoding='utf-8').read()
eq(_src992.count('not self.errand_rests()'), 5, 'do_depot, do_shop, both sell_trip exits and the hunt move ask errand_rests')
ok('if self.errand_rests():   # O992: the rest after a flee or a death is not over' in _src992, 'do_town asks errand_rests before its closing teleport')
_io = T.CheckIO(_Bot992(back_at=_time.monotonic() - 30, health=95, mana=40), {'stop': False})
_io.bot.rest_since = _time.monotonic() - 30
eq(_io.rested(), False, 'a shield bot at 40 % mana has not rested (BACK_MANA)')
_io.bot._mana = 80
eq(_io.rested(), True, 'at 80 % mana and 95 % health it has')
_io.rest_over()
eq((_io.bot.back_at, _io.bot.rest_since), (None, None), 'the return to the copy ends the rest')
eq(T.CheckIO(_Bot992(), {'stop': False}).rested(), True, 'no rest begun: rested')

eq(TC.campaign_mana(None, {'mana': 30}, True), None, 'no stats yet')
eq(TC.campaign_mana(80, None, False), 80, 'no heal to reserve')
eq(TC.campaign_mana(80, {'mana': 30}, False), 50, 'leave mana for one heal')
eq(TC.campaign_mana(80, {'mana': 30}, True), 20, 'account for the pending heal before another cast')
eq(TC.campaign_mana(20, {'mana': 30}, False), 0, 'save the last mana while regenerating')


_walker_args = A()
_walker_args.foot_campaign = True
_medic = T.TesterBot(1, dict(bot), _walker_args, 1, T.Results(1), {'rotation': [_cheap663], 'heal': dict(heal, mana=30)})
_medic.conn, _medic.cid = C(), 42
_medic.mana, _medic.mana_max = 100, 100
_sent = []
_medic.say = lambda text, kind=1: _sent.append(text)
_medic.keep_alive(500)
eq(_sent, [], 'no attacks between encounters')
_medic.hit_at = 501
_medic.mana = 49
_medic.keep_alive(501)
eq(_sent, [], 'do not spend the mana needed for a heal')
_medic.mana = 50
_medic.keep_alive(502)
eq(_sent, ['exori small'], 'attack as soon as the reserve is covered')
_medic.mana, _medic.health = 0, 45
_medic.keep_alive(503)
eq(_sent, ['exori small'], 'do not issue an unaffordable heal')


_medic.shield = shield
_medic.health, _medic.mana = 100, 79
_medic.keep_alive(525)
eq(_sent, ['exori small'], 'a shield must not spend the last healing reserve')
_medic.mana = 80
_medic.probing_spells = True
_medic.keep_alive(526)
eq(_sent, ['exori small'], 'defer automatic shield casts during healthy spell probes')
_medic.probing_spells = False
_medic.keep_alive(527)
eq(_sent[-1], 'tor ael', 'refresh the shield after the probe with enough mana')


# The walker must not send a packet after a stale plan or an occupied tile.
eq(TC.story_potion_at('caster', False, 100, False), 20, 'regenerate between fights without a shield')
eq(TC.story_potion_at('shield', False, 100, False), 50, 'rebuild the shield to half before another pack (O1050)')
eq(TC.story_potion_at('shield', True, 100, False), 75, 'a fight keeps the full mana buffer (O1050, run 49983809163)')
eq(TC.story_potion_at('shield', True, 100, True), 75, 'keep emergency threshold under burst damage')
eq(TC.story_potion_at('shield', False, 55, False), 75, 'protect a wounded caster')
eq(TC.story_potion_at('melee', False, 100, False), 0, 'a resting fighter still does not drink')
eq(TC.mana_potion_at('shield', True), 75, 'non-campaign shield policy unchanged')


_ward = T.TesterBot(9, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': heal, 'all': [hit, heal, shield]})
_ward.args.only, _ward.args.foot_campaign = 'story', True
_ward.conn, _ward.cid, _ward.mana, _ward.mana_max = C(), 0x10000009, 900, 1000
_words = []
_ward.say = lambda text, kind=1: _words.append(text)
_ward.keep_alive(800.0)
_ward.read(speech('Tester Zzz', 'tor ael'))
eq(_ward.ready['shield'], 830.0, 'no extended timer without our own confirmed cast')
_ward.read(speech(_ward.name, 'tor ael'))
_ward.keep_alive(949.0)
eq(_words, ['tor ael'], 'do not spend mana recasting a confirmed ward early')
_ward.keep_alive(950.0)
eq(_words, ['tor ael', 'tor ael'], 'leave time to retry before the 200 second expiry')
eq(_ward.ready['shield'], 980.0, 'unconfirmed recast has the short retry timer')
_ward.helper['info'] = {'potions': {'mana': 7590}}
_ward.mana = 550
_ward.keep_alive(960)
eq(_ward.tally.get('potion:mana', 0), 0, 'quiet road at 55% preserves the supply')
_ward.hit_at = 960
_ward.keep_alive(964)
eq(_ward.tally.get('potion:mana'), 1, 'shield keeps drinking between hits four seconds apart')
_ward.keep_alive(964.5)
eq(_ward.tally.get('potion:mana'), 1, 'shared potion cooldown still applies')
_ward.helper['foes'], _ward.foes_at = {'foes': [{'onMe': True}] * 3}, 970
_ward.mana = 810
_ward.keep_alive(970)
eq(_ward.tally.get('potion:mana'), 2, 'preempt the burst when three monsters target the shield')
_ward.keep_alive(978)
eq(_ward.tally.get('potion:mana'), 2, 'discard stale attackers')
_ward.mana = 550
with T.TWW.shield_recovery(_ward, TC.BACK_MANA):
    _ward.keep_alive(980)
    with T.TWW.shield_recovery(_ward, 60):
        _ward.mana = 650
        _ward.keep_alive(982)
    _ward.mana = 700
    _ward.keep_alive(984)
_ward.mana = 550
_ward.keep_alive(986)
eq(_ward.tally.get('potion:mana'), 4, 'rest to 70%, then resume quiet economy')



class StepProbe(T.ExploreIO):
    def __init__(self, tile, actual=None):
        self.bot = self.args = self
        self.only, self.foot_campaign = 'story', True
        self.conn, self.walk_refused, self.results = _WConn(), 0, self
        self.last_pos, self.tile, self.actual = (100, 100, 7), tile, actual
        self.health_hist, self.hit_at = [], None

    def alive(self):
        return True

    def rng(self):
        return random.Random(1)

    def moved(self):
        if self.actual is not None:
            self.walk_refused += 1

    def log(self, *args):
        pass

    async def helper(self, command, kind, wait):
        if kind == 'campaign':
            return {'pos': self.actual}
        eq(command, 'tile 101 99 7', 'check actual diagonal destination')
        return self.tile


_free = dict(pos=[100, 100, 7], ground=True)
for _tile, _reason in [(dict(_free, solid=True), 'solid'), (dict(_free, creature=True), 'occupied'),
                       (dict(_free, pos=[99, 99, 7]), 'position changed'), (None, 'no tile reply'),
                       (dict(_free, ground=False), 'missing ground')]:
    _probe = StepProbe(_tile)
    eq(T.asyncio.run(_probe.walk([(1, -1)])), (0, None), 'replan without reporting a refused step')
    eq((_probe.conn.out, _probe.step_events), ([], {_reason: 1}), 'no movement packet on ' + _reason)
for _actual, _expected, _outcome in [((101, 99, 7), (1, None), 'message after arrival'),
                                     ((100, 100, 7), (0, 0), 'refused'), ((99, 99, 7), (0, None), 'unconfirmed')]:
    _probe = StepProbe(_free, _actual)
    eq(T.asyncio.run(_probe.walk([(1, -1)])), _expected, 'verify landing after an ambiguous message')
    _movement = {'step_refused': 2}
    for _ in range(2):  # both row completion and the story's finally block fold the same io
        T.TWW.fold_walk(_movement, _probe, {'key': 'story'})
    eq(T.TWW.movement_summary(_movement)['step_refused'], 2 + int(_outcome == 'refused'),
       'count a confirmed refusal once, including before a retry or timeout')
    eq(_probe.step_events, {_outcome: 1}, 'step attribution')
    eq(getattr(_probe, 'trail', []), [(1, -1)] if _actual == (101, 99, 7) else [], 'retreat uses only confirmed landings')
    eq(len(_probe.conn.out), 1, 'one diagonal packet')


# O1047: the retreat on foot, the rule and the walk.
eq(TC.foot_retreat_due('shield', 100, 39, 100, [(13.0, 69.0)], [], 14.0), 'mana', 'shield 69 % to 39 % in a second: step back')
eq(TC.foot_retreat_due('shield', 100, 39, 100, [(13.0, 55.0)], [], 14.0), None, 'a slow fall: stay (O1010)')
eq(TC.foot_retreat_due('shield', 100, 50, 100, [(13.0, 90.0)], [], 14.0), None, 'over FOOT_RETREAT_MANA: stay')
eq(TC.foot_retreat_due('shield', 100, 30, 100, [(1.0, 90.0)], [], 14.0), None, 'the fall is older than the window')
eq(TC.foot_retreat_due('melee', 45, 0, 100, [], [(10.0, 60), (13.0, 45)], 14.0), 'health', 'health at 45 % and falling')
eq(TC.foot_retreat_due('melee', 45, 0, 100, [], [(10.0, 45), (13.0, 45)], 14.0), None, 'low but steady health: stay')
eq(TC.foot_retreat_due('caster', 90, 15, 100, [], [(10.0, 95), (13.0, 90)], 14.0), 'mana', 'a caster out of mana under fire')
eq([TC.foot_rested('mana', 50, m, 100) for m in (69, 70)], [False, True], 'a mana retreat waits for BACK_MANA')
eq([TC.foot_rested('health', h, 0, 100) for h in (79, 80)], [False, True], 'a health retreat waits for FOOT_BACK_HEALTH')
eq(TC.foot_retreat_steps([(1, 0), (1, 1), (0, 1)], 2), [(0, -1), (-1, -1)], 'back along the trail, last step first')


class RetreatProbe(StepProbe):
    _BYTES = {v: k for k, v in T.STEP_BYTES.items()}
    health = property(lambda self: self._health, lambda self, v: setattr(self, '_health', v))   # ExploreIO reads its bot's

    def __init__(self):
        StepProbe.__init__(self, None)
        self.clock, self.health, self.mana, self.mana_max, self.mana_hist = 10.0, 100, 90, 100, []
        self.sent = []

    def now(self):
        return self.clock

    async def sleep(self, seconds):
        self.clock += seconds
        self.mana = min(100, self.mana + 10)   # the potions refill it while it rests

    def mana_role(self):
        return 'shield'

    def moved(self):
        dx, dy = self._BYTES[self.conn.out[-1][0]]
        x, y, z = self.last_pos
        self.last_pos = (x + dx, y + dy, z)
        self.sent.append((dx, dy))
        self.clock += 0.5
        if len(self.sent) == 3:   # a pack hits the shield: 69 % to 35 % in a second
            self.mana, self.mana_hist = 35, [(self.clock - 1, 69.0)]

    async def helper(self, command, kind, wait):
        return {'pos': list(self.last_pos), 'ground': True}


_pace = T.TE.step_pause
T.TE.step_pause = lambda rng: (0, False)
try:
    _probe = RetreatProbe()
    eq(T.asyncio.run(_probe.walk([(1, 0)] * 5)), (3, None), 'the walk stops after the retreat and plans on from where it stands')
    eq(_probe.sent, [(1, 0)] * 3 + [(-1, 0)] * 3 + [(1, 0)] * 3, 'three steps back the way it came, a rest, three steps in again')
    eq((_probe.last_pos, _probe.step_events), ((103, 100, 7), {'retreat mana': 1}), 'back on its tile, the retreat noted')
    ok(_probe.mana >= TC.BACK_MANA and not _probe.retreating, 'it walked in again with the shield up')
    eq(T.asyncio.run(_probe.walk([(1, 0)] * 2)), (2, None), 'no new retreat without a new fall')
    _probe.mana, _probe.mana_hist = 35, [(_probe.clock - 1, 69.0)]
    _probe.retreat_times = [_probe.clock - 1] * TC.FOOT_RETREAT_MAX
    eq(T.asyncio.run(_probe.walk([(1, 0)])), (1, None), 'FOOT_RETREAT_MAX within the span: it walks on and fights')
    _probe.args.foot_campaign = False
    _probe.retreat_times = []
    eq(T.asyncio.run(_probe.retreat_if_due()), False, 'only on the campaign walk on foot')

    # Real Bot.moved() never mutates bot.last_pos; walk() and retreat_if_due() must keep position in sync
    # instead of aborting retreat step 0 with "position changed" (live runs 49966591100, 49983809163, 50060072375).
    class StalePosRetreatProbe(RetreatProbe):
        def __init__(self, block_retreat=False):
            RetreatProbe.__init__(self)
            self.server_pos = self.last_pos
            self.block_retreat = block_retreat

        def moved(self):
            dx, dy = self._BYTES[self.conn.out[-1][0]]
            x, y, z = self.server_pos
            self.server_pos = (x + dx, y + dy, z)
            self.sent.append((dx, dy))
            self.clock += 0.5
            if len(self.sent) == 3:
                self.mana, self.mana_hist = 35, [(self.clock - 1, 69.0)]

        async def helper(self, command, kind, wait):
            if kind == 'campaign':
                return {'pos': list(self.server_pos)}
            return {'pos': list(self.server_pos), 'ground': True, 'creature': self.block_retreat and self.retreating}

    _stale = StalePosRetreatProbe()
    eq(T.asyncio.run(_stale.walk([(1, 0)] * 5)), (3, None), 'stale bot.last_pos still retreats mid-walk')
    eq(_stale.sent, [(1, 0)] * 3 + [(-1, 0)] * 3 + [(1, 0)] * 3, 'stepped back all 3 tiles without position changed')
    eq(_stale.step_events, {'retreat mana': 1}, 'no position changed abort on retreat')

    _blocked_retreat = StalePosRetreatProbe(block_retreat=True)
    _blocked_retreat.trail = [(1, 0), (1, 0), (1, 0)]
    _blocked_retreat.mana, _blocked_retreat.mana_hist = 35, [(_blocked_retreat.clock - 1, 69.0)]
    t0 = _blocked_retreat.clock
    eq(T.asyncio.run(_blocked_retreat.retreat_if_due()), False, 'blocked retreat at step 0 returns False')
    eq(_blocked_retreat.clock, t0, 'blocked retreat never freezes motionless in the 60 s rest loop')
    eq(_blocked_retreat.retreat_times, [], 'blocked retreat with 0 steps does not spend retreat quota')

    eq(TC.foot_retreat_escape((0, -1)), [(-1, -1), (1, -1), (-1, 0), (1, 0)], 'escape cardinal North keeps hemisphere')
    eq(TC.foot_retreat_escape((-1, -1)), [(-1, 0), (0, -1), (-1, 1), (1, -1)], 'escape diagonal NW keeps hemisphere')

    class SideStepRetreatProbe(StalePosRetreatProbe):
        def __init__(self, blocked_tiles):
            StalePosRetreatProbe.__init__(self, block_retreat=False)
            self.blocked_tiles = set(blocked_tiles)

        async def helper(self, command, kind, wait):
            if kind == 'campaign':
                return {'pos': list(self.server_pos)}
            parts = command.split()
            dest = (int(parts[1]), int(parts[2]), int(parts[3]))
            return {'pos': list(self.server_pos), 'ground': True, 'creature': self.retreating and dest in self.blocked_tiles}

    _side = SideStepRetreatProbe({(102, 100, 7)})
    _side.server_pos = _side.last_pos = (103, 100, 7)
    _side.trail = [(1, 0), (1, 0), (1, 0)]
    _side.mana, _side.mana_hist = 35, [(_side.clock - 1, 69.0)]
    eq(T.asyncio.run(_side.retreat_if_due()), True, 'blocked direct retreat sidesteps around pursuer')
    ok(_side.sent and _side.sent[0] != (-1, 0) and _side.sent[0] in TC.foot_retreat_escape((-1, 0)), 'first step used retreat escape')
    eq(_side.server_pos, (103, 100, 7), 'sidestep retreat walks back to starting tile after resting')
    ok(_side.mana >= TC.BACK_MANA and not _side.retreating, 'sidestep retreat rested until mana recovered')
    eq(len(_side.retreat_times), 1, 'successful sidestep retreat spends one quota slot')
    eq(_side.step_events.get('retreat mana'), 1, 'sidestep retreat records retreat mana')
finally:
    T.TE.step_pause = _pace


class SlowStep(StepProbe):
    async def helper(self, command, kind, wait):
        return self.tile.pop(0)


for _blocked in (True, False):
    _probe = SlowStep([_free, _free, dict(pos=[101, 99, 7], ground=True, creature=_blocked)])
    eq(T.asyncio.run(_probe.walk([(1, -1), (1, 0)])), (1 if _blocked else 2, None), 'recheck a delayed step')
    eq(len(_probe.conn.out), 1 if _blocked else 2, 'never repeat the first step or ignore a new blocker')


class RoomProbe(StepProbe):
    def moved(self):
        self.room_fails = 1


for _actual, _expected, _event in [((100, 100, 7), (0, 0), 'refused'),
                                   ((101, 99, 7), (1, None), 'message after arrival'),
                                   ((101, 99, 8), (0, None), 'unconfirmed')]:
    _probe = RoomProbe(_free, _actual)
    eq(T.asyncio.run(_probe.walk([(1, -1)])), _expected, 'verify position on a room message')
    eq(_probe.step_events, {_event: 1}, 'an ambiguous landing is never a wall finding')


# review of #826: the real on_text of a TesterBot for the room message of a step, through ExploreIO.walk (a refused step, never a bag)
class RoomText(StepProbe):
    def __init__(self, tile, actual):
        StepProbe.__init__(self, tile, actual)
        self.text_bot = T.TesterBot(5, dict(bot), A(), 1, T.Results(1), {'rotation': [], 'heal': heal})
        self.text_bot.conn = self.conn
        self.text_bot.walk_refused = 0

    def moved(self):
        tb = self.text_bot
        tb.walk_until = self.walk_until
        tb.on_text('There is not enough room.')
        self.walk_refused, self.room_fails = tb.walk_refused, tb.room_fails


for _actual, _expected, _event in [((100, 100, 7), (0, 0), 'refused'), ((101, 99, 7), (1, None), 'message after arrival')]:
    _probe = RoomText(_free, _actual)
    eq(T.asyncio.run(_probe.walk([(1, -1)])), _expected, 'a room message of a step is the walk\'s refusal: ' + _event)
    eq((getattr(_probe, 'step_events', {}), _probe.room_fails, _probe.last_pos), ({_event: 1}, 0, _actual), 'not a bag fail, the bot where it stands')


class Skirmish(T.ExploreIO):
    def __init__(self, seconds, foot):
        self.bot = self.args = self
        self.foot_campaign = foot
        self.seconds, self.elapsed = seconds, 0

    def in_fight(self, now):
        return self.elapsed < self.seconds

    def alive(self):
        return True

    async def sleep(self, seconds):
        self.elapsed += seconds


for seconds, foot, expected in [(3, True, 3), (90, True, 12), (0, True, 0), (20, False, 0)]:
    combat = Skirmish(seconds, foot)
    T.asyncio.run(combat.finish_skirmish())
    eq(combat.elapsed, expected, 'bounded combat pause only in continuous walks')
combat = Skirmish(300, True)
for _ in range(15):
    T.asyncio.run(combat.finish_skirmish())
eq(combat.elapsed, 12, 'fifteen steps under continuous attack share one wait')
combat.seconds = 0
T.asyncio.run(combat.finish_skirmish())
combat.seconds = 15
T.asyncio.run(combat.finish_skirmish())
eq(combat.elapsed, 15, 'a new attack gets its own wait after combat ends')
combat.seconds = 300
combat.alive = lambda: combat.elapsed < 16
T.asyncio.run(combat.finish_skirmish())
eq(combat.skirmish_seconds, 16, 'stop the new wait immediately on death')


# ---------------------------------------------------------------- the campaign's story bot (matrix 51116573334)
def _foe(x, y, on=True, at=(100, 100)):
    return {'name': 'Ghoul', 'x': x, 'y': y, 'z': 7, 'dist': max(abs(x - at[0]), abs(y - at[1])), 'onMe': on}


_three = [_foe(101, 100), _foe(99, 100), _foe(100, 102)]
eq(TC.story_retreat_due('shield', 100, 71, 100, _three, True), None, 'three beside it, 71 % shield: it fights')
eq(TC.story_retreat_due('shield', 100, 70, 100, _three, True), 'pack', 'at 70 %: it steps back before it is surrounded')
eq(TC.foot_retreat_due('shield', 100, 70, 100, [], [], 14.0), None, 'the shared rule alone stayed there')
eq(TC.story_retreat_due('melee', 70, 0, 100, _three, True), 'pack', 'another role: its health')
eq(TC.story_retreat_due('shield', 100, 100, 100, [_foe(100 + d, 101) for d in (-2, -1, 0, 1, 2)], True), 'pack', 'five beside it: at any pool')
eq(TC.story_retreat_due('shield', 100, 55, 100, [_foe(104, 100), _foe(105, 100)], True), 'mana', 'two shooters on it and half the shield gone')
eq(TC.story_retreat_due('shield', 100, 55, 100, [_foe(104, 100), _foe(105, 100, on=False)], True), None, 'one on it: the potions keep up')
eq(TC.story_retreat_due('shield', 100, 56, 100, [_foe(104, 100), _foe(105, 100)], True), None, 'over STORY_POOL')
# O1190: 38 of 51 Act I deaths had five or more aiming at the bot and fewer than five beside it (Chitterkins hit from afar)
_far = [_foe(105, 95 + i) for i in range(9)]
eq(TC.story_retreat_due('shield', 100, 100, 100, _far[:7], True), None, 'seven shooters, a full shield: it fights')
eq(TC.story_retreat_due('shield', 100, 100, 100, _far[:8], True), 'pack', 'STORY_SWARM aiming at it: at any pool')
eq(TC.story_retreat_due('shield', 100, 70, 100, _far[:3], True), 'pack', 'three shooters at 70 %: as three beside it')
eq(TC.story_retreat_due('shield', 100, 100, 100, [dict(f, onMe=False) for f in _far], True), None, 'nine that aim at another bot: none')
eq([TC.story_retreat_due('shield', 100, 10, 100, f, y) for f, y in ((None, True), ([], True), (_three, False))], [None] * 3,
   'no answer, no monster or no fight: the shared rule decides')
eq([TC.foot_rested('pack', h, m, 100) for h, m in ((100, 69), (79, 100), (80, 70))], [False, False, True], 'a pack retreat waits for both pools')


class StoryFight(StalePosRetreatProbe):
    """a story bot with an `!tester foes` answer in hand"""
    cls, foes = 'Mystic', []

    def __init__(self, trail=3):
        StalePosRetreatProbe.__init__(self)
        self.trail, self.tallied = [(1, 0)] * trail, []

    def foes_now(self):
        return self.foes

    def tally_count(self, key):
        self.tallied.append(key)

    def casting(self, now=None):   # the bot's own: no spell being cast
        return False


_nav_was, T.NAV.nav = T.NAV.nav, None
T.TE.step_pause = lambda rng: (0, False)
try:
    # the retreat asks the story's rule, and only for the story
    _sf = StoryFight()
    _sf.foes, _sf.mana, _sf.hit_at = _three, 65, _sf.clock
    eq(T.asyncio.run(_sf.retreat_if_due()), True, 'a pack beside it at 65 %: back along its trail')
    eq((_sf.sent[:3], _sf.step_events.get('retreat pack')), ([(-1, 0)] * 3, 1), 'three steps out, noted')
    _sf = StoryFight()
    _sf.foes, _sf.mana, _sf.hit_at, _sf.only = _three, 65, _sf.clock, 'foot'
    eq((T.asyncio.run(_sf.retreat_if_due()), _sf.sent), (False, []), 'the foot walk keeps the shared rule')

    # 51841746256: each hold took a minute. The third retreat began
    # immediately after the second because the first start had expired.
    _holds = StoryFight()
    _holds.foes = _three * 2
    for _expected in (True, True, False):
        _holds.hit_at, _holds.trail = _holds.clock, [(1, 0)] * 2
        eq(T.asyncio.run(_holds.retreat_if_due()), _expected, 'limit consecutive minute-long pack holds')
    _holds.mana = 1
    eq(T.asyncio.run(_holds.retreat_if_due()), True, 'critical shield can still escape after consecutive holds')
    _holds.clock += TC.FOOT_RETREAT_SPAN
    _holds.hit_at, _holds.trail = _holds.clock, [(1, 0)] * 2
    eq(T.asyncio.run(_holds.retreat_if_due()), False, 'O1266: healthy after three retreats on one spot, their number alone sends it back no more')
    _holds.clock += TC.PRESS_SPAN
    _holds.hit_at, _holds.trail = _holds.clock, [(1, 0)] * 2
    eq(T.asyncio.run(_holds.retreat_if_due()), True, 'ordinary retreats resume after the window')

    # distance
    _kf = StoryFight()
    _kf.foes = [_foe(101, 100)]
    eq((T.asyncio.run(_kf.keep_distance()), _kf.sent, _kf.trail), (True, [(-1, 0)], [(1, 0)] * 2), 'a monster at its side: one step back the way it came')
    eq((T.asyncio.run(_kf.keep_distance()), len(_kf.sent)), (False, 1), 'not two steps at once (STORY_KITE_GAP)')
    eq((_kf.tallied, _kf.retreating), (['move:kite'], False), 'counted, and no retreat left open')
    _kf.clock += TC.STORY_KITE_GAP
    eq((T.asyncio.run(_kf.keep_distance()), len(_kf.sent)), (False, 1), 'two tiles away: it stands and casts')
    for _what, _set in [('a melee class stays', {'cls': 'Templar'}), ('another walk stays', {'only': 'foot'}), ('a check stays', {'foot_campaign': False}),
                        ('a retreat goes on', {'retreating': True}), ('the steps of one fight are bounded', {'kite_n': TC.STORY_KITE_STEPS, 'kite_at': 8.0}),
                        ('no answer: no step', {'foes': []})]:
        _kf = StoryFight()
        _kf.foes = [_foe(101, 100)]
        for _k, _v in _set.items():
            setattr(_kf, _k, _v)
        eq((T.asyncio.run(_kf.keep_distance()), _kf.sent), (False, []), _what)
    _kf = StoryFight()
    _kf.foes, _kf.kite_n, _kf.kite_at = [_foe(101, 100)], TC.STORY_KITE_STEPS, _kf.clock - TC.STORY_KITE_REST - 1
    eq((T.asyncio.run(_kf.keep_distance()), _kf.kite_n), (True, 1), 'a new fight: the count begins anew')
    _kf = StoryFight()
    _kf.foes = [_foe(101, 100), _foe(99, 100)]
    eq((T.asyncio.run(_kf.keep_distance()), _kf.sent), (False, []), 'a monster on the way back: no step into it')

    # review of #870: a boss that follows its only target pushed the bot 43 tiles off in 180 s, the count began anew every 20 s
    class _Open:
        def walkable(self, p):
            return True

        def is_door(self, p):
            return False

    def _duel(secs, trail):
        kf = StoryFight(trail)
        kf.boss, far, steps = (101, 100), 0, []

        async def step(todo, allow_jump=False):
            x, y, z = kf.last_pos
            kf.last_pos = (x + todo[0][0], y + todo[0][1], z)
            return 1, None
        kf.last_pos, kf.walk = (100, 100, 7), step
        for sec in range(secs):
            kf.clock += 1.0
            kf.foes = [_foe(kf.boss[0], kf.boss[1], at=kf.last_pos)]
            if T.asyncio.run(kf.keep_distance()):
                steps.append(sec)
            (x, y, _), (bx, by) = kf.last_pos, kf.boss
            while max(abs(bx - x), abs(by - y)) > 1:
                bx, by = bx + (x > bx) - (x < bx), by + (y > by) - (y < by)
            kf.boss = (bx, by)
            far = max(far, abs(x - 100), abs(y - 100))
        return kf, far, steps
    T.NAV.nav = _Open()
    for _trail in (0, 12):
        _kf, _far, _steps = _duel(300, _trail)
        eq((_far <= TC.STORY_KITE_LEASH, len(_steps) >= TC.STORY_KITE_STEPS, len(_kf.trail) <= TC.FOOT_RETREAT_STEPS * 2), (True, True, True),
           '300 s on one boss, trail %d: %d tiles off, %d steps' % (_trail, _far, len(_steps)))
    # at the leash and surrounded: the retreat still takes it out
    for _why in ('step', 'retreat'):
        _kf = StoryFight()
        _kf.fight_from, _kf.mana, _kf.hit_at = (100 + TC.STORY_KITE_LEASH, 100, 7), 65, _kf.clock
        _kf.foes = [_foe(101, 100), _foe(101, 101), _foe(101, 99)]
        if _why == 'step':
            T.asyncio.run(_kf.keep_distance())
            eq([s for s in _kf.sent if s[0] < 0], [], 'at the leash: no step farther, along it at most')
    eq((T.asyncio.run(_kf.retreat_if_due()), _kf.sent[:3]), (True, [(-1, 0)] * 3), 'the leash holds no retreat')
    _kf = StoryFight()
    _kf.fight_from = (150, 100, 7)
    T.asyncio.run(_kf.walk([(1, 0)]))
    eq(_kf.fight_from, None, 'its own step to a target: the next fight has its own place')
finally:
    T.TE.step_pause, T.NAV.nav = _pace, _nav_was

# a fresh answer only
_fb = _ty678.SimpleNamespace(args=_ty678.SimpleNamespace(only='story', foot_campaign=True), helper={'foes': {'foes': _three + ['x']}}, foes_at=0.0)
_fio = T.ExploreIO.__new__(T.ExploreIO)
_fio.bot, _fio.now = _fb, lambda: T.FOES_FRESH
eq((_fio.foes_now(), _fio.foes_on()), (_three, 3), 'the monsters of the answer')
_fio.now = lambda: T.FOES_FRESH + 0.1
eq((_fio.foes_now(), _fio.foes_on()), (None, 0), 'an old answer is none')
# O1190: the story bot asks for the monsters on the road too, so it stops for those that aim at it before the first hit; no other bot does
_fight_on, T.FIGHT['on'] = T.FIGHT['on'], True
for _only, _foot, _want in (('story', True, 1), ('foot', True, 0), ('story', False, 0)):
    _said = []
    _road = SimpleNamespace(args=SimpleNamespace(only=_only, foot_campaign=_foot), in_fight=lambda now: False, foes_ask=0.0, foes_at=0.0,
                            video=lambda: False, say=_said.append, helper={})
    T.TesterBot.fight_view(_road, 100.0)
    T.TesterBot.fight_view(_road, 100.5)
    eq(len(_said), _want, 'asks on the road: %s' % _only)
T.FIGHT['on'] = _fight_on
_fio.trail, _fio.skirmish_holds, _fio.retreat_fail_until = [(1, 0)], 2, 99.0
_fio.forget_fight()
eq((_fio.trail, _fio.skirmish_holds, _fio.retreat_fail_until, _fio.bot.retreat_boxed), ([], 0, 0.0, None), 'after a flee nothing of the lost fight is left')


# pull few: the story fights on where it stands while two or more are on it; every other walk keeps its 12 s
class StorySkirmish(Skirmish):
    def __init__(self, seconds, on, only='story'):
        Skirmish.__init__(self, seconds, True)
        self.only, self.on = only, on

    def under_attack(self):
        return self.in_fight(0)

    def foes_on(self):
        return self.on

    async def keep_distance(self):
        return False

    async def retreat_if_due(self):
        return False


for _secs, _on, _only, _want in [(300, 3, 'story', TC.STORY_SKIRMISH), (300, 1, 'story', 12), (20, 3, 'story', 20), (300, 3, 'foot', 12)]:
    combat = StorySkirmish(_secs, _on, _only)
    T.asyncio.run(combat.finish_skirmish())
    eq(combat.elapsed, _want, 'the fight before the next step: %s, %d on it' % (_only, _on))


# in tow: after one wait it walks on only while the same few follow it (matrix 51680016384: 16 on it at a death in Act I)
def _tow(ons, only='story'):
    """the waits of one walk: ons[i] monsters on the bot before step i -> the steps it fought before"""
    combat, fought = StorySkirmish(10 ** 6, ons[0], only), []
    for i, on in enumerate(ons):
        combat.on, before = on, combat.elapsed
        T.asyncio.run(combat.finish_skirmish())
        if combat.elapsed > before:
            fought.append(i)
    return fought


eq(_tow([2] * 14), [0, 6, 12], 'the same two behind it: again every STORY_TOW steps, never before each step')
eq(_tow([2, 2, 2, 3, 3, 4]), [0, 3, 4, 5], 'one more on it: it fights before the next step, and with three it takes no step')
# O1190: with a pack on it the fight comes before the way, but a pack it cannot thin does not hold it for ever
eq(_tow([3] * 14), [0, 1, 2, 8], 'a pack that gets no smaller: STORY_HOLDS fights in a row, then every STORY_TOW steps')
eq(_tow([9, 7, 5, 4, 3, 2, 1, 0]), [0, 1, 2, 3, 4], 'a pack that gets smaller: it fights until fewer than three are left')
combat = StorySkirmish(5, 4)
combat.under_attack = lambda: True
T.asyncio.run(combat.finish_skirmish())
eq(combat.elapsed, 12, 'four that aim at it and never hit it: 12 s, no more')
eq(_tow([1] * 14), [0], 'one follower: it walks on')
eq(_tow([5, 6, 7, 8], 'foot'), [0], 'another walk waits once')


# the backpack: one opcode a message is all the engine reads, so every packet goes on its own; the story sends the use alone
for _only, _want in [('story', [TC.use_packet((0xFFFF, 3, 0), 1988)]), ('foot', TC.open_bag_messages(1988)), (None, TC.open_bag_messages(1988))]:
    _args = A()
    _args.only, _args.foot_campaign = _only, _only is not None
    _bb = T.TesterBot(12, dict(bot), _args, 1, T.Results(1), {'rotation': [], 'heal': None})
    _bb.conn, _bb.cid, _bb.alive, _bb.died = KC(), 0x1000000c, True, False
    T.asyncio.run(T.ExploreIO(_bb, {'stop': False, 'until': 1e12}).open_bag(1988))
    eq(_bb.conn.out, _want, 'the packets that open the backpack: %s' % _only)

# the death record: the server's, one that comes late, and none
_REC = {'pos': {'x': 900, 'y': 901, 'z': 8}, 'level': 37, 'health': 55, 'maxHealth': 400, 'mana': 0, 'maxMana': 900,
        'worn': [{'slot': 'armor', 'id': 3, 'name': 'Robe'}], 'potions': [{'id': 7620, 'name': 'mana potion', 'n': 4}],
        'near': 4, 'onMe': 3, 'foes': 6, 'foeNames': {'Ghoul': 6}, 'by': [['Ghoul', 3, 210]]}
_LINE = '[tester-helper] death ' + json.dumps(_REC)
_was = T.WORLDWALK.get('foot')


def _dying(only='story'):
    args = A()
    args.only, args.foot_campaign = only, True
    res = T.Results(1)
    res.activity = io.StringIO()
    b = T.TesterBot(19, dict(bot), args, 1, res, {'rotation': [], 'heal': None})
    b.last, b.died, b.health, b.last_pos = 'worldwalk', False, 40, (1, 2, 7)
    T.WORLDWALK['foot'] = {b.name: {'state': {'current': 'act:ato1:kill'}}}
    return b, T.WORLDWALK['foot'][b.name]['state'], res


try:
    _db, _st, _res = _dying()
    _db.on_text(_LINE)
    _db.on_death()
    _e = _st['death_log'][0]
    eq((_e['source'], _e['target'], _e['pos'], _e['health'], _e['mana'], _e['worn'][0]['name'], _e['potions'][0]['n'], _e['near'], _e['by']),
       ('server', 'act:ato1:kill', [900, 901, 8], 55, 0, 'Robe', 4, 4, [['Ghoul', 3, 210]]), 'the server\'s record in the bot\'s state')
    ok('wore armor Robe; potions 4 mana potion; 4 monsters near, 3 on it, 6 in view (6 Ghoul); hit by Ghoul 3x 210 (server)'
       in _res.activity.getvalue(), 'and in the activity log: ' + _res.activity.getvalue())
    _db, _st, _res = _dying()
    _db.on_death()
    eq((_st['death_log'][0]['source'], _st['death_log'][0]['worn'], _st['death_log'][0]['pos']), ('bot', None, [1, 2, 7]),
       'no record: the bot\'s own view, the rest unknown')
    ok('wore unknown; potions unknown' in _res.activity.getvalue(), 'unknown is said, never "nothing"')
    _db.on_text(_LINE)
    eq((len(_st['death_log']), _st['death_log'][0]['source'], _st['death_log'][0]['near']), (1, 'server', 4), 'a late record fills the same entry')
    ok('death record: at 900,901,8' in _res.activity.getvalue(), 'and is logged')
    # O1343: the hour and the place of every death, and whether the act was already done by the server's record
    for _dead, _closed in ((False, False), (True, False), (True, True)):   # closed: the boss's row is written, the walk still reads the experience
        _db, _st, _res = _dying()
        if _dead:
            T.TWW.boss_over(_db, _st, {'key': 'act:ato1:kill', 'n': 'Grael'}, {}, {'acts': 3, 'bosses': 3}, 'on the way')
        if _closed:
            _st.pop('boss_dead')
        _db.on_death()
        _db.on_text(_LINE)
        _e = _st['death_log'][0]
        ok(_re.fullmatch('[0-2][0-9]:[0-5][0-9]:[0-5][0-9]', _e.get('clock') or ''), 'the hour stays with a late record: %r' % (_e.get('clock'),))
        _say = [l for l in T.TWW.report_lines(dict(T.TWW.new_state([], {}), death_log=[dict(_e, bot='X')])) if l.startswith('death of X')]
        eq((len(_say), 'at %s' % _e.get('clock') in _say[0], '900,901,8' in _say[0], 'after the act was done' in _say[0]), (1, True, True, _dead), 'the report: %s' % _say)
    _db, _st, _res = _dying('foot')
    _db.on_text(_LINE)
    _db.on_death()
    eq(('death_log' in _st, 'wore' in _res.activity.getvalue()), (False, False), 'no other run records it')
finally:
    T.WORLDWALK['foot'] = _was
eq(T.TesterBot(20, dict(bot, balance=61725), A(), 1, T.Results(1), {'rotation': [], 'heal': None}).story_gold, 61725, 'the setup\'s test gold is known to the bot')


# O1266: the Warrior of 2026-12-28, 23:09 to 23:11, in the real beat: 17 monsters on it, 95 damage a second, 20 of 160 mana, 170 health potions
def _varn_bot(health, mana, rate, on=17, cls='Warrior', only='story'):
    args = A()
    args.only, args.foot_campaign, args.no_nav = only, True, False
    r = T.Results(1)
    r.activity = io.StringIO()
    b = T.TesterBot(31, dict(bot, **{'class': cls, 'level': 25}), args, 1, r, {'rotation': [
        {'words': 'kah spir', 'group': 'attack', 'mana': 20, 't5': 3.0, 'cooldown': 6000, 'groupcooldown': 2000},
        {'words': 'kah brak', 'group': 'attack', 'mana': 10, 't5': 1.0, 'cooldown': 2000, 'groupcooldown': 2000}],
        'heal': {'words': 'exura x', 'group': 'healing', 'mana': 20, 'cooldown': 1000, 'groupcooldown': 1000}})
    b.conn, b.cid, b.stay, b.level, b.alive, b.died, said = C(), 0x1000001f, True, 25, True, False, []
    b.say = lambda text, kind=1: said.append(text)
    b.health, b.health_max, b.mana, b.mana_max = health, 556, mana, 160
    b.helper['info'] = {'potions': {'health': 266, 'mana': 268}}
    b.helper['foes'] = {'foes': [{'id': i + 1, 'name': 'Chitterkin', 'x': 104, 'y': 100 + i % 5, 'dist': 4, 'onMe': True, 'hp': 100} for i in range(on)], 'aim': 1}
    b.foes_at = b.hit_at = 1000.0
    b.hits = [(1000.0 - n, rate, 'Chitterkin') for n in range(10)]
    return b, said, r


def _drank(b):
    return [struct.unpack_from('<H', p, 6)[0] for p in b.conn.sent if p[:1] == b'\x84']


for _hp, _mana, _rate, _on, _want, _what in (
        (70, 20, 95, 17, [268], 'its health lasts and it cannot pay an area attack: mana'),
        (40, 20, 95, 17, [266], 'its health is low: health'),
        (70, 5, 148, 24, [266], 'at 148 a second no potion can go to the mana'),
        (70, 60, 95, 17, [266], 'the area attack is paid: health as before')):
    _vb, _vs, _vr = _varn_bot(_hp, _mana, _rate, _on)
    _vb.keep_alive(1000.1)
    eq(_drank(_vb), _want, _what)
_vb, _vs, _vr = _varn_bot(45, 7, 145, 21)
_vb.cures = [(995.0, 1210.0)]
_vb.keep_alive(1000.1)
ok('!tester town' not in _vs, 'O1315: 145 a second against 121 cured, 45 %: 10.4 s left, no flee')
_vb.cures = [(995.0, 1190.0)]
_vb.keep_alive(1000.4)
eq((_vs[-1], len(_vb.flee_log), _vb.last_resort[1], _vr.d['behaviours']['flee']['tried']), ('!tester town', 1, 'losing', 1),
   'the next beat with less cure: 9.6 s left, it leaves for the temple, and the report counts the flee')
ok('(losing' in _vr.activity.getvalue(), 'the log names the reason')
ok('mean of 10 s 145.0, cured 119.0, net 26.0; peak of 3 s ' in _vr.activity.getvalue() and '556 most health' in _vr.activity.getvalue(), 'the line has the numbers of the rule: ' + _vr.activity.getvalue()[-300:])
_vb, _vs, _vr = _varn_bot(45, 7, 145, 21)
_vb.look_from = 1000.05
_vb.keep_alive(1000.1)
ok('!tester town' not in _vs, 'the damage of the place it left sends nobody away')
_vb, _vs, _vr = _varn_bot(50, 7, 145, 21)
_vb.keep_alive(1000.1)
ok('!tester town' not in _vs, 'at half its health no flee')
# O1315: a cure it had no time to drink. The Warrior of 2026-12-30, 09:13:17 (Act I, level 30, 657 health, 80 plain potions): 80 to 34 % in about a second, 375 damage
# in 10 s, 348 of it in the last 3 s, four Chitterkins and a Dwarf Geomancer; the split of the 348 into four even hits is ours, the log has only the sums
def _burst(hits, health, level=30, top=657, pot=0, since=None, cures=(), now=1000.1):
    b, said, r = _varn_bot(health, 100, 0, 5)
    b.level, b.health_max, b.hits, b.cures, b.low_since = level, top, list(hits), list(cures), since
    b.helper['info']['potions']['health_level'] = pot
    b.keep_alive(now)
    return b, said, r


_four = [(995.0, 27, 'Dwarf Geomancer')] + [(999.2 + 0.2 * n, 87, 'Chitterkin') for n in range(4)]
_vb, _vs, _vr = _burst(_four, 34)
eq((TC.losing(37.5, 2.0, 34, 657), _drank(_vb), '!tester town' in _vs), (True, [266], False), '80 to 34 % in a second: it drinks, it does not leave')
eq(_burst(_four, 34, since=997.0)[1][-1:], ['!tester town'], 'three seconds under the mark and still losing: the cure it really gets counts, it leaves')
# the next hit comes at once: 34 to 21 %, 138 health against two hits of 87. It leaves in that beat, whatever it could drink
_vb.health, _vb.hits, _vb.hit_at = 21, _four + [(1000.3, 87, 'Chitterkin')], 1000.3
_vb.foes_at = 1000.3
_vb.keep_alive(1000.4)
eq(_vs[-1:], ['!tester town'], '80 to 34 to 21 %: under two hits like the last ones it does not wait')
eq(_burst([(999.9, 302, 'one')], 34)[1][-1:], ['!tester town'], '80 to 34 % by one hit: 223 health, two of 302 end it, it leaves at once')
eq(_burst([(995.0, 27, 'x')] + [(999.2 + 0.2 * n, 120, 'x') for n in range(4)], 40)[1][-1:], ['!tester town'], '160 a second at the peak against 154: no potion holds that')
# the two flees of the extra round (Act IV, level 240, plain potions): the Warrior at 08:31:27, the Ranger at 08:33:10 with its shield gone
for _hp, _top, _mean, _peak, _cured, _n in ((36, 5733, 474.4, 702.7, 246.5, 28), (23, 3934, 451.5, 803.7, 245.7, 47)):
    _k = _n // 2
    _new, _old = [(998.0 + 0.1 * i, _peak * 3 / _k, 'Energetic Book') for i in range(_k)], [(991.0 + 0.1 * i, (_mean * 10 - _peak * 3) / _k, 'Burning Book') for i in range(_k)]
    eq(_burst(_old + _new, _hp, 240, _top, 0, 1000.0, [(995.0, _cured * 10)])[1][-1:], ['!tester town'], 'a flee of the extra round stays: %d %%, peak %s' % (_hp, _peak))
# O1266: the Ranger of 2026-12-29, 00:31:38 to 00:31:49, among five: (health, mana, damage a second, monsters) -> the potion, the flee
for _hp, _mana, _rate, _on, _want, _flees in ((74, 0, 124, 5, 266, False), (90, 0, 124, 5, 268, False), (74, 130, 124, 5, 268, False), (74, 0, 124, 2, 268, False), (60, 0, 176, 5, 266, False), (49, 0, 176, 5, 266, True)):
    _vb, _vs, _vr = _varn_bot(_hp, _mana, _rate, _on, 'Ranger')
    _vb.level, _vb.health_max, _vb.mana_max, _vb.shield_on = 46, 690, 735, lambda: True
    _vb.helper['info']['potions']['health_level'] = 0   # 124 plain ones, the best of its level
    _vb.keep_alive(1000.1)
    eq((_drank(_vb), '!tester town' in _vs), ([_want], _flees), 'a Ranger at %d %% health, %d mana, %d a second of %d' % (_hp, _mana, _rate, _on))
    ok('%d %% health' % _hp in _vr.activity.getvalue(), 'the log has the health at the potion')
# O1315: the Ranger of 2026-12-30, 08:06:12 to 08:06:27 (Act IV, level 245, 4104 health, 3700 mana by what its potions gave), 722 damage a second of seven books and a
# boss: (seconds before the flee, health, mana percent) -> the potion. It drank mana at every one of them but 61, 66 and 46 % and left with 197 health potions
_line = ((15, 100, 3, 268), (14, 79, 0, 266), (13, 80, 0, 266), (12, 61, 0, 266), (10, 72, 0, 266), (9, 72, 6, 266), (8, 72, 5, 266), (7, 72, 16, 268), (5, 74, 3, 266),
         (4, 66, 0, 266), (3, 93, 0, 268), (1, 79, 0, 266), (0, 46, 0, 266))
for _cls in ('Ranger', 'Mystic'):
    _pools = None
    for _ago, _hp, _mana, _want in _line:
        _vb, _vs, _vr = _varn_bot(_hp, 37 * _mana, 722, 7, _cls)
        _vb.level, _vb.health_max, _vb.mana_max, _vb.shield_on = 245, 4104, 3700, lambda: True
        _vb.helper['info']['potions']['health_level'] = 200
        _pools = _vb.pool_hist = TC.pool_push(_pools, 1000.1 - _ago, _hp, 4104, 37 * _mana)
        if not _ago:
            _vb.cures = [(995.0, 1765.0)]   # its health alone: 176.5 a second
            eq(TC.losing(722.0, 176.5, 46, 4104), True, 'by its health alone it had 3.5 s')
        _vb.keep_alive(1000.1)
        eq((_drank(_vb), '!tester town' in _vs), ([_want], False), 'a %s %d s before that flee: %d %% health, %d %% mana' % (_cls, _ago, _hp, _mana))
# a line a second while the shield is empty, with the potion of that second; nothing while it holds
_vb, _vs, _vr = _varn_bot(60, 37, 300, 5, 'Ranger')
_vb.level, _vb.health_max, _vb.mana_max, _vb.shield_on = 245, 4104, 3700, lambda: True
_vb.helper['info']['potions']['health_level'] = 200
for _i in range(9):
    _vb.foes_at = _vb.hit_at = 1000.0 + _i / 4
    _vb.mana = 37 if _i < 7 else 3000
    _vb.keep_alive(1000.1 + _i / 4)
_rows = [x for x in _vr.activity.getvalue().splitlines() if 'empty shield' in x]
eq(([x.split('empty shield: ')[1] for x in _rows]), ['health 60 % of 4104, mana 37 of 3700, shield kept, 5 on it; drank in this second: health'] * 2, 'the seconds with an empty shield')
_tb, _tl = SimpleNamespace(), []
for _i in range(0, 244):
    _s = _i / 4
    _tl.append(TC.time_push(_tb, _s, 20 <= _s < 30, _s < 20, (int(min(_s, 45)), 0, 7)))
eq([x for x in _tl if x], ['time spent: fight 20 s, way 17 s, retreat 10 s, wait 13 s'], 'a minute by what it was spent on')
# the shield of the same bot gone at once: a real loss is still left
_vb, _vs, _vr = _varn_bot(46, 0, 1152, 7, 'Ranger')
_vb.level, _vb.health_max, _vb.mana_max, _vb.shield_on = 245, 4104, 3700, lambda: True
_vb.pool_hist = [(990.0, 4104 + 2000.0), (1000.0, 0.46 * 4104)]
_vb.keep_alive(1000.1)
ok('!tester town' in _vs, 'both pools gone in ten seconds: it leaves')
# the Warrior's second death, 00:27:13: level 27, 587 health, 276 plain potions, 18 on it at 174 a second; its cure is 152
for _hp, _rate, _flees in ((89, 174, False), (49, 174, True), (49, 20, False)):
    _vb, _vs, _vr = _varn_bot(_hp, 20, _rate, 18)
    _vb.level, _vb.health_max = 27, 587
    _vb.helper['info']['potions']['health_level'] = 0
    _vb.keep_alive(1000.1)
    eq('!tester town' in _vs, _flees, 'the Warrior at %d %% health, %d a second' % (_hp, _rate))
# the Mystic of 2026-12-29, 01:03:09: level 80, 728 health, mana gone, four Werewolves at 277 a second, plain potions (level 0) in the bag
for _held, _rate, _hp, _want, _flees in ((0, 277, 95, 268, False), (0, 277, 49, 266, True), (0, 120, 70, 266, False), (50, 277, 50, 266, False), (50, 277, 60, 268, False)):
    _vb, _vs, _vr = _varn_bot(_hp, 0, _rate, 4, 'Mystic')
    _vb.level, _vb.health_max, _vb.mana_max, _vb.shield_on = 80, 728, 2562, lambda: True
    _vb.helper['info']['potions']['health_level'] = _held
    _vb.keep_alive(1000.1)
    eq((_drank(_vb), '!tester town' in _vs), ([_want], _flees), 'a Mystic with potions of level %d at %d %% health, %d a second' % (_held, _hp, _rate))
eq(TC.parse_stats_all(_stats663)[:2], TC.parse_stats(_stats663), 'the most health comes with the mana')
_free, _cap = TC.parse_caps(_stats663)   # O1327
ok(0 <= _free <= _cap and _stats663.find(struct.pack('<II', _free, _cap)) > 0, 'the free and the whole capacity of the same packet')
eq(TC.parse_caps(b'\xa0\x00'), None, 'no whole packet: none')
_cb, q.loot_left = q, 0
T.TWW.OWN_GOLD[0] = True
_cb.on_text('Autoloot: no room or capacity, left in the loot bag.')
T.TWW.OWN_GOLD[0] = False
eq(getattr(_cb, 'loot_left', 0), 1, 'a kill whose loot stayed behind is counted')


for f in FAILS:
    print('FAIL ' + f)
print('testers_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
