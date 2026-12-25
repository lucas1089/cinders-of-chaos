#!/usr/bin/env python3
"""python3 -I client/tools/sprites/gemini_redraw_test.py : the Gemini redraw pipeline (CLAUDE.md "Redraws with Gemini") on synthetic
pictures, no service. The fixed block (3.2 px for 4 x 4 cells of 160 px in 2048) and its phase found on a non-integer upscale, the
16 frames back pixel for pixel (a 3.0 block, what the free search found, slides them off), the key and its pink fringe out, the
40 colour palette on a noisy answer (a small far accent kept), the art pass (alpha 0 / 255, a speck dropped, a pinhole filled), the
tight reference of a player size figure and its round trip to the source canvas and feet, the request body and the answer
parser, the key only from the environment, the accent and lean report, the provenance guard of `send` on a scratch git repository
(our committed art goes, with its log row; a sheet without REF.json, a changed sheet, a file outside git, a changed file and a
purchased pack are refused before any request), a non-square answer refused. Needs numpy and Pillow (the fx venv)."""
import base64
import contextlib
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gemini_redraw as G  # noqa: E402

N = [0]
COLS = [(30, 24, 44), (58, 44, 80), (96, 80, 120), (20, 30, 60), (44, 70, 110), (230, 160, 40), (250, 220, 120), (12, 10, 16)]


def ok(cond, msg):
    N[0] += 1
    if not cond:
        raise SystemExit('FAIL: ' + msg)


def figure(i, canvas=160, x=60, y=40, w=40, h=96):
    """a frame: a body of 4 x 4 patches of the palette (no lone colour), an accent patch moving with i"""
    a = np.zeros((canvas, canvas, 4), np.uint8)
    for py in range(0, h, 4):
        for px in range(0, w, 4):
            c = COLS[((py // 4) * 3 + (px // 4) + i) % 5]
            a[y + py:y + py + 4, x + px:x + px + 4, :3] = c
            a[y + py:y + py + 4, x + px:x + px + 4, 3] = 255
    a[y + h - 12:y + h - 4, x + w - 8:x + w, :3] = COLS[5]
    a[y + h - 10:y + h - 6, x + w - 6:x + w - 2, :3] = COLS[6]
    a[y + h - 1, x:x + w, :3] = COLS[7]
    return a


def sheet_of(frames, lay):
    """the cells of the frames on magenta at one px per art px (RGB)"""
    return G.ref_sheet(frames, lay)


def model_picture(rgb, block, phase, size=G.MODEL_PX):
    """a non-integer nearest upscale as the model draws it: the art px (y, x) covers [phase + y * block, phase + (y + 1) * block)"""
    idx = np.floor((np.arange(size) + 0.5 - phase) / block).astype(int)
    idx = idx.clip(0, rgb.shape[0] - 1)
    out = rgb[idx[:, None], idx[None, :]]
    return out


def test_block():
    ok(abs(G.block_of(2048) - 3.2) < 1e-9, 'the block of 4 x 4 cells of 160 px in 2048 is 3.2 px')
    ok(abs(G.block_of(2048, 4, 46) - 2048 / 184.0) < 1e-9, 'a tight cell sets its own block')


def test_cut_round_trip():
    lay = G.default_layout()
    frames = [figure(i) for i in range(16)]
    rgb = sheet_of(frames, lay)
    for ph in (0.0, 1.6):
        pic = model_picture(rgb, 3.2, ph)
        got, facts = G.cut(pic, lay)
        ok(facts['block'] == 3.2, 'the block stays fixed at 3.2')
        ok(abs(facts['phase'][0] - ph) <= 0.35 and abs(facts['phase'][1] - ph) <= 0.35, 'the phase %.1f found: %s' % (ph, facts['phase']))
        same = sum(int(np.array_equal(g, f)) for g, f in zip(got, frames))
        ok(same == 16, 'every frame back pixel for pixel at phase %.1f (%d of 16)' % (ph, same))
    wrong, _ = G.cut(model_picture(rgb, 3.2, 0.0), lay, block=3.0)
    ok(sum(int(np.array_equal(g, f)) for g, f in zip(wrong, frames)) < 4, 'a 3.0 block (the old free search) slides the frames off')


def test_key_and_fringe():
    lay = G.default_layout()
    frames = [figure(i) for i in range(16)]
    rgb = sheet_of(frames, lay)
    pic = model_picture(rgb, 3.2, 0.0).copy()
    on = (pic == np.array(G.KEY, np.uint8)).all(-1)
    edge = on & ~np.roll(on, 1, 1)          # the first key column right of the art: a pink blend
    pic[edge] = (235, 90, 225)
    got, facts = G.cut(pic, lay)
    ok(all(np.array_equal(g[..., 3] > 0, f[..., 3] > 0) for g, f in zip(got, frames)), 'magenta and its pink fringe are clear')
    ok(G.colour_count(np.concatenate([g.reshape(-1, 4) for g in got])[None]) <= len(COLS), 'no fringe colour stays')


def test_palette():
    lay = G.default_layout()
    frames = [figure(i) for i in range(16)]
    rgb = sheet_of(frames, lay).astype(int)
    rng = np.random.default_rng(7)
    pic = model_picture(rgb, 3.2, 0.0)
    noisy = (pic + rng.integers(-9, 10, pic.shape)).clip(0, 255).astype(np.uint8)
    key = (pic == np.array(G.KEY)).all(-1)
    noisy[key] = G.KEY
    got, facts = G.cut(noisy, lay)
    ok(facts['raw_colours'] > 300, 'the noisy answer has many colours (%d)' % facts['raw_colours'])
    ok(facts['colours'] <= G.COLOURS, 'the palette holds at most %d colours (%d)' % (G.COLOURS, facts['colours']))
    pal = np.unique(np.concatenate([g[g[..., 3] > 0][:, :3] for g in got]), axis=0).astype(int)
    near = np.abs(pal[:, None, :] - np.array(COLS[6])[None, None, :]).sum(-1).min()
    ok(near < 20, 'the small light accent keeps a colour of its own (%d off)' % near)


def test_art_pass():
    a = figure(0)
    a[60, 80, 3] = 0
    a[60, 80, :3] = 0                       # an enclosed pinhole
    a[5, 5] = (200, 200, 200, 255)          # a loose speck
    a[100, 70, 3] = 90                      # a soft alpha
    pal = np.array(COLS)
    out = G.art_pass(a, pal, G.PG.to_lab(pal))
    ok(set(np.unique(out[..., 3])) <= {0, 255}, 'alpha 0 or 255 only')
    ok(out[5, 5, 3] == 0, 'the speck is dropped')
    ok(out[60, 80, 3] == 255, 'the pinhole is filled')
    ok(all(tuple(c) in set(COLS) for c in out[out[..., 3] > 0][:, :3]), 'every pixel is a palette colour')


def test_tight_reference():
    frames = [figure(i, canvas=64, x=26, y=22, w=12, h=36) for i in range(16)]
    lay = G.layout(frames, tight=True, margin=2)
    ok(lay['cell'] == 40, 'the tight cell is the union box and its margin (%d)' % lay['cell'])
    ok(lay['canvas'] == [64, 64] and lay['dirs'][:4] == ['north'] * 4 and lay['dirs'][-1] == 'west', 'canvas and directions kept')
    rgb = G.ref_sheet(frames, lay)
    ok(rgb.shape == (160, 160, 3), 'a 4 x 4 sheet of 40 px cells')
    ok((rgb[0, 0] == G.KEY).all(), 'the sheet is on flat magenta')
    big = G.upscale(rgb)
    ok(big.shape[0] == 1920 and big.shape[0] % rgb.shape[0] == 0, 'sent scaled up by the largest whole factor under 2048')
    loose = G.layout(frames, cell=160)
    fig = (G.ref_sheet(frames, loose)[:160, :160] != np.array(G.KEY)).any(-1).mean()
    tight = (rgb[:40, :40] != np.array(G.KEY)).any(-1).mean()
    ok(tight > 10 * fig, 'the figure fills its tight cell (%.2f) and not the 160 px one (%.3f)' % (tight, fig))
    got, facts = G.cut(model_picture(rgb.astype(int), 2048 / 160.0, 0.0), lay)
    ok(sum(int(np.array_equal(g, f)) for g, f in zip(got, frames)) == 16, 'the tight cut lands back on the 64 px canvas')
    moved = [np.roll(f, (2, -3), (0, 1)) for f in frames]
    back = G.align(moved, lay)
    ok(all(np.array_equal(b, f) for b, f in zip(back, frames)), 'each direction back on the source feet point')


def test_request():
    body = G.request_body('words', b'\x89PNG')
    parts = body['contents'][0]['parts']
    ok(parts[0]['text'] == 'words' and base64.b64decode(parts[1]['inline_data']['data']) == b'\x89PNG', 'the prompt and the sheet')
    cfg = body['generationConfig']
    ok(cfg['responseModalities'] == ['IMAGE'] and cfg['imageConfig'] == {'aspectRatio': '1:1', 'imageSize': '2K'}, 'image, 1:1, 2K')
    resp = {'candidates': [{'content': {'parts': [{'text': 'x'}, {'inlineData': {'mimeType': 'image/png',
                                                                                'data': base64.b64encode(b'pic').decode()}}]}}]}
    ok(G.answer_image(resp) == b'pic', 'the picture of the answer')
    ok(G.answer_image({'candidates': [{'content': {'parts': [{'text': 'no'}]}}]}) is None, 'an answer without a picture')
    old = os.environ.pop(G.KEY_ENV, None)
    try:
        G.send(b'', 'x')
        ok(False, 'no key, no request')
    except SystemExit as e:
        ok(G.KEY_ENV in str(e), 'the key comes from the environment only')
    finally:
        if old is not None:
            os.environ[G.KEY_ENV] = old


def test_words_alone():
    ok(len(G.request_body('words')['contents'][0]['parts']) == 1, 'a request of words has no picture part')
    sent, old = [], os.environ.get(G.KEY_ENV)
    os.environ[G.KEY_ENV] = 'x'

    def answer(req, timeout=0):
        sent.append(json.loads(req.data))
        return io.BytesIO(json.dumps({'candidates': [{'content': {'parts': [{'inlineData': {'data': base64.b64encode(b'pic').decode()}}]}}]}).encode())
    try:
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, 'log.csv')
            ok(G.send_words('a moss floor', log=log, opener=answer) == b'pic', 'the picture of the answer')
            row = list(csv.DictReader(open(log)))[0]
            ok(row['ref_sha256'] == '' and row['sources'] == 'words only' and row['prompt'] == 'a moss floor', 'the log says that no picture went')
    finally:
        os.environ.pop(G.KEY_ENV)
        if old is not None:
            os.environ[G.KEY_ENV] = old
    ok('inline_data' not in json.dumps(sent), 'no picture in the request')


def test_report():
    a = figure(0, canvas=64, x=26, y=22, w=12, h=36)
    ok(G.accent_px(a, (20, 60)) > 6, 'the amber accent is counted')
    ok(G.accent_px(a, (20, 60), span=(0.0, 0.4)) == 0, 'no accent in the top of the figure')
    b = a.copy()
    b[b[..., 3] > 0] = (40, 40, 60, 255)
    ok(G.accent_px(b, (20, 60)) == 0, 'a frame that lost the accent has none')
    ok(G.parse_range('0.45-1') == (0.45, 1.0) and G.parse_range('330-20') == (330.0, 20.0), 'ranges')
    by_dir = {d: [a] * 4 for d in G.DIRS}
    by_dir['east'] = [a, a, b, a]
    lines, good = G.report(by_dir, 'outfit_2', hue=(20, 60))
    ok(not good and any(l.startswith('FAIL  accent') for l in lines), 'a frame without the held thing fails')
    ok(any(l.startswith('FAIL  lean') for l in lines), 'an upright figure fails the O728 band')


OWN = 'client/tools/sprites/art_import/class_redraw/'
BOUGHT = 'client/tools/sprites/art_import/pack30_looks/'


def git(repo, *args):
    subprocess.run(['git', '-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@t', *args], check=True, capture_output=True)


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def stub(calls):
    def opener(req, timeout=None):
        calls.append(req)
        pic = base64.b64encode(b'model picture').decode()
        return Answer(json.dumps({'candidates': [{'content': {'parts': [{'inlineData': {'data': pic}}]}}]}).encode())
    return opener


@contextlib.contextmanager
def scratch():
    d = tempfile.mkdtemp(prefix='gemini_redraw_test_')
    old = os.environ.get(G.KEY_ENV)
    os.environ[G.KEY_ENV] = 'test-key'
    try:
        git(d, 'init', '-q')
        for rel in (OWN, BOUGHT):
            os.makedirs(os.path.join(d, rel))
        for k in range(2):
            G.save(figure(k, canvas=64, x=26, y=22, w=12, h=36), os.path.join(d, OWN, 'npc_%d.png' % k))
        G.save(figure(3, canvas=64, x=26, y=22, w=12, h=36), os.path.join(d, BOUGHT, 'pack.png'))
        git(d, 'add', '-A')
        git(d, 'commit', '-q', '-m', 'art')
        yield d
    finally:
        if old is None:
            os.environ.pop(G.KEY_ENV, None)
        else:
            os.environ[G.KEY_ENV] = old
        shutil.rmtree(d, ignore_errors=True)


def refused(ref, d, calls, why):
    try:
        G.send_ref(ref, 'words', log=os.path.join(d, 'log.csv'), repo=d, opener=stub(calls))
        return False
    except SystemExit as e:
        return why in str(e) and not calls


def test_provenance():
    with scratch() as d:
        own = [os.path.join(d, OWN, 'npc_%d.png' % k) for k in range(2)]
        ref = os.path.join(d, 'out', 'ref.png')
        os.makedirs(os.path.dirname(ref))
        lay = G.write_ref(ref, own + ['%s@0,0,64,64' % own[0]], tight=True, repo=d)
        src = lay['sources']
        ok([x['path'] for x in src] == [OWN + 'npc_0.png', OWN + 'npc_1.png', OWN + 'npc_0.png'], 'REF.json names the sources')
        ok(src[2]['crop'] == [0, 0, 64, 64] and src[0]['sha256'] == G.sha256_file(own[0]), 'their crop and sha256')
        ok(lay['sent_sha256'] == G.sha256_file(ref) and lay['sent'] == 1920, 'the sheet as sent: its sha256 and size')
        calls = []
        got = G.send_ref(ref, 'the words', log=os.path.join(d, 'log.csv'), repo=d, opener=stub(calls))
        ok(got == b'model picture' and len(calls) == 1, 'our committed art goes, once')
        ok(calls[0].get_header('X-goog-api-key') == 'test-key' and b'test-key' not in calls[0].data, 'the key in the header only')
        with open(os.path.join(d, 'log.csv'), newline='', encoding='utf-8') as f:
            log = list(csv.DictReader(f))
        ok(len(log) == 1 and log[0]['model'] == G.MODEL and log[0]['prompt'] == 'the words', 'the request is logged')
        ok(log[0]['ref_sha256'] == lay['sent_sha256'] and OWN + 'npc_0.png@0,0,64,64' in log[0]['sources'], 'with its sheet and sources')

        bare = os.path.join(d, 'out', 'bare.png')
        shutil.copy(ref, bare)
        ok(refused(bare, d, [], 'has no bare.json'), 'a sheet without its REF.json is refused')

        with open(ref, 'ab') as f:
            f.write(b'\0')
        ok(refused(ref, d, [], 'not the sheet'), 'a sheet changed after `ref` is refused')

        G.write_ref(ref, [os.path.join(d, BOUGHT, 'pack.png')], repo=d)
        ok(refused(ref, d, [], 'not our own art'), 'a purchased pack is refused by the positive list')

        loose = os.path.join(d, OWN, 'loose.png')
        G.save(figure(5, canvas=64, x=26, y=22, w=12, h=36), loose)
        G.write_ref(ref, [loose], repo=d)
        ok(refused(ref, d, [], 'not committed'), 'a file outside git is refused')

        G.write_ref(ref, own, repo=d)
        G.save(figure(3, canvas=64, x=26, y=22, w=12, h=36), own[1])
        ok(refused(ref, d, [], 'differs from HEAD'), 'a committed file changed on disk is refused')

        G.write_ref(ref, own, repo=d)
        git(d, 'checkout', '-q', '--', OWN + 'npc_1.png')
        lay = G.write_ref(ref, own, repo=d)
        forged = figure(3, canvas=64, x=26, y=22, w=12, h=36)          # stands in for a purchased picture
        rgb = G.upscale(G.ref_sheet([forged, forged], lay))
        G.save(np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]), ref)
        lay['sent_sha256'] = G.sha256_file(ref)
        with open(os.path.splitext(ref)[0] + '.json', 'w') as f:
            json.dump(lay, f)
        ok(refused(ref, d, [], 'not the sheet its sources make'), 'a REF.json written by hand over another sheet is refused')

        for bad in (OWN + '../pack30_looks/pack.png', '/' + OWN + 'npc_0.png', OWN.replace('/', '\\') + 'npc_0.png',
                    './' + OWN + 'npc_0.png'):
            lay = G.write_ref(ref, own, repo=d)
            lay['sources'][0]['path'] = bad
            with open(os.path.splitext(ref)[0] + '.json', 'w') as f:
                json.dump(lay, f)
            ok(refused(ref, d, [], 'not a clean repository path'), 'the path %r is refused' % bad)
        ok(G.clean_path(OWN + 'npc_0.png') == OWN + 'npc_0.png', 'a clean path passes')

        outside = os.path.join(tempfile.gettempdir(), 'gemini_redraw_outside.png')
        G.save(figure(7, canvas=64, x=26, y=22, w=12, h=36), outside)
        try:
            G.write_ref(ref, [outside], repo=d)
            ok(refused(ref, d, [], 'not a clean repository path'), 'a picture outside the repository is refused')
        finally:
            os.remove(outside)
    ok(all(d.startswith('client/tools/sprites/art_import/') for d in G.OWN_ART), 'the own art folders are art_import folders')
    ok(not any(x in d for d in G.OWN_ART for x in ('pack', 'donor', 'drive', 'owner', 'purchased', 'library')),
       'no purchased, donor, Drive or library folder is in the positive list')


def test_square():
    try:
        G.cut(np.zeros((2048, 1920, 3), np.uint8), G.default_layout())
        ok(False, 'a non-square answer is refused')
    except ValueError as e:
        ok('not square' in str(e), 'a non-square answer is refused')


def faced(eye_dx, eyes=True):
    """a dark figure (40 px wide head) with two orange eye pixels eye_dx px from the head's middle (eyes='one': one)"""
    a = np.zeros((96, 96, 4), np.uint8)
    a[20:84, 28:68] = (40, 34, 48, 255)
    if eyes:
        for x in (47 + eye_dx, 49 + eye_dx)[:1 if eyes == 'one' else 2]:
            a[28:30, x] = (255, 140, 20, 255)
    return a


def test_facing():
    good = {'north': [faced(0, eyes=False)] * 4, 'east': [faced(10)] * 4, 'south': [faced(0)] * 4, 'west': [faced(-17, eyes='one')] * 4}
    lines, passed = G.facing(good, (10, 45))
    ok(passed and all(x.startswith('PASS') for x in lines), 'a figure that looks its own way in every direction passes (%s)' % ' | '.join(lines))
    ok(G.facing(dict(good, west=[faced(0, eyes=False)] * 4), (10, 45))[1], 'a west that shows only the back passes')
    face_west = dict(good, west=[faced(-10)] * 4)
    lines, bad = G.facing(face_west, (10, 45))
    ok(not bad and any(x.startswith('FAIL  west is the back') for x in lines), 'a west that shows its face, even to the left, fails')
    ok(not G.facing(dict(good, west=[faced(0)] * 4), (10, 45))[1], 'a west that looks at the viewer fails')
    ok(not G.facing(dict(good, west=[faced(10, eyes='one')] * 4), (10, 45))[1], 'a west whose one eye sits where east looks fails')
    faced_north = dict(good, north=[faced(0)] * 4)
    lines, bad = G.facing(faced_north, (10, 45))
    ok(not bad and any(x.startswith('FAIL  north is the back') for x in lines), 'a north with a face fails')
    blind = dict(good, south=[faced(0, eyes=False)] * 4, east=[faced(0, eyes=False)] * 4)
    ok(not G.facing(blind, (10, 45))[1], 'a figure with no face side fails')
    n, off = G.eyes(faced(-10), (10, 45))
    ok(n == 4 and off < -0.15, 'the eyes and their offset in head widths (%d, %.2f)' % (n, off))
    ok(G.eyes(faced(0), (200, 240)) == (0, None), 'no eye of another hue')


def test_facing_table():
    tmp = tempfile.mkdtemp()
    try:
        def folder(name, west_dx):
            for d, frames in (('north', faced(0, eyes=False)), ('east', faced(10)), ('south', faced(0)), ('west', faced(west_dx, eyes='one' if west_dx < -12 else True))):
                os.makedirs(os.path.join(tmp, name, d))
                G.save(frames, os.path.join(tmp, name, d, 'frame_000.png'))
        folder('good', -17)
        folder('bad', 0)
        table = os.path.join(tmp, 'facing.csv')

        def run(rows):
            with open(table, 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(G.FACING_HEADER)
                w.writerows(rows)
            return G.facing_table(table, repo=tmp)
        ok(run([['good', '10-45', '']])[1], 'a row that looks its own way passes')
        ok(not run([['bad', '10-45', '']])[1], 'a row with a wrong west fails')
        ok(run([['bad', '10-45', 'redo pending']])[1], 'an open row may fail for now')
        lines, good = run([['good', '10-45', 'redo pending']])
        ok(not good and 'passes now' in lines[0], 'an open row that passes is stale')
        ok(not run([['gone', '10-45', '']])[1], 'a missing folder fails')
    finally:
        shutil.rmtree(tmp)
    lines, good = G.facing_table()
    ok(good, 'the committed facing table holds (%s)' % ' | '.join(x for x in lines if x.startswith('FAIL')))


def test_directions():
    tmp = tempfile.mkdtemp()
    try:
        specs = []
        for i in range(12):
            path = os.path.join(tmp, 'f%02d.png' % i)
            G.save(figure(i, canvas=64, x=26, y=22, w=12, h=36), path)
            specs.append(path)
        lay = G.write_ref(os.path.join(tmp, 'r.png'), specs, tight=True, per_dir=3, repo=tmp)
        ok(lay['dirs'] == [d for d in G.DIRS for _ in range(3)], 'per_dir: runs of 3 a direction, not a row each')
        lay = G.write_ref(os.path.join(tmp, 'r.png'), specs, tight=True, one_dir='east', repo=tmp)
        ok(lay['dirs'] == ['east'] * 12, 'one_dir: a sheet of one direction')
        try:
            G.write_ref(os.path.join(tmp, 'r.png'), specs, one_dir='up', repo=tmp)
            ok(False, 'an unknown direction is refused')
        except ValueError:
            ok(True, 'an unknown direction is refused')
    finally:
        shutil.rmtree(tmp)


def test_donor2():
    """the O1062 donor frames (owner 2026-12-21 "Pode enviar"): built again from the donor files, held to their sha256; no donor files,
    a changed frame or another key are refused (gen_donor2_monsters.measure stood in by a fake)"""
    tmp = tempfile.mkdtemp()
    real = G.donor2_placed
    fake = {(g, d): [figure(i + 10 * d, canvas=96, x=36, y=20, w=20, h=60) for i in range(8)] for g in ('walk', 'idle') for d in range(4)}

    def placed(key, dat, spr):
        if key != 'reaperbull':
            raise ValueError('%s is not a key of gen_donor2_monsters.MONSTERS' % key)
        if dat != 'D':
            raise ValueError('reaperbull: the donor files give src x, the committed table says y')
        return fake
    G.donor2_placed = placed
    try:
        ref = os.path.join(tmp, 'r.png')
        lay = G.write_ref_donor2(ref, 'reaperbull', ('D', 'S'))
        ok(len(lay['sources']) == 16 and all(x[G.DONOR2] == 'reaperbull' for x in lay['sources']), 'donor2: 16 walk frames recorded')
        ok(G.provenance_problems(ref, donor=('D', 'S')) == [], 'donor2: the sheet passes with the donor files')
        ok(any('give the donor files' in x for x in G.provenance_problems(ref)), 'donor2: refused without the donor files')
        ok(any('src' in x for x in G.provenance_problems(ref, donor=('X', 'S'))), 'donor2: refused on other donor files')
        lay2 = json.load(open(os.path.splitext(ref)[0] + '.json'))
        lay2['sources'][3]['sha256'] = '0' * 64
        json.dump(lay2, open(os.path.splitext(ref)[0] + '.json', 'w'))
        ok(any('not the frame' in x for x in G.provenance_problems(ref, donor=('D', 'S'))), 'donor2: a changed frame refused')
        lay2['sources'][3][G.DONOR2] = 'other'
        json.dump(lay2, open(os.path.splitext(ref)[0] + '.json', 'w'))
        ok(any('not a key' in x for x in G.provenance_problems(ref, donor=('D', 'S'))), 'donor2: another key refused')
        G.write_ref_donor2(ref, 'reaperbull', ('D', 'S'))
        fake[('walk', 0)][0] = figure(99, canvas=96, x=30, y=20, w=20, h=60)
        ok(G.provenance_problems(ref, donor=('D', 'S')) != [], 'donor2: a frame the build now draws differently is refused')
        import gen_donor2_monsters as D2
        ok(real is not None and 'reaperbull' in D2.KEYS, 'donor2: the keys are those of gen_donor2_monsters')
    finally:
        G.donor2_placed = real
        shutil.rmtree(tmp)


for f in (test_donor2, test_block, test_directions, test_facing, test_facing_table, test_cut_round_trip, test_key_and_fringe, test_palette, test_art_pass, test_tight_reference, test_request,
          test_words_alone, test_report, test_provenance, test_square):
    f()
print('gemini_redraw_test: OK (%d checks)' % N[0])
