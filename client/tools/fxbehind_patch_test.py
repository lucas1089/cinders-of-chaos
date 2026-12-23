#!/usr/bin/env python3
"""Guard for client base patch 0249: magic effects behind the characters (O994, owner 2026-12-12; client/BASE.md "0249").

The patch adds src/client/chaosfxbehind.h (pure, tested by client/tools/chaosfxbehind_test.cpp), plans the effects of a floor in
MapView::drawFloor so an effect that reaches a creature is drawn before that creature, makes Tile::drawTop skip a planned
effect, and adds the option effectsBehindCreatures (Options > Graphics, default on). This test reads the patch text and checks
that
  * it is the only patch numbered 0249 and touches only its files, and only adds lines,
  * every hunk of a file that existed has three context lines on both sides and the right counts, and every context line of
    an engine file is a line an earlier base patch wrote or kept (the base tree is not in git),
  * Tile::drawTop skips a stamped effect before the glow deferral of 0152; the planning filter is drawTop's (0116 limit,
    hidden, loot highlight, ground effects of 0055),
  * MapView::drawFloor plans once, draws the plan on both per-tile loops after the floor widget and before the creatures,
    draws what is left before the glow batch and ends the floor; one setGlow, only for the glow range,
  * the switch is on by default in the engine and in the dataset, the Lua names, the option row, the pt-BR of its texts,
  * the header is pure,
and applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root with
0001-0248 applied> it also runs patch --dry-run on the real tree.
Run: python3 -I client/tools/fxbehind_patch_test.py (standard library only; luajit or lua5.3 for the dataset entry)."""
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
PT_BR = os.path.join(HERE, '..', 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua')
NAME = '0249-effects-behind-characters.patch'
HEADER = 'src/client/chaosfxbehind.h'
FILES = [HEADER, 'src/client/effect.h', 'src/client/luafunctions_client.cpp', 'src/client/map.h', 'src/client/mapview.cpp',
         'src/client/tile.cpp', 'src/client/tile.h', 'mods/client_settings/classes/dataset.lua',
         'mods/client_settings/options/graphics.otui']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0249-')] == [NAME], 'one patch numbered 0249')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
check(text.startswith('# Chaos: magic effects behind the characters'), 'the header comment')
body = text[text.index('diff -'):]
sections = re.split(r'(?m)^(?=diff -)', body)[1:]
touched = [re.match(r'diff -\S+ a/(\S+) b/', s).group(1) for s in sections]
check(touched == FILES, 'the files the patch touches: %r' % touched)
by_file = dict(zip(touched, sections))


def hunks(path):
    return re.split(r'(?m)^(?=@@ )', by_file.get(path, ''))[1:]


def added(path):
    return [l[1:] for l in by_file.get(path, '').splitlines() if l.startswith('+') and not l.startswith('+++')]


check(not [l for l in body.splitlines() if l.startswith('-') and not l.startswith('---')], 'the patch removes no line')
for f in files:
    if f > NAME:
        gone = [l[1:] for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines()
                if l.startswith('-') and not l.startswith('---')]
        check(not any('fxBehind' in l or 'chaosBehindStamp' in l or 'EffectsBehind' in l for l in gone),
              'no later patch removes 0249: ' + f)

# counts, symmetric context, context lines known from earlier patches
earlier = set()
for f in files:
    if f < NAME:
        for l in open(os.path.join(PATCHES, f), encoding='utf-8').read().splitlines():
            if l[:1] in ('+', ' ') and not l.startswith('+++'):
                earlier.add(l[1:])
for path in FILES:
    for h in hunks(path):
        head = h.splitlines()[0]
        m = re.match(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', head)
        lines = h.splitlines()[1:]
        if path == HEADER:
            check(head.startswith('@@ -0,0 ') and len(lines) == int(head.split(',')[-1].split()[0]), 'the new header hunk')
            continue
        check(m is not None, '%s hunk header %r' % (path, head))
        ctx = [l for l in lines if l[:1] == ' ']
        plus = [l for l in lines if l[:1] == '+']
        check(len(ctx) == int(m.group(2)) and len(ctx) + len(plus) == int(m.group(4)), '%s %s counts' % (path, head))
        kinds = [l[:1] for l in lines]
        lead = 0
        while lead < len(kinds) and kinds[lead] == ' ':
            lead += 1
        trail = 0
        while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
            trail += 1
        check(lead == 3 and trail == 3, '%s hunk %r has %d leading and %d trailing context lines' % (path, head, lead, trail))
        for l in ctx:
            if l[1:].strip():
                check(l[1:] in earlier, '%s: context line known from an earlier patch: %r' % (path, l[1:]))

# Tile::drawTop: the skip before the glow deferral; the planning filter is drawTop's
tile = by_file.get('src/client/tile.cpp', '')
top = hunks('src/client/tile.cpp')[0] if hunks('src/client/tile.cpp') else ''
check(0 <= top.find('+        if (g_map.skipsEffectInTop(m_effects[i]->chaosBehindStamp))') < top.find('g_map.deferGlowEffect('),
      'drawTop skips a stamped effect before the glow deferral of 0152')
fn = '\n'.join(added('src/client/tile.cpp'))
m = re.search(r'bool Tile::drawsEffectInTop\(int i\)\n\{\n(.*?)\n\}', fn, re.S)
check(m is not None, 'Tile::drawsEffectInTop defined')
if m:
    for term in ('m_fill != Color::alpha', 'chaosFirstDrawnEffect(m_effects)', 'chaosAlwaysDrawEffect(effect)',
                 'effect->isHidden()', 'Otc::LootHighlightEffectId', 'g_map.isGroundEffect(effect->getId())'):
        check(term in m.group(1), 'the planning filter has drawTop\'s %s' % term)
check('void Tile::drawEffectBehind(int i, const Point& dest, LightView* lightView)' in fn and
      'dest - m_drawElevation * g_sprites.getOffsetFactor()' in fn, 'drawEffectBehind draws where drawTop would')
check('m_walkingCreatures' in fn and 'thing->isCreature()' in fn, 'a standing or a walking creature counts')
th = '\n'.join(added('src/client/tile.h'))
for decl in ('bool drawsEffectInTop(int i);', 'void drawEffectBehind(int i, const Point& dest, LightView* lightView = nullptr);',
             'bool hasCreatureForEffects();', 'int chaosEffectCount() const', 'const EffectPtr& chaosEffectAt(int i) const'):
    check(decl in th, 'tile.h declares ' + decl)

# MapView::drawFloor
mv = by_file.get('src/client/mapview.cpp', '')
mvh = hunks('src/client/mapview.cpp')
check(len(mvh) == 5, 'five mapview hunks: %d' % len(mvh))
check('+#include "chaosfxbehind.h"' in mv, 'mapview.cpp includes the header')
sites = [h for h in mvh if '+            drawEffectsBehindOf(tile);' in h]
check(len(sites) == 2, 'the plan is drawn on both per-tile loops: %d' % len(sites))
for h in sites:
    check(h.find(' drawFloorWidgetOf(tile, tileDrawPos);') < h.find('+            drawEffectsBehindOf(tile);') <
          h.find(' if (m_crosshair && tile == crosshairTile) {'), 'after the floor widget, before the crosshair and the creatures')
plan = '\n'.join(added('src/client/mapview.cpp'))
check(plan.count('g_map.beginEffectsBehindFloor();') == 1 and plan.count('g_map.endEffectsBehindFloor();') == 1,
      'one begin and one end of the floor')
check(plan.count('setGlow(') == 1 and 'if (drawn && blend == chaos::fxbehind::BlendGlowRange)' in plan,
      'one setGlow, for the glow range only')
check('effect->chaosBehindStamp = fxBehindStamp;' in plan and 'fxBehindPlan.finish();' in plan, 'planned effects stamped')
check('Effect::drawsHd(chaos::hdfx::kKindEffect' in plan and 'g_map.isGlowListed(id)' in plan, 'the blend from the glow list and HD')
check('if (!tile->drawsEffectInTop(i))' in plan, 'the plan uses drawTop\'s filter')
check('static chaos::fxbehind::Grid fxBehindGrid;' in plan and 'static chaos::fxbehind::Plan<FxBehindSlot> fxBehindPlan;' in plan,
      'the grid and the plan are reused frame to frame')
check('std::vector<' not in plan and 'make_unique' not in plan and 'new ' not in plan, 'no container made in drawFloor')
last = mvh[-1] if mvh else ''
check(0 <= last.find('fxBehindPlan.pending(drawBehindSlots);') < last.find('g_map.endEffectsBehindFloor();') <
      last.find(' g_map.endGlowFloor();'), 'what is left is drawn, then the floor ends, before the glow batch')
check('Missile' not in plan and 'missile->' not in plan, 'missiles are not touched')

# map.h, effect.h, Lua
mh = '\n'.join(added('src/client/map.h'))
check('bool m_fxBehindOn = true;' in mh, 'the engine switch is on by default')
check('bool m_fxBehindActive = false;' in mh and 'uint32 m_fxBehindStamp = 0;' in mh, 'off between floors, stamp 0')
check('return chaos::fxbehind::skipInTop(m_fxBehindActive, effectStamp, m_fxBehindStamp);' in mh, 'the skip rule of the header')
check('uint32 chaosBehindStamp = 0;' in '\n'.join(added('src/client/effect.h')), 'the stamp of an effect')
lua = '\n'.join(added('src/client/luafunctions_client.cpp'))
check(re.findall(r'bindSingletonFunction\("g_map", "(\w+)"', lua) == ['setEffectsBehindCreatures', 'isEffectsBehindCreatures'],
      'the Lua names')
hdr = '\n'.join(added(HEADER))
check('#include <framework' not in hdr and '#include "' not in hdr, 'the header is pure')

# the option
ds = '\n'.join(added('mods/client_settings/classes/dataset.lua'))
check(' showWholeMenu = {' in hunks('mods/client_settings/classes/dataset.lua')[0], 'dataset entry before showWholeMenu (after 0247)')
og = hunks('mods/client_settings/options/graphics.otui')[0] if hunks('mods/client_settings/options/graphics.otui') else ''
check('Small icons under the health bar' in og and 'id: resetButton' in og, 'the row after the debuff icons row, before reset')
ogp = '\n'.join(added('mods/client_settings/options/graphics.otui'))
check('id: effectsBehindCreatures' in ogp and "getOption('effectsBehindCreatures')" in ogp and 'value ~= false' in ogp,
      'the checkbox is the option, checked unless off')
pt = open(PT_BR, encoding='utf-8').read()
for s in re.findall(r"tr\('((?:[^'\\]|\\.)*)'\)", ogp):
    check(('["%s"]' % s) in pt, 'pt-BR of %r' % s[:50])
m = re.search(r'^  effectsBehindCreatures = \{\n(.*?)\n  \},$', ds, re.S | re.M)
check(m is not None, 'dataset entry found')
luabin = testskip.which('luajit', 'lua5.3')
if m and luabin:
    prog = ('local calls = {}\ng_map = {setEffectsBehindCreatures = function(v) calls[#calls + 1] = tostring(v) end}\n'
            'local e = {\n' + m.group(1) + '\n}\nassert(e.value == true)\nassert(e.apply(false) == true)\n'
            'assert(e.apply(true) == true)\nassert(calls[1] == "false" and calls[2] == "true")\n'
            'g_map = {}\nassert(e.apply(true) == true)\ng_map = nil\nassert(e.apply(false) == true)\nprint("ok")\n')
    with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False) as fh:
        fh.write(prog)
        path = fh.name
    try:
        r = subprocess.run([luabin, path], capture_output=True, text=True)
        check(r.returncode == 0 and 'ok' in r.stdout, 'dataset entry runs: %s %s' % (r.stdout, r.stderr))
    finally:
        os.unlink(path)

patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        for path in FILES:
            hs = hunks(path)
            if not hs or hs[0].startswith('@@ -0,0 '):
                continue
            full = os.path.join(tmp, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            # the context at the line each hunk names, filler elsewhere: the two identical loop hunks of mapview.cpp are told
            # apart by their distance, as on the real tree (0078 put them 28 lines apart)
            heads = [re.match(r'@@ -(\d+),(\d+) ', h).groups() for h in hs]
            out = ['// filler %d' % i for i in range(max(int(a) + int(c) for a, c in heads) + 5)]
            for (a, c), h in zip(heads, hs):
                ctxl = [l[1:] for l in h.splitlines()[1:] if l[:1] in (' ', '-')]
                out[int(a) - 1:int(a) - 1 + int(c)] = ctxl
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, NAME)], cwd=tmp, capture_output=True, text=True)
        check(r.returncode == 0, 'patch -p1 --fuzz=0 applies to a tree of its own context: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            check(os.path.exists(os.path.join(tmp, HEADER)), 'the header is written')
            got = open(os.path.join(tmp, 'src/client/mapview.cpp'), encoding='utf-8').read()
            check(got.count('drawEffectsBehindOf(tile);') == 2, 'both loops patched')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base, capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('effects behind the characters patch tests: ok')
