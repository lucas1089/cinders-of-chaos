#!/usr/bin/env python3
"""Event sounds of game_chaossound (O1036): the moments that had no sound, synthesised here (no recorded audio, no pack audio),
built from the helpers of gen_lootfilter_sounds.py. Mono 22050 Hz, quiet at the start and the end, Ogg Vorbis q4, in
client/overlay/modules/game_chaossound/events/:
  warn_1, warn_2      a boss telegraph on the floor (game_telegraph): two short low-mid pulses, a rising second; a dull edge,
                      not a chime, so it reads as danger over a fight
  potion_1, potion_2  a potion drunk: three or four glugs (a sine that bends down) with small bubbles
  death               your character dies: a low falling tone with a soft noise breath under it
  quest_step          a quest step or objective done: two bright notes a third apart
  quest_done          a quest or chapter done: three rising notes, the last one held
  npc_buy             you bought from an NPC: two coin clinks
  npc_sell            you sold to an NPC: three coin clinks falling into a pile
Every sound is levelled the way the recorded game sounds are (O1036): its loudest 50 ms window (RMS) is set to LEVEL_DB
dBFS, held under PEAK_DB peak; LEVELS records the level of each file as it decodes (written by a build, read by
gen_sound_levels.py), so the mixer of soundlogic.lua sets every set to its loudness in the game.
usage: python3 -I client/tools/gen_event_sounds.py          write the files and print their levels (numpy, ffmpeg, libvorbis)
       python3 -I client/tools/gen_event_sounds.py --check  exit 1 when a file is missing, is no Ogg file, has an odd size,
                                                            lasts too long or has no LEVELS row (no numpy, no ffmpeg)
The output is the same on every run (fixed noise seeds, bitexact encoder flags)."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'events')
RATE = 22050
LEVEL_DB = -12.0
PEAK_DB = -3.0
MIN_BYTES, MAX_BYTES = 1500, 30000
MAX_SECONDS = 1.4   # under the engine cache (100000 decoded bytes: 2.26 s at 22050 Hz mono)
NAMES = ('warn_1', 'warn_2', 'potion_1', 'potion_2', 'death', 'quest_step', 'quest_done', 'npc_buy', 'npc_sell')
# the loudest 50 ms window (dBFS) of each file as decoded (a build prints them; gen_sound_levels.py reads this table)
LEVELS = {
    'warn_1': -12.0, 'warn_2': -12.0, 'potion_1': -12.0, 'potion_2': -12.0, 'death': -12.0, 'quest_step': -12.0,
    'quest_done': -12.0, 'npc_buy': -13.2, 'npc_sell': -14.1,
}


def lib():
    sys.path.insert(0, HERE)  # python -I leaves the script's folder out of sys.path
    import gen_lootfilter_sounds as G
    return G


def pulse(G, np, f0, f1, seconds):
    """a low-mid pulse: a saw-like stack whose pitch glides from f0 to f1, a quick attack and a soft end"""
    t = G.t_axis(seconds)
    freq = f0 + (f1 - f0) * (t / seconds)
    ph = 2 * np.pi * np.cumsum(freq) / RATE
    sig = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.22 * np.sin(3 * ph) + 0.1 * np.sin(5 * ph)
    env = np.minimum(1.0, t / 0.008) * np.exp(-3.5 * t)
    tail = int(RATE * 0.03)
    env[-tail:] *= np.linspace(1, 0, tail)
    return sig * env


def glug(G, np, f0, seconds, seed):
    t = G.t_axis(seconds)
    freq = f0 * (1.0 - 0.45 * t / seconds)
    ph = 2 * np.pi * np.cumsum(freq) / RATE
    body = np.sin(ph) * np.sin(np.pi * t / seconds) ** 1.5
    rng = np.random.default_rng(seed)
    bub = np.zeros(len(t))
    for _ in range(3):
        i = rng.integers(0, max(1, len(t) - 400))
        bf = rng.uniform(900, 1600)
        bt = np.arange(400) / RATE
        bub[i:i + 400] += 0.18 * np.sin(2 * np.pi * bf * (1 + 6 * bt) * bt) * np.exp(-60 * bt)
    return body + bub


def clink(G, np, f, seconds=0.32):
    parts = ((1, 1.0), (2.41, 0.6), (3.89, 0.35), (5.61, 0.2))
    t = G.t_axis(seconds)
    sig = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-(14 + 6 * m) * t) for m, a in parts)
    return sig * G.envelope(len(t), attack=0.001, decay=0.0)


def synth():
    """name -> samples (needs numpy)"""
    import numpy as np
    G = lib()
    tri = ((1, 1.0), (3, 0.11), (5, 0.04))
    s = {}
    s['warn_1'] = G.place(0.42, [(0.0, pulse(G, np, 330, 300, 0.16)), (0.2, pulse(G, np, 330, 300, 0.2))])
    s['warn_2'] = G.place(0.46, [(0.0, pulse(G, np, 294, 280, 0.16)), (0.2, pulse(G, np, 392, 415, 0.24))])
    s['potion_1'] = G.place(0.52, [(0.0, glug(G, np, 260, 0.12, 1)), (0.15, glug(G, np, 230, 0.12, 2)),
                                   (0.31, glug(G, np, 245, 0.15, 3))])
    s['potion_2'] = G.place(0.6, [(0.0, glug(G, np, 290, 0.1, 4)), (0.12, glug(G, np, 250, 0.11, 5)),
                                  (0.26, glug(G, np, 270, 0.1, 6)), (0.4, glug(G, np, 225, 0.16, 7))])
    t = G.t_axis(1.2)
    freq = 220 * np.exp(-1.2 * t)
    ph = 2 * np.pi * np.cumsum(freq) / RATE
    rng = np.random.default_rng(1036)
    breath = np.convolve(rng.uniform(-1, 1, len(t)), np.ones(40) / 40, mode='same') * 0.5
    s['death'] = (np.sin(ph) + 0.35 * np.sin(1.5 * ph) + breath * np.exp(-2.5 * t)) * np.exp(-2.2 * t) * \
        G.envelope(len(t), attack=0.02, decay=0.0)
    s['quest_step'] = G.place(0.6, [(0.0, G.note(987.8, 0.45, 7.0, tri)), (0.1, G.note(1244.5, 0.5, 6.0, tri))])
    s['quest_done'] = G.place(1.1, [(0.0, G.note(784.0, 0.2, 7.0, tri)), (0.14, G.note(987.8, 0.2, 7.0, tri)),
                                    (0.28, G.note(1174.7, 0.8, 3.5, tri))])
    s['npc_buy'] = G.place(0.45, [(0.0, clink(G, np, 2300)), (0.11, clink(G, np, 2650))])
    s['npc_sell'] = G.place(0.6, [(0.0, clink(G, np, 2800)), (0.09, clink(G, np, 2450)), (0.2, clink(G, np, 2100))])
    return s


def level(sig, np):
    """loudest 50 ms window, dBFS"""
    w = int(RATE * 0.05)
    sq = np.concatenate([[0.0], np.cumsum(sig * sig)])
    rms = np.sqrt((sq[w:] - sq[:-w]) / w)
    return 20 * np.log10(max(float(rms.max()), 1e-9))


def scaled(sig, np):
    """the signal set to LEVEL_DB, never over PEAK_DB peak"""
    g = 10 ** ((LEVEL_DB - level(sig, np)) / 20)
    peak = np.max(np.abs(sig)) * g
    if peak > 10 ** (PEAK_DB / 20):
        g *= 10 ** (PEAK_DB / 20) / peak
    return sig * g


def write_wav(path, sig):
    import wave
    import numpy as np
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype('<i2').tobytes())


def ogg_seconds(path):
    data = open(path, 'rb').read()
    i = data.find(b'\x01vorbis')
    rate = struct.unpack('<I', data[i + 12:i + 16])[0] if i >= 0 else None
    last = data.rfind(b'OggS')
    if last < 0 or not rate:
        return None
    return struct.unpack('<q', data[last + 6:last + 14])[0] / float(rate)


def check():
    bad = []
    for name in NAMES:
        path = os.path.join(OUT, name + '.ogg')
        if name not in LEVELS:
            bad.append(name + ': no LEVELS row')
        if not os.path.isfile(path):
            bad.append(name + '.ogg is missing')
            continue
        with open(path, 'rb') as f:
            head = f.read(4)
        size = os.path.getsize(path)
        if head != b'OggS':
            bad.append(name + '.ogg is not an Ogg file')
            continue
        if not MIN_BYTES <= size <= MAX_BYTES:
            bad.append('%s.ogg has %d bytes, expected %d to %d' % (name, size, MIN_BYTES, MAX_BYTES))
        secs = ogg_seconds(path)
        if secs is None or not 0.2 <= secs <= MAX_SECONDS:
            bad.append('%s.ogg lasts %r s, expected 0.2 to %.1f' % (name, secs, MAX_SECONDS))
    for f in sorted(os.listdir(OUT)) if os.path.isdir(OUT) else []:
        if f.endswith('.ogg') and f[:-4] not in NAMES:
            bad.append(f + ' is no sound of this generator')
    for line in bad:
        print('FAIL ' + line)
    if not bad:
        print('event sounds ok (%s)' % ', '.join(NAMES))
    return 1 if bad else 0


def decoded_level(path):
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-'], capture_output=True,
                         check=True).stdout
    return level(np.frombuffer(raw, dtype=np.float32).astype(np.float64), np)


def main(argv):
    if '--check' in argv:
        return check()
    import numpy as np
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        sys.exit('ffmpeg (with libvorbis) is needed to write the .ogg files')
    os.makedirs(OUT, exist_ok=True)
    sounds = synth()
    with tempfile.TemporaryDirectory() as tmp:
        for name in NAMES:
            wav = os.path.join(tmp, name + '.wav')
            write_wav(wav, scaled(sounds[name], np))
            ogg = os.path.join(OUT, name + '.ogg')
            subprocess.run([ffmpeg, '-loglevel', 'error', '-y', '-i', wav, '-map_metadata', '-1', '-fflags', '+bitexact',
                            '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '4', ogg], check=True)
            print('wrote %s %d bytes, level %.1f dBFS (LEVELS %r)' % (os.path.relpath(ogg), os.path.getsize(ogg),
                                                                     decoded_level(ogg), LEVELS.get(name)))
    return check()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
