#!/usr/bin/env python3
"""Guard for client base patch 0265: the quest guide wisp off by default, at every level when on (owner 2026-12-21,
"Pode deixar o espirito guia desligado, com a opção de ligar. Ele funciona em todos os lvls."; client/BASE.md "0265").

Checks on the patch text:
  * it is the only patch numbered 0265 and touches dataset.lua, interface.otui and settings.lua of mods/client_settings,
  * dataset.lua: the `questGuide` default goes from true to false and nothing else changes there,
  * interface.otui: the "Quest guide after level 50" box goes, the box reads `value == true`, the tooltip names every level,
  * settings.lua: migrateQuestGuideDefaultOff is defined once and called once, right after 0262's migrateFieldTimersDefaultOff,
  * each hunk has as many leading as trailing context lines,
then applies the patch with patch --fuzz=0 on a tree rebuilt from the lines 0232, 0247 and 0262 add, and runs the migration
cut from the patch in LuaJIT (or Lua 5.3) on a fake g_settings like the engine's.
Run: python3 -I client/tools/quest_guide_off_patch_test.py (standard library; skips a part when patch or Lua is missing)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0265-quest-guide-off-all-levels.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(name):
    with open(os.path.join(PATCHES, name), encoding='utf-8') as fh:
        return fh.read()


def lines_of(name, path):
    """The context and added lines of one file of a patch, in order (what the file holds after it)."""
    out, on = [], False
    for line in read(name).split('\n'):
        if line.startswith('+++ '):
            on = line.endswith(path)
            continue
        if line.startswith('diff ') or line.startswith('--- '):
            on = False
            continue
        if on and line[:1] in (' ', '+'):
            out.append(line[1:])
    return out


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0265-')] == [NAME], 'one patch numbered 0265')
text = read(NAME)
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['mods/client_settings/classes/dataset.lua', 'mods/client_settings/options/interface.otui',
                  'mods/client_settings/settings.lua'], 'files: %r' % touched)

parts = dict((re.match(r'(\S+)', p).group(1), p) for p in re.split(r'^--- a/', text, flags=re.M)[1:])
data = parts['mods/client_settings/classes/dataset.lua']
rem = [l[1:].strip() for l in data.splitlines() if l.startswith('-') and not l.startswith('---')]
add = [l[1:].strip() for l in data.splitlines() if l.startswith('+') and not l.startswith('+++')]
check(rem == ['value = true,'] and len(add) == 1 and add[0].startswith('value = false,'), 'dataset: %r -> %r' % (rem, add))
check('  questGuide = {' in data, 'the change is in the questGuide block')

ui = parts['mods/client_settings/options/interface.otui']
ui_rem = '\n'.join(l for l in ui.splitlines() if l.startswith('-'))
ui_add = '\n'.join(l for l in ui.splitlines() if l.startswith('+'))
check('id: questGuideAlways' in ui_rem and 'questGuideAlways' not in ui_add, 'the after level 50 box goes')
check('self:setChecked(value == true)' in ui, 'the box is on only when the option is true')
check('at every level' in ui_add and 'below level 50' not in ui_add, 'the tooltip names every level')

sett = parts['mods/client_settings/settings.lua']
check([l for l in sett.splitlines() if l.startswith('-') and not l.startswith('---')] == [], 'settings.lua only adds')
check(sett.count('local function migrateQuestGuideDefaultOff()') == 1, 'one migration function')
check(re.search(r'^ +migrateFieldTimersDefaultOff\(\)\n\+ +migrateQuestGuideDefaultOff\(\)$', sett, re.M) is not None,
      'called right after the 0262 migration')

for hunk in re.split(r'^@@ .*@@.*$', text, flags=re.M)[1:]:
    body = [l for l in hunk.split('\n') if l[:1] in (' ', '+', '-') and not l.startswith(('---', '+++'))]
    lead = next((i for i, l in enumerate(body) if not l.startswith(' ')), len(body))
    trail = next((i for i, l in enumerate(reversed(body)) if not l.startswith(' ')), len(body))
    check(lead == trail, 'symmetric hunk context (%d / %d)' % (lead, trail))

# apply on a tree rebuilt from what 0232, 0247 and 0262 leave in the three files
if shutil.which('patch'):
    with tempfile.TemporaryDirectory() as d:
        base = os.path.join(d, 'mods', 'client_settings')
        os.makedirs(os.path.join(base, 'classes'))
        os.makedirs(os.path.join(base, 'options'))
        ds = lines_of('0232-quest-guide-option.patch', 'dataset.lua')
        it = lines_of('0232-quest-guide-option.patch', 'interface.otui')
        it = it[:it.index('          self:setChecked(value == true)') + 2]
        ws = lines_of('0247-window-size-option.patch', 'interface.otui')[3:]
        st = lines_of('0262-field-timers-default-off.patch', 'settings.lua')
        for rel, body in (('classes/dataset.lua', ds), ('options/interface.otui', it + ws), ('settings.lua', st)):
            with open(os.path.join(base, rel), 'w', encoding='utf-8') as fh:
                fh.write('\n' * 200 + '\n'.join(body) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', d, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0 after 0232, 0247, 0262: ' + r.stdout + r.stderr)
        if r.returncode == 0:
            with open(os.path.join(base, 'options', 'interface.otui'), encoding='utf-8') as fh:
                got = fh.read()
            check('questGuideAlways' not in got and 'size: 505 24' in got, 'one quest guide row left')
else:
    print('quest_guide_off_patch_test: no patch, the apply skipped')

plus = '\n'.join(l[1:] for l in sett.splitlines() if l.startswith('+') and not l.startswith('+++'))
start = plus.index('local function migrateQuestGuideDefaultOff()')
fn = plus[start:plus.index('\nend', start) + 4]
LUA = r'''
local store
g_settings = {
  setDefault = function(k, v) if store[k] == nil then store[k] = v end end,
  set = function(k, v) store[k] = v end,
  getBoolean = function(k) return store[k] == true end,
}
%s
local fails = 0
local function eq(a, b, what) if a ~= b then fails = fails + 1; print('FAIL ' .. what .. ': ' .. tostring(a)) end end
local function start(saved)
  store = saved
  g_settings.setDefault('questGuide', false)
  migrateQuestGuideDefaultOff()
end
start({}); eq(store.questGuide, false, 'a new install: off'); eq(store.chaosQuestGuideOffV1, true, 'marked done')
start({questGuide = true}); eq(store.questGuide, false, 'an old install at the old default: off')
start({questGuide = true}); store.questGuide = true; migrateQuestGuideDefaultOff()
eq(store.questGuide, true, 'once: the guide turned on after the migration stays on')
os.exit(fails == 0 and 0 or 1)
''' % fn
lua = shutil.which('luajit') or shutil.which('lua5.3')
if lua:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'm.lua')
        with open(path, 'w') as fh:
            fh.write(LUA)
        r = subprocess.run([lua, path], capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'the migration in ' + os.path.basename(lua))
else:
    print('quest_guide_off_patch_test: no luajit or lua5.3, the Lua part skipped')

if fails:
    print('quest_guide_off_patch_test: %d failed' % fails)
    sys.exit(1)
print('quest_guide_off_patch_test: OK')
