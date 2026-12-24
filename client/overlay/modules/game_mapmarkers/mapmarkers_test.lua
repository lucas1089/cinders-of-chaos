-- luajit mapmarkers_test.lua && lua5.3 mapmarkers_test.lua (CI runs it from the repo root)
-- The clicks on the minimap (mapmarkers.lua, pings.lua) behind the base minimap's own release handler, which walks on a
-- left click and answers true, so no handler connected after it hears of the click: Ctrl+left picks the quest guide's
-- target (O890), Alt+left and the middle button mark the tile for the party (O1117), and none of them walks. The plain
-- click, the staff's Ctrl+Shift+left and the end of a drag stay the base's own.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
for _, f in ipairs({ 'markermath', 'pingmath', 'pings' }) do dofile(dir .. f .. '.lua') end
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- corelib's signals: the lists, the front place, and the rule that a handler which answers true ends the signal
function connect(object, slots, front)
  for signal, slot in pairs(slots) do
    if object[signal] == nil then object[signal] = {}
    elseif type(object[signal]) == 'function' then object[signal] = { object[signal] } end
    table.insert(object[signal], front and 1 or #object[signal] + 1, slot)
  end
end
function disconnect(object, slots)
  for signal, slot in pairs(slots) do
    for i, f in ipairs(type(object[signal]) == 'table' and object[signal] or {}) do
      if f == slot then table.remove(object[signal], i) break end
    end
  end
end
local function signalcall(list, ...)
  for _, f in ipairs(list) do if f(...) then return true end end
  return false
end

-- the fake engine
local keys, log = {}, {}
MouseLeftButton, MouseRightButton, MouseMidButton = 1, 2, 3
g_keyboard = { isCtrlPressed = function() return keys.ctrl == true end, isShiftPressed = function() return keys.shift == true end,
  isAltPressed = function() return keys.alt == true end }
g_clock = { millis = function() return 0 end }
g_settings = { getNode = function() end, setNode = function() end }
g_logger = { warning = function(s) log[#log + 1] = 'warning ' .. s end }
g_tooltip = { hide = function() end, displayText = function() end }
function cycleEvent() return 1 end
scheduleEvent = cycleEvent
function removeEvent() end
function tr(s) return s end
local function widget()
  return setmetatable({}, { __index = function(_, k)
    if k == 'isDestroyed' then return function(self) return self.gone == true end end
    if k == 'destroy' then return function(self) self.gone = true end end
    if k == 'getRect' or k == 'getPaddingRect' then return function() return { x = 0, y = 0, width = 100, height = 100 } end end
    if type(k) == 'string' and k:match('^on%u') then return nil end
    return function() end
  end })
end
g_ui = { importStyle = function() end, createWidget = widget }
json = { encode = function(t) return t end }
local player = { getPosition = function() return { x = 100, y = 100, z = 7 } end, getId = function() return 1 end,
  isPartyMember = function() return true end, autoWalk = function(_, pos) log[#log + 1] = 'walk ' .. pos.x end }
g_game = { isOnline = function() return true end, getLocalPlayer = function() return player end,
  sendTeleport = function(pos) log[#log + 1] = 'teleport ' .. pos.x end,
  getProtocolGame = function()
    return { sendExtendedOpcode = function(_, _, m)
      if m.action == 'ping' then log[#log + 1] = 'mark ' .. m.data.k .. ' ' .. m.data.x end
    end }
  end }
LocalPlayer = {}
ProtocolGame = { registerExtendedJSONOpcode = function() end, unregisterExtendedJSONOpcode = function() end }
local quiet = setmetatable({}, { __index = function() return function() end end })
NpcMarks, HuntPorts = quiet, quiet

-- the base minimap: its press and release handlers (gamelib ui/uiminimap.lua), the part a click meets
local minimap = widget()
minimap.dragging, minimap.allowNextRelease = false, false
minimap.getTilePosition = function(_, pos) return { x = pos.x, y = pos.y, z = 7 } end
minimap.getCameraPosition = function() return nil end
local function basePress(self) if not self.dragging then self.allowNextRelease = true end end
minimap.onMouseRelease = function(self, pos, button)
  if not self.allowNextRelease then return true end
  self.allowNextRelease = false
  if button == MouseLeftButton and g_keyboard.isCtrlPressed() and g_keyboard.isShiftPressed() then
    g_game.sendTeleport(self:getTilePosition(pos))
  elseif button == MouseLeftButton then
    player:autoWalk(self:getTilePosition(pos))
    return true
  end
  return false
end
modules = { game_minimap = { minimapWidget = minimap },
  game_questguide = { pick = function(pos) log[#log + 1] = 'pick ' .. pos.x end } }

dofile(dir .. 'mapmarkers.lua')
init()
local function click(button, pressed)
  keys, log = pressed or {}, {}
  basePress(minimap)
  signalcall(minimap.onMouseRelease, minimap, { x = 140, y = 90 }, button)
  return table.concat(log, ', ')
end
eq(click(MouseLeftButton), 'walk 140', 'a plain left click walks')
eq(click(MouseLeftButton, { ctrl = true }), 'pick 140', 'Ctrl+left picks the quest guide target and does not walk')
eq(click(MouseLeftButton, { alt = true }), 'mark go 140', 'Alt+left marks the tile for the party and does not walk')
eq(click(MouseLeftButton, { alt = true, shift = true }), 'mark help 140', 'Alt+Shift+left: help')
eq(click(MouseMidButton), 'mark go 140', 'the middle button marks')
eq(click(MouseMidButton, { ctrl = true }), 'mark danger 140', 'Ctrl and the middle button: danger')
eq(click(MouseLeftButton, { ctrl = true, shift = true }), 'teleport 140', "Ctrl+Shift+left stays the staff's teleport")
eq(click(MouseRightButton), '', 'the right button is the base menu')

-- a button pressed while the map is dragged is no click
minimap.dragging = true
eq(click(MouseLeftButton, { ctrl = true }), '', 'no pick at the end of a drag')
eq(click(MouseMidButton), '', 'no mark at the end of a drag')
minimap.dragging = false

-- marks off, no quest guide: the click is the base's again
setPings(false)
eq(click(MouseLeftButton, { alt = true }), 'walk 140', 'marks off: Alt+left walks')
modules.game_questguide = nil
eq(click(MouseLeftButton, { ctrl = true }), 'walk 140', 'no quest guide: Ctrl+left walks')

terminate()
eq(#minimap.onMouseRelease, 1, 'only the base handler is left')
eq(#minimap.onMouseMove, 0, 'and no hover handler')

print(string.format('mapmarkers_test: %d checks, %d failed', checks, fails))
os.exit(fails == 0 and 0 or 1)
