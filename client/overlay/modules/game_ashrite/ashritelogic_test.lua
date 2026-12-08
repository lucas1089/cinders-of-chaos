-- luajit ashritelogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'ashritelogic.lua')
local L = AshRiteLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 132, 'opcode')
for _, k in ipairs({ 'essence', 'essences', 'upheaval', 'gilding', 'awakening', 'fate', 'rune' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
end
eq(L.offerName({ k = 'fate' }), 'Orb of Fate', 'fate name')
eq(L.offerName({ k = 'nope' }), 'Wares', 'unknown offer')

eq(L.group(1234567), '1,234,567', 'group')
eq(L.clock(95), '1:35', 'clock')
eq(L.clock(-4), '0:00', 'clock never below 0')

-- HUD
local h = { st = 'wave', d = 2, m = 5, k = 7, n = 19, t = 140, b = 1 }
eq(L.title(h), 'Ring 2 of 5', 'title')
eq(L.title({ st = 'boss' }), 'The Ashborn', 'boss title')
eq(L.title(nil), 'Ashen Rite', 'no data')
eq(L.progress(h), 36, 'progress')
eq(L.progress({ st = 'wave', k = 30, n = 19 }), 100, 'progress capped')
eq(L.progress({ st = 'choice' }), 100, 'cleared ring full')
eq(L.progress({ st = 'wave', k = 3, n = 0 }), 0, 'no need')
eq(L.status(h), '7 / 19 slain', 'status')
eq(L.status({ st = 'idle' }), 'Light the brazier to begin', 'idle status')
eq(L.timer(h), '2:20', 'timer')
eq(L.urgent(h), false, 'not urgent')
eq(L.urgent({ st = 'wave', t = 12 }), true, 'urgent')
eq(L.urgent({ st = 'idle', t = 12 }), false, 'idle never urgent')

-- choice
local c = { d = 1, m = 5, seal = 12000, s = 18, nx = { d = 2, k = 19, s = 160, a = 6, sp = 10, mg = 10, rr = 2, g = 51583, e = 0, o = 1, boss = false } }
local lines = L.nextLines(c)
eq(#lines, 5, 'next lines')
eq(lines[1], '19 monsters to slay in 2:40', 'kills and clock')
eq(lines[2], 'Up to 6 at once, 10% faster', 'alive and speed')
eq(lines[3], '10% Magic and 2% Rare (more affixes)', 'affixes')
eq(lines[4], 'Burst: 51,583 gold', 'burst gold')
eq(lines[5], '1 orbs', 'orbs')
c.nx.boss = true
c.nx.e = 2
lines = L.nextLines(c)
eq(lines[5], '2 essences, 1 orbs', 'essences and orbs')
eq(lines[6], 'Then the Ashborn rises', 'boss line')
eq(#L.nextLines({}), 0, 'no next')
eq(L.deepenLabel(c), 'Stoke: Ring 2', 'deepen label')
eq(L.sealLabel(c), 'Seal: 12,000 gold', 'seal label')
eq(L.choiceIntro(c):find('Ring 1 cleared', 1, true) ~= nil, true, 'intro')

-- summary
eq(L.summary({ ok = true, d = 5, g = 400000, e = 4, o = 9, b = 7 }), 'Rite sealed: 5 rings. 400,000 gold, 4 essences, 9 orbs in 7 bursts', 'sealed')
eq(L.summary({ ok = false, why = 'death', d = 2, g = 1000, e = 0, o = 2, b = 2 }), 'Rite failed after 2 rings. 1,000 gold, 0 essences, 2 orbs in 2 bursts', 'failed')
eq(L.summary({ ok = false, why = 'faded' }), 'The circle faded', 'faded')
eq(L.summary(nil), '', 'no summary')

-- Vesk
local data = { nm = 'Vesk', t = 75, gold = 50000, items = { { k = 'fate', c = 1, p = 60000 }, { k = '' }, { k = 'upheaval', c = 5, p = 9000, sold = true }, { k = 'gilding', c = 3, p = 7000 } } }
local items = L.items(data)
eq(#items, 3, 'items, the empty key dropped')
eq(L.cardState(items[1], data.gold), 'gold', 'too poor')
eq(L.cardState(items[2], data.gold), 'sold', 'sold')
eq(L.cardState(items[3], data.gold), 'ok', 'can buy')
eq(L.offerCount(items[2]), 'x5', 'count')
eq(L.offerCount(items[1]), '', 'one')
eq(L.price(items[3]), '7,000 gold', 'price')
eq(L.goldLeft(data), 'Your gold: 50,000', 'gold left')
eq(L.leaves(data), 'Vesk leaves in 1:15', 'leaves')
eq(#L.items(nil), 0, 'no data')

eq(L.deepenMessage().action, 'deepen', 'deepen')
eq(L.claimMessage().action, 'claim', 'claim')
eq(L.pedlarMessage().action, 'pedlar', 'pedlar')
eq(L.buyMessage('fate').data.k, 'fate', 'buy')
eq(L.buyMessage(''), nil, 'no empty buy')

print('ashritelogic_test: ' .. n .. ' checks ok')
