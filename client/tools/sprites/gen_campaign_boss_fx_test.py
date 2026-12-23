#!/usr/bin/env python3
"""Tests of gen_campaign_boss_fx.py (O981): the act boss effect layers.

    python3 -I client/tools/sprites/gen_campaign_boss_fx_test.py

  - the words give each boss its colour and its particle theme (CLAUDE.md: ember rises, frost falls, plague drips, void sways up);
  - Caelith's fight phases are read from boss_mechanics_config.lua and turn the accent (holy pale gold, void violet);
  - the committed table, shaders and both Lua lists are current (with numpy and Pillow also measured again from the art);
  - the emulation of the shader on synthetic canvases: alpha 0, 144 or 255 only; the pulse moves the accent pixels and nothing else,
    and closes over PERIOD; a phase turns the accent hue; particles beside the body only, never far from it; the right direction.
"""
import math
import os
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_campaign_boss_fx as F  # noqa: E402

FAILS = []


def expect(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL', what)


def test_words():
    ws = {k: d for k, _m, d in F.words()}
    themes = {k: F.theme_of(d) for k, d in ws.items()}
    expect(themes == {'carnical': 'drip', 'grael': 'ember', 'velkara': 'void', 'ithrael': 'ember', 'malchior': 'ember',
                      'thraxas': 'ember', 'caelith': 'ember'}, 'themes by the words: %r' % themes)
    cols = {k: F.colour_hue(d)[0] for k, d in ws.items()}
    expect(cols == {'carnical': 'yellow-green', 'grael': 'gold', 'velkara': 'violet', 'ithrael': 'blue-white',
                    'malchior': 'scarlet', 'thraxas': 'orange', 'caelith': 'golden'}, 'colour words: %r' % cols)
    expect(F.theme_of('one saturated accent: pale frost blue, ice on the claws') == 'frost', 'frost falls')
    expect(F.theme_of('one saturated accent: green plague dripping from the jaw') == 'drip', 'plague drips')
    expect(F.hue_dist(0.98, 0.02) < 0.05, 'hue distance wraps')


def test_phases():
    expect(F.mech_phases('caelith') == ['holy', 'death'], 'Caelith phases: %r' % F.mech_phases('caelith'))
    expect(F.mech_phases('grael') == [], 'Grael has no phases')
    expect(F.mech_phases('no such boss') == [], 'unknown boss')
    t = F.read_table()
    cae = [r for r in t if r['key'] == 'caelith']
    expect([r['phase'] for r in cae] == ['1', '2', '3'], 'three Caelith rows')
    expect([r['theme'] for r in cae] == ['ember', 'ember', 'void'], 'phase themes: %r' % [r['theme'] for r in cae])
    import colorsys
    h3 = colorsys.rgb_to_hsv(*F.rgb3(cae[2]['accent']))[0]
    h2, s2, _v = colorsys.rgb_to_hsv(*F.rgb3(cae[2 - 1]['accent']))
    expect(F.hue_dist(h3, 0.78) < 0.03, 'phase 3 accent violet: %.3f' % h3)
    expect(F.hue_dist(h2, 0.14) < 0.03 and s2 < 0.6, 'phase 2 accent pale gold: %.3f %.2f' % (h2, s2))
    ids = [int(r['id']) for r in t]
    expect(ids == list(range(27, 36)), 'ids 27-35: %r' % ids)


def test_current():
    p = F.problems()
    expect(p == [], 'generated files current: %r' % p)
    t = F.read_table()
    r = t[0]
    text = open(F.shader_file(r), encoding='utf-8').read()
    expect('const float PULSE = %.3f;' % F.PULSE in text and 'const float DIR = -1.0;' in text, 'carnical drips: falls')
    expect('nearBody(float(%d))' % F.NEAR in text, 'the near rule in the shader')


def _canvas():
    import numpy as np
    im = np.zeros((64, 64, 4), np.uint8)
    im[20:60, 20:44] = (30, 28, 40, 255)          # a dark body
    im[24:28, 28:36] = (230, 190, 30, 255)        # a gold accent patch
    return im


def test_emulation():
    try:
        import numpy as np
    except ImportError:
        testskip.skip('numpy', 'emulation')
        return
    t = F.read_table()
    row = [r for r in t if r['key'] == 'caelith' and r['phase'] == '1'][0]
    im = _canvas()
    body = im[..., 3] == 255
    acc = np.zeros_like(body)
    acc[24:28, 28:36] = True
    seen_out = np.zeros(im.shape[:2], bool)
    for i in range(60):
        o = F.emulate(im, i * 0.07, row)
        vals = set(np.unique(o[..., 3]).tolist())
        expect(vals <= {0, 144, 255}, 'alpha 0 / 144 / 255 only: %r' % vals)
        expect(np.array_equal(o[..., 3][body], im[..., 3][body]), 'the body keeps its alpha')
        seen_out |= (o[..., 3] > 0) & ~body
    expect(seen_out.any(), 'particles beside the body at some time')
    # nothing far from the body: grow the body by NEAR in the four directions within the tile
    ys, xs = np.nonzero(seen_out)
    far = [(y, x) for y, x in zip(ys, xs) if not (16 <= x < 48 and 16 <= y < 64)]
    expect(not far, 'no particle far from the body: %r' % far[:5])
    # the pulse without particles: only the accent moves, and the loop closes
    old = dict(F.THEMES)
    try:
        for k in F.THEMES:
            F.THEMES[k] = F.THEMES[k][:4] + (2.0,)
        a0 = F.emulate(im, 0.0, row)
        a1 = F.emulate(im, F.PERIOD / 4, row)
        a2 = F.emulate(im, F.PERIOD, row)
        moved = np.any(a0[..., :3] != a1[..., :3], axis=2)
        expect(moved[acc].all() and not moved[body & ~acc].any(), 'the pulse moves the accent pixels and nothing else')
        expect(int(a1[25, 30, :3].astype(int).sum()) > int(a0[25, 30, :3].astype(int).sum()), 'brighter at a quarter loop')
        expect(np.abs(a0.astype(int) - a2.astype(int)).max() <= 1, 'the pulse closes over PERIOD')
        p3 = [r for r in t if r['key'] == 'caelith' and r['phase'] == '3'][0]
        b = F.emulate(im, 0.0, p3)
        import colorsys
        h = colorsys.rgb_to_hsv(*(b[25, 30, :3] / 255.0))[0]
        expect(F.hue_dist(h, 0.78) < 0.05, 'phase 3 turns the gold accent violet: %.3f' % h)
        expect(np.array_equal(b[30, 22], a0[30, 22]), 'the dark body keeps its colour in a phase')
    finally:
        F.THEMES.clear()
        F.THEMES.update(old)
    # direction: an ember rises (its head row falls over time), a drip falls
    def heads(rw, tt):
        o = F.emulate(np.zeros((32, 32, 4), np.uint8), tt, rw)
        return o
    expect(F.THEMES['ember'][0] == 1 and F.THEMES['void'][0] == 1, 'ember and void rise')
    expect(F.THEMES['frost'][0] == -1 and F.THEMES['drip'][0] == -1, 'frost and drips fall')
    expect(F.THEMES['void'][2] > 0 and F.THEMES['ember'][2] == 0, 'void sways, ember does not')
    expect(not heads(row, 0.3)[..., 3].any(), 'no body: no particle at all')


def test_void_motes():
    """Velkara (owner 2026-12-11): a one-pixel violet mote on a dark robe hardly showed; the void mote is a 2 x 2 head nearly white
    lavender with a tail of the accent itself, and more of them (a lower density threshold); the other themes keep their one pixel"""
    import colorsys
    t = F.read_table()
    vel = [r for r in t if r['key'] == 'velkara'][0]
    expect(vel['theme'] == 'void', 'Velkara is void')
    head, tail = F.head_tail(vel)
    h, s, v = colorsys.rgb_to_hsv(*head)
    expect(v >= 0.9 and s <= 0.25, 'the void head is light: v %.2f s %.2f' % (v, s))
    expect(tuple(round(x, 3) for x in tail) == tuple(round(x, 3) for x in F.rgb3(vel['accent'])), 'the void tail is the accent itself')
    expect(F.THEME_LOOK['void'][2] == 2 and all(F.THEME_LOOK[k][2] == 1 for k in ('ember', 'frost', 'drip')), 'void 2 px, others 1 px')
    expect(F.THEMES['void'][4] < 0.70, 'more void motes than before (density threshold under 0.70)')
    text = open(F.shader_file(vel), encoding='utf-8').read()
    expect('const float SIZE = 2.0;' in text, 'the Velkara shader draws 2 px motes')
    car = open(F.shader_file(t[0]), encoding='utf-8').read()
    expect('const float SIZE = 1.0;' in car, 'the Well Ghoul shader keeps 1 px drops')
    try:
        import numpy as np
    except ImportError:
        testskip.skip('numpy', 'void emulation')
        return
    im = _canvas()
    body = im[..., 3] == 255
    squares = 0
    for i in range(80):
        o = F.emulate(im, i * 0.05, vel)
        vals = set(np.unique(o[..., 3]).tolist())
        expect(vals <= {0, 144, 255}, 'void: alpha 0 / 144 / 255 only: %r' % vals)
        hd = (o[..., 3] == 255) & ~body
        sq = hd[:-1, :-1] & hd[1:, :-1] & hd[:-1, 1:] & hd[1:, 1:]
        squares += int(sq.sum())
    expect(squares > 0, 'void: a 2 x 2 head beside the body at some time')


def main():
    test_words()
    test_void_motes()
    test_phases()
    test_current()
    test_emulation()
    if FAILS:
        print('%d failures' % len(FAILS))
        sys.exit(1)
    print('gen_campaign_boss_fx_test: OK')


if __name__ == '__main__':
    main()
