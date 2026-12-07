#!/usr/bin/env python3
"""Pair 111 in one command (O911, owner 2026-12-07): pair 110 + the top three of the owner's newest packs of one vendor
(docs/CREDITS.md names it): eleven smoke effects and the undead and cursed land decoration.

    python3 -I build_pair111.py build P110_DIR OUT_DIR --smoke DIR --decor DIR ...
    python3 -I build_pair111.py live DAT SPR                # a built pair 111 holds both steps

The steps, in this order (each refuses an input that is not what it expects):
  1. gen_smoke_fx.py build      the smoke effects appended at 9281.. (takes pair 110 only, by its dat md5)
  2. gen_pack_decor2.py build   the decoration appended at client ids 46893.. (takes a pair whose items end at 46892)
The step in between goes to OUT_DIR/.step1, removed as soon as the next one is written (a pair is about 2 GB). The pack files
are read by local scripts only; the cut art stays in a temp folder of each step and in the pair. Every step checks its own
output; `live` runs both checks again. Needs numpy and Pillow (the fx venv of CI).
"""
import hashlib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def live(dat, spr, log=print):
    import gen_smoke_fx as S
    import gen_pack_decor2 as D
    bad = []
    if S.live(dat, spr, pending_ok=False):
        bad.append('smoke fx: the live check fails (see above)')
    probs, _pending = D.live(dat, spr, pending_ok=False)
    bad += ['pack decor 2: ' + p for p in probs]
    if not probs:
        log('pack decor 2 live: %d items OK' % len(D.read_table()))
    for b in bad:
        log('FAIL ' + b)
    log('pair 111 live: %s' % ('OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def build(src, out, smoke, decor, log=print):
    import gen_smoke_fx as S
    import gen_pack_decor2 as D
    dat, spr = os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr')
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P110_DIR')
    os.makedirs(out, exist_ok=True)
    s1 = os.path.join(out, '.step1')
    try:
        if S.build(dat, spr, s1, smoke, False):
            sys.exit('step 1 (smoke effects) failed')
        if D.build(os.path.join(s1, 'Tibia.dat'), os.path.join(s1, 'Tibia.spr'), out, decor, log=log):
            sys.exit('step 2 (undead and cursed decor) failed')
        shutil.rmtree(s1)
    finally:
        shutil.rmtree(s1, ignore_errors=True)
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 111: dat md5 %s, spr md5 %s' % (md5_of(os.path.join(out, 'Tibia.dat')), md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 7 and a[0] == 'build' and a[3] == '--smoke' and a[5] == '--decor':
        return build(a[1], a[2], a[4], a[6:])
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
