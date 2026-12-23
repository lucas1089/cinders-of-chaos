#!/usr/bin/env python3
"""Guard for client base patch 0241: the floating numbers of one tile spread both ways round the creature (owner
2026-12-08, "os números ainda estão indo pra direita").

The patch adds src/client/chaostextrow.h (pure, tested by client/tools/chaostextrow_test.cpp), the row side of a text
(animatedtext.h), the row layout of Map::addThing (map.cpp) and the creature centre of an attached number
(animatedtext.cpp). This test reads the patch text and checks that
  * it is the only patch numbered 0241 and touches only those four files, in that order,
  * the only lines it takes out are the base's right-only row of map.cpp, and no later patch takes out one of its lines,
  * the side is picked from the text's drift before the text joins the row, the row goes through
    chaos::textrow::layout with the base padding, and the attached shift adds chaos::textrow::creatureCentreX,
  * game_damagescatter (scatterlogic.lua) turns the pull per square (L.nextSide with L.squareKey), the side 0241 reads,
  * the header is pure (no engine include) and every hunk of an engine file has as many leading as trailing context
    lines (3),
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with 0001-0240 applied> it also runs patch --dry-run on the real tree (client/BASE.md "0241").
Run: python3 -I client/tools/text_row_patch_test.py (standard library only)."""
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
LOGIC = os.path.join(HERE, '..', 'overlay', 'modules', 'game_damagescatter', 'scatterlogic.lua')
NAME = '0241-damage-numbers-both-sides.patch'
FILES = ['src/client/chaostextrow.h', 'src/client/animatedtext.h', 'src/client/animatedtext.cpp', 'src/client/map.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0241-')] == [NAME], 'one patch numbered 0241')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
body = text[text.index('diff -'):]
sections = re.split(r'(?m)^(?=diff -)', body)[1:]
touched = [re.match(r'diff -\S+ a/(\S+) b/', s).group(1) for s in sections]
check(touched == FILES, 'the files the patch touches: %r' % touched)
by_file = dict(zip(touched, sections))
added = [l[1:] for l in body.splitlines() if l.startswith('+') and not l.startswith('+++')]

# the only lines taken out: the base's row of map.cpp, which put every older text right of the newest
removed = [l[1:].strip() for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
base_row = ['int rightEdge = 0;', 'bool firstText = true;', 'for(auto it = activeTexts.rbegin(); it != activeTexts.rend(); ++it) {',
            'AnimatedTextPtr text = *it;', 'const int width = text->getTextSize().width();', 'const int leftHalf = width / 2;',
            'const int rightHalf = (width + 1) / 2;', '', 'if(firstText) {', 'text->setOffset(Point(0, 0));',
            'rightEdge = rightHalf;', 'firstText = false;', 'continue;', '}', '',
            'const int offset = rightEdge + leftHalf + ANIMATED_TEXT_HORIZONTAL_PADDING;', 'text->setOffset(Point(offset, 0));',
            'rightEdge = offset + rightHalf;', '}']
check(removed == base_row, 'the patch takes out the right-only row and nothing else: %r' % removed)
for f in files:
    if f > NAME:
        gone = [l[1:] for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines()
                if l.startswith('-') and not l.startswith('---')]
        check(not any('textrow' in l or 'RowSide' in l for l in gone), 'no later patch takes out 0241: ' + f)

mapcpp = by_file.get('src/client/map.cpp', '')
check('+#include "chaostextrow.h"' in mapcpp, 'map.cpp includes the header')
side = mapcpp.find('animatedText->setRowSide(chaos::textrow::pickSide(animatedText->hasCustomSpeed(),')
push = mapcpp.find('                 m_animatedTexts.push_back(animatedText);')
check(0 <= side < push, 'the side is picked (from the drift) before the text joins the row')
check('activeTexts.empty() ? 0 : activeTexts.back()->getRowSide()' in mapcpp, 'the previous side is the newest text of the tile')
check('chaos::textrow::layout(rowItems.data(), static_cast<int>(rowItems.size()), ANIMATED_TEXT_HORIZONTAL_PADDING, rowOffsets.data());'
      in mapcpp, 'the row goes through the header with the base padding')
check('setOffset(Point(rowOffsets[i], 0))' in mapcpp, 'the offsets of the row are set')
attached = by_file.get('src/client/animatedtext.cpp', '')
check('+            m_attachedLastOffset.x += chaos::textrow::creatureCentreX(creature->getDisplacementX(), creature->usesNegativeDisplacement());'
      in attached, 'an attached number is centred on its creature')
header = by_file.get('src/client/animatedtext.h', '')
check('void setRowSide(int side)' in header and 'int getRowSide()' in header and 'int m_rowSide = 1;' in header, 'the row side')
hdr = by_file.get('src/client/chaostextrow.h', '')
check('#include' not in hdr, 'the header is pure (no include at all)')
check('constexpr int kPadding = 4;' in hdr, 'the header names the base padding')
logic = open(LOGIC, encoding='utf-8').read()
check('L.nextSide(group, L.squareKey(pos), now)' in logic, 'game_damagescatter turns the pull per square')

# context: symmetric hunks of 3 lines in the engine files
for path, sec in by_file.items():
    if path.endswith('chaostextrow.h'):
        continue
    for h in re.split(r'(?m)^(?=@@ )', sec)[1:]:
        lines = h.splitlines()[1:]
        kinds = [l[:1] for l in lines]
        lead = 0
        while lead < len(kinds) and kinds[lead] == ' ':
            lead += 1
        trail = 0
        while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
            trail += 1
        check(lead == trail == 3, '%s hunk %r has %d leading and %d trailing context lines' % (path, h.splitlines()[0], lead, trail))

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for path, sec in by_file.items():
            if path.endswith('chaostextrow.h'):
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
            check(os.path.exists(os.path.join(tmp, 'src', 'client', 'chaostextrow.h')), 'the header is written')
            done = open(os.path.join(tmp, 'src', 'client', 'map.cpp'), encoding='utf-8').read()
            check('chaos::textrow::layout' in done and 'bool firstText' not in done, 'applied')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base, capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('text row patch tests: ok')
