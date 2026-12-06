#!/usr/bin/env python3
"""Heavy hit layer of game_chaossound (O872, combat feel; client/MANIFEST.md "Game sound"). A low thump played under your critical
hits and killing blows, on top of the crit / kill sound. Synthesised here (no recorded audio, no pack audio): a sine that falls
from about 120 Hz to 40 Hz with a fast attack and an exponential tail, a sub-octave under it and a very short filtered click
at the front (fixed seed, so the same bytes every run). Mono 22050 Hz, quiet at the end (no click), peak 0.7, written as Ogg
Vorbis (the only format the client's sound manager reads). Three variants, so a run of kills is no machine gun:
  heavy_1.ogg   the plain thump
  heavy_2.ogg   a little lower and longer
  heavy_3.ogg   a little higher and tighter
They go in client/overlay/modules/game_chaossound/synth/ (not sounds/: that folder holds the recorded picks of gen_sfx.py and
its csv).
usage: python3 -I client/tools/gen_heavy_hit_sounds.py          write the files (needs numpy and ffmpeg with libvorbis)
       python3 -I client/tools/gen_heavy_hit_sounds.py --check  exit 1 when a file is missing, is no Ogg file, has an odd size or
                                                                 decodes longer than MAX_SECONDS (no numpy, no ffmpeg)"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaossound', 'synth')
NAMES = ('heavy_1', 'heavy_2', 'heavy_3')
RATE = 22050
PEAK = 0.7
MAX_SECONDS = 0.6
MIN_BYTES, MAX_BYTES = 1500, 20000
# name -> (start Hz, end Hz, seconds, tail decay, sub level, click level)
SPECS = {
    'heavy_1': (120.0, 42.0, 0.42, 9.0, 0.45, 0.25),
    'heavy_2': (105.0, 36.0, 0.50, 7.5, 0.55, 0.20),
    'heavy_3': (138.0, 50.0, 0.34, 11.5, 0.35, 0.30),
}


def thump(f0, f1, seconds, decay, sub, click, seed):
    """samples of one thump (needs numpy)"""
    import numpy as np
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    # the pitch falls exponentially from f0 to f1 over the first 60 % of the sound, then stays
    k = np.log(f1 / f0) / (0.6 * seconds)
    freq = np.where(t < 0.6 * seconds, f0 * np.exp(k * t), f1)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    body = np.sin(phase) + sub * np.sin(0.5 * phase)
    env = np.exp(-decay * t)
    a = int(RATE * 0.003)
    env[:a] *= np.linspace(0, 1, a)
    tail = int(RATE * 0.03)
    env[-tail:] *= np.linspace(1, 0, tail)
    sig = body * env
    # the click: 6 ms of seeded noise through a one-pole low pass, faded out
    rng = np.random.RandomState(seed)
    m = int(RATE * 0.006)
    noise = rng.uniform(-1, 1, m)
    lp = np.zeros(m)
    for i in range(1, m):
        lp[i] = lp[i - 1] + 0.35 * (noise[i] - lp[i - 1])
    sig[:m] += click * lp * np.linspace(1, 0, m)
    return sig


def synth():
    return {name: thump(*SPECS[name], seed=1000 + i) for i, name in enumerate(NAMES)}


def write_wav(path, sig):
    import wave
    import numpy as np
    sig = sig / max(1e-9, np.max(np.abs(sig))) * PEAK
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((sig * 32767).astype('<i2').tobytes())


def ogg_seconds(path):
    """length from the last Ogg page's granule position and the identification header's rate (no decoder needed)"""
    data = open(path, 'rb').read()
    rate = None
    i = data.find(b'\x01vorbis')
    if i >= 0:
        rate = struct.unpack('<I', data[i + 12:i + 16])[0]
    last = data.rfind(b'OggS')
    if last < 0 or not rate:
        return None
    granule = struct.unpack('<q', data[last + 6:last + 14])[0]
    return granule / float(rate)


def check():
    bad = []
    for name in NAMES:
        path = os.path.join(OUT, name + '.ogg')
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
    extra = sorted(f for f in os.listdir(OUT) if f.endswith('.ogg') and f[:-4] not in NAMES) if os.path.isdir(OUT) else []
    for f in extra:
        bad.append(f + ' is no file of this generator')
    for line in bad:
        print('FAIL ' + line)
    if not bad:
        print('heavy hit sounds ok (%s)' % ', '.join(NAMES))
    return 1 if bad else 0


def main(argv):
    if '--check' in argv:
        return check()
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        sys.exit('ffmpeg (with libvorbis) is needed to write the .ogg files')
    os.makedirs(OUT, exist_ok=True)
    sounds = synth()
    with tempfile.TemporaryDirectory() as tmp:
        for name in NAMES:
            wav = os.path.join(tmp, name + '.wav')
            write_wav(wav, sounds[name])
            ogg = os.path.join(OUT, name + '.ogg')
            subprocess.run([ffmpeg, '-loglevel', 'error', '-y', '-i', wav, '-map_metadata', '-1', '-fflags', '+bitexact',
                            '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', '4', ogg], check=True)
            print('wrote', os.path.relpath(ogg), os.path.getsize(ogg), 'bytes')
    return check()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
