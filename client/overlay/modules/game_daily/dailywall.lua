-- The reward wall (O929), the rules without client API (dailywall_test.lua runs them under LuaJIT and Lua 5.3).
-- The server (daily.lua) sends DAILY_REWARDS = {{ClientID, Count, Gold?, Coins?} x7}: the item of wall day 1..7, the
-- bank gold of the day at the character's level and the earned Chaos Coins. "WallReset":1 when a missed day put the
-- wall back on day 1. An older server sends no Gold / Coins: the cards show the item only.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

DailyWall = {}
local W = DailyWall

local function whole(v)
  v = tonumber(v) or 0
  if v ~= v or v < 0 or v == math.huge then return 0 end
  return math.floor(v)
end
W.whole = whole

-- thousands by the language (pt-BR 1.234.567, O506)
local function int(n)
  local L = rawget(_G, 'ChaosLocale')
  if L and L.int then return L.int(n) end
  return tostring(n)
end
W.int = int

-- the gold and coins of a day card, or 0 / 0
function W.extras(reward)
  if type(reward) ~= 'table' then return 0, 0 end
  return whole(reward.Gold), whole(reward.Coins)
end

-- the card's tooltip lines: the bank gold and the coins of the day, '' when the server sent none
function W.tip(reward, day)
  local gold, coins = W.extras(reward)
  local parts = {}
  if gold > 0 then parts[#parts + 1] = tr('+%s gold in your bank', int(gold)) end
  if coins > 0 then parts[#parts + 1] = tr('+%d Chaos Coins', coins) end
  if #parts == 0 then return '' end
  local text = table.concat(parts, '\n')
  if tonumber(day) == 7 then text = text .. '\n' .. tr('Day 7 holds a bonus orb too.') end
  return text
end

-- the short line under a card's item: the coins when the day pays some, else the gold, else ''
function W.caption(reward)
  local gold, coins = W.extras(reward)
  if coins > 0 then return tr('+%d coins', coins) end
  if gold > 0 then return tr('+%s gold', int(gold)) end
  return ''
end

-- the wall's hint at the top of the page
function W.hint(data)
  if type(data) == 'table' and tonumber(data.WallReset) == 1 and tonumber(data.TakenReward) ~= 1 then
    return tr('You missed a day: the reward wall starts again at day 1.')
  end
  return tr('Log in each day: the rewards grow to day 7. A missed day starts the wall again.')
end

return W
