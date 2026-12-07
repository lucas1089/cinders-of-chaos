#!/usr/bin/env python3
"""Pair 114 in one command (O915, owner 2026-12-07): pair 113 + the decoration of seven purchased object packs of one vendor
(docs/CREDITS.md names them): flesh horrors, undead, swamp, glowing cave, treasure chests, cauldrons and chapel pieces.

    python3 -I build_pair114.py build P113_DIR OUT_DIR --src DIR ...     # DIR: the unpacked pack folders
    python3 -I build_pair114.py live DAT SPR                            # a built pair 114 holds the step

One step: gen_pack_decor4.py build, which takes pair 113 only (its dat md5 IN_MD5 and its last item 47998), pads blank items up
to 48199 and appends the 219 decorations at client ids 48200... The pack files are read by the local script only; the cut art
stays in a temp folder of the step and in the pair. The step checks its own output; `live` runs the check again. Needs numpy and
Pillow (the fx venv of CI).
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

IN_MD5 = '9a0d71438027c30055ee955dd678ee48'   # the dat of pair 113 (client_pair.PAIR_FIRE_LOOT, O914)
PREV_LAST = 47998                             # its last item (gen_pack_decor4.PREV_LAST)


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def live(dat, spr, log=print):
    import gen_pack_decor4 as D
    probs, _pending = D.live(dat, spr, pending_ok=False)
    for p in probs:
        log('FAIL pack decor 4: ' + p)
    if not probs:
        log('pack decor 4 live: %d items OK' % len(D.read_table()))
    log('pair 114 live: %s' % ('OK' if not probs else '%d problems' % len(probs)))
    return 1 if probs else 0


def build(src, out, srcs, log=print):
    import gen_pack_decor4 as D
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P113_DIR')
    os.makedirs(out, exist_ok=True)
    rc = D.build(os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr'), out, srcs, IN_MD5, expect=PREV_LAST, log=log)
    if rc:
        sys.exit('the decor step failed')
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 114: dat md5 %s, spr md5 %s' % (md5_of(os.path.join(out, 'Tibia.dat')), md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 5 and a[0] == 'build' and a[3] == '--src':
        return build(a[1], a[2], a[4:])
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
