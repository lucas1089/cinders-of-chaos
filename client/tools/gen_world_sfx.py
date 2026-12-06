#!/usr/bin/env python3
"""World sounds of game_chaossound (O888): doors by material, chests, crates, drawers, coffins, levers and farm animals,
the short Ogg Vorbis files in client/overlay/modules/game_chaossound/sounds/world/.

Every sound is cut from one Freesound recording whose page states Creative Commons 0 (CC0 1.0). client/tools/
world_sfx_sources.csv records per file the Freesound id, author, title, licence, the cut (start, length), the sample
rate, the fade in, the loudness target and the sha256 of the file made. docs/CREDITS.md "World sounds (O888)" names
every recording (title, author, page, CC0). The originals need a Freesound login to download; the build reads the
public HQ preview of each page (Ogg Vorbis, the same recording), which is what was reviewed.

  python3 -I client/tools/gen_world_sfx.py --check            # the committed files match the csv (no ffmpeg, no download)
  python3 -I client/tools/gen_world_sfx.py --fetch DIR        # downloads the HQ preview of every recording to DIR/<id>.ogg
  python3 -I client/tools/gen_world_sfx.py --build DIR        # cuts the files from DIR/<id>.ogg, writes the sha256 column

The cut, our way: mono (the channels averaged), resampled to the row's rate, the row's start and length, a fade in of
fade_in_ms and a fade out of the last 15 % (at least 60 ms), then set to the row's loudness (integrated, EBU R128, LUFS)
by one measured gain, held under -1 dBFS peak (a short click would otherwise clip). Ogg Vorbis q2, no metadata.

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at the row's
rate (22050 or 44100 Hz), a sound decodes to more than the engine's 100000 byte cache (it would be streamed: a 44100 Hz
sound is at most 1.13 s, a 22050 Hz one 2.26 s), the folder is over MAX_BYTES, a licence is not CC0 1.0, two rows share
a file, a file of soundlogic.lua's world sets has no row or a row is not in a set, or a recording's page is not named in
docs/CREDITS.md. The files are not rebuilt in CI: another ffmpeg build gives other bytes; the hash pins what was reviewed."""
import csv
import hashlib
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
CSV = os.path.join(HERE, 'world_sfx_sources.csv')
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'sounds', 'world')
LOGIC = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'soundlogic.lua')
CREDITS = os.path.join(ROOT, 'docs', 'CREDITS.md')
RATES = (22050, 44100)
MAX_CACHE_BYTES = 100000   # SoundManager::MAX_CACHE_SIZE: a longer sound is streamed (gen_sfx.py)
MAX_BYTES = 600_000
PEAK_CEILING = -1.0
FIELDS = ['file', 'freesound_id', 'author', 'title', 'licence', 'start_ms', 'length_ms', 'rate', 'fade_in_ms', 'lufs', 'lufs_made', 'sha256']
LICENCE = 'CC0 1.0'


def read_rows(path=CSV):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write_rows(rows, path=CSV):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def page_url(row):
    return 'https://freesound.org/people/%s/sounds/%s/' % (row['author'], row['freesound_id'])


def ogg_info(data):
    """(channels, rate, seconds) of an Ogg Vorbis stream, or None when it is not one."""
    if data[:4] != b'OggS' or b'\x01vorbis' not in data[:80]:
        return None
    i = data.index(b'\x01vorbis', 0, 80)
    channels = data[i + 11]
    rate = struct.unpack('<I', data[i + 12:i + 16])[0]
    last = data.rfind(b'OggS')
    granule = struct.unpack('<q', data[last + 6:last + 14])[0]
    return channels, rate, max(0, granule) / float(rate or 1)


def decoded_bytes(seconds, rate, channels=1):
    return int(round(seconds * rate)) * 2 * channels


def world_files(text):
    """the file names of soundlogic.lua's world sets (group 'world')"""
    out = set()
    for line in text.splitlines():
        if "group = 'world'" in line:
            m = re.search(r'files = \{([^}]*)\}', line)
            if m:
                out |= set(re.findall(r"'world/([a-z0-9_]+)'", m.group(1)))
    return out


def fade_out_ms(length_ms):
    return max(60, int(length_ms * 0.15))


def problems(rows, out_dir=OUT, logic_text=None, credits_text=None):
    errs = []
    names = set()
    total = 0
    for r in rows:
        name = r['file']
        if name in names:
            errs.append('%s: two rows' % name)
        names.add(name)
        if r['licence'] != LICENCE:
            errs.append('%s: licence %r is not %s' % (name, r['licence'], LICENCE))
        if not r['freesound_id'].isdigit():
            errs.append('%s: freesound_id %r' % (name, r['freesound_id']))
        rate = int(r['rate'])
        if rate not in RATES:
            errs.append('%s: rate %d (want one of %s)' % (name, rate, RATES))
        if decoded_bytes(int(r['length_ms']) / 1000.0, rate) > MAX_CACHE_BYTES:
            errs.append('%s: a cut of %d ms at %d Hz is over the engine cache' % (name, int(r['length_ms']), rate))
        if credits_text is not None and page_url(r) not in credits_text:
            errs.append('%s: %s is not in docs/CREDITS.md' % (name, page_url(r)))
        path = os.path.join(out_dir, name + '.ogg')
        if not os.path.isfile(path):
            errs.append('%s: no file' % name)
            continue
        data = open(path, 'rb').read()
        total += len(data)
        if hashlib.sha256(data).hexdigest() != r['sha256']:
            errs.append('%s: sha256 differs from the csv' % name)
        info = ogg_info(data)
        if not info:
            errs.append('%s: not an Ogg Vorbis file' % name)
            continue
        ch, frate, secs = info
        if ch != 1 or frate != rate:
            errs.append('%s: %d channel(s) at %d Hz (want mono, %d Hz)' % (name, ch, frate, rate))
        if decoded_bytes(secs, frate, ch) > MAX_CACHE_BYTES:
            errs.append('%s: decodes to %d bytes, over the engine cache of %d (it would be streamed)'
                        % (name, decoded_bytes(secs, frate, ch), MAX_CACHE_BYTES))
    if os.path.isdir(out_dir):
        for f in sorted(os.listdir(out_dir)):
            if f.endswith('.ogg') and f[:-4] not in names:
                errs.append('%s: file has no csv row' % f)
    if total > MAX_BYTES:
        errs.append('world sounds are %d bytes, over %d' % (total, MAX_BYTES))
    if logic_text is not None:
        used = world_files(logic_text)
        for f in sorted(used - names):
            errs.append('%s: in a world set of soundlogic.lua, no csv row' % f)
        for f in sorted(names - used):
            errs.append('%s: csv row in no world set of soundlogic.lua' % f)
    return errs, total


def check():
    rows = read_rows()
    errs, total = problems(rows, OUT, open(LOGIC, encoding='utf-8').read(), open(CREDITS, encoding='utf-8').read())
    if errs:
        print('\n'.join(errs))
        return 1
    print('gen_world_sfx: %d sounds, %d bytes: ok' % (len(rows), total))
    return 0


def fetch(dest):
    """the public HQ preview of every recording (the page's own player file)"""
    os.makedirs(dest, exist_ok=True)
    for sid in sorted({r['freesound_id'] for r in read_rows()}):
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


MAX_GAIN = 32.0   # dB: a recording that needs more is too quiet (its noise floor comes up with it): pick another
MAX_LIMIT = 6.0   # dB the peak limiter may take off a sound's peaks


def chain(r, channels, gain_db=None):
    """the filter chain of a row: mono, rate, fades, then (with a gain) the gain and a peak limiter at PEAK_CEILING"""
    length = int(r['length_ms'])
    parts = ['pan=mono|c0=0.5*c0+0.5*c1' if channels == 2 else 'anull', 'aresample=%d' % int(r['rate'])]
    fin = int(r['fade_in_ms'] or 0)
    if fin:
        parts.append('afade=t=in:st=0:d=%.3f' % (fin / 1000.0))
    fo = fade_out_ms(length)
    parts.append('afade=t=out:st=%.3f:d=%.3f' % ((length - fo) / 1000.0, fo / 1000.0))
    if gain_db is not None:
        parts.append('volume=%.2fdB' % gain_db)
        parts.append('alimiter=limit=%.4f:attack=2:release=40:level=disabled' % (10 ** (PEAK_CEILING / 20.0)))
    return parts


def measure(cut, parts):
    """(integrated LUFS, sample peak dBFS) of a cut through a chain"""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats'] + cut + ['-af', ','.join(parts + ['ebur128=peak=sample']),
                          '-f', 'null', '-'], capture_output=True, text=True, check=True).stderr
    summary = err[err.rfind('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summary).group(1))
    peak = float(re.search(r'Peak:\s+(-?[\d.inf]+) dBFS', summary).group(1))
    return lufs, peak


def build(src):
    rows = read_rows()
    os.makedirs(OUT, exist_ok=True)
    for r in rows:
        inp = os.path.join(src, r['freesound_id'] + '.ogg')
        cut = ['-ss', '%.3f' % (int(r['start_ms']) / 1000.0), '-t', '%.3f' % (int(r['length_ms']) / 1000.0), '-i', inp]
        channels = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=channels',
                                       '-of', 'csv=p=0', inp], capture_output=True, text=True, check=True).stdout.strip())
        target = float(r['lufs'])
        raw, raw_peak = measure(cut, chain(r, channels))
        # the limiter may take at most MAX_LIMIT dB off the peaks: a door slam squashed flat to reach the loudness
        # sounds worse than a slam a little under it (lufs_made records what each file reached)
        top = PEAK_CEILING - raw_peak + MAX_LIMIT
        gain = min(target - raw, top)
        # the limiter takes some loudness back from a sound with sharp peaks: measure again and make it up, twice
        for _ in range(2):
            made, _ = measure(cut, chain(r, channels, gain))
            gain = min(gain + (target - made), top)
        if gain > MAX_GAIN:
            raise SystemExit('%s: needs %+.1f dB (over %+.1f): the recording is too quiet' % (r['file'], gain, MAX_GAIN))
        made, peak = measure(cut, chain(r, channels, gain))
        out = os.path.join(OUT, r['file'] + '.ogg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y'] + cut + ['-af', ','.join(chain(r, channels, gain)), '-ac', '1',
                        '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '2',
                        out], check=True)
        r['sha256'] = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        r['lufs_made'] = '%.1f' % made
        print('%-20s source %6.1f LUFS, gain %+5.1f dB -> %6.1f LUFS, peak %5.1f dBFS' % (r['file'], raw, gain, made, peak))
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
