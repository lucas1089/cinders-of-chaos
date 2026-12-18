#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_elemental_chests_test.py : the owner's five elemental chests of pair 122. The table
(client ids 48485-48489 right after the two chest looks of O1032, the server ids they serve), the server side held to it
(install_reward_chest.py, install_cursed_chest.py, descent_config.lua, game_chestaura, game_chestshow), the drawing (the same
bytes twice, alpha 0 / 144 / 255, an idle loop that moves, the open frames on the closed chest's foot, the open strip on rows
60..123 of game_chestshow's frame), `check` on the repository, the words of the image model request, no service, and the build
on a synthetic pair: appended only, 2 x 2 of 12 phases, live pixel for pixel, pending before pair 122. Needs numpy and Pillow."""
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_elemental_chests as E  # noqa: E402
import gen_chest_looks as C  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

sys.path.insert(0, os.path.join(E.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402
import install_reward_chest as R  # noqa: E402
import install_cursed_chest as K  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_table():
    ok([r['client_id'] for r in E.ROWS] == list(range(48485, 48490)), 'client ids 48485-48489')
    ok(E.EXPECT_ITEMS == C.FIRST + len(C.ROWS) - 1 and E.FIRST == E.EXPECT_ITEMS + 1, 'right after the O1032 chest looks')
    ok(client_pair.PAIR_CHEST_LOOKS == E.PAIR == 122, 'the gate is pair 122')
    reward = dict(R.looks(True))
    cursed = {sid: cid for sid, cid, _a in K.looks(True)}
    for r in E.ROWS:
        for sid in r['server_ids'].split():
            got = reward.get(int(sid), cursed.get(int(sid)))
            ok(got == r['client_id'], 'server %s wears client %d from pair 122 (%s)' % (sid, r['client_id'], got))
    ok(R.ANIMATED == {48485, 48486, 48487, 48489}, 'the reward chest nodes of the elemental chests are animated')
    ok(dict((s, a) for s, _c, a in K.looks(True))[32281] is True, 'the Cursed Chest node is animated from pair 122')
    old = dict(R.looks(False))
    ok(all(old[s] == c for s, c in R.LOOKS), 'below pair 122 every reward chest keeps its look')
    ok(not any(c in R.ANIMATED for c in old.values()), 'below pair 122 no reward chest look is animated')


def test_server():
    root = E.ROOT
    desc = open(os.path.join(root, 'server', 'data', 'scripts', 'chaos', 'descent_config.lua'), encoding='utf-8').read()
    ok('chest = 32314' in desc, "descent_config.lua: the Descent's own chest 32314")
    aura = open(os.path.join(root, 'client', 'overlay', 'modules', 'game_chestaura', 'chestaura_logic.lua'), encoding='utf-8').read()
    show = open(os.path.join(root, 'client', 'overlay', 'modules', 'game_chestshow', 'chestshow_logic.lua'), encoding='utf-8').read()
    for r in E.ROWS:
        ok('[%d]' % r['client_id'] in aura, 'game_chestaura knows %s' % r['key'])
        ok("[%d] = '%s'" % (r['client_id'], r['key']) in show, 'game_chestshow opens %s' % r['key'])
    ok('frames = %d' % E.OPEN_FRAMES in show and 'ms = %d' % E.MS in show, 'game_chestshow plays the strip as drawn')


def test_draw():
    a, b = E.draw_all(), E.draw_all()
    ok(all(E.digest(a[k][0]) == E.digest(b[k][0]) and E.digest(a[k][1]) == E.digest(b[k][1]) for k in a), 'the same bytes twice')
    ok(len({E.digest(x[0]) for x in a.values()}) == 5, 'five different chests')
    for r in E.ROWS:
        idle, opn = a[r['key']]
        ok(E.problems(r['key'], idle, opn) == [], '%s: %s' % (r['key'], E.problems(r['key'], idle, opn)))
        closed = E.load(r['key'], 'closed')
        body = closed[..., 3] == 255
        f0 = idle[:, :E.PX]
        ok((f0[body][:, 3] == 255).all(), '%s: the idle loop keeps every pixel of the chest' % r['key'])
        first = opn[E.OPEN_TOP:E.OPEN_TOP + E.PX, :E.PX]
        ok(np.array_equal(first, E.load(r['key'], 'open1')), '%s: the opening starts with the lid lifted a little' % r['key'])
        ok(not opn[E.OPEN_TOP + E.PX:].any(), '%s: nothing below the tile foot' % r['key'])
    ok(E.check(quiet=True) == 0, 'check passes on the repository')


def test_words():
    ok(E.words_problems() == [], 'the words csv: %s' % E.words_problems())
    for r in E.ROWS:
        for part in ('closed', 'open1', 'open2', 'open3'):
            ok(os.path.isfile(os.path.join(E.PICS, '%s_%s.png' % (r['key'], part))), '%s %s is committed' % (r['key'], part))


def test_no_service():
    src = open(os.path.join(HERE, 'gen_elemental_chests.py'), encoding='utf-8').read()
    ok('urllib' not in src and 'requests' not in src and 'http' not in src, 'the script sends nothing')
    ok('api' + '_key' not in src.lower() and 'x-goog' not in src.lower(), 'no key in the script')


def test_pair():
    c = t.Case()
    try:
        base = t.good_parts()
        dat, spr = c.pair(base[0], base[1], base[2], base[3], base[4])
        out = os.path.join(c.dir, 'out')
        quiet = lambda *a: None  # noqa: E731
        ok(E.build(dat, spr, out, first=102, expect=101) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(E.live(od, os_, first=102, assets=122) == [], 'live: the chests pixel for pixel, 2 x 2 of 12 phases')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 5, '5 items appended')
        ok(len(new['outfit']) == len(old['outfit']) and len(new['effect']) == len(old['effect']), 'outfits and effects untouched')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(E.live(dat, spr, first=102, assets=122, log=quiet) != [], 'live: the input pair is not the output')
        ok(E.live(dat, spr, first=102, assets=121, log=quiet) == [], 'live: pending before pair 122')
        try:
            E.build(dat, spr, os.path.join(c.dir, 'o3'), first=102, expect=48484)
            ok(False, 'a wrong item count is refused')
        except SystemExit:
            ok(True, 'a wrong item count is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_table, test_server, test_draw, test_words, test_no_service, test_pair):
    f()
print('gen_elemental_chests_test: OK (%d checks)' % N[0])
