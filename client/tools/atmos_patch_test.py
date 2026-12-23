#!/usr/bin/env python3
"""Guard for client base patches 0237, 0238 and 0239: the map atmosphere (O895; client/BASE.md "0237" to "0239",
client/MANIFEST.md "Map atmosphere (O895)").

This test reads the three patch texts and checks that
  * each number has one patch, and they touch only their files (0237 the shader inputs and the water mask, 0238 the light map,
    0239 the option in client_settings),
  * 0237 and 0238 only add lines, except two lines of 0237 (MAX_UNIFORM_LOCATIONS 30 -> 32, a comma after the last uniform
    id of 0200) and the fillSoft call of 0238 (the capped global light and the gain),
  * the uniform names of 0237 are the ones chaos_map_vertex.frag / chaos_map_atmos.frag declare, from id 20 (after u_Src 19 of
    0200), and fit under MAX_UNIFORM_LOCATIONS; g_shaders.setMapAtmos and g_map.setLightGlow are bound,
  * the new headers chaosmapatmos.h and chaoslightatmos.h exist in the patches (their tests are client/tools/*_test.cpp),
  * every hunk of a file that existed has its context on both sides (fewer only at a file's start or end),
  * the dataset entry `atmosphere` of 0239 runs in Lua (luajit or lua5.3 when present): value 0, its apply calls
    game_visualfx.onOption('atmosphere', value) and survives a client without the module,
  * every tr() text the patches add has its pt-BR in client_chaos_locale/pt_br.lua,
and applies each patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root with
0001-0236 applied> it also runs the three in order with patch --dry-run on the real tree.
Run: python3 -I client/tools/atmos_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CLIENT = os.path.dirname(HERE)
PATCHES = os.path.join(CLIENT, 'base-patches')
NAMES = ['0237-map-atmosphere.patch', '0238-light-glow.patch', '0239-atmosphere-option.patch']
FILES = {
    NAMES[0]: ['src/framework/graphics/chaosmapatmos.h', 'src/framework/graphics/shaderprogram.h',
               'src/framework/graphics/paintershaderprogram.h', 'src/framework/graphics/paintershaderprogram.cpp',
               'src/framework/graphics/shadermanager.h', 'src/framework/graphics/shadermanager.cpp',
               'src/framework/graphics/drawqueue.h', 'src/framework/core/graphicalapplication.cpp',
               'src/framework/luafunctions.cpp', 'src/client/item.h', 'src/client/item.cpp', 'src/client/mapview.h',
               'src/client/mapview.cpp'],
    NAMES[1]: ['src/client/chaoslightatmos.h', 'src/client/lightview.h', 'src/client/lightview.cpp', 'src/client/map.h',
               'src/client/luafunctions_client.cpp', 'src/client/mapview.h', 'src/client/mapview.cpp'],
    NAMES[2]: ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/graphics.otui'],
}
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def sections(text):
    """[(file, [hunk text, ...])] of a unified diff: the hunks of each `+++ b/FILE` up to the next `--- ` header"""
    res, cur, hunk = [], None, None
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('--- ') and i + 1 < len(lines) and lines[i + 1].startswith('+++ b/'):
            cur = (lines[i + 1][6:], [])
            res.append(cur)
            hunk = None
            i += 2
            continue
        if cur is not None and line.startswith('@@ '):
            hunk = [line]
            cur[1].append(hunk)
        elif hunk is not None and line[:1] in (' ', '+', '-', '\\'):
            hunk.append(line)
        i += 1
    return [(f, ['\n'.join(h) for h in hs]) for f, hs in res]


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
texts = {}
for name in NAMES:
    num = name[:4]
    check([f for f in files if f.startswith(num + '-')] == [name], 'one patch numbered ' + num)
    if name in files:
        texts[name] = read(os.path.join(PATCHES, name))
check(not [f for f in files if f.startswith('0236-') and 'atmos' in f], 'no atmosphere patch numbered 0236 (O898 has it)')
if len(texts) != 3:
    print('%d failed' % (fails or 1))
    sys.exit(1)

secs = {name: sections(texts[name]) for name in NAMES}
for name in NAMES:
    got = [f for f, _ in secs[name]]
    check(got == FILES[name], '%s touches %r' % (name, got))
    removed = [l for l in texts[name].splitlines() if l.startswith('-') and not l.startswith('---')]
    if name == NAMES[0]:
        # the uniform limit raised, and a comma after the last id of 0200 so the atmosphere's first id can follow it
        check([l.split('//')[0].strip() for l in removed] == ['-        MAX_UNIFORM_LOCATIONS = 30'.strip(), '-        SRC_UNIFORM = 19'.strip()],
              '0237 removes only the uniform limit and the last id line: %r' % removed)
    elif name == NAMES[1]:
        # only the call of chaoslight::fillSoft in LightView::draw is rewritten (the capped global light, the gain)
        check(len(removed) == 4 and all('m_globalLight' in l or 'm_lights.data()' in l or 'const Color& base' in l or
                                        'base * k' in l for l in removed), '0238 rewrites only the fillSoft call: %r' % removed)
    for f, hunks in secs[name]:
        for h in hunks:
            head = h.splitlines()[0]
            m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', head)
            check(m is not None, 'hunk header ' + head)
            if not m:
                continue
            old_start, old_len = int(m.group(1)), int(m.group(2) or 1)
            lines = h.splitlines()[1:]
            kinds = [l[:1] for l in lines]
            # the counts of the header match the hunk
            check(sum(1 for k in kinds if k in ' -') == old_len, '%s %s: old count' % (f, head))
            check(sum(1 for k in kinds if k in ' +') == int(m.group(4) or 1), '%s %s: new count' % (f, head))
            if old_start == 0:
                check(all(k == '+' for k in kinds), 'a new file only adds: ' + f)
                continue
            lead = next((i for i, k in enumerate(kinds) if k != ' '), len(kinds))
            trail = next((i for i, k in enumerate(reversed(kinds)) if k != ' '), len(kinds))
            check(lead >= 3 or old_start == 1, '%s %s: 3 lines of context before (or the file start)' % (f, head))
            check(trail >= 3 or trail < lead, '%s %s: 3 lines of context after (or the file end)' % (f, head))

p0, p1, p2 = texts[NAMES[0]], texts[NAMES[1]], texts[NAMES[2]]
check('+        MAX_UNIFORM_LOCATIONS = 32 ' in p0, 'MAX_UNIFORM_LOCATIONS 32')
names = ['u_MapOrigin', 'u_AtmosUV'] + ['u_Atmos%d' % i for i in range(8)] + ['u_AtmosT']
for n in names:
    check('"%s"' % n in p0, 'the uniform %s is bound by 0237' % n)
check(re.search(r'ATMOS_FIRST_UNIFORM\s*=\s*20', p0) is not None, 'the atmosphere uniforms start at id 20 (after u_Src 19)')
check(20 + len(names) <= 32, 'the last uniform id is under MAX_UNIFORM_LOCATIONS')
vert = read(os.path.join(CLIENT, 'overlay', 'data', 'shaders', 'chaos_map_vertex.frag'))
frag = read(os.path.join(CLIENT, 'overlay', 'data', 'shaders', 'chaos_map_atmos.frag'))
for n in names:
    check(('uniform vec4 ' + n + ';') in vert + frag, 'the shaders declare ' + n)
check('"setMapAtmos"' in p0 and '"setLightGlow"' in p1, 'g_shaders.setMapAtmos and g_map.setLightGlow are bound')
check('+++ b/src/framework/graphics/chaosmapatmos.h' in p0 and '+++ b/src/client/chaoslightatmos.h' in p1, 'the two headers')
check(os.path.isfile(os.path.join(HERE, 'chaosmapatmos_test.cpp')) and os.path.isfile(os.path.join(HERE, 'chaoslightatmos_test.cpp')),
      'the header tests')
check('constexpr int kValues = 40;' in p0, 'kValues 40 (atmos_logic.lua A.COUNT)')
check('GL_TEXTURE2' in p0, 'the water mask on texture unit 2')

# ---- the dataset entry in Lua
added = '\n'.join(l[1:] for l in p2.splitlines() if l.startswith('+') and not l.startswith('+++'))
m = re.search(r'(?ms)^  atmosphere = \{\n.*?^  \},', added)
check(m is not None, 'the dataset entry atmosphere')
lua = testskip.which('luajit', 'lua5.3')
if m and lua:
    script = ('local calls = {}\n'
              'modules = { game_visualfx = { onOption = function(n, v) calls[#calls + 1] = n .. "=" .. tostring(v) end } }\n'
              'local t = {\n' + m.group(0) + '\n}\n'
              'assert(t.atmosphere.value == 0, "default 0 (by device)")\n'
              'assert(t.atmosphere.apply(3) == true)\n'
              'assert(calls[1] == "atmosphere=3", tostring(calls[1]))\n'
              'modules = {}\n'
              'assert(t.atmosphere.apply(1) == true, "no module: no error")\n'
              'print("ok")\n')
    r = subprocess.run([lua, '-'], input=script, capture_output=True, text=True)
    check(r.returncode == 0 and r.stdout.strip() == 'ok', 'the dataset entry runs in Lua: ' + r.stdout + r.stderr)
check("self:addOption(tr('Off (plain)'), 1, true)" in added and "self:addOption(tr('High'), 3, true)" in added,
      'the combo box Off, Low, High')
check('g_app.isMobile' in added, 'the combo box resolves "by device" like atmos_logic.lua levelOf')
check("modules.client_settings.setTempOption(self:getId(), self.currentIndex)" in added, 'the combo box saves its index')

# ---- pt-BR
ptbr = read(os.path.join(CLIENT, 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua'))
for key in re.findall(r"tr\('((?:[^'\\]|\\.)*)'\)", added):
    check('["%s"]' % key in ptbr, 'pt-BR of %r' % key[:50])

# ---- apply each patch to a tree of its own context
patch = testskip.which('patch')
if patch:
    for name in NAMES:
        tmp = tempfile.mkdtemp()
        try:
            for f, hunks in secs[name]:
                if all(h.startswith('@@ -0,0 ') for h in hunks):
                    continue
                path = os.path.join(tmp, f)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                out = []
                for n, h in enumerate(hunks, 1):
                    lines = h.splitlines()[1:]
                    kinds = [l[:1] for l in lines]
                    lead = next((i for i, k in enumerate(kinds) if k != ' '), len(kinds))
                    trail = next((i for i, k in enumerate(reversed(kinds)) if k != ' '), len(kinds))
                    start = int(re.match(r'@@ -(\d+)', h).group(1))
                    if start > 1:
                        out.append('// filler before hunk %d' % n)
                    out += [l[1:] for l in lines if l[:1] in (' ', '-')]
                    if not trail < lead:
                        out.append('// filler after hunk %d' % n)
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write('\n'.join(out) + '\n')
            r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, name)], cwd=tmp, capture_output=True, text=True)
            check(r.returncode == 0, name + ' applies to a tree of its own context: ' + r.stdout + r.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base and patch:
    tmp = tempfile.mkdtemp()
    try:
        tree = os.path.join(tmp, 't')
        shutil.copytree(base, tree, symlinks=True, ignore=shutil.ignore_patterns('.git', 'data', 'android_libs*'))
        for name in NAMES:
            r = subprocess.run([patch, '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, name)], cwd=tree, capture_output=True,
                               text=True)
            check(r.returncode == 0, name + ' on BASE_TREE after the ones before it: ' + r.stdout + r.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('atmosphere patch tests: ok')
