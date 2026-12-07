#!/usr/bin/env python3
"""Pair 113 in one command (O914, owner 2026-12-07): pair 112 + the fire, blast and lightning effects of two purchased effect
packs and the item icons of ten purchased icon packs, all of one vendor (docs/CREDITS.md names them).

    python3 -I build_pair113.py build P112_DIR OUT_DIR --fx FIRE_DIR BLAST_DIR --icons CAT=DIR ...
    python3 -I build_pair113.py live DAT SPR                # a built pair 113 holds both steps

The steps, in this order (each refuses an input that is not what it expects):
  1. gen_fire_fx.py build      the effects appended at 9292.. (takes pair 112 only, by its dat md5)
  2. gen_loot_icons2.py build  the item icons appended at client ids 47423.. (takes a pair whose items end at 47422)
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
    import gen_fire_fx as F
    import gen_loot_icons2 as L
    bad = []
    if F.live(dat, spr, pending_ok=False):
        bad.append('fire fx: the live check fails (see above)')
    probs, _pending = L.live(dat, spr, pending_ok=False)
    bad += ['item icons: ' + p for p in probs]
    if not probs:
        log('loot icons 2 live: %d items OK' % len(L.read_table()))
    for b in bad:
        log('FAIL ' + b)
    log('pair 113 live: %s' % ('OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def build(src, out, fx, icons, log=print):
    import gen_fire_fx as F
    import gen_loot_icons2 as L
    dat, spr = os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr')
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P112_DIR')
    os.makedirs(out, exist_ok=True)
    s1 = os.path.join(out, '.step1')
    try:
        if F.build(dat, spr, s1, fx, False):
            sys.exit('step 1 (fire, blast and lightning effects) failed')
        L.build(os.path.join(s1, 'Tibia.dat'), os.path.join(s1, 'Tibia.spr'), out, icons, log=log)
        shutil.rmtree(s1)
    finally:
        shutil.rmtree(s1, ignore_errors=True)
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 113: dat md5 %s, spr md5 %s' % (md5_of(os.path.join(out, 'Tibia.dat')), md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 9 and a[0] == 'build' and a[3] == '--fx' and a[6] == '--icons':
        return build(a[1], a[2], a[4:6], a[7:])
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
