#!/usr/bin/env python3
"""Guard for client base patch 0266: the missions of the Quest Log wrap inside their row (UI tour 2026-12-22;
client/BASE.md "0266").

Checks on the patch text: it is the only patch numbered 0266, it touches only mods/game_questlog/questlog.lua, every hunk
has as many leading as trailing context lines, both lists of missions (the server's and the campaign's) wrap and the quest
lines do not. missionRowHeight and wrapMission run in LuaJIT or Lua 5.3 on fake widgets.
Run: python3 -I client/tools/questlog_wrap_patch_test.py (standard library)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0266-questlog-wrapped-missions.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


check([f for f in sorted(os.listdir(PATCHES)) if f.startswith('0266-')] == [NAME], 'one patch numbered 0266')
with open(os.path.join(PATCHES, NAME), encoding='utf-8') as fh:
    text = fh.read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == ['mods/game_questlog/questlog.lua'], 'files: %r' % touched)

hunks = re.split(r'^@@ .*@@.*$', text, flags=re.M)[1:]
check(len(hunks) == 3, 'three hunks')
for hunk in hunks:
    lines = [l for l in hunk.split('\n') if l[:1] in (' ', '+', '-')]
    lead = trail = 0
    while lead < len(lines) and lines[lead].startswith(' '):
        lead += 1
    while trail < len(lines) and lines[-1 - trail].startswith(' '):
        trail += 1
    check(lead == trail, 'symmetric hunk context (%d / %d)' % (lead, trail))
for hunk, what in zip(hunks[1:], ('setText(replaced)', 'setText(mission.name)')):
    check(re.search(re.escape(what) + r'\n\+\t\twrapMission\(widget\)\n', hunk), 'wraps after ' + what)

added = '\n'.join(l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++'))
check(added.count('wrapMission(widget)') == 3, 'only the two lists of missions wrap')
code = added[added.index('local MISSION_AIR'):]
# the function's last `end` is a context line of the hunk (the one of keptChild moved down)
code = code[:code.index('\n\tend\n', code.index('local function wrapMission')) + 5] + '\nend\n'
LUA = 'AnchorRight = 2\n' + code + r'''
local fails = 0
local function eq(x, y, what)
  if x ~= y then fails = fails + 1; print('FAIL ' .. what .. ': ' .. tostring(x) .. ' / ' .. tostring(y)) end
end
eq(missionRowHeight(24, 14), 24, 'one line keeps the row')
eq(missionRowHeight(24, 27), 37, 'two lines')
eq(missionRowHeight(36, 14), 36, 'the phone row')
local note = { h = 14, anchors = {} }
function note:addAnchor(a, id, b) self.anchors[a] = id end
function note:setMarginRight(v) self.right = v end
function note:setTextWrap(v) self.wrap = v end
function note:getHeight() return self.h end
local row = { h = 24, sets = 0 }
function row:recursiveGetChildById(id) return id == 'noteText' and note or nil end
function row:getHeight() return self.h end
function row:setHeight(v) self.h = v; self.sets = self.sets + 1 end
wrapMission(row)
eq(note.wrap, true, 'the text wraps')
eq(note.anchors[AnchorRight], 'parent', 'inside the row')
note:onGeometryChange()
eq(row.sets, 0, 'one line: the row is left alone')
note.h = 40
note:onGeometryChange()
eq(row.h, 50, 'three lines: the row grows')
note:onGeometryChange()
eq(row.sets, 1, 'the same height is not set again (no loop)')
note.h = 14
note:onGeometryChange()
eq(row.h, 24, 'a wider list: back to one line')
os.exit(fails == 0 and 0 or 1)
'''
lua = testskip.which('luajit', 'lua5.3')
if lua:
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'w.lua')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(LUA)
        r = subprocess.run([lua, path], capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
        check(r.returncode == 0, 'wrapMission in ' + os.path.basename(lua))

if fails:
    print('questlog_wrap_patch_test: %d failed' % fails)
    sys.exit(1)
print('questlog_wrap_patch_test: OK')
