#!/usr/bin/env python3
"""Mannequin redraws with the Gemini image model (docs/SPRITE_NB3.md): the pose card method of nb3-pixel-character-craft
(MIT code, CC0 mannequins; docs/CREDITS.md) bent to our game. The model dresses a greyscale mannequin that our code draws, so
the walk, the feet and the frame count come from code and only the look comes from the model.

    python3 -I nb3_craft.py fetch [--check]                         # the upstream tools at PIN, sha256 checked (never in git)
    python3 -I nb3_craft.py cards OUT_DIR [--kind walk] [--lean 0.25] [--size adult]   # pose cards (ref2) and ref1 pose, cards.json
    python3 -I nb3_craft.py send PROMPT.txt OUT.png IMAGE... [--aspect 4:3] [--res 2K]  # the guarded request, a row of LOG
    python3 -I nb3_craft.py extract RAW.png CARD.png OUT.png       # the answer back to 8 frames of 64 px, the art pass
    python3 -I nb3_craft.py sheet STRIPS_DIR PREFIX OUT_DIR         # N E S W walk and a breathing idle
    python3 -I nb3_craft.py check OUT_DIR [--kind outfit_2]         # craft bar, the O728 lean, colours (gemini_redraw.report)

Upstream. `fetch` clones github.com/cayden970207/nb3-pixel-character-craft into NB3_DIR (default ~/.cache/cinders/nb3), checks
out PIN and compares the sha256 of the tools we run with TOOL_SUMS: a changed upstream is refused until we read it and move PIN.

Cards. `cards` builds the mannequin of our size (SIZES: `adult` ~6.5 heads, about 48 px tall in a 64 px canvas, foot on row 52;
the stock studio_64 rig is a 2.7 head chibi, not our look) with the upstream rig (build_mannequin_library.build_frame, topdown4
pitch 0.5), then shears every frame to the game's angle (oblique_lean.shear, k --lean, feet row of the standing frame of each
direction) BEFORE the card is made: the model dresses a figure that already leans, so nothing is sheared after (CLAUDE.md
"Angle first"). Then the upstream card export: 2 x 4 frames on a 180 x 135 virtual grid of flat #FF00FF, x12 to 2160 x 1620
(ref2_KIND_D_2x4.png for S, E, N and W: the upstream mirrors W from E, but a mirror turns the lean round), and ref1_pose_S.png (the standing south frame alone, for the design picture). cards.json
records PIN, the size, the kind, k and the sha256 of every card.

Sources. `send` holds CLAUDE.md "Monster art" Sources by code: each image is either a card of a cards.json that `cards` would
write again pixel for pixel now (rebuilt from the recorded size, kind and k at PIN), or an earlier answer of `send` (its sha256
in LOG, the column answer_sha256): our words and our code only, never a starter picture of the upstream, a pack, a donor client,
the Drive or the sprite library. The key is a credential of the environment (GEMINI_API_KEY, or the proxy of the environment
adds it); a request is a row of LOG (date, model, the inputs' and the answer's sha256, the prompt).

Extract. `extract` runs the upstream extract_nb3_strip.py (archetype studio_64: the same 180 x 135 grid, 2 x 4 slots) with the
card for the sub-pixel alignment, then our art pass on the strip: alpha 0 / 255, the whole strip to 40 colours (highlights kept),
specks, pinholes and lone colours (gemini_redraw.reduce_sheet, art_pass), each frame's feet moved onto the card frame's feet.

Sheet. `sheet` reads PREFIX_S.png, PREFIX_E.png, PREFIX_N.png, PREFIX_W.png (8 walk frames each), writes walk/DIRECTION/frame_NNN.png
in the engine order north, east, south, west, all four on one palette of 40 colours, idle/DIRECTION/frame_NNN.png (4 phases of fun_costume_motion.breath_cycle from the walk's first frame) and sheet.png.
Needs numpy and Pillow (the fx venv of CI); `fetch`, `cards` and `extract` need git and the upstream.
"""
import argparse
import csv
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gemini_redraw as GR  # noqa: E402
import oblique_lean as OL  # noqa: E402

UPSTREAM = 'https://github.com/cayden970207/nb3-pixel-character-craft'
PIN = '519beae0b306bdc26e19b371b8ad16fd8456d641'      # 2026-12-18
TOOL_SUMS = {
    'tools/build_mannequin_library.py': 'c8bfd7040444136fa21b9023e00062a197420ba162ed03a710fb0ee988452c97',
    'tools/extract_nb3_strip.py': 'ae1773c75aeb6881687dac3685ef73161bf48d9d082ddeec532cc057f82d39b1',
}
NB3_DIR = os.environ.get('NB3_DIR') or os.path.join(os.path.expanduser('~'), '.cache', 'cinders', 'nb3')
LOG = os.path.join(HERE, 'art_import', 'nb3_requests.csv')
LOG_HEADER = ['date', 'model', 'inputs_sha256', 'answer_sha256', 'prompt_sha256', 'prompt']
CANON = ('S', 'E', 'N', 'W')            # the model draws all four: a mirrored east leans up and to the right, the wrong way
ENGINE = {'N': 'north', 'E': 'east', 'S': 'south', 'W': 'west'}
CELL = 64
FOOT_Y = 52
K = 0.30                                # a little over oblique_lean.K: the 48 px rig then leans 10 px (O728 band 9 to 26)
IDLE_PHASES = 4


# ------------------------------------------------------------------------------------------------------------- upstream
def sha256_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def tool_problems(root=None):
    """why the upstream at root may not run ([] when every tool is the one we read)"""
    root = root or NB3_DIR
    out = []
    for rel, want in TOOL_SUMS.items():
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            out.append('%s missing (run `nb3_craft.py fetch`)' % rel)
        elif sha256_file(p) != want:
            out.append('%s is not the file of %s (upstream changed: read it, then move PIN and TOOL_SUMS)' % (rel, PIN[:7]))
    return out


def fetch(root=None, check=False):
    root = root or NB3_DIR
    if not check:
        if not os.path.isdir(os.path.join(root, '.git')):
            os.makedirs(os.path.dirname(root), exist_ok=True)
            subprocess.run(['git', 'clone', '-q', UPSTREAM, root], check=True)
        subprocess.run(['git', '-C', root, 'fetch', '-q', 'origin'], check=False)
        subprocess.run(['git', '-C', root, 'checkout', '-q', '--detach', PIN], check=True)
    return tool_problems(root)


def upstream(root=None):
    """the upstream rig module (build_mannequin_library) at PIN"""
    root = root or NB3_DIR
    bad = tool_problems(root)
    if bad:
        raise SystemExit('\n'.join(bad))
    tools = os.path.join(root, 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import build_mannequin_library as B
    return B


# ----------------------------------------------------------------------------------------------------------- the rig
def size_config(B, size='adult'):
    """our rig: the upstream heroic_128 scaled into a 64 px canvas with an adult head (about 6.5 heads, 48 px tall)"""
    if size != 'adult':
        raise SystemExit('unknown size %r (adult)' % size)
    import copy
    h = B.ARCHETYPES['heroic_128']
    s = 0.56
    a = {}
    for k, v in h.items():
        a[k] = v * s if isinstance(v, (int, float)) and not isinstance(v, bool) else copy.deepcopy(v)
    a.update(cell=CELL, foot_y=float(FOOT_Y), eye_h=1, eye_w=1, crease_dz=1.6)
    for k in ('head_rx', 'head_ry', 'head_rz'):
        a[k] = h[k] * s * 0.78
    a['head_y'] = h['head_y'] * s - 1.0
    a['eye_rel'] = {0: [(-2, 0), (1, 0)], 1: [(1, 0), (3, 0)], 2: [(3, 0)], 6: [(-4, 0)], 7: [(-1, 0), (-3, 0)]}
    a['nb3_grid'] = (160, 90)
    a['nb3_centers'] = [20, 60, 100, 140]
    a['nb3_base_y'] = 75
    a['nb3_grid_2x4'] = (180, 135)
    a['nb3_centers_2x4'] = [23, 68, 113, 158]
    a['nb3_row_base_y_2x4'] = [60, 127]
    return a


def mannequin_frames(B, cfg, kind):
    """{D: [8 RGBA frames of CELL px]} for S, E, N, W, upright"""
    pitch = B.PERSPECTIVES['topdown4']['pitch_sin']
    out = {}
    for _num, dcode, yaw in B.PERSPECTIVES['topdown4']['dirs'][:4]:
        out[dcode] = [np.array(B.build_frame(cfg, pitch, kind, f, _num, yaw).convert('RGBA')) for f in range(8)]
    return out


def lean_set(frames, k=K):
    """every frame sheared by k on the feet row of the direction's first frame (the walk's foot lift does not move the line)"""
    if not k:
        return frames
    out = {}
    for d, fr in frames.items():
        feet = OL.feet_row(fr[0])
        out[d] = [OL.shear(a, k, feet) for a in fr]
    return out


def card_images(B, cfg, frames, kind):
    """{name: RGB array} of the cards the upstream export writes for these frames, and ref1_pose_S.png"""
    import tempfile
    sheet = Image.new('RGBA', (CELL * 8, CELL * 4), (0, 0, 0, 0))
    for r, d in enumerate(CANON):
        for f, a in enumerate(frames[d]):
            sheet.alpha_composite(Image.fromarray(a, 'RGBA'), (f * CELL, r * CELL))
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        pdef = B.PERSPECTIVES['topdown4']
        was = pdef['canonical_count']
        pdef['canonical_count'] = 4          # the upstream skips W (it mirrors E); we need W drawn at the angle
        try:
            B.export_nb3_cards(sheet, cfg, 'topdown4', kind, tmp)
        finally:
            pdef['canonical_count'] = was
        for d in CANON:
            n = 'ref2_%s_%s_2x4.png' % (kind, d)
            out[n] = np.array(Image.open(os.path.join(tmp, n)).convert('RGB'))
    pose = np.zeros((CELL, CELL, 3), np.uint8)
    pose[:] = GR.KEY
    s = frames['S'][0]
    on = s[..., 3] >= 128
    pose[on] = s[..., :3][on]
    out['ref1_pose_S.png'] = np.repeat(np.repeat(pose, 16, 0), 16, 1)
    return out


def png_bytes(rgb):
    b = io.BytesIO()
    Image.fromarray(rgb).save(b, format='PNG')
    return b.getvalue()


def make_cards(size='adult', kind='walk', k=K, root=None):
    B = upstream(root)
    cfg = size_config(B, size)
    return card_images(B, cfg, lean_set(mannequin_frames(B, cfg, kind), k), kind)


def write_cards(out_dir, size='adult', kind='walk', k=K, root=None):
    os.makedirs(out_dir, exist_ok=True)
    cards = make_cards(size, kind, k, root)
    sums = {}
    for n, rgb in cards.items():
        p = os.path.join(out_dir, n)
        with open(p, 'wb') as f:
            f.write(png_bytes(rgb))
        sums[n] = sha256_file(p)
    meta = dict(pin=PIN, size=size, kind=kind, k=k, cards=sums)
    with open(os.path.join(out_dir, 'cards.json'), 'w') as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    return meta


# --------------------------------------------------------------------------------------------------------- the guard
def logged_answers(log=LOG):
    if not os.path.exists(log):
        return set()
    with open(log, newline='', encoding='utf-8') as f:
        return {r['answer_sha256'] for r in csv.DictReader(f) if r.get('answer_sha256')}


def input_problems(paths, log=LOG, root=None, rebuild=None):
    """why these images may not go to the model ([] when each is our card or our earlier answer)"""
    answers = logged_answers(log)
    out = []
    for p in paths:
        sha = sha256_file(p)
        if sha in answers:
            continue
        meta_p = os.path.join(os.path.dirname(os.path.abspath(p)), 'cards.json')
        name = os.path.basename(p)
        if os.path.exists(os.path.splitext(p)[0] + '.json'):
            # an angle reference: a sheet `gemini_redraw.py ref` made of our committed art (OWN_ART), held by its provenance check
            out += GR.provenance_problems(p)
            continue
        if not os.path.exists(meta_p):
            out.append('%s: neither a card of a cards.json nor an answer in %s' % (p, os.path.basename(log)))
            continue
        with open(meta_p) as f:
            meta = json.load(f)
        if meta.get('cards', {}).get(name) != sha:
            out.append('%s: not the card cards.json recorded' % p)
            continue
        if meta.get('pin') != PIN:
            out.append('%s: made at %s, not at PIN %s' % (p, str(meta.get('pin'))[:7], PIN[:7]))
            continue
        cards = (rebuild or make_cards)(meta['size'], meta['kind'], meta['k'], root)
        got = np.array(Image.open(p).convert('RGB'))
        want = cards.get(name)
        if want is None or want.shape != got.shape or not np.array_equal(want, got):
            out.append('%s: not the card the rig makes again (size %s, kind %s, k %s)' % (p, meta['size'], meta['kind'], meta['k']))
    return out


def request_body(prompt, pngs, aspect='4:3', res='2K'):
    parts = [{'text': prompt}]
    for b in pngs:
        import base64
        parts.append({'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(b).decode('ascii')}})
    return {'contents': [{'parts': parts}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': aspect, 'imageSize': res}}}


def post(body, model=GR.MODEL, timeout=360, opener=None):
    import urllib.request
    headers = {'Content-Type': 'application/json'}
    key = os.environ.get(GR.KEY_ENV)
    if key:
        headers['x-goog-api-key'] = key
    req = urllib.request.Request(GR.API % model, data=json.dumps(body).encode('utf-8'), headers=headers)
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as f:
        resp = json.load(f)
    png = GR.answer_image(resp)
    if png is None:
        raise SystemExit('the answer holds no picture: %s' % json.dumps(resp)[:600])
    return png


def send(prompt, images, out, aspect='4:3', res='2K', model=GR.MODEL, log=LOG, root=None, opener=None, rebuild=None):
    bad = input_problems(images, log, root, rebuild)
    if bad:
        raise SystemExit('refused, only our cards, our answers and references of our committed art go to the model:\n  ' + '\n  '.join(bad))
    pngs = []
    for p in images:
        with open(p, 'rb') as f:
            pngs.append(f.read())
    png = post(request_body(prompt, pngs, aspect, res), model, opener=opener)
    with open(out, 'wb') as f:
        f.write(png)
    new = not os.path.exists(log)
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True)
    with open(log, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        if new:
            w.writerow(LOG_HEADER)
        w.writerow([datetime.date.today().isoformat(), model, ' '.join(hashlib.sha256(b).hexdigest() for b in pngs),
                    hashlib.sha256(png).hexdigest(), hashlib.sha256(prompt.encode('utf-8')).hexdigest(), prompt])
    return out


# ------------------------------------------------------------------------------------------------------- extract, art
def fit_move(frames, dx, dy):
    """frames moved by one whole (dx, dy), each step toward 0 until no pixel leaves the canvas"""
    while True:
        try:
            return [OL.moved(f, dx, dy) for f in frames]
        except OL.LostPixel:
            if dx == 0 and dy == 0:
                return frames
            dx -= (dx > 0) - (dx < 0)
            dy -= (dy > 0) - (dy < 0)


def art_strip(strip, card=None):
    """the extracted strip (8 x 64 px) through our art pass, then one whole shift for the strip: the median feet point of its
    frames onto the median feet point of the card's frames (the model draws the figure a few px taller or wider than the
    mannequin, so a move per frame would jitter)"""
    a = strip.copy()
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0] = 0
    red, rgb_c, lab_c = GR.reduce_sheet(a)
    n = red.shape[1] // CELL
    out = [GR.art_pass(red[:, i * CELL:(i + 1) * CELL], rgb_c, lab_c) for i in range(n)]
    if card is not None:
        got = [OL.feet_point(f) for f in out if f[..., 3].any()]
        want = [OL.feet_point(f) for f in card if f[..., 3].any()]
        if got and want:
            dx = int(round(np.median([p[0] for p in want]) - np.median([p[0] for p in got])))
            dy = int(round(np.median([p[1] for p in want]) - np.median([p[1] for p in got])))
            out = fit_move(out, dx, dy)
    return out


def card_frames(card_rgb, cell=CELL):
    """the 8 mannequin frames back out of a 2 x 4 card (1 px of the 180 x 135 grid per art px), on CELL px canvases with the
    upstream extractor's placement (slot centre, the row's base line on FOOT_Y); a slot is 45 px wide and half the card high, so
    no pixel of a neighbour frame comes in"""
    gw, gh = 180, 135
    f = card_rgb.shape[1] // gw
    g = card_rgb[::f, ::f][:gh, :gw]
    fg = ~np.all(g == np.array(GR.KEY, np.uint8), axis=2)
    centers, bases = [23, 68, 113, 158], [60, 127]
    out = []
    for i in range(8):
        r, c = divmod(i, 4)
        x0, y0 = centers[c] - cell // 2, bases[r] - FOOT_Y
        a = np.zeros((cell, cell, 4), np.uint8)
        for y in range(cell):
            for x in range(cell):
                gy, gx = y0 + y, x0 + x
                if 0 <= gy < gh and abs(gx - centers[c]) <= 22 and gy // 68 == r and 0 <= gx < gw and fg[gy, gx]:
                    a[y, x, :3] = g[gy, gx]
                    a[y, x, 3] = 255
        out.append(a)
    return out


def extract(raw, card, out, root=None):
    root = root or NB3_DIR
    bad = tool_problems(root)
    if bad:
        raise SystemExit('\n'.join(bad))
    tmp = out + '.upstream.png'
    subprocess.run([sys.executable, '-I', os.path.join(root, 'tools', 'extract_nb3_strip.py'), '--input', raw, '--archetype',
                    'studio_64', '--layout', '2x4', '--ref2', card, '--output', tmp], check=True)
    strip = np.array(Image.open(tmp).convert('RGBA'))
    os.remove(tmp)
    frames = art_strip(strip, card_frames(np.array(Image.open(card).convert('RGB'))))
    Image.fromarray(np.concatenate(frames, axis=1)).save(out)
    return frames


# ---------------------------------------------------------------------------------------------------------------- sheet
def strip_frames(path):
    a = np.array(Image.open(path).convert('RGBA'))
    return [a[:, i * CELL:(i + 1) * CELL] for i in range(a.shape[1] // CELL)]


def build_sheet(strips_dir, prefix, out_dir, k=K):
    from fun_costume_motion import breath_cycle, BREATH_ROWS
    walk = {ENGINE[d]: strip_frames(os.path.join(strips_dir, '%s_%s.png' % (prefix, d))) for d in CANON}
    # one palette for the four directions (each strip was cut to 40 of its own: 100 and more in all)
    allf = np.concatenate([np.concatenate(walk[ENGINE[d]], axis=1) for d in CANON], axis=1)
    red, rgb_c, lab_c = GR.reduce_sheet(allf)
    i = 0
    for d in CANON:
        n = len(walk[ENGINE[d]])
        walk[ENGINE[d]] = [GR.art_pass(red[:, (i + j) * CELL:(i + j + 1) * CELL], rgb_c, lab_c) for j in range(n)]
        i += n
    rows = []
    for d in GR.DIRS:
        idle = [np.asarray(f) for f in breath_cycle(walk[d][0], IDLE_PHASES, BREATH_ROWS)]
        for group, frames in (('idle', idle), ('walk', walk[d])):
            dd = os.path.join(out_dir, group, d)
            os.makedirs(dd, exist_ok=True)
            for i, a in enumerate(frames):
                Image.fromarray(a.astype(np.uint8), 'RGBA').save(os.path.join(dd, 'frame_%03d.png' % i))
        rows.append(np.concatenate(idle + walk[d], axis=1))
    sheet = np.concatenate(rows, axis=0)
    Image.fromarray(sheet.astype(np.uint8), 'RGBA').save(os.path.join(out_dir, 'sheet.png'))
    return walk


def read_dir(out_dir, group='walk'):
    by = {}
    for d in GR.DIRS:
        dd = os.path.join(out_dir, group, d)
        if os.path.isdir(dd):
            by[d] = [np.array(Image.open(os.path.join(dd, n)).convert('RGBA')) for n in sorted(os.listdir(dd)) if n.endswith('.png')]
    return by


# ----------------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('fetch')
    p.add_argument('--check', action='store_true')
    p = sub.add_parser('cards')
    p.add_argument('out_dir')
    p.add_argument('--kind', default='walk', choices=('walk', 'idle', 'run'))
    p.add_argument('--lean', type=float, default=K)
    p.add_argument('--size', default='adult')
    p = sub.add_parser('send')
    p.add_argument('prompt')
    p.add_argument('out')
    p.add_argument('images', nargs='+')
    p.add_argument('--aspect', default='4:3')
    p.add_argument('--res', default='2K')
    p.add_argument('--model', default=GR.MODEL)
    p = sub.add_parser('extract')
    p.add_argument('raw')
    p.add_argument('card')
    p.add_argument('out')
    p = sub.add_parser('sheet')
    p.add_argument('strips_dir')
    p.add_argument('prefix')
    p.add_argument('out_dir')
    p.add_argument('--lean', type=float, default=K)
    p = sub.add_parser('check')
    p.add_argument('out_dir')
    p.add_argument('--kind', default='outfit_2')
    a = ap.parse_args(argv)
    if a.cmd == 'fetch':
        bad = fetch(check=a.check)
        print('\n'.join(bad) if bad else 'nb3 upstream ok at %s (%s)' % (PIN[:7], NB3_DIR))
        return 1 if bad else 0
    if a.cmd == 'cards':
        meta = write_cards(a.out_dir, a.size, a.kind, a.lean)
        print('\n'.join(sorted(meta['cards'])))
        return 0
    if a.cmd == 'send':
        with open(a.prompt, encoding='utf-8') as f:
            prompt = f.read()
        print(send(prompt, a.images, a.out, a.aspect, a.res, a.model))
        return 0
    if a.cmd == 'extract':
        extract(a.raw, a.card, a.out)
        print(a.out)
        return 0
    if a.cmd == 'sheet':
        build_sheet(a.strips_dir, a.prefix, a.out_dir, a.lean)
        print(os.path.join(a.out_dir, 'sheet.png'))
        return 0
    if a.cmd == 'check':
        import gemini_redraw as G
        lines, ok = G.report(read_dir(a.out_dir), a.kind)
        print('\n'.join(lines))
        return 0 if ok else 1
    return 2


if __name__ == '__main__':
    sys.exit(main())
