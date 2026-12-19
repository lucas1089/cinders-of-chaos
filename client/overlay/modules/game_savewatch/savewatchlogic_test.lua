-- luajit savewatchlogic_test.lua && lua5.3 savewatchlogic_test.lua (from anywhere; CI runs it from the repo root)
-- Server save countdown (O889): the messages of server_save.lua turned into a countdown, the phases count / lock /
-- saving / none, the toasts once each, the walk lock, the clock text, a restart (stop), clear and a stale save.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'savewatchlogic.lua')
local L = SaveWatchLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(c and true or false, true, what) end

eq(L.OPCODE, 175, 'opcode')
local f = io.open(dir .. '../../../../server/data/scripts/chaos/chaos_constants.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('ChaosOpcodes.serverSave = 175', 1, true), 'server constant matches')
end
-- the server's message is the one this file reads
f = io.open(dir .. '../../../../server/data/scripts/chaos/server_save_core.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  ok(text:find('["in"] =', 1, true) and text:find('lock =', 1, true), 'server message fields in / lock')
end
-- the overlay's own end comes after the server's release and soon after it (owner 2026-12-18: shorter hold)
f = io.open(dir .. '../../../../server/data/scripts/chaos/server_save_config.lua', 'r')
if f then
  local text = f:read('*a'); f:close()
  local release = tonumber(text:match('releaseSeconds = (%d+)'))
  local lock = tonumber(text:match('lockSeconds = (%d+)'))
  ok(release and L.SAVING_MS >= release * 1000, 'the overlay outlasts the server release')
  ok(release and L.SAVING_MS <= release * 1000 + 5000, 'and ends at most 5 s after it')
  local s0 = L.apply(nil, { action = 'save', data = { ['in'] = 60 } }, 0)
  eq(lock and (s0.saveAt - s0.lockAt) / 1000, lock, 'no lock field: the server lock length')
end
eq(L.clock(0), '0:00', 'clock 0'); eq(L.clock(65), '1:05', 'clock 65'); eq(L.clock(300), '5:00', 'clock 300'); eq(L.clock(-3), '0:00', 'clock negative')

local t = 1000000
local s = L.apply(nil, { action = 'save', data = { ['in'] = 300, lock = 10, kind = 'save' } }, t)
local v = L.view(s, t)
eq(v.phase, 'count', 'counting'); eq(v.left, 300, 'five minutes')
eq(L.toast(s, v), 'first', 'the first toast'); eq(L.toast(s, v), nil, 'not twice')
eq(L.lockMs(v), 0, 'no lock while counting'); eq(L.color(v), '#f3e7c9', 'calm colour')
-- the next warning a minute later keeps the toasts said
s = L.apply(s, { action = 'save', data = { ['in'] = 240, lock = 10 } }, t + 60000)
eq(L.toast(s, L.view(s, t + 60000)), nil, 'no toast at four minutes')
v = L.view(s, t + 60000 + 181000)
eq(v.left, 59, 'one minute left'); eq(L.toast(s, v), 60, 'the one minute toast'); eq(L.color(v), '#ffb347', 'hot colour')
v = L.view(s, t + 60000 + 211000)
eq(L.toast(s, v), 30, 'the 30 s toast')
v = L.view(s, t + 60000 + 231000)
eq(v.phase, 'lock', 'the last ten seconds lock'); eq(v.left, 9, 'nine left'); ok(L.lockMs(v) > 0, 'walk locked')
eq(L.toast(s, v), nil, 'no toast in the lock')
v = L.view(s, t + 60000 + 241000)
eq(v.phase, 'saving', 'saving after the time'); ok(L.lockMs(v) > 0, 'still locked while saving')
v = L.view(s, t + 60000 + 240000 + L.SAVING_MS + 1)
eq(v.phase, 'none', 'a stale save ends by itself')
eq(L.apply(s, { action = 'clear', data = {} }, t), nil, 'clear ends it')

-- the server says the lock began
local s2 = L.apply(nil, { action = 'save', data = { ['in'] = 30, lock = 10 } }, t)
s2 = L.apply(s2, { action = 'locked', data = { s = 8 } }, t + 5000)
v = L.view(s2, t + 5000)
eq(v.phase, 'lock', 'locked by the server'); eq(v.left, 8, 'its seconds')
eq(L.toast(s2, L.view(s2, t)), nil, 'a countdown joined late in the lock: no toast')

-- a restart of the stop file: 3 seconds, all of it locked
local s3 = L.apply(nil, { action = 'save', data = { ['in'] = 3, lock = 10, kind = 'stop' } }, t)
v = L.view(s3, t)
eq(v.kind, 'stop', 'a restart'); eq(v.phase, 'lock', 'locked at once')

-- junk
eq(L.apply(nil, { action = 'save', data = { ['in'] = 'x' } }, t), nil, 'bad seconds')
eq(L.apply(nil, { action = 'save', data = { ['in'] = 999999 } }, t), nil, 'too far')
eq(L.apply(nil, { action = 'locked', data = { s = 3 } }, t), nil, 'locked with no countdown')
eq(L.apply(nil, nil, t), nil, 'nil')
eq(L.view(nil, t).phase, 'none', 'no state')

-- the timer under the menu bar and the PvP zone HUD (owner 2026-12-18)
local scr = { x = 0, y = 0, width = 1280, height = 720 }
eq(L.timerTop(scr, 46, {}), 46, 'nothing above: the style margin')
eq(L.timerTop(scr, 46, { { x = 346, y = 4, width = 588, height = 36 } }), 46, 'a menu bar above 46: the style margin')
eq(L.timerTop(scr, 46, { { x = 346, y = 4, width = 588, height = 52 } }), 60, 'a tall menu bar: under it')
eq(L.timerTop(scr, 46, { { x = 400, y = 44, width = 320, height = 90 } }), 138, 'the PvP zone HUD: under it')
eq(L.timerTop(scr, 46, { { x = 400, y = 650, width = 320, height = 30 } }), 46, 'a panel low on the screen: ignored')


-- a model of the engine's focus (Discord bug 4): addChild focuses a new focusable child, the style's focusable: false
-- comes after it, and setFocusable(false) on the focused child gives the focus to the child before it that can take it
local function fakeWidget(id)
  local w = { id = id, children = {}, focusable = true }
  function w:getFocusedChild() return self.focused end
  function w:focusChild(c) self.focused = c end
  function w:isDestroyed() return false end
  function w:addChild(c)
    c.parent = self
    self.children[#self.children + 1] = c
    if c.focusable then self.focused = c end
  end
  function w:setFocusable(on)
    self.focusable = on
    local p = self.parent
    if not on and p and p.focused == self then
      p.focused = nil
      for i = #p.children, 1, -1 do
        local c = p.children[i]
        if c ~= self and c.focusable then p.focused = c break end
      end
    end
  end
  return w
end
local function styled(parent, id)      -- g_ui.createWidget of a style with focusable: false
  local w = fakeWidget(id)
  parent:addChild(w)
  w:setFocusable(false)
  return w
end

do
  local gameRoot = fakeWidget('gameRootPanel')
  local mapPanel = fakeWidget('gameMapPanel'); gameRoot:addChild(mapPanel)
  local chat = fakeWidget('consolePanel'); gameRoot:addChild(chat)
  gameRoot:focusChild(mapPanel)
  styled(gameRoot, 'raw')
  ok(gameRoot:getFocusedChild() == chat, 'the model: a plain create moves the focus to another child (the bug)')
  gameRoot:focusChild(mapPanel)
  local t = L.keepFocus(gameRoot, function() return styled(gameRoot, 'saveWatchTimer') end, 2)
  eq(t and t.id, 'saveWatchTimer', 'keepFocus returns the widget')
  ok(gameRoot:getFocusedChild() == mapPanel, 'the timer leaves the focus where it was: walk keys work')
  local empty = fakeWidget('empty')
  L.keepFocus(empty, function() return styled(empty, 'o') end, 2)
  ok(empty:getFocusedChild() == nil, 'no focus before: none after')
  eq(L.keepFocus(nil, function() return 7 end), 7, 'no parent')
end

print(string.format('savewatchlogic_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
