#!/usr/bin/env python3
"""Tests of tester_style.py (O812, server/README.md "Bots ride mounts and wear cosmetics (O812)"): the seeded taste, the client pair gates read
from the server, the picks of an outfit, a mount and cosmetics within what the bot owns and the live pair draws, the ride rules by place, the
mount findings, the engine's step time and the speed proof, the change timing and the needs, the plain 10.98 outfit packets, the finding rules
of the windows, the relog check, pets and the store (test coins only), the lines, the report and the staff map words; then the wiring in
testers.py on fake bots: a ride with its speed check, a refused one, the look at the wardrobe with a new look and a cosmetic, the relog check,
the level-up wings, the decision and the report.

Run: python3 -I server/tools/tester_style_test.py (standard library only; no server)."""
import asyncio
import os
import random
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', '..', 'tools', 'ci'))
import tester_style as STY  # noqa: E402
import tester_social as SOC  # noqa: E402

FAILS = []
CHECKS = [0]


def eq(got, want, what):
    CHECKS[0] += 1
    if got != want:
        FAILS.append('%s: got %r, want %r' % (what, got, want))


def ok(cond, what):
    eq(bool(cond), True, what)


# ---------------------------------------------------------------- the taste
t0 = STY.taste(3, {'main': 'social', 'mix': {'social': 1.0}})
eq(t0, STY.taste(3, {'main': 'social', 'mix': {'social': 1.0}}), 'the taste is seeded by the index')
ok(STY.taste(3) != STY.taste(4), 'two bots, two tastes')
eq(sorted(t0['kinds']), sorted(STY.COSMETIC_KINDS), 'every cosmetic kind in its order')
ok(0.0 <= t0['vanity'] <= 1.0 and t0['palette'] in STY.PALETTES, 'vanity and palette in range')
_v = [STY.taste(i, {'main': 'social', 'mix': {'social': 1.0}})['vanity'] for i in range(40)]
_h = [STY.taste(i, {'main': 'hunter', 'mix': {}})['vanity'] for i in range(40)]
ok(sum(_v) > sum(_h), 'a social bot cares more for its look than a hunter')
_riders = sum(STY.taste(i)['rider'] for i in range(200))
ok(140 < _riders < 195, 'most bots ride when they own a mount (%d of 200)' % _riders)
for p in STY.PALETTES:
    ok(STY.palette_colours(p) and all(0 <= c < STY.COLOURS for c in STY.palette_colours(p)), 'palette %s: colour indexes of the client' % p)
_c = STY.colours({'palette': 'cool'}, random.Random(1))
ok(len(_c) == 4 and all(0 <= c < STY.COLOURS for c in _c), 'four colours in the palette range')

# ---------------------------------------------------------------- the client pair
eq(STY.live_pair('-- chaosClientPair = 70\nchaosClientPair = 88\n'), 88, 'config.lua chaosClientPair, not a comment')
eq(STY.live_pair('x = 1'), None, 'no pair: unknown')
_gates = STY.pair_gates('{ id = 301, key = "fp_a", kind = "footprint", pair = 75 },\n{ id = 302, key = "fp_b", kind = "footprint" },')
eq(_gates, {301: 75}, 'the pair gates of cosmetics_config.lua entries')
_real = STY.pair_gates()
ok(_real and all(isinstance(k, int) and v >= 54 for k, v in _real.items()), 'the real cosmetics_config.lua has pair gates (%d)' % len(_real))
eq(STY.pair_gates(path='/nonexistent/cosmetics_config.lua'), {}, 'no file: no gates')
eq(STY.pair_of_look(3600)[0], 83, 'a purchased head look needs pair 83')
eq(STY.pair_of_look(128), (None, None), 'a stock look needs none')
ok(STY.look_drawn(128, None) and not STY.look_drawn(3556, 77) and STY.look_drawn(3556, 78), 'drawn by the live pair')
eq(STY.row_pair({'id': 301, 'kind': 'footprint'}, _gates), 75, 'a row: its entry gate')
eq(STY.row_pair({'id': 9, 'kind': 'head', 'look': 3600}), 83, 'a head row: its kind and its look')
eq(STY.row_pair({'id': 9, 'kind': 'killfx'}), None, 'a plain row: none')

# ---------------------------------------------------------------- picks within what the bot owns and the pair draws
WARD = {'outfit': [{'l': 128, 'n': 'Citizen', 'o': 1, 'a': 3}, {'l': 129, 'n': 'Hunter', 'o': 1, 'a': 1}, {'l': 130, 'n': 'Mage'},
                   {'l': 3515, 'n': 'Costume', 'o': 1, 'a': 0}],
        'mount': [{'l': 368, 'n': 'Widow Queen', 'o': 1}, {'l': 369, 'n': 'Racing Bird'}, {'l': 3590, 'n': 'Pack Mount', 'o': 1}],
        'wings': [{'l': 1000, 'n': 'Ash Wings', 'o': 1}], 'aura': [], 'shader': [{'n': 'Glow', 'o': 1}]}
eq(STY.owned_outfits(WARD, 70), [(128, 'Citizen', 3), (129, 'Hunter', 1)], 'owned outfits the pair draws (no costume of pair 72 at 70)')
eq(len(STY.owned_outfits(WARD, 72)), 3, 'pair 72 draws the costume')
eq(STY.owned_mounts(WARD, 82), [(368, 'Widow Queen')], 'owned mounts, not one of pair 83 at 82')
eq(STY.pick_mount({'mount': []}, t0, random.Random(1)), None, 'no mount: walks')
eq(STY.pick_mount(WARD, t0, random.Random(1), current=368, pair=83), (3590, 'Pack Mount'), 'another mount than the current one')
for seed in range(30):
    o = STY.pick_outfit(WARD, t0, random.Random(seed), current=128, pair=70)
    ok(o['type'] == 129 and o['addons'] <= 1, 'outfit pick: another owned look, only its owned addons (seed %d)' % seed)
    ok(all(0 <= o[k] < STY.COLOURS for k in ('head', 'body', 'legs', 'feet')), 'outfit pick: colours of the palette')
eq(STY.pick_outfit({'outfit': [{'l': 130, 'n': 'Mage'}]}, t0, random.Random(1)), None, 'no owned outfit: none')
_all = STY.pick_outfit(WARD, dict(t0, addons=True), random.Random(4), current=129, pair=70)
eq((_all['type'], _all['addons'], _all['mount']), (128, 3, 0), 'a bot that wears every addon it owns')

ROWS = [{'id': 1, 'kind': 'footprint', 'name': 'Ember Steps', 'owned': True, 'art': 'ember'},
        {'id': 2, 'kind': 'footprint', 'name': 'Frost Steps', 'owned': True, 'selected': True, 'art': 'frost'},
        {'id': 3, 'kind': 'killfx', 'name': 'Ash Burst', 'owned': False},
        {'id': 4, 'kind': 'head', 'name': 'Horned Crown', 'owned': True, 'look': 3600},
        {'id': 5, 'kind': 'spellskin', 'name': 'Blue Fire', 'owned': True, 'line': 'fire'},
        {'id': 6, 'kind': 'spellskin', 'name': 'Green Fire', 'owned': True, 'line': 'fire', 'mine': True},
        {'id': 301, 'kind': 'footprint', 'name': 'Gated Steps', 'owned': True}]
for seed in range(40):
    got = STY.pick_cosmetics(ROWS, dict(t0, kinds=list(STY.COSMETIC_KINDS)), random.Random(seed), pair=74, gates=_gates, at_most=5)
    ids = [x[1] for x in got]
    ok(not {3, 4, 5, 301, 2} & set(ids), 'cosmetic picks: owned, not worn, drawn by the pair, a spell skin of its own line (seed %d)' % seed)
_got = STY.pick_cosmetics(ROWS, dict(t0, kinds=['head', 'spellskin']), random.Random(1), pair=83, gates=_gates)
eq([(k, i, n, ln) for k, i, n, ln in _got], [('head', 4, 'Horned Crown', None), ('spellskin', 6, 'Green Fire', 'fire')], 'at pair 83 the head too')
eq(STY.worn(ROWS), {'footprint': (2, 'Frost Steps', 'frost', None)}, 'the rows in use')

# ---------------------------------------------------------------- the ride rules by place
R = {'owns': True, 'rider': True, 'mounted': False, 'pz': False, 'kind': None, 'fight': False, 'tiles': 30, 'place': 'route'}
eq(STY.ride_rule(R)[0], 'on', 'a long walk between hunts: rides')
eq(STY.ride_rule(dict(R, place='town'))[0], 'on', 'a long walk in town: rides')
eq(STY.ride_rule(dict(R, tiles=5))[0], 'keep', 'a few steps: walks')
eq(STY.ride_rule(dict(R, owns=False))[0], 'keep', 'no mount: walks')
eq(STY.ride_rule(dict(R, rider=False))[0], 'keep', 'its taste: walks')
eq(STY.ride_rule(dict(R, pz=True))[0], 'keep', 'a protection zone: never mounts there')
for kind in ('dungeon', 'arena', 'raid'):
    eq(STY.ride_rule(dict(R, kind=kind, mounted=True))[0], 'off', 'off the mount in a %s' % kind)
    eq(STY.ride_rule(dict(R, kind=kind))[0], 'keep', 'never on in a %s' % kind)
eq(STY.ride_rule(dict(R, fight=True, mounted=True))[0], 'off', 'off before a fight')
eq(STY.ride_rule(dict(R, place='hunt', mounted=True))[0], 'off', 'at the hunt: on foot')
eq(STY.ride_rule(dict(R, mounted=True))[0], 'keep', 'mounted on a long walk: rides on')

# ---------------------------------------------------------------- mount findings
B0 = {'mounted': False, 'pz': False, 'speed': 220, 'baseSpeed': 220, 'current': 368}
eq(STY.mount_findings(B0, dict(B0, mounted=True, speed=260), 'on'), [], 'mounted, faster: fine')
eq(STY.mount_findings(B0, dict(B0, mounted=True, speed=220), 'on')[0][0], 'mount speed not applied', 'mounted at the foot speed')
eq(STY.mount_findings(B0, B0, 'on')[0][0], 'mount refused where it is allowed', 'not mounted, no word, outside a zone')
eq(STY.mount_findings(B0, B0, 'on', ['You are exhausted.']), [], 'the engine\'s exhaustion is no finding')
eq(STY.mount_findings(dict(B0, current=0), B0, 'on'), [], 'no current mount: the engine opens the window')
eq(STY.mount_findings(B0, dict(B0, pz=True), 'on'), [], 'a refusal in a protection zone is right')
eq(STY.mount_findings(None, dict(B0, pz=True, mounted=True), None)[0][0], 'mount kept where it is not allowed', 'mounted in a protection zone')
_M = dict(B0, mounted=True, speed=260)
eq(STY.mount_findings(_M, _M, 'off')[0][0], 'dismount refused', 'toggled off, still mounted')
eq(STY.mount_findings(_M, dict(B0, speed=260), 'off')[0][0], 'dismount left the mount speed', 'off the mount, its speed kept')
eq(STY.mount_findings(_M, B0, 'off'), [], 'off the mount, the foot speed back')
# O832: a fight between the reads moves the speed by itself (the out-of-combat speed of the charms): no verdict on the mount's part
eq(STY.mount_findings(dict(_M, inFight=True), dict(B0, speed=260, inFight=False), 'off'), [], 'O832: the fight ended between the reads')
eq(STY.mount_findings(dict(_M, inFight=False), dict(B0, speed=260, inFight=True), 'off'), [], 'O832: a fight began between the reads')
eq(STY.mount_findings(dict(_M, inFight=True), dict(B0, speed=260, inFight=True), 'off'), [], 'O832: in a fight at both reads')
eq(STY.mount_findings(_M, dict(B0, speed=260, baseSpeed=int(B0.get('baseSpeed') or 220) + 2), 'off'), [], 'O832: a level up between the reads')
eq(STY.mount_findings(dict(_M, inFight=False), dict(B0, speed=260, inFight=False), 'off')[0][0], 'dismount left the mount speed', 'O832: calm at both reads: still the bug')
eq(STY.mount_findings(dict(B0, inFight=True), dict(B0, mounted=True, speed=220, inFight=False), 'on'), [], 'O832: mount speed not judged across a fight')
eq(STY.mount_findings(B0, {'err': 'x'}, 'on'), [], 'a helper error is no finding')

# ---------------------------------------------------------------- the step time and the speed proof
eq(STY.step_ms(220), 550, 'step time at speed 220 on plain ground (the engine formula on half the speed, 50 ms steps)')
ok(STY.step_ms(320) < STY.step_ms(220), 'faster mounted')
eq(STY.step_ms(0) is None or STY.step_ms(0) > 0, True, 'speed 0 reads')
_tr = [(0.0, (1, 1, 7), False), (1.0, (3, 1, 7), False), (1.5, (3, 1, 6), False), (3.0, (4, 1, 6), True), (3.4, (5, 1, 6), True)]
eq(STY.pace_samples(_tr), [(False, 2, 1.0), (True, 1, 0.4)], 'pace samples: one floor, one mount state')
_st = {'pairs': [[220, 260], [220, 262], [222, 262]], 'pace': {'foot': [40, 14.0], 'mounted': [40, 12.0]}}
_p = STY.speed_proof(_st)
eq((_p['verdict'], _p['gain'], _p['rides'], _p['walk_foot_ms'], _p['walk_mount_ms']), ('applied', 40, 3, 350, 300),
   'the speed proof: applied, the gain of a toggle, walked times')
_p = STY.speed_proof({'pairs': [[220, 220]]})
eq(_p['verdict'], 'not applied', 'the same speed mounted: not applied')
eq(STY.speed_proof({})['verdict'], 'unknown', 'no ride: unknown')
_p = STY.speed_proof({'pairs': [[220, 400]], 'pace': {'foot': [40, 14.0], 'mounted': [40, 14.0]}})
ok(_p['lead'], 'the walk is not faster mounted: a lead')
# O822: the run of 2026-11-30: every foot speed of 150 high level bots (median 2536) and three rides of lower level bots (2036 -> 2056).
# The medians of the two lists said "not applied"; the same bot before and after its own toggle gained +20 each time
_st = {'foot': [2536] * 140 + [2036] * 3, 'mounted': [2056] * 3, 'pairs': [[2036, 2056], [1800, 1820], [2400, 2420]]}
_p = STY.speed_proof(_st)
eq((_p['verdict'], _p['gain'], _p['foot_speed'], _p['mount_speed']), ('applied', 20, 2036, 2056), 'O822: paired speeds: applied (+20)')
eq(STY.speed_proof({'foot': [2536], 'mounted': [2056]})['verdict'], 'unknown', 'O822: speeds of other bots are never compared')
_sp = STY.new_stats()
eq(STY.add_speed_pair(_sp, {'mounted': False, 'speed': 300}, {'mounted': True, 'speed': 320}), [300, 320], 'a ride: foot, mounted')
eq(STY.add_speed_pair(_sp, {'mounted': True, 'speed': 320}, {'mounted': False, 'speed': 300}), [300, 320], 'a dismount: foot, mounted')
eq(STY.add_speed_pair(_sp, {'mounted': False, 'speed': 300}, {'mounted': False, 'speed': 300}), None, 'a refused toggle: no pair')
eq(STY.add_speed_pair(_sp, None, {'mounted': True, 'speed': 300}), None, 'no state before: no pair')
eq(_sp['speed']['pairs'], [[300, 320], [300, 320]], 'two pairs kept')

# ---------------------------------------------------------------- when to change, the needs
eq(STY.change_due(100.0, 80.0, t0)[0], False, 'never twice within a minute')
eq(STY.change_due(1000.0, 500.0, t0, {'level': 900.0}), (True, 'a level up: a new look'), 'after a level up')
eq(STY.change_due(1000.0, 500.0, t0, {'party': 990.0})[0], True, 'before a party')
eq(STY.change_due(1000.0, 950.0, t0, {'level': 900.0})[0], False, 'a level up before the last change is no reason')
eq(STY.change_due(2000.0, 500.0, t0, {'level': 1300.0})[0] in (True, False), True, 'an old event reads')
eq(STY.change_due(1000.0, 600.0, dict(t0, vanity=0.9), in_town=True)[0], True, 'a vain bot in town')
eq(STY.change_due(1000.0, 900.0, dict(t0, vanity=0.1), in_town=True)[0], False, 'a plain bot in town: not yet')
eq(STY.change_due(0.0, None, t0)[0], True, 'never changed: due')
eq(STY.change_due(500.0 + STY.STYLE_GAP[1], 500.0, dict(t0, vanity=0.0))[0], True, 'the taste\'s gap')
eq(STY.needs({'free': False}), {}, 'a bot a check holds: no need')
eq(STY.needs({'free': True, 'fight': True}), {}, 'in a fight: no need')
_n = STY.needs({'free': True, 'since_login': 30.0, 'checked': False, 'now': 30.0}, None, t0)['style']
ok(_n[0] >= 48 and 'login' in _n[1], 'after a login: the relog check is a need')
_n = STY.needs({'free': True, 'since_login': 5.0, 'checked': False, 'now': 5.0, 'last_change': 0.0}, None, t0)['style']
ok(_n[0] < 5, 'just logged in: not yet')
_n = STY.needs({'free': True, 'checked': True, 'now': 1000.0, 'last_change': 500.0, 'events': {'level': 990.0}}, None, t0)['style']
eq(_n[0], 55.0, 'a level up: a strong need')
_n2 = STY.needs({'free': True, 'checked': True, 'now': 1000.0, 'last_change': 500.0, 'events': {'level': 990.0}, 'resting': True}, None, t0)
eq(_n2['style'][0], 65.0, 'more in the temple\'s rest')


# ---------------------------------------------------------------- the plain 10.98 wire
def s16(text):
    b = text.encode('latin-1')
    return struct.pack('<H', len(b)) + b


def outfit_bytes(look, h, b, lg, f, a, mount):
    return struct.pack('<H5BH', look, h, b, lg, f, a, mount)


WIN = (b'\x00\x01\xc8' + outfit_bytes(128, 10, 20, 30, 40, 3, 368) + b'\x02' + struct.pack('<H', 128) + s16('Citizen') + b'\x03'
       + struct.pack('<H', 129) + s16('Hunter') + b'\x01' + b'\x01' + struct.pack('<H', 368) + s16('Widow Queen'))
_w = STY.parse_outfit_window(WIN)
eq(_w['current'], {'type': 128, 'head': 10, 'body': 20, 'legs': 30, 'feet': 40, 'addons': 3, 'mount': 368}, 'the window: the current look')
eq((_w['outfits'], _w['mounts']), ([(128, 'Citizen', 3), (129, 'Hunter', 1)], [(368, 'Widow Queen')]), 'the window: outfits and mounts')
eq(STY.parse_outfit_window(b'\xc8\x00\x00'), None, 'a stray 0xC8 byte is no window')
eq(STY.parse_outfit_window(WIN[:-4]), None, 'a cut window is none')
_wx = (b'\x00\x01\xc8' + outfit_bytes(128, 10, 20, 30, 40, 3, 368) + struct.pack('<HH', 5, 0) + s16('glow') + b'\x01' + struct.pack('<H', 128)
       + s16('Citizen') + b'\x03' + b'\x00' + b'\x00\x00\x00')
_wx = STY.parse_outfit_window(_wx)
eq((_wx['current']['mount'], _wx['current']['wings'], _wx['outfits'], _wx['mounts']), (368, 5, [(128, 'Citizen', 3)], []),
   'F2: the window of a login with the markers (wings, aura, shader after the current look)')
_ch = b'\x8e' + struct.pack('<I', 77) + outfit_bytes(129, 1, 2, 3, 4, 1, 0) + b'\x8e' + struct.pack('<I', 77) + outfit_bytes(129, 1, 2, 3, 4, 1, 368)
eq(STY.parse_outfit_change(_ch, 77)['mount'], 368, '0x8E: the newest outfit of its own creature')
eq(STY.parse_outfit_change(_ch, 78), None, 'another creature: none')
eq(STY.parse_outfit_change(b'\x8e' + struct.pack('<I', 77) + struct.pack('<HHH', 0, 2160, 0), 77), {'type': 0, 'item': 2160, 'mount': 0},
   'an item look')
_o = {'type': 129, 'head': 1, 'body': 2, 'legs': 3, 'feet': 4, 'addons': 1, 'mount': 368}
eq(STY.pkt_set_outfit(_o), b'\xd3' + outfit_bytes(129, 1, 2, 3, 4, 1, 368), '0xD3: the set outfit packet')
eq((STY.pkt_mount(True), STY.pkt_mount(False), STY.PKT_OUTFIT_WINDOW), (b'\xd4\x01', b'\xd4\x00', b'\xd2'), 'the mount and window packets')
ok(STY.same_look(_o, STY.parse_outfit_change(_ch, 77)), 'the look it asked for came back')
ok(not STY.same_look(_o, dict(_o, addons=0)), 'other addons: not the same look')

# ---------------------------------------------------------------- the finding rules of the windows
eq(STY.wardrobe_problems(WARD, 83), [], 'a good wardrobe at pair 83')
eq([k for k, _ in STY.wardrobe_problems(WARD, 70)], ['a look the client pair does not draw'] * 2, 'pair 70: the costume and the mount of 72 / 83')
eq(STY.wardrobe_problems(None)[0][0], 'the wardrobe answered nothing usable', 'nil wardrobe')
eq(STY.wardrobe_problems({'outfit': 'x'})[0][0], 'the wardrobe answered nothing usable', 'a list that is no list')
eq(STY.wardrobe_problems({'outfit': {}}), [], 'an empty Lua table is an empty list')
_bad = STY.wardrobe_problems({'outfit': [{'n': 'nil', 'o': 1}]}, 83)
eq(sorted(k for k, _ in _bad), ['a wardrobe row with a nil look', 'a wardrobe row with a nil name'], 'a row with a nil look and name')
eq(STY.rows_problems(ROWS, 88, _gates), [], 'good rows at pair 88')
eq([k for k, _ in STY.rows_problems(ROWS, 74, _gates)], ['a look the client pair does not draw'] * 2, 'pair 74: the head and the gated footprint')
eq(STY.rows_problems(None)[0][0], 'the Cosmetics window answered nothing usable', 'nil rows')
eq(STY.rows_problems([{'id': 9, 'kind': 'killfx', 'name': 'x', 'how': 'Store: %s coins'}])[0][0], 'a Cosmetics row with a nil text', 'a %s in a text')
eq(STY.looks_problems({'f': 'frost'}, ROWS), [], 'its worn footprint shown')
eq(STY.looks_problems({'f': 'ember'}, ROWS)[0][0], 'a cosmetic shown that is not worn', 'another footprint shown')
_rows2 = [dict(ROWS[0], owned=False)]
eq(STY.looks_problems({'f': 'ember'}, _rows2)[0][0], 'a cosmetic shown that is not unlocked', 'a footprint it never unlocked')
eq(STY.looks_problems({'f': 'unknown'}, ROWS), [], 'a piece the window does not list: not judged')
eq(STY.looks_problems(False, ROWS), [], 'nothing shown')
# O822: the look a select broadcasts comes before the rows of the same select: judged against those rows, never the old ones
_old = [dict(r, selected=None) if r['kind'] == 'footprint' else dict(r) for r in ROWS]
_new = [dict(r) for r in ROWS]   # frost (id 2) in use
ok(STY.looks_problems({'f': 'frost'}, _old), 'the old rows would call the new footprint not worn (the race of the report)')
_cv = STY.CosmeticView(_old)
_cv.on_looks({'f': 'frost'})
eq(_cv.on_state(_new), [], 'O822: the look judged against the rows that follow it: no finding')
eq((_cv.rows, _cv.pending), (_new, None), 'the view keeps the new rows, nothing waits')
_cv.on_looks({'f': 'frost'})
eq(_cv.on_state(_old)[0][0], 'a cosmetic shown that is not worn', 'O822: rows that still do not wear it: a finding')
eq(_cv.on_state(_old), [], 'judged once')
eq(_cv.on_state('x'), [], 'rows that are no list: ignored')
eq(_cv.rows, _old, 'and kept out')
eq(STY.dissolve_problems({'m': 'melt'}, 72)[0][0], 'a kill dissolve the client pair does not draw', 'a dissolve of pair 73 at 72')
eq(STY.dissolve_problems({'m': 'melt', 'p': 1}, 88), [], 'at pair 88 fine')
_saved = {'worn': {'footprint': 2, 'head': 4}, 'outfit': _o, 'mount': 368}
eq(STY.lost_after_relog(_saved, {'footprint': (2, 'x', None, None), 'head': (4, 'y', None, 3600)}, dict(_o)), [], 'all on after the relog')
_lost = STY.lost_after_relog(_saved, {'footprint': (2, 'x', None, None)}, dict(_o, addons=0, mount=369))
eq([k for k, _ in _lost], ['a cosmetic lost after relog', 'the outfit changed after relog', 'a cosmetic lost after relog'],
   'the head, the addons and the mount lost')
eq(STY.lost_after_relog(None, {}, None), [], 'the first login: nothing to compare')
eq(STY.window_problems(_w, WARD, 83)[0][0] if STY.window_problems(_w, WARD, 83) else None, 'the wardrobe and the outfit window disagree',
   'the window lacks the costume and the pack mount')
_ward2 = {'outfit': WARD['outfit'][:2], 'mount': WARD['mount'][:1]}
eq(STY.window_problems(_w, _ward2, 83), [], 'the window and the wardrobe agree')

# ---------------------------------------------------------------- pets and the store
_ps = {'pets': [{'species': 'wolf', 'canSummon': True}, {'species': 'cat', 'canSummon': False}]}
eq(STY.pick_pet(_ps, t0, random.Random(1)), 'wolf', 'a pet that can come')
eq(STY.pick_pet(dict(_ps, out='wolf'), t0, random.Random(1)), None, 'one is out already')
eq(STY.pet_problems('wolf', {'out': None}, [])[0][0], 'a pet summon refused although owned', 'not out, no word')
eq(STY.pet_problems('wolf', {'out': None, 'rest': 30}, []), [], 'resting: the state says why')
eq(STY.pet_problems('wolf', {'out': None}, ['Not here.']), [], 'a word came')
_cats = [{'name': 'Boosts'}, {'name': 'Mounts'}, {'name': 'Footprints'}]
eq(STY.store_category(_cats, {'store': ['Pets', 'Footprints', 'Mounts']}), (3, 'Footprints'), 'the first category of its taste the store sells')
eq(STY.store_category(_cats, {'store': ['Pets']}), None, 'nothing it wants')
_offers = [{'title': 'A', 'cost': 100, 'owned': True}, {'title': 'B', 'cost': 4000}, {'title': 'C', 'cost': 300}]
eq(STY.pick_store(_offers, 5000, 0, random.Random(1)), (3, _offers[2]), 'an offer not owned, at most half its coins')
eq(STY.pick_store(_offers, 5000, STY.BUY_MAX, random.Random(1)), None, 'no more than BUY_MAX a run')
eq(STY.pick_store(_offers, 0, 0, random.Random(1)), None, 'no test coins: nothing bought')
eq(STY.store_problems(5000, 4700, 300, True), [], 'charged and owned')
eq(STY.store_problems(5000, 4700, 300, False)[0][0], 'a store item that charges and gives nothing', 'charged and not owned')
eq(STY.store_problems(5000, 4000, 300, True)[0][0], 'the store took more than the price', 'charged too much')
eq(STY.store_problems(5000, 5000, 300, False), [], 'refused: nothing taken')

# ---------------------------------------------------------------- the lines
for k in ('show_look', 'show_piece', 'show_mount', 'show_buy'):
    ok(k in SOC.LINES and SOC.LINES[k]['pt'] and SOC.LINES[k]['en'], 'the line %s is a line of the talk' % k)
ok(any('olha minha {what} nova' == x for x in SOC.LINES['show_piece']['pt']), '"olha minha asa nova"')
_allw = [x for k in STY.LINES.values() for lang in k.values() for x in lang]
try:
    import check_names as CN  # noqa: E402
except ImportError:
    CN = None
if CN is not None:
    eq([x for x in _allw if CN.name_hit(x)], [], 'no line names another game or server (check_names.py)')
ok(all(len(x) <= 40 and x.encode('latin-1', 'replace').decode('latin-1') == x for x in _allw), 'short lines that fit the protocol')
_tk = SOC.Talker('Tester Aaa', 1, {'main': 'social', 'mix': {'social': 1.0}})
_tk.next_ok = 0.0
_line = _tk.line('show_piece', 1000.0, False, None, what='asa')
ok(_line and 'asa' in _line, 'the talk says a show line with its piece: %r' % _line)

# ---------------------------------------------------------------- the report and the staff map
_st = STY.new_stats()
eq(STY.report_lines(None), [], 'no section without numbers')
STY.add_speed(_st, False, 220)
STY.add_speed(_st, True, 260)
STY.add_speed_pair(_st, {'mounted': False, 'speed': 220}, {'mounted': True, 'speed': 260})
STY.add_pace(_st, [(False, 2, 0.7), (True, 2, 0.6)])
STY.count(_st['worn'], 'footprint')
_st['findings']['mount speed not applied'] = {'n': 2, 'first': {'bot': 'Tester Aaa', 'detail': 'speed 220 on foot, 220 mounted'}, 'examples': []}
_lines = STY.report_lines(_st)
eq(_lines[0], '== Mounts and cosmetics (O812)', 'the section heading')
ok(any('the mount speed is applied' in x for x in _lines) and any('footprint 1' in x for x in _lines), 'speed and worn kinds')
ok(any('220 on foot, 260 mounted, +40 a toggle' in x and 'medians of 1' in x for x in _lines), 'O822: the paired speeds in the report')
ok(any('2x mount speed not applied' in x for x in _lines), 'the findings')
eq(STY.view({'mounted': True, 'mount_name': 'Widow Queen', 'outfit_name': 'Hunter', 'pieces': ['Frost Steps'], 'pet': 'wolf'}),
   'rides Widow Queen; wears Hunter; with Frost Steps; pet wolf', 'the staff map words')
eq(STY.view({}), None, 'nothing known: no words')
eq(STY.view({'mount_name': 'Widow Queen'}), 'walks (owns Widow Queen)', 'owns a mount, walks')

# ---------------------------------------------------------------- the wiring in testers.py
import testers as T  # noqa: E402

STY.MOUNT_WAIT, STY.OUTFIT_WAIT, STY.WINDOW_WAIT = 0.01, 0.4, 0.4


class Args:
    host = '10.0.0.1'
    ops = {'cosmetics': 225, 'levelWings': 191, 'shop': 218, 'pets': 254}
    after_login = ''
    on_answer = None
    walk = True
    closed = False
    journey = False
    video = False
    checks = False
    keystones = False
    client_pair = 83


class Conn:
    def __init__(self, bot=None):
        self.out = []
        self.bot = bot
        self.echo = True

        class W:
            async def drain(self):
                return None
        self.w = W()

    def send(self, b):
        self.out.append(b)
        if b[:1] == b'\xd3' and self.bot is not None and self.echo:   # the server shows the new outfit (0x8E)
            self.bot.read(b'\x8e' + struct.pack('<I', self.bot.cid) + b[1:12])


T.ONLINE.clear()
T.PARTY_BUSY.clear()
res = T.Results(2)


def mk(i, name):
    b = T.TesterBot(i, {'account': 'x', 'password': 'x', 'name': name, 'level': 100, 'class': 'Ranger'}, Args(), 1, res,
                    {'rotation': [], 'heal': None})
    b.conn, b.cid, b.alive, b.last_pos = Conn(b), 0x10000000 + i, True, (1000, 1000, 7)
    b.conn.bot = b
    b.answers = {}
    b.cmds = []

    async def says(command, kind, wait=4.0):
        b.cmds.append(command)
        v = b.answers.get(command)
        return v.pop(0) if isinstance(v, list) else v
    b.helper_says = says
    return b


REQS = {}


async def fake_request(self, opname, action, data, expect, timeout):
    REQS.setdefault(self.bot.name, []).append((opname, action, data))
    f = self.bot.__dict__.get('fake_answers', {}).get((opname, action))
    return f(data) if callable(f) else f


T.KeyIO.request = fake_request
clock = {'stop': False, 'until': time.monotonic() + 60}

A = mk(1, 'Tester Aaa')
ok(A.style_free(), 'a walking bot may ride and dress')
T.PARTY_BUSY.update(['Tester Aaa'])
ok(not A.style_free(), 'a bot a party check holds: left alone')
T.PARTY_BUSY.clear()
ok(not mk(9, 'Tester Iii').__class__(9, {'account': 'x', 'password': 'x', 'name': 'Tester Iii', 'level': 1, 'class': 'Ranger'},
                                     type('AC', (Args,), {'closed': True})(), 1, res, {'rotation': [], 'heal': None}).style_free(),
   'closed test mode: no style')
eq(res.d['style']['pair'] if 'style' in res.d else 83, 83, 'the live pair in the numbers')

# a ride on a long walk: the toggle, the speed before / after, a ride counted
A.style_of()['mounts'] = [(368, 'Widow Queen')]
A.style_of()['checked'] = True
A.style_of()['taste']['rider'] = True
A.answers['mount state'] = [{'pz': False, 'mounted': False, 'speed': 220, 'baseSpeed': 220, 'current': 368},
                            {'pz': False, 'mounted': True, 'speed': 262, 'baseSpeed': 220, 'current': 368}]
asyncio.run(A.ride_for(clock, 'route', 40))
ok(b'\xd4\x01' in A.conn.out, 'the mount button packet')
st = res.d['style']
eq((st['mounts']['rides'], st['speed']['foot'], st['speed']['mounted']), (1, [220], [262]), 'a ride with its speeds')
eq(st['speed']['pairs'], [[220, 262]], 'O822: the ride paired: the same bot before and after')
eq(st['findings'], {}, 'no finding')
ok(A.style['mounted'], 'it rides')
# at the hunt: off
A.style['toggle_at'] = -99.0
A.answers['mount state'] = [{'pz': False, 'mounted': True, 'speed': 262, 'baseSpeed': 220, 'current': 368},
                            {'pz': False, 'mounted': False, 'speed': 220, 'baseSpeed': 220, 'current': 368}]
asyncio.run(A.ride_for(clock, 'hunt', 0))
eq((b'\xd4\x00' in A.conn.out, st['mounts']['dismounts']), (True, 1), 'off the mount at the hunt')
# a short walk: no toggle, no helper
A.style['toggle_at'] = -99.0
_n = len(A.cmds)
asyncio.run(A.ride_for(clock, 'route', 3))
eq(len(A.cmds), _n, 'a few steps: walked, nothing asked')
# refused where allowed, the speed not applied
Bb = mk(2, 'Tester Bbb')
Bb.style_of().update(mounts=[(368, 'Widow Queen')], checked=True)
Bb.style['taste']['rider'] = True
Bb.answers['mount state'] = [{'pz': False, 'mounted': False, 'speed': 220, 'current': 368}, {'pz': False, 'mounted': False, 'speed': 220, 'current': 368}]
asyncio.run(Bb.ride_for(clock, 'route', 40))
ok('mount refused where it is allowed' in st['findings'], 'refused outside a zone: a finding')
Bb.style['toggle_at'] = -99.0
Bb.answers['mount state'] = [{'pz': False, 'mounted': False, 'speed': 220, 'current': 368}, {'pz': False, 'mounted': True, 'speed': 220, 'current': 368}]
asyncio.run(Bb.ride_for(clock, 'route', 40))
ok('mount speed not applied' in st['findings'], 'mounted at the foot speed: a finding')
# the temple: mounted in a protection zone
Bb.answers['mount state'] = {'pz': True, 'mounted': True, 'speed': 220, 'lookMount': 368}
asyncio.run(Bb.ride_check_pz(clock))
ok('mount kept where it is not allowed' in st['findings'], 'mounted in the temple: a finding')
# a bot with no mount walks (and is counted)
Cc = mk(3, 'Tester Ccc')
Cc.style_of()['checked'] = True
asyncio.run(Cc.ride_for(clock, 'route', 40))
eq((st['mounts']['walked_no_mount'], Cc.cmds), (1, []), 'no mount: walks, counted')

# the look at the wardrobe: the relog check, a new outfit (0xD3 shown back by 0x8E), a cosmetic, the line to its party
D = mk(4, 'Tester Ddd')
D.style_of()['taste'].update(buyer=False, kinds=['footprint'] + [k for k in STY.COSMETIC_KINDS if k != 'footprint'])
D.style['saved'] = {'worn': {'footprint': 2}, 'outfit': None, 'mount': None}
_rows = [dict(r) for r in ROWS if r['id'] in (1, 2)]


def _select(data):
    for r in _rows:
        if r['kind'] == data['kind']:
            r['selected'] = r['id'] == data['id'] or None
    return {'action': 'result', 'data': {'ok': True, 'text': 'Done.'}}


D.fake_answers = {('cosmetics', 'wardrobe'): {'action': 'wardrobe', 'data': {'outfit': WARD['outfit'][:2], 'mount': WARD['mount'][:1],
                                                                             'wings': WARD['wings'], 'aura': [], 'shader': []}},
                  ('cosmetics', 'state'): lambda d: {'action': 'state', 'data': {'rows': [dict(r) for r in _rows]}},
                  ('cosmetics', 'select'): _select,
                  ('pets', 'get'): {'action': 'state', 'data': {'pets': []}}}


async def _win():
    D.style['window'] = {'current': {'type': 128, 'head': 1, 'body': 1, 'legs': 1, 'feet': 1, 'addons': 0, 'mount': 0},
                         'outfits': [(128, 'Citizen', 3), (129, 'Hunter', 1)], 'mounts': [(368, 'Widow Queen')]}
    return D.style['window']
D.style_window = _win
said = []
D.talk = lambda kind, channel='say', to=None, **kw: said.append((kind, channel, kw.get('what'))) or 'x'
D.style['login_at'] = time.monotonic() - 30
_need = STY.needs(D.style_state(time.monotonic()), D.persona, D.style['taste'])
ok(_need['style'][0] >= 48, 'after a login: the look at the wardrobe is a need')
ok('style' in [D.decide(time.monotonic())[0] for _ in range(30)], 'the act loop picks it')
eq(asyncio.run(D.do_style(clock)), True, 'the look at the wardrobe')
eq([r[:2] for r in REQS['Tester Ddd'][:2]], [('cosmetics', 'wardrobe'), ('cosmetics', 'state')], 'the wardrobe, then the Cosmetics window')
eq([k for k in st['findings'] if 'relog' in k], [], 'its footprint is still on after the login')
_set = [p for p in D.conn.out if p[:1] == b'\xd3']
ok(_set and D.style['outfit'] and D.style['outfit']['type'] in (128, 129), 'a new outfit of the ones it owns, shown back')
ok(('cosmetics', 'select', {'kind': 'footprint', 'id': 1}) in REQS['Tester Ddd'], 'the footprint it owns and did not wear')
ok(D.style['mount'] == (368, 'Widow Queen') and D.style['mounts'] == [(368, 'Widow Queen')], 'its mount picked')
ok(said and said[-1][0] in ('show_look', 'show_piece', 'show_mount'), 'it shows the look in chat')
eq((st['bots'], st['unlocks'].get('outfit'), st['unlocks'].get('wings')), (1, 2, 1), 'the unlocks counted once')
ok(D.style['last_change'] is not None and D.style['next_ok'] > time.monotonic(), 'the change is noted, the next look waits')
ok(D.style['saved']['worn'].get('footprint') == 1, 'what it wears is kept for the next relog check')
# a relog that lost the footprint
D.style_login()
_rows[0]['selected'] = None
asyncio.run(D.do_style(clock))
ok('a cosmetic lost after relog' in st['findings'], 'the footprint gone after the login: a finding')
# an outfit the server does not show back
D.conn.echo = False
D.style['last_change'] = None
D.style['events'] = {}
asyncio.run(D.style_change(T.CheckIO(D, clock), D.style['wardrobe'], D.style['rows'], 'test'))
ok('an outfit refused although owned' in st['findings'], 'no 0x8E with the new look: a finding')
D.conn.echo = True
# the wardrobe answers nothing: a failure, no crash
E = mk(5, 'Tester Eee')
E.fake_answers = {}
eq(asyncio.run(E.do_style(clock)), False, 'no answer to the wardrobe: a failure')
ok(any(k.startswith('style:') for k in res.d['failures']), 'counted with its reason')

# the level-up wings: its own `play` clears the wait, none in time is a finding
F = mk(6, 'Tester Fff')
F.style_event('level')
F.style_ext(191, {'action': 'play', 'data': {'id': F.cid, 'lv': 101, 'n': 1}})
F.style_tick(time.monotonic() + 10)
ok('level-up wings not played' not in st['findings'], 'its own wings came')
F.style['events'] = {}
F.style_event('level')
F.style_tick(time.monotonic() + 10)
ok('level-up wings not played' in st['findings'], 'no wings after its level up: a finding')
G = mk(7, 'Tester Ggg')
G.style_event('level')
G.style_ext(191, {'action': 'play', 'data': {'id': 999, 'lv': 50, 'n': 1}})
_n0 = st['findings']['level-up wings not played']['n']
G.style_tick(time.monotonic() + 0.5 + STY.LEVEL_WINGS_WAIT)
eq(st['findings']['level-up wings not played']['n'], _n0, 'a crowd\'s plays in the same seconds: no finding (the viewer budget)')
# the looks broadcast and a dissolve kill
F.style['rows'] = [dict(ROWS[0], owned=False)]
F.style_ext(225, {'action': 'looks', 'data': {'names': {'Tester Fff': {'f': 'ember'}}}})
ok('a cosmetic shown that is not unlocked' not in st['findings'], 'O822: the look waits for the rows that follow it')
F.style_ext(225, {'action': 'state', 'data': {'rows': [dict(ROWS[0], owned=False)]}})
ok('a cosmetic shown that is not unlocked' in st['findings'], 'a footprint shown on the bot that it never unlocked')
# O822: a select: the server sends the new look, then the new rows, then the result; the bot held the rows of before the select
Gg = mk(13, 'Tester Ggh')
Gg.style_of()['rows'] = _old
_nw = dict(st['findings'].get('a cosmetic shown that is not worn') or {}).get('n', 0)
Gg.style_ext(225, {'action': 'looks', 'data': {'names': {'Tester Ggh': {'f': 'frost'}, 'Tester Other': {'f': 'ember'}}}})
Gg.style_ext(225, {'action': 'state', 'data': {'rows': _new}})
Gg.style_ext(225, {'action': 'result', 'data': {'ok': True, 'text': 'Frost Steps is in use.'}})
eq(dict(st['findings'].get('a cosmetic shown that is not worn') or {}).get('n', 0), _nw, 'O822: the footprint just chosen is no finding')
eq(Gg.style['rows'], _new, 'O822: the rows a select sends unasked are the bot\'s rows (its relog check reads them)')
# O822: back to the default: the select sends rows with no footprint and no look; the next relog check must not miss the old one
Gg.style_ext(225, {'action': 'state', 'data': {'rows': _old}})
eq(STY.worn(Gg.style['rows']).get('footprint'), None, 'O822: the default chosen: nothing worn kept for the relog check')
res.d['style']['pair'] = 72
F.style_ext(225, {'action': 'kdis', 'data': {'m': 'melt'}})
ok('a kill dissolve the client pair does not draw' in st['findings'], 'a dissolve the live pair does not draw')
res.d['style']['pair'] = 83
# the outfit read off the wire
F.style_read(b'\x8e' + struct.pack('<I', F.cid) + outfit_bytes(129, 1, 2, 3, 4, 1, 368))
ok(F.style['mounted'] and F.style['seen_outfit']['type'] == 129, 'its own 0x8E: the look and the mount')

# the store with test coins
H = mk(8, 'Tester Hhh')
H.style_of()['taste']['store'] = ['Footprints']
_owned = [False]


def _page(d):
    return {'action': 'category_page', 'data': {'offers': [{'title': 'Ember Steps', 'cost': 300, 'owned': _owned[0]}]}}


def _buy(d):
    _owned[0] = True
    return {'action': 'message', 'data': {'title': 'Store'}, 'status': {'points': 4700}}


H.fake_answers = {('shop', 'init'): {'action': 'categories', 'data': [{'name': 'Mounts'}, {'name': 'Footprints'}], 'status': {'points': 5000}},
                  ('shop', 'get_page'): _page, ('shop', 'buy'): _buy}
H.talk = lambda *a, **k: 'x'
asyncio.run(H.style_buy(T.CheckIO(H, clock)))
eq((st['store']['bought'], st['store']['coins'], H.style['bought']), (1, 300, 1), 'one offer bought with test coins')
ok(('shop', 'buy', {'category': 2, 'page': 1, 'offer': 1, 'title': 'Ember Steps', 'cost': 300}) in REQS['Tester Hhh'], 'the buy request')
_owned[0] = False
H.fake_answers[('shop', 'buy')] = {'action': 'message', 'data': {'title': 'Store'}, 'status': {'points': 4400}}
H.fake_answers[('shop', 'init')] = {'action': 'categories', 'data': [{'name': 'Footprints'}], 'status': {'points': 4700}}
asyncio.run(H.style_buy(T.CheckIO(H, clock)))
ok('a store item that charges and gives nothing' in st['findings'], 'charged and not owned: a finding')
H2 = mk(10, 'Tester Jjj')
H2.fake_answers = {('shop', 'init'): {'action': 'categories', 'data': [{'name': 'Footprints'}], 'status': {'points': 0}}}
asyncio.run(H2.style_buy(T.CheckIO(H2, clock)))
eq([r[1] for r in REQS['Tester Jjj']], ['init'], 'no test coins: nothing bought')

# a pet called out
P = mk(11, 'Tester Kkk')
P.fake_answers = {('pets', 'get'): {'action': 'state', 'data': {'pets': [{'species': 'wolf', 'canSummon': True}]}},
                  ('pets', 'summon'): {'action': 'state', 'data': {'pets': [], 'out': 'wolf'}}}
asyncio.run(P.style_pet(T.CheckIO(P, clock)))
eq((st['pets']['owned'], st['pets']['summoned'], P.style['pet']), (1, 1, 'wolf'), 'a pet called out')

# the staff map and the report
v = T.BL.decision_view('style', 'a level up: a new look', 55, look=STY.view(F.style))
eq(v['goal'], 'Look', 'the staff map goal')
v = T.BL.decision_view('hunt', 'x', 50, look='rides Widow Queen; wears Hunter')
ok(v['why'].endswith('rides Widow Queen; wears Hunter'), 'the staff map shows its mount and its look')
_src = open(os.path.join(HERE, 'testers.py'), encoding='utf-8').read()
ok("STY.report_lines(res['style'])" in _src, 'the report has the O812 section')
ok(any(x.startswith('== Mounts and cosmetics (O812)') for x in STY.report_lines(res.d['style'])), 'the section of this run')
ok('--teleports' in _src and T.TesterBot(12, {'account': 'x', 'password': 'x', 'name': 'Tester Lll', 'level': 1, 'class': 'Ranger'},
                                         type('AT', (Args,), {'walk': False})(), 1, res, {'rotation': [], 'heal': None}).style_free() is False,
   'a --teleports run: no style')

for f in FAILS:
    print('FAIL ' + f)
print('tester_style_test: %d checks, %d failures' % (CHECKS[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
