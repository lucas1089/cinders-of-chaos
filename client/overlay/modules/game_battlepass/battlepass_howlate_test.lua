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
local encoded, encN = {}, 0
local offerRows, extCb = {}, nil
local inputBoxCalls = {}
g_ui = {
  displayUI = function() return widget() end,
  createWidget = function(style)
    local w = widget()
    if style == 'PassOfferRow' then offerRows[#offerRows + 1] = w end
    return w
  end,
  importStyle = function() end,
}
ProtocolGame = {
  registerExtendedOpcode = function(op, cb) if op == 227 then extCb = cb end end,
  unregisterExtendedOpcode = function() end,
}
g_game = { getProtocolGame = function()
  return { sendExtendedOpcode = function(_, op, data) sent[#sent + 1] = { op = op, data = data } end }
end }
g_logger = { warning = function() end, error = function() end }
json = {
  encode = function(t)
    encN = encN + 1
    local k = '__J' .. encN
    encoded[k] = t
    return k
  end,
  decode = function(s)
    if type(s) == 'table' then return s end
    return encoded[s] or {}
  end,
}
UIInputBox = {
  create = function(title, okCb, cancelCb)
    local box = { title = title, okCb = okCb, cancelCb = cancelCb, lineEdits = {}, displayed = false }
    function box:addLineEdit(label, default, maxLen)
      self.lineEdits[#self.lineEdits + 1] = { label = label, default = default, maxLen = maxLen }
    end
    function box:display()
      self.displayed = true
    end
    inputBoxCalls[#inputBoxCalls + 1] = box
    return box
  end,
}
function connect() end
function disconnect() end
function tr(s, ...)
  if select('#', ...) > 0 then return string.format(s, ...) end
  return s
end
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
dofile(dir .. 'game_battlepass/passview.lua')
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

-- askGift regression: uses UIInputBox instead of nonexistent displayTextInputBox
offerRows = {}
eq(type(extCb), 'function', 'battlepass registers extended opcode 227 handler')
extCb(nil, 227, json.encode({
  action = 'state',
  data = {
    season = { status = 'active', id = 1, name = 'S1', left = 3600 },
    tier = 1,
    maxTier = 5,
    claimed = { '00000', '00000' },
    offers = { { what = 'premium', name = 'Premium Pass', price = 600, full = 600, owned = false, gift = true } },
  },
}))
eq(#offerRows >= 1, true, 'state renders at least one PassOfferRow')
local row = offerRows[#offerRows]
eq(type(row.gift and row.gift.onClick), 'function', 'offer row binds gift.onClick')
row.gift.onClick()
local box = inputBoxCalls[#inputBoxCalls]
eq(box ~= nil, true, 'askGift opens UIInputBox')
eq(box.title, 'Gift Premium Pass', 'UIInputBox title matches offer name')
eq(#box.lineEdits, 1, 'askGift adds one line edit')
eq(box.lineEdits[1].label, 'Character name:', 'line edit label')
eq(box.lineEdits[1].default, '', 'line edit default')
eq(box.lineEdits[1].maxLen, 32, 'line edit max length 32')
eq(box.displayed, true, 'askGift displays the input box')
sent = {}
box.okCb('  Ally  ')
local giftMsg = sent[1] and encoded[sent[1].data]
eq(sent[1] and sent[1].op, 227, 'giftPrice uses opcode 227')
eq(giftMsg and giftMsg.action, 'giftPrice', 'gift callback sends giftPrice action')
eq(giftMsg and giftMsg.data and giftMsg.data.what, 'premium', 'giftPrice carries offer key')
eq(giftMsg and giftMsg.data and giftMsg.data.gift, 'Ally', 'giftPrice trims character name')

print(string.format('battlepass_howlate: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
