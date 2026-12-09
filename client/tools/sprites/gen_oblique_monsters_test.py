#!/usr/bin/env python3
"""Test of gen_oblique_monsters.py (O847): python3 -I client/tools/sprites/gen_oblique_monsters_test.py

The committed table, sums, words, pictures, monsters and map against the rules (each rule with a failing case: a wrong id, sums naming
other outfits, rows out of order, a sheared row, a size other than TILES_OF, words off the keys, a monster the pool does not know, a boss
key on a hunt monster, a hunt key off the hunt list, a committed look above pair 95); the committed pictures build as the table and the
sums say (every frame rule, the O728 lean but for AS_DRAWN); the size and lean swaps of tiles() are undone after the block; `build` /
`live` on a small synthetic input pair (first id 3) with the committed pictures of one hunt key and one boss key: a 3x3 and a 4x4 outfit,
idle 4 of 300 ms and walk 8 of 100 ms, the same bytes twice, `live` pending below pair 96 and a problem from it, an input pair of another
outfit count or another dat md5 and an existing output folder refused. Needs numpy and Pillow (the fx venv of CI)."""
import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_oblique_monsters as A  # noqa: E402
import gen_wst_outfits_test as WT  # noqa: E402
from datspr import Dat  # noqa: E402
from import_outfits import parse_body  # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
        print('FAIL', what)


def write_csv(path, rows_):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows_[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows_)


def main():
    # ---- the committed files
    check(A.problems() == [], 'committed table: %s' % A.problems())
    check(A.words_problems() == [], 'words: %s' % A.words_problems())
    check(A.monster_problems() == [], 'monsters: %s' % A.monster_problems())
    check(A.write_map(check=True) == [], 'monster_oblique_looks.csv is current')
    mr = A.map_rows()
    check([r[2] for r in mr] == list(range(3748, 3759)), 'the map: outfits 3748-3758')
    check([r[1] for r in mr] == [149, 149, 65, 1007, 115, 1495, 3234, 3204, 1421, 1536, 1538], 'the old looks are the committed ones: %s'
          % [r[1] for r in mr])
    t = A.rows()
    check([int(r['new']) for r in t] == list(range(3748, 3759)), 'outfits 3748..3758 after the 3,747 of pair 95')
    check(A.FIRST_NEW == 3748 and A.PAIR == 96, 'pair 96 from outfit 3748')
    check(all(r['tiles'] == ('4x4' if r['key'] in A.BOSSES else '3x3') for r in t), 'hunt keys 3x3, the two bosses 4x4')
    check(all(r['lean'] == '0.00' and (r['idle'], r['walk']) == ('4', '8') and (r['idle_ms'], r['walk_ms']) == ('300', '100') for r in t),
          'every look drawn at the angle (never sheared), idle 4 of 300 ms and walk 8 of 100 ms')
    check(set(A.AS_DRAWN) <= set(A.KEYS) and set(A.BOSSES) <= set(A.KEYS), 'AS_DRAWN and BOSSES name keys of MONSTERS')
    check(A.built_problems() == [], 'the committed pictures build as the table: %s' % A.built_problems())
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_OBLIQUE_MONSTERS == A.PAIR, 'client_pair.PAIR_OBLIQUE_MONSTERS is the pair of the outfits')

    # ---- tiles(): the drive module's size and lean rule come back after the block
    before = (A.D.TILES, A.D.lean_problems)
    with A.tiles(4):
        check(A.D.TILES == 4 and A.D.lean_problems is A.lean_problems, 'inside tiles(4): 4x4 and the O847 lean rule')
    check((A.D.TILES, A.D.lean_problems) == before, 'after tiles(): the drive values are back')
    check(A.lean_problems({'key': 'voidwitch'}, None) == [], 'a key of AS_DRAWN skips the lean band')
    check(A.lean_problems({'key': 'lizard', 'src': A.AS_DRAWN_PAIR116['lizard']}, None) == [], 'the pair 116 form of an O947 row skips it')

    tmp = tempfile.mkdtemp(prefix='o847test')
    try:
        # ---- failing cases of the rules
        check(any('new id' in x for x in A.problems([dict(t[0], new='3800')] + t[1:])), 'a wrong id')
        check(any('sums' in x for x in A.problems(t, {k: v for k, v in list(A.read_sums().items())[1:]})), 'sums naming other outfits')
        check(any('rows' in x for x in A.problems(t[::-1])), 'rows out of order')
        check(any('never sheared' in x for x in A.problems([dict(t[0], lean='0.25')] + t[1:])), 'a sheared row')
        check(any('TILES_OF gives' in x for x in A.problems([dict(t[0], tiles='4x4')] + t[1:])), 'a hunt key at 4x4')
        check(any('TILES_OF gives' in x for x in A.problems(t[:-1] + [dict(t[-1], tiles='3x3')])), 'a boss key at 3x3')
        ws = list(csv.DictReader(open(A.WORDS, newline='', encoding='utf-8')))
        pw = os.path.join(tmp, 'w.csv')
        for bad_w, text in ((dict(ws[0], monster='Nobody'), 'gives'), (dict(ws[0], pixellab_id='x'), 'pixellab_id')):
            write_csv(pw, [bad_w] + ws[1:])
            check(any(text in x for x in A.words_problems(pw)), 'words rule %s' % text)
        write_csv(pw, ws[::-1])
        check(any('MONSTERS' in x for x in A.words_problems(pw)), 'words out of order')
        old = A.D.G.old_looks()
        lv = A.D.P.pool_levels()
        check(any('no row of the bounty pool' in x for x in A.monster_problems({k: v for k, v in old.items() if k != 'Fury'}, lv)),
              'a monster the repository does not know')
        check(any('a 4x4 look goes to a boss' in x for x in A.monster_problems(old, dict(lv, **{'Kaelgor the Infernal Warlord': 1}))),
              'a boss key on a hunt monster')
        check(any('not a hunt monster' in x for x in A.monster_problems(old, {k: v for k, v in lv.items() if k != 'Ice Lich'})),
              'a hunt key off the hunt list')
        check(not any('Ghoul Shaman' in x for x in A.monster_problems(old, lv)), 'the Ghoul Shaman: pooled by the owner step (POOLED_BY_STEP)')
        check(any('a look of pair 95' in x for x in A.monster_problems(dict(old, Fury=3800), lv)), 'a committed look above pair 95')

        # ---- the pair: one hunt key and one boss key from the committed pictures
        want = ((None, 'fury', 'redraw'), (None, 'warlord', 'redraw'))
        ms = A.measured(None, want, first=3)
        tbl = [r for r, _p in ms]
        sums = A.D.pack_sums(ms)
        check([(r['new'], r['tiles'], r['idle'], r['walk']) for r in tbl] == [('3', '3x3', '4', '8'), ('4', '4x4', '4', '8')],
              'the rows: %s' % [(r['new'], r['tiles']) for r in tbl])
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, None, want, first=3, dat_md5=None, log=lambda *_: None)
        check(new == [3, 4], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 4, 'two old outfits and two new')
        for oid, n in ((3, 3), (4, 4)):
            g0, g1 = parse_body(d, d.outfit(oid))
            check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 8, (n, n)), 'outfit %d: idle 4, walk 8, %dx%d' % (oid, n, n))
            check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 8), 'outfit %d: durations' % oid)
        quiet = dict(log=lambda *_: None)
        check(A.live(*paths, table=tbl, sums=sums, first=3, **quiet) == [], 'live passes')
        check(A.live(*paths, table=tbl, sums={**sums, '4': '0' * 64}, first=3, **quiet) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=95, **quiet) == [], 'live: pending below pair 96')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=96, **quiet) != [], 'live: a pair without the outfits at 96')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, None, want, first=3, dat_md5=None, log=lambda *_: None)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        for args, kw, text in (((odat, ospr, out, None, want), dict(first=3, dat_md5=None), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), None, want), dict(first=5, dat_md5=None), 'pair 95'),
                               ((odat, ospr, os.path.join(tmp, 'o3'), None, want), dict(first=3), 'md5')):
            try:
                A.build(*args, log=lambda *_: None, **kw)
            except SystemExit as e:
                check(text in str(e), 'refusal %s: %s' % (text, e))
            else:
                check(False, 'build did not refuse: ' + text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check(A.main(['build', 'a', 'b']) == 2 and A.main(['nothing']) == 2, 'usage')
    print('gen_oblique_monsters_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
