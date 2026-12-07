#!/usr/bin/env python3
"""Pair 115 in one command (O916, owner 2026-12-07 "Inclinar todos"): pair 114 + 24 hunt monster outfits of levels 8-300 from nine
purchased top-down monster packs of one vendor (docs/CREDITS.md names them), every look sheared to the game's angle.

    python3 -I build_pair115.py build P114_DIR OUT_DIR --src DIR ...     # DIR: the unpacked pack folders
    python3 -I build_pair115.py live DAT SPR                            # a built pair 115 holds the step

One step: gen_pack_monsters2.py build, which takes pair 114 only (its dat md5 IN_MD5 and its 3,763 outfits) and appends the outfits
3764... The pack files are read by the local script only; the cut art stays in memory and in the pair. The step checks its own
output; `live` runs the check again. Needs numpy and Pillow (the fx venv of CI).
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

IN_MD5 = '0b8865081aa818fe0d177bb8e20d34d3'   # the dat of pair 114 (client_pair.PAIR_PACK_DECOR4, O915)


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def live(dat, spr, log=print):
    import gen_pack_monsters2 as M
    probs = M.live(dat, spr, log=log)
    for p in probs:
        log('FAIL pack monsters 2: ' + p)
    log('pair 115 live: %s' % ('OK' if not probs else '%d problems' % len(probs)))
    return 1 if probs else 0


def build(src, out, srcs, log=print):
    import gen_pack_monsters2 as M
    if os.path.abspath(src) == os.path.abspath(out):
        sys.exit('OUT_DIR must differ from P114_DIR')
    if os.path.exists(out) and os.listdir(out):
        sys.exit('%s is not empty' % out)
    if os.path.isdir(out):
        os.rmdir(out)
    p = M.problems()
    if p:
        sys.exit('\n'.join(p))
    M.build(os.path.join(src, 'Tibia.dat'), os.path.join(src, 'Tibia.spr'), out, srcs, dat_md5=IN_MD5, log=log)
    rc = live(os.path.join(out, 'Tibia.dat'), os.path.join(out, 'Tibia.spr'), log=log)
    log('pair 115: dat md5 %s, spr md5 %s' % (md5_of(os.path.join(out, 'Tibia.dat')), md5_of(os.path.join(out, 'Tibia.spr'))))
    return rc


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 5 and a[0] == 'build' and a[3] == '--src':
        srcs = [x for x in a[4:] if x != '--src']
        return build(a[1], a[2], srcs)
    if len(a) == 3 and a[0] == 'live':
        return live(a[1], a[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main())
