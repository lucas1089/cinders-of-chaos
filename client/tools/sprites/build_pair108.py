#!/usr/bin/env python3
"""Pair 108 in one command (O908, owner 2026-12-06): pair 107 + the best of the owner's free packs of one vendor
(docs/CREDITS.md names it): thirteen magic effects and 196 item icons (club bases, loot materials, relics, scrolls).

    python3 -I build_pair108.py build P107_DIR OUT_DIR --fx DIR --icons mace=DIR loot=DIR relic=DIR scroll=DIR
    python3 -I build_pair108.py live DAT SPR                # a built pair 108 holds both steps, and pair 107 under them

The steps, in this order (each refuses an input that is not what it expects):
  1. gen_magic_fx.py build     13 effects appended at 9268-9280 (takes pair 107 only, by its dat md5)
  2. gen_loot_icons.py build   196 items appended at client ids 46574-46769 (takes a pair whose items end at 46573)
The step in between goes to OUT_DIR/.step1, removed as soon as the next one is written (a pair is about 2 GB). The pack files
are read by local scripts only; the cut art stays in a temp folder of each step and in the pair. Every step checks its own
output; `live` runs both checks again with the pair 107 checks (void lips, ruined heaven, awakened kit). Needs numpy and
Pillow (the fx venv of CI).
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
    import build_pair107 as P
    import gen_magic_fx as M
    import gen_loot_icons as L
    bad = []
    if P.live(dat, spr, log=log):
        bad.append('pair 107 steps: the live check fails (see above)')
    if M.live(dat, spr, pending_ok=False):
        bad.append('magic fx: the live check fails (see above)')
    probs, _pending = L.live(dat, spr, pending_ok=False)
    bad += ['loot icons: ' + p for p in probs]
    if not probs:
        log('loot icons live: %d items OK' % len(L.read_table()))
    for b in bad:
        log('FAIL ' + b)
    log('pair 108 live: %s' % ('OK' if not bad else '%d problems' % len(bad)))
    return 1 if bad else 0


def build(src, out, fx, icons, log=print):
    import gen_magic_fx as M
    import gen_loot_icons as L
    dat, spr = os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr')
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P107_DIR')
    os.makedirs(out, exist_ok=True)
    s1 = os.path.join(out, '.step1')
    try:
        if M.build(dat, spr, s1, fx, False):
            sys.exit('step 1 (magic effects) failed')
        L.build(os.path.join(s1, 'Tibia.dat'), os.path.join(s1, 'Tibia.spr'), out, icons, log=log)
        shutil.rmtree(s1)
    finally:
        shutil.rmtree(s1, ignore_errors=True)
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 108: dat md5 %s, spr md5 %s' % (md5_of(os.path.join(out, 'Tibia.dat')), md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 7 and a[0] == 'build' and a[3] == '--fx' and a[5] == '--icons':
        return build(a[1], a[2], a[4], a[6:])
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
