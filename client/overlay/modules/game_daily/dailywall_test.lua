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

print('dailywall_test: ' .. n .. ' checks OK')
