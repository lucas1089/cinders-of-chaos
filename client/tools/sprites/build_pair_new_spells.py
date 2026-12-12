#!/usr/bin/env python3
"""Pair 121 in one command (O982, docs/NOVAS_MAGIAS.md 9): pair 120 + the effects and missiles of the new spells of every class, drawn
by code (gen_new_spell_fx.py; no art file is read).

    python3 -I build_pair_new_spells.py build P120_DIR OUT_DIR [--partial]   # P120_DIR holds Tibia.dat and Tibia.spr of pair 120
    python3 -I build_pair_new_spells.py live DAT SPR                         # a built pair 121 holds every row

One step. It takes pair 120 only: an input whose effects do not end at FX_BEFORE (9308) or whose missiles do not end at
MISSILES_BEFORE (363) is refused, so the blocks 9309-9756 and 364-419 (new_spells_config.lua) are the ids the server sends. Every
block starts at its fixed id: the blank effects and missiles between a line's last row and the next line's block are padded in, and
the last block is padded to its end, so pair 121 always ends at effect 9756 and missile 419. Without --partial every line must have
rows (the pair is built once all seven lots are in); `gen_new_spell_fx.py check` must pass first. The import is import_fx_art.py,
which renders every new thing back from the output and compares it pixel for pixel; `live` runs gen_new_spell_fx.py live on the
result. Needs numpy and Pillow (the fx venv of CI).
"""
import csv
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_new_spell_fx as G  # noqa: E402

NS = G.NS


def counts_ok(effects, missiles):
    return effects == G.FX_BEFORE and missiles == G.MISSILES_BEFORE


def plan(rows_by_line):
    """the import order: [(kind, name, row or None)] effects then missiles, each block padded to its start and the last to its end"""
    out = []
    for kind, field in (('effect', 'fx'), ('missile', 'missiles')):
        nxt = G.FX_BEFORE + 1 if kind == 'effect' else G.MISSILES_BEFORE + 1
        for line in NS.CFG['line_order']:
            lo, hi = NS.CFG['lines'][line][field]
            mine = [r for r in rows_by_line.get(line, []) if r['kind'] == kind]
            for r in mine:
                if r['id'] != lo + mine.index(r):
                    raise SystemExit('%s: id %d is not its place in the %s block' % (r['name'], r['id'], line))
            while nxt < lo:
                out.append((kind, 'nsf_pad_%s_%d' % (kind, nxt), None))
                nxt += 1
            for r in mine:
                out.append((kind, r['name'], r))
                nxt += 1
            while nxt <= hi:
                out.append((kind, 'nsf_pad_%s_%d' % (kind, nxt), None))
                nxt += 1
    return out


def import_spec(path, strips, steps):
    """the spec import_fx_art.py reads"""
    import numpy as np
    from PIL import Image
    blank = os.path.join(strips, 'nsf_blank.png')
    Image.fromarray(np.zeros((32, 32, 4), np.uint8)).save(blank, optimize=False)
    blank_missile = os.path.join(strips, 'nsf_blank_missile.png')
    Image.fromarray(np.zeros((96, 96, 4), np.uint8)).save(blank_missile, optimize=False)
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['replace', 'kind', 'name', 'file', 'w', 'h', 'phases', 'ms', 'dx', 'dy', 'note', 'alpha', 'durs', 'lua', 'blank'])
        for kind, name, r in steps:
            if r is None:
                w.writerow(['', kind, name, blank if kind == 'effect' else blank_missile, 1, 1, 1, 100, 0, 0, 'blank', '', '', '', 1])
                continue
            f = os.path.join(strips, name + '.png')
            Image.fromarray(G.strip(r)).save(f, optimize=False)
            w.writerow(['', kind, name, f, r['w'], r['h'], r['phases'], r['ms'], r['dx'], r['dy'], r['note'], 'soft', '', '', ''])


def build(src, out, partial=False):
    from datspr import Dat
    dat, spr = os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr')
    d = Dat(dat)
    if not counts_ok(len(d.effects), len(d.missiles)):
        sys.exit('refused: the input pair has %d effects and %d missiles; pair 120 has %d and %d' % (
            len(d.effects), len(d.missiles), G.FX_BEFORE, G.MISSILES_BEFORE))
    if G.check(quiet=True):
        sys.exit('refused: gen_new_spell_fx.py check fails (the tables, the sums or the ids file are not current)')
    rows = {line: G.read_table(line) for line in NS.CFG['line_order']}
    empty = [line for line, rs in rows.items() if not rs]
    if empty and not partial:
        sys.exit('refused: no rows yet for %s (the pair is built once every line lot is in; --partial for a test build)' %
                 ', '.join(empty))
    steps = plan(rows)
    strips = os.path.join(os.path.abspath(out), 'strips')
    os.makedirs(strips, exist_ok=True)
    spec = os.path.join(strips, 'import.csv')
    import_spec(spec, strips, steps)
    cmd = [sys.executable, '-I', os.path.join(HERE, 'import_fx_art.py'), '--ours-dat', dat, '--ours-spr', spr, '--out-dir', out,
           '--spec', spec, '--expect-first-effect', str(G.FX_BEFORE + 1), '--expect-first-missile', str(G.MISSILES_BEFORE + 1),
           '--keep-donor-names', '--wide-missiles']   # missiles 364-419 are 16-bit ids (O737)
    if subprocess.run(cmd).returncode:
        sys.exit('import_fx_art.py failed')
    for f in ('chaos_vfx_art.lua', 'vfx_art_catalog.csv'):   # the ids come from the tables, not from the importer's names
        p = os.path.join(out, f)
        if os.path.exists(p):
            os.remove(p)
    return G.live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'))


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if len(args) == 3 and args[0] == 'build':
        return build(args[1], args[2], '--partial' in argv)
    if len(args) == 3 and args[0] == 'live':
        return G.live(args[1], args[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
