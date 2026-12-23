#!/usr/bin/env python3
"""Game sounds of game_chaossound (O238): the short Ogg Vorbis files in client/overlay/modules/game_chaossound/sounds/.

Most sounds are picks from four CC0 sound packs (docs/CREDITS.md, internal labels "sfx impact", "sfx rpg",
"sfx interface", "sfx scifi"; licence checked in each pack's own licence text: Creative Commons Zero). Rows of pack
"freesound" (O1036: the fire and death spells) are cut from one Freesound recording each whose page states CC0 (source =
the Freesound id, author and title recorded, the page named in docs/CREDITS.md "Sounds"). client/tools/sfx_sources.csv
records the pick, the cut (start_ms, trim_ms), the level target and the level made and the sha256 of the file made.

The level (O1036): the loudest 50 ms window (RMS, dBFS) of each file is set to the row's level_db, the way the
footsteps and monster voices are levelled (gen_world_sfx.build_rows): a 60 Hz high-pass, one measured gain, a peak
limiter at -2.5 dBFS, the files of one set evened to the quietest, the true peak of the DECODED Ogg under -2 dBTP. A
peak level (the rule before O1036) set a short hit 10 dB under a footstep of the same peak; the window does not.

  python3 -I client/tools/gen_sfx.py --check                      # the committed files match the csv (no ffmpeg)
  python3 -I client/tools/gen_sfx.py --fetch DIR                  # the HQ preview of every freesound row to DIR/<id>.ogg
  python3 -I client/tools/gen_sfx.py --packs DIR --freesound DIR  # build from the packs (DIR/impact, DIR/rpg,
                                                                  # DIR/interface, DIR/scifi) and the Freesound previews
  python3 -I client/tools/gen_sfx.py --relevel --freesound DIR    # no packs at hand: the committed pack files are the
                                                                  # source (already cut and filtered), levelled again

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at 44100 Hz,
a sound is longer than MAX_SECONDS (or decodes to more than the engine's 100000 byte cache), the folder is over MAX_BYTES,
a level column is not a number, or a freesound row's page is not in docs/CREDITS.md. The files are not rebuilt in CI:
another ffmpeg build gives other bytes; the hash pins what was reviewed. --build needs ffmpeg with libvorbis and numpy."""
import csv
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_world_sfx as G  # noqa: E402

CSV = os.path.join(HERE, 'sfx_sources.csv')
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'sounds')
CREDITS = G.CREDITS
RATE = 44100
MAX_SECONDS = 1.1
# The engine (SoundManager) keeps a sound in a preloaded buffer only when it is at most MAX_CACHE_SIZE = 100000 bytes decoded
# (16 bit PCM). A longer one is streamed through 4 refilled buffers per play, which failed in the field ("unable to refill
# audio buffer", OpenAL Invalid Name / Out of Memory, a source that never ended). Mono 44100 Hz is 88200 bytes a second.
MAX_CACHE_BYTES = 100000
MAX_BYTES = 1_000_000
FIELDS = ['file', 'pack', 'source', 'author', 'title', 'start_ms', 'trim_ms', 'lowpass_hz', 'level_db', 'level_made', 'sha256']
PACK_DIR = {'sfx impact': 'impact', 'sfx rpg': 'rpg', 'sfx interface': 'interface', 'sfx scifi': 'scifi'}
FREESOUND = 'freesound'
OWN = 'own'  # a recording of ours (O1091, the Forge): no source page


def read_rows():
    with open(CSV, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write_rows(rows):
    with open(CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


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


def page_url(r):
    return 'https://freesound.org/people/%s/sounds/%s/' % (r['author'], r['source'])


def problems(rows, out_dir=OUT, credits_text=None):
    errs = []
    names = set()
    total = 0
    for r in rows:
        name = r['file']
        names.add(name + '.ogg')
        for k in ('level_db', 'level_made'):
            try:
                float(r[k])
            except (TypeError, ValueError):
                errs.append('%s: %s %r is not a number' % (name, k, r.get(k)))
        if r['pack'] == FREESOUND:
            if not r['source'].isdigit() or not r['author']:
                errs.append('%s: a freesound row needs the id and the author' % name)
            elif credits_text is not None and page_url(r) not in credits_text:
                errs.append('%s: %s is not in docs/CREDITS.md' % (name, page_url(r)))
        elif r['pack'] == OWN:
            if r['source']:
                errs.append('%s: a row of ours has no source' % name)
        elif r['pack'] not in PACK_DIR:
            errs.append('%s: pack %r' % (name, r['pack']))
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
        ch, rate, secs = info
        if ch != 1 or rate != RATE:
            errs.append('%s: %d channel(s) at %d Hz (want mono, %d Hz)' % (name, ch, rate, RATE))
        if secs > MAX_SECONDS:
            errs.append('%s: %.2f s is over %.1f s' % (name, secs, MAX_SECONDS))
        if int(round(secs * rate)) * 2 * ch > MAX_CACHE_BYTES:
            errs.append('%s: decodes to %d bytes, over the engine cache of %d (it would be streamed)'
                        % (name, int(round(secs * rate)) * 2 * ch, MAX_CACHE_BYTES))
    if os.path.isdir(out_dir):
        for f in sorted(os.listdir(out_dir)):
            if f.endswith('.ogg') and f not in names:
                errs.append('%s: file has no csv row' % f)
    if total > MAX_BYTES:
        errs.append('sounds are %d bytes, over %d' % (total, MAX_BYTES))
    return errs, total


def check():
    rows = read_rows()
    errs, total = problems(rows, OUT, open(CREDITS, encoding='utf-8').read())
    if errs:
        print('\n'.join(errs))
        return 1
    print('gen_sfx: %d sounds, %d bytes: ok' % (len(rows), total))
    return 0


def fetch(dest):
    rows = [dict(r, freesound_id=r['source']) for r in read_rows() if r['pack'] == FREESOUND]
    return G.fetch_rows(rows, dest)


def seconds_of(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def build(packs=None, freesound=None):
    """packs None: the committed pack files are the source (--relevel)"""
    rows = read_rows()
    tmp = tempfile.mkdtemp(prefix='gen_sfx_')
    try:
        work = []
        for r in rows:
            src = os.path.join(tmp, r['file'] + '.ogg')
            t = {'file': r['file'], 'freesound_id': r['file'], 'rate': str(RATE), 'fade_in_ms': '0', 'start_ms': '0',
                 'level_db': r['level_db']}
            if r['pack'] == FREESOUND:
                if not freesound:
                    raise SystemExit('%s: a freesound row needs --freesound DIR' % r['file'])
                shutil.copyfile(os.path.join(freesound, r['source'] + '.ogg'), src)
                t['start_ms'] = r['start_ms'] or '0'
                t['fade_in_ms'] = '3'
                t['lowpass_hz'] = r['lowpass_hz']
                t['length_ms'] = r['trim_ms']
            elif packs and r['pack'] in PACK_DIR:
                d = os.path.join(packs, PACK_DIR[r['pack']])
                p = os.path.join(d, 'Audio', r['source'] + '.ogg')
                shutil.copyfile(p if os.path.isfile(p) else os.path.join(d, r['source'] + '.ogg'), src)
                t['lowpass_hz'] = r['lowpass_hz']
                t['length_ms'] = r['trim_ms'] if int(r['trim_ms'] or 0) else str(int(seconds_of(src) * 1000))
            else:
                # the committed file: already cut, faded and filtered; only the level changes
                shutil.copyfile(os.path.join(OUT, r['file'] + '.ogg'), src)
                t['length_ms'] = str(int(seconds_of(src) * 1000))
            t['length_ms'] = str(min(int(t['length_ms']), int(MAX_SECONDS * 1000)))
            work.append(t)
        for line in G.build_rows(work, tmp, OUT, G.window_measure(RATE), 'level_db', 'level_made'):
            print(line)
        for r, t in zip(rows, work):
            r['sha256'] = t['sha256']
            r['level_made'] = t['level_made']
    finally:
        shutil.rmtree(tmp)
    write_rows(rows)
    return check()


def arg(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def main(argv):
    if '--check' in argv:
        return check()
    if '--fetch' in argv:
        return fetch(arg(argv, '--fetch'))
    if '--packs' in argv:
        return build(arg(argv, '--packs'), arg(argv, '--freesound'))
    if '--relevel' in argv:
        return build(None, arg(argv, '--freesound'))
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
