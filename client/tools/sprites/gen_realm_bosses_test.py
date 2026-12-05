#!/usr/bin/env python3
"""Test of gen_realm_bosses.py (O864): python3 -I client/tools/sprites/gen_realm_bosses_test.py

The committed table, sums, words, pictures, monsters and map against the rules (each rule with a failing case: a wrong id, sums naming
other outfits, rows out of order, a sheared row, a size other than TILES_OF, words off the keys, a monster the repository does not know,
a boss key on a hunt monster, a committed look above pair 98); the committed pictures build as the table and the sums say (every frame
rule, the O728 lean but for AS_DRAWN); the size and lean swaps of tiles() are undone after the block; `build` / `live` on a small
synthetic input pair (first id 3) with the committed pictures of two bosses: two 7x7 outfits, idle 4 of 300 ms and walk 8 of 100 ms,
the same bytes twice, `live` pending below pair 99 and a problem from it, an input pair of another outfit count or another dat md5 and an
existing output folder refused. Needs numpy and Pillow (the fx venv of CI)."""
import csv
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_realm_bosses as A  # noqa: E402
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
    check(A.write_map(check=True) == [], 'monster_realmwar_looks.csv is current')
    mr = A.map_rows()
    check(mr == [('Fallen Seraph', 1488, 3759), ('Lord of the Pit', 1536, 3760), ('Chaos Angel', 1488, 3761)], 'the map: %s' % mr)
    t = A.rows()
    check([int(r['new']) for r in t] == [3759, 3760, 3761], 'outfits 3759..3761 after the 3,758 of pair 98')
    check(A.FIRST_NEW == 3759 and A.PAIR == 99, 'pair 99 from outfit 3759')
    check(all(r['tiles'] == '7x7' for r in t), 'all three bosses 7x7')
    check(all(r['lean'] == '0.00' and (r['idle'], r['walk']) == ('4', '8') and (r['idle_ms'], r['walk_ms']) == ('300', '100') for r in t),
          'never sheared by the build, idle 4 of 300 ms and walk 8 of 100 ms')
    check(set(A.AS_DRAWN) <= set(A.KEYS) and set(A.BOSSES) == set(A.KEYS), 'AS_DRAWN names keys, every key a boss')
    check(A.built_problems() == [], 'the committed pictures build as the table: %s' % A.built_problems())
    sys.path.insert(0, os.path.join(A.REPO, 'server', 'tools'))
    import client_pair
    check(client_pair.PAIR_REALM_BOSSES == A.PAIR, 'client_pair.PAIR_REALM_BOSSES is the pair of the outfits')

    # ---- tiles(): the drive module's size and lean rule come back after the block
    before = (A.D.TILES, A.D.lean_problems)
    with A.tiles(7):
        check(A.D.TILES == 7 and A.D.lean_problems is A.lean_problems, 'inside tiles(7): 7x7 and the O864 lean rule')
    check((A.D.TILES, A.D.lean_problems) == before, 'after tiles(): the drive values are back')
    check(A.lean_problems({'key': 'seraph'}, None) == [], 'a key of AS_DRAWN skips the lean band')

    tmp = tempfile.mkdtemp(prefix='o864test')
    try:
        # ---- failing cases of the rules
        check(any('new id' in x for x in A.problems([dict(t[0], new='3800')] + t[1:])), 'a wrong id')
        check(any('sums' in x for x in A.problems(t, {k: v for k, v in list(A.read_sums().items())[1:]})), 'sums naming other outfits')
        check(any('rows' in x for x in A.problems(t[::-1])), 'rows out of order')
        check(any('never sheared' in x for x in A.problems([dict(t[0], lean='0.25')] + t[1:])), 'a sheared row')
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
        check(any('no row of the bounty pool' in x for x in A.monster_problems({k: v for k, v in old.items() if k != 'Fallen Seraph'}, lv)),
              'a monster the repository does not know')
        check(any('a 7x7 look goes to a boss' in x for x in A.monster_problems(old, dict(lv, **{'Lord of the Pit': 1}))),
              'a boss key on a hunt monster')
        check(any('a look of pair 98' in x for x in A.monster_problems(dict(old, **{'Fallen Seraph': 3800}), lv)),
              'a committed look above pair 98')

        # ---- the pair: one hunt key and one boss key from the committed pictures
        want = ((None, 'seraph', 'redraw'), (None, 'pitlord', 'redraw'))
        ms = A.measured(None, want, first=3)
        tbl = [r for r, _p in ms]
        sums = A.pack_sums(ms)
        check([(r['new'], r['tiles'], r['idle'], r['walk']) for r in tbl] == [('3', '7x7', '4', '8'), ('4', '7x7', '4', '8')],
              'the rows: %s' % [(r['new'], r['tiles']) for r in tbl])
        odat, ospr = WT.input_pair(tmp)
        out = os.path.join(tmp, 'out')
        new = A.build(odat, ospr, out, None, want, first=3, dat_md5=None, log=lambda *_: None)
        check(new == [3, 4], 'new ids %s' % new)
        paths = (os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))
        d = Dat(paths[0])
        check(len(d.outfits) == 4, 'two old outfits and two new')
        for oid, n in ((3, 7), (4, 7)):
            g0, g1 = parse_body(d, d.outfit(oid))
            check((g0.phases, g1.phases, (g0.w, g0.h)) == (4, 8, (n, n)), 'outfit %d: idle 4, walk 8, %dx%d' % (oid, n, n))
            check(g0.anim == (0, 0, 0, (300, 300) * 4) and g1.anim == (0, 0, 0, (100, 100) * 8), 'outfit %d: durations' % oid)
        quiet = dict(log=lambda *_: None)
        check(A.live(*paths, table=tbl, sums=sums, first=3, **quiet) == [], 'live passes')
        check(A.live(*paths, table=tbl, sums={**sums, '4': '0' * 64}, first=3, **quiet) != [], 'live: other sums')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=98, **quiet) == [], 'live: pending below pair 99')
        check(A.live(odat, ospr, table=tbl, sums=sums, first=3, assets=99, **quiet) != [], 'live: a pair without the outfits at 99')
        out2 = os.path.join(tmp, 'again')
        A.build(odat, ospr, out2, None, want, first=3, dat_md5=None, log=lambda *_: None)
        check(open(paths[0], 'rb').read() == open(os.path.join(out2, 'Tibia.dat'), 'rb').read() and
              open(paths[1], 'rb').read() == open(os.path.join(out2, 'Tibia.spr'), 'rb').read(), 'same pair twice')
        for args, kw, text in (((odat, ospr, out, None, want), dict(first=3, dat_md5=None), 'exists'),
                               ((odat, ospr, os.path.join(tmp, 'o2'), None, want), dict(first=5, dat_md5=None), 'pair 98'),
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
    print('gen_realm_bosses_test: %s' % ('ok' if not failed else '%d failed' % failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
