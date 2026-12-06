#!/usr/bin/env python3
"""Monster sounds of game_chaossound (O891): attack, hurt, death and idle of each monster family, the short Ogg Vorbis
files in client/overlay/modules/game_chaossound/sounds/monsters/<family>_<event>.ogg.

Every sound is cut from one Freesound recording whose page states Creative Commons 0 (CC0 1.0), the way of the world
sounds (gen_world_sfx.py, O888, whose cut and checks this script shares). client/tools/monster_sfx_sources.csv records
per file the Freesound id, author, title, licence, the cut (start, length), the rate, the fade in, the loudness target
and the sha256 of the file made. docs/CREDITS.md "Monster sounds (O891)" names every recording (title, author, page,
CC0). The originals need a Freesound login; the build reads the public HQ preview of each page (the same recording).

  python3 -I client/tools/gen_monster_sfx.py --check            # the committed files match the csv (no ffmpeg, no download)
  python3 -I client/tools/gen_monster_sfx.py --fetch DIR        # the HQ preview of every recording to DIR/<id>.ogg
  python3 -I client/tools/gen_monster_sfx.py --build DIR        # cuts the files from DIR/<id>.ogg, writes the sha256 column

The cut: mono, 22050 Hz, the row's start and length, fades, -16 LUFS integrated (a sound under 400 ms has no integrated loudness: its peak goes to -3 dBFS) (one measured gain, a peak limiter at
-1 dBFS that may take at most 6 dB), Ogg Vorbis q2, no metadata (gen_world_sfx.chain / measure).

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at the row's
rate, a sound decodes past the engine's 100000 byte cache, the folder is over MAX_BYTES, a licence is not CC0 1.0, two
rows share a file, a file of soundlogic.lua's families (S.FAMILIES x attack / hurt / death, S.IDLE_FAMILIES x idle) has
no row or a row names no such file, or a recording's page is not in docs/CREDITS.md."""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_world_sfx as G  # noqa: E402

ROOT = G.ROOT
CSV = os.path.join(HERE, 'monster_sfx_sources.csv')
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'sounds', 'monsters')
LOGIC = G.LOGIC
CREDITS = G.CREDITS
RATE = 22050
MAX_BYTES = 700_000
SHORT_LUFS = -60.0   # a measured loudness under this: the sound is shorter than one 400 ms block
SHORT_PEAK = -3.0    # dBFS peak of such a sound


def lua_list(text, name):
    m = re.search(r'S\.%s = \{([^}]*)\}' % name, text)
    return re.findall(r"'([a-z]+)'", m.group(1)) if m else []


def monster_files(text):
    """the file names soundlogic.lua's monster sets use"""
    out = set()
    for fam in lua_list(text, 'FAMILIES'):
        for ev in ('attack', 'hurt', 'death'):
            out.add('%s_%s' % (fam, ev))
    for fam in lua_list(text, 'IDLE_FAMILIES'):
        out.add('%s_idle' % fam)
    return out


def problems(rows, out_dir=OUT, logic_text=None, credits_text=None):
    errs, total = G.problems(rows, out_dir, None, credits_text)
    for r in rows:
        if int(r['rate']) != RATE:
            errs.append('%s: rate %s (monster sounds are %d Hz)' % (r['file'], r['rate'], RATE))
    errs = [e for e in errs if not e.startswith('world sounds are')]
    if total > MAX_BYTES:
        errs.append('monster sounds are %d bytes, over %d' % (total, MAX_BYTES))
    if logic_text is not None:
        used = monster_files(logic_text)
        names = {r['file'] for r in rows}
        for f in sorted(used - names):
            errs.append('%s: a monster set of soundlogic.lua, no csv row' % f)
        for f in sorted(names - used):
            errs.append('%s: csv row of no monster set of soundlogic.lua' % f)
    return errs, total


def check():
    rows = G.read_rows(CSV)
    errs, total = problems(rows, OUT, open(LOGIC, encoding='utf-8').read(), open(CREDITS, encoding='utf-8').read())
    if errs:
        print('\n'.join(errs))
        return 1
    print('gen_monster_sfx: %d sounds from %d recordings, %d bytes: ok' % (len(rows), len({r['freesound_id'] for r in rows}), total))
    return 0


def fetch(dest):
    os.makedirs(dest, exist_ok=True)
    for sid in sorted({r['freesound_id'] for r in G.read_rows(CSV)}):
        out = os.path.join(dest, sid + '.ogg')
        if os.path.isfile(out):
            continue
        page = subprocess.run(['curl', '-sSfL', 'https://freesound.org/s/%s/' % sid], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        if 'creativecommons.org/publicdomain/zero/1.0/' not in page:
            raise SystemExit('%s: the page does not state CC0' % sid)
        prev = re.search(r'(https://cdn\.freesound\.org/previews/\d+/\d+_\d+)-lq\.mp3', page).group(1) + '-hq.ogg'
        subprocess.run(['curl', '-sSfL', '-o', out, prev], check=True)
        print('fetched', sid)
    return 0


def build(src):
    rows = G.read_rows(CSV)
    os.makedirs(OUT, exist_ok=True)
    for r in rows:
        inp = os.path.join(src, r['freesound_id'] + '.ogg')
        cut = ['-ss', '%.3f' % (int(r['start_ms']) / 1000.0), '-t', '%.3f' % (int(r['length_ms']) / 1000.0), '-i', inp]
        channels = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=channels',
                                       '-of', 'csv=p=0', inp], capture_output=True, text=True, check=True).stdout.strip())
        target = float(r['lufs'])
        raw, raw_peak = G.measure(cut, G.chain(r, channels))
        top = G.PEAK_CEILING - raw_peak + G.MAX_LIMIT
        if raw < SHORT_LUFS:
            # under 400 ms the integrated loudness has no gated block: the peak is set to SHORT_PEAK instead
            gain = SHORT_PEAK - raw_peak
        else:
            gain = min(target - raw, top)
            for _ in range(2):
                made, _ = G.measure(cut, G.chain(r, channels, gain))
                gain = min(gain + (target - made), top)
        if gain > G.MAX_GAIN:
            raise SystemExit('%s: needs %+.1f dB (over %+.1f): the recording is too quiet' % (r['file'], gain, G.MAX_GAIN))
        made, peak = G.measure(cut, G.chain(r, channels, gain))
        out = os.path.join(OUT, r['file'] + '.ogg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y'] + cut + ['-af', ','.join(G.chain(r, channels, gain)), '-ac', '1',
                        '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '2',
                        out], check=True)
        r['sha256'] = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        r['lufs_made'] = ('peak %d' % SHORT_PEAK) if raw < SHORT_LUFS else '%.1f' % made
        print('%-18s source %6.1f LUFS, gain %+5.1f dB -> %6.1f LUFS, peak %5.1f dBFS' % (r['file'], raw, gain, made, peak))
    G.write_rows(rows, CSV)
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
