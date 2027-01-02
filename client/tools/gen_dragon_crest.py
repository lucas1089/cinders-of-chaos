#!/usr/bin/env python3
"""gen_dragon_crest.py: the dragon crest of the boss and reward windows (O1361, docs/UI_DESIGN_SYSTEM.md section 12).

The two pictures in client/tools/dragon_crest are Creative Commons Zero art (docs/CREDITS.md, "Dragon window ornaments").
This script cuts the crest and the two vines out of them, takes their cold grey to the kit's iron and bronze and fades the
loose ends of the crest. The styles that draw them: client_chaos_theme/dragon_crest.otui.

    python3 -I client/tools/gen_dragon_crest.py            write client/overlay/data/images/chaos/ornament/*.png
    python3 -I client/tools/gen_dragon_crest.py --check    fail when a committed picture is not what the script draws
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'dragon_crest')
OUT = os.path.join(HERE, '..', 'overlay', 'data', 'images', 'chaos', 'ornament')
# name: (source, x0, y0, x1, y1, width of the faded ends)
CUTS = {
    'dragon_crest': ('top', 60, 0, 211, 32, 26),
    'dragon_vine_left': ('bottom', 0, 0, 105, 33, 0),
    'dragon_vine_right': ('bottom', 164, 0, 269, 33, 0),
}
BRONZE = np.array([1.12, 0.96, 0.78])   # the grey of the source times this is the iron of the kit's frame


def draw(name):
    src, x0, y0, x1, y1, fade = CUTS[name]
    with Image.open(os.path.join(SRC, src + '.png')) as im:
        a = np.array(im.convert('RGBA')).astype(float)[y0:y1, x0:x1]
    rgb = a[..., :3]
    grey = (rgb.max(-1) - rgb.min(-1) < 40)[..., None]   # the gems and the eyes keep their own amber
    a[..., :3] = np.where(grey, np.clip(rgb * BRONZE, 0, 255), rgb)
    if fade:
        w = a.shape[1]
        ramp = np.minimum(1, (np.minimum(np.arange(w), np.arange(w)[::-1]) + 1) / fade)
        a[..., 3] *= ramp[None, :]
    a[a[..., 3] < 1] = 0
    return Image.fromarray(a.round().astype('uint8'), 'RGBA')


def main(argv):
    check, bad = '--check' in argv, 0
    os.makedirs(OUT, exist_ok=True)
    for name in CUTS:
        path, im = os.path.join(OUT, name + '.png'), draw(name)
        if check:
            if not os.path.exists(path) or Image.open(path).convert('RGBA').tobytes() != im.tobytes():
                print('%s.png is not what the script draws' % name)
                bad = 1
        else:
            im.save(path, optimize=True)
    print('dragon crest: %d pictures, %s' % (len(CUTS), 'NOT OK' if bad else 'OK'))
    return bad


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
