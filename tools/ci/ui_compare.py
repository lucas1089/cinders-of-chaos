#!/usr/bin/env python3
"""Before and after pictures of every window (UI revamp, client/MANIFEST.md "UI tour (UI revamp)").

  python3 -I tools/ci/ui_compare.py BEFORE_DIR AFTER_DIR OUT_DIR [--seconds 2.5] [--fps 10] [--max-mb 10] [--no-video]

BEFORE_DIR and AFTER_DIR are two outputs of tools/ci/ui_tour.sh (the artifacts "ui-tour-<ref>" of .github/workflows/ui-tour.yml):
every PNG under them is a still, named by its path without ".png" (a leading "stills/" left out), so "desktop/game_bank" is the
Bank window at 1280x720. For every NAME in both, OUT_DIR gets:
  side_by_side/NAME.png    the two pictures at the same scale (both at the taller height), "Antes" left, "Depois" right, a thin
                           divider between them
  compare.mp4              one slideshow: per window SECONDS (default 2.5), the before picture, a cross-fade, the after picture;
                           H.264, yuv420p, +faststart, under MAX_MB (default 10; a rate cap of the budget over the length,
                           lowered, then a smaller frame, until it fits)
  contact_sheet_NN.png     every pair as a small side by side with its NAME, 24 a page
  compare.json             the pairs, the names only before, only after, the video's size and length
Needs Pillow; the video needs ffmpeg (--no-video leaves it out).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

BG = (18, 16, 20)
BAR = (34, 30, 38)
TEXT = (236, 228, 214)
DIM = (170, 160, 150)
DIVIDER = (214, 120, 48)
BAR_H = 40
DIVIDER_W = 4
VIDEO_W, VIDEO_H = 1280, 720
CAPTION_H = 44
SHEET_COLS, SHEET_PER_PAGE, SHEET_CELL_W = 3, 24, 600
LABEL_BEFORE, LABEL_AFTER = 'Antes', 'Depois'
CRF = 24                          # the quality the slideshow aims at; the rate cap of make_video keeps it under the limit
MIN_KBPS = (250, 120, 0)           # under this cap a smaller frame looks better than a blurred big one: 1280x720, 960x540, 640x360


def font(size):
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf'):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1
        return ImageFont.load_default()


def collect(root):
    """{name: path} of every PNG under root; name = relative path without .png, a leading stills/ left out"""
    out = {}
    root = os.path.abspath(root)
    for dirpath, dirnames, files in os.walk(root):
        dirnames.sort()
        for f in sorted(files):
            if not f.lower().endswith('.png'):
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, '/')[:-4]
            if rel.startswith('stills/'):
                rel = rel[len('stills/'):]
            out[rel] = os.path.join(dirpath, f)
    return out


def load(path):
    with Image.open(path) as im:
        return im.convert('RGB')


def scale_to_height(im, h):
    if im.height == h:
        return im
    w = max(1, round(im.width * h / im.height))
    return im.resize((w, h), Image.LANCZOS)


def text_w(draw, text, f):
    box = draw.textbbox((0, 0), text, font=f)
    return box[2] - box[0]


def side_by_side(before, after):
    """the two at the same scale: both at the taller height, the labels in a bar above, a divider between"""
    h = max(before.height, after.height)
    b, a = scale_to_height(before, h), scale_to_height(after, h)
    w = b.width + DIVIDER_W + a.width
    out = Image.new('RGB', (w, h + BAR_H), BG)
    draw = ImageDraw.Draw(out)
    draw.rectangle((0, 0, w - 1, BAR_H - 1), fill=BAR)
    f = font(22)
    for label, x0, width in ((LABEL_BEFORE, 0, b.width), (LABEL_AFTER, b.width + DIVIDER_W, a.width)):
        tw = text_w(draw, label, f)
        draw.text((x0 + (width - tw) // 2, 8), label, fill=TEXT, font=f)
    out.paste(b, (0, BAR_H))
    out.paste(a, (b.width + DIVIDER_W, BAR_H))
    draw.rectangle((b.width, 0, b.width + DIVIDER_W - 1, h + BAR_H - 1), fill=DIVIDER)
    return out


def video_frame(im, label, name):
    """one picture fitted into the video frame below a caption: LABEL - NAME"""
    out = Image.new('RGB', (VIDEO_W, VIDEO_H), BG)
    draw = ImageDraw.Draw(out)
    draw.rectangle((0, 0, VIDEO_W - 1, CAPTION_H - 1), fill=BAR)
    f, fs = font(24), font(18)
    draw.text((16, 9), label, fill=TEXT, font=f)
    draw.text((16 + text_w(draw, label, f) + 18, 13), name, fill=DIM, font=fs)
    room_w, room_h = VIDEO_W, VIDEO_H - CAPTION_H
    s = min(room_w / im.width, room_h / im.height)
    w, h = max(1, round(im.width * s)), max(1, round(im.height * s))
    fitted = im if (w, h) == im.size else im.resize((w, h), Image.LANCZOS)
    out.paste(fitted, ((room_w - w) // 2, CAPTION_H + (room_h - h) // 2))
    return out


def frame_plan(seconds, fps):
    """frames of one window: before held, cross-fade, after held (fade a fifth of the time, at least one frame)"""
    total = max(3, round(seconds * fps))
    fade = max(1, total // 5)
    hold_b = (total - fade) // 2
    hold_a = total - fade - hold_b
    return hold_b, fade, hold_a


def write_video(pairs, path, seconds, fps, kbps, size):
    """the slideshow at a quality of crf CRF capped at kbps (x264 VBV), so its size is about kbps x its length at most"""
    w, h = size
    cmd = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (VIDEO_W, VIDEO_H),
           '-r', str(fps), '-i', '-']
    if (w, h) != (VIDEO_W, VIDEO_H):
        cmd += ['-vf', 'scale=%d:%d:flags=lanczos' % (w, h)]
    cmd += ['-c:v', 'libx264', '-preset', 'medium', '-tune', 'stillimage', '-crf', str(CRF),
            '-maxrate', '%dk' % kbps, '-bufsize', '%dk' % (2 * kbps), '-pix_fmt', 'yuv420p',
            '-g', str(int(fps * 10)), '-movflags', '+faststart', path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    hold_b, fade, hold_a = frame_plan(seconds, fps)
    try:
        for name, bpath, apath in pairs:
            b = video_frame(load(bpath), LABEL_BEFORE, name)
            a = video_frame(load(apath), LABEL_AFTER, name)
            bb, ab = b.tobytes(), a.tobytes()
            for _ in range(hold_b):
                proc.stdin.write(bb)
            for i in range(fade):
                proc.stdin.write(Image.blend(b, a, (i + 1) / (fade + 1)).tobytes())
            for _ in range(hold_a):
                proc.stdin.write(ab)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    return proc.wait() == 0


def make_video(pairs, path, seconds, fps, max_mb):
    """the slideshow under max_mb: the rate cap is the budget over the length (a share kept for the container); when the file
    is still over, the cap steps down, and under MIN_KBPS the frame gets smaller. Returns a dict for compare.json or None"""
    limit = max_mb * 1024 * 1024
    length = len(pairs) * sum(frame_plan(seconds, fps)) / fps
    kbps = int(limit * 8 * 0.9 / length / 1000)
    sizes = [(VIDEO_W, VIDEO_H), (960, 540), (640, 360)]
    k = 0
    for _ in range(8):
        while kbps < MIN_KBPS[k] and k + 1 < len(sizes):
            k += 1
        if kbps < 8:
            break
        if not write_video(pairs, path, seconds, fps, kbps, sizes[k]):
            raise SystemExit('ffmpeg failed on %s' % path)
        got = os.path.getsize(path)
        if got <= limit:
            return {'file': os.path.basename(path), 'bytes': got, 'kbps_cap': kbps, 'width': sizes[k][0], 'height': sizes[k][1],
                    'seconds': round(length, 2)}
        kbps = int(kbps * 0.75 * limit / got)
    if os.path.exists(path):
        os.remove(path)
    return None


def contact_sheets(pairs, out_dir):
    files = []
    f = font(18)
    for page in range(0, len(pairs), SHEET_PER_PAGE):
        chunk = pairs[page:page + SHEET_PER_PAGE]
        cells = []
        for name, im in chunk:
            s = SHEET_CELL_W / im.width
            cells.append((name, im.resize((SHEET_CELL_W, max(1, round(im.height * s))), Image.LANCZOS)))
        rows = [cells[i:i + SHEET_COLS] for i in range(0, len(cells), SHEET_COLS)]
        pad, cap = 12, 28
        heights = [max(c[1].height for c in r) + cap for r in rows]
        sheet = Image.new('RGB', (pad + SHEET_COLS * (SHEET_CELL_W + pad), pad + sum(h + pad for h in heights)), BG)
        draw = ImageDraw.Draw(sheet)
        y = pad
        for r, h in zip(rows, heights):
            x = pad
            for name, im in r:
                draw.text((x, y + 4), name, fill=TEXT, font=f)
                sheet.paste(im, (x, y + cap))
                x += SHEET_CELL_W + pad
            y += h + pad
        fn = 'contact_sheet_%02d.png' % (page // SHEET_PER_PAGE + 1)
        sheet.save(os.path.join(out_dir, fn), optimize=True)
        files.append(fn)
    return files


def run(before_dir, after_dir, out_dir, seconds=2.5, fps=10, max_mb=10.0, video=True):
    before, after = collect(before_dir), collect(after_dir)
    names = sorted(set(before) & set(after))
    report = {'pairs': names, 'only_before': sorted(set(before) - set(after)), 'only_after': sorted(set(after) - set(before))}
    if not names:
        raise SystemExit('no window is in both %s and %s' % (before_dir, after_dir))
    os.makedirs(out_dir, exist_ok=True)
    sbs = []
    for name in names:
        im = side_by_side(load(before[name]), load(after[name]))
        path = os.path.join(out_dir, 'side_by_side', name + '.png')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im.save(path, optimize=True)
        sbs.append((name, im))
    report['contact_sheets'] = contact_sheets(sbs, out_dir)
    del sbs
    report['video'] = None
    if video:
        if not shutil.which('ffmpeg'):
            raise SystemExit('ffmpeg not found (or --no-video)')
        v = make_video([(n, before[n], after[n]) for n in names], os.path.join(out_dir, 'compare.mp4'), seconds, fps, max_mb)
        if v is None:
            raise SystemExit('the slideshow does not fit %s MB even at the lowest quality' % max_mb)
        report['video'] = v
    with open(os.path.join(out_dir, 'compare.json'), 'w', encoding='utf-8') as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write('\n')
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('before')
    ap.add_argument('after')
    ap.add_argument('out')
    ap.add_argument('--seconds', type=float, default=2.5, help='seconds a window in the slideshow')
    ap.add_argument('--fps', type=int, default=10)
    ap.add_argument('--max-mb', type=float, default=10.0)
    ap.add_argument('--no-video', action='store_true')
    a = ap.parse_args(argv)
    if a.seconds <= 0 or a.fps < 1 or a.max_mb <= 0:
        ap.error('seconds, fps and max-mb must be positive')
    r = run(a.before, a.after, a.out, a.seconds, a.fps, a.max_mb, not a.no_video)
    print('%d pairs, %d only before, %d only after' % (len(r['pairs']), len(r['only_before']), len(r['only_after'])))
    for n in r['only_before']:
        print('  only before: ' + n)
    for n in r['only_after']:
        print('  only after: ' + n)
    if r['video']:
        v = r['video']
        print('video: %s, %.1f MB, %s s, cap %d kbps, %dx%d' % (v['file'], v['bytes'] / 1048576, v['seconds'], v['kbps_cap'], v['width'], v['height']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
