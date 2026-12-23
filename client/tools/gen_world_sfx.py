#!/usr/bin/env python3
"""World sounds of game_chaossound (O888): doors by material, chests, crates, drawers, coffins, levers and farm animals,
the short Ogg Vorbis files in client/overlay/modules/game_chaossound/sounds/world/.

Every sound is cut from one Freesound recording whose page states Creative Commons 0 (CC0 1.0). client/tools/
world_sfx_sources.csv records per file the Freesound id, author, title, licence, the cut (start, length), the sample
rate, the fade in, the level target, the level made and the sha256 of the file made. docs/CREDITS.md "World sounds (O888)" names
every recording (title, author, page, CC0). The originals need a Freesound login to download; the build reads the
public HQ preview of each page (Ogg Vorbis, the same recording), which is what was reviewed.

  python3 -I client/tools/gen_world_sfx.py --check            # the committed files match the csv (no ffmpeg, no download)
  python3 -I client/tools/gen_world_sfx.py --fetch DIR        # downloads the HQ preview of every recording to DIR/<id>.ogg
  python3 -I client/tools/gen_world_sfx.py --build DIR        # cuts the files from DIR/<id>.ogg, writes the sha256 column

The cut, our way: mono (the channels averaged), resampled to the row's rate, the row's start and length, a fade in of
fade_in_ms and a fade out of the last 15 % (at least 60 ms), then set to the row's level_db (the loudest 50 ms window,
RMS dBFS, O1036: the measure of every game sound; it was -16 LUFS integrated before) by one measured gain, held under -2.5 dBFS peak by a limiter (a short click would otherwise clip), a high-pass at 60 Hz
(or the row's highpass_hz), the files of one set evened to the quietest (EVEN_DB), and the true peak of the DECODED Ogg
held under -2 dBTP (TRUE_PEAK, O1036). Ogg Vorbis q2, no metadata. build_rows is shared with the monster and footstep
sounds.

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
PEAK_CEILING = -2.5   # dBFS of the limiter (sample peak); TRUE_PEAK holds the decoded file
FIELDS = ['file', 'freesound_id', 'author', 'title', 'licence', 'start_ms', 'length_ms', 'rate', 'fade_in_ms', 'highpass_hz',
          'level_db', 'level_made', 'sha256']
LEVEL_RATE = 22050   # the loudest window is measured at this rate (the cuts are 22050 or 44100 Hz)
LICENCE = 'CC0 1.0'
OWN = 'own work'      # a recording of ours (O1091, the Forge): no Freesound page, no entry in docs/CREDITS.md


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
        own = r['licence'] == OWN
        if r['licence'] != LICENCE and not own:
            errs.append('%s: licence %r is not %s' % (name, r['licence'], LICENCE))
        if own and r['freesound_id'] or not own and not r['freesound_id'].isdigit():
            errs.append('%s: freesound_id %r' % (name, r['freesound_id']))
        rate = int(r['rate'])
        if rate not in RATES:
            errs.append('%s: rate %d (want one of %s)' % (name, rate, RATES))
        if decoded_bytes(int(r['length_ms']) / 1000.0, rate) > MAX_CACHE_BYTES:
            errs.append('%s: a cut of %d ms at %d Hz is over the engine cache' % (name, int(r['length_ms']), rate))
        if credits_text is not None and not own and page_url(r) not in credits_text:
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


def fetch_rows(rows, dest):
    """the public HQ preview of every recording of rows, after its page says CC0 (Freesound answers 403 to a burst and to
    its short /s/ address: the author's page is read, each try a few seconds apart)"""
    import time
    os.makedirs(dest, exist_ok=True)
    done = set()
    for r in rows:
        sid = r['freesound_id']
        if not sid:
            continue  # a recording of ours is in no page: a build needs it at hand
        out = os.path.join(dest, sid + '.ogg')
        if sid in done or os.path.isfile(out):
            continue
        done.add(sid)
        page = ''
        for _ in range(6):
            time.sleep(3)
            page = subprocess.run(['curl', '-sSfL', page_url(r)], capture_output=True).stdout.decode('utf-8', 'replace')
            if '<title>' in page:
                break
        if 'creativecommons.org/publicdomain/zero/1.0/' not in page:
            raise SystemExit('%s: the page does not state CC0' % sid)
        prev = re.search(r'(https://cdn\.freesound\.org/previews/\d+/\d+_\d+)-lq\.(?:mp3|ogg)', page).group(1) + '-hq.ogg'
        subprocess.run(['curl', '-sSfL', '-o', out, prev], check=True)
        print('fetched', sid)
    return 0


def fetch(dest):
    """the public HQ preview of every recording (the page's own player file)"""
    return fetch_rows(read_rows(), dest)


MAX_GAIN = 32.0   # dB: a recording that needs more is too quiet (its noise floor comes up with it): pick another
MAX_LIMIT = 4.0   # dB the peak limiter may take off a sound's peaks (6 made the crackle of ice_attack and earth_death, O1036)
HIGHPASS_HZ = 60  # every cut: rumble, handling noise and DC off (a row's highpass_hz may ask more, O1036)
TRUE_PEAK = -2.0  # dBTP of the DECODED Ogg: Vorbis overshoots the limiter's sample peak, so the made file is measured (O1036)
EVEN_DB = 0.5     # the files of one set (chest_1, chest_2) end within this of each other: the quietest one sets the level


def chain(r, channels, gain_db=None, ceiling=None):
    """the filter chain of a row: mono, rate, the high-pass, fades, then (with a gain) the gain and a peak limiter at
    ceiling (dBFS, default PEAK_CEILING)"""
    length = int(r['length_ms'])
    hp = int(r.get('highpass_hz') or 0) or HIGHPASS_HZ
    parts = ['pan=mono|c0=0.5*c0+0.5*c1' if channels == 2 else 'anull', 'aresample=%d' % int(r['rate']),
             'highpass=f=%d:poles=2' % hp]
    low = int(r.get('lowpass_hz') or 0)
    if low:
        parts.append('lowpass=f=%d' % low)
    fin = int(r['fade_in_ms'] or 0)
    if fin:
        parts.append('afade=t=in:st=0:d=%.3f' % (fin / 1000.0))
    fo = fade_out_ms(length)
    parts.append('afade=t=out:st=%.3f:d=%.3f' % ((length - fo) / 1000.0, fo / 1000.0))
    if gain_db is not None:
        parts.append('volume=%.2fdB' % gain_db)
        parts.append('alimiter=limit=%.4f:attack=2:release=40:level=disabled'
                     % (10 ** ((PEAK_CEILING if ceiling is None else ceiling) / 20.0)))
    return parts


def measure(cut, parts):
    """(integrated LUFS, sample peak dBFS) of a cut through a chain"""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats'] + cut + ['-af', ','.join(parts + ['ebur128=peak=sample']),
                          '-f', 'null', '-'], capture_output=True, text=True, check=True).stderr
    summary = err[err.rfind('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+|-inf) LUFS', summary).group(1).replace('-inf', '-70'))
    peak = float(re.search(r'Peak:\s+(-?[\d.inf]+) dBFS', summary).group(1).replace('-inf', '-99'))
    return lufs, peak


def true_peak(path):
    """true peak (dBTP, 4x oversampled) of a file as the engine decodes it"""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True, check=True).stderr
    summary = err[err.rfind('Summary:'):]
    m = re.search(r'True peak:\s+Peak:\s+(-?[\d.]+|-inf)', summary, re.S)
    return float(m.group(1)) if m and m.group(1) != '-inf' else -99.0


def loudness_window(x, rate, window_ms=50):
    """dBFS RMS of the loudest window_ms window of a mono float array"""
    import numpy as np
    x = np.asarray(x, dtype=np.float64)
    w = max(1, int(rate * window_ms / 1000))
    sq = np.concatenate([[0.0], np.cumsum(x * x)])
    rms = np.sqrt((sq[w:] - sq[:-w]) / w) if len(x) >= w else np.array([np.sqrt(np.mean(x * x)) if len(x) else 0.0])
    return 20 * np.log10(max(float(rms.max()), 1e-9))


def window_measure(rate, window_ms=50):
    """a measure(cut, parts) -> (loudest window dBFS, sample peak dBFS) for rows cut at rate"""
    def m(cut, parts):
        import numpy as np
        raw = subprocess.run(['ffmpeg', '-v', 'error'] + cut + ['-af', ','.join(parts), '-ac', '1', '-ar', str(rate),
                              '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
        peak = float(np.max(np.abs(x))) if len(x) else 0.0
        return loudness_window(x, rate, window_ms), 20 * np.log10(max(peak, 1e-9))
    return m


def set_of(name):
    """the set a file belongs to: chest_2 -> chest, undead_attack_3 -> undead_attack, animal_cow -> animal_cow"""
    m = re.match(r'(.+)_\d+$', name)
    return m.group(1) if m else name


def encode(cut, parts, out):
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + cut + ['-af', ','.join(parts), '-ac', '1',
                    '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '2',
                    out], check=True)


def cut_of(src, r):
    inp = os.path.join(src, r['freesound_id'] + '.ogg')
    channels = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=channels',
                                   '-of', 'csv=p=0', inp], capture_output=True, text=True, check=True).stdout.strip())
    cut = ['-ss', '%.3f' % (int(r['start_ms']) / 1000.0), '-t', '%.3f' % (int(r['length_ms']) / 1000.0), '-i', inp]
    return cut, channels


def build_rows(rows, src, out_dir, measure_fn, target_key, made_key, ceiling=None, fmt='%.1f', max_gain=MAX_GAIN):
    """cut, level and write every row (O1036, shared by the world, monster and footstep sounds):
    1. the gain that takes the cut to the row's target (measure_fn: LUFS or the loudest window), the limiter taking at
       most MAX_LIMIT dB off the peaks;
    2. each file is written, decoded and its true peak measured; over TRUE_PEAK the gain comes down and it is written again;
    3. then the files of one set (set_of) are evened as decoded: none above the quietest one + EVEN_DB.
    Writes the sha256 and made_key columns into rows; returns the printed report lines."""
    ceil = PEAK_CEILING if ceiling is None else ceiling
    plan = {}
    for r in rows:
        cut, channels = cut_of(src, r)
        target = float(r[target_key])
        raw, raw_peak = measure_fn(cut, chain(r, channels))
        top = ceil - raw_peak + MAX_LIMIT
        gain = min(target - raw, top)
        for _ in range(2):
            made, _ = measure_fn(cut, chain(r, channels, gain, ceil))
            gain = min(gain + (target - made), top)
        if gain > max_gain:
            raise SystemExit('%s: needs %+.1f dB (over %+.1f): the recording is too quiet' % (r['file'], gain, max_gain))
        made, _ = measure_fn(cut, chain(r, channels, gain, ceil))
        plan[r['file']] = [cut, channels, raw, gain, made]
    os.makedirs(out_dir, exist_ok=True)

    def write(r, gain):
        cut, channels = plan[r['file']][0], plan[r['file']][1]
        out = os.path.join(out_dir, r['file'] + '.ogg')
        lim = ceil
        for _ in range(6):
            encode(cut, chain(r, channels, gain, lim), out)
            tp = true_peak(out)
            if tp <= TRUE_PEAK:
                break
            # the limiter holds the sample peak, so the gain alone would not move a limited file: both come down
            gain -= (tp - TRUE_PEAK) + 0.2
            lim -= (tp - TRUE_PEAK) + 0.2
        else:
            raise SystemExit('%s: true peak %.1f dBTP stays over %.1f' % (r['file'], tp, TRUE_PEAK))
        made, _ = measure_fn(['-i', out], ['anull'])
        return gain, made, tp, out

    done = {}
    for r in rows:
        done[r['file']] = write(r, plan[r['file']][3])
    # the files of one set: none more than EVEN_DB over the quietest (as decoded, after the true peak pass)
    reach = {}
    for name, d in done.items():
        k = set_of(name)
        reach[k] = min(reach.get(k, 99.0), d[1])
    for r in rows:
        gain, made, tp, out = done[r['file']]
        cap = reach[set_of(r['file'])] + EVEN_DB
        for _ in range(3):
            if made <= cap:
                break
            gain, made, tp, out = write(r, gain - (made - cap) - 0.1)
        done[r['file']] = (gain, made, tp, out)
    lines = []
    for r in rows:
        gain, made, tp, out = done[r['file']]
        with open(out, 'rb') as f:
            r['sha256'] = hashlib.sha256(f.read()).hexdigest()
        r[made_key] = fmt % made
        lines.append('%-22s source %6.1f, gain %+5.1f dB -> %6.1f, true peak %5.1f dBTP'
                     % (r['file'], plan[r['file']][2], gain, made, tp))
    return lines


def build(src):
    rows = read_rows()
    for line in build_rows(rows, src, OUT, window_measure(LEVEL_RATE), 'level_db', 'level_made'):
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
