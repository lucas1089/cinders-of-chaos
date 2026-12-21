#!/usr/bin/env python3
"""Debuff icons of game_debufficons (O944; client/MANIFEST.md "Debuff icons (O944)").

One strip client/overlay/data/images/chaos/debuffs/debuff_icons.png: a 12 x 12 cell per kind, in the order of
debufficons_logic.lua L.KINDS (burn freeze shock poison bleed curse slow soak daze stun confuse weaken
sunder expose taunt). Each glyph is drawn
here from a 10 x 10 mask ('#' white at alpha 255, '+' white at alpha 144) with a 1 px black ring at alpha 144 round it, so
the module tints the white with the kind's colour (setImageColor) and the ring keeps it readable on any ground. Alpha is
0, 144 or 255 only. No art file is read.

Usage: python3 -I client/tools/gen_debuff_icons.py [--check]   (Pillow; --check exits 1 when the strip on disk differs)
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(HERE)
OUT = os.path.join(CLIENT, 'overlay', 'data', 'images', 'chaos', 'debuffs', 'debuff_icons.png')
CELL = 12
SOFT = 144

GLYPHS = [
    ('burn', [
        '....#.....',
        '....##....',
        '...###....',
        '...####.#.',
        '..#####.#.',
        '.########.',
        '.###++###.',
        '.##++++##.',
        '..#++++#..',
        '...####...',
    ]),
    ('freeze', [
        '....##....',
        '.#..##..#.',
        '..#.##.#..',
        '...####...',
        '##########',
        '##########',
        '...####...',
        '..#.##.#..',
        '.#..##..#.',
        '....##....',
    ]),
    ('shock', [
        '.....####.',
        '....####..',
        '...####...',
        '..####....',
        '.#######..',
        '...####...',
        '..####....',
        '..###.....',
        '.###......',
        '.#........',
    ]),
    ('poison', [
        '......###.',
        '.....#####',
        '.....#####',
        '..##..###.',
        '.####.....',
        '.####..##.',
        '..##..####',
        '......####',
        '.......##.',
        '..........',
    ]),
    ('bleed', [
        '....##....',
        '....##....',
        '...####...',
        '...####...',
        '..######..',
        '.########.',
        '.#####++#.',
        '.#####++#.',
        '..######..',
        '...####...',
    ]),
    ('curse', [
        '..######..',
        '.########.',
        '##########',
        '##..##..##',
        '##..##..##',
        '##########',
        '.###..###.',
        '..######..',
        '..#.##.#..',
        '..........',
    ]),
    ('slow', [
        '##########',
        '.########.',
        '..######..',
        '...####...',
        '....##....',
        '....##....',
        '...#++#...',
        '..#++++#..',
        '.########.',
        '##########',
    ]),
    ('soak', [
        '..........',
        '.###..###.',
        '##.####.##',
        '#...##...#',
        '..........',
        '.###..###.',
        '##.####.##',
        '#...##...#',
        '..........',
        '..........',
    ]),
    ('daze', [
        '....##....',
        '.#..##..#.',
        '..#....#..',
        '...####...',
        '##.####.##',
        '##.####.##',
        '...####...',
        '..#....#..',
        '.#..##..#.',
        '....##....',
    ]),
    ('stun', [
        '.#......#.',
        '###....###',
        '.#......#.',
        '....##....',
        '...####...',
        '....##....',
        '.#......#.',
        '###....###',
        '.#......#.',
        '..........',
    ]),
    ('confuse', [
        '..######..',
        '.###..###.',
        '.##....##.',
        '......###.',
        '.....###..',
        '....###...',
        '....##....',
        '..........',
        '....##....',
        '....##....',
    ]),
    # the new spells' debuffs (O982): damage dealt down, armour broken, resistance down, taunted
    ('weaken', [
        '....##....',
        '....##....',
        '....##....',
        '....##....',
        '.#..##..#.',
        '.##.##.##.',
        '..######..',
        '...####...',
        '....##....',
        '##########',
    ]),
    ('sunder', [
        '.###..###.',
        '.###.####.',
        '.##..####.',
        '.###..###.',
        '.####.###.',
        '..###..#..',
        '..####.#..',
        '...##.#...',
        '....#.#...',
        '..........',
    ]),
    ('expose', [
        '...####...',
        '..#....#..',
        '.#..##..#.',
        '#..####..#',
        '#.##++##.#',
        '#.##++##.#',
        '#..####..#',
        '.#..##..#.',
        '..#....#..',
        '...#..#...',
    ]),
    ('taunt', [
        '...####...',
        '...####...',
        '...####...',
        '...####...',
        '....##....',
        '....##....',
        '..........',
        '...####...',
        '...####...',
        '..........',
    ]),
]
KINDS = [k for k, _ in GLYPHS]


def cell(mask):
    """one 12 x 12 RGBA cell: the mask in the middle, a black ring at alpha 144 round its pixels"""
    assert len(mask) == 10 and all(len(r) == 10 for r in mask), 'masks are 10 x 10'
    img = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    on = set()
    for y, row in enumerate(mask):
        for x, ch in enumerate(row):
            if ch in '#+':
                on.add((x + 1, y + 1))
                px[x + 1, y + 1] = (255, 255, 255, 255 if ch == '#' else SOFT)
    for (x, y) in on:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if n not in on and 0 <= n[0] < CELL and 0 <= n[1] < CELL:
                    px[n] = (0, 0, 0, SOFT)
    return img


def build():
    strip = Image.new('RGBA', (CELL * len(GLYPHS), CELL), (0, 0, 0, 0))
    for i, (_, mask) in enumerate(GLYPHS):
        strip.paste(cell(mask), (i * CELL, 0))
    return strip


def main(argv):
    img = build()
    if '--check' in argv:
        if not os.path.exists(OUT):
            print('missing ' + os.path.relpath(OUT, CLIENT))
            return 1
        cur = Image.open(OUT).convert('RGBA')
        if cur.size != img.size or cur.tobytes() != img.tobytes():
            print('stale %s: run python3 -I client/tools/gen_debuff_icons.py' % os.path.relpath(OUT, CLIENT))
            return 1
        print('debuff icons ok: %d kinds' % len(KINDS))
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, optimize=True)
    print('wrote %s (%d kinds)' % (os.path.relpath(OUT, CLIENT), len(KINDS)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
