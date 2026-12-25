-- Run from the repo root: luajit client/overlay/modules/game_patchnotes/patchnotes_test.lua (also lua5.3)
-- The login auto-open of patchnotes.lua on a fake engine, loaded in a sandbox as the engine loads the module: it waits while a
-- window is on screen and right after the player opened something from the menu at the top (client_chaos_topbar, UI audit 15).
local dir = (arg and arg[0] or ''):match('^(.*/)') or './'
local Sandbox = dofile(dir .. '../../../tools/sandbox_load.lua')
local fails, n = 0, 0
local function eq(a, b, name)
  n = n + 1
  if a ~= b then fails = fails + 1; print('FAIL ' .. name .. ': got ' .. tostring(a) .. ', want ' .. tostring(b)) end
end

local function widget()
  local w = { shown = false }
  function w:isVisible() return self.shown end
  function w:getText() return '' end
  function w:getChildren() return {} end
  function w:getParent() return nil end
  return setmetatable(w, { __index = function(t, k)
    if k:match('^set%u') or k == 'destroyChildren' or k == 'destroy' then return function() end end
    local c = widget()
    rawset(t, k, c)
    return c
  end })
end

tr = function(s, ...) if select('#', ...) > 0 then return string.format(s, ...) end return s end
local clock, ticks, handler, opened = 100, {}, nil, 0
g_clock = { millis = function() return clock * 1000 end }
g_logger = { warning = function(m) print('LOG ' .. m) end }
json = { encode = function(t) return t end }
g_settings = setmetatable({}, { __index = function() return function() return 0 end end })
g_game = { isOnline = function() return true end, getProtocolGame = function() return nil end }
ProtocolGame = { registerExtendedJSONOpcode = function(_, fn) handler = fn end, unregisterExtendedJSONOpcode = function() end }
connect, disconnect = function() end, function() end
scheduleEvent = function(fn) ticks[#ticks + 1] = fn return fn end
removeEvent = function() ticks = {} end
rootWidget = widget()
local page = widget()
g_ui = { importStyle = function() end, createWidget = function() return page end }
modules = {
  game_helpsearch = { helpPage = function() return widget() end, registerPage = function() end, unregisterPage = function() end,
    isHelpOpen = function() return page.shown end, openHelp = function() opened = opened + 1 page.shown = true end,
    closeHelp = function() page.shown = false end },
  -- a sandboxed module: its table is here and never in _G
  client_chaos_topbar = setmetatable({ ChaosTopBar = {} }, { __index = _G }),
}
local function wait(seconds)
  for _ = 1, seconds * 4 do
    clock = clock + 0.25
    local list = ticks
    ticks = {}
    for _, fn in ipairs(list) do fn() end
  end
end

local env = Sandbox.load(dir, 'game_patchnotes')
env.init()
modules.client_chaos_topbar.ChaosTopBar.lastOpenAt = clock - 1 -- the player opened a window from the menu a second ago
handler(nil, 244, { action = 'list', data = { weeks = {}, auto = true } })
eq(opened, 0, 'a window was just opened from the menu: the notes wait')
wait(2)
eq(opened, 0, 'still waiting')
wait(6)
eq(opened, 1, 'the notes open once the player is done')

print(string.format('patchnotes_test: %d checks, %d failed', n, fails))
if fails > 0 then os.exit(1) end
