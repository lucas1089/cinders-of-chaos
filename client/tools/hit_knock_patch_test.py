#!/usr/bin/env python3
"""Guard for client base patch 0268: the weight of a hit (O1093; client/BASE.md "0268").

The files it touches, the option hitImpact (default on, tells game_hitimpact), the widget and its texts with pt-BR, the Lua names
the overlay module calls, a draw offset only for the map draw, the bigger pop for critical numbers only, balanced hunks, and the
patch applied with --fuzz=0 to a tree rebuilt from its own context. BASE_TREE=<client source root with 0001-0266 applied> also
dry-runs it on the real tree. Run: python3 -I client/tools/hit_knock_patch_test.py (standard library)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
MODULES = os.path.join(HERE, '..', 'overlay', 'modules')
NAME = '0268-hit-knock.patch'
FILES = ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/effects.otui', 'src/client/animatedtext.cpp',
         'src/client/chaosknock.h', 'src/client/chaostextmotion.h', 'src/client/creature.cpp', 'src/client/luafunctions_client.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as fh:
        return fh.read()


check([f for f in sorted(os.listdir(PATCHES)) if f.startswith('0268-')] == [NAME], 'one patch numbered 0268')
text = read(PATCHES, NAME)
sections = dict((re.match(r'diff -\S+ a/(\S+) b/', s).group(1), s) for s in re.split(r'(?m)^(?=diff -)', text)[1:])
check(sorted(sections) == sorted(FILES), 'the files the patch touches: %r' % sorted(sections))


def added(path):
    return '\n'.join(l[1:] for l in sections.get(path, '').splitlines() if l.startswith('+') and not l.startswith('+++'))


data, ui = added(FILES[0]), added(FILES[1])
check(re.search(r'hitImpact = \{\n    value = true,', data) and "modules.game_hitimpact" in data and "m.onOption('hitImpact', value)" in data,
      'hitImpact is on by default and tells game_hitimpact')
check('id: hitImpact' in ui, 'the check box')
pt = read(MODULES, 'client_chaos_locale', 'pt_br.lua')
keys = re.findall(r"tr\('((?:[^'\\]|\\.)*)'", ui)
check(len(keys) == 3, 'three texts: %d' % len(keys))
for key in keys:
    check('["%s"] = ' % key in pt, 'pt-BR of %r' % key)

creature = added('src/client/creature.cpp')
check('if (animate) {' in creature and 'chaos::knock::at(m_id' in creature, 'only the map draw is knocked')
lua = added('src/client/luafunctions_client.cpp')
names = re.findall(r'"g_client", "(\w+)"', lua)
check(names == ['knockCreature', 'clearCreatureKnocks'], 'the Lua names: %r' % names)
module = read(MODULES, 'game_hitimpact', 'hitimpact.lua')
for n in names:
    check('g_client.' + n in module, 'game_hitimpact calls ' + n)
check('m_impactType == 1 ? chaos::textmotion::kPopPeakCrit' in added('src/client/animatedtext.cpp'), 'only a critical number pops bigger')
check('float peak = kPopPeak' in added('src/client/chaostextmotion.h'), 'every other number pops as before')
check('#include <framework' not in added('src/client/chaosknock.h'), 'the header is pure')

with tempfile.TemporaryDirectory() as d:
    for path, sec in sections.items():
        hunks = re.split(r'(?m)^(?=@@ )', sec)[1:]
        old = []
        for h in hunks:
            head, _, rest = h.partition('\n')
            start, count, new = re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@', head).groups()
            lines = rest.splitlines()
            before = [l[1:] for l in lines if l[:1] in (' ', '-')]
            after = [l for l in lines if l[:1] in (' ', '+')]
            check((len(before), len(after)) == (int(count or 1), int(new or 1)), 'the line counts of a hunk of ' + path)
            if int(start):
                old += ['filler %d' % n for n in range(len(old) + 1, int(start))] + before
        if old:
            full = os.path.join(d, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(old) + '\n')
    tool = testskip.which('patch')
    if tool:
        r = subprocess.run([tool, '-p1', '--fuzz=0', '-d', d, '-i', os.path.abspath(os.path.join(PATCHES, NAME))], capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0 on its own context: ' + r.stdout + r.stderr)
        base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
        if base:
            r = subprocess.run([tool, '-p1', '--fuzz=0', '--dry-run', '-d', base, '-i',
                                os.path.abspath(os.path.join(PATCHES, NAME))], capture_output=True, text=True)
            check(r.returncode == 0, 'applies on the real tree: ' + r.stdout + r.stderr)

print('hit_knock_patch_test: ' + ('%d FAILED' % fails if fails else 'ok'))
sys.exit(1 if fails else 0)
