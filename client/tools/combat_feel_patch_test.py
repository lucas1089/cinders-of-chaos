#!/usr/bin/env python3
"""Guard for client base patch 0230: the combat feel options (O872; client/BASE.md "0230").

Checks on the patch text:
  * it is the only patch numbered 0230 and touches exactly mods/client_settings/classes/dataset.lua and options/effects.otui,
  * the three options: hitStop (default on), hitStopIntensity (default 60, steps of 5, 0-100), elementDeaths (default on),
    the same defaults the overlay modules use (game_visualfx VisualFxLogic.DEFAULTS / HitStopLogic.DEFAULT_INTENSITY),
  * each apply tells its module (game_visualfx, game_killdissolve) through onOption,
  * the OTUI panel has the two checkboxes, the label and the slider by the option ids, every text through tr() with pt-BR,
  * each hunk has 3 leading and 3 trailing context lines and consistent line counts,
  * the hunks apply with patch --fuzz=0 on the file parts base patch 0220 leaves (rebuilt from 0220's own lines; BASE_TREE=DIR
    also dry-runs the patch on a real base tree with 0001-0229 applied),
then runs the dataset entries in LuaJIT (or Lua 5.3) on fakes: the slider rounds to steps of 5 and clamps, the label text, the
modules hear the values.
Run: python3 -I client/tools/combat_feel_patch_test.py (standard library; skips the Lua part when no Lua is found)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
MODULES = os.path.join(HERE, '..', 'overlay', 'modules')
NAME = '0230-combat-feel-options.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0230-')] == [NAME], 'one patch numbered 0230')
check(files[-1] == NAME or files.index(NAME) > files.index('0229-android-play-integrity.patch'), 'after 0229')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/effects.otui'],
      'files: %r' % touched)
added = [l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++')]
removed = [l for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
check(removed == [], 'only additions')
joined = '\n'.join(added)
for name, val in (('hitStop', 'true'), ('hitStopIntensity', '60'), ('elementDeaths', 'true')):
    check(re.search(r'\n  %s = \{\n    value = %s,' % (name, val), '\n' + joined) is not None, '%s defaults to %s' % (name, val))
check("m.onOption('hitStop', value)" in joined and 'modules.game_visualfx' in joined, 'hitStop tells game_visualfx')
check("m.onOption('hitStopIntensity', v)" in joined, 'the slider tells game_visualfx')
check("modules.game_killdissolve" in joined and "m.onOption('elementDeaths', value)" in joined,
      'elementDeaths tells game_killdissolve')
for wid in ('id: hitStop', 'id: hitStopIntensity', 'id: hitStopIntensityLabel', 'id: elementDeaths'):
    check(any(l.strip() == wid for l in added), 'widget ' + wid)
check(any('minimum: 0' == l.strip() for l in added) and any('maximum: 100' == l.strip() for l in added)
      and any('step: 5' == l.strip() for l in added), 'the slider is 0-100 in steps of 5')

# the defaults the modules use
logic = open(os.path.join(MODULES, 'game_visualfx', 'visualfx_logic.lua'), encoding='utf-8').read()
check(re.search(r'hitStop = true', logic) is not None, 'VisualFxLogic.DEFAULTS.hitStop is on')
hs = open(os.path.join(MODULES, 'game_visualfx', 'hitstop_logic.lua'), encoding='utf-8').read()
check(re.search(r'H\.DEFAULT_INTENSITY = 60\b', hs) is not None, 'HitStopLogic.DEFAULT_INTENSITY is 60')
kd = open(os.path.join(MODULES, 'game_killdissolve', 'killdissolve.lua'), encoding='utf-8').read()
check("'elementDeaths'" in kd and 'function onOption' in kd, 'game_killdissolve reads elementDeaths')

# every tr() text has its pt-BR
pt = open(os.path.join(MODULES, 'client_chaos_locale', 'pt_br.lua'), encoding='utf-8').read()
keys = re.findall(r"tr\('((?:[^'\\]|\\.)*)'", joined)
check(len(keys) >= 6, 'tr() texts found: %d' % len(keys))
for k in set(keys):
    lua_key = k.replace("\\'", "'")
    check('["%s"]' % lua_key.replace('"', '\\"') in pt, 'pt-BR for %r' % lua_key)

# hunk shape
hunks = re.split(r'^@@ .*@@.*$', text, flags=re.M)[1:]
check(len(hunks) == 2, 'two hunks')
for head, hunk in zip(re.findall(r'^@@ -\d+,(\d+) \+\d+,(\d+) @@', text, re.M), hunks):
    lines = [l for l in hunk.split('\n') if l[:1] in (' ', '+', '-') and not l.startswith('---') and not l.startswith('+++')]
    lead = 0
    while lead < len(lines) and lines[lead].startswith(' '):
        lead += 1
    trail = 0
    while trail < len(lines) and lines[-1 - trail].startswith(' '):
        trail += 1
    check(lead == trail == 3, 'symmetric hunk context (%d / %d)' % (lead, trail))
    old = sum(1 for l in lines if l[:1] in (' ', '-'))
    new = sum(1 for l in lines if l[:1] in (' ', '+'))
    check((old, new) == (int(head[0]), int(head[1])), 'hunk line counts %r against %r' % ((old, new), head))


# apply on the file parts 0220 leaves: its new side of each file, rebuilt from its own hunk lines
def new_side(patch_text, path):
    out, on = [], False
    for l in patch_text.splitlines():
        if l.startswith('+++ '):
            on = l.split()[1] == 'b/' + path
            continue
        if l.startswith('diff ') or l.startswith('--- '):
            if l.startswith('diff '):
                on = False
            continue
        if on and l[:1] in (' ', '+'):
            out.append(l[1:])
    return out


patch_bin = shutil.which('patch')
p0220 = open(os.path.join(PATCHES, '0220-hd-effects.patch'), encoding='utf-8').read()
if patch_bin:
    with tempfile.TemporaryDirectory() as d:
        for path in touched:
            full = os.path.join(d, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(new_side(p0220, path)) + '\n')
        r = subprocess.run([patch_bin, '-p1', '--fuzz=0', '-d', d, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'applies with --fuzz=0 on the parts 0220 leaves')
    base = os.environ.get('BASE_TREE')
    if base:
        r = subprocess.run([patch_bin, '-p1', '--fuzz=0', '--dry-run', '-d', base, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'applies with --fuzz=0 on BASE_TREE')
else:
    print('combat_feel_patch_test: no patch tool, the apply part skipped')

LUA = r'''
local heard = {}
local label = { text = nil }
function label:setText(t) self.text = t end
GameOptions = { getLoadedWindow = function(_, name)
  return { recursiveGetChildById = function(_, id) if id == 'hitStopIntensityLabel' then return label end end }
end }
function tr(fmt, ...) return string.format(fmt, ...) end
modules = {
  game_visualfx = { onOption = function(n, v) heard[#heard + 1] = n .. '=' .. tostring(v) end },
  game_killdissolve = { onOption = function(n, v) heard[#heard + 1] = n .. '=' .. tostring(v) end },
}
local data = {
%s
}
local fails = 0
local function eq(a, b, what) if a ~= b then fails = fails + 1; print('FAIL ' .. what .. ': ' .. tostring(a)) end end
eq(data.hitStop.value, true, 'hitStop on') eq(data.hitStopIntensity.value, 60, 'intensity 60') eq(data.elementDeaths.value, true, 'deaths on')
eq(data.hitStop.apply(false), true, 'apply ok') eq(heard[#heard], 'hitStop=false', 'visualfx hears hitStop')
data.hitStopIntensity.apply(42) eq(heard[#heard], 'hitStopIntensity=40', 'rounded to steps of 5') eq(label.text, 'Hit stop strength: 40%%', 'label')
data.hitStopIntensity.apply(500) eq(heard[#heard], 'hitStopIntensity=100', 'capped at 100')
data.hitStopIntensity.apply('junk') eq(heard[#heard], 'hitStopIntensity=60', 'junk is the default')
data.hitStopIntensity.tempApply(25) eq(label.text, 'Hit stop strength: 25%%', 'temp label')
data.elementDeaths.apply(false) eq(heard[#heard], 'elementDeaths=false', 'killdissolve hears elementDeaths')
modules = {}
eq(data.hitStop.apply(true), true, 'no module: still fine')
os.exit(fails == 0 and 0 or 1)
'''

lua = shutil.which('luajit') or shutil.which('lua5.3')
if lua:
    ds = new_side(text, 'mods/client_settings/classes/dataset.lua')
    body = [l for l in ds[3:-3] if not l.lstrip().startswith('--')]
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'ds.lua')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(LUA % '\n'.join(body))
        r = subprocess.run([lua, path], capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'the dataset entries in ' + os.path.basename(lua))
else:
    print('combat_feel_patch_test: no luajit or lua5.3, the Lua part skipped')

if fails:
    print('combat_feel_patch_test: %d failed' % fails)
    sys.exit(1)
print('combat_feel_patch_test: OK')
