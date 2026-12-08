-- luajit easterlogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'easterlogic.lua')
local L = EasterLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 143, 'opcode')
for _, k in ipairs({ 'ears', 'flowers', 'petals', 'dove', 'footpetal', 'basket', 'awakening', 'upheaval', 'whetstones' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
end
eq(L.offerName({ k = 'basket' }), 'Ember Basket', 'basket name')
eq(L.offerName({ k = 'nope' }), 'Gift', 'unknown offer')

local s = { o = 1, w = { 21, 3, 4, 4, 2027 }, e = 42, d = 3, dm = 30, f = 1, fm = 3, h = 19, mi = 0,
  of = { { k = 'ears', p = 120, o = 0 }, { k = 'awakening', p = 8, o = 0, id = 29851, c = 3 }, { k = 'petals', p = 150, o = 1 } } }
eq(L.windowLine(s), 'Open: 21/03 to 04/04', 'open window')
eq(L.windowLine({ o = 0, w = { 9, 4, 23, 4, 2028 } }), 'Next: 09/04 to 23/04 of 2028', 'next window')
eq(L.windowLine(nil), '', 'no data')
eq(L.eggsLine(s), 'Ember eggs: 42', 'eggs')
eq(L.dropsLine(s), 'Eggs from hunts today: 3 / 30', 'drops')
eq(L.findsLine(s), 'Hidden eggs found today: 1 / 3', 'finds')
eq(L.bossLine(s), 'Ancestral Egg: every day at 19:00 in a random hunt', 'boss by default')
s.b = { n = 'Ashfall Ridge', l1 = 250, l2 = 749, st = 'soon' }
eq(L.bossLine(s), 'Ancestral Egg: Ashfall Ridge (levels 250-749) at 19:00', 'boss announced')
s.b.st = 'up'
eq(L.bossLine(s), 'Ancestral Egg: hatched at Ashfall Ridge (levels 250-749)', 'boss up')

eq(L.price(s.of[1]), '120 eggs', 'price')
eq(L.cardState(s.of[1], s), 'eggs', 'too few eggs')
eq(L.cardState(s.of[2], s), 'ok', 'enough eggs')
eq(L.cardState(s.of[3], s), 'owned', 'owned')
eq(L.cardState(s.of[2], { o = 0, e = 99 }), 'shut', 'closed event')
eq(#L.offers(s), 3, 'offers')
eq(#L.offers({ of = { { k = '' }, 'x', { k = 'basket' } } }), 1, 'bad rows skipped')

eq(L.refreshMessage().action, 'refresh', 'refresh')
eq(L.buyMessage('ears').data.k, 'ears', 'buy')
eq(L.buyMessage(''), nil, 'no key')

print('easterlogic: ' .. n .. ' checks')
