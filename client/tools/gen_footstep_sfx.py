#!/usr/bin/env python3
"""Footstep sounds of game_chaosfootsteps (O892): two or three short steps per ground class, the Ogg Vorbis files in
client/overlay/modules/game_chaosfootsteps/sounds/<class>_<n>.ogg.

Every step is cut from one Freesound recording whose page states Creative Commons 0 (CC0 1.0), the way of the world and
monster sounds (gen_world_sfx.py O888, gen_monster_sfx.py O891, whose checks this script shares).
client/tools/footstep_sfx_sources.csv records per file the Freesound id, author, title, licence, the cut (start,
length), the rate, the fade in, the level target and the sha256 of the file made. docs/CREDITS.md "Sounds" names every
recording (title, author, page, CC0). The originals need a Freesound login; the build reads the public HQ preview of
each page (the same recording).

  python3 -I client/tools/gen_footstep_sfx.py --check            # the committed files match the csv (no ffmpeg, no download)
  python3 -I client/tools/gen_footstep_sfx.py --fetch DIR        # the HQ preview of every recording to DIR/<id>.ogg
  python3 -I client/tools/gen_footstep_sfx.py --build DIR        # cuts the files from DIR/<id>.ogg, writes the sha256 column

The cut: mono, 22050 Hz, the row's start and length, a fade in of fade_in_ms and a fade out of the last 15 % (at least
60 ms), then levelled. A step is shorter than the 400 ms block of an integrated loudness, so the level is our own: the
loudest 50 ms window of the cut (RMS, dBFS) is set to the row's level_db by one gain, held under -1 dBFS peak by a
limiter that may take at most 6 dB (gen_world_sfx.chain); Ogg Vorbis q2, no metadata. --build needs ffmpeg and numpy.

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at 22050 Hz,
a sound decodes past the engine's 100000 byte cache, a step is longer than MAX_STEP_MS, the folder is over MAX_BYTES, a
licence is not CC0 1.0, two rows share a file, a class of footsteplogic.lua's F.FILES has fewer than two files, a file
of F.FILES has no row or a row names no such file, or a recording's page is not in docs/CREDITS.md."""
import csv
import hashlib
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_world_sfx as G  # noqa: E402

ROOT = G.ROOT
CSV = os.path.join(HERE, 'footstep_sfx_sources.csv')
MODULE = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaosfootsteps')
OUT = os.path.join(MODULE, 'sounds')
LOGIC = os.path.join(MODULE, 'footsteplogic.lua')
CREDITS = G.CREDITS
RATE = 22050
MAX_BYTES = 400_000
MAX_STEP_MS = 650
MIN_VARIANTS = 2
WINDOW_MS = 50
FIELDS = ['file', 'freesound_id', 'author', 'title', 'licence', 'start_ms', 'length_ms', 'rate', 'fade_in_ms', 'level_db',
          'level_made', 'sha256']


def read_rows(path=CSV):
    return G.read_rows(path)


def write_rows(rows, path=CSV):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def logic_files(text):
    """class -> [file names] of footsteplogic.lua's F.FILES block"""
    m = re.search(r'F\.FILES = \{(.*?)\n\}', text, re.S)
    out = {}
    if not m:
        return out
    for cls, body in re.findall(r'([a-z]+) = \{([^}]*)\}', m.group(1)):
        out[cls] = re.findall(r"'([a-z0-9_]+)'", body)
    return out


def problems(rows, out_dir=OUT, logic_text=None, credits_text=None):
    errs, total = G.problems(rows, out_dir, None, credits_text)
    errs = [e for e in errs if not e.startswith('world sounds are')]
    for r in rows:
        if int(r['rate']) != RATE:
            errs.append('%s: rate %s (footsteps are %d Hz)' % (r['file'], r['rate'], RATE))
        if int(r['length_ms']) > MAX_STEP_MS:
            errs.append('%s: a step of %s ms (at most %d)' % (r['file'], r['length_ms'], MAX_STEP_MS))
    if total > MAX_BYTES:
        errs.append('footstep sounds are %d bytes, over %d' % (total, MAX_BYTES))
    if logic_text is not None:
        sets = logic_files(logic_text)
        if not sets:
            errs.append('footsteplogic.lua: no F.FILES block')
        used = set()
        for cls, files in sorted(sets.items()):
            if len(files) < MIN_VARIANTS:
                errs.append('%s: %d file(s) in F.FILES (at least %d)' % (cls, len(files), MIN_VARIANTS))
            used |= set(files)
        names = {r['file'] for r in rows}
        for f in sorted(used - names):
            errs.append('%s: in F.FILES of footsteplogic.lua, no csv row' % f)
        for f in sorted(names - used):
            errs.append('%s: csv row in no class of footsteplogic.lua' % f)
    return errs, total


def check():
    rows = read_rows()
    errs, total = problems(rows, OUT, open(LOGIC, encoding='utf-8').read(), open(CREDITS, encoding='utf-8').read())
    if errs:
        print('\n'.join(errs))
        return 1
    classes = logic_files(open(LOGIC, encoding='utf-8').read())
    print('gen_footstep_sfx: %d steps of %d classes from %d recordings, %d bytes: ok'
          % (len(rows), len(classes), len({r['freesound_id'] for r in rows}), total))
    return 0


def fetch(dest):
    """the public HQ preview of every recording, after the page says CC0 (Freesound answers 403 to a burst: retried)"""
    os.makedirs(dest, exist_ok=True)
    done = set()
    for r in read_rows():
        sid = r['freesound_id']
        out = os.path.join(dest, sid + '.ogg')
        if sid in done or os.path.isfile(out):
            continue
        done.add(sid)
        page = ''
        for _ in range(6):
            time.sleep(3)
            page = subprocess.run(['curl', '-sSfL', G.page_url(r)], capture_output=True).stdout.decode('utf-8', 'replace')
            if '<title>' in page:
                break
        if 'creativecommons.org/publicdomain/zero/1.0/' not in page:
            raise SystemExit('%s: the page does not state CC0' % sid)
        prev = re.search(r'(https://cdn\.freesound\.org/previews/\d+/\d+_\d+)-lq\.(?:mp3|ogg)', page).group(1) + '-hq.ogg'
        subprocess.run(['curl', '-sSfL', '-o', out, prev], check=True)
        print('fetched', sid)
    return 0


def loudest_window(cut, parts):
    """(dBFS RMS of the loudest WINDOW_MS window, sample peak dBFS) of a cut through a chain"""
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error'] + cut + ['-af', ','.join(parts), '-ac', '1', '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    w = max(1, int(RATE * WINDOW_MS / 1000))
    sq = np.concatenate([[0.0], np.cumsum(x * x)])
    rms = np.sqrt((sq[w:] - sq[:-w]) / w) if len(x) >= w else np.array([np.sqrt(np.mean(x * x))])
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    return 20 * np.log10(max(float(rms.max()), 1e-9)), 20 * np.log10(max(peak, 1e-9))


def build(src):
    rows = read_rows()
    os.makedirs(OUT, exist_ok=True)
    for r in rows:
        inp = os.path.join(src, r['freesound_id'] + '.ogg')
        cut = ['-ss', '%.3f' % (int(r['start_ms']) / 1000.0), '-t', '%.3f' % (int(r['length_ms']) / 1000.0), '-i', inp]
        channels = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=channels',
                                       '-of', 'csv=p=0', inp], capture_output=True, text=True, check=True).stdout.strip())
        target = float(r['level_db'])
        raw, raw_peak = loudest_window(cut, G.chain(r, channels))
        top = G.PEAK_CEILING - raw_peak + G.MAX_LIMIT
        gain = min(target - raw, top)
        for _ in range(2):
            made, _ = loudest_window(cut, G.chain(r, channels, gain))
            gain = min(gain + (target - made), top)
        if gain > G.MAX_GAIN:
            raise SystemExit('%s: needs %+.1f dB (over %+.1f): the recording is too quiet' % (r['file'], gain, G.MAX_GAIN))
        made, peak = loudest_window(cut, G.chain(r, channels, gain))
        out = os.path.join(OUT, r['file'] + '.ogg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y'] + cut + ['-af', ','.join(G.chain(r, channels, gain)), '-ac', '1',
                        '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '2',
                        out], check=True)
        r['sha256'] = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        r['level_made'] = '%.1f' % made
        print('%-12s source %6.1f dB, gain %+5.1f dB -> %6.1f dB, peak %5.1f dBFS' % (r['file'], raw, gain, made, peak))
    write_rows(rows)
    return check()


def main(argv):
    if '--check' in argv:
        return check()
    if '--fetch' in argv:
        return fetch(argv[argv.index('--fetch') + 1])
    if '--build' in argv:
        return build(argv[argv.index('--build') + 1])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
