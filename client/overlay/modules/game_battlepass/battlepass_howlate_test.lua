-- V34 (seen in a client): game_battlepass is a load-later module of the base's game_interface, so its init() runs before
-- game_howitworks is loaded and the How it works attach found no module: the Season Pass had no "?" button and no
-- first-open card. Since UI revamp batch 11 the pass is a page of the Season window (game_season): this test loads the
-- real host (season.lua) and the real page (battlepass.lua) on a fake engine and checks that the host attaches the
-- 'seasonpass' card when the Season Pass tab shows, also when game_howitworks came after both, and that the page opens,
-- hides and toggles through the host. Run from the repo root (luajit, lua5.3).
local dir = 'client/overlay/modules/'
local count, fails = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then
    fails = fails + 1
    print(string.format('FAIL %s: %s ~= %s', what, tostring(a), tostring(b)))
  end
end

-- a widget that answers every method and gives a child widget for every unknown field (a child is callable too, so
-- w:setText(...) is a no-op and w.rewardsPage a widget)
local function widget()
  local w = { visible = true }
  local methods = {
    isVisible = function(self) return self.visible end,
    show = function(self) self.visible = true end,
    hide = function(self) self.visible = false end,
    setVisible = function(self, v) self.visible = v and true or false end,
    getChildById = function(self, id) return self[id] end,
  }
  return setmetatable(w, {
    __index = function(t, k)
      if methods[k] then return methods[k] end
      if type(k) == 'string' and k:match('^[a-z]') and not k:match('^how') then
        local c = widget()
        rawset(t, k, c)
        return c
      end
      if type(k) == 'string' and k:match('^how') then return nil end
      return function() end
    end,
    __call = function() end,
  })
end

local sent = {}
g_ui = { displayUI = function() return widget() end, createWidget = function() return widget() end,
  importStyle = function() end }
ProtocolGame = { registerExtendedOpcode = function() end, unregisterExtendedOpcode = function() end }
g_game = { getProtocolGame = function()
  return { sendExtendedOpcode = function(_, op, data) sent[#sent + 1] = { op = op, data = data } end }
end }
g_logger = { warning = function() end, error = function() end }
json = { encode = function(t) return tostring(t.action) end, decode = function() return {} end }
function connect() end
function disconnect() end
function tr(s) return s end
function scheduleEvent() return nil end
function removeEvent() end
g_clock = { seconds = function() return 0 end }
SeasonJourneyTab = setmetatable({}, { __index = function() return function() end end })
SeasonJoin = setmetatable({}, { __index = function() return function() end end })
modules = {}

-- each module has its own environment, like the engine's sandboxed modules
local function load(path)
  local env = setmetatable({}, { __index = _G })
  local chunk
  if setfenv then
    chunk = assert(loadfile(path))
    setfenv(chunk, env)
  else
    chunk = assert(loadfile(path, 't', env))
  end
  chunk()
  return env
end

local season = load(dir .. 'game_season/season.lua')
modules.game_season = season
season.init()
local pass = load(dir .. 'game_battlepass/battlepass.lua')
modules.game_battlepass = pass
pass.init()

local attached = {}
modules.game_howitworks = {
  attach = function(w, key)
    attached[#attached + 1] = key
    w.howKey = key
    return true
  end,
  detach = function(w) w.howKey = nil end,
}
eq(#attached, 0, 'init before game_howitworks: nothing attached')
pass.show()
eq(season.isSeasonOpen('pass'), true, 'the pass shows on its tab of the Season window')
eq(attached[#attached], 'seasonpass', 'the tab shows: the card is attached then')
pass.hide()
eq(season.isSeasonOpen(), false, 'hide closes the Season window when the pass shows')
pass.show()
eq(attached[#attached], 'seasonpass', 'shown again: still the pass card')
season.showTab('season')
eq(attached[#attached], 'season', 'the Season tab: the season card')
pass.hide()
eq(season.isSeasonOpen('season'), true, 'hide of the pass leaves the Season tab open')
sent = {}
season.showTab('pass', true)
eq(sent[1] and sent[1].op, 227, 'a click on the tab asks the pass server for fresh data')
pass.toggle()
eq(season.isSeasonOpen(), false, 'toggle on the open pass closes it')

print(string.format('battlepass_howlate: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
