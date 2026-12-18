#!/usr/bin/env python3
"""Biome ambience loops of game_chaosambience (O891): thirteen quiet beds synthesised here, our own work (no samples, no
recorded audio).

  crypt    a low stone rumble, a slow moan of air, far drips in a long echo
  cave     close and far drips in a wet echo, a deep rumble, a soft draught
  forest   leaves in a breeze that comes and goes, small birds, a cricket now and then
  swamp    frogs, a thin insect drone, mud bubbles, still air
  desert   a dry wind that rises and falls, blown sand
  snow     a cold wind with a whistle in it, fine snow hiss
  lava     a deep roar, crackling rock, slow bubbling
  sky      high thin air, slow glass chimes far apart
  town     a far crowd murmur, a smith's hammer in the distance, a bird
  shore    waves that roll in and pull back, gulls far off
  hell     a furnace roar under the floor, slow low groans, chains and crackle far off (O1036)
  void     almost nothing: a wide low hum that drifts, a thin airy shimmer, rare soft tones that fall (O1036)
  plains   an open breeze over grass, a far bird now and then, crickets in the grass (O1036)

Everything is rendered circular: filtered noise is shaped in the frequency domain of the whole loop, slow swells are
whole numbers of cycles of the loop, events that run past the end wrap to the start and the echo is a circular
convolution, so the last sample flows into the first and the engine can loop the file with no seam. Each loop is
measured with ffmpeg's EBU R128 meter and set to TARGET_LUFS (quiet: the music plays over it), sample peaks under
PEAK_DB, stereo RATE Hz, Ogg Vorbis (libvorbis, bitexact, quality QUALITY).

  python3 -I client/tools/gen_ambience.py --check    # the committed files match client/tools/ambience_sources.csv (no numpy,
                                                     # no ffmpeg): hash, stereo, rate, length, loudness, total size, recipe,
                                                     # one loop per biome of ambiencelogic.lua
  python3 -I client/tools/gen_ambience.py --build    # writes the .ogg files and the csv (needs numpy and ffmpeg)
  python3 -I client/tools/gen_ambience.py --build --only cave --wav DIR   # one loop, also the PCM as a .wav in DIR

The synthesis is deterministic (fixed seeds), but another ffmpeg or numpy build can give other bytes, so CI does not
rebuild: the csv pins the reviewed files and the recipe column (sha256 of this script) fails --check when the script
changed after the last build."""
import csv
import hashlib
import os
import re
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, 'ambience_sources.csv')
MODULE = os.path.join(HERE, '..', 'overlay', 'modules', 'game_chaosambience')
OUT = os.path.join(MODULE, 'ambience')
LOGIC = os.path.join(MODULE, 'ambiencelogic.lua')
RATE = 22050
QUALITY = '0'
MIN_SECONDS, MAX_SECONDS = 20.0, 40.0
MAX_BYTES = 2_500_000
TARGET_LUFS = -24.0
LUFS_TOL = 1.0
PEAK_DB = -3.0
FIELDS = ['file', 'biome', 'seconds', 'lufs', 'peak_db', 'recipe', 'sha256']

# biome: (seconds, seed)
LOOPS = {
    'crypt': (32, 11), 'cave': (30, 12), 'forest': (36, 13), 'swamp': (32, 14), 'desert': (30, 15),
    'snow': (30, 16), 'lava': (28, 17), 'sky': (36, 18), 'town': (34, 19), 'shore': (32, 20),
    'hell': (30, 21), 'void': (36, 22), 'plains': (34, 23),
}


def recipe():
    return hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()[:16]


# ---------------------------------------------------------------- --check (standard library only)
def read_rows():
    with open(CSV, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def logic_biomes(text=None):
    """the biome list of ambiencelogic.lua (A.BIOMES)"""
    if text is None:
        text = open(LOGIC, encoding='utf-8').read()
    m = re.search(r'A\.BIOMES\s*=\s*\{([^}]*)\}', text)
    return re.findall(r"'([a-z]+)'", m.group(1)) if m else []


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


def problems(rows, out_dir=OUT, biomes=None, want_recipe=None):
    errs = []
    names = set()
    total = 0
    biomes = logic_biomes() if biomes is None else biomes
    want_recipe = recipe() if want_recipe is None else want_recipe
    for r in rows:
        name = r['file']
        names.add(name + '.ogg')
        if name != 'amb_' + r['biome']:
            errs.append('%s: the file of biome %r must be amb_%s' % (name, r['biome'], r['biome']))
        if r['biome'] not in LOOPS:
            errs.append('%s: biome %r has no recipe here' % (name, r['biome']))
        if r['biome'] not in biomes:
            errs.append('%s: biome %r is not in ambiencelogic.lua A.BIOMES' % (name, r['biome']))
        if r['recipe'] != want_recipe:
            errs.append('%s: built by another version of gen_ambience.py (recipe %s, now %s): run --build'
                        % (name, r['recipe'], want_recipe))
        if abs(float(r['lufs']) - TARGET_LUFS) > LUFS_TOL:
            errs.append('%s: %s LUFS is not within %.1f of %.1f' % (name, r['lufs'], LUFS_TOL, TARGET_LUFS))
        if float(r['peak_db']) > PEAK_DB + 0.05:
            errs.append('%s: peak %s dBFS is over %.1f' % (name, r['peak_db'], PEAK_DB))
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
        if ch != 2 or rate != RATE:
            errs.append('%s: %d channel(s) at %d Hz (want stereo, %d Hz)' % (name, ch, rate, RATE))
        if not MIN_SECONDS <= secs <= MAX_SECONDS:
            errs.append('%s: %.2f s is outside %d-%d s' % (name, secs, MIN_SECONDS, MAX_SECONDS))
        if abs(secs - float(r['seconds'])) > 0.01:
            errs.append('%s: %.3f s in the file, %s s in the csv' % (name, secs, r['seconds']))
    have = [r['biome'] for r in rows]
    for b in biomes:
        if b not in have:
            errs.append('%s: biome of ambiencelogic.lua has no loop' % b)
    if os.path.isdir(out_dir):
        for f in sorted(os.listdir(out_dir)):
            if f.endswith('.ogg') and f not in names:
                errs.append('%s: file has no csv row' % f)
    if total > MAX_BYTES:
        errs.append('ambience is %d bytes, over %d' % (total, MAX_BYTES))
    return errs, total


def check():
    rows = read_rows()
    errs, total = problems(rows)
    if errs:
        print('\n'.join(errs))
        return 1
    print('gen_ambience: %d loops, %d bytes: ok' % (len(rows), total))
    return 0


# ---------------------------------------------------------------- synthesis (numpy)
def synth_module():
    import numpy as np

    def fgrid(n):
        return np.fft.rfftfreq(n, 1.0 / RATE)

    def norm(x):
        r = np.sqrt(np.mean(x ** 2))
        return x / r if r > 0 else x

    def band(f, lo, hi, order=2):
        g = np.ones_like(f)
        if lo:
            with np.errstate(divide='ignore'):
                g *= 1.0 / np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
        if hi:
            g *= 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
        g[0] = 0.0
        return g

    def noise(rng, n, lo=None, hi=None, tilt=0.0, order=2):
        """noise of the whole loop shaped in its own spectrum (periodic by construction); tilt: dB per octave"""
        X = np.fft.rfft(rng.standard_normal(n))
        f = fgrid(n)
        g = band(f, lo, hi, order)
        if tilt:
            g = g * (np.maximum(f, 20.0) / 1000.0) ** (tilt / 6.0206)
        return norm(np.fft.irfft(X * g, n))

    def slow(rng, n, hz):
        """a smooth random curve 0..1 of the loop, changes slower than hz"""
        X = np.fft.rfft(rng.standard_normal(n))
        f = fgrid(n)
        X *= np.exp(-(f / hz) ** 2)
        X[0] = 0
        x = np.fft.irfft(X, n)
        x -= x.min()
        return x / (x.max() or 1.0)

    def lfo(n, cycles, phase=0.0):
        t = np.arange(n) / n
        return 0.5 + 0.5 * np.sin(2 * np.pi * cycles * t + phase)

    def filt(sig, lo=None, hi=None, order=2):
        m = len(sig)
        k = 1 << int(np.ceil(np.log2(m * 2)))
        X = np.fft.rfft(sig, k)
        X *= band(np.fft.rfftfreq(k, 1.0 / RATE), lo, hi, order)
        return np.fft.irfft(X, k)[:m]

    def put(buf, start, sig, pan=0.0, gain=1.0):
        """add a mono event into the stereo loop at sample start, wrapping past the end; pan -1..1"""
        n = buf.shape[1]
        idx = (int(start) + np.arange(len(sig))) % n
        l = np.cos((pan + 1) * np.pi / 4) * gain
        r = np.sin((pan + 1) * np.pi / 4) * gain
        np.add.at(buf[0], idx, sig * l)
        np.add.at(buf[1], idx, sig * r)

    def echo(rng, x, seconds, lo=None, hi=4000.0, wet=0.4):
        """circular convolution with a decaying noise tail (a room), per channel"""
        n = x.shape[1]
        m = min(n, int(seconds * 1.6 * RATE))
        t = np.arange(m) / RATE
        out = np.empty_like(x)
        for c in range(2):
            ir = np.zeros(n)
            tail = rng.standard_normal(m) * np.exp(-t * 6.9 / seconds)
            ir[:m] = filt(tail, lo, hi)
            ir /= np.sqrt(np.sum(ir ** 2)) or 1.0
            out[c] = np.fft.irfft(np.fft.rfft(x[c]) * np.fft.rfft(ir), n)
        return (1 - wet) * x + wet * out

    def times(rng, n, count, jitter=0.6):
        """count start times spread round the loop, not bunched"""
        base = (np.arange(count) + rng.uniform(0, 1)) * n / count
        return ((base + rng.uniform(-jitter, jitter, count) * n / count / 2) % n).astype(int)

    def env(m, attack, decay):
        t = np.arange(m) / RATE
        a = np.minimum(1.0, t / max(attack, 1e-4))
        return a * np.exp(-np.maximum(0.0, t - attack) / max(decay, 1e-4))

    # ---- events
    def drip(rng):
        m = int(0.12 * RATE)
        t = np.arange(m) / RATE
        f0 = rng.uniform(900, 2200)
        f = f0 * (1 + 0.8 * (1 - np.exp(-t / 0.02)))
        ph = 2 * np.pi * np.cumsum(f) / RATE
        return np.sin(ph) * env(m, 0.001, 0.025)

    def chirp(rng):
        parts = []
        f0 = rng.uniform(2600, 4200)
        for _ in range(rng.integers(2, 6)):
            m = int(rng.uniform(0.05, 0.11) * RATE)
            t = np.arange(m) / RATE
            sweep = f0 * (1 + rng.uniform(-0.3, 0.45) * t / t[-1])
            f = sweep * (1 + 0.03 * np.sin(2 * np.pi * 60 * t))
            w = np.sin(np.pi * np.arange(m) / m) ** 2
            parts.append(np.sin(2 * np.pi * np.cumsum(f) / RATE) * w)
            parts.append(np.zeros(int(rng.uniform(0.03, 0.09) * RATE)))
        return np.concatenate(parts)

    def croak(rng):
        m = int(rng.uniform(0.25, 0.4) * RATE)
        t = np.arange(m) / RATE
        f0 = rng.uniform(140, 260)
        pulse = (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * rng.uniform(22, 34) * t))) ** 2
        tone = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 6))
        return filt(tone * pulse, 120, 1400) * np.sin(np.pi * np.arange(m) / m)

    def cricket(rng):
        parts = []
        f0 = rng.uniform(4200, 5200)
        for _ in range(rng.integers(3, 7)):
            m = int(0.035 * RATE)
            t = np.arange(m) / RATE
            parts.append(np.sin(2 * np.pi * f0 * t) * np.sin(np.pi * np.arange(m) / m) * (0.5 + 0.5 * np.sin(2 * np.pi * 300 * t)))
            parts.append(np.zeros(int(0.04 * RATE)))
        return np.concatenate(parts)

    def bloop(rng):
        m = int(rng.uniform(0.12, 0.22) * RATE)
        t = np.arange(m) / RATE
        f = rng.uniform(70, 120) * (1 + 1.5 * t / t[-1])
        return np.sin(2 * np.pi * np.cumsum(f) / RATE) * env(m, 0.01, 0.06)

    def crackle(rng):
        m = int(rng.uniform(0.002, 0.012) * RATE)
        return filt(rng.standard_normal(m), 1500, 9000) * env(m, 0.0005, 0.003)

    def chime(rng):
        m = int(3.5 * RATE)
        t = np.arange(m) / RATE
        f0 = rng.choice([784.0, 880.0, 1046.5, 1174.7, 1318.5])
        ratios = [1.0, 2.76, 5.40, 8.93]
        s = sum(np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * (0.8 + 0.9 * i)) / (1 + i) for i, r in enumerate(ratios))
        return s * env(m, 0.003, 10.0)

    def clank(rng):
        m = int(0.7 * RATE)
        t = np.arange(m) / RATE
        f0 = rng.uniform(380, 520)
        s = sum(np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * (5 + 4 * i)) for i, r in enumerate([1.0, 2.32, 3.87, 5.13]))
        hit = filt(rng.standard_normal(m), 800, 6000) * env(m, 0.0005, 0.01)
        return s * 0.4 + hit

    def gull(rng):
        parts = []
        for _ in range(rng.integers(2, 4)):
            m = int(rng.uniform(0.25, 0.4) * RATE)
            t = np.arange(m) / RATE
            f = rng.uniform(1500, 1900) * (1 - 0.35 * t / t[-1]) * (1 + 0.04 * np.sin(2 * np.pi * 18 * t))
            ph = 2 * np.pi * np.cumsum(f) / RATE
            s = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
            parts.append(s * np.sin(np.pi * np.arange(m) / m) ** 1.5)
            parts.append(np.zeros(int(rng.uniform(0.08, 0.18) * RATE)))
        return filt(np.concatenate(parts), 600, 5000)

    def wind(rng, n, centres, curve, q=0.18):
        """a wind whose pitch follows curve (0..1 over the centres): narrow noise bands weighted by the distance"""
        out = np.zeros(n)
        pos = curve * (len(centres) - 1)
        for k, c in enumerate(centres):
            w = np.exp(-((pos - k) ** 2) / 0.8)
            out += noise(rng, n, c * (1 - q), c * (1 + q), order=3) * w
        return norm(out)

    def stereo(rng, n, maker, width=0.7):
        """two channels of a bed: a shared part and a part of each side"""
        mid = maker(rng)
        return np.vstack([mid * (1 - width) + maker(rng) * width, mid * (1 - width) + maker(rng) * width])

    # ---- the beds
    def crypt(rng, n):
        x = 0.9 * stereo(rng, n, lambda r: noise(r, n, 25, 160, tilt=-6))
        moan = wind(rng, n, [180, 220, 270, 330, 400], slow(rng, n, 0.08), q=0.06)
        x += 0.35 * moan * (0.2 + 0.8 * slow(rng, n, 0.05)) * np.array([[1.0], [0.85]])
        t = np.arange(n) / RATE
        drone = np.sin(2 * np.pi * 55.0 * t) + 0.6 * np.sin(2 * np.pi * (55.0 + 1.0 / (n / RATE) * 7) * t)
        x += 0.12 * drone * lfo(n, 3)
        for s in times(rng, n, 9):
            put(x, s, drip(rng), pan=rng.uniform(-0.8, 0.8), gain=rng.uniform(0.25, 0.5))
        return echo(rng, x, 3.2, 80, 3000, wet=0.55)

    def cave(rng, n):
        x = 0.7 * stereo(rng, n, lambda r: noise(r, n, 30, 220, tilt=-6))
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 200, 900)) * (0.3 + 0.7 * slow(rng, n, 0.1))
        for s in times(rng, n, 30, jitter=1.4):
            put(x, s, drip(rng), pan=rng.uniform(-1, 1), gain=rng.uniform(0.2, 0.75))
        return echo(rng, x, 2.4, 120, 5000, wet=0.5)

    def forest(rng, n):
        gust = 0.25 + 0.75 * slow(rng, n, 0.12)
        x = stereo(rng, n, lambda r: noise(r, n, 300, 6000, tilt=-3)) * gust
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 40, 300, tilt=-6))
        for s in times(rng, n, 14, jitter=1.2):
            put(x, s, chirp(rng), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.15, 0.45))
        for s in times(rng, n, 5, jitter=1.2):
            put(x, s, cricket(rng), pan=rng.uniform(-1, 1), gain=0.12)
        return echo(rng, x, 1.2, 300, 7000, wet=0.25)

    def swamp(rng, n):
        x = 0.5 * stereo(rng, n, lambda r: noise(r, n, 40, 400, tilt=-6))
        hum = noise(rng, n, 2900, 3300, order=4) * (0.4 + 0.6 * slow(rng, n, 0.2))
        x += 0.18 * np.vstack([hum, np.roll(hum, RATE // 3)])
        for s in times(rng, n, 22, jitter=1.6):
            put(x, s, croak(rng), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.25, 0.6))
        for s in times(rng, n, 12, jitter=1.6):
            put(x, s, bloop(rng), pan=rng.uniform(-0.6, 0.6), gain=rng.uniform(0.3, 0.6))
        return echo(rng, x, 1.0, 100, 4000, wet=0.25)

    def desert(rng, n):
        curve = slow(rng, n, 0.07)
        w = wind(rng, n, [250, 340, 460, 620, 840, 1100], curve, q=0.25)
        x = np.vstack([w, np.roll(w, RATE // 2)]) * (0.3 + 0.7 * curve)
        x += 0.35 * stereo(rng, n, lambda r: noise(r, n, 3000, 9000)) * (0.2 + 0.8 * curve) * slow(rng, n, 0.6)
        return x

    def snow(rng, n):
        curve = slow(rng, n, 0.09)
        w = wind(rng, n, [300, 420, 560, 760, 1000], curve, q=0.12)
        whistle = wind(rng, n, [900, 1100, 1350, 1600], slow(rng, n, 0.06), q=0.02)
        x = np.vstack([w, np.roll(w, RATE // 4)]) * (0.25 + 0.75 * curve)
        x += 0.22 * np.vstack([whistle, np.roll(whistle, RATE)]) * slow(rng, n, 0.1)
        x += 0.3 * stereo(rng, n, lambda r: noise(r, n, 4000, 10000))
        return x

    def lava(rng, n):
        x = stereo(rng, n, lambda r: noise(r, n, 20, 140, tilt=-6)) * (0.6 + 0.4 * lfo(n, 4))
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 1500, 8000))
        k = int(n / RATE * 14)
        for s in rng.integers(0, n, k):
            put(x, s, crackle(rng), pan=rng.uniform(-1, 1), gain=rng.uniform(0.3, 1.4))
        for s in times(rng, n, 16, jitter=1.4):
            put(x, s, bloop(rng) * 1.2, pan=rng.uniform(-0.5, 0.5), gain=rng.uniform(0.3, 0.6))
        return echo(rng, x, 1.4, 60, 3500, wet=0.3)

    def sky(rng, n):
        curve = slow(rng, n, 0.06)
        x = stereo(rng, n, lambda r: noise(r, n, 600, 7000, tilt=-3)) * (0.3 + 0.7 * curve)
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 80, 400, tilt=-6))
        for s in times(rng, n, 6):
            put(x, s, chime(rng), pan=rng.uniform(-0.8, 0.8), gain=rng.uniform(0.08, 0.16))
        return echo(rng, x, 4.0, 300, 8000, wet=0.45)

    def town(rng, n):
        x = np.zeros((2, n))
        for v in range(14):
            syll = slow(rng, n, rng.uniform(3.0, 5.0)) ** 2 * slow(rng, n, 0.3)
            voice = noise(rng, n, rng.uniform(250, 450), rng.uniform(1600, 2600)) * syll
            pan = rng.uniform(-1, 1)
            x[0] += voice * np.cos((pan + 1) * np.pi / 4)
            x[1] += voice * np.sin((pan + 1) * np.pi / 4)
        x = 0.55 * x / np.sqrt(np.mean(x ** 2))
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 40, 250, tilt=-6))
        start = rng.integers(0, n)
        for i in range(4):
            put(x, start + int(i * 0.9 * RATE), clank(rng), pan=0.55, gain=0.35)
        for s in times(rng, n, 3):
            put(x, s, chirp(rng), pan=rng.uniform(-0.9, 0.9), gain=0.12)
        return echo(rng, x, 1.6, 150, 5000, wet=0.4)

    def shore(rng, n):
        secs = n / RATE
        cycles = int(round(secs / 6.4))
        t = np.arange(n) / n
        ph = (t * cycles) % 1.0
        swell = np.where(ph < 0.35, (ph / 0.35) ** 2, np.exp(-(ph - 0.35) / 0.2))
        x = stereo(rng, n, lambda r: noise(r, n, 80, 2500, tilt=-3)) * (0.15 + 0.85 * swell)
        x += 0.5 * stereo(rng, n, lambda r: noise(r, n, 2000, 9000)) * np.roll(swell, int(0.04 * n / cycles)) ** 2
        for s in times(rng, n, 4, jitter=1.2):
            put(x, s, gull(rng), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.08, 0.15))
        return echo(rng, x, 1.2, 100, 7000, wet=0.2)

    def chain(rng):
        parts = []
        for _ in range(rng.integers(3, 6)):
            m = int(rng.uniform(0.05, 0.09) * RATE)
            t = np.arange(m) / RATE
            f0 = rng.uniform(900, 1400)
            s = sum(np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * (40 + 20 * i)) for i, r in enumerate([1.0, 2.6, 4.1]))
            parts.append(s + 0.5 * filt(rng.standard_normal(m), 1500, 7000) * env(m, 0.0005, 0.008))
            parts.append(np.zeros(int(rng.uniform(0.04, 0.14) * RATE)))
        return np.concatenate(parts)

    def groan(rng):
        m = int(rng.uniform(1.6, 2.6) * RATE)
        t = np.arange(m) / RATE
        f = rng.uniform(70, 95) * (1 - 0.25 * t / t[-1])
        ph = 2 * np.pi * np.cumsum(f) / RATE
        s = np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.35 * np.sin(3 * ph) + 0.2 * np.sin(5 * ph)
        return filt(s, 50, 900) * np.sin(np.pi * np.arange(m) / m) ** 2

    def fall(rng):
        m = int(4.0 * RATE)
        t = np.arange(m) / RATE
        f = rng.uniform(300, 520) * (1 - 0.18 * t / t[-1])
        ph = 2 * np.pi * np.cumsum(f) / RATE
        return (np.sin(ph) + 0.3 * np.sin(1.5 * ph)) * env(m, 0.6, 3.0)

    def hell(rng, n):
        x = stereo(rng, n, lambda r: noise(r, n, 18, 120, tilt=-6)) * (0.55 + 0.45 * lfo(n, 5))
        x += 0.4 * stereo(rng, n, lambda r: noise(r, n, 120, 700, tilt=-3)) * (0.3 + 0.7 * slow(rng, n, 0.15))
        k = int(n / RATE * 6)
        for s in rng.integers(0, n, k):
            put(x, s, crackle(rng), pan=rng.uniform(-1, 1), gain=rng.uniform(0.2, 0.9))
        for s in times(rng, n, 5, jitter=1.2):
            put(x, s, groan(rng), pan=rng.uniform(-0.7, 0.7), gain=rng.uniform(0.25, 0.4))
        for s in times(rng, n, 3, jitter=1.2):
            put(x, s, chain(rng), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.06, 0.12))
        return echo(rng, x, 2.2, 40, 3000, wet=0.45)

    def void(rng, n):
        t = np.arange(n) / RATE
        secs = n / RATE
        hum = np.sin(2 * np.pi * 41.0 * t) + 0.7 * np.sin(2 * np.pi * (41.0 + 5.0 / secs) * t) + \
            0.3 * np.sin(2 * np.pi * 82.0 * t)
        x = 0.35 * np.vstack([hum, np.roll(hum, RATE // 2)]) * (0.5 + 0.5 * slow(rng, n, 0.05))
        x += 0.3 * stereo(rng, n, lambda r: noise(r, n, 2500, 9000, tilt=-3)) * slow(rng, n, 0.04)
        x += 0.25 * stereo(rng, n, lambda r: noise(r, n, 60, 300, tilt=-6))
        for s in times(rng, n, 4, jitter=1.0):
            put(x, s, fall(rng), pan=rng.uniform(-0.8, 0.8), gain=rng.uniform(0.08, 0.14))
        return echo(rng, x, 5.0, 60, 6000, wet=0.6)

    def plains(rng, n):
        gust = 0.3 + 0.7 * slow(rng, n, 0.09)
        x = stereo(rng, n, lambda r: noise(r, n, 200, 4500, tilt=-4)) * gust
        x += 0.2 * stereo(rng, n, lambda r: noise(r, n, 30, 200, tilt=-6))
        for s in times(rng, n, 6, jitter=1.4):
            put(x, s, chirp(rng), pan=rng.uniform(-1, 1), gain=rng.uniform(0.08, 0.2))
        for s in times(rng, n, 9, jitter=1.4):
            put(x, s, cricket(rng), pan=rng.uniform(-1, 1), gain=rng.uniform(0.08, 0.14))
        return echo(rng, x, 0.8, 200, 7000, wet=0.15)

    beds = {'crypt': crypt, 'cave': cave, 'forest': forest, 'swamp': swamp, 'desert': desert, 'snow': snow,
            'lava': lava, 'sky': sky, 'town': town, 'shore': shore, 'hell': hell, 'void': void, 'plains': plains}

    def render(biome):
        secs, seed = LOOPS[biome]
        n = secs * RATE
        rng = np.random.default_rng(seed)
        x = beds[biome](rng, n)
        x -= x.mean(axis=1, keepdims=True)
        return x / (np.max(np.abs(x)) or 1.0)

    return np, render


def measure(wav_path):
    """(integrated LUFS, sample peak dBFS) of a wav file"""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', wav_path, '-af', 'ebur128=peak=sample', '-f', 'null', '-'],
                         capture_output=True, text=True, check=True).stderr
    summary = err[err.rfind('Summary:'):]
    lufs = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summary).group(1))
    peak = float(re.search(r'Peak:\s+(-?[\d.inf]+) dBFS', summary).group(1))
    return lufs, peak


def write_wav(np, path, x):
    pcm = np.round(np.clip(x, -1, 1) * 32767).astype('<i2').T.copy()
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return pcm


def build(only=None, wav_dir=None):
    np, render = synth_module()
    os.makedirs(OUT, exist_ok=True)
    old = {r['biome']: r for r in read_rows()} if os.path.isfile(CSV) else {}
    rows = []
    rec = recipe()
    for biome in LOOPS:
        if only and biome not in only:
            if biome in old:
                rows.append(old[biome])
            continue
        x = render(biome)
        name = 'amb_' + biome
        out = os.path.join(OUT, name + '.ogg')
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(wav_dir or tmp, name + '.wav')
            gain = 1.0
            for _ in range(3):
                write_wav(np, wav_path, x * gain)
                lufs, peak = measure(wav_path)
                gain *= 10 ** ((TARGET_LUFS - lufs) / 20.0)
                gain = min(gain, 10 ** (PEAK_DB / 20.0) / (np.max(np.abs(x)) or 1.0))
            pcm = write_wav(np, wav_path, x * gain)
            lufs, peak = measure(wav_path)
            seam = np.max(np.abs(pcm[0].astype(int) - pcm[-1].astype(int)))
            step = np.percentile(np.abs(np.diff(pcm[:, 0].astype(int))), 99.9)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav_path, '-map_metadata', '-1', '-fflags', '+bitexact',
                            '-flags:a', '+bitexact', '-c:a', 'libvorbis', '-q:a', QUALITY, out], check=True)
        secs = len(pcm) / RATE
        data = open(out, 'rb').read()
        print('%-7s %5.1f s  %6.1f LUFS  peak %5.1f dBFS  seam step %d (99.9%% step %d)  %d bytes'
              % (biome, secs, lufs, peak, seam, step, len(data)))
        rows.append({'file': name, 'biome': biome, 'seconds': '%.3f' % secs, 'lufs': '%.1f' % lufs,
                     'peak_db': '%.1f' % peak, 'recipe': rec, 'sha256': hashlib.sha256(data).hexdigest()})
    with open(CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    return check()


def main(argv):
    if '--check' in argv:
        return check()
    if '--build' in argv:
        only = argv[argv.index('--only') + 1].split(',') if '--only' in argv else None
        wav_dir = argv[argv.index('--wav') + 1] if '--wav' in argv else None
        return build(only, wav_dir)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
