#!/usr/bin/env python3
"""Guard for client base patch 0231: hit stop, the per-creature animation hold (O872).

The patch adds src/client/chaosanimhold.h (pure, tested by client/tools/chaosanimhold_test.cpp), one draw branch in
Creature::draw and three g_client functions. This test reads the patch text and checks that
  * it is the only patch numbered 0231 and touches only the header, creature.cpp and luafunctions_client.cpp,
  * it only adds lines, and no later patch removes one of them,
  * the held draw passes the caught frame with animate off, the live draw stays as it was right after it (the else),
  * the Lua names are the ones game_visualfx/hitstop_logic.lua calls,
  * every hunk has as many leading as trailing context lines, and every context line of creature.cpp and
    luafunctions_client.cpp is a line an earlier base patch wrote or kept (the base tree is not in git),
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root with
0001-0230 applied> it also runs patch --dry-run on the real tree (client/BASE.md "0231").
Run: python3 -I client/tools/animhold_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
LOGIC = os.path.join(HERE, '..', 'overlay', 'modules', 'game_visualfx', 'hitstop_logic.lua')
NAME = '0231-creature-animation-hold.patch'
FILES = ['src/client/chaosanimhold.h', 'src/client/creature.cpp', 'src/client/luafunctions_client.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0231-')] == [NAME], 'one patch numbered 0231')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
body = text[text.index('diff -'):]
sections = re.split(r'(?m)^(?=diff -)', body)[1:]
touched = [re.match(r'diff -\S+ a/(\S+) b/', s).group(1) for s in sections]
check(touched == FILES, 'the files the patch touches: %r' % touched)
added = [l[1:] for l in body.splitlines() if l.startswith('+') and not l.startswith('+++')]
removed = [l for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == [], 'the patch removes no line')
for f in files:
    if f > NAME:
        gone = [l[1:] for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines()
                if l.startswith('-') and not l.startswith('---')]
        check(not any('animhold' in l or 'chaosHeld' in l for l in gone), 'no later patch removes 0231: ' + f)

by_file = dict(zip(touched, sections))
creature = by_file.get('src/client/creature.cpp', '')
check('+#include "chaosanimhold.h"' in creature, 'creature.cpp includes the header')
held = ('+    if (chaosHeld)\n'
        '+        m_outfit.draw(dest - jumpOffset + animationOffset, m_walking ? m_walkDirection : m_direction, chaosHeldPhase, false, lightView);\n'
        '+    else\n'
        '     m_outfit.draw(dest - jumpOffset + animationOffset, m_walking ? m_walkDirection : m_direction, m_walkAnimationPhase, true, lightView);\n')
check(held in creature, 'the held draw (caught frame, animate off), else the live draw unchanged')
check('+    const bool chaosHeld = chaos::animhold::phaseFor(m_id, chaosHeldPhase);' in creature, 'the hold is asked by creature id')
check('m_walkAnimationPhase =' not in ''.join(added), 'the walk frame itself is never written: the walk goes on')
lua = by_file.get('src/client/luafunctions_client.cpp', '')
names = re.findall(r'bindSingletonFunction\("g_client", "(\w+)"', ''.join(l + '\n' for l in lua.splitlines() if l.startswith('+')))
check(names == ['holdCreatureAnimation', 'getCreatureAnimationHold', 'clearCreatureAnimationHolds'], 'the Lua names: %r' % names)
logic = open(LOGIC, encoding='utf-8').read()
check("'holdCreatureAnimation'" in logic or '.holdCreatureAnimation' in logic, 'hitstop_logic.lua calls holdCreatureAnimation')
hdr = by_file.get('src/client/chaosanimhold.h', '')
check('constexpr int kMaxMs = 250;' in hdr, 'the cap of 250 ms in the header')
check('#include <framework' not in hdr, 'the header is pure (no engine include)')

# context: symmetric hunks; context lines of the engine files come from earlier patches (their + or context lines)
earlier = set()
for f in files:
    if f < NAME:
        for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines():
            if l[:1] in ('+', ' ') and not l.startswith('+++'):
                earlier.add(l[1:])
for path, sec in by_file.items():
    for h in re.split(r'(?m)^(?=@@ )', sec)[1:]:
        lines = h.splitlines()[1:]
        kinds = [l[:1] for l in lines]
        lead = 0
        while lead < len(kinds) and kinds[lead] == ' ':
            lead += 1
        trail = 0
        while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
            trail += 1
        if path.endswith('.h'):
            continue
        check(lead == trail and lead >= 3, '%s hunk %r has %d leading and %d trailing context lines' % (path, h.splitlines()[0], lead, trail))
        for l in lines:
            if l[:1] == ' ' and l[1:].strip():
                check(l[1:] in earlier, '%s: context line known from an earlier patch: %r' % (path, l[1:]))

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for path, sec in by_file.items():
            if path.endswith('.h'):
                continue
            full = os.path.join(tmp, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            out = []
            for n, h in enumerate(re.split(r'(?m)^(?=@@ )', sec)[1:], 1):
                out.append('// filler before hunk %d' % n)
                out += [l[1:] for l in h.splitlines()[1:] if l[:1] in (' ', '-')]
                out.append('// filler after hunk %d' % n)
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, NAME)], cwd=tmp, capture_output=True, text=True)
        check(r.returncode == 0, 'patch -p1 --fuzz=0 applies to a tree of its own context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            check(os.path.exists(os.path.join(tmp, 'src', 'client', 'chaosanimhold.h')), 'the header is written')
            check('chaosHeld' in open(os.path.join(tmp, 'src', 'client', 'creature.cpp'), encoding='utf-8').read(), 'applied')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base, capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('animation hold patch tests: ok')
