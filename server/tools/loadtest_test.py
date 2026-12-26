#!/usr/bin/env python3
"""Tests of loadtest.py: why a bot did not enter the game, the grouped report lines, the bots' password hashes, the
spread over temples and hunting areas.

Run: python3 -I server/tools/loadtest_test.py (standard library only; a fake login server on 127.0.0.1)."""
import asyncio
import base64
import contextlib
import hashlib
import io
import json
import os
import re
import sqlite3
import struct
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loadtest as lt  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


# ---------------------------------------------------------------- failure reasons
eq(lt.failure_reason('login server: waiting for the character list', asyncio.TimeoutError()),
   'timeout at login server: waiting for the character list', 'a timeout names the step')
eq(lt.failure_reason('game server: waiting for the challenge', asyncio.IncompleteReadError(b'', 2)),
   'connection closed by the server without a message at game server: waiting for the challenge', 'closed without a message')
eq(lt.failure_reason('login server: connect', ConnectionRefusedError(111, 'Connection refused')),
   'ConnectionRefusedError: Connection refused at login server: connect', 'refused connection')
eq(lt.failure_reason('x', RuntimeError('game refused: Too many players online. You are at place 12 on the waiting list.')),
   'game refused: Too many players online. You are at place N on the waiting list.', 'numbers folded, so equal causes group')
eq(lt.failure_reason('x', RuntimeError('waiting list (server full)')), 'waiting list (server full)', 'own text kept')

groups = lt.group_reasons([('A', 'r1'), ('B', 'r2'), ('C', 'r1'), ('D', 'r1'), ('E', 'r1'), ('F', 'r2'), ('G', 'r0')])
eq(groups[0], (4, 'r1', ['A', 'C', 'D']), 'most frequent first, three names')
eq(groups[1], (2, 'r2', ['B', 'F']), 'second')
eq(groups[2], (1, 'r0', ['G']), 'last')
eq(lt.group_reasons([]), [], 'nothing failed')

eq(lt.disconnect_text(b'\x14' + lt.string('You have been kicked.\nBye')), 'You have been kicked. Bye', 'kick text')
eq(lt.disconnect_text(b'\x0b' + lt.string('Too many logins')), 'Too many logins', '0x0B text')
eq(lt.disconnect_text(b'\x0a\x00\x00'), None, 'not a disconnect message')
eq(lt.disconnect_text(b'\x14\xff'), None, 'too short')

# ---------------------------------------------------------------- password hashes as the website writes them
h = lt.password_hash('loadbot', 1000)
parts = h.split('$')
eq(len(parts), 4, 'four parts')
eq(parts[0:2], ['pbkdf2-sha256', '1000'], 'scheme and iterations')
salt, key = base64.b64decode(parts[2]), base64.b64decode(parts[3])
eq((len(salt), len(key)), (16, 32), '16-byte salt, 32-byte key')
eq(key, hashlib.pbkdf2_hmac('sha256', b'loadbot', salt, 1000, 32), 'the key verifies')
eq(lt.password_hash('loadbot', 0), hashlib.sha1(b'loadbot').hexdigest(), '0 iterations: the old SHA-1')

a = lt.parse(['setup'])
eq(a.hash_iterations, 120000, 'default iterations = the server default')
eq(lt.parse(['run', '--login-timeout', '30']).login_timeout, 30.0, '--login-timeout')

# ---------------------------------------------------------------- --spread: temples and hunting areas of chaos_poi.lua
POI = """return {
	marks = {
		{k = "temple", x = 100, y = 200, z = 7, n = "Temple of A", r = 0},
		{k = "depot", x = 1, y = 2, z = 7, n = "Depot", r = 0},
		{k = "temple", x = 300, y = 400, z = 6, n = "Temple of B", r = 0},
		{k = "hunt", x = 1000, y = 2000, z = 8, n = "Hunting: Rat (level 1-10)", r = 1},
		{k = "hunt", x = 3000, y = 4000, z = 9, n = "Hunting: Wolf (level 10-20)", r = 1},
		{k = "hunt", x = 5000, y = 6000, z = 10, n = "Hunting: Bear (level 20-30)", r = 1},
	},
}"""
marks = lt.poi_marks(POI)
eq(len(marks), 5, 'temples and hunts only')
eq(marks[0], ('temple', 100, 200, 7), 'first mark')
eq([m[1] for m in lt.poi_marks(POI, 15) if m[0] == 'hunt'], [1000, 3000], 'areas above the level left out')
eq(len(lt.poi_marks(POI, 0)), 5, '0: every area')
pos = lt.spread_positions(marks, 9, 1 / 3.0)
eq(len(pos), 9, 'one position per bot')
eq(pos, lt.spread_positions(marks, 9, 1 / 3.0), 'deterministic')
for i, (x, y, z) in enumerate(pos[:3]):
    t = [(100, 200, 7), (300, 400, 6)][i % 2]
    eq(z == t[2] and abs(x - t[0]) <= 5 and abs(y - t[1]) <= 5, True, 'bot %d round its temple' % i)
for i, (x, y, z) in enumerate(pos[3:]):
    h = [(1000, 2000, 8), (3000, 4000, 9), (5000, 6000, 10)][i % 3]
    eq(z == h[2] and abs(x - h[0]) <= 3 and abs(y - h[1]) <= 3, True, 'bot %d in its hunting area' % (i + 3))
eq(all(p[2] in (8, 9, 10) for p in lt.spread_positions(marks, 4, 0)), True, 'town share 0: all hunting')
try:
    lt.spread_positions([('temple', 1, 1, 7)], 3, 0.5)
    eq('no error', 'ValueError', 'no hunting marks')
except ValueError:
    eq(True, True, 'no hunting marks')
eq(lt.parse(['setup', '--health', '60000']).health, 60000, '--health')
eq(lt.parse(['run', '--hunt']).hunt, True, '--hunt')
eq(lt.parse(['run']).hunt, False, 'no --hunt')

# ---------------------------------------------------------------- storms and spam (server/README.md "Stress test")
a = lt.parse(['run', '--reconnect', '5,25', '--drop', '0.3', '--abort', '0.15', '--pm', '4', '--party', '9'])
eq(a.reconnect, (5.0, 25.0), '--reconnect MIN,MAX')
eq((a.drop, a.abort, a.pm, a.party), (0.3, 0.15, 4.0, 9.0), 'chances and intervals')
eq(lt.parse(['run']).reconnect, '', 'one session by default')
for bad in (['--reconnect', '9,2'], ['--reconnect', 'x'], ['--drop', '2'], ['--abort', '-1']):
    try:
        lt.parse(['run'] + bad)
        eq('accepted', 'refused', 'bad option %r' % (bad,))
    except SystemExit:
        eq(True, True, 'bad option %r refused' % (bad,))
import json as _json
import tempfile as _tempfile
with _tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
    _json.dump([[60, {'action': 'transfer', 'data': ['gold', '{other}', 7]}], [109, '{"action":"fetch"}']], f)
ops = lt.load_opcodes(f.name)
eq(ops[0], (60, '{"action":"transfer","data":["gold","{other}",7]}'), 'an object payload is sent as compact JSON')
eq(ops[1], (109, '{"action":"fetch"}'), 'a string payload as it is')
a = lt.parse(['run', '--count', '3', '--opcodes', f.name, '--opcode-every', '0.5'])
eq((len(a.opcode_list), a.opcode_every), (2, 0.5), '--opcodes and --opcode-every')
bot = lt.Bot(1, a, lt.OT_RSA_N, {})
for _ in range(20):
    eq(bot.fill('{other}') in (lt.bot_name(0), lt.bot_name(2)), True, '{other}: another bot of the run, never itself')
eq(bot.fill('{name}'), lt.bot_name(1), '{name}: the bot itself')
eq(bot.fill('{online}'), lt.bot_name(1), '{online} with nobody else in game: the bot itself')
with open(f.name, 'w') as g:
    _json.dump([[300, 'x']], g)
try:
    lt.load_opcodes(f.name)
    eq('accepted', 'refused', 'opcode over 255')
except SystemExit:
    eq(True, True, 'opcode over 255 refused')
os.unlink(f.name)

# ---------------------------------------------------------------- a fake login server: the refusal text reaches the report
KEY = [1, 2, 3, 4]


def answer(payload):
    inner = struct.pack('<H', len(payload)) + payload
    inner += b'\x00' * ((8 - len(inner) % 8) % 8)
    body = lt.xtea_encrypt(inner, KEY)
    packet = struct.pack('<I', lt.adler32(body)) + body
    return struct.pack('<H', len(packet)) + packet


async def scenario(mode):
    async def handle(reader, writer):
        size = struct.unpack('<H', await reader.readexactly(2))[0]
        await reader.readexactly(size)
        if mode == 'refuse':
            writer.write(answer(b'\x0b' + lt.string('Too many logins at the moment.\nPlease try again in a few seconds.')))
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, '127.0.0.1', 0)
    port = server.sockets[0].getsockname()[1]
    args = lt.parse(['run', '--count', '1', '--port', str(port), '--ramp', '0', '--duration', '0', '--no-source-ips'])
    stats = {'login_ms': [], 'failed': [], 'kicked': [], 'bytes': 0, 'disconnects': 0, 'walks': 0, 'says': 0,
             'no_challenge': 0, 'in_game': 0, 'connecting': 0, 'stop': False}
    bot = lt.Bot(0, args, lt.OT_RSA_N, stats)
    bot.key = lambda: list(KEY)
    await bot.run({'until': 0})
    server.close()
    await server.wait_closed()
    return stats


s = asyncio.run(scenario('refuse'))
eq(s['failed'], [('Loadbot Aaa', 'login refused: Too many logins at the moment. Please try again in a few seconds.')],
   'the server text of the login error packet')
eq((s['in_game'], s['connecting'], len(s['login_ms'])), (0, 0, 0), 'counted as failed, not in game')
s = asyncio.run(scenario('close'))
eq(s['failed'], [('Loadbot Aaa', 'connection closed by the server without a message at login server: waiting for the '
                                 'character list')], 'a closed connection names the step')

# the login time spread of the report: nearest-rank percentiles, max
eq(lt.spread([float(v) for v in range(0, 101)]), 'p50 50 ms, p90 90 ms, p95 95 ms, max 100 ms', 'p50 / p90 / p95 / max')
eq(lt.spread([]), 'p50 0 ms, p90 0 ms, p95 0 ms, max 0 ms', 'no logins')

# ---------------------------------------------------------------- classes, levels and spell rotations (--classes)
VOCS = """<vocations>
	<!-- <vocation id="99" name="Old" gainhp="1"> -->
	<vocation id="5" clientid="13" name="Elementalist" description="an elementalist" gaincap="10" gainhp="5" gainmana="30">
	</vocation>
	<vocation id="14" clientid="21" name="Berserker" gainhp="14" gainmana="6">
	</vocation>
</vocations>"""
v = lt.parse_vocations(VOCS)
eq(v, {'Elementalist': {'id': 5, 'hp': 5, 'mana': 30, 'cap': 10}, 'Berserker': {'id': 14, 'hp': 14, 'mana': 6, 'cap': 20}}, 'vocations, comments skipped (gaincap 20 when the file has none, O656)')

SPELLS = """<spells>
	<!-- <instant group="attack" name="Gone" words="gone" level="1" /> -->
	<instant group="attack" name="Big Ring" words="drai ring" level="200" mana="900" cooldown="20000" groupcooldown="2000" script="a.lua">
		<vocation name="Elementalist" />
	</instant>
	<instant group="attack" name="Fan" words="drai fan" level="50" mana="200" cooldown="4000" groupcooldown="2000" script="b.lua">
		<vocation name="Elementalist" />
		<vocation name="Mystic" />
	</instant>
	<instant group="attack" name="Bolt" words="kah bolt" level="10" mana="20" needtarget="1" cooldown="2000" script="c.lua">
		<vocation name="Elementalist" />
	</instant>
	<instant group="attack" name="Learned" words="kah learn" level="10" needlearn="1" script="d.lua">
		<vocation name="Elementalist" />
	</instant>
	<instant group="attack" name="Snare" words="drai snar" level="10" script="e.lua">
		<vocation name="Elementalist" />
	</instant>
	<instant group="support" name="Rage" words="vyr sang khar" level="120" mana="200" cooldown="30000" script="f.lua">
		<vocation name="Berserker" />
	</instant>
	<instant group="healing" name="Heal" words="heal" level="1" script="g.lua">
		<vocation name="Elementalist" />
	</instant>
	<instant name="Edit Door" words="aleta grav" level="1" script="h.lua" />
	<instant group="attack" name="Cleave" words="kah cleave" level="1" script="i.lua" />
</spells>"""
sp = lt.parse_spells(SPELLS)
eq(lt.parse_spells('<instant name="N" words="w n" spellid="300" />')[0]['id'], 300, 'the spell id (O982: the new spells by their block)')
eq(sp[0]['id'], None, 'no spellid: None')
eq([s['words'] for s in sp], ['drai ring', 'drai fan', 'kah bolt', 'kah learn', 'drai snar', 'vyr sang khar', 'heal',
                              'aleta grav', 'kah cleave'], 'every instant, comments skipped, self-closing ones too')
eq((sp[0]['level'], sp[0]['mana'], sp[0]['cooldown'], sp[0]['groupcooldown'], sp[0]['vocations']),
   (200, 900, 20000, 2000, {'Elementalist'}), 'level, mana, cooldowns, vocations')
eq((sp[2]['needtarget'], sp[3]['needlearn'], sp[7]['group'], sp[8]['vocations']), (True, True, '', set()),
   'needtarget, needlearn, no group, no vocation list')
MODEL = 'words,name,dmg,t5,flags,source\ndrai ring,Big Ring,1,5,,a\ndrai fan,Fan,1,4,,b\nkah bolt,Bolt,1,1,,c\n' \
        'drai snar,Snare,1,5,utility,e\nbad,Bad,1,x,,z\n'
model = lt.parse_rotation_model(MODEL)
eq(model['drai fan'], (4.0, ''), 'targets of 5 and flags')
eq('bad' in model, False, 'a row without a number is skipped')
eq([s['words'] for s in lt.rotation_for(sp, model, 'Elementalist', 300)], ['drai ring', 'drai fan', 'kah bolt', 'kah cleave'],
   'area first; no learned, utility, healing or house spell; a spell without a vocation list is everyone\'s')
eq([s['words'] for s in lt.rotation_for(sp, model, 'Elementalist', 100)], ['drai fan', 'kah bolt', 'kah cleave'],
   'a spell above the level left out')
eq([s['words'] for s in lt.rotation_for(sp, model, 'Berserker', 300)], ['vyr sang khar', 'kah cleave'],
   'the class support spell (rage) first, other vocations\' spells left out')
eq(lt.rotation_for(sp, model, 'Berserker', 300)[0]['group'], 'support', 'the rage is a support cast')

rot = lt.rotation_for(sp, model, 'Elementalist', 300)
ready = {}
eq(lt.next_spell(rot, ready, 0)['words'], 'drai ring', 'the biggest area spell first')
ready.update({'drai ring': 20.1, 'attack': 2.1})
eq(lt.next_spell(rot, ready, 1), None, 'the attack group cooldown holds every attack spell')
eq(lt.next_spell(rot, ready, 2.2)['words'], 'drai fan', 'then the next area spell whose cooldown is over')
eq(lt.next_spell(rot, {}, 0, attack=False), None, 'a lure casts no attack spell')
brot = lt.rotation_for(sp, model, 'Berserker', 300)
eq(lt.next_spell(brot, {'attack': 9}, 0, attack=False)['words'], 'vyr sang khar', 'a lure still casts the rage')

eq(lt.parse_weights('Elementalist:3, Berserker:1,Thief'), [('Elementalist', 3), ('Berserker', 1), ('Thief', 1)], 'weights')
for bad in ('A:0', 'A:x', 'A:-2'):
    try:
        lt.parse_weights(bad)
        eq('accepted', 'refused', 'bad weight %r' % bad)
    except ValueError:
        eq(True, True, 'bad weight %r refused' % bad)
classes = [('E', 2), ('B', 1)]
plan = [lt.assign(i, classes, [100, 300]) for i in range(12)]
eq(plan[:6], [('E', 100), ('E', 300), ('B', 100), ('E', 300), ('E', 100), ('B', 300)], 'class by weight, the levels in turn')
for size in range(1, 7):   # whatever the number of classes: every class at every level after as many rounds as levels
    eq(len({lt.assign(i, [('C%d' % c, 1) for c in range(size)], [1, 2, 3, 4]) for i in range(4 * size)}), 4 * size, '%d classes x 4 levels' % size)
eq(sum(1 for c, _ in plan if c == 'E'), 8, 'weights kept')
eq(sorted(set(plan)), [('B', 100), ('B', 300), ('E', 100), ('E', 300)], 'every class at every level')
eq(lt.exp_for_level(100), 15694800, 'experience of level 100 (the engine formula)')
eq(lt.exp_for_level(1), 0, 'level 1: 0')
hp, mana, ml, skill = lt.class_stats('Elementalist', 300, {'hp': 5, 'mana': 30})
eq((hp, mana), (185 + 292 * 5, 90 + 292 * 30), 'health and mana per level')
eq(ml > 60 and skill == 20, True, 'a caster: magic level, no weapon skill')
hp, mana, ml, skill = lt.class_stats('Berserker', 1000, {'hp': 14, 'mana': 6})
eq(ml <= 60 and 100 <= skill <= 130, True, 'a fighter: weapon skill')
eq(lt.class_stats('Elementalist', 1000, {})[2] > lt.class_stats('Elementalist', 100, {})[2], True, 'magic level grows')
eq(lt.class_stats('Elementalist', 300, {}, 2.0)[2], 2 * lt.class_stats('Elementalist', 300, {})[2], '--power: magic level')
eq(lt.class_stats('Berserker', 300, {}, 1.5)[3], int(lt.class_stats('Berserker', 300, {})[3] * 1.5), '--power: skill')
hp1, mana1, _, _ = lt.class_stats('Mystic', 1, {'hp': 5, 'mana': 30})
eq((hp1, mana1), (150, 0), 'level 1 Mystic: non-negative base health and mana')
hp8, mana8, _, _ = lt.class_stats('Mystic', 8, {'hp': 5, 'mana': 30})
eq((hp8, mana8), (185, 90), 'level 8 Mystic: starting health and mana')
eq(lt.parse(['setup', '--power', '1.6']).power, 1.6, '--power')

POI2 = POI.replace('(level 20-30)', '(level 500-900)').replace('Hunting: Rat (level 1-10)', 'Hunting: Rat (level 60-100)') \
    .replace('\t},', '\t\t{k = "hunt", x = 7000, y = 7000, z = 7, n = "Hunting: Nameless", r = 1},\n\t},')
hunts = lt.hunt_marks(POI2)
eq([h[:2] for h in hunts], [(60, 100), (10, 20), (500, 900)], 'hunts with a level band only')
eq([h[:2] for h in lt.hunts_for_level(hunts, 100)], [(60, 100)], 'level 100: a band starting at 50-100')
eq([h[:2] for h in lt.hunts_for_level(hunts, 1000)], [(500, 900)], 'level 1000: 500+')
eq([h[:2] for h in lt.hunts_for_level(hunts, 300)], [(60, 100)], 'nothing in 150-300: the highest band under it')
eq([h[:2] for h in lt.hunts_for_level(hunts, 5)], [(10, 20)], 'nothing under: the lowest bands')
temples = [(100, 200, 7)]
lp = lt.level_positions(hunts, temples, [100, 1000, 100, 1000], 0.25)
eq(lp, lt.level_positions(hunts, temples, [100, 1000, 100, 1000], 0.25), 'deterministic')
eq(abs(lp[3][0] - 100) <= 5 and lp[3][2] == 7, True, 'the town share at the temples, spread over the bots')
eq(abs(lp[0][0] - 1000) <= 3 and lp[0][2] == 8, True, 'the first bot hunts')
eq(sum(1 for i in range(100) if lt.level_positions(hunts, temples, [100] * 100, 0.1)[i][2] == 7), 10, '10% in town')
eq(abs(lp[1][0] - 5000) <= 3 and lp[1][2] == 10, True, 'a level 1000 bot in the 500+ hunt')
eq(abs(lp[2][0] - 1000) <= 3 and lp[2][2] == 8, True, 'a level 100 bot in the 60-100 hunt')

PLACES = '''return { places = {
	{id = "a", name = "A", level = {480, 640}, teleport = {x = 1, y = 1, z = 6}, arrival = {x = 1000, y = 1000, z = 8}},
	{id = "b", name = "B", level = {1000, 1120}, teleport = {x = 2, y = 1, z = 6}, arrival = {x = 1200, y = 1000, z = 9}},
}}'''
SPAWNS = ''.join('<spawn centerx="%d" centery="%d" centerz="%d" radius="2">\n' % p for p in
                 [(1010, 1000, 8), (1020, 1005, 9), (1090, 1000, 8), (1110, 1000, 9), (1180, 990, 10), (1000, 1300, 8),
                  (1000, 1000, 12)] + [(1000 + i, 990, 8) for i in range(30)])
pm = lt.place_marks(PLACES, SPAWNS, per_place=5)
eq(len([p for p in pm if p[:2] == (480, 640)]), 5, 'at most per_place points a place')
eq([p[2:] for p in pm if p[:2] == (1000, 1120)], [(1110, 1000, 9), (1180, 990, 10)], 'the nearest arrival wins, a floor off')
eq(all(p[2:] != (1000, 1300, 8) and p[2:] != (1000, 1000, 12) for p in pm), True, 'too far or too deep: left out')
eq(lt.place_marks('return {}', SPAWNS), [], 'no places')
idx = lt.spawn_index(SPAWNS)
eq(lt.snap_to_spawn((1012, 1003, 8), idx), (1010, 1000, 8), 'snapped to the nearest spawn centre on the floor')
eq(lt.snap_to_spawn((1000, 1290, 8), idx), (1000, 1300, 8), 'across a cell border')
eq(lt.snap_to_spawn((1012, 1003, 7), idx), (1012, 1003, 7), 'none on the floor: unchanged')
eq(lt.snap_to_spawn((1500, 1500, 8), idx), (1500, 1500, 8), 'none within reach: unchanged')

# --hear: what somebody else said to a bot, never its own words
with tempfile.TemporaryDirectory() as tmp:
    a = lt.parse(['run', '--hear', os.path.join(tmp, 'heard')])
    bot = lt.Bot.__new__(lt.Bot)
    bot.args, bot.name = a, 'Loadbot Aaa'
    say = lambda who, text: b'\xaa' + bytes(4) + struct.pack('<H', len(who)) + who + struct.pack('<HB', 1, 1) + bytes(5) + struct.pack('<H', len(text)) + text  # noqa: E731
    bot.heard(say(b'Sage', b'I know of {work}.') + say(b'Loadbot Aaa', b'hi'))
    bot.heard(b'\x1e')
    eq([json.loads(q) for q in open(a.hear, encoding='utf-8')], [{'bot': 'Loadbot Aaa', 'who': 'Sage', 'text': 'I know of {work}.'}], '--hear')

a = lt.parse(['run', '--classes', 'Elementalist:3,Berserker', '--levels', '100,600', '--server-data', '/x', '--pull', '5,8'])
eq((a.class_weights, a.level_list, a.pull), ([('Elementalist', 3), ('Berserker', 1)], [100, 600], (5, 8.0)),
   '--classes, --levels, --pull')
eq(lt.class_plan(a)[:4], [('Elementalist', 100), ('Elementalist', 600), ('Elementalist', 100), ('Berserker', 600)], 'the plan of setup and run')
eq(lt.class_plan(lt.parse(['run'])), None, 'no --classes: the old bots')
eq(lt.parse(['cleanup', '--classes', 'A']).classes, 'A', 'cleanup needs no server data')
for bad in (['--classes', 'A'], ['--classes', 'A:0', '--server-data', '/x'], ['--levels', '0'], ['--levels', ''],
            ['--pull', '0,5'], ['--pull', '5'], ['--power', '0']):
    try:
        lt.parse(['run'] + bad)
        eq('accepted', 'refused', 'bad option %r' % (bad,))
    except SystemExit:
        eq(True, True, 'bad option %r refused' % (bad,))

# ---------------------------------------------------------------- per-thread CPU and the probe's p95
rows = [{'per_thread': {'tfs/1': 50.0, 'disp/2': 80.0}}, {'per_thread': {'tfs/1': 10.0, 'disp/2': 60.0}}]
eq([t[0] for t in lt.thread_summary(rows)], ['disp/2', 'tfs/1'], 'the busiest thread first')
eq(lt.thread_summary(rows)[0][1], 70.0, 'its average')
with _tempfile.NamedTemporaryFile('w', suffix='.log', delete=False) as f:
    f.write('[loadtest-probe] t=100 players=5 lag_avg_ms=51.2 lag_max_ms=90 samples=80\n'
            '[loadtest-probe] t=105 players=5 lag_avg_ms=52.0 lag_max_ms=120 samples=80 lag_p95_ms=70 monsters=9 npcs=1\n'
            '[loadtest-probe] t=999 players=5 lag_avg_ms=52.0 lag_max_ms=120 samples=80\n')
eq(lt.probe_lines(f.name, 100, 200), [(100, 5, 51.2, 90, None, None), (105, 5, 52.0, 120, 70, None)],
   'probe lines, p95 when printed')
os.unlink(f.name)

# ---------------------------------------------------------------- game tick p99 and max (O953)
with _tempfile.NamedTemporaryFile('w', suffix='.log', delete=False) as f:
    f.write('[loadtest-probe] t=200 players=30 lag_avg_ms=3.1 lag_max_ms=40 samples=99 lag_p95_ms=9 lag_p99_ms=31\n'
            '[loadtest-probe] t=205 players=30 lag_avg_ms=4.0 lag_max_ms=260 samples=99 lag_p95_ms=12 lag_p99_ms=180\n'
            '[loadtest-probe] t=210 players=30 lag_avg_ms=2.0 lag_max_ms=25 samples=99 lag_p95_ms=6 lag_p99_ms=20\n')
probe = lt.probe_lines(f.name, 200, 210)
os.unlink(f.name)
eq([l[5] for l in probe], [31, 180, 20], 'the p99 of each window read')
tick = lt.tick_from_probe(probe)
eq(tick, {'reports': 3, 'p99_median': 31, 'p99_worst': 180, 'max': 260}, 'tick p99 median, worst and max')
eq(lt.tick_from_probe([]), None, 'no probe lines: no probe tick')
old = lt.tick_from_probe([(1, 30, 3.0, 70, 9, None)])
eq((old['p99_median'], old['max']), (None, 70), 'an old probe copy: max only')
lines = lt.tick_lines(tick, {'answers': 5, 'p50': 1, 'p99': 2, 'max': 3})
eq(len(lines), 1, 'the probe wins over the proxy')
eq('p99 median 31 ms, worst 5 s p99 180 ms, max 260 ms' in lines[0], True, 'the probe line')
samples = [(10.0, 5.0), (11.0, 7.0), (12.0, 400.0), (50.0, 900.0), (2.0, 800.0)]
proxy = lt.tick_from_answers(samples, 5.0, 20.0)
eq(proxy, {'answers': 3, 'p50': 7.0, 'p99': 400.0, 'max': 400.0}, 'proxy: only the steps of the full load window')
eq(lt.tick_from_answers(samples, 100, 200), None, 'no answers in the window')
lines = lt.tick_lines(None, proxy)
eq(lines[0].startswith('  game tick PROXY'), True, 'no probe: the proxy, named so')
eq('stand-in' in lines[1], True, 'the proxy says what it is')
lines = lt.tick_lines(old, proxy)
eq(('max 70 ms' in lines[0], 'PROXY' in lines[1]), (True, True), 'an old probe: its max, then the proxy p99')
eq(lt.tick_lines(None, None), ['  game tick: no probe lines and no step answers (nothing measured)'], 'nothing measured')
st = {}
tb = lt.Bot(2, lt.parse(['run']), lt.OT_RSA_N, st)
tb.got_packet(now=5.0)
eq(st.get('answer_ms'), None, 'a packet with no step waiting counts nothing')
tb.step_sent()
t_sent = tb.step_at
tb.step_sent()
eq(tb.step_at, t_sent, 'a second step waits on the first answer')
tb.got_packet(now=t_sent + 0.25)
eq((len(st['answer_ms']), round(st['answer_ms'][0][1])), (1, 250), 'the answer time in ms')
tb.got_packet(now=t_sent + 1)
eq(len(st['answer_ms']), 1, 'only the first packet answers')
bare = lt.Bot.__new__(lt.Bot)
bare.stats = {}
bare.got_packet()
eq(bare.stats, {}, 'a bot made without __init__ still reads packets')
probe_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'loadtest_probe.lua')).read()
eq('lag_p99_ms=%d' in probe_src and 'lag_p95_ms=%d' in probe_src, True, 'the probe prints p95 and p99')

# ---------------------------------------------------------------- load bots and tester bots never overlap
import tester_core as _tc  # noqa: E402
eq(any(_tc.NAME_RE.match(lt.bot_name(i)) for i in range(2000)), False, 'no load bot has a tester name')
eq(any(_tc.ACCOUNT_RE.match('%s%04d' % (lt.PREFIX, i)) for i in range(2000)), False, 'no load bot account is a tester one')
eq(len(lt.GUARD_DEV_KEY), 32, 'the dev key testers.py refuses is 32 bytes')

# ---------------------------------------------------------------- F2: capability bit 6 (src-patch 0079) and packet compression (0069)
import zlib  # noqa: E402
eq(lt.wide_spell_ids_on('chaosWideSpellIds = true -- note\n'), True, 'the switch on')
eq((lt.wide_spell_ids_on('chaosWideSpellIds = false\n'), lt.wide_spell_ids_on('-- chaosWideSpellIds = true\n'), lt.wide_spell_ids_on('')),
   (False, False, False), 'off, commented out, missing')
eq(lt.game_markers(False, 40), b'\x00\x00', 'no markers without the switch')
m = lt.game_markers(True, 40)
eq(m[:7], b'\x05\x00OTCv8', 'the OTCv8 string first, as the server reads it (u16 5, then 5 bytes)')
eq(b'\x0d\x00OTCv8TierByte\x01\x00A' in m and m.endswith(b'\x01\x00C' + bytes([lt.CAP_WIDE_SPELL_IDS])), True, 'tier, A, u32, C, then the byte')
eq(lt.CAP_WIDE_SPELL_IDS, 0x40, 'bit 6 only: no typed impact numbers (bit 7)')
eq(lt.game_markers(True, 128 - len(m) + 1), b'\x00\x00', 'a block too short keeps the plain wire')
c = lt.Conn(None, None)
c.key = (1, 2, 3, 4)
z = zlib.compressobj(3, zlib.DEFLATED, -15)


def deflated(payload):
    raw = z.compress(payload) + z.flush(zlib.Z_SYNC_FLUSH)
    raw = raw[:-4]   # the server cuts the 00 00 FF FF tail
    inner = struct.pack('<H', len(raw)) + raw
    inner += b'\x00' * ((8 - len(inner) % 8) % 8)
    return b'\x00\x00\x00\x00' + lt.xtea_encrypt(inner, c.key)


c.inflate = zlib.decompressobj(-15)
eq((c.decrypt(deflated(b'\xa4\x05\x01' * 30)), c.decrypt(deflated(b'\x17hello' * 30))), (b'\xa4\x05\x01' * 30, b'\x17hello' * 30),
   'a stream of deflated bodies inflates in order')
plain = struct.pack('<H', 3) + b'abc' + b'\x00' * 3
eq(c.decrypt(struct.pack('<I', 77) + lt.xtea_encrypt(plain, c.key)), b'abc', 'a plain body beside them')

# ---------------------------------------------------------------- the login waiting list of a full server (queue, S4, src-patch 0105)
eq(lt.queue_place('Too many players online.\nYou are at place 2 of 5 on the waiting list.'), (2, 5), 'place N of M')
eq(lt.queue_place('Too many players online.\nYou are at place 3 on the waiting list.'), (3, None), 'the base text: no total')
eq(lt.queue_place('Server is closed.'), (None, None), 'another 0x16 text')
J = ['A', 'B', 'C']
GOOD = {'A': [(1, 1), (1, 3)], 'B': [(2, 2), (1, 2)], 'C': [(3, 3), (2, 2), (1, 1)]}
eq(lt.check_queue(J, GOOD, ['A', 'B'], 2), [], 'front first, in join order, the rest moves up')
eq(len(lt.check_queue(J, {'A': [(3, None)], 'B': [(2, None)], 'C': [(1, None)]}, ['C'], 1)), 7,
   'the base engine: no total, places from the end, the last one in first')
eq(lt.check_queue(J, dict(GOOD, B=[(2, 2), (3, 3)]), ['A'], 1), ['B: the place went back: 2 3', 'B never moved up'],
   'a place that goes back, a waiter that never moves up')
eq(lt.check_queue(J, GOOD, [], 1), ['0 of 1 freed seats taken'], 'a freed seat nobody took')


async def queue_scenario(mode, guid_bug=False, extra=()):
    """a fake engine with the waiting list of the base server's protocolgame.cpp (clientLogin, findClient, getWaitTime,
    cleanupList; one list: the bots are not premium): mode front = with src-patches 0105 and 0106, base = the stock findClient
    (place from the end, + 1, no total). guid_bug = the base's `std::get<1>(result)->second = OTSYS_TIME() + ...`, which
    writes the timeout over the guid of a waiter that could not get in (fixed by src-patch 0106). Wait times are
    the engine's in tenths (getWaitTime 5 s -> 0.5 s)."""
    online, wl, holders = set(), [], 2   # wl: [timeout, name] as the engine's pair<int64 timeout, uint32 guid>
    real_rsa = lt.rsa_block
    lt.rsa_block = lambda payload, n: payload.ljust(128, b'\x00')  # the fake reads the block in the clear
    clock = asyncio.get_event_loop().time

    def wait_time(slot):
        return 5 if slot < 5 else 10 if slot < 10 else 20 if slot < 20 else 60 if slot < 50 else 120

    def timeout(slot):
        return clock() + (wait_time(slot) + 15) / 10.0

    def client_login(name):
        wl[:] = [e for e in wl if e[0] > clock()]   # cleanupList
        if not wl and len(online) < holders:
            return 0
        idx = next((i for i, e in enumerate(wl) if e[1] == name), None)
        if idx is not None:   # findClient
            slot = idx + 1 if mode == 'front' else len(wl) - idx + 1
            if len(online) + slot <= holders:
                del wl[idx]
                return 0
            if guid_bug:
                wl[idx][1] = timeout(slot)
            else:
                wl[idx][0] = timeout(slot)
            return slot
        slot = len(wl) + 1
        wl.append([timeout(slot), name])
        return slot

    def send(writer, key, payload):
        c = lt.Conn(None, writer)
        c.key = key
        c.send(payload)

    async def login(reader, writer):
        msg = await reader.readexactly(struct.unpack('<H', await reader.readexactly(2))[0])
        rsa = msg[4 + 1 + 8 + 12 + 1:]
        account, _ = lt.read_string(rsa, 17)
        send(writer, list(struct.unpack('<4I', rsa[1:17])), b'\x28' + lt.string(account) + b'\x64\x01\x00' + lt.string('Fake')
             + lt.string('127.0.0.1') + struct.pack('<H', gport) + b'\x00')
        await writer.drain()
        writer.close()

    async def game(reader, writer):
        body = struct.pack('<IH', 0, 6) + b'\x1f' + struct.pack('<IB', 0, 0)
        writer.write(struct.pack('<H', len(body)) + body)
        await writer.drain()
        msg = await reader.readexactly(struct.unpack('<H', await reader.readexactly(2))[0])
        rsa = msg[4 + 1 + 8 + 1 + 2:]
        key = list(struct.unpack('<4I', rsa[1:17]))
        _, i = lt.read_string(rsa, 18)
        name, _ = lt.read_string(rsa, i)
        slot = client_login(name)
        if slot:
            if mode == 'front':
                text = 'place %d of %d on' % (slot, max(slot, len(wl)))
            else:
                text = 'place %d on' % slot
            send(writer, key, b'\x16' + lt.string('Too many players online.\nYou are at %s the waiting list.' % text)
                 + bytes([max(1, wait_time(slot) // 5)]))   # retry byte in whole seconds: 1 s for the 0.5 s tenth
            await writer.drain()
            writer.close()
            return
        online.add(name)
        send(writer, key, b'\x17' + struct.pack('<I', len(online)) + b'\x00' * 8)
        await writer.drain()
        c = lt.Conn(reader, writer)
        c.key = key
        try:
            while c.decrypt(await c.read_message())[:1] != b'\x14':
                pass
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        online.discard(name)
        writer.close()

    ls = await asyncio.start_server(login, '127.0.0.1', 0)
    gs = await asyncio.start_server(game, '127.0.0.1', 0)
    gport = gs.sockets[0].getsockname()[1]
    args = lt.parse(['queue', '--port', str(ls.sockets[0].getsockname()[1]), '--holders', '2', '--waiters', '3',
                     '--open', '2', '--gap', '0', '--hop-timeout', '4', '--no-source-ips'] + list(extra))
    try:
        return await lt.run_queue(args), online, wl
    finally:
        lt.rsa_block = real_rsa
        for s in (ls, gs):
            s.close()


eq(asyncio.run(queue_scenario('front'))[0], 0, 'queue run on the 0105 and 0106 rules (gap 0: the move up is waited for): OK')
eq(asyncio.run(queue_scenario('base'))[0], 1, 'queue run on the stock rules: FAIL')
eq(asyncio.run(queue_scenario('front', guid_bug=True))[0], 1,
   'queue run on 0105 with the base ->second line (an engine without 0106): FAIL')
eq(asyncio.run(queue_scenario('front', extra=['--holders', '3', '--open', '1']))[0], 2,
   'a server whose maxPlayers is below --holders: abort with 2, not a FAIL')
code, online, _ = asyncio.run(queue_scenario('front', extra=['--waiters', '1', '--open', '1', '--holders', '1']))
eq(code, 2, 'a server whose maxPlayers is above --holders: abort with 2')
eq(online, set(), 'an aborted run logs every bot out')
for bad in (['--waiters', '0'], ['--holders', '0'], ['--open', '3'], ['--open', '0'], ['--hop-timeout', '0'], ['--gap', '-1']):
    try:
        lt.parse(['queue'] + bad)
        eq('accepted', 'refused', 'queue %s' % ' '.join(bad))
    except SystemExit:
        eq(True, True, 'queue %s refused' % ' '.join(bad))
eq(lt.check_queue(['A'], {'A': [(None, None), (1, 1)]}, [], 1),
   ['A: 1 waiting list answers without "place N"', '0 of 1 freed seats taken'], 'a 0x16 text without a place: no TypeError')
eq(lt.check_queue(['A', 'B'], {'A': [(None, None)], 'B': [(2, 2)]}, ['A'], 1),
   ['A: 1 waiting list answers without "place N"', 'B never moved up'], 'only unreadable answers')
eq(lt.check_queue(['A', 'B'], {'A': [(1, 1)], 'B': [(2, 2)]}, ['A'], 1),
   ['B never moved up'], 'B read 2 of 2 and the total named the whole list')
eq(lt.check_queue(['A', 'B', 'C'], {'A': [(1, 1)], 'B': [(2, 2)], 'C': [(3, 2)]}, [], 1)[0],
   'C: a total below the place', 'a total below the place')
eq(lt.check_view([('A', 'The server is full. | You are at place 1 of 1 in the queue.')],
                 [('A', 0, 'You are at place 1 of 3 on the waiting list.')]),
   ['A: the client showed "The server is full. | You are at place 1 of 1 in the queue." for "The server is full. | '
    'You are at place 1 of 3 in the queue."'],
   'the client must show the numbers the server sent')
view = lt.client_view([('A', 0, 'Too many players online.\nYou are at place 2 of 2 on the waiting list.'),
                       ('A', 5, 'Too many players online.\nYou are at place 1 of 1 on the waiting list.')])
if testskip.have(view is not None, 'luajit or lua5.3', 'the client view'):
    eq([v[1] for v in view], ['The server is full. | You are at place 2 of 2 in the queue.',
                              'The server is full. | You are at place 1 of 1 in the queue. | You moved up 1 place.'],
       'the client module shows the place and the move up')

# re-review of #840: the two false passes. A says 1/1 while B and C wait (M must be the list then), C's last answer has
# no total; and an empty client output against three texts.
J3 = ['A', 'B', 'C']
P3 = {'A': [(1, 1), (1, 1)], 'B': [(2, 2)], 'C': [(3, 3), (2, 2), (1, None)]}
AT3 = {'A': [0.0, 3.0], 'B': [1.0], 'C': [2.0, 5.0, 7.0]}
got = lt.check_queue(J3, P3, ['A', 'B'], 2, at=AT3, entered_at={'A': 4.0, 'B': 6.0})
eq('A: at 3.0 s read 1 of 1, the list then: place 1 of 3' in got, True, 'M checked against the list at that moment')
eq('C: an answer without "of M" at 7.0 s' in got, True, 'every answer needs its total, not only the first')
eq(lt.check_queue(J3, {'A': [(1, 1), (1, 3)], 'B': [(2, 2)], 'C': [(3, 3), (2, 2), (1, 1)]}, ['A', 'B'], 2, at=AT3,
                  entered_at={'A': 4.0, 'B': 6.0}), [], 'the same run with the right totals passes')
got = lt.check_queue(J3, {'A': [(1, 1)], 'B': [(2, 2)], 'C': [(3, 3), (3, 3)]}, ['A'], 1, at={'A': [0.0], 'B': [1.0], 'C': [2.0, 5.0]},
                     entered_at={'A': 4.0})
eq('C: at 5.0 s read 3 of 3, the list then: place 2 of 2' in got, True, 'the place follows the ones that got in')
T3 = [('A', 0, 'Too many players online.\nYou are at place 1 of 2 on the waiting list.'),
      ('A', 5, 'Too many players online.\nYou are at place 1 of 1 on the waiting list.'),
      ('B', 1, 'Too many players online.\nYou are at place 2 of 2 on the waiting list.')]
eq(lt.check_view([], T3), ['the client printed 0 lines for 3 waiting list texts'], 'an empty Lua output fails')
eq(lt.check_view([('A', 'The server is full. | You are at place 1 of 2 in the queue.')] * 3, T3),
   ['A: the client showed "The server is full. | You are at place 1 of 2 in the queue." for "The server is full. | '
    'You are at place 1 of 1 in the queue."',
    'B: the client showed "The server is full. | You are at place 1 of 2 in the queue." for "The server is full. | '
    'You are at place 2 of 2 in the queue."'], 'every line equal to the expected one')
eq(lt.check_view([('A', 'The server is full. | You are at place 1 of 2 in the queue.'),
                  ('A', 'The server is full. | You are at place 1 of 1 in the queue.'),
                  ('B', 'The server is full. | You are at place 2 of 2 in the queue.')],
                 [T3[0], (T3[1][0], T3[1][1], 'Too many players online.\nYou are at place 1 of 1 on the waiting list.'), T3[2]]),
   [], 'the right lines pass')
eq(lt.expected_view([('A', 0, 'You are at place 3 of 3 on the waiting list.'), ('A', 5, 'You are at place 1 of 2 on the waiting list.'),
                     ('A', 6, 'Server is closed.'), ('A', 7, 'You are at place 1 of 1 on the waiting list.')]),
   ['The server is full. | You are at place 3 of 3 in the queue.',
    'The server is full. | You are at place 1 of 2 in the queue. | You moved up 2 places.', 'nil',
    'The server is full. | You are at place 1 of 1 in the queue.'], 'the Python twin of LoginQueueCore.step')

# second re-review of #840: one k for the place and the total of one answer, n held to the bots already started,
# the time the Lua reads (three decimals) in the Python twin
got = lt.check_queue(J3, {'A': [(1, 1)], 'B': [(2, 2)], 'C': [(3, 3), (2, 3)]}, ['A'], 1,
                     at={'A': [0.0], 'B': [1.0], 'C': [2.0, 5.1]}, entered_at={'A': 5.0})
eq('C: at 5.1 s read 2 of 3, the list then: place 2 of 2' in got, True, '2 of 3 right after A got in: only 3/3 or 2/2')
eq([g for g in lt.check_queue(J3, {'A': [(1, 1)], 'B': [(2, 2)], 'C': [(3, 3), (3, 3)]}, ['A'], 1,
                              at={'A': [0.0], 'B': [1.0], 'C': [2.0, 5.1]}, entered_at={'A': 5.0}) if 'at 5.1' in g], [],
   '3 of 3 right after A got in: the entry may not have reached C yet')
got = lt.check_queue(['A', 'B'], {'A': [(1, 2)], 'B': [(2, 2)]}, [], 0, at={'A': [0.0], 'B': [0.4]}, entered_at={},
                     started={'A': -0.1, 'B': 0.3})
eq('A: at 0.0 s read 1 of 2, the list then: place 1 of 1' in got, True, 'A reads 1 of 2 before B started')
eq(lt.check_queue(['A', 'B'], {'A': [(1, 1)], 'B': [(2, 2)]}, [], 0, at={'A': [0.0], 'B': [0.4]}, entered_at={},
                  started={'A': -0.1, 'B': 0.3}), [], 'A 1 of 1, then B 2 of 2')
eq(lt.expected_view([('A', 0, 'You are at place 2 of 2 on the waiting list.'),
                     ('A', 140.0004, 'You are at place 1 of 1 on the waiting list.')])[1],
   'The server is full. | You are at place 1 of 1 in the queue. | You moved up 1 place.',
   '140.0004 s is 140.000 in the Lua file: not past FORGET_AFTER')
eq(lt.expected_view([('A', 0, 'You are at place 2 of 2 on the waiting list.'),
                     ('A', 140.0006, 'You are at place 1 of 1 on the waiting list.')])[1],
   'The server is full. | You are at place 1 of 1 in the queue.', '140.001 s is past FORGET_AFTER')

# ---------------------------------------------------------------- the campaign map (B5): places from the installed world
def exits(fn, *a):
    """the text of the SystemExit fn ends with, None when it returns"""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn(*a)
    except SystemExit as e:
        return str(e)
    return None


def spawn_xml(rows):
    return '<spawns>%s</spawns>' % ''.join(
        '<spawn centerx="%d" centery="%d" centerz="%d" radius="3">%s</spawn>' % (
            x, y, z, ''.join('<monster name="%s" x="0" y="0" spawntime="60"/>' % n for n in names)) for x, y, z, names in rows)


def put(root, path, text):
    path = os.path.join(root, *path.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


BASE_SPAWNS = [(1003, 1002, 7, ['Rat']), (1010, 1000, 7, ['Rat']), (2002, 2001, 8, ['Ogre']), (3000, 3000, 9, ['Titan'])]
WORLD_SPAWNS = [
    (40010, 40010, 7, ['Rat', 'Wolf']), (40030, 40010, 7, ['Wolf']), (40050, 40010, 7, ['Rat', 'Ogre']),
    (40070, 40010, 7, ['Ghost Lord']), (40073, 40010, 7, ['Wolf']),   # a boss the pool does not know, and its neighbour
    (40110, 40010, 7, ['Wolf']), (40210, 40010, 9, ['Ogre']), (40250, 40010, 9, ['Titan']),
    (45000, 45000, 7, ['Wolf'])]   # outside every zone


def fake_server(root, map_name='test_world', world=True):
    put(root, 'config.lua', 'mapName = "%s"\n' % map_name)
    put(root, 'data/XML/vocations.xml', '<vocations><vocation id="4" name="Warrior" gainhp="15" gainmana="5"/></vocations>')
    put(root, 'data/chaos_poi.lua', '{k = "temple", x = 900, y = 900, z = 7, n = "Town"},\n'
        '{k = "hunt", x = 1001, y = 1001, z = 7, n = "Fields (level 60-90)"},\n{k = "hunt", x = 2001, y = 2001, z = 8, n = "Caves (level 200-300)"},\n')
    put(root, 'data/world/base-spawn.xml', spawn_xml(BASE_SPAWNS))
    if not world:
        return
    put(root, 'data/scripts/chaos/bounty_pool.lua', 'hunt = {{name = "Rat", level = 55}, {name = "Wolf", level = 90}, '
        '{name = "Ogre", level = 250}, {name = "Titan", level = 600}}, bosses = {}')
    with open(os.path.join(os.path.dirname(lt.__file__), '..', 'data', 'scripts', 'chaos', 'campaign_config.lua'), encoding='utf-8') as f:
        put(root, 'data/scripts/chaos/campaign_config.lua', f.read())
    zones = [
        {'id': 'a', 'level': [50, 100], 'start': [40001, 40001, 7], 'copies': [{'copy': 1, 'box': [40100, 40000, 40199, 40099], 'start': [40101, 40001, 7]},
                                                                                 {'copy': 0, 'box': [40000, 40000, 40099, 40099], 'start': [40001, 40001, 7]}]},
        {'id': 'b', 'level': [200, 600], 'start': [40201, 40001, 9], 'copies': [{'copy': 0, 'box': [40200, 40000, 40299, 40099], 'start': [40201, 40001, 9]}]}]
    put(root, 'data/world/chaos_world.json', json.dumps({'schema': 'chaos-world-install/1', 'world': 'test_world'}))
    put(root, 'data/world/test_world.json', json.dumps({'towns': []}))
    put(root, 'data/world/test_world-campaign.json', json.dumps({'cities': [{'temple': [39000, 39000, 7]}], 'zones': zones}))
    put(root, 'data/world/test_world-spawn.xml', spawn_xml(WORLD_SPAWNS))


def class_args(root, cmd='setup', count=20, levels='100,300', share='0.1'):
    return lt.parse([cmd, '--count', str(count), '--classes', 'Warrior:1', '--levels', levels, '--server-data', root,
                     '--town-share', share, '--hash-iterations', '0'])


def statements(root, **kw):
    a = class_args(root, **kw)
    with contextlib.redirect_stdout(io.StringIO()):
        return lt.setup_classes(a, lt.class_plan(a))


def insert_positions(st):
    return [tuple(int(v) for v in re.search(r', 1, (\d+), (\d+), (\d+), UNIX_TIMESTAMP', s).groups()) for s in st if 'INTO `players`' in s]


with tempfile.TemporaryDirectory() as root:
    fake_server(root)
    w = lt.world_places(root)
    eq(w['id'], 'test_world', 'the world of config.lua mapName')
    eq(w['temples'], [(39000, 39000, 7)], 'the temples of the world')
    eq(w['finished'], 7101034, 'the storage of a finished campaign, from campaign_config.lua')
    eq([s[2:] for s in w['spots']], [(40010, 40010, 7), (40030, 40010, 7), (40050, 40010, 7), (40210, 40010, 9), (40250, 40010, 9)],
       'the open copy only (copy 1 spawns nothing until it opens), no boss and nothing beside one, nothing outside a zone')
    eq([s[2:] for s in lt.world_fit(w['spots'], 100)], [(40010, 40010, 7), (40030, 40010, 7)],
       'level 100: every monster 50-100 (the Rat and Ogre spawn is too strong)')
    eq([s[2:] for s in lt.world_fit(w['spots'], 300)], [(40210, 40010, 9)], 'level 300: 150-300')
    st = statements(root)
    ps = insert_positions(st)
    plan = lt.class_plan(class_args(root))
    town = [p for p in ps if max(abs(p[0] - 39000), abs(p[1] - 39000)) <= 5]
    eq(len(town), 2, '10% of the bots in town')
    good = {(s[2:], lv) for lv in (100, 300) for s in lt.world_fit(w['spots'], lv)}
    eq([p for p, (_, lv) in zip(ps, plan) if p not in town and (p, lv) not in good], [], 'every other bot on a spawn centre of its level')
    eq(st, statements(root), 'the same options give the same places')
    eq(sum("SELECT `id`, 7101034, 1 FROM `players`" in s for s in st), 20, 'every bot may stay in the zones after the campaign')
    x, y, z = ps[3]
    eq("UPDATE `players` SET `posx` = %d, `posy` = %d, `posz` = %d WHERE `name` = 'Loadbot Aad' AND `account_id` = "
       "(SELECT `id` FROM `accounts` WHERE `name` = 'loadbot0003');" % (x, y, z) in st, True,
       'a bot of an earlier setup moves to its place')

    # no place of the level: setup and run stop before anything is written or logged in, whatever the count
    for levels, count in (('100,5000', 20), ('5000', 1), ('100,5000', 1)):
        text = exits(lambda: statements(root, levels=levels, count=count))
        eq('no hunting place for level 5000' in (text or '') and 'test_world' in text, True, 'setup names the level and the map: %r' % text)
        a = class_args(root, cmd='run', levels=levels, count=count)
        eq(exits(lambda: asyncio.run(lt.run_test(a))), text, 'run stops the same way')
    put(root, 'data/world/test_world-campaign.json', json.dumps({'cities': [{'temple': [39000, 39000, 7]}], 'zones': []}))
    eq('no campaign zones' in (exits(lt.world_places, root) or ''), True, 'a world without zones')
    os.remove(os.path.join(root, 'data', 'world', 'test_world.json'))
    eq('cannot be read' in (exits(lt.world_places, root) or ''), True, 'a world with a file missing is no base map')
    os.remove(os.path.join(root, 'config.lua'))
    eq('no mapName' in (exits(lt.world_places, root) or ''), True, 'no config.lua: the map is not known')

# the base map: the places and the statements of before (BASE_WANT: the commit before the campaign places)
BASE_WANT = [(1003, 1002, 7), (2002, 2001, 8), (1003, 1002, 7), (2002, 2001, 8), (1003, 1002, 7), (2002, 2001, 8),
              (1003, 1002, 7), (2002, 2001, 8), (1003, 1002, 7), (902, 904, 7)]
with tempfile.TemporaryDirectory() as root:
    fake_server(root, world=False)
    st = statements(root, count=10)
    eq(insert_positions(st), BASE_WANT, 'base map: the same places as before')
    eq(len(st), 20, 'base map: an account and a character a bot, nothing else')
with tempfile.TemporaryDirectory() as root:
    fake_server(root, map_name='base')
    eq(lt.world_places(root), None, 'a world on the disk that the server does not run')
    eq(insert_positions(statements(root, count=10)), BASE_WANT, 'its places are the base map ones')

# setup against a real SQL engine: a character of another account with a bot's name is never touched
class Database:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.create_function('UNIX_TIMESTAMP', 0, lambda: 1700000000)
        self.db.executescript('''
            CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, password TEXT, email TEXT, premium_ends_at INT);
            CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, account_id INT, %s);
            CREATE TABLE player_storage (player_id INT, key INT, value INT, PRIMARY KEY (player_id, key));''' % ', '.join(
                c + ' INT' for c in ('group_id vocation level health healthmax experience mana manamax maglevel skill_fist skill_club '
                                     'skill_sword skill_axe skill_dist skill_shielding cap town_id posx posy posz lastlogin looktype').split()))

    def run(self, args, st):
        out = []
        for s in st:
            s = s.replace('INSERT IGNORE', 'INSERT OR IGNORE').replace('ON DUPLICATE KEY UPDATE', 'ON CONFLICT DO UPDATE SET')
            cur = self.db.execute(s)
            if cur.description:   # as mysql --batch: a header line, then tabs; nothing for an empty result
                rows = cur.fetchall()
                out += ['\t'.join(str(v) for v in r) for r in ([[d[0] for d in cur.description]] + rows if rows else [])]
        return ''.join(line + '\n' for line in out)

    def rows(self, text):
        return self.db.execute(text).fetchall()


real_sql = lt.sql
with tempfile.TemporaryDirectory() as root:
    fake_server(root)
    modes = {'classes': class_args(root, count=5), 'plain': lt.parse(['setup', '--count', '5', '--hash-iterations', '0'])}
    for mode, a in modes.items():
        for owner in ('someone', 'loadbot0004', None):   # another player, the account of another bot, an account that is gone
            d = Database()
            lt.sql = d.run
            if owner:
                d.db.execute('INSERT INTO accounts (id, name) VALUES (77, ?)', (owner,))
            d.db.execute("INSERT INTO players (id, name, account_id, posx, posy, posz) VALUES (9, 'loadbot aad', 77, 1, 2, 3)")
            before = [d.rows('SELECT * FROM ' + t) for t in ('accounts', 'players', 'player_storage')]
            text = exits(lt.setup, a) or ''
            eq('already belong to a character of another account: loadbot aad.' in text, True, '%s, %s: setup stops: %r' % (mode, owner, text))
            eq([d.rows('SELECT * FROM ' + t) for t in ('accounts', 'players', 'player_storage')], before, '%s, %s: nothing written' % (mode, owner))
        d = Database()
        lt.sql = d.run
        eq([exits(lt.setup, a), exits(lt.setup, a)], [None, None], '%s: setup twice over its own bots' % mode)
        eq(d.rows('SELECT COUNT(*), COUNT(DISTINCT account_id) FROM players'), [(5, 5)], '%s: a character an account' % mode)
        # a bot of an earlier setup with another level or vocation: refused as a whole, whatever the others are
        d.db.execute('UPDATE players SET posx = 5')
        for column, value in (('level', 101), ('level', 99), ('vocation', 3)):
            old = d.rows("SELECT %s FROM players WHERE name = 'Loadbot Aac'" % column)[0][0]
            d.db.execute("UPDATE players SET %s = %d WHERE name = 'Loadbot Aac'" % (column, value))
            before = [d.rows('SELECT * FROM ' + t) for t in ('accounts', 'players', 'player_storage')]
            text = exits(lt.setup, a) or ''
            eq('1 bot(s) of an earlier setup do not fit this plan: Loadbot Aac (vocation ' in text
               and text.endswith('python3 -I server/tools/loadtest.py cleanup'), True, '%s, %s %d: %r' % (mode, column, value, text))
            eq([d.rows('SELECT * FROM ' + t) for t in ('accounts', 'players', 'player_storage')], before, '%s: nothing written' % mode)
            d.db.execute("UPDATE players SET %s = %d WHERE name = 'Loadbot Aac'" % (column, old))
        eq(exits(lt.setup, a), None, '%s: the same bots fit again' % mode)
    # the review of #851: other options over old bots (level 100 on an Ogre 250, level 300 on a Wolf 90)
    d = Database()
    lt.sql = d.run
    old, new = class_args(root, count=5, levels='100'), class_args(root, count=8, levels='100,300')
    eq(exits(lt.setup, old), None, 'five bots of level 100')
    new.db = 'chaos'
    text = exits(lt.setup, new) or ''
    eq('2 bot(s) of an earlier setup' in text and 'Loadbot Aab (vocation 4 level 100, the plan: vocation 4 level 300); Loadbot Aad' in text
       and text.endswith('loadtest.py cleanup --db chaos'), True, 'the plan of today over old bots: %r' % text)
    eq(d.rows('SELECT COUNT(*), MAX(level) FROM players'), [(5, 100)], 'no bot added or moved')
    eq(exits(lt.setup, class_args(root, count=8, levels='100')), None, 'more bots of the same plan')
    eq(d.rows('SELECT COUNT(*) FROM players'), [(8,)], 'three added to the five')
    # the statements alone, without the check before them (a name taken in between)
    d = Database()
    d.db.execute("INSERT INTO accounts (id, name) VALUES (77, 'someone')")
    d.db.execute("INSERT INTO players (id, name, account_id, posx, posy, posz) VALUES (9, 'Loadbot Aad', 77, 1, 2, 3)")
    st = statements(root, count=5)
    d.run(None, st)
    d.db.execute('UPDATE players SET posx = 5 WHERE id != 9')
    d.run(None, st)
    eq(d.rows('SELECT account_id, posx, posy, posz FROM players WHERE id = 9'), [(77, 1, 2, 3)], 'the other character stays where it is')
    eq(d.rows('SELECT player_id FROM player_storage WHERE player_id = 9'), [], 'its campaign is not marked as finished')
    eq(d.rows('SELECT COUNT(*) FROM player_storage WHERE key = 7101034 AND value = 1'), [(4,)], 'the bots have the mark')
    eq(d.rows('SELECT COUNT(*) FROM players WHERE posx = 5'), [(0,)], 'the bots move back to their places')
lt.sql = real_sql

# cleanup proves that no account is left
real_sql = lt.sql
for answer_text, want in (('COUNT(*)\n0\n', None), ('COUNT(*)\n2\n', 'cleanup: the loadbot accounts are not all gone'),
                          ('', 'cleanup: the loadbot accounts are not all gone')):
    lt.sql = lambda args, st: answer_text if 'COUNT' in st[0] else ''
    eq(exits(lt.cleanup, lt.parse(['cleanup'])), want, 'accounts left: %r' % answer_text)
lt.sql = real_sql

for f in FAILS:
    print('FAIL ' + f)
print('loadtest_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
