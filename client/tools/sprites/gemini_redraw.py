#!/usr/bin/env python3
"""The Gemini redraw pipeline (CLAUDE.md "Redraws with Gemini"; O948, O1032): the reference sheet, the request, the cut of the
model's answer back to our frames and the art pass by code. One tool for every redraw, so a new monster or NPC is not cut by a
script of its own.

    python3 -I gemini_redraw.py ref OUT.png FRAME... [--grid 4] [--cell 160] [--tight [--margin 2]] [--per-dir N | --dir D]   # FRAME: PNG or PNG@x,y,w,h
    python3 -I gemini_redraw.py ref-donor2 OUT.png KEY --donor-dat D --donor-spr S [--group walk] [--phases 0,2,4,6] [--tight] [--dir D]
    python3 -I gemini_redraw.py send REF.png PROMPT.txt OUT.png [--model M] [--log CSV] [--donor-dat D --donor-spr S]   # key from GEMINI_API_KEY, never an argument
    python3 -I gemini_redraw.py cut MODEL.png OUT_DIR [--layout REF.json] [--block B] [--colours 40]
    python3 -I gemini_redraw.py check DIR [--kind outfit_3] [--accent LO-HI] [--accent-px 6] [--eyes LO-HI]
    python3 -I gemini_redraw.py facing-table   # the facing rule on every redraw of art_import/facing.csv (CI)

`ref` puts our frames (row-major: a row per direction, north, east, south, west, a column per frame) on a GRID x GRID sheet of
CELL px cells on flat magenta #FF00FF and writes REF.json beside it (grid, cell, the source canvas, the crop box, the direction and
the feet point of every frame, the source of each frame: its path in the repository, its crop and the sha256 of the file, and the
sha256 of the PNG that goes to the model), then the sheet scaled up by whole pixels to fit MODEL_PX. A frame is a PNG of the
repository or a crop of one (SHEET.png@x,y,w,h: a cell of a committed sheet, so no copy outside git is needed). With --tight the
cell is the union box of every frame's figure plus --margin px, the same box for all frames (their placement is kept): a player
size figure (31 to 39 px in a 64 px canvas, 2 x 2) fills its cell instead of a speck in 160 px of magenta that the model ignores.

`send` posts generateContent (the prompt and the sheet as inline data, responseModalities IMAGE, aspect 1:1, size 2K) and saves
the first picture of the answer. The key is read from the environment only; nothing here is run in CI. Only OUR committed art goes
out (AGENTS.md, CLAUDE.md "Monster art" Sources): `send` refuses a sheet without its REF.json, a sheet whose sha256 is not the
recorded one or not the sheet its sources make (it is built again from the HEAD bytes of every source with the recorded layout and
compared pixel for pixel: a REF.json written by hand does not pass), and a source frame whose path is not a clean repository path
(no absolute path, no '..', no backslash) under OWN_ART (the folders of art drawn by us or for us from our words), not tracked by
git, or whose file differs from HEAD or from the recorded sha256. Purchased, donor, library and Drive art lies outside OWN_ART and is
refused by the positive list. The one exception (owner 2026-12-21 "Pode enviar"): the seventeen recoloured outfits of
gen_donor2_monsters.py (O1062). `ref-donor2` builds such a sheet from the donor files; `send --donor-dat --donor-spr` builds the
outfit again, holds it to the src digest of the committed table and each frame to the sha256 REF.json records. Every request is a row of LOG (date, model, the sheet and prompt sha256, the sources, the prompt) for
the CREDITS row "Google Gemini image model".

`cut` (MODEL_PX answer -> frames on the source canvas), in order:
  1. grid: the block is fixed, MODEL_PX / (GRID x CELL) (3.2 px for 4 x 4 cells of 160 px in 2048; a free search of the size
     settled on 3.0 and slid the frames off by a pixel every 15); only the phase (0 to the block, a tenth of a px a step, x and
     y apart) is searched, where the block edges meet most colour edges;
  2. one sample per block: the median of the pixels whose centres lie in the middle half of the block; a block that is mostly
     magenta or its pink fringe (key_mask) is clear;
  3. the key's blended rim out (pixel_grid.drop_rim_backdrop, the fringe colours that only sit on the rim);
  4. the palette: pixel_grid.reduce_colours over the whole sheet to COLOURS (40) colours, every pixel to its nearest in Lab
     (over-split then merge: a small far accent, a highlight, keeps its own colour); without it a cut keeps 14,000 to 20,000;
  5. per frame, the art pass: alpha 0 / 255, loose specks dropped (fix_monster_craft.despeck), enclosed pinholes up to 4 px
     filled and lone colours merged within 20 luma (gen_chest_looks.fill_pinholes, merge_lone), a filled pixel snapped back to
     the palette;
  6. back on the source canvas at the crop box (an answer that is not square is refused), and each direction's frames moved by one whole pixel shift so their median feet
     point is the source's (oblique_lean.feet_point): the redraw stands where our frames stood. Never sheared.
OUT_DIR gets DIRECTION/frame_NNN.png, sheet.png (the frames on the canvas, rows by direction) and cut.json (block, phase, colours).

`check` reads OUT_DIR: the craft bar of the kind for each direction's strip (craft_check), the lean of each direction's first frame
(oblique_lean.lean; the O728 band 9 to 26 px in south or east), the colour count, and with --accent the pixels of that hue
(saturation over ACCENT_SAT) in every frame, so a held lantern, staff or weapon that drops out of one frame is found. Exit 1 when
a rule fails. With --eyes (the hue of the eyes only) the facing rule: east and south show the face, north (the back) and west
(the back from its side) at most half of its eye pixels, west's at the left edge; run it on every redraw before it is committed. Needs numpy and Pillow (the fx venv of CI).
"""
import argparse
import base64
import colorsys
import csv
import datetime
import hashlib
import io
import json
import os
import posixpath
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import craft_check as CC  # noqa: E402
import fix_monster_craft as FM  # noqa: E402
import gen_chest_looks as CL  # noqa: E402
import oblique_lean as OL  # noqa: E402
import pixel_grid as PG  # noqa: E402

KEY = (255, 0, 255)
MODEL_PX = 2048                     # the model's 2K answer
GRID = 4
CELL = 160
COLOURS = 40
FAR_DE = 18.0                       # Lab distance past which a pixel group is a highlight the palette lost
FAR_PX = 12                         # the least pixels of such a group (fewer is noise)
DIRS = ('north', 'east', 'south', 'west')
EDGE = 40                           # |dr| + |dg| + |db| of a colour edge between two pixels
PHASE_STEP = 0.1
CORE = 0.25                         # a block's sample: the pixels whose centres lie past this share of the block from each side
ACCENT_SAT = 0.35
ACCENT_PX = 6                       # the least accent pixels a frame keeps (a held thing that vanishes leaves none)
MODEL = 'gemini-nano-banana-3'       # Nano Banana 3 (owner 2026-12-20); the earlier requests used gemini-3-pro-image-preview (Nano Banana Pro)
API = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'
KEY_ENV = 'GEMINI_API_KEY'
# the folders of our own art (repository paths): PixelLab drawings from our words, our earlier redraws, our code-drawn references.
# The list is the whole guard of `send`: a folder joins it only after a review of where every file in it came from, and a folder of
# the list never takes an import of a pack, a donor client, the Drive or a library (those keep folders of their own). nb3_tests
# (2026-12-20): test redraws, PixelLab characters from our words and Gemini answers over them, nothing else; struct_refs
# (owner 2026-12-20 "É nossa"): our structural reference sheets, the pose, size and frames a redraw dresses; gear_sets (owner
# 2026-12-21 "Pegue um dos nossos sets básicos"): the seven equipment set atlases of pair 28, the owner's own art made for us
# (gen_gear_sets_art.py, docs/CREDITS.md "Owner art"), the same pixels as the owner's sheets
OWN_ART = tuple('client/tools/sprites/art_import/%s/' % d for d in (
    'class_redraw', 'oblique_monsters', 'pixellab_monsters', 'apex_monsters', 'campaign_bosses', 'fun_costumes', 'banana_monsters',
    'chest_looks/ref', 'nb3_tests', 'struct_refs', 'gear_sets'))
# the one donor source that may go out (owner 2026-12-21 "Pode enviar", after the O1062 import): the seventeen recoloured outfits of
# gen_donor2_monsters.py, rebuilt by code from the donor files the owner holds. The files never enter git, so a frame of this kind
# names the key, group, direction and phase and the sha256 of its pixels; `send` builds the outfit again (gen_donor2_monsters
# .measure), holds it to the committed src digest of the table (the reviewed files, not others) and every frame to its sha256
DONOR2 = 'donor2'
LOG = os.path.join(HERE, 'art_import', 'gemini_requests.csv')
LOG_HEADER = ['date', 'model', 'ref_sha256', 'prompt_sha256', 'sources', 'prompt']


def load(path):
    return np.array(Image.open(path).convert('RGBA'))


def save(a, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(np.asarray(a, np.uint8), 'RGBA').save(path)


# ------------------------------------------------------------------------------------------------------------- sources
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, 'rb') as f:
        return sha256_bytes(f.read())


def parse_frame(spec):
    """'PATH' or 'PATH@x,y,w,h' -> (path, [x, y, w, h] or None)"""
    if '@' in spec:
        path, box = spec.rsplit('@', 1)
        box = [int(v) for v in box.split(',')]
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            raise ValueError('a crop is x,y,w,h: %r' % spec)
        return path, box
    return spec, None


def load_frame(spec):
    path, box = parse_frame(spec)
    a = load(path)
    if box:
        x, y, w, h = box
        if x < 0 or y < 0 or x + w > a.shape[1] or y + h > a.shape[0]:
            raise ValueError('the crop %s leaves %s (%d x %d)' % (box, path, a.shape[1], a.shape[0]))
        a = a[y:y + h, x:x + w]
    return a


def repo_path(path, repo=REPO):
    """the path relative to the repository, '/' separated; None when it lies outside"""
    r = os.path.relpath(os.path.abspath(path), os.path.abspath(repo))
    return None if r.startswith('..') or os.path.isabs(r) else r.replace(os.sep, '/')


def sources(specs, repo=REPO):
    """[{path, crop, sha256}] of the frame specs (path relative to the repository, or as given when outside it)"""
    out = []
    for spec in specs:
        path, box = parse_frame(spec)
        out.append(dict(path=repo_path(path, repo) or os.path.abspath(path), crop=box, sha256=sha256_file(path)))
    return out


def head_bytes(rel, repo=REPO):
    """the bytes of a file at HEAD, None when git does not track it"""
    try:
        return subprocess.run(['git', '-C', repo, 'show', 'HEAD:' + rel], check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def clean_path(rel):
    """the repository path when it is clean (relative, '/' separated, no '..', already normal), else None"""
    if not rel or '\\' in rel or ':' in rel or rel.startswith('/') or os.path.isabs(rel):
        return None
    if '..' in rel.split('/') or posixpath.normpath(rel) != rel:
        return None
    return rel


def donor2_placed(key, dat_path, spr_path):
    """{(group, direction): [frames]} of one O1062 outfit as gen_donor2_monsters builds it; ValueError when the key is not one of its
    rows or the donor files are not the reviewed ones (the src digest of the committed table)"""
    import gen_donor2_monsters as G
    from datspr import Dat, Spr
    if key not in G.KEYS:
        raise ValueError('%s is not a key of gen_donor2_monsters.MONSTERS' % key)
    row = {r['key']: r for r in G.rows()}[key]
    did = dict((k, d) for k, d, _m in G.MONSTERS)[key]
    r, placed = G.measure(Dat(dat_path), Spr(spr_path), key, did, int(row['new']))
    if r['src'] != row['src']:
        raise ValueError('%s: the donor files give src %s, the committed table says %s' % (key, r['src'], row['src']))
    return placed


def donor2_frame(placed, s):
    a = placed[(s['group'], DIRS.index(s['dir']))][s['phase']]
    return np.ascontiguousarray(a, np.uint8)


def frame_sha(a):
    return sha256_bytes(np.ascontiguousarray(a, np.uint8).tobytes() + repr(a.shape).encode())


def _donor_cache(lay, donor):
    out = {}
    for s in lay.get('sources') or []:
        if DONOR2 in s and s[DONOR2] not in out:
            out[s[DONOR2]] = donor2_placed(s[DONOR2], *donor)
    return out


def rebuilt(lay, repo=REPO, donor=None):
    """the sheet (RGB) as `ref` makes it from the HEAD bytes of the recorded sources (a donor2 frame: from the donor files) and the
    recorded layout, None when a source cannot be read"""
    frames = []
    try:
        cache = _donor_cache(lay, donor) if donor else {}
    except (ValueError, KeyError, OSError, SystemExit):
        return None
    for s in lay['sources']:
        if DONOR2 in s:
            if s[DONOR2] not in cache:
                return None
            frames.append(donor2_frame(cache[s[DONOR2]], s))
            continue
        b = head_bytes(s['path'], repo)
        if b is None:
            return None
        a = np.array(Image.open(io.BytesIO(b)).convert('RGBA'))
        if s.get('crop'):
            x, y, w, h = s['crop']
            if x < 0 or y < 0 or x + w > a.shape[1] or y + h > a.shape[0]:
                return None
            a = a[y:y + h, x:x + w]
        frames.append(a)
    try:
        return upscale(ref_sheet(frames, lay))
    except (ValueError, IndexError, KeyError):
        return None


def provenance_problems(ref_path, repo=REPO, own=OWN_ART, donor=None):
    """why the sheet may not go to the model ([] when every frame is our committed art or an O1062 donor frame; donor: the
    (dat, spr) the donor frames are built again from)"""
    lay_path = os.path.splitext(ref_path)[0] + '.json'
    if not os.path.exists(lay_path):
        return ['%s has no %s beside it (make the sheet with `ref`)' % (ref_path, os.path.basename(lay_path))]
    with open(lay_path) as f:
        lay = json.load(f)
    out = []
    if lay.get('sent_sha256') != sha256_file(ref_path):
        out.append('%s is not the sheet `ref` wrote (sha256 differs from %s)' % (ref_path, os.path.basename(lay_path)))
    src = lay.get('sources') or []
    if not src:
        out.append('%s names no source frames' % os.path.basename(lay_path))
    cache = {}
    if any(DONOR2 in s for s in src):
        if not donor:
            out.append('%s has donor2 frames: give the donor files (--donor-dat, --donor-spr)' % os.path.basename(lay_path))
        else:
            try:
                cache = _donor_cache(lay, donor)
            except (ValueError, OSError, SystemExit) as e:
                out.append('donor2: %s' % e)
    for s in src:
        if DONOR2 in s:
            k = s[DONOR2]
            if k in cache:
                try:
                    ok = frame_sha(donor2_frame(cache[k], s)) == s.get('sha256')
                except (KeyError, IndexError, ValueError):
                    ok = False
                if not ok:
                    out.append('%s %s %s %s: not the frame gen_donor2_monsters builds' % (k, s.get('group'), s.get('dir'), s.get('phase')))
            continue
        rel = clean_path(s.get('path') or '')
        if rel is None:
            out.append('%r: not a clean repository path (absolute, .., or a backslash)' % s.get('path'))
            continue
        if not any(rel.startswith(d) for d in own):
            out.append('%s: not our own art (only %s go to a generator)' % (rel, ', '.join(d.rstrip('/').split('art_import/', 1)[-1] for d in own)))
            continue
        head = head_bytes(rel, repo)
        if head is None:
            out.append('%s: not committed (git does not track it at HEAD)' % rel)
            continue
        disk = os.path.join(repo, rel)
        if sha256_bytes(head) != s.get('sha256') or not os.path.exists(disk) or sha256_file(disk) != s.get('sha256'):
            out.append('%s: differs from HEAD or from the recorded sha256' % rel)
    if not out:
        want = rebuilt(lay, repo, donor)
        got = np.array(Image.open(ref_path).convert('RGB'))
        if want is None or want.shape != got.shape or not np.array_equal(want, got):
            out.append('%s is not the sheet its sources make (built again from HEAD with the recorded layout)' % ref_path)
    return out


def log_request(log, model, ref_sha, prompt, srcs, when=None):
    """a row of the request log (written with its header when new)"""
    new = not os.path.exists(log)
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True)
    with open(log, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        if new:
            w.writerow(LOG_HEADER)
        w.writerow([when or datetime.date.today().isoformat(), model, ref_sha, sha256_bytes(prompt.encode('utf-8')),
                    ' '.join(_src_text(s) for s in srcs), prompt])


def _src_text(s):
    if DONOR2 in s:
        return '%s:%s/%s/%s/%s' % (DONOR2, s[DONOR2], s['group'], s['dir'], s['phase'])
    return s['path'] + ('@' + ','.join(map(str, s['crop'])) if s.get('crop') else '')


# ------------------------------------------------------------------------------------------------------- the reference
def union_box(frames, margin=0):
    """(x0, y0, x1, y1) of every opaque pixel of the frames, grown by margin and kept on the canvas"""
    h, w = frames[0].shape[:2]
    m = np.zeros((h, w), bool)
    for a in frames:
        m |= a[..., 3] > 0
    ys, xs = np.nonzero(m)
    if not len(xs):
        raise ValueError('the frames are empty')
    return (max(0, int(xs.min()) - margin), max(0, int(ys.min()) - margin),
            min(w, int(xs.max()) + 1 + margin), min(h, int(ys.max()) + 1 + margin))


def layout(frames, grid=GRID, cell=CELL, tight=False, margin=2, dirs=None):
    """the sheet's layout (REF.json): grid, cell, the source canvas, the crop box (x0, y0) of the cells in the canvas, the
    direction and the feet point of each frame. A row of the grid is a direction unless dirs says otherwise."""
    if len(frames) > grid * grid:
        raise ValueError('%d frames do not fit a %d x %d grid' % (len(frames), grid, grid))
    h, w = frames[0].shape[:2]
    if any(a.shape[:2] != (h, w) for a in frames):
        raise ValueError('the frames must share one canvas')
    if tight:
        x0, y0, x1, y1 = union_box(frames, margin)
        side = max(x1 - x0, y1 - y0)
        x0 = max(0, min(w - side, x0 - (side - (x1 - x0)) // 2)) if side <= w else 0
        y0 = max(0, min(h - side, y1 - side)) if side <= h else 0
        cell = side
    else:
        if cell < max(w, h):
            raise ValueError('a %d px cell is smaller than the %d x %d canvas' % (cell, w, h))
        x0, y0 = -((cell - w) // 2), -(cell - h)       # the canvas centred, its foot on the cell's foot
    dirs = dirs or [DIRS[i // grid % 4] for i in range(len(frames))]
    feet = [list(OL.feet_point(a)) if (a[..., 3] > 0).any() else None for a in frames]
    return dict(grid=grid, cell=int(cell), canvas=[w, h], box=[int(x0), int(y0)], dirs=list(dirs), feet=feet)


def crop(a, x0, y0, cell):
    """the cell x cell window of a at (x0, y0); outside the canvas is clear"""
    h, w = a.shape[:2]
    out = np.zeros((cell, cell, 4), np.uint8)
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(w, x0 + cell), min(h, y0 + cell)
    if sx1 > sx0 and sy1 > sy0:
        out[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = a[sy0:sy1, sx0:sx1]
    return out


def ref_sheet(frames, lay):
    """the reference sheet at one px per art px: the cells on flat magenta, alpha cut at 128"""
    g, c = lay['grid'], lay['cell']
    x0, y0 = lay['box']
    out = np.zeros((g * c, g * c, 3), np.uint8)
    out[:] = KEY
    for i, a in enumerate(frames):
        cut = crop(a, x0, y0, c)
        r, q = divmod(i, g)
        on = cut[..., 3] >= 128
        out[r * c:(r + 1) * c, q * c:(q + 1) * c][on] = cut[..., :3][on]
    return out


def upscale(rgb, size=MODEL_PX):
    """the sheet scaled up by the largest whole factor that fits size (nearest): the model sees square blocks"""
    f = max(1, size // max(rgb.shape[:2]))
    return np.repeat(np.repeat(rgb, f, 0), f, 1)


# ------------------------------------------------------------------------------------------------------------- request
def request_body(prompt, png=None):
    """the generateContent body: the prompt and the sheet (PNG bytes; None: words alone) as inline data, an image back, 1:1 at 2K"""
    sheet = [{'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(png).decode('ascii')}}] if png is not None else []
    return {'contents': [{'parts': [{'text': prompt}] + sheet}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '1:1', 'imageSize': '2K'}}}


def answer_image(resp):
    """the bytes of the first picture of a generateContent answer, None when it holds none"""
    for cand in resp.get('candidates') or []:
        for part in (cand.get('content') or {}).get('parts') or []:
            data = part.get('inlineData') or part.get('inline_data')
            if data and data.get('data'):
                return base64.b64decode(data['data'])
    return None


def send(ref_png, prompt, model=MODEL, timeout=300, opener=None):
    """posts the request (the key from the environment) and returns the picture bytes; opener stands in for urlopen in tests"""
    import urllib.request
    key = os.environ.get(KEY_ENV)
    if not key:
        raise SystemExit('%s is not set: the key is a credential of the environment' % KEY_ENV)
    req = urllib.request.Request(API % model, data=json.dumps(request_body(prompt, ref_png)).encode('utf-8'),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as f:
        resp = json.load(f)
    png = answer_image(resp)
    if png is None:
        raise SystemExit('the answer holds no picture: %s' % json.dumps(resp)[:600])
    return png


def send_ref(ref_path, prompt, model=MODEL, log=LOG, repo=REPO, opener=None, donor=None):
    """the guarded request: the provenance of the sheet first (SystemExit with the problems), then the request and its log row"""
    bad = provenance_problems(ref_path, repo, donor=donor)
    if bad:
        raise SystemExit('refused, only our committed art goes to the model:\n  ' + '\n  '.join(bad))
    with open(ref_path, 'rb') as f:
        png = f.read()
    with open(os.path.splitext(ref_path)[0] + '.json') as f:
        srcs = json.load(f)['sources']
    out = send(png, prompt, model, opener=opener)
    log_request(log, model, sha256_bytes(png), prompt, srcs)
    return out


def send_words(prompt, model=MODEL, log=LOG, opener=None):
    """a request of our own words alone: no picture leaves the machine; its log row has no sheet and says `words only`"""
    out = send(None, prompt, model, opener=opener)
    log_request(log, model, '', prompt, [dict(path='words only')])
    return out


def write_ref(out, specs, grid=GRID, cell=CELL, tight=False, margin=2, repo=REPO, per_dir=None, one_dir=None):
    """OUT.png (the sheet as sent) and OUT.json (the layout, the sources, the sent size and sha256); returns the layout.
    per_dir N: the frames come in runs of N a direction (north, east, south, west), not a grid row each; one_dir D: every
    frame faces D (a sheet of one direction: its frames and a row of style anchors)"""
    frames = [load_frame(s) for s in specs]
    dirs = [DIRS[i // per_dir % 4] for i in range(len(frames))] if per_dir else None
    if one_dir:
        if one_dir not in DIRS:
            raise ValueError('--dir is one of %s' % ', '.join(DIRS))
        dirs = [one_dir] * len(frames)
    lay = layout(frames, grid, cell, tight, margin, dirs)
    big = upscale(ref_sheet(frames, lay))
    Image.fromarray(big).save(out)
    lay.update(sources=sources(specs, repo), sent=int(big.shape[0]), sent_sha256=sha256_file(out))
    with open(os.path.splitext(out)[0] + '.json', 'w') as f:
        json.dump(lay, f, indent=1)
    return lay



def donor2_picks(group='walk', phases=(0, 2, 4, 6), dirs=DIRS):
    return [(group, d, ph) for d in dirs for ph in phases]


def write_ref_donor2(out, key, donor, picks=None, grid=GRID, cell=CELL, tight=False, margin=2, one_dir=None):
    """the reference sheet of an O1062 outfit (donor: the donor dat and spr): picks [(group, direction, phase)], by default the
    walk's phases 0, 2, 4, 6 a direction, north, east, south, west. REF.json records each frame as donor2 / group / dir / phase /
    sha256 of its pixels"""
    placed = donor2_placed(key, *donor)
    picks = picks or donor2_picks(dirs=(one_dir,) if one_dir else DIRS)
    frames, srcs = [], []
    for g, d, ph in picks:
        a = donor2_frame(placed, dict(group=g, dir=d, phase=ph))
        frames.append(a)
        srcs.append({DONOR2: key, 'group': g, 'dir': d, 'phase': ph, 'sha256': frame_sha(a)})
    lay = layout(frames, grid, cell, tight, margin, [d for _g, d, _p in picks])
    big = upscale(ref_sheet(frames, lay))
    Image.fromarray(big).save(out)
    lay.update(sources=srcs, sent=int(big.shape[0]), sent_sha256=sha256_file(out))
    with open(os.path.splitext(out)[0] + '.json', 'w') as f:
        json.dump(lay, f, indent=1)
    return lay


# ----------------------------------------------------------------------------------------------------------------- cut
def block_of(size, grid=GRID, cell=CELL):
    return size / float(grid * cell)


def edge_counts(rgb):
    """(per column, per row) count of colour edges between a pixel and the next"""
    g = rgb[..., :3].astype(int)
    ex = (np.abs(np.diff(g, axis=1)).sum(-1) > EDGE).sum(0)
    ey = (np.abs(np.diff(g, axis=0)).sum(-1) > EDGE).sum(1)
    return ex, ey


def best_phase(e, block, n):
    """the phase (0 to block) whose n - 1 inner block edges meet most of the edges e; ties to the smaller phase"""
    ph = np.arange(int(round(block / PHASE_STEP))) * PHASE_STEP
    xs = np.floor(ph[:, None] + block * np.arange(1, n) + 0.5).astype(int) - 1
    e0 = np.append(e, 0)                            # an edge outside the picture counts nothing
    sc = e0[np.where((xs >= 0) & (xs < len(e)), xs, len(e))].sum(1)
    return float(ph[sc.argmax()])


def find_phase(rgb, block, n):
    """(phase x, phase y) of a grid of n x n blocks of a fixed size"""
    ex, ey = edge_counts(rgb)
    return best_phase(ex, block, n), best_phase(ey, block, n)


def _core_index(n, block, ph, size, k):
    """(n, k) pixel indices of the middle of each block (repeated to k when fewer)"""
    out = np.zeros((n, k), int)
    for i in range(n):
        lo = int(np.ceil(ph + (i + CORE) * block - 0.5))
        hi = int(np.floor(ph + (i + 1 - CORE) * block - 0.5))
        if hi < lo:
            lo = hi = int(np.floor(ph + (i + 0.5) * block))
        idx = np.arange(lo, hi + 1)
        out[i] = np.resize(idx, k)
    return out.clip(0, size - 1)


def sample(rgb, block, phase, n):
    """n x n RGBA: each block's sample, the channel median of its middle pixels that are not the key; clear when the key is
    half of them or more"""
    k = max(1, int(np.ceil(block * (1 - 2 * CORE))) + 1)
    ix = _core_index(n, block, phase[0], rgb.shape[1], k)
    iy = _core_index(n, block, phase[1], rgb.shape[0], k)
    px = rgb[..., :3][iy[:, None, :, None], ix[None, :, None, :]].reshape(n, n, k * k, 3)
    key = CL.key_mask(px)
    out = np.zeros((n, n, 4), np.uint8)
    on = key.mean(-1) < 0.5
    v = np.where(key[..., None], np.nan, px.astype(float))
    with np.errstate(all='ignore'):
        med = np.nanmedian(v[on], 1)
    out[on, :3] = np.floor(med + 0.5).clip(0, 255).astype(np.uint8)
    out[on, 3] = 255
    return out


def to_palette(a, rgb_c, lab_c):
    """every opaque pixel to its nearest palette colour in Lab"""
    out = a.copy()
    on = out[..., 3] > 0
    if on.any():
        out[on, :3] = np.asarray(rgb_c, np.uint8)[PG._nearest(PG.to_lab(out[on][:, :3]), np.asarray(lab_c, float))]
    out[~on] = 0
    return out


def keep_highlights(px, rgb_c, lab_c, colours=COLOURS, far=FAR_DE, least=FAR_PX):
    """(rgb, Lab) with the highlights put back: while FAR_PX or more pixels lie over FAR_DE (Lab) from every colour, the group
    around the farthest one gets a colour of its own (its mean) and the two nearest other colours merge, weighted by their
    pixels, so the count stays at `colours`. reduce_colours alone lets a small light (a flame's core, an eye) fall into the
    accent beside it."""
    lab = PG.to_lab(px)
    rgb_c, lab_c = np.asarray(rgb_c, float), np.asarray(lab_c, float)
    fixed = []
    for _ in range(colours):
        d = np.sqrt(((lab - lab_c[PG._nearest(lab, lab_c)]) ** 2).sum(-1))
        out = d > far
        if out.sum() < least:
            break
        seed = lab[out][int(d[out].argmax())]
        grp = out & (np.sqrt(((lab - seed) ** 2).sum(-1)) < far)
        if grp.sum() < least:
            break
        rgb_c = np.vstack([rgb_c, px[grp].astype(float).mean(0)])
        lab_c = np.vstack([lab_c, lab[grp].mean(0)])
        fixed.append(len(lab_c) - 1)
        if len(lab_c) > colours:
            n = np.bincount(PG._nearest(lab, lab_c), minlength=len(lab_c)).astype(float)
            dd = ((lab_c[:, None, :] - lab_c[None, :, :]) ** 2).sum(-1)
            dd[np.diag_indices(len(dd))] = np.inf
            dd[fixed, :] = np.inf
            dd[:, fixed] = np.inf
            i, j = np.unravel_index(int(dd.argmin()), dd.shape)
            i, j = min(i, j), max(i, j)
            t = max(1.0, n[i] + n[j])
            lab_c[i] = (n[i] * lab_c[i] + n[j] * lab_c[j]) / t
            rgb_c[i] = (n[i] * rgb_c[i] + n[j] * rgb_c[j]) / t
            keep = np.arange(len(lab_c)) != j
            lab_c, rgb_c = lab_c[keep], rgb_c[keep]
            fixed = [k - (k > j) for k in fixed]
    return np.floor(rgb_c + 0.5).clip(0, 255).astype(int), lab_c


def reduce_sheet(a, colours=COLOURS):
    """(sheet, palette rgb, palette Lab): the key's rim out, then the whole sheet to at most `colours` colours (highlights kept)"""
    b = PG.drop_rim_backdrop(a, KEY)
    on = b[..., 3] > 0
    px = b[on][:, :3]
    rgb_c, lab_c = PG.reduce_colours(px, colours)
    rgb_c, lab_c = keep_highlights(px, rgb_c, lab_c, colours)
    return to_palette(b, rgb_c, lab_c), rgb_c, lab_c


def art_pass(a, rgb_c, lab_c):
    """alpha 0 / 255, specks, pinholes, lone colours; the filled pixels back on the palette"""
    b = a.copy()
    b[..., 3] = np.where(b[..., 3] >= 128, 255, 0)
    b[b[..., 3] == 0] = 0
    if not b[..., 3].any():
        return b
    b = FM.despeck(b)
    b = CL.fill_pinholes(b)
    b = CL.merge_lone(b)
    return to_palette(b, rgb_c, lab_c)


def place(cell_a, lay):
    """a cut cell back on the source canvas at the crop box"""
    w, h = lay['canvas']
    x0, y0 = lay['box']
    c = lay['cell']
    out = np.zeros((h, w, 4), np.uint8)
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(w, x0 + c), min(h, y0 + c)
    out[sy0:sy1, sx0:sx1] = cell_a[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
    return out


def align(frames, lay):
    """each direction's frames moved by one whole pixel shift: their median feet point onto the source's median"""
    out = list(frames)
    for d in sorted(set(lay['dirs'])):
        idx = [i for i, dd in enumerate(lay['dirs']) if dd == d and i < len(frames)]
        src = [lay['feet'][i] for i in idx if lay['feet'][i]]
        got = [OL.feet_point(frames[i]) for i in idx if frames[i][..., 3].any()]
        if not src or not got:
            continue
        dx = int(np.floor(np.median([p[0] for p in src]) - np.median([p[0] for p in got]) + 0.5))
        dy = int(np.floor(np.median([p[1] for p in src]) - np.median([p[1] for p in got]) + 0.5))
        for i in idx:
            try:
                out[i] = OL.moved(frames[i], dx, dy)
            except OL.LostPixel:
                pass
    return out


def default_layout(size_frames=16, grid=GRID, cell=CELL):
    return dict(grid=grid, cell=cell, canvas=[cell, cell], box=[0, 0],
                dirs=[DIRS[i // grid % 4] for i in range(size_frames)], feet=[None] * size_frames)


def cut(model_rgb, lay, block=None, colours=COLOURS):
    """(frames on the source canvas, facts) of a model picture"""
    g, c = lay['grid'], lay['cell']
    n = g * c
    rgb = np.asarray(model_rgb)[..., :3]
    if rgb.shape[0] != rgb.shape[1]:
        raise ValueError('the answer is %d x %d, not square: the grid is lost' % (rgb.shape[1], rgb.shape[0]))
    b = block or block_of(rgb.shape[1], g, c)
    ph = find_phase(rgb, b, n)
    raw = sample(rgb, b, ph, n)
    sheet, rgb_c, lab_c = reduce_sheet(raw, colours)
    frames = []
    for i in range(len(lay['dirs'])):
        r, q = divmod(i, g)
        frames.append(place(art_pass(sheet[r * c:(r + 1) * c, q * c:(q + 1) * c], rgb_c, lab_c), lay))
    frames = align(frames, lay)
    facts = dict(block=round(b, 4), phase=[round(ph[0], 2), round(ph[1], 2)], raw_colours=colour_count(raw),
                 colours=colour_count(np.concatenate([f.reshape(-1, 4) for f in frames])[None]))
    return frames, facts


def colour_count(a):
    a = np.asarray(a)
    on = a[..., 3] > 0
    return int(len(np.unique(a[on][:, :3], axis=0))) if on.any() else 0


def write_frames(frames, lay, out_dir):
    """OUT_DIR/DIRECTION/frame_NNN.png and sheet.png (rows by direction)"""
    seen = {}
    for a, d in zip(frames, lay['dirs']):
        k = seen.get(d, 0)
        seen[d] = k + 1
        save(a, os.path.join(out_dir, d, 'frame_%03d.png' % k))
    save(strip_sheet(read_frames(out_dir)), os.path.join(out_dir, 'sheet.png'))


def read_frames(path):
    """{direction: [frames]} of a cut folder"""
    out = {}
    for d in DIRS:
        p = os.path.join(path, d)
        if os.path.isdir(p):
            out[d] = [load(os.path.join(p, f)) for f in sorted(os.listdir(p)) if f.endswith('.png')]
    return out


def strip_sheet(by_dir):
    rows = [np.concatenate(by_dir[d], 1) for d in DIRS if by_dir.get(d)]
    w = max(r.shape[1] for r in rows)
    return np.concatenate([np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows], 0)


# --------------------------------------------------------------------------------------------------------------- check
def parse_range(text):
    """'LO-HI' -> (lo, hi): hue degrees (a hue range may wrap through 0) or shares of the figure's height"""
    lo, hi = text.split('-')
    return float(lo), float(hi)


def accent_px(a, hue, sat=ACCENT_SAT, span=(0.0, 1.0)):
    """opaque pixels of a whose hue lies in the range and whose saturation is over sat, in the span of the figure's height (0 its
    top, 1 its feet: 0.45-1 is a lantern at the hip, not the trim of the hood)"""
    lo, hi = hue
    n = 0
    on = a[..., 3] > 0
    ys = np.nonzero(on.any(1))[0]
    if not len(ys):
        return 0
    top, h = int(ys.min()), int(ys.max() - ys.min() + 1)
    band = np.zeros_like(on)
    band[top + int(np.floor(span[0] * h)):top + int(np.ceil(span[1] * h))] = True
    on &= band
    for r, g, b in a[on][:, :3]:
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        deg = h * 360
        inside = lo <= deg <= hi if lo <= hi else (deg >= lo or deg <= hi)
        n += bool(inside and s > sat and v > 0.2)
    return n


def report(by_dir, kind='outfit_3', hue=None, least=ACCENT_PX, allow=3, band=OL.LEAN, span=(0.0, 1.0)):
    """(lines, ok): craft bar per direction, lean, colours, the accent in every frame"""
    bar = CC.load_bar()
    lines, ok = [], True
    for d in DIRS:
        fr = by_dir.get(d)
        if not fr:
            lines.append('FAIL  %s: no frames' % d)
            ok = False
            continue
        res = CC.measure(fr, kind)
        rows = CC.check(res, kind, bar)
        off = [r for r in rows if not r[4]]
        good = len(off) <= allow
        ok &= good
        lines.append('%s  craft %s %s: %d of %d rows off %s' % ('PASS' if good else 'FAIL', kind, d, len(off), len(rows),
                                                               ' '.join('%s=%g' % (r[0], r[1]) for r in off)))
    ln = {d: OL.lean(by_dir[d][0]) if by_dir.get(d) else None for d in DIRS}
    lean_ok = any(ln[d] is not None and band[0] <= ln[d] <= band[1] for d in ('south', 'east'))
    ok &= lean_ok
    lines.append('%s  lean %s px (band %g to %g in south or east)' % (
        'PASS' if lean_ok else 'FAIL', ' / '.join('%s %s' % (d, '-' if ln[d] is None else '%.1f' % ln[d]) for d in DIRS), *band))
    allf = [a for d in DIRS for a in by_dir.get(d, [])]
    lines.append('INFO  colours %d, figure height %s px' % (
        colour_count(np.concatenate([a.reshape(-1, 4) for a in allf])[None]),
        '/'.join(str(height(by_dir[d][0])) for d in DIRS if by_dir.get(d))))
    if hue:
        counts = {d: [accent_px(a, hue, span=span) for a in by_dir.get(d, [])] for d in DIRS}
        good = all(c >= least for v in counts.values() for c in v)
        ok &= good
        lines.append('%s  accent %g-%g in rows %g-%g of every frame (at least %d px): %s' % (
            'PASS' if good else 'FAIL', hue[0], hue[1], span[0], span[1], least,
            ' '.join('%s %s' % (d, ','.join(map(str, counts[d]))) for d in DIRS)))
    return lines, ok


EYE_ROWS = 0.35                     # the head: the top share of the figure's height
EYE_SAT, EYE_V = 0.5, 0.5           # an eye pixel is a saturated, bright pixel of the eye hue in the head
EYE_TOP = 60                        # of those, the brightest (from this percentile up): the eyes, not the hood's rim line
FACE_SIDE = 0.15                    # west's eyes at least this share of the head's width left of east's
WEST_LEFT = -0.10                   # and left of the head's middle (a west that looks at the viewer has them in the middle)
NORTH_SHARE = 0.5                   # north (the back) shows at most this share of the face side's eye pixels
WEST_SHARE = 0.5                    # west (the back from its side) as well; what it shows sits at the left edge
EYES_LEAST = 2.0                    # east and south show at least this many eye pixels a frame (mean)


def eyes(a, hue):
    """(eye pixels, their x offset from the middle of the head on their rows, in head widths: < 0 left, > 0 right) of one
    frame; (0, None) when the head holds none"""
    on = a[..., 3] > 0
    ys = np.nonzero(on.any(1))[0]
    if not len(ys):
        return 0, None
    top, h = int(ys.min()), int(ys.max() - ys.min() + 1)
    head = np.zeros_like(on)
    head[top:top + max(2, int(h * EYE_ROWS))] = True
    head &= on
    rgb = a[..., :3].astype(float) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn + 1e-9
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    deg = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    lo, hi = hue
    inside = (deg >= lo) & (deg <= hi) if lo <= hi else (deg >= lo) | (deg <= hi)
    acc = head & inside & (d / np.maximum(mx, 1e-6) > EYE_SAT) & (mx > EYE_V)
    if not acc.any():
        return 0, None
    e = acc & (mx >= np.percentile(mx[acc], EYE_TOP))
    ey, ex = np.nonzero(e)
    rows = range(int(ey.min()), int(ey.max()) + 1)
    left = min(int(np.nonzero(on[y])[0].min()) for y in rows if on[y].any())
    right = max(int(np.nonzero(on[y])[0].max()) for y in rows if on[y].any())
    return int(e.sum()), float((ex.mean() - (left + right) / 2.0) / max(1, right - left))


def facing(by_dir, hue):
    """(lines, ok): every direction looks its own way, by the eyes (hue: the eye colour only). The game's camera sits to the
    south-east and every direction leans up and to the left, so the face shows in east and south only: north is the back
    and west is the back seen from its side, as on our approved looks (drive_redraw, banana_monsters, class_redraw; owner
    2026-12-20). North and west show at most NORTH_SHARE / WEST_SHARE of the eye pixels of the face side (the larger of east
    and south); an eye west still shows sits at the left edge of the head (WEST_LEFT), never where east has its eyes."""
    got = {}
    for dd in DIRS:
        r = [eyes(a, hue) for a in by_dir.get(dd, [])]
        offs = [o for _, o in r if o is not None]
        got[dd] = (float(np.mean([n for n, _ in r])) if r else 0.0, float(np.median(offs)) if offs else None)
    lines, ok = [], True
    show = all(got[dd][0] >= EYES_LEAST for dd in ('east', 'south'))
    ok &= show
    lines.append('%s  eyes %g-%g seen in east and south (at least %g px a frame): %s' % (
        'PASS' if show else 'FAIL', hue[0], hue[1], EYES_LEAST, ' '.join('%s %.1f' % (dd, got[dd][0]) for dd in DIRS)))
    face = max(got['east'][0], got['south'][0])
    back = face > 0 and got['north'][0] <= NORTH_SHARE * face
    ok &= back
    lines.append('%s  north is the back: %.1f eye px against the face side %.1f (at most %g of it)' % (
        'PASS' if back else 'FAIL', got['north'][0], face, NORTH_SHARE))
    w_n, w, e = got['west'][0], got['west'][1], got['east'][1]
    side = face > 0 and w_n <= WEST_SHARE * face and (w_n < EYES_LEAST or (
        w is not None and w <= WEST_LEFT and (e is None or w - e <= -FACE_SIDE)))
    ok &= side
    lines.append('%s  west is the back from its side: %.1f eye px against %.1f (at most %g of it), eyes at %s head widths '
                 '(at most %+g, east at %s)' % (
                     'PASS' if side else 'FAIL', w_n, face, WEST_SHARE, '-' if w is None else '%+.2f' % w, WEST_LEFT,
                     '-' if e is None else '%+.2f' % e))
    return lines, ok


FACING = os.path.join(HERE, 'art_import', 'facing.csv')
FACING_HEADER = ['dir', 'eyes', 'open']


def facing_table(path=FACING, repo=REPO):
    """(lines, ok): the facing rule on every row of art_import/facing.csv (dir: a folder of DIRECTION/frame_NNN.png in the
    repository; eyes: LO-HI; open: empty, or why the row may fail for now). A row without `open` must pass; an open row that
    passes is stale and fails too, so the list only shrinks."""
    lines, ok = [], True
    with open(path, newline='') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        where = os.path.join(repo, r['dir'])
        if not os.path.isdir(where):
            lines.append('FAIL  %s: no such folder' % r['dir'])
            ok = False
            continue
        more, good = facing(read_frames(where), parse_range(r['eyes']))
        opened = bool((r.get('open') or '').strip())
        if opened and good:
            lines.append('FAIL  %s passes now: clear its `open` (%s)' % (r['dir'], r['open']))
            ok = False
        elif not opened and not good:
            lines.append('FAIL  %s: %s' % (r['dir'], ' | '.join(x for x in more if x.startswith('FAIL'))))
            ok = False
        else:
            lines.append('%s  %s%s' % ('OPEN' if opened else 'PASS', r['dir'], ' (%s)' % r['open'] if opened else ''))
    return lines, ok


def height(a):
    ys = np.nonzero(a[..., 3].any(1))[0]
    return int(ys.max() - ys.min() + 1) if len(ys) else 0


# ---------------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('ref')
    p.add_argument('out')
    p.add_argument('frames', nargs='+')
    p.add_argument('--grid', type=int, default=GRID)
    p.add_argument('--cell', type=int, default=CELL)
    p.add_argument('--tight', action='store_true')
    p.add_argument('--margin', type=int, default=2)
    p.add_argument('--per-dir', type=int, default=None, help='frames a direction, in runs (default: a grid row each)')
    p.add_argument('--dir', default=None, help='every frame faces this direction')
    p = sub.add_parser('ref-donor2')
    p.add_argument('out')
    p.add_argument('key')
    p.add_argument('--donor-dat', required=True)
    p.add_argument('--donor-spr', required=True)
    p.add_argument('--group', default='walk', choices=('walk', 'idle'))
    p.add_argument('--phases', default='0,2,4,6')
    p.add_argument('--grid', type=int, default=GRID)
    p.add_argument('--cell', type=int, default=CELL)
    p.add_argument('--tight', action='store_true')
    p.add_argument('--margin', type=int, default=2)
    p.add_argument('--dir', default=None, help='a sheet of this direction only')
    p = sub.add_parser('send')
    p.add_argument('--donor-dat')
    p.add_argument('--donor-spr')
    p.add_argument('ref')
    p.add_argument('prompt')
    p.add_argument('out')
    p.add_argument('--model', default=MODEL)
    p.add_argument('--log', default=LOG)
    p = sub.add_parser('cut')
    p.add_argument('model')
    p.add_argument('out_dir')
    p.add_argument('--layout')
    p.add_argument('--block', type=float)
    p.add_argument('--colours', type=int, default=COLOURS)
    p = sub.add_parser('check')
    p.add_argument('dir')
    p.add_argument('--kind', default='outfit_3', choices=CC.KINDS)
    p.add_argument('--accent')
    p.add_argument('--accent-px', type=int, default=ACCENT_PX)
    p.add_argument('--accent-rows', default='0-1')
    p.add_argument('--eyes', help='LO-HI: the hue of the eyes only; checks that each direction looks its own way')
    p = sub.add_parser('facing-table')
    p.add_argument('--table', default=FACING)
    a = ap.parse_args(argv)
    if a.cmd == 'ref':
        lay = write_ref(a.out, a.frames, a.grid, a.cell, a.tight, a.margin, per_dir=a.per_dir, one_dir=a.dir)
        print('ref %s: %d frames, cell %d px, sheet %d px, sent at %d px' % (a.out, len(a.frames), lay['cell'],
                                                                         lay['grid'] * lay['cell'], lay['sent']))
        bad = provenance_problems(a.out)
        if bad:
            print('note: `send` will refuse this sheet:\n  ' + '\n  '.join(bad))
        return 0
    if a.cmd == 'ref-donor2':
        donor = (a.donor_dat, a.donor_spr)
        ph = tuple(int(v) for v in a.phases.split(','))
        picks = donor2_picks(a.group, ph, (a.dir,) if a.dir else DIRS)
        lay = write_ref_donor2(a.out, a.key, donor, picks, a.grid, a.cell, a.tight, a.margin)
        print('ref %s: %s, %d frames, cell %d px, sent at %d px' % (a.out, a.key, len(picks), lay['cell'], lay['sent']))
        bad = provenance_problems(a.out, donor=donor)
        if bad:
            print('note: `send` will refuse this sheet:\n  ' + '\n  '.join(bad))
        return 0
    if a.cmd == 'send':
        with open(a.prompt, encoding='utf-8') as f:
            prompt = f.read().strip()
        donor = (a.donor_dat, a.donor_spr) if a.donor_dat and a.donor_spr else None
        png = send_ref(a.ref, prompt, a.model, a.log, donor=donor)
        with open(a.out, 'wb') as f:
            f.write(png)
        print('saved %s (%d bytes)' % (a.out, len(png)))
        return 0
    if a.cmd == 'cut':
        lay = default_layout()
        if a.layout:
            with open(a.layout) as f:
                lay = json.load(f)
        frames, facts = cut(load(a.model), lay, a.block, a.colours)
        write_frames(frames, lay, a.out_dir)
        with open(os.path.join(a.out_dir, 'cut.json'), 'w') as f:
            json.dump(facts, f, indent=1)
        print('cut %s: %s' % (a.out_dir, json.dumps(facts)))
        return 0
    if a.cmd == 'facing-table':
        lines, ok = facing_table(a.table)
        print('\n'.join(lines))
        return 0 if ok else 1
    by_dir = read_frames(a.dir)
    lines, ok = report(by_dir, a.kind, parse_range(a.accent) if a.accent else None, a.accent_px,
                       span=parse_range(a.accent_rows))
    if a.eyes:
        more, good = facing(by_dir, parse_range(a.eyes))
        lines += more
        ok &= good
    print('\n'.join(lines))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
