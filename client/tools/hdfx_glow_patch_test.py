#!/usr/bin/env python3
"""Guard for client base patch 0243: HD effects without flicker (owner bug 2026-12-08; client/BASE.md "0243",
client/MANIFEST.md "HD effects (O801)").

The patch adds src/framework/graphics/chaosglownest.h and src/client/chaoshdfxglow.h (pure, tested by
client/tools/chaoshdfxglow_test.cpp), makes the additive range of the draw queue (0152) nest, and draws the effects of a glow
batch that come from an HD sheet (0220) after the additive range with their row's own blend. This test reads the patch text
and checks that
  * it is the only patch numbered 0243 and touches only its files,
  * DrawQueueConditionGlow changes the blend only through the depth, DrawQueue::draw resets it, the depth is a member of
    DrawQueue,
  * MapView::drawFloor splits the batch by Effect::drawsHd, keeps one setGlow for the sprite range and draws the HD effects
    after it; Effect::drawsHd is declared and defined, and drawHd itself is unchanged,
  * the lines it removes are only the old glow start / end and the old batch loop,
  * every hunk of a file that existed has three context lines on both sides,
  * no later patch removes one of its lines,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root with
0001-0240 applied> it also runs patch --dry-run on the real tree.
Run: python3 -I client/tools/hdfx_glow_patch_test.py (standard library only)."""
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
NAME = '0243-hd-effects-glow-blend.patch'
FILES = ['src/client/chaoshdfxglow.h', 'src/client/effect.cpp', 'src/client/effect.h', 'src/client/mapview.cpp',
         'src/framework/graphics/chaosglownest.h', 'src/framework/graphics/drawqueue.cpp',
         'src/framework/graphics/drawqueue.h']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0243-')] == [NAME], 'one patch numbered 0243')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
check(text.startswith('# Chaos: HD effects without flicker'), 'the header comment')
body = text[text.index('diff -'):]
sections = re.split(r'(?m)^(?=diff -)', body)[1:]
touched = [re.match(r'diff -\S+ a/(\S+) b/', s).group(1) for s in sections]
check(touched == FILES, 'the files the patch touches: %r' % touched)
by_file = dict(zip(touched, sections))


def added(path):
    return [l[1:] for l in by_file.get(path, '').splitlines() if l.startswith('+') and not l.startswith('+++')]


def removed(path):
    return [l[1:] for l in by_file.get(path, '').splitlines() if l.startswith('-') and not l.startswith('---')]


# the removed lines: the old glow start / end and the old batch loop, nothing else
check(removed('src/framework/graphics/drawqueue.cpp') == [
    'void DrawQueueConditionGlow::start(DrawQueue*)',
    '    g_painter->setCompositionMode(Painter::CompositionMode_AddAlpha);',
    'void DrawQueueConditionGlow::end(DrawQueue*)',
    '    g_painter->setCompositionMode(Painter::CompositionMode_Normal);'], 'drawqueue.cpp removes only the old start / end')
check(removed('src/client/mapview.cpp') == ['        for (const Map::GlowDraw& g : glowBatch.items())'],
      'mapview.cpp removes only the old batch loop')
for path in FILES:
    if path not in ('src/framework/graphics/drawqueue.cpp', 'src/client/mapview.cpp'):
        check(removed(path) == [], '%s only adds lines' % path)

dq = '\n'.join(added('src/framework/graphics/drawqueue.cpp'))
check('if (queue->m_glowDepth.enter())\n        g_painter->setCompositionMode(Painter::CompositionMode_AddAlpha);' in dq,
      'the glow start turns additive only at depth 0')
check('if (queue->m_glowDepth.leave())\n        g_painter->setCompositionMode(Painter::CompositionMode_Normal);' in dq,
      'the glow end turns normal only when the last range closes')
check('    m_glowDepth.reset();' in dq, 'DrawQueue::draw resets the depth')
dqh = '\n'.join(added('src/framework/graphics/drawqueue.h'))
check('#include <framework/graphics/chaosglownest.h>' in dqh and 'chaos::glownest::Depth m_glowDepth;' in dqh,
      'the depth is a member of DrawQueue')

mv = '\n'.join(added('src/client/mapview.cpp'))
check('#include "chaoshdfxglow.h"' in mv and '#include "effect.h"' in mv, 'mapview.cpp includes the headers')
check('chaos::hdfx::splitGlowBatch(glowBatch.items()' in mv and
      'Effect::drawsHd(chaos::hdfx::kKindEffect, g.effect->getId())' in mv, 'the batch is split by Effect::drawsHd')
sec = by_file['src/client/mapview.cpp']
i_glow = sec.find('for (size_t i : glowItems)')
i_set = sec.find('g_drawQueue->setGlow(glowStart);')
i_hd = sec.find('for (size_t i : hdItems)')
check(0 <= i_glow < i_set < i_hd, 'the sprite range, its one setGlow, then the HD effects')
check(sec.count('setGlow(') == 1, 'one setGlow in the batch')
check('static bool drawsHd(int kind, uint32 id);' in '\n'.join(added('src/client/effect.h')), 'Effect::drawsHd declared')
ec = '\n'.join(added('src/client/effect.cpp'))
check('bool Effect::drawsHd(int kind, uint32 id)' in ec, 'Effect::drawsHd defined')
check('drawHd(' not in ec.replace('drawsHd', ''), 'Effect::drawHd itself is unchanged')
for h in ('src/framework/graphics/chaosglownest.h', 'src/client/chaoshdfxglow.h'):
    src = '\n'.join(added(h))
    check('#include <framework' not in src and '#include "' not in src, '%s is pure (no engine include)' % h)

for f in files:
    if f > NAME:
        gone = [l[1:] for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines()
                if l.startswith('-') and not l.startswith('---')]
        check(not any('m_glowDepth' in l or 'splitGlowBatch' in l or 'drawsHd' in l for l in gone),
              'no later patch removes 0243: ' + f)

for path, sec in by_file.items():
    for h in re.split(r'(?m)^(?=@@ )', sec)[1:]:
        if path.endswith('chaosglownest.h') or path.endswith('chaoshdfxglow.h'):
            continue
        kinds = [l[:1] for l in h.splitlines()[1:]]
        lead = 0
        while lead < len(kinds) and kinds[lead] == ' ':
            lead += 1
        trail = 0
        while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
            trail += 1
        check(lead == 3 and trail == 3, '%s hunk %r has %d leading and %d trailing context lines' % (path, h.splitlines()[0], lead, trail))

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for path, sec in by_file.items():
            hunks = re.split(r'(?m)^(?=@@ )', sec)[1:]
            if hunks and hunks[0].startswith('@@ -0,0 '):
                continue
            full = os.path.join(tmp, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            out = []
            for n, h in enumerate(hunks, 1):
                out.append('// filler before hunk %d' % n)
                out += [l[1:] for l in h.splitlines()[1:] if l[:1] in (' ', '-')]
                out.append('// filler after hunk %d' % n)
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, NAME)], cwd=tmp, capture_output=True, text=True)
        check(r.returncode == 0, 'patch -p1 --fuzz=0 applies to a tree of its own context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            for h in ('src/framework/graphics/chaosglownest.h', 'src/client/chaoshdfxglow.h'):
                check(os.path.exists(os.path.join(tmp, h)), h + ' is written')
            check('m_glowDepth' in open(os.path.join(tmp, 'src/framework/graphics/drawqueue.cpp'), encoding='utf-8').read(), 'applied')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base, capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('hd effects glow patch tests: ok')
