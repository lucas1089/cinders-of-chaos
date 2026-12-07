#!/usr/bin/env python3
"""Pair 107 in one command (O906, owner 2026-12-06 "faça o recomendado"): pair 106 + the void lips of the sky floors, the ruined
heaven redrawn in place by the O887 craft rules and the awakened spell kit at the house timing.

    python3 -I build_pair107.py build P106_DIR OUT_DIR      # P106_DIR/Tibia.dat (md5 b884ff29...) and Tibia.spr -> OUT_DIR
    python3 -I build_pair107.py live DAT SPR                # a built pair 107 holds all three steps

The steps, in this order (each refuses an input that is not what it expects):
  1. gen_void_lip.py build        72 items appended at client ids 46502-46573 (takes pair 106 only, by its dat md5)
  2. gen_ruined_heaven.py recraft the 115 pieces 45264-45378 in their craft form, in place (each must hold its pair 97 drawing)
  3. gen_awakened_fx.py retime    effects 5354-5441 at 100 ms a phase and the 8 kit missiles at 83 ms, in place
The steps in between go to OUT_DIR/.step1 and .step2, removed as soon as the next one is written (a pair is about 1.9 GB). Every
step checks its own output; `live` runs the three checks again. Needs numpy and Pillow (the fx venv of CI).
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def live(dat, spr, log=print):
    import gen_void_lip as V
    import gen_ruined_heaven as G
    import gen_awakened_fx as A
    bad = ['void lip: ' + b for b in V.live(dat, spr, assets=V.PAIR, log=log)]
    bad += ['ruined heaven: ' + b for b in G.live(dat, spr, assets=V.PAIR, form='p107', log=log)]
    if A.live(dat, spr):
        bad.append('awakened fx: the live check fails (see above)')
    for b in bad:
        log('FAIL ' + b)
    log('pair 107 live: %s' % ('OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def build(src, out, log=print):
    import gen_void_lip as V
    import gen_ruined_heaven as G
    import gen_awakened_fx as A
    dat, spr = os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr')
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P106_DIR')
    os.makedirs(out, exist_ok=True)
    s1, s2 = os.path.join(out, '.step1'), os.path.join(out, '.step2')
    try:
        if V.build(dat, spr, s1):
            sys.exit('step 1 (void lips) failed')
        if G.recraft(os.path.join(s1, 'Tibia.dat'), os.path.join(s1, 'Tibia.spr'), s2, log=log):
            sys.exit('step 2 (ruined heaven craft form) failed')
        shutil.rmtree(s1)
        if A.retime(os.path.join(s2, 'Tibia.dat'), os.path.join(s2, 'Tibia.spr'), out, log=log):
            sys.exit('step 3 (awakened timing) failed')
        shutil.rmtree(s2)
    finally:
        shutil.rmtree(s1, ignore_errors=True)
        shutil.rmtree(s2, ignore_errors=True)
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 107: dat md5 %s, spr md5 %s' % (G.md5_of(os.path.join(out, 'Tibia.dat')), G.md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) == 3 and a[0] == 'build':
        return build(a[1], a[2])
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
