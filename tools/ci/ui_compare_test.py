#!/usr/bin/env python3
"""Tests of tools/ci/ui_compare.py on synthetic PNGs: pairs by name, side by side at one scale with a divider, the contact
sheet, compare.json, and (when ffmpeg is there) the slideshow: H.264, yuv420p, +faststart, its length, under the size limit.

  python3 -I tools/ci/ui_compare_test.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui_compare as U  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402

FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


def picture(path, size, colour, mark=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.new('RGB', size, colour)
    d = ImageDraw.Draw(im)
    d.rectangle((size[0] // 4, size[1] // 4, size[0] // 2, size[1] // 2), fill=mark or (240, 240, 240))
    im.save(path)


def near(px, want, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(px, want))


def main():
    tmp = tempfile.mkdtemp()
    try:
        before, after, out = (os.path.join(tmp, x) for x in ('before', 'after', 'out'))
        red, blue = (200, 30, 30), (30, 40, 200)
        picture(os.path.join(before, 'stills', 'desktop', 'game_bank.png'), (1280, 720), red)
        picture(os.path.join(after, 'stills', 'desktop', 'game_bank.png'), (1280, 720), blue)
        picture(os.path.join(before, 'stills', 'mobile', 'game_bank.png'), (960, 540), red)
        picture(os.path.join(after, 'stills', 'mobile', 'game_bank.png'), (640, 270), blue)   # another size: scaled to 540 high
        picture(os.path.join(before, 'stills', 'desktop', 'game_gone.png'), (1280, 720), red)
        picture(os.path.join(after, 'stills', 'desktop', 'game_new.png'), (1280, 720), blue)
        with open(os.path.join(before, 'index.json'), 'w') as f:
            f.write('{}')

        got = U.collect(before)
        check(set(got) == {'desktop/game_bank', 'mobile/game_bank', 'desktop/game_gone'}, 'names from the tree, stills/ left out: %s' % sorted(got))
        check(set(U.collect(os.path.join(before, 'stills'))) == set(got), 'the stills folder itself gives the same names')

        r = U.run(before, after, out, seconds=2.5, fps=10, max_mb=10, video=bool(testskip.which('ffmpeg')))
        check(r['pairs'] == ['desktop/game_bank', 'mobile/game_bank'], 'pairs: the names in both')
        check(r['only_before'] == ['desktop/game_gone'] and r['only_after'] == ['desktop/game_new'], 'the names on one side only')
        with open(os.path.join(out, 'compare.json')) as f:
            check(json.load(f)['pairs'] == r['pairs'], 'compare.json written')

        sbs = Image.open(os.path.join(out, 'side_by_side', 'desktop', 'game_bank.png')).convert('RGB')
        check(sbs.size == (1280 * 2 + U.DIVIDER_W, 720 + U.BAR_H), 'side by side: both halves whole, the bar above: %s' % (sbs.size,))
        check(near(sbs.getpixel((20, U.BAR_H + 700)), red), 'before on the left')
        check(near(sbs.getpixel((1280 + U.DIVIDER_W + 20, U.BAR_H + 700)), blue), 'after on the right')
        check(sbs.getpixel((1280 + 1, U.BAR_H + 300)) == U.DIVIDER, 'a thin divider between them')
        bar = [sbs.getpixel((x, 20)) for x in range(0, 1280)]
        check(any(p != U.BAR for p in bar), 'the label "Antes" is drawn in the bar')
        bar = [sbs.getpixel((x, 20)) for x in range(1284, 2564)]
        check(any(p != U.BAR for p in bar), 'the label "Depois" is drawn in the bar')
        m = Image.open(os.path.join(out, 'side_by_side', 'mobile', 'game_bank.png'))
        check(m.size == (960 + U.DIVIDER_W + 1280, 540 + U.BAR_H), 'one scale: the smaller one grows to the taller height: %s' % (m.size,))

        check(r['contact_sheets'] == ['contact_sheet_01.png'] and os.path.exists(os.path.join(out, 'contact_sheet_01.png')), 'one contact sheet')
        sheet = Image.open(os.path.join(out, 'contact_sheet_01.png'))
        check(sheet.width > U.SHEET_CELL_W * 2 and sheet.height > 200, 'the contact sheet has its cells')

        hb, fade, ha = U.frame_plan(2.5, 10)
        check(hb + fade + ha == 25 and fade >= 1 and hb >= 5 and ha >= 5, 'a window is 2.5 s: held, faded, held')

        if testskip.which('ffmpeg') and testskip.which('ffprobe'):
            mp4 = os.path.join(out, 'compare.mp4')
            check(os.path.exists(mp4) and os.path.getsize(mp4) <= 10 * 1048576, 'the slideshow is under 10 MB')
            p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                'stream=codec_name,pix_fmt,width,height:format=duration', '-of', 'json', mp4],
                               capture_output=True, text=True, check=True)
            info = json.loads(p.stdout)
            st = info['streams'][0]
            check(st['codec_name'] == 'h264' and st['pix_fmt'] == 'yuv420p', 'H.264 yuv420p: %s' % st)
            check((st['width'], st['height']) == (U.VIDEO_W, U.VIDEO_H), 'the video frame size')
            dur = float(info['format']['duration'])
            check(abs(dur - 2 * 2.5) < 0.3, '2.5 s a window: %.2f s for 2' % dur)
            with open(mp4, 'rb') as f:
                head = f.read()
            check(0 <= head.find(b'moov') < head.find(b'mdat'), '+faststart: the index before the data')
            check(r['video'] and r['video']['seconds'] == 5.0, 'compare.json has the video')
            # the limit is held: a limit no quality meets is an error, not a big file
            out2 = os.path.join(tmp, 'out2')
            try:
                U.run(before, after, out2, max_mb=0.0001)
                check(False, 'a limit no quality meets fails')
            except SystemExit as e:
                check('fit' in str(e), 'a limit no quality meets fails with the reason')
            check(not os.path.exists(os.path.join(out2, 'compare.mp4')), 'and leaves no oversized video')

        # nothing in common: an error
        empty = os.path.join(tmp, 'empty')
        os.makedirs(empty)
        try:
            U.run(before, empty, os.path.join(tmp, 'out3'), video=False)
            check(False, 'no common window fails')
        except SystemExit:
            pass
        # the command line without the video
        rc = U.main([before, after, os.path.join(tmp, 'out4'), '--no-video'])
        check(rc == 0 and os.path.exists(os.path.join(tmp, 'out4', 'side_by_side', 'desktop', 'game_bank.png')), 'the command line')
    finally:
        shutil.rmtree(tmp)
    print('ui_compare_test: %s' % ('%d failures' % len(FAILS) if FAILS else 'ok'))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
