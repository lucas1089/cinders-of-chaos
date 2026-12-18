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
loudest 50 ms window of the cut (RMS, dBFS) is set to the row's level_db by one gain, held under -3 dBFS peak by a
limiter (gen_world_sfx.chain), the 60 Hz high-pass, the steps of one class evened to the quietest and the true peak of
the decoded Ogg under -2 dBTP (gen_world_sfx.build_rows, O1036); Ogg Vorbis q2, no metadata. --build needs ffmpeg and numpy.

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at 22050 Hz,
a sound decodes past the engine's 100000 byte cache, a step is longer than MAX_STEP_MS, the folder is over MAX_BYTES, a
licence is not CC0 1.0, two rows share a file, a class of footsteplogic.lua's F.FILES has fewer than two files, a file
of F.FILES has no row or a row names no such file, or a recording's page is not in docs/CREDITS.md."""
import csv
import math
import os
import re
import sys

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
FIELDS = ['file', 'freesound_id', 'author', 'title', 'licence', 'start_ms', 'length_ms', 'rate', 'fade_in_ms', 'highpass_hz',
          'level_db', 'level_made', 'sha256']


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
        errs += gain_problems(rows, sets, class_gains(logic_text))
    return errs, total


OWN_DB = -26.5   # own step at the default slider (60) and the normal channel (O1036; footsteplogic.lua F.CLASS_GAIN)
OWN_TOL = 0.6    # dB a class may sit off it (a class at gain 1 may be under it: a quiet recording)


def class_gains(text):
    m = re.search(r'F\.CLASS_GAIN = \{([^}]*)\}', text)
    return {k: float(v) for k, v in re.findall(r'([a-z]+) = ([0-9.]+)', m.group(1))} if m else {}


def gain_problems(rows, sets, gains):
    """F.CLASS_GAIN holds every class at OWN_DB: the class's level (median level_made) + its gain + the slider at 60"""
    errs = []
    level = {r['file']: float(r['level_made']) for r in rows if (r.get('level_made') or '').strip()}
    slider = 20 * math.log10(0.6 ** 1.5)
    for cls, files in sorted(sets.items()):
        got = sorted(level[f] for f in files if f in level)
        if not got:
            continue
        g = gains.get(cls)
        if not g or g <= 0 or g > 1:
            errs.append('%s: no F.CLASS_GAIN in 0..1 in footsteplogic.lua' % cls)
            continue
        own = got[len(got) // 2] + 20 * math.log10(g) + slider
        if own > OWN_DB + OWN_TOL or (own < OWN_DB - OWN_TOL and g < 1):
            want = min(1.0, 10 ** ((OWN_DB - slider - got[len(got) // 2]) / 20))
            errs.append('%s: own step at %.1f dB, not %.1f: F.CLASS_GAIN %.2f (set it to %.2f)' % (cls, own, OWN_DB, g, want))
    return errs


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
    """the public HQ preview of every recording, after the page says CC0 (gen_world_sfx.fetch_rows)"""
    return G.fetch_rows(read_rows(), dest)


MAX_GAIN = 40.0       # dB: two quiet grass recordings need more than the 32 of the world sounds; a step is short
PEAK_CEILING = -3.0   # dBFS of the limiter: a step heard a thousand times an hour stays soft at its top (O1036)


def build(src):
    rows = read_rows()
    for line in G.build_rows(rows, src, OUT, G.window_measure(RATE, WINDOW_MS), 'level_db', 'level_made', PEAK_CEILING,
                             max_gain=MAX_GAIN):
        print(line)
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
