#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gen_chest_looks_test.py : the chest looks of pair 122 (O1032). The table (client ids 48483 and
48484 right after the 48,482 items of pair 121, the server reward chest ids they serve), the drawing (the same bytes twice, alpha
0 / 255, standing on the tile foot, the craft bar of a container, quest gold and event cyan), the server side held to it
(install_reward_chest.py, client_pair.PAIR_CHEST_LOOKS, the configs, game_chestaura), `check` on the repository, the words of the
image model request, the cut of a synthetic model picture and the art pass rules, no service, and the build on a synthetic pair: appended only, live pixel for pixel, pending before pair 122. Needs numpy and Pillow (the fx venv)."""
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_chest_looks as C  # noqa: E402
import craft_fix as F  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

sys.path.insert(0, os.path.join(C.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402
import install_reward_chest as R  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_table():
    ok([r['client_id'] for r in C.ROWS] == [48483, 48484], 'client ids 48483, 48484')
    ok(C.EXPECT_ITEMS + 1 == C.FIRST, 'appended right after the items of pair 121')
    ok(client_pair.PAIR_CHEST_LOOKS == C.PAIR == 122, 'the gate is pair 122')
    ok({r['kind'] for r in C.ROWS} == {'quest', 'event'}, 'a quest and an event chest')
    # 2026-12-17: the owner's elemental chests (gen_elemental_chests.py) took these looks' place; a node on one of them moves on
    for r in C.ROWS:
        for sid in r['server_ids'].split():
            ok(R.O1032_LOOKS.get(int(sid)) == r['client_id'], 'server %s: client %d is a first pair 122 look' % (sid, r['client_id']))
            ok(r['client_id'] in R.allowed_clients(int(sid)), 'server %s may still wear client %d' % (sid, r['client_id']))
    old = dict(R.looks(False))
    ok(old[32311] == 38758 and old[32312] == 38657, 'below pair 122 the reward chest and the coffer keep their looks')


def test_draw():
    a, b = C.draw_all(), C.draw_all()
    ok(all(C.digest(a[k]) == C.digest(b[k]) for k in a), 'the same bytes twice')
    ok(len({C.digest(x) for x in a.values()}) == 2, 'two different pictures')
    for r in C.ROWS:
        im = a[r['key']]
        ok(C.problems(r, im) == [], '%s: %s' % (r['key'], C.problems(r, im)))
        ok(len(F.rows_off([im], 'container')) <= 3, '%s: inside the craft bar of a container' % r['key'])
        rgb = im[im[..., 3] == 255][:, :3].astype(int)
        if r['kind'] == 'quest':
            gold = ((rgb[:, 0] > 200) & (rgb[:, 1] > 140) & (rgb[:, 2] < 120)).sum()
            ok(gold >= 40, '%s: gold bands (%d px)' % (r['key'], gold))
        else:
            cyan = ((rgb[:, 2] > 190) & (rgb[:, 1] > 150) & (rgb[:, 0] < 120)).sum()
            ok(cyan >= 12, '%s: cyan runes (%d px)' % (r['key'], cyan))
    ok(C.check(quiet=True) == 0, 'check passes on the repository')


def test_server():
    root = C.ROOT
    rift = open(os.path.join(root, 'server', 'data', 'scripts', 'chaos', 'rift_config.lua'), encoding='utf-8').read()
    ok('eventItemId = 32313' in rift, 'rift_config.lua: the rift chest is the event reward chest 32313')
    desc = open(os.path.join(root, 'server', 'data', 'scripts', 'chaos', 'descent_config.lua'), encoding='utf-8').read()
    ok('chest = 32314' in desc and 'chestOld = 32313' in desc, "descent_config.lua: the Descent's own chest 32314, then 32313")
    aura = open(os.path.join(root, 'client', 'overlay', 'modules', 'game_chestaura', 'chestaura_logic.lua'), encoding='utf-8').read()
    ok('[48483]' in aura, 'game_chestaura knows the quest chest look')


def test_words():
    ok(C.words_problems() == [], 'the words csv: %s' % C.words_problems())
    for r in C.ROWS:
        ok(os.path.isfile(os.path.join(C.REF, r['key'] + '.png')), '%s: the reference sent is committed' % r['key'])
        ok(os.path.isfile(os.path.join(C.RAW, r['key'] + '.png')), '%s: the raw cut is committed' % r['key'])
    d = os.path.join(C.ROOT, 'build', 'chest_words_test')
    os.makedirs(d, exist_ok=True)
    try:
        bad = os.path.join(d, 'w.csv')
        open(bad, 'w', encoding='utf-8').write('key,item,source,prompt\nchest_quest_gilded,gilded quest chest,x.png,short\n')
        ok(len(C.words_problems(bad)) >= 2, 'a short prompt, a wrong source and a missing row are refused')
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_cut():
    # a synthetic model answer: a 32 x 32 picture at 64 px a block on magenta, soft block edges and a pink fringe
    rng = np.random.RandomState(3)
    art = np.zeros((32, 32, 4), np.uint8)
    art[8:31, 3:29, :3] = rng.randint(20, 200, (23, 26, 3))
    art[8:31, 3:29, 1] = np.maximum(art[8:31, 3:29, 1], art[8:31, 3:29, 0] // 2 + art[8:31, 3:29, 2] // 2)   # no colour of the art reads as magenta
    art[8:31, 3:29, 3] = 255
    big = np.kron(art, np.ones((64, 64, 1), np.uint8))
    rgb = big[..., :3].copy()
    rgb[big[..., 3] == 0] = (255, 0, 255)
    rgb[::64] = (rgb[::64].astype(int) * 3 // 4).astype(np.uint8)      # a dark seam on every block edge
    rgb[8 * 64 - 2:8 * 64, :] = (230, 40, 220)                          # a pink fringe above the art
    ok(C.grid(rgb) == (64.0, 0), 'the block grid: %r' % (C.grid(rgb),))
    got = C.cut(rgb)
    ok(np.array_equal(got[..., 3], art[..., 3]), 'the cut keys magenta and the fringe out')
    ok(np.abs(got[..., :3].astype(int) - art[..., :3]).max() <= 1, 'one sample per block, the block colour')


def test_art_pass():
    a = np.zeros((32, 32, 4), np.uint8)
    a[10:28, 4:28] = (90, 60, 70, 255)
    a[12, 10] = (0, 0, 0, 0)                     # a pinhole
    a[15, 15] = (96, 62, 74, 255)                # a colour used once, within 20 luma of its neighbours
    a[2, 2] = (200, 200, 200, 255)               # a loose speck
    a[20:22, 6:8, 3] = 100                       # soft alpha: cut to 0, then an enclosed hole of 4 px, filled
    out = C.art_pass(a)
    ys = np.nonzero(out[..., 3])[0]
    ok(ys.max() == 31, 'the art stands on the tile foot')
    ok(set(np.unique(out[..., 3]).tolist()) <= {0, 255}, 'alpha 0 / 255')
    ok(out[2 + 4, 2, 3] == 0, 'the loose speck goes')
    ok(out[20 + 4, 6, 3] == 255, 'the soft pixels are cut, then filled as a hole')
    ok(out[12 + 31 - 27, 10, 3] == 255, 'the pinhole is filled')
    ok(tuple(out[15 + 4, 15, :3]) == (90, 60, 70), 'the lone colour merges into its neighbour')
    ok((out[out[..., 3] == 0] == 0).all(), 'no colour under transparent pixels')


def test_no_service():
    src = open(os.path.join(HERE, 'gen_chest_looks.py'), encoding='utf-8').read()
    ok('http' not in src.replace('https://', '') and 'urllib' not in src and 'requests' not in src, 'the script sends nothing')
    ok('api' + '_key' not in src.lower() and 'x-goog' not in src.lower(), 'no key in the script')


def test_pair():
    c = t.Case()
    try:
        base = t.good_parts()      # 8 sprites, items 100 and 101, outfits that draw sprites up to 8
        dat, spr = c.pair(base[0], base[1], base[2], base[3], base[4])
        out = os.path.join(c.dir, 'out')
        quiet = lambda *a: None  # noqa: E731
        ok(C.build(dat, spr, out, first=102, expect=101) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(C.live(od, os_, first=102, assets=122) == [], 'live: the chests pixel for pixel')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 2, '2 items appended')
        ok(len(new['outfit']) == len(old['outfit']) and len(new['effect']) == len(old['effect'])
           and len(new['missile']) == len(old['missile']), 'outfits, effects and missiles untouched')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(C.live(dat, spr, first=102, assets=122, log=quiet) != [], 'live: the input pair is not the output')
        ok(C.live(dat, spr, first=102, assets=121, log=quiet) == [], 'live: pending before pair 122')
        try:
            C.build(dat, spr, os.path.join(c.dir, 'o3'), first=102, expect=48482)
            ok(False, 'a wrong item count is refused')
        except SystemExit:
            ok(True, 'a wrong item count is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_table, test_draw, test_server, test_words, test_cut, test_art_pass, test_no_service, test_pair):
    f()
print('gen_chest_looks_test: OK (%d checks)' % N[0])
