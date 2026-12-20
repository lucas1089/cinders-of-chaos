#!/usr/bin/env python3
"""nb3_craft.py without the upstream and without the network (python3 -I nb3_craft_test.py): the guard of `send` (a card that
the rig makes again, an earlier answer, anything else refused), the request and its log row on a fake opener, the tool sums,
the card read back into frames, one shift per strip, the sheet of four directions on one palette."""
import base64
import csv
import io
import json
import os
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nb3_craft as N  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    if not ok:
        fails += 1
        print('FAIL', what)


def png(rgb):
    b = io.BytesIO()
    Image.fromarray(rgb).save(b, format='PNG')
    return b.getvalue()


def figure(h=40, w=12, x=26, foot=N.FOOT_Y, colour=(60, 50, 70)):
    a = np.zeros((N.CELL, N.CELL, 4), np.uint8)
    a[foot - h + 1:foot + 1, x:x + w, :3] = colour
    a[foot - h + 1:foot + 1, x:x + w, 3] = 255
    a[foot - h + 1:foot - h + 5, x + 2:x + 6, :3] = (230, 120, 30)      # an accent
    return a


def fake_card():
    """a 2 x 4 card on the 180 x 135 grid, x12, a figure in each slot"""
    g = np.zeros((135, 180, 3), np.uint8)
    g[:] = N.GR.KEY
    for i in range(8):
        r, c = divmod(i, 4)
        cx, base = [23, 68, 113, 158][c], [60, 127][r]
        g[base - 39:base + 1, cx - 5:cx + 5] = (128, 128, 128)
    return np.repeat(np.repeat(g, 12, 0), 12, 1)


class Opener:
    def __init__(self, answer):
        self.answer, self.reqs = answer, []

    def __call__(self, req, timeout=0):
        self.reqs.append(json.loads(req.data))
        body = json.dumps({'candidates': [{'content': {'parts': [{'inlineData': {'data': base64.b64encode(self.answer).decode()}}]}}]})
        return io.BytesIO(body.encode())


def test_guard():
    with tempfile.TemporaryDirectory() as tmp:
        card = fake_card()
        cards = {'ref2_walk_S_2x4.png': card}
        d = os.path.join(tmp, 'cards')
        os.makedirs(d)
        p = os.path.join(d, 'ref2_walk_S_2x4.png')
        with open(p, 'wb') as f:
            f.write(png(card))
        with open(os.path.join(d, 'cards.json'), 'w') as f:
            json.dump({'pin': N.PIN, 'size': 'adult', 'kind': 'walk', 'k': N.K, 'cards': {os.path.basename(p): N.sha256_file(p)}}, f)
        log = os.path.join(tmp, 'log.csv')
        rebuild = lambda size, kind, k, root: cards                                       # noqa: E731
        check(N.input_problems([p], log, rebuild=rebuild) == [], 'our card passes')
        other = os.path.join(tmp, 'pack.png')
        with open(other, 'wb') as f:
            f.write(png(np.zeros((8, 8, 3), np.uint8)))
        check(N.input_problems([other], log, rebuild=rebuild), 'a picture of no card and no answer is refused')
        fake_ref = os.path.join(tmp, 'angle.png')
        with open(fake_ref, 'wb') as f:
            f.write(png(np.zeros((8, 8, 3), np.uint8)))
        with open(os.path.join(tmp, 'angle.json'), 'w') as f:
            json.dump({'sources': [{'path': '/abs/pack.png', 'sha256': '0' * 64}], 'sent_sha256': N.sha256_file(fake_ref)}, f)
        check(N.input_problems([fake_ref], log, rebuild=rebuild), 'a reference whose sources are not our committed art is refused')
        changed = dict(cards)
        changed['ref2_walk_S_2x4.png'] = card.copy()
        changed['ref2_walk_S_2x4.png'][0, 0] = 1
        check(N.input_problems([p], log, rebuild=lambda *a: changed), 'a card the rig no longer makes is refused')
        with open(os.path.join(d, 'cards.json')) as f:
            meta = json.load(f)
        meta['pin'] = 'f' * 40
        with open(os.path.join(d, 'cards.json'), 'w') as f:
            json.dump(meta, f)
        check(N.input_problems([p], log, rebuild=rebuild), 'a card of another PIN is refused')
        meta['pin'] = N.PIN
        meta['cards'][os.path.basename(p)] = '0' * 64
        with open(os.path.join(d, 'cards.json'), 'w') as f:
            json.dump(meta, f)
        check(N.input_problems([p], log, rebuild=rebuild), 'a card cards.json did not record is refused')
        meta['cards'][os.path.basename(p)] = N.sha256_file(p)
        with open(os.path.join(d, 'cards.json'), 'w') as f:
            json.dump(meta, f)
        # the request, the log row, then the answer is an input that passes
        answer = png(np.full((4, 4, 3), 9, np.uint8))
        op = Opener(answer)
        out = os.path.join(tmp, 'ans.png')
        try:
            N.send('dress the mannequins', [p, other], out, log=log, opener=op, rebuild=rebuild)
            check(False, 'a mixed request is refused')
        except SystemExit:
            pass
        check(not op.reqs and not os.path.exists(log), 'nothing sent, nothing logged when refused')
        N.send('dress the mannequins', [p], out, aspect='4:3', log=log, opener=op, rebuild=rebuild)
        body = op.reqs[0]
        check(body['generationConfig']['imageConfig'] == {'aspectRatio': '4:3', 'imageSize': '2K'}, 'aspect and size')
        check(body['contents'][0]['parts'][0]['text'] == 'dress the mannequins' and len(body['contents'][0]['parts']) == 2, 'parts')
        with open(log, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        check(len(rows) == 1 and rows[0]['answer_sha256'] == N.sha256_file(out), 'log row with the answer sha256')
        check(N.input_problems([out], log) == [], 'an earlier answer passes')


def test_tools_and_frames():
    with tempfile.TemporaryDirectory() as tmp:
        check(len(N.tool_problems(tmp)) == len(N.TOOL_SUMS), 'missing upstream tools named')
        for rel in N.TOOL_SUMS:
            os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
            with open(os.path.join(tmp, rel), 'w') as f:
                f.write('changed')
        check(all('upstream changed' in p for p in N.tool_problems(tmp)), 'a changed upstream is refused')
    fr = N.card_frames(fake_card())
    check(len(fr) == 8 and all(f.shape == (N.CELL, N.CELL, 4) for f in fr), '8 frames of 64 px')
    check(all(N.OL.feet_row(f) == N.FOOT_Y for f in fr), 'feet on FOOT_Y')
    check(all(int((f[..., 3] > 0).sum()) == 40 * 10 for f in fr), 'no pixel of a neighbour slot')


def test_strip_and_sheet():
    card = [figure(x=26) for _ in range(8)]
    model = [figure(x=30, foot=56, colour=(61, 50, 70)) for _ in range(8)]
    out = N.art_strip(np.concatenate(model, axis=1), card)
    fx = [N.OL.feet_point(f) for f in out]
    check(all(abs(p[0] - N.OL.feet_point(card[0])[0]) < 0.6 and abs(p[1] - N.OL.feet_point(card[0])[1]) < 0.6 for p in fx),
          'one shift puts the strip on the card feet: %r' % fx[:2])
    tall = [figure(h=62, foot=63)]
    moved = N.fit_move(tall, 0, 5)
    check(moved[0][..., 3].sum() == tall[0][..., 3].sum(), 'a move that would cut pixels is shortened')
    with tempfile.TemporaryDirectory() as tmp:
        for i, d in enumerate(N.CANON):
            frames = [figure(colour=(60 + i, 50, 70 + j)) for j in range(8)]
            Image.fromarray(np.concatenate(frames, axis=1)).save(os.path.join(tmp, 'm_%s.png' % d))
        N.build_sheet(tmp, 'm', os.path.join(tmp, 'out'))
        for d in N.GR.DIRS:
            check(len(os.listdir(os.path.join(tmp, 'out', 'walk', d))) == 8, 'walk %s 8 frames' % d)
            check(len(os.listdir(os.path.join(tmp, 'out', 'idle', d))) == N.IDLE_PHASES, 'idle %s phases' % d)
        sheet = np.array(Image.open(os.path.join(tmp, 'out', 'sheet.png')))
        check(sheet.shape == (N.CELL * 4, N.CELL * 12, 4), 'sheet 4 rows of idle and walk')
        on = sheet[sheet[..., 3] > 0][:, :3]
        check(len(np.unique(on, axis=0)) <= 40, 'one palette of at most 40 colours')
        check(set(np.unique(sheet[..., 3])) <= {0, 255}, 'hard alpha')


test_guard()
test_tools_and_frames()
test_strip_and_sheet()
print('nb3_craft_test: %s' % ('ok' if not fails else '%d failure(s)' % fails))
sys.exit(1 if fails else 0)
