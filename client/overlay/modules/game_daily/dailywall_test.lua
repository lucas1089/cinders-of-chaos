-- luajit client/overlay/modules/game_daily/dailywall_test.lua (and lua5.3), from the repo root
dofile('client/overlay/modules/game_daily/dailywall.lua')
local W = DailyWall

local n = 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end

-- the extras of a card
local g, c = W.extras({ ClientID = 1, Count = 2, Gold = 4100.7, Coins = 10 })
eq(g, 4100, 'gold, whole') eq(c, 10, 'coins')
g, c = W.extras({ ClientID = 1, Count = 2 })
eq(g, 0, 'an older server: no gold') eq(c, 0, 'no coins')
g, c = W.extras({ Gold = -5, Coins = 'x' })
eq(g, 0, 'no negative gold') eq(c, 0, 'junk coins')
g, c = W.extras(nil)
eq(g, 0, 'no card') eq(c, 0, 'no card coins')
eq(W.whole(0 / 0), 0, 'nan') eq(W.whole(math.huge), 0, 'infinity')

-- tooltips and captions
eq(W.tip({ Gold = 1640 }, 1), '+1640 gold in your bank', 'gold tip')
eq(W.tip({ Gold = 11480, Coins = 10 }, 7), '+11480 gold in your bank\n+10 Chaos Coins\nDay 7 holds a bonus orb too.', 'day 7 tip')
eq(W.tip({}, 3), '', 'no tip without extras')
eq(W.caption({ Gold = 1640 }), '+1640 gold', 'gold caption')
eq(W.caption({ Gold = 1640, Coins = 10 }), '+10 coins', 'coins first')
eq(W.caption({}), '', 'no caption')

-- the pt-BR thousands when the locale is loaded
ChaosLocale = { int = function(v) return 'n' .. v end }
eq(W.caption({ Gold = 2500 }), '+n2500 gold', 'the locale groups the thousands')
ChaosLocale = nil

-- the hint
eq(W.hint({ WallReset = 1, TakenReward = 0 }), 'You missed a day: the reward wall starts again at day 1.', 'reset hint')
eq(W.hint({ WallReset = 1, TakenReward = 1 }), 'Log in each day: the rewards grow to day 7. A missed day starts the wall again.', 'taken: the plain hint')
eq(W.hint(nil), 'Log in each day: the rewards grow to day 7. A missed day starts the wall again.', 'no data')

-- the window itself (daily.lua) on fakes, loaded as the client does: the module is sandboxed, so DailyWall is in the
-- module's own environment and never in _G. The hint and the captions stayed empty as long as it was read from _G.
do
  DailyWall = nil
  local function widget(id)
    return setmetatable({ id = id, kids = {}, shown = true }, { __index = function(_, k)
      if k == 'setText' then return function(self, text) self.text = text end end
      if k == 'setTooltip' then return function(self, text) self.tip = text end end
      if k == 'isVisible' then return function(self) return self.shown end end
      if k == 'show' then return function(self) self.shown = true end end
      if k == 'hide' then return function(self) self.shown = false end end
      if k == 'getChildById' then return function(self, name) return self.kids[name] end end
      if k == 'getChildCount' then return function() return 1 end end
      if type(k) == 'string' and k:match('^%l+%u') or k == 'raise' or k == 'focus' then return function() end end
    end })
  end
  local ids = { itemsPanel = widget('itemsPanel'), dailyHint = widget('dailyHint') }
  for i = 1, 7 do
    local card = widget('daily' .. i)
    for _, k in ipairs({ 'Timer', 'claim', 'day', 'state', 'Item', 'extra' }) do card[k] = widget(k) end
    ids.itemsPanel.kids['daily' .. i] = card
  end
  local window = widget('dailyWindow')
  window.recursiveGetChildById = function(_, id) return ids[id] end
  local handler, answer
  local env = setmetatable({ modules = {}, LocalPlayer = {}, rootWidget = widget('root'),
    tr = function(text, ...) return select('#', ...) > 0 and string.format(text, ...) or text end,
    connect = function() end, disconnect = function() end, removeEvent = function() end, scheduleEvent = function() return {} end,
    g_logger = { error = error, warning = error }, g_ui = { displayUI = function() return window end },
    g_game = { isOnline = function() return true end, getLocalPlayer = function() end, getProtocolGame = function() end },
    json = { decode = function() return answer end, encode = function() return '' end },
    ProtocolGame = { registerExtendedOpcode = function(_, fn) handler = fn end } }, { __index = _G })
  for _, file in ipairs({ 'dailywall.lua', 'daily.lua' }) do
    local path = 'client/overlay/modules/game_daily/' .. file
    local chunk
    if setfenv then
      chunk = assert(loadfile(path))
      setfenv(chunk, env)
    else
      chunk = assert(loadfile(path, 't', env))
    end
    chunk()
  end
  eq(rawget(_G, 'DailyWall'), nil, 'sandboxed: the wall is no global')
  env.init()
  local rewards = {}
  for i = 1, 7 do rewards[i] = { ClientID = 3000 + i, Count = i, Gold = 1000 * i, Coins = i == 7 and 10 or nil } end
  answer = { action = 'OpenDailyWindow', data = { Day = -1, TakenReward = 0, WallReset = 1, NextIn = 60, DAILY_REWARDS = rewards } }
  handler(nil, 207, '')
  eq(ids.dailyHint.text, 'You missed a day: the reward wall starts again at day 1.', 'the page says why the wall is on day 1')
  local cards = ids.itemsPanel.kids
  eq(cards.daily1.extra.text, '+1000 gold', 'the gold under the first card')
  eq(cards.daily7.extra.text, '+10 coins', 'the coins under the last card')
  eq(cards.daily1.tip, '+1000 gold in your bank', 'the tooltip of the first card')
end

print('dailywall_test: ' .. n .. ' checks OK')
