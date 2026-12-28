#!/usr/bin/env python3
"""Guard for client base patch 0277: two held direction keys keep walking the diagonal (O1232, owner 2026-12-28,
client/BASE.md "0277").

Checks the file list and the hunk shape, applies the patch with patch --fuzz=0 on the two files rebuilt from its own old
lines (BASE_TREE=DIR dry-runs it on a real tree with 0001-0276), then runs the walk functions of before and after the patch
under LuaJIT and Lua 5.3 on a fake keyboard with the engine's rules: one key down a press, a repeat every 30 ms for each held
key, a key down with a modifier held is not taken as a walk. The functions of before must fail each case, or the case proves nothing.
Run: python3 -I client/tools/held_diagonal_patch_test.py (standard library; a missing tool: tools/ci/testskip.py)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0277-held-keys-keep-the-diagonal.patch'
WALK = 'modules/game_walking/walking.lua'
SETTINGS = 'mods/client_settings/settings.lua'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


check(sorted(f for f in os.listdir(PATCHES) if f.startswith('0277-')) == [NAME], 'one patch numbered 0277')
with open(os.path.join(PATCHES, NAME), encoding='utf-8', newline='') as fh:
    text = fh.read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == [SETTINGS, WALK], 'files: %r' % touched)
parts = dict((re.match(r'(\S+)', p).group(1), p) for p in re.split(r'^--- a/', text, flags=re.M)[1:])


def hunks(path):
    out = []
    for m in re.finditer(r'^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@.*\n((?:[ +\-].*\n?)*)', parts[path], re.M):
        out.append((int(m.group(1)), [l for l in m.group(2).split('\n') if l]))
    return out


def side(path, sign):
    """the lines of a file's one hunk before ('-') or after ('+') the patch"""
    (_, body), = hunks(path)
    return '\n'.join(l[1:] for l in body if l[0] in (' ', sign))


check(not [l for l in hunks(WALK)[0][1] if l[0] == '-'], 'walking.lua only gains lines')
check("setTempOption('smartWalk', false)" in side(SETTINGS, '-') and "setTempOption('smartWalk', true)" in side(SETTINGS, '+')
      and "'smartWalk', false" not in side(SETTINGS, '+'), 'the reset of the controls leaves the diagonal on')

if testskip.which('patch', part='the apply'):
    with tempfile.TemporaryDirectory() as d:
        for path in touched:
            lines = []
            for start, body in hunks(path):
                lines += ['-- filler'] * (start - 1 - len(lines))
                lines += [l[1:] for l in body if l[0] in ' -']
            full = os.path.join(d, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w', encoding='utf-8', newline='') as fh:
                fh.write('\n'.join(lines + ['-- filler'] * 5) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', d, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies with --fuzz=0: ' + r.stdout + r.stderr)
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if base:
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-d', base, '-i', os.path.join(PATCHES, NAME)],
                           capture_output=True, text=True)
        check(r.returncode == 0, 'applies on BASE_TREE: ' + r.stdout + r.stderr)


def functions(sign):
    code = side(WALK, sign)
    code = code[code.index('function stopSmartWalk()'):]
    end = code.index('\nend\n', code.index('function smartWalk(dir, ticks)')) + 5
    return code[:end]


LUA = r'''
North, East, South, West, NorthEast, SouthEast, SouthWest, NorthWest = 0, 1, 2, 3, 4, 5, 6, 7
KeyboardNoModifier = 0
local now, mods, walking, option = 1000, 0, false, true
local events, steps = {}, {}
g_clock = { millis = function() return now end }
g_keyboard = { getModifiers = function() return mods end }
g_game = { cancelWalkQueue = function() end, getLocalPlayer = function() return { isWalking = function() return walking end } end }
m_settings = { getOption = function(key) assert(key == 'smartWalk') return option end }
function table.find(t, value) for k, v in pairs(t) do if v == value then return k end end end
function table.contains(t, value) return table.find(t, value) ~= nil end
function table.removevalue(t, value) for k, v in pairs(t) do if v == value then table.remove(t, k) return true end end return false end
function removeEvent(e) if e then events[e] = nil end end
function scheduleEvent(f, delay) local e = { at = now + delay, f = f } events[e] = true return e end
smartWalkDirs, smartWalkDir, nextWalkDir, walkEvent, chordUntil = {}, nil, nil, nil, 0
local ChordDelay = 35
function walk(dir) steps[#steps + 1] = dir return true end
FUNCTIONS

-- the keyboard of the engine: PlatformWindow::processKeyDown, processKeyUp, fireKeysPress; the binds of game_walking
local held, order = {}, {}
local function press(dir)
  if mods == 0 then smartWalk(dir, 0) else stopSmartWalk() end -- with Ctrl held it is a turn (turn() empties the list)
end
local function down(dir)
  held[dir] = now
  order[#order + 1] = dir
  if mods == 0 then changeWalkDir(dir) end
  press(dir)
end
local function up(dir)
  held[dir] = nil
  table.removevalue(order, dir)
  changeWalkDir(dir, true)
end
local function run(ms)
  for _ = 1, ms do
    now = now + 1
    for e in pairs(events) do if e.at <= now then events[e] = nil e.f() end end
    for _, dir in ipairs(order) do
      if now - held[dir] >= 30 then held[dir] = now press(dir) end
    end
  end
end
local function fresh(isWalking, on)
  for _, dir in ipairs({ North, East, South, West }) do if held[dir] then up(dir) end end
  mods, walking, option, steps, events, chordUntil = 0, isWalking, on, {}, {}, 0
  stopSmartWalk()
end
local function all(dir)
  assert(#steps > 5, 'the character walks')
  for i, step in ipairs(steps) do if step ~= dir then return false, i .. ': ' .. step end end
  return true
end

local cases = {}
local function case(name, f) cases[#cases + 1] = { name, f } end
for _, moving in ipairs({ false, true }) do
  local state = moving and ' while walking' or ' from standing'
  case('Ctrl on the way' .. state, function()
    fresh(moving, true) down(North) run(17) down(East) run(200)
    mods = 1 run(90) mods = 0 steps = {} run(400)
    return all(NorthEast)
  end)
  case('the focus went and came back' .. state, function()
    fresh(moving, true) down(South) run(11) down(West) run(200)
    stopSmartWalk() steps = {} run(400)
    return all(SouthWest)
  end)
  case('the second key with a modifier held' .. state, function()
    fresh(moving, true) down(North) run(200)
    mods = 4 down(West) run(60) mods = 0 run(70) steps = {} run(400)
    return all(NorthWest)
  end)
end
local fixed = 0
for _, c in ipairs(cases) do
  local ok, why = c[2]()
  if ok then fixed = fixed + 1 elseif AFTER then error(c[1] .. ': step ' .. tostring(why)) end
end
assert(fixed == (AFTER and #cases or 0), fixed .. ' of ' .. #cases .. ' cases walk the diagonal')

-- what worked before works the same: a plain chord, one key, the release, the option off
fresh(false, true) down(North) run(20) down(East) run(300)
assert(all(NorthEast), 'a chord from standing')
up(North) steps = {} run(300)
assert(all(East), 'one key left walks straight')
up(East) steps = {} run(300)
assert(#steps == 0 and #smartWalkDirs == 0, 'no key, no walk')
fresh(true, true) down(South) steps = {} run(300)
assert(all(South), 'one key')
fresh(true, false) down(North) run(40) down(East) run(200) steps = {} run(300)
assert(all(East), 'the option off: the newest key')
if AFTER then
  stopSmartWalk() run(70) steps = {} run(300)
  for _, step in ipairs(steps) do assert(step == North or step == East, 'the option off: never a diagonal') end
end
'''
for lua in [l for l in ('luajit', 'lua5.3') if testskip.which(l, part='the walk functions in ' + l)]:
    for sign, after in (('-', 'false'), ('+', 'true')):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'm.lua')
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write('AFTER = %s\n' % after + LUA.replace('FUNCTIONS', functions(sign)))
            r = subprocess.run([lua, path], capture_output=True, text=True)
            check(r.returncode == 0, '%s, patch %s: %s' % (lua, 'on' if sign == '+' else 'off', r.stdout + r.stderr))

if fails:
    print('held_diagonal_patch_test: %d failed' % fails)
    sys.exit(1)
print('held_diagonal_patch_test: OK')
