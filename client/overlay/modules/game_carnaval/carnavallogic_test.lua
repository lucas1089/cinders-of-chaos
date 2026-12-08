-- luajit carnavallogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'carnavallogic.lua')
local L = CarnavalLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 134, 'opcode')
for _, k in ipairs({ 'mask', 'crest', 'crown', 'cape', 'fireworks', 'awakening', 'upheaval', 'whetstones' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
end
eq(L.offerName({ k = 'cape' }), 'Petal Cape', 'cape name')
eq(L.offerName({ k = 'nope' }), 'Wares', 'unknown offer')
eq(L.offerName(nil), 'Wares', 'no offer')

eq(L.group(1234567), '1,234,567', 'group')
eq(L.group(-1234), '-1,234', 'negative group')
eq(L.group(42), '42', 'small group')
eq(L.clock(95), '1:35', 'clock')
eq(L.clock(3725), '1:02:05', 'clock with hours')
eq(L.clock(-4), '0:00', 'clock never below 0')

-- 2027-02-05 03:00 UTC is 00:00 Friday in Brasilia; 2027-02-10 17:00 UTC is 14:00 Ash Wednesday
local from, to = 1801796400, 1802278800
eq(L.stamp(from), '05/02 00:00', 'stamp in Brasilia time')
eq(L.stamp(to), '10/02 14:00', 'end stamp')
eq(L.stamp(nil), '', 'no stamp')

local s = { open = true, from = from, to = to, now = from + 3600, c = 1234, f = 3, next = from + 3600 + 3725, gift = false, near = true,
  shop = {
    { k = 'mask', p = 350, kind = 'cosmetic', own = true },
    { k = 'cape', p = 450, kind = 'cosmetic', own = false },
    { k = 'fireworks', p = 15, kind = 'fireworks', c = 10 },
    { k = 'awakening', p = 20, kind = 'items', id = 29851, c = 3 },
    { k = '', p = 1 },
    'junk',
  } }
eq(L.serverNow(s, 10), s.now + 10, 'server now')
eq(L.serverNow(s, -5), s.now, 'clock never runs back')
eq(L.serverNow(nil, 3), 3, 'no state')
eq(L.windowLine(s), 'Open until 10/02 14:00 (Brasilia)', 'open window line')
eq(L.windowLine({ open = false, from = from, to = to }), 'Next carnival: 05/02 00:00 to 10/02 14:00 (Brasilia)', 'next carnival line')
eq(L.windowLine({}), '', 'no window')
eq(L.confeteLine(s), 'Confete: 1,234', 'confete line')
eq(L.fireworksLine(s), 'Fireworks: 3', 'fireworks line')
eq(L.fireworksLine({ f = -2 }), 'Fireworks: 0', 'fireworks never below 0')
eq(L.paradeLine(s, s.now), 'Next parade in 1:02:05', 'parade countdown')
eq(L.paradeLine(s, s.next + 5), 'The parade is on: follow it to the end!', 'parade on')
eq(L.paradeLine({ open = true }, 0), 'No more parades this carnival', 'no parade left')
eq(L.paradeLine({ open = false, next = 5 }, 0), '', 'shut: no parade line')
eq(L.giftLine(s), "Today's parade gift: waiting", 'gift waiting')
eq(L.giftLine({ open = true, gift = true }), "Today's parade gift: taken", 'gift taken')
eq(L.chip(s, s.now), '1,234 confete - parade 1:02:05', 'chip')
eq(L.chip(s, s.next), '1,234 confete - parade now!', 'chip parade now')
eq(L.chip({ open = true, c = 7 }, 0), '7 confete', 'chip without parade')
eq(L.chip({ open = false, c = 7 }, 0), '', 'chip hidden while shut')

-- offers
local items = L.items(s)
eq(#items, 4, 'bad rows dropped')
eq(L.cardState(items[1], s), 'owned', 'owned')
eq(L.cardState(items[2], s), 'ok', 'can buy')
eq(L.cardState(items[2], { open = true, c = 100, near = true }), 'confete', 'too little confete')
eq(L.cardState(items[2], { open = true, c = 1000, near = false }), 'far', 'not beside Momo')
eq(L.cardState(items[2], { open = false, c = 1000, near = true }), 'shut', 'shut')
eq(L.cardState(nil, s), 'shut', 'no item')
eq(L.price(items[2]), '450 confete', 'price')
eq(L.offerCount(items[3]), 'x10', 'count')
eq(L.offerCount(items[2]), '', 'no count')
eq(L.icon(items[4]), 29851, 'item icon')
eq(L.icon(items[2]), 0, 'cosmetic: no icon')
local many = { shop = {} }
for i = 1, 20 do many.shop[i] = { k = 'k' .. i, p = 1 } end
eq(#L.items(many), 12, 'at most 12 cards')

-- messages
eq(L.stateMessage().action, 'state', 'state message')
eq(L.fireMessage().action, 'fire', 'fire message')
eq(L.buyMessage('cape').data.k, 'cape', 'buy message')
eq(L.buyMessage(''), nil, 'no empty buy')
eq(L.buyMessage(nil), nil, 'no nil buy')

-- a bad payload never breaks a line (opcode fuzz)
eq(L.stamp(1 / 0), '', 'no stamp of inf')
eq(L.stamp(0 / 0), '', 'no stamp of nan')
eq(L.clock(1 / 0), '0:00', 'clock of inf')
eq(L.group(-1 / 0), '0', 'group of -inf')
eq(L.windowLine({ open = true, from = 1, to = 1 / 0 }), 'Open until  (Brasilia)', 'window line of inf')
eq(L.chip({ open = true, c = 1 / 0, next = 1 / 0 }, 5), '0 confete', 'chip of inf')

print('carnavallogic_test: ' .. n .. ' checks ok')
