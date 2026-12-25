"""Build the F2 candidate in a NEW SPR for the recording only. Keep the DAT, live pair and original SPR intact.

The 3 cels of art_import/colossus.png are left, neutral and right. Keep
the original 3x3 footprint and send offset of the disc on the disposable pair.
Use its middle tile for the shield and blank only its private outer tiles.
"""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import craft_check
from datspr import Dat, Spr, sprite_index
from gen_effects import encode_sprite
from new_spell_craft import measure

SHIELD = 330


def records(dat):
    src = HERE / 'art_import' / 'colossus.png'
    if hashlib.sha256(src.read_bytes()).hexdigest() != src.with_suffix('.sums').read_text().split()[0]:
        raise ValueError('unexpected shield atlas')
    atlas = np.asarray(Image.open(src))
    if atlas.shape != (32, 96, 4):
        raise ValueError('expected three RGBA tiles')
    cells = [np.ascontiguousarray(t) for t in np.split(atlas, 3, axis=1)]
    m = dat.missiles[SHIELD - 1]
    if (m.w, m.h, m.layers, m.px, m.py, m.pz, m.phases) != (3, 3, 1, 3, 3, 1, 8):
        raise ValueError('expected the eight-phase steel disc')
    other = set()
    used = set(m.sprites) - {0}
    for category in (dat.items, dat.outfits, dat.effects, dat.missiles):
        for t in category:
            if t is not m:
                for g in t.groups:
                    other.update(used.intersection(g[8]))
    out = {}
    for y in range(3):
        for x in range(3):
            for phase in range(m.phases):
                sid = m.sprites[sprite_index(m, x, y, phase=phase, ww=1, hh=1)]
                if not sid and x == y == 1:  # an unused shot in place
                    continue
                if not sid or sid in other:
                    raise ValueError('missing or shared shield centre')
                # A shallow bank into the shot. Never rotate the point out of view.
                tile = cells[(x, 1, 2-x, 1)[phase % 4]]
                if sid in out and not np.array_equal(out[sid], tile):
                    tile = cells[1]
                out[sid] = tile
    for sid in used - other - set(out):
        out[sid] = None
    print('F2: shared records preserved:', len(other))
    return out


def build(dat_path, src_path, dest):
    dat = Dat(dat_path)
    cells = records(dat)
    src = Spr(src_path)
    if not src.alpha or not src.u32count or max(cells) > src.count:
        raise ValueError('incompatible SPR')
    with open(dest, 'xb') as f:
        with open(src_path, 'rb') as old:
            shutil.copyfileobj(old, f, 2**20)
        for sid, tile in sorted(cells.items()):
            addr = 0
            if tile is not None:
                addr = f.seek(0, os.SEEK_END)
                f.write(encode_sprite(tile))
            f.seek(8 + 4 * (sid - 1))
            f.write(struct.pack('<I', addr))
    spr = Spr(dest)
    changed = set((np.flatnonzero(src.offs != spr.offs) + 1).tolist())
    if changed != set(cells) or any(not np.array_equal(t, spr.sprite(s)) for s, t in cells.items()):
        raise ValueError('sprite round-trip failed')
    key = ('missile', SHIELD)
    bad = measure(dat, spr, [key], craft_check.load_bar())[key]
    if bad:
        raise ValueError(bad)
    print('F2 shield 330: 8 directions x 8 phases, craft_check PASS, no other thing changed')


if __name__ == '__main__':
    build(*sys.argv[1:])
