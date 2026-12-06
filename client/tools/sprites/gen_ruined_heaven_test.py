#!/usr/bin/env python3
"""Tests of gen_ruined_heaven.py (O857): the table rules, the drawing (the same bytes twice, alpha 0 / 255 and 144 only on a glow, the
theme palettes, every piece holds style_check and its own rules, the cloud tiles both ways, the border sides repeat), the committed
table, sums and ids file current, the void edge rule, the lit pieces, no file read by the drawing, and `build` / `live` on a small
synthetic pair (115 items appended, the O858 second pass at the end, a pair of another md5 or item count refused). No real pair:
python3 -I client/tools/sprites/gen_ruined_heaven_test.py (numpy, Pillow)."""
import csv
import hashlib
import os
import re
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_ruined_heaven as G  # noqa: E402
import check_pair as cp  # noqa: E402
import check_pair_test as t  # noqa: E402

sys.path.insert(0, os.path.join(G.ROOT, 'server', 'tools'))
import client_pair  # noqa: E402

N = [0]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def test_table():
    rows = G.pieces()
    ok(G.table_errors(rows) == [], 'the table holds its rules: %s' % G.table_errors(rows))
    ok(len(rows) == 115 and [r['client_id'] for r in rows] == list(range(45264, 45379)), '115 pieces at 45264..45378')
    ok(G.FIRST == G.EXPECT_ITEMS + 1 == 45264 and G.PAIR == 97, 'appended after the 45,263 items of pair 96, joins pair 97')
    ok(G.PAIR96_DAT_MD5 == '5f2ce4ff1d6f78aaf940b8f73d597bec' and client_pair.PAIR_ASSETS >= G.PAIR,
       'build takes the pair 96 dat only; the built pair is on windows-assets (PAIR_ASSETS 102)')
    ok(client_pair.PAIR_RUINED_HEAVEN == G.PAIR, 'the server guard names the same pair')
    ok(all(r['server_id'] == r['client_id'] + 4000 for r in rows), 'server id = client id + 4000')
    import gen_editor_brushes as GE
    ok(tuple(G.LIP) == GE.SLOTS, "the border pieces in the planner's order (gen_editor_brushes.SLOTS)")
    fams = {}
    for r in rows:
        fams.setdefault((r['group'], r['family']), []).append(r)
    for f in G.FAMILIES:
        ok(len(fams.get(('ground', f), [])) == (6 if f == 'sky_marble' else 3), '%s: its ground variants' % f)
        ok([r['piece'] for r in fams.get(('border', f), [])] == ['lip_' + p for p in G.LIP], '%s: the 12 border pieces in order' % f)
    ok(len(fams.get(('ground', 'sky_void'), [])) == 2, 'two void tiles')
    ok(all(r['kind'] == 'void' for r in fams[('ground', 'sky_void')]), 'the void blocks')
    lit = sorted(r['key'] for r in rows if int(r['light_level']))
    ok(lit == ['altar', 'halo'] and all(int(r['phases']) == 4 for r in rows if r['key'] in lit), 'halo and altar: four phases, a light')
    for mut, what in ((lambda r: r[1].update(client_id=9), 'a hole in the ids'),
                      (lambda r: r[2].update(name='marble'), 'a name without "ruined heaven "'),
                      (lambda r: r[3].update(server_id=1), 'a server id off the rule'),
                      (lambda r: r[4].update(kind='nothing'), 'an unknown kind'),
                      (lambda r: r[5].update(theme='x'), 'a palette of another theme'),
                      (lambda r: r[6].update(key=r[0]['key']), 'a key twice')):
        bad = [dict(r) for r in rows]
        mut(bad)
        ok(G.table_errors(bad), what + ' is found')
    spec = list(csv.DictReader(open(G.SPEC, encoding='utf-8')))
    ok([[str(r[k]) for k in G.FIELDS] for r in rows] == [[r[k] for k in G.FIELDS] for r in spec], 'ruined_heaven.csv is the table')
    ok(G.ids_text(rows) == open(G.IDS_LUA, encoding='utf-8').read(), 'chaos_ruined_heaven_ids.lua is current')


def luma(p):
    q = p.astype(int)
    return (299 * q[..., 0] + 587 * q[..., 1] + 114 * q[..., 2]) // 1000


def test_draw():
    a, b = G.draw_all(), G.draw_all()
    ok(all(len(a[k]) == len(b[k]) and all(np.array_equal(x, y) for x, y in zip(a[k], b[k])) for k in a), 'the same bytes twice')
    ok(G.sums_text(a) == open(G.SUMS, encoding='utf-8').read(), 'ruined_heaven.sums is current')
    ok(len({G.digest(v) for v in a.values()}) == 115, 'no two pieces alike')
    for r in G.pieces():
        fr = a[r['key']]
        ok(len(fr) == int(r['phases']), '%s: %s phase(s)' % (r['key'], r['phases']))
        ok(G.piece_problems(r, fr) == [], '%s holds its rules: %s' % (r['key'], G.piece_problems(r, fr)))
        ok(G.style_problems(r, fr) == [], '%s passes style_check: %s' % (r['key'], G.style_problems(r, fr)))
        allowed = G.colours_of(G.palette_of(r))
        for p in fr:
            al = set(np.unique(p[..., 3]).tolist())
            ok(al <= ({0, 144, 255} if r['key'] in G.LIT else {0, 255}), '%s: alpha %s' % (r['key'], sorted(al)))
            cols = {tuple(c) for c in p[p[..., 3] > 0][:, :3].tolist()}
            ok(cols <= allowed, '%s: only the colours of its palette' % r['key'])
    ok(G.seam_problems(a) == [], 'the pieces join: %s' % G.seam_problems(a))
    for k in ('halo', 'altar'):
        ok(len({G.digest([f]) for f in a[k]}) == 4, '%s: the four phases differ (the flicker)' % k)
    # light but rotting: the marble grounds are pale, the blood marble carries red, the void is a dusky depth far darker than the
    # floors (O858: not a pale water-blue)
    marble = np.concatenate([a['sky_marble_%s' % v][0] for v in 'abcdef'])
    ok(luma(marble).mean() > 190, 'the sky marble is pale (%d)' % luma(marble).mean())
    blood = np.concatenate([a['sky_blood_%s' % v][0] for v in 'abc'])[..., :3].astype(int)
    # O859: old blood, oxblood to near-black brown over most of it, fresh red only in a few wet pixels
    ok(((blood[..., 0] > blood[..., 1] + 15) & (luma(blood) < 90)).mean() > 0.6, 'the blood is old and dark')
    ok(((blood[..., 0] > 120) & (blood[..., 1] < 60)).mean() < 0.03, 'fresh red only in small wet highlights')
    q = marble[..., :3].astype(int)
    ok((q.max(-1) - q.min(-1)).mean() < 12, 'the sky marble is a cool, desaturated grey-ivory (O859)')
    for v in 'abc':
        ok(luma(a['sky_cloud_%s' % v][0]).std() < 30, 'the cloud is flat and low in contrast (O859)')
    for v in 'ab':
        void = a['sky_void_%s' % v][0]
        ok(luma(void).mean() < 90 and luma(void).std() < 25, 'the void is a dusky, low-contrast depth (%d, %d)'
           % (luma(void).mean(), luma(void).std()))
        q = void[..., :3].astype(int)
        ok((q[..., 2] - q[..., 1]).mean() < 25, 'the void is not water-blue')
    ok(luma(marble).mean() - luma(a['sky_void_a'][0]).mean() > 100, 'the floors stand out over the void')
    # the second pass (O858): six marble variants, all different; the blood is not printed stripes
    ok(len({G.digest(a['sky_marble_%s' % v]) for v in 'abcdef'}) == 6, 'six marble variants')
    # the third pass (O859): the variant weights of the preview are those of areagen_config.lua `sky`
    cfg = open(os.path.join(G.ROOT, 'server', 'data', 'scripts', 'chaos', 'areagen_config.lua'), encoding='utf-8').read()
    for fam, w in G.GROUND_WEIGHT.items():
        m = re.search(r'%s\s*=\s*\{[^}]*?grounds\s*=\s*\{((?:\s*\{\s*\d+\s*,\s*\d+\s*\},?)+)' % fam, cfg)
        ok(m is not None, '%s: its grounds in areagen_config.lua' % fam)
        got = [int(n) for _i, n in re.findall(r'\{\s*(\d+)\s*,\s*(\d+)\s*\}', m.group(1))]
        ok(got == list(w.values()), '%s: the weights %s are those of areagen_config.lua %s' % (fam, list(w.values()), got))
    ok(G.check(quiet=True) == 0, 'check passes on the repository')


def test_craft():
    import craft_fix as F
    rows = G.read_craft()
    ok(len(rows) == 115, 'craft table: one row per piece')
    bar = F.cc.load_bar()
    old, new = G.draw_all(), G.draw_all('p107')
    ok(G.craft_check_errors(G.pieces(), old) == [], 'craft table, p107 sums and the craft rules hold')
    before = after = worse = 0
    for r in G.pieces():
        k = F.kind_of(r['group'], r['kind'], int(r['w']), int(r['h']), int(r['phases']))
        ms = int(r['ms']) or None
        b, a = len(F.rows_off(old[r['key']], k, bar, ms)), len(F.rows_off(new[r['key']], k, bar, ms))
        before, after, worse = before + b, after + a, worse + (a > b)
    ok(worse == 0 and after < before, 'craft form: rows off the bar %d -> %d, no piece worse' % (before, after))


def test_void_rule():
    ok(G.void_edge_piece(True, True, True) == 'inner' and G.void_edge_piece(True, True, False) == 'inner', 'N and W: the inner bend')
    ok(G.void_edge_piece(True, False, True) == 'face_s' and G.void_edge_piece(True, False, False) == 'face_s_end', 'N: the south face')
    ok(G.void_edge_piece(False, True, True) == 'face_e' and G.void_edge_piece(False, True, False) == 'face_e_end', 'W: the east face')
    ok(G.void_edge_piece(False, False, True) == 'outer' and G.void_edge_piece(False, False, False) is None, 'NW: the outer corner')
    faces = {r['piece'] for r in G.pieces() if r['group'] == 'face'}
    ok(faces == set(G.FACES), 'every face of the rule is a piece')


def test_no_art_read():
    src = open(os.path.join(HERE, 'gen_ruined_heaven.py'), encoding='utf-8').read()
    body = src[src.index('# ' + '-' * 109 + ' canvas'):src.index('# ' + '-' * 109 + ' files')]
    ok('open(' not in body and 'Image.open' not in body, 'the drawing reads no file')
    ok('http' not in src and 'requests' not in src, 'no service')


def synthetic():
    recs = [t.record({0: t.RED, 1: t.RED, 40: (10, 20, 30, 255)}), t.record({5: (200, 100, 50, 128)}),
            t.record({0: t.YELLOW, 1: t.RED}), t.record({100 + k: (10 * k, 2, 3, 255) for k in range(20)}),
            t.record({200: (9, 9, 9, 255)}), t.record({300: (7, 7, 7, 255)})]
    items = [t.entry(bytes([17]), [t.group([1])]), t.entry(bytes([17]), [t.group([4])])]       # 100, 101
    base = t.good_parts()
    return recs, items, base[2], base[3], base[4]


def test_pair():
    c = t.Case()
    try:
        recs, items, outfits, effects, missiles = synthetic()
        dat, spr = c.pair(recs, items, outfits, effects, missiles)
        md5 = hashlib.md5(open(dat, 'rb').read()).hexdigest()
        out = os.path.join(c.dir, 'out')
        ok(G.build(dat, spr, out, want_md5=md5, first=102, expect=101) == 0, 'build on the synthetic pair')
        od, os_ = os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr')
        ok(G.live(od, os_, first=102, assets=97) == [], 'live: the pair holds the 115 pieces pixel for pixel')
        old = cp.parse_dat(open(dat, 'rb').read())[2]
        new = cp.parse_dat(open(od, 'rb').read())[2]
        ok(len(new['item']) == len(old['item']) + 115, '115 items appended')
        ok(len(new['outfit']) == len(old['outfit']) and len(new['effect']) == len(old['effect'])
           and len(new['missile']) == len(old['missile']), 'outfits, effects and missiles untouched')
        r = cp.check(od, os_, auras={2}, old=(dat, spr))
        ok(r.ok, 'the append-only guard passes: ' + r.text())
        ok(G.live(dat, spr, first=102, assets=97), 'live: the input pair is not the output')
        ok(G.live(dat, spr, first=102, assets=96, log=lambda *a: None) == [], 'live: pending before pair 97 is on windows-assets')
        out2 = os.path.join(c.dir, 'out2')
        G.build(dat, spr, out2, want_md5=md5, first=102, expect=101)
        ok(open(os.path.join(out2, 'Tibia.dat'), 'rb').read() == open(od, 'rb').read() and
           open(os.path.join(out2, 'Tibia.spr'), 'rb').read() == open(os_, 'rb').read(), 'same inputs, same pair')
        # O906: the craft form redrawn in place on the built pair, idempotent, and live by form
        out3 = os.path.join(c.dir, 'out3')
        quiet = lambda *a: None  # noqa: E731
        ok(G.recraft(od, os_, out3, first=102, log=quiet) == 0, 'recraft: the 115 pieces in their craft form')
        d3, s3 = os.path.join(out3, 'Tibia.dat'), os.path.join(out3, 'Tibia.spr')
        ok(G.live(d3, s3, first=102, assets=107, form='p107') == [], 'live p107: the craft form pixel for pixel')
        ok(G.live(d3, s3, first=102, assets=107, form='p97') != [], 'live p97: the recrafted pair is not the pair 97 drawing')
        ok(G.live(od, os_, first=102, assets=107, form='p107') != [], 'live p107: the pair 97 drawing is not the craft form')
        n3 = cp.parse_dat(open(d3, 'rb').read())[2]
        ok(len(n3['item']) == len(new['item']) and len(n3['effect']) == len(new['effect']), 'recraft: nothing appended or dropped')
        ok(G.live(d3, s3, first=102, log=quiet, assets=107) != [], 'live by default: no item 46502, so the pair 97 form is asked')
        out4 = os.path.join(c.dir, 'out4')
        ok(G.recraft(d3, s3, out4, first=102, log=quiet) == 0, 'recraft twice: already in the craft form')
        ok(G.live(os.path.join(out4, 'Tibia.dat'), os.path.join(out4, 'Tibia.spr'), first=102, assets=107, form='p107') == [],
           'recraft twice: the same pictures')
        for kw, what in ((dict(), 'a dat that is not pair 96'), (dict(want_md5=md5, expect=45263), 'a wrong item count')):
            try:
                G.build(dat, spr, os.path.join(c.dir, 'o3'), **dict(dict(first=102, expect=101), **kw))
                ok(False, what + ' is refused')
            except SystemExit:
                ok(True, what + ' is refused')
    finally:
        shutil.rmtree(c.dir, ignore_errors=True)


for f in (test_table, test_draw, test_craft, test_void_rule, test_no_art_read, test_pair):
    f()
print('gen_ruined_heaven_test: OK (%d checks)' % N[0])
