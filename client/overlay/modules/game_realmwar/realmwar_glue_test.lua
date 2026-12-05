-- luajit realmwar_glue_test.lua: realmwar.lua on a fake engine (CI runs every client *_test.lua from the repo root, under
-- LuaJIT and Lua 5.3). Checks the wiring, not the texts (realmwarlogic_test.lua has those): nothing shows and no card is
-- offered while the server is silent; the quiet probe and its close; the first state turns the card on; the pages render;
-- the side button asks twice; toasts reach the notify module; particles only in a zone, with the option on.
local dir = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

-- ---------------------------------------------------------------- the fake engine
local clock = 0
local events, nextId = {}, 0
local function addEvent(fn, delay, cycle)
  nextId = nextId + 1
  events[nextId] = { fn = fn, at = clock + delay, every = cycle and delay or nil }
  return nextId
end
function scheduleEvent(fn, delay) return addEvent(fn, delay, false) end
function cycleEvent(fn, delay) return addEvent(fn, delay, true) end
function removeEvent(id) events[id] = nil end
local function advance(ms)
  local target = clock + ms
  while true do
    local best
    for id, e in pairs(events) do
      if e.at <= target and (not best or e.at < events[best].at) then best = id end
    end
    if not best then break end
    local e = events[best]
    clock = e.at
    if e.every then e.at = e.at + e.every else events[best] = nil end
    e.fn()
  end
  clock = target
end
g_clock = { millis = function() return clock end }

local created = {}
local Widget = {}
local function newWidget(style, id)
  local w = setmetatable({ _style = style, _id = id, _children = {}, _visible = style ~= 'RealmWarFxLayer', _props = {} }, Widget)
  created[#created + 1] = w
  return w
end
Widget.__index = function(self, key)
  local m = rawget(Widget, key)
  if m then return m end
  if type(key) == 'string' and key:sub(1, 3) == 'set' then
    return function(w, v) w._props[key:sub(4)] = v end
  end
  -- a child by id (the engine sets direct children as fields)
  local c = rawget(self, '_children')[key]
  if not c then
    c = newWidget('child', key)
    rawget(self, '_children')[key] = c
  end
  return c
end
function Widget.isDestroyed(w) return rawget(w, '_destroyed') == true end
function Widget.destroy(w) rawset(w, '_destroyed', true) end
function Widget.isVisible(w) return rawget(w, '_visible') end
function Widget.setVisible(w, v) rawset(w, '_visible', v and true or false) end
function Widget.show(w) rawset(w, '_visible', true) end
function Widget.hide(w) rawset(w, '_visible', false) end
function Widget.raise() end
function Widget.focus() end
function Widget.fill() end
function Widget.insertChild() end
function Widget.getSize() return { width = 800, height = 600 } end
function Widget.destroyChildren(w) rawset(w, '_list', {}) end
function Widget.recursiveGetChildById(w, id)
  local c = rawget(w, '_children')[id]
  if not c then
    c = newWidget('child', id)
    rawget(w, '_children')[id] = c
  end
  return c
end
function Widget.getText(w) return rawget(w, '_props').Text end

local window
g_ui = {
  displayUI = function(name) window = newWidget('window', name) return window end,
  createWidget = function(style, parent)
    local w = newWidget(style)
    if parent and rawget(parent, '_list') then table.insert(rawget(parent, '_list'), w) end
    return w
  end,
}
g_logger = { warning = function(m) error('warning: ' .. tostring(m)) end }
local settings = {}
g_settings = { exists = function(k) return settings[k] ~= nil end, getBoolean = function(k) return settings[k] end,
  set = function(k, v) settings[k] = v end }
g_window = { isVisible = function() return true end }
json = { encode = function(t) return t end }
local sent = {}
local online = true
local protocol = { sendExtendedOpcode = function(_, op, msg) sent[#sent + 1] = { op = op, action = msg.action, data = msg.data } end }
g_game = { getProtocolGame = function() return protocol end, isOnline = function() return online end }
local handler
ProtocolGame = { registerExtendedJSONOpcode = function(op, fn) eq(op, 158, 'opcode') handler = fn end,
  unregisterExtendedJSONOpcode = function() handler = nil end }
local gameHandlers
function connect(_, h) gameHandlers = h end
function disconnect() gameHandlers = nil end
function tr(s, ...) if select('#', ...) > 0 then return string.format(s, ...) end return s end
local entries, refreshes, toasts = {}, 0, {}
local mapPanel = newWidget('map')
modules = {
  client_chaos_topbar = { ChaosTopBar = { addEntry = function(cat, e) entries[#entries + 1] = { cat = cat, e = e } return true end,
    refresh = function() refreshes = refreshes + 1 end } },
  game_chaosnotify = { addNotification = function(kind, text) toasts[#toasts + 1] = { kind = kind, text = text } end },
  game_interface = { getMapPanel = function() return mapPanel end },
}

-- the module's globals live in its own environment in the engine (sandboxed: true); here they land in _G
dofile(dir .. 'realmwarlogic.lua')
dofile(dir .. 'realmwar.lua')
modules.game_realmwar = { render = render, toggle = toggle, isActive = isActive }

local function lastSent() return sent[#sent] end
local function actions()
  local out = {}
  for _, s in ipairs(sent) do out[#out + 1] = s.action end
  return table.concat(out, ',')
end
local function msg(action, data) handler(protocol, 158, { action = action, data = data or {} }) end

-- ---------------------------------------------------------------- off: nothing shows
online = false
init()
eq(#entries, 1, 'the card is registered once') eq(entries[1].cat, 'adventure')
eq(entries[1].e.text, 'Realm War')
eq(entries[1].e.available(), false, 'no card while the server is silent')
online = true
gameHandlers.onGameStart()
eq(#sent, 0, 'nothing sent at once')
advance(RealmWarLogic.PROBE_DELAY_MS)
eq(actions(), 'open', 'one quiet probe')
advance(60000)
eq(actions(), 'open', 'a silent server: no close, no second probe')
toggle()
eq(window:isVisible(), false, 'the window never opens while the war is off')
eq(entries[1].e.available(), false)

-- ---------------------------------------------------------------- on: the probe is answered
gameHandlers.onGameEnd()
sent = {}
gameHandlers.onGameStart()
advance(RealmWarLogic.PROBE_DELAY_MS)
eq(actions(), 'open')
advance(100)
local before = refreshes
msg('state', {
  now = 1000, freezeAt = 5000, weekEndAt = 9000, minLevel = 1500, level = 1700, canJoin = true, side = '',
  change = { cost = 300, tokens = 10, ok = false, pending = '' },
  score = { sky = { points = 10, active = 1, avg = 10, bonus = 0 }, hell = { points = 0, active = 0, avg = 0, bonus = 10 }, leader = 'sky' },
  zones = { { id = 1, name = 'A', bar = 70, owner = 'sky', lvl = { 1500, 1600 } }, { id = 5, name = 'C', bar = -20, owner = '', lvl = { 1900, 2000 },
    boss = { name = 'Fallen Seraph', alive = true } } },
  support = 0, me = { points = 0, cap = 6000, qualify = 800, dayMult = 1 }, contracts = {},
  rewards = { buff = { active = false }, pending = {}, season = { won = {} } },
})
eq(entries[1].e.available(), true, 'the card shows after the first state')
eq(refreshes > before, true, 'the menu was told')
eq(window:isVisible(), false, 'the probe does not open the window')
advance(RealmWarLogic.CLOSE_AFTER_MS)
eq(actions(), 'open,close', 'the probe closes after the rate limit')

-- ---------------------------------------------------------------- the window
entries[1].e.custom()
eq(window:isVisible(), true, 'the card opens the window')
eq(lastSent().action, 'open')
eq(#rawget(window:recursiveGetChildById('zoneList'), '_list'), 2, 'one row per zone sent')
for _, name in ipairs({ 'rewards', 'side', 'board', 'contracts' }) do showTab(name) end
eq(lastSent().action, 'board', 'the Ranking tab asks for the board') eq(lastSent().data.zone, 0)
msg('board', { zone = 0, rows = { { rank = 1, name = 'Aldric', side = 'sky', points = 50 } } })
showTab('side')
pickSide('hell')
eq(lastSent().action, 'board', 'the first click only arms the button')
eq(window:recursiveGetChildById('hellButton'):getText(), 'Click again to confirm')
pickSide('hell')
eq(lastSent().action, 'chooseSide') eq(lastSent().data.side, 'hell') eq(lastSent().data.confirm, true)
pickSide('sky')
advance(RealmWarLogic.ARM_MS + 10)
eq(lastSent().action, 'chooseSide', 'an armed button falls back after a while')
supportSelected()
eq(lastSent().action, 'chooseSide', 'no zone picked: no support request')
msg('msg', { text = 'You fight for Hell.', ok = true })
eq(window:recursiveGetChildById('msgLabel'):getText(), 'You fight for Hell.')
hide()
eq(lastSent().action, 'close') eq(window:isVisible(), false)

-- ---------------------------------------------------------------- toasts
msg('toast', { kind = 'flip', zone = 1, side = 'sky', text = 'A now belongs to Heaven.' })
eq(#toasts, 1) eq(toasts[1].kind, 'REALM_WAR') eq(toasts[1].text, 'A now belongs to Heaven.')
msg('toast', { kind = 'spam', text = 'x' })
eq(#toasts, 1, 'unknown kinds are dropped')

-- ---------------------------------------------------------------- particles
local function fxShown()
  local c = 0
  for _, w in ipairs(created) do
    if rawget(w, '_style') == 'RealmWarFxLayer' and not rawget(w, '_destroyed') and rawget(w, '_visible') then c = c + 1 end
  end
  return c
end
msg('bars', { zones = { { id = 1, bar = 70 }, { id = 5, bar = -20 } } })
eq(getState().drawing, false, 'no zone named: nothing drawn')
msg('bars', { zones = { { id = 1, bar = 70 }, { id = 5, bar = -20 } }, here = 1 })
advance(100)
eq(getState().drawing, true, 'in a Heaven zone')
eq(fxShown(), 2, 'bar 70: two feather layers')
setParticles(false)
eq(getState().drawing, false, 'the option turns it off') eq(fxShown(), 0) eq(settings.realmWarParticles, false, 'saved')
setParticles(true)
eq(fxShown(), 2, 'and back on')
advance((RealmWarLogic.BARS_FRESH_S + 1) * 1000)
eq(getState().drawing, false, 'stale bars stop the layer') eq(fxShown(), 0)

gameHandlers.onGameEnd()
eq(entries[1].e.available(), false, 'the card goes at the end of the game')
terminate()
eq(handler, nil, 'opcode released')
print('realmwar_glue_test: ' .. n .. ' checks OK')
