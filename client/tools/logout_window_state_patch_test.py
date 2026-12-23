#!/usr/bin/env python3
"""Guard for client base patch 0259: a logout saves the side panel layout even when a window's title buttons are not
reachable (client/BASE.md "0259"; seen 2026-12-15 in a clean copy of the beta package: a logout about a second after the
login stopped at bestiary_tracker.lua:389, "attempt to index field 'minimizeButton' (a nil value)", and sidebars.json was
never written; and once in six logouts, boss_tracker.lua:49 in BossTracker.resetWindow, "attempt to index field
'contentsPanel' (a nil value)", from game_trackers' offline at the end of the game).

Checks on the patch text:
  * it is the only patch numbered 0259 and touches exactly the five files below, with line counts that match the hunk
    headers,
  * no new line of the patch reads a minimizeButton shortcut, and the old lines of each tracker did,
  * the new lines of both trackers' showTrackerData skip a destroyed window,
then rebuilds the old and the new BestiaryTracker.onLogout, BossTracker.onLogout, BossTracker.resetWindow and
saveConfigJson from the hunks and runs them in LuaJIT and Lua 5.3 on a fake engine:
  * a logout right after the login (the window is there, its minimizeButton shortcut is not): the old functions stop
    with the error of the log and write nothing; the new ones write sidebars.json with the tracker options,
  * two logouts in a row: two writes, the same options both times,
  * a destroyed window gives the defaults, a minimized one is saved minimized with its height,
  * a module whose onPlayerUnload fails is logged and the others still run and the file is still written,
  * the end of the game with a destroyed boss window (no child shortcuts): the old resetWindow stops with the error of
    the log, the new one returns; a live window has its list emptied, with or without the shortcut.
Run: python3 -I client/tools/logout_window_state_patch_test.py (standard library; skips the Lua part when no Lua is
found)."""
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
NAME = '0259-logout-window-state.patch'
BESTIARY = 'mods/game_trackers/classes/bestiary_tracker.lua'
BOSS = 'mods/game_trackers/classes/boss_tracker.lua'
SIDEBARS = 'mods/game_sidebars/sidebars.lua'
BATTLE = 'modules/game_battle/BattleClass.lua'
PARTY = 'mods/game_party_list/partyClass.lua'
FILES = [BESTIARY, BOSS, SIDEBARS, BATTLE, PARTY]
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0259-')] == [NAME], 'one patch numbered 0259')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == FILES, 'files: %r' % touched)

per_file = {}
for part in re.split(r'^--- a/', text, flags=re.M)[1:]:
    per_file[part.split('\n', 1)[0].strip()] = part
old_text, new_text = {}, {}
for name in FILES:
    part = per_file.get(name, '')
    heads = re.findall(r'^@@ -(\d+),(\d+) \+(\d+),(\d+) @@', part, re.M)
    body = re.split(r'^@@ .*@@.*$', part, flags=re.M)[1:]
    hunks = [[l for l in h.split('\n') if l[:1] in (' ', '+', '-') and not l.startswith(('---', '+++'))] for h in body]
    check(len(hunks) >= 1, 'a hunk in %s' % name)
    for head, lines in zip(heads, hunks):
        old = sum(1 for l in lines if l[:1] in (' ', '-'))
        new = sum(1 for l in lines if l[:1] in (' ', '+'))
        check((old, new) == (int(head[1]), int(head[3])), 'hunk line counts of %s: %r against %r' % (name, (old, new), head))
    lines = [l for h in hunks for l in h + [' ']]
    old_text[name] = '\n'.join(l[1:] for l in lines if l[:1] in (' ', '-')) + '\n'
    new_text[name] = '\n'.join(l[1:] for l in lines if l[:1] in (' ', '+')) + '\n'
    added = [l[1:] for l in lines if l.startswith('+')]
    removed = [l[1:] for l in lines if l.startswith('-')]
    check(not any('.minimizeButton' in l for l in added), '%s: no new line reads the minimizeButton shortcut' % name)
    if name in (BESTIARY, BOSS):
        check(any('.minimizeButton:isOn()' in l for l in removed), '%s: the old lines read the shortcut' % name)
        check(any('TrackerWindow:isDestroyed() or not' in l and 'isVisible()' in l for l in added),
              '%s: showTrackerData skips a destroyed window' % name)


def function(src, head):
    """The function that starts with the line `head` and ends with the first `end` at column 0 after it."""
    lines = src.split('\n')
    for i, l in enumerate(lines):
        if l.startswith(head):
            for j in range(i + 1, len(lines)):
                if lines[j] == 'end':
                    return '\n'.join(lines[i:j + 1]) + '\n'
    return None


SRC = {}
for side, texts in (('old', old_text), ('new', new_text)):
    for key, name, head in (('bestiary', BESTIARY, 'function BestiaryTracker.onLogout()'),
                            ('boss', BOSS, 'function BossTracker.onLogout()'),
                            ('reset', BOSS, 'function BossTracker.resetWindow()'),
                            ('save', SIDEBARS, 'function saveConfigJson(callUnload)')):
        fn = function(texts.get(name, ''), head)
        check(fn is not None, '%s %s holds the whole function %s' % (side, name, head))
        SRC[side + '_' + key] = fn or ''
UNLOAD = 'pcall(function() modules[name].onPlayerUnload() end)'
check(UNLOAD in SRC['new_save'] and UNLOAD not in SRC['old_save'], 'the new save runs each unload in its own pcall')

LUA = r'''
local DIR, SIDE = ...
local fails = 0
local function eq(a, b, what) if a ~= b then fails = fails + 1; print('FAIL ' .. SIDE .. ' ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)) end end
local function read(name) local f = assert(io.open(DIR .. '/' .. SIDE .. '_' .. name .. '.lua', 'r')); local s = f:read('*a'); f:close(); return s end
local loadFn = loadstring or load
local SRC = { bestiary = read('bestiary'), boss = read('boss'), reset = read('reset'), save = read('save') }

-- a mini window of the engine: the methods work on a destroyed one, its Lua fields (the child shortcuts) do not
local function miniWindow(o)
  local w = { height = o.height or 150, on = o.on or false, destroyed = o.destroyed or false, cleared = 0 }
  local panel = { destroyChildren = function() w.cleared = w.cleared + 1 end }
  if o.shortcut then
    w.minimizeButton = { isOn = function() return w.on end }
    w.contentsPanel = panel
  end
  function w:getChildById(id) if id == 'contentsPanel' and not self.destroyed then return panel end end
  function w:getHeight() return self.height end
  function w:isOn() return self.on end
  function w:isDestroyed() return self.destroyed end
  return w
end

local function engine(o)
  local E = { writes = {}, errors = {}, unloaded = {} }
  sortTypes = { NAME = 1, COMPLETATION = 2, REMAINING_KILLS = 3, ASCENDING = 4, DESCENDING = 5 }
  sortOptions = { [1] = true, [2] = false, [3] = false, [4] = true, [5] = false }
  SideBars = {}
  BestiaryTracker = { cancelRender = function() end }
  BossTracker = {}
  bestiaryTrackerWindow = o.bestiary
  bossTrackerWindow = o.boss
  LoadedPlayer = { isLoaded = function() return true end, getId = function() return 268435456 end }
  json = { encode = function(t)
    local b, s = t.bestiaryTrackerWidgetOptions or {}, t.bossTrackerWidgetOptions or {}
    return string.format('b=%s/%s/%s/%s s=%s/%s/%s/%s', tostring(b.contentHeight), tostring(b.contentMaximized),
      tostring(b.sortKey), tostring(b.sortOrder), tostring(s.contentHeight), tostring(s.contentMaximized),
      tostring(s.sortKey), tostring(s.sortOrder))
  end }
  g_resources = { writeFileContents = function(file, data) E.writes[#E.writes + 1] = file .. ' ' .. data end }
  g_logger = { error = function(m) E.errors[#E.errors + 1] = m end }
  local function unload(name, fn) return { onPlayerUnload = function() E.unloaded[#E.unloaded + 1] = name; if fn then fn() end end } end
  modules = {
    game_battle = unload('game_battle'),
    game_analyser = unload('game_analyser'),
    game_minimap = unload('game_minimap'),
    -- game_trackers.lua: onPlayerUnload() calls BestiaryTracker.onLogout() then BossTracker.onLogout()
    game_trackers = unload('game_trackers', function() BestiaryTracker.onLogout(); BossTracker.onLogout() end),
    game_console = unload('game_console', o.consoleFails and function() error('console failed') end or nil),
    game_skills = unload('game_skills'),
    game_sidebars = {
      setBestiaryTrackerOptions = function(opt) SideBars.bestiaryTrackerWidgetOptions = opt end,
      setBosstiaryTrackerOptions = function(opt) SideBars.bossTrackerWidgetOptions = opt end,
    },
  }
  for _, k in ipairs({ 'bestiary', 'boss', 'reset', 'save' }) do assert(loadFn(SRC[k]))() end
  E.logout = function() return pcall(saveConfigJson) end
  -- game_trackers.lua offline() at the end of the game: cancelRender, the imbuement tracker, then BossTracker.resetWindow
  E.offline = function() return pcall(BossTracker.resetWindow) end
  return E
end

local FILE = '/characterdata/268435456/sidebars.json '

-- a logout right after the login: the windows are there, their minimizeButton shortcut is not (the log of 2026-12-15)
local E = engine({ bestiary = miniWindow({}), boss = miniWindow({}) })
local ok, err = E.logout()
if SIDE == 'new' then
  eq(ok, true, 'fast logout: no error (' .. tostring(err) .. ')')
  eq(#E.writes, 1, 'fast logout: sidebars.json written')
  eq(E.writes[1], FILE .. 'b=150/true/name/ascending s=150/true/name/ascending', 'fast logout: the tracker options')
  eq(#E.errors, 0, 'fast logout: nothing logged')
  eq(#E.unloaded, 6, 'fast logout: every module unloaded')
else
  eq(ok, false, 'old: the fast logout stops with an error')
  eq(tostring(err):find("minimizeButton", 1, true) ~= nil, true, 'old: the error of the log (' .. tostring(err) .. ')')
  eq(#E.writes, 0, 'old: sidebars.json not written')
  eq(E.unloaded[#E.unloaded], 'game_trackers', 'old: the unloads after the trackers did not run')
end

-- the end of the game with the boss window destroyed: a destroyed widget has no child shortcuts (the log of 2026-12-15)
E = engine({ bestiary = miniWindow({}), boss = miniWindow({ destroyed = true }) })
ok, err = E.offline()
if SIDE == 'new' then
  eq(ok, true, 'offline, destroyed window: no error (' .. tostring(err) .. ')')
  E = engine({ boss = miniWindow({}) })
  eq(select(1, E.offline()), true, 'offline, no shortcut')
  eq(bossTrackerWindow.cleared, 1, 'offline, no shortcut: the list emptied')
  E = engine({ boss = miniWindow({ shortcut = true }) })
  E.offline()
  eq(bossTrackerWindow.cleared, 1, 'offline, the base case: the list emptied')
  E = engine({ boss = nil })
  eq(select(1, E.offline()), true, 'offline, no window')
else
  eq(ok, false, 'old: offline with a destroyed window stops with an error')
  eq(tostring(err):find("contentsPanel", 1, true) ~= nil, true, 'old: the error of the log (' .. tostring(err) .. ')')
end

if SIDE == 'new' then
  -- two logouts in a row
  E = engine({ bestiary = miniWindow({ height = 180 }), boss = miniWindow({ height = 200 }) })
  eq(select(1, E.logout()), true, 'first logout')
  eq(select(1, E.logout()), true, 'second logout')
  eq(#E.writes, 2, 'two logouts: two writes')
  eq(E.writes[1], E.writes[2], 'two logouts: the same options')
  eq(E.writes[2], FILE .. 'b=180/true/name/ascending s=200/true/name/ascending', 'two logouts: the window heights')

  -- the shortcut there (the base case) and the window minimized: saved minimized, with its height
  E = engine({ bestiary = miniWindow({ height = 19, on = true, shortcut = true }), boss = miniWindow({ on = true, shortcut = true }) })
  eq(select(1, E.logout()), true, 'minimized windows')
  eq(E.writes[1], FILE .. 'b=19/false/name/ascending s=150/false/name/ascending', 'minimized windows are saved minimized')

  -- a destroyed window and no window at all: the defaults, the sort options as set
  E = engine({ bestiary = miniWindow({ height = 99, on = true, destroyed = true }), boss = nil })
  sortOptions[1], sortOptions[2], sortOptions[4], sortOptions[5] = false, true, false, true
  eq(select(1, E.logout()), true, 'destroyed and missing windows')
  eq(E.writes[1], FILE .. 'b=150/true/completion/descending s=150/true/completion/descending', 'the defaults without a live window')

  -- a module whose unload fails: logged, the others still run, the file still written
  E = engine({ bestiary = miniWindow({}), boss = miniWindow({}), consoleFails = true })
  eq(select(1, E.logout()), true, 'a failing unload does not stop the logout')
  eq(#E.writes, 1, 'a failing unload: sidebars.json written')
  eq(#E.errors, 1, 'a failing unload: one error logged')
  eq(tostring(E.errors[1]):find('game_console.onPlayerUnload failed', 1, true) ~= nil, true, 'the logged error names the module')
  eq(E.unloaded[#E.unloaded], 'game_skills', 'the unload after the failing one ran')
end

if fails > 0 then os.exit(1) end
print('ok ' .. SIDE)
'''


def run_lua():
    interpreters = [i for i in ('luajit', 'lua5.3') if testskip.which(i)]
    if not interpreters:
        return
    tmp = tempfile.mkdtemp(prefix='logout-window-')
    try:
        for key, src in SRC.items():
            with open(os.path.join(tmp, key + '.lua'), 'w', encoding='utf-8') as f:
                f.write(src)
        script = os.path.join(tmp, 'run.lua')
        with open(script, 'w', encoding='utf-8') as f:
            f.write(LUA)
        for lua in interpreters:
            for side in ('old', 'new'):
                r = subprocess.run([lua, script, tmp, side], capture_output=True, text=True)
                out = (r.stdout + r.stderr).strip()
                check(r.returncode == 0, '%s %s: %s' % (lua, side, out))
                if r.returncode == 0:
                    print('%s: %s' % (lua, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


run_lua()
if fails:
    print('%d failure(s)' % fails)
    sys.exit(1)
print('logout_window_state_patch_test: OK')
