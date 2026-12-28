#!/usr/bin/env python3
"""Guard for client base patch 0275: an HD effect plays once, from start to end (owner bug 2026-12-28; client/BASE.md "0275").

Effect::draw took the frame of the HD sheet from the timer that Animator::getPhaseAt turns back at every phase of the sprite, so
the sheet started again and again. This test checks the patch text (its files, the one line it replaces, the clock started in
onAppear and read by the HD draw only), that no later patch gives the HD draw the sprite's timer again, applies the patch with
--fuzz=0 on a tree of its own context (BASE_TREE=DIR: a dry run on a real tree with 0001-0274), and replays the engine's two
rules (Animator::getPhaseAt of the base, chaos::hdfx::frameAt of 0220) on both clocks: the old one steps back, the new one never.
Run: python3 -I client/tools/hdfx_clock_patch_test.py (standard library; a missing tool: tools/ci/testskip.py)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0275-hd-effects-own-clock.patch'
CPP, HDR = 'src/client/effect.cpp', 'src/client/effect.h'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(name):
    with open(os.path.join(PATCHES, name), encoding='utf-8') as f:
        return f.read()


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0275-')] == [NAME], 'one patch numbered 0275')
text = read(NAME)
parts = re.split(r'(?m)^diff -ru a/(\S+) b/\S+\n', text)
by_file = dict(zip(parts[1::2], parts[2::2]))
check(sorted(by_file) == [CPP, HDR], 'the files the patch touches: %r' % sorted(by_file))


def lines(path, sign):
    return [l[1:].strip() for l in by_file[path].splitlines() if l.startswith(sign) and not l.startswith(sign * 3)]


DRAW = 'if (drawHd(chaos::hdfx::kKindEffect, m_id, dest, (long)%s.ticksElapsed(), m_duration, 0.0f, color))'
check(lines(CPP, '-') == [DRAW % 'm_animationTimer'] and lines(HDR, '-') == [], 'only the old HD draw line is removed')
check(DRAW % 'm_hdTimer' in lines(CPP, '+'), 'the HD draw reads its own clock')
appear = by_file[CPP].split('void Effect::onAppear()')
check(len(appear) == 2 and '+    m_hdTimer.restart();' in appear[1], 'onAppear starts the clock')
check(sum('m_hdTimer' in l.split('//')[0] for l in lines(CPP, '+')) == 2, 'nothing else touches the clock')
check(any(l.startswith('Timer m_hdTimer;') for l in lines(HDR, '+')), 'the clock is a member')
for f in files:
    if f > NAME:
        check(DRAW % 'm_animationTimer' not in read(f), 'a later patch gives the HD draw the old timer: ' + f)

patch = testskip.which('patch')
if patch:
    with tempfile.TemporaryDirectory() as tmp:
        for path, sec in by_file.items():
            out = []
            for n, h in enumerate(re.split(r'(?m)^(?=@@ )', sec)[1:]):
                out.append('// filler %d' % n)
                out += [l[1:] for l in h.splitlines()[1:] if l[:1] in (' ', '-')]
            full = os.path.join(tmp, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.abspath(os.path.join(PATCHES, NAME))], cwd=tmp,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies to a tree of its own context: ' + r.stdout + r.stderr)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.abspath(os.path.join(PATCHES, NAME))], cwd=base,
                       capture_output=True, text=True)
    check(r.returncode == 0, 'dry run on BASE_TREE: ' + r.stdout + r.stderr)


class Timer:
    def __init__(self):
        self.start = 0

    def elapsed(self, now):
        return now - self.start


def phase_at(timer, now, durations, last):
    """Animator::getPhaseAt of the base: it leaves the timer at the time inside the phase"""
    time = timer.elapsed(now)
    for i in range(last, len(durations)):
        if time < durations[i]:
            timer.start = now - time
            return i
        time -= durations[i]
    return 0


def frame_at(elapsed, total, frames, fps, loop):
    """chaos::hdfx::frameAt (0220)"""
    if elapsed <= 0:
        return 0
    if not loop:
        return min(frames - 1, elapsed * frames // total)
    return elapsed * fps // 1000 % frames


def replay(own_clock, durations, loop=False):
    sprite, own, last, out = Timer(), Timer(), 0, []
    total = sum(durations)
    for now in range(0, total, 16):
        last = phase_at(sprite, now, durations, last)
        out.append(frame_at((own if own_clock else sprite).elapsed(now), total, 32, 15, loop))
    return out


for durations in ([83] * 9, [100] * 8, [50, 200, 75, 120]):
    old, new = replay(False, durations), replay(True, durations)
    check(any(b < a for a, b in zip(old, old[1:])), 'the old clock steps back (the flicker) %r' % durations)
    check(max(old) < 31, 'the old clock never reaches the end %r' % durations)
    check(all(b >= a for a, b in zip(new, new[1:])) and new[-1] >= 30, 'the new clock plays the sheet once %r' % durations)
new = replay(True, [83] * 14, True)
check(all(b >= a for a, b in zip(new, new[1:])), 'a loop runs on across the phases of the sprite')

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('hd effects clock patch tests: ok')
