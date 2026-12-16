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

The cut: mono, 22050 Hz, the row's start and length, the 60 Hz high-pass, fades, then levelled by the loudest 50 ms
window (RMS, dBFS) to the row's level_db (O1036: a yelp and a long growl of the same LUFS do not sound alike loud; the
window is what a hit, a step and a voice are matched by), one measured gain, a peak limiter, the cuts of one event evened
and the true peak of the decoded Ogg under -2 dBTP (gen_world_sfx.build_rows). Ogg Vorbis q2, no metadata.

--check fails when a csv row has no file, a file has no row, a hash differs, a file is not mono Ogg Vorbis at the row's
rate, a sound decodes past the engine's 100000 byte cache, the folder is over MAX_BYTES, a licence is not CC0 1.0, two
rows share a file, a file of soundlogic.lua's families (S.FAMILIES x attack / hurt / death, S.IDLE_FAMILIES x idle) has
no row or a row names no such file, or a recording's page is not in docs/CREDITS.md."""
import csv
import os
import re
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
FIELDS = ['file', 'freesound_id', 'author', 'title', 'licence', 'start_ms', 'length_ms', 'rate', 'fade_in_ms', 'highpass_hz',
          'level_db', 'level_made', 'sha256']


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
    m = re.search(r'S\.MONSTER_CUTS = \{([^}]*)\}', text)
    for name, n in re.findall(r'([a-z]+_[a-z]+) = (\d+)', m.group(1) if m else ''):
        if name in out:
            for i in range(2, int(n) + 1):
                out.add('%s_%d' % (name, i))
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
    return G.fetch_rows(G.read_rows(CSV), dest)


def write_rows(rows, path=CSV):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def build(src):
    rows = G.read_rows(CSV)
    for line in G.build_rows(rows, src, OUT, G.window_measure(RATE), 'level_db', 'level_made'):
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
