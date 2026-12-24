#!/usr/bin/env python3
"""Guard for client base patch 0271: the game controller (O1118; client/BASE.md "0271").

The files it touches, the one Lua name and that the overlay module calls it, no new library for the build (XInput comes from the
system folder at run time), read only, nothing while the window is in the background, and the patch applied with --fuzz=0 to a
tree rebuilt from its own context. BASE_TREE=<client source root with 0001-0270 applied> also dry-runs it on the real tree.
Run: python3 -I client/tools/gamepad_patch_test.py (standard library)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0271-game-controller.patch'
HEADER, LUA = 'src/client/chaosgamepad.h', 'src/client/luafunctions_client.cpp'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as fh:
        return fh.read()


check([f for f in sorted(os.listdir(PATCHES)) if f.startswith('0271-')] == [NAME], 'one patch numbered 0271')
text = read(PATCHES, NAME)
sections = dict((re.match(r'diff -\S+ a/(\S+) b/', s).group(1), s) for s in re.split(r'(?m)^(?=diff -)', text)[1:])
check(sorted(sections) == sorted([HEADER, LUA]), 'the files the patch touches: %r' % sorted(sections))


def added(path):
    return '\n'.join(l[1:] for l in sections.get(path, '').splitlines() if l.startswith('+') and not l.startswith('+++'))


head, lua = added(HEADER), added(LUA)
check('#include <framework' not in head, 'the header is pure')
check('#pragma comment' not in head and 'xinput.h' not in head.lower(), 'no XInput header or import library')
check('0x00000800' in head, 'the DLL comes from the system folder only')
check('XInputSetState' not in head and 'O_WRONLY' not in head and 'O_RDWR' not in head, 'read only')
check(re.findall(r'"g_client", "(\w+)"', lua) == ['gamepadState'], 'the Lua name')
check('g_window.hasFocus()' in lua, 'nothing while the window is in the background')
check('g_client.gamepadState()' in read(HERE, '..', 'overlay', 'modules', 'game_gamepad', 'gamepad.lua'), 'game_gamepad reads it')
check(not re.search(r'(?m)^-(?!-- )', sections[LUA]), 'the patch only adds lines')

with tempfile.TemporaryDirectory() as d:
    for path, sec in sections.items():
        lines = []
        for hunk in re.split(r'(?m)^@@ ', sec)[1:]:
            start = int(re.match(r'-(\d+)', hunk).group(1))
            body = [l[1:] for l in hunk.splitlines()[1:] if l[:1] in (' ', '-')]
            lines += ['// line %d' % n for n in range(len(lines) + 1, start)] + body
        os.makedirs(os.path.dirname(os.path.join(d, path)), exist_ok=True)
        with open(os.path.join(d, path), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(lines) + ('\n' if lines else ''))
    real = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    for tree, extra in [(d, [])] + ([(real, ['--dry-run'])] if real else []):
        out = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tree, '-i', os.path.abspath(os.path.join(PATCHES, NAME))] + extra,
                             capture_output=True, text=True)
        check(out.returncode == 0, 'patch --fuzz=0 in %s: %s' % (tree, out.stdout + out.stderr))

print('gamepad_patch_test: %d failures' % fails)
sys.exit(1 if fails else 0)
