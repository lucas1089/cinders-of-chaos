-- A reload (init, terminate, init) leaves one handler per hook on the stock widgets and no tick scheduled.
local dir = arg[0]:match('^(.*/)') or ''
local function noop() end

-- connect/disconnect like the client: handlers pile up per field, disconnect removes the same function
local function count(o, k)
  local v = rawget(o, k)
  if type(v) == 'table' then return #v end
  return v and 1 or 0
end
function connect(o, t)
  for k, fn in pairs(t) do
    local v = rawget(o, k)
    if v == nil then rawset(o, k, fn)
    elseif type(v) == 'function' then rawset(o, k, { v, fn })
    else v[#v + 1] = fn end
  end
end
function disconnect(o, t)
  for k, fn in pairs(t) do
    local v = rawget(o, k)
    if v == fn then rawset(o, k, nil)
    elseif type(v) == 'table' then
      for i = #v, 1, -1 do if v[i] == fn then table.remove(v, i) end end
      if #v == 0 then rawset(o, k, nil) elseif #v == 1 then rawset(o, k, v[1]) end
    end
  end
end

local events, nextId = {}, 0
local function schedule(fn) nextId = nextId + 1 events[nextId] = fn return nextId end
scheduleEvent, cycleEvent = schedule, schedule
function removeEvent(id) if id then events[id] = nil end end
local function pending() local n = 0 for _ in pairs(events) do n = n + 1 end return n end

-- a permissive widget: sizes are numbers, children are created on demand, the rest does nothing
local Widget, root = {}
local function widget(id)
  local w = { id = id, children = {}, dead = false }
  return setmetatable(w, { __index = function(_, k)
    if Widget[k] then return Widget[k] end
    if k:match('^get.*[WH]') or k:match('^get[XY]$') or k:match('Size$') then return function() return 800 end end
    if k:match('^is') or k:match('^has') then return function() return false end end
    if k:match('^get') then return function() return 0 end end
    return noop
  end })
end
function Widget:isDestroyed() return self.dead end
function Widget:destroy() self.dead = true end
function Widget:isVisible() return true end
function Widget:getId() return self.id end
function Widget:getText() return '' end
function Widget:getChildren() return {} end
function Widget:getChildById(id)
  self.children[id] = self.children[id] or widget(id)
  return self.children[id]
end
Widget.recursiveGetChildById = Widget.getChildById
function Widget:getParent() return rawget(self, 'parent') or root end
function Widget:setParent(p) rawset(self, 'parent', p) end
function Widget:getPosition() return { x = 0, y = 0 } end
function Widget:getTextSize() return { width = 60, height = 12 } end
function Widget:getSize() return { width = 800, height = 600 } end
function Widget:getRect() return { x = 0, y = 0, width = 800, height = 600 } end
function Widget:getMarginRect() return { x = 0, y = 0, width = 800, height = 600 } end

root = widget('root')
local enterGame = root:getChildById('enterGame')
local bg = widget('background')
function tr(t, ...) return t end
g_ui = { getRootWidget = function() return root end, importStyle = noop,
  createWidget = function(style) return widget(style) end }
g_game = { isOnline = function() return false end, isLogging = function() return false end }
g_app = { isMobile = function() return false end, getVersion = function() return '1' end, exit = noop }
g_settings = setmetatable({}, { __index = function() return function() return nil end end })
g_logger = { warning = noop, info = noop, error = noop }
g_modules = { ensureModuleLoaded = noop }
g_platform = { openUrl = noop }
g_crypt = { decrypt = function(v) return v end }
EnterGame = { show = noop, doLogin = noop }
G = {}
modules = { client_background = { getBackground = function() return bg end } }

dofile(dir .. 'loginbar.lua')
dofile(dir .. 'login.lua')
local fields = { enterGame:getChildById('accountNameTextEdit'), enterGame:getChildById('accountPasswordTextEdit') }
local function hooks()
  return count(bg, 'onGeometryChange'), count(bg, 'onVisibilityChange'), count(enterGame, 'onVisibilityChange'),
    count(g_game, 'onGameStart')
end

init()
local a, b, c, d = hooks()
assert(a == 1 and b == 1 and c == 1 and d == 1, 'one handler each after init')
local focus = {}
for i, f in ipairs(fields) do focus[i] = count(f, 'onFocusChange') assert(focus[i] == 1, 'one focus handler') end
assert(pending() > 0)

terminate()
a, b, c, d = hooks()
assert(a == 0 and b == 0 and c == 0 and d == 0, 'terminate disconnects every handler')
for _, f in ipairs(fields) do assert(count(f, 'onFocusChange') == 0, 'terminate disconnects the field focus') end
assert(pending() == 0, 'terminate cancels the tick and the status poll')

dofile(dir .. 'login.lua')
init()
terminate()
dofile(dir .. 'login.lua')
init()
a, b, c, d = hooks()
assert(a == 1 and b == 1 and c == 1 and d == 1, 'reload keeps one handler each')
for i, f in ipairs(fields) do assert(count(f, 'onFocusChange') == focus[i], 'reload keeps one focus handler') end

-- the panel guard: the hub menu button on the root never holds it off (owner log 2026-12-20: it stood there at every
-- start and a closed sign-in panel never came back); a box of its own does
local function rootChild(id, visible, phantom)
  return { getId = function() return id end, isVisible = function() return visible end,
    isPhantom = function() return phantom or false end }
end
assert(not ChaosLogin.holdsGuard(rootChild('chaosMenuBar', true), bg), 'the menu button never holds the guard')
assert(not ChaosLogin.holdsGuard(rootChild('enterGame', true), bg), 'the panel itself never holds the guard')
assert(not ChaosLogin.holdsGuard(rootChild('topMenu', true), bg), 'the top menu never holds the guard')
assert(not ChaosLogin.holdsGuard(bg, bg), 'the scene never holds the guard')
assert(not ChaosLogin.holdsGuard(rootChild('fx', true, true), bg), 'a phantom layer never holds the guard')
assert(not ChaosLogin.holdsGuard(rootChild('errorBox', false), bg), 'a hidden box never holds the guard')
assert(ChaosLogin.holdsGuard(rootChild('errorBox', true), bg), 'a shown box holds the guard')
assert(ChaosLogin.holdsGuard(rootChild('chaosUpdatePanel', true), bg), 'the update panel holds it while it shows')
terminate()
assert(pending() == 0)
print('Chaos login reload OK')
