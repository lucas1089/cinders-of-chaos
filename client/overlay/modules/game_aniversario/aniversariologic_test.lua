-- luajit aniversariologic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'aniversariologic.lua')
local L = AniversarioLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 148, 'opcode')
for _, k in ipairs({ 'awakening', 'upheaval', 'whetstones' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
end
eq(L.ordinal(1, 'en'), '1st', '1st')
eq(L.ordinal(2, 'en'), '2nd', '2nd')
eq(L.ordinal(3, 'en'), '3rd', '3rd')
eq(L.ordinal(12, 'en'), '12th', '12th')
eq(L.ordinal(21, 'en'), '21st', '21st')
eq(L.ordinal(1, 'pt-BR'), '1º', 'pt-BR')
eq(L.yearTitle({ y = 1 }), '1st Anniversary', 'year title')
eq(L.yearTitle({ y = 0 }), 'Cinders Anniversary', 'no year')
eq(L.candleName(2), '2nd Year Candle', 'candle name')

eq(L.span(600000), '6d 22h', 'days')
eq(L.span(7500), '2h 05m', 'hours')
eq(L.span(95), '1m 35s', 'minutes')
eq(L.span(-5), '0m 00s', 'never below 0')
local d = { on = true, y = 1, left = 100, gift = true, big = true, tok = 40, near = true, bossAt = '20:00',
  offers = { { k = 'cosmetic', p = 80 }, { k = 'awakening', p = 10 }, { k = 'nope', p = 5 } },
  mem = { first = 'Ash Fae', lvl = 'Kael Dusk', lv = 812 } }
eq(L.countdown(d, 5), 'Ends in 1m 35s', 'countdown')
eq(L.countdown({ on = false, wait = 90000 }, 0), 'Opens in 1d 01h', 'opens in')
eq(L.countdown({ on = false }, 0), 'The anniversary is not open now', 'no date')

eq(L.giftState(d), 'take', 'take')
eq(L.giftLabel(d), 'Take the anniversary day gift', 'big gift label')
eq(L.giftState({ on = true, gift = true, near = false }), 'far', 'far')
eq(L.giftState({ on = true, gift = false, near = true }), 'taken', 'taken')
eq(L.giftLabel({ on = true, gift = false }), 'Gift taken today', 'taken label')
eq(L.giftState({ on = false }), 'shut', 'shut')
eq(L.giftLabel({ on = true, gift = true, near = true }), "Take today's gift", 'plain label')
eq(L.tokens(d), 'Candle tokens: 40', 'tokens')

eq(L.offerName(d.offers[1], d), '1st Year Candle', 'the candle offer')
eq(L.offerName(d.offers[2], d), '3 Orbs of Awakening', 'an orb offer')
eq(L.offerName(d.offers[3], d), 'Offer', 'unknown offer')
eq(L.price(d.offers[1]), '80 tokens', 'price')
eq(L.offerState(d.offers[2], d), 'buy', 'buy')
eq(L.offerState({ k = 'cosmetic', p = 80 }, { tok = 10, near = true }), 'tokens', 'too few')
eq(L.offerState({ k = 'cosmetic', p = 80 }, { tok = 100, own = true, near = true }), 'owned', 'owned')
eq(L.offerState({ k = 'awakening', p = 10 }, { tok = 100, near = false }), 'far', 'far from the Celebrant')
eq(#L.offers(d), 3, 'offers')
eq(#L.offers({}), 0, 'no offers')

local rows = L.memoria(d)
eq(#rows, 3, 'three rows')
eq(rows[1].label, 'First Ember', 'first label')
eq(rows[1].value, 'Ash Fae', 'first')
eq(rows[2].value, 'Kael Dusk, level 812', 'level')
eq(rows[3].value, 'Nobody yet', 'no guild')
eq(L.bossLine(d), 'The anniversary boss comes today at 20:00', 'boss today')
eq(L.bossLine({ on = true, big = false, bossAt = '20:00' }), 'The anniversary boss came on the first day at 20:00', 'boss before')
eq(L.bossLine({ on = false }), '', 'no boss line')
eq(L.buffLine(), 'Experience +25%, loot +15% for everybody', 'buff')
eq(L.giftMessage().action, 'gift', 'gift message')
eq(L.buyMessage('awakening').data.k, 'awakening', 'buy message')
eq(L.stateMessage().action, 'state', 'state message')

print('aniversariologic_test: ' .. n .. ' checks passed')
