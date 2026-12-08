-- luajit bargainlogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'bargainlogic.lua')
local L = BargainLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 139, 'opcode')
for _, k in ipairs({ 'vigor', 'haste', 'brutality', 'emberbrand', 'frostbrand', 'stormbrand', 'festering', 'gathering', 'warding' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
end
eq(L.name({ k = 'vigor' }), 'Bargain of Vigor', 'vigor name')
eq(L.name({ k = 'nope' }), 'A rift bargain', 'unknown key')
eq(L.title({ k = 'haste', g = 3 }), 'Bargain of Haste III', 'title with grade')
eq(L.grade({ g = 9 }), 'I', 'bad grade')

-- buff (red), reward (gold), condition
eq(L.buff({ bk = 'health', b = 25 }), 'Monsters: +25% health', 'health')
eq(L.buff({ bk = 'speed', b = 60 }), 'Monsters: +60 speed', 'speed')
eq(L.buff({ bk = 'damage', b = 10 }), 'Monsters: +10% damage', 'damage')
eq(L.buff({ bk = 'brand', b = 12, el = 'ice' }), 'Monsters: +12% of their damage as ice', 'brand')
eq(L.buff({ bk = 'fester', b = 15 }), 'Monsters: 15% chance to inflict a festering wound', 'fester')
eq(L.buff({ bk = 'rares', b = 5 }), 'Monsters: 5 of them turn Rare at once', 'rares')
eq(L.buff({ bk = 'resist', b = 20 }), 'Monsters: +20% elemental resistance', 'resist')
eq(L.buff({ bk = 'x' }), '', 'unknown buff')
eq(L.reward({ rk = 'rolls', r = 2 }), 'Rift chest: +2 item rolls', 'rolls')
eq(L.reward({ rk = 'gold', r = 40 }), 'Rift chest: +40% gold', 'gold')
eq(L.reward({ rk = 'xp', r = 5 }), '5 minutes of hunting experience', 'xp')
eq(L.reward({ rk = 'essence', r = 3, fam = 'venom' }), '3 x Venom essence', 'essence')
eq(L.reward({ rk = 'rarity', r = 15 }), 'Rift chest: +15% item rarity', 'rarity')
eq(L.reward({ rk = 'chaos', r = 1 }), 'Rift chest: +1 Orbs of Upheaval', 'chaos')
eq(L.condition({ ck = 'affixed', n = 6 }), 'Pays after 6 kills of Magic, Rare or Legendary monsters', 'affixed')
eq(L.condition({ ck = 'rares', n = 3 }), 'Pays after the 3 Rare monsters it made are slain', 'rares')
eq(L.condition({ ck = 'checkpoint' }), 'Pays at the next checkpoint', 'checkpoint')
eq(L.condition({ ck = 'guardian' }), 'Pays when the rift guardian falls', 'guardian')

-- offers
local list = L.choices({ c = { { k = 'vigor' }, { k = '' }, { k = 'haste' }, { k = 'warding' }, { k = 'gathering' } } })
eq(#list, 3, 'at most three')
eq(list[2].k, 'haste', 'empty keys skipped')
eq(#L.choices(nil), 0, 'no data')
eq(#L.choices({ c = 'x' }), 0, 'bad list')
eq(L.slots({ t = 1, cap = 3 }), 'Bargains in force: 1 / 3', 'slots')
eq(L.timeLeft(29.6), '29 s to choose', 'time')
eq(L.timeLeft(-4), '0 s to choose', 'time floor')
eq(L.clock(725), '12:05', 'clock')
eq(L.clock(nil), '0:00', 'clock nil')

-- panel rows
local v, t = L.progress({ ck = 'affixed', n = 4, h = 3, st = 'open' })
eq(v, 0.75, 'progress value')
eq(t, '3 / 4', 'progress text')
v = L.progress({ ck = 'affixed', n = 4, h = 9, st = 'open' })
eq(v, 1, 'progress capped')
v, t = L.progress({ ck = 'guardian', st = 'won' })
eq(v, 1, 'won full')
eq(t, 'Fulfilled: waits in the chest', 'won text')
eq(select(2, L.progress({ st = 'paid' })), 'Fulfilled', 'paid text')
eq(select(2, L.progress({ st = 'lost' })), 'Lost', 'lost text')
eq(select(2, L.progress({ ck = 'checkpoint', st = 'open' })), 'Next checkpoint', 'checkpoint text')
eq(L.barColor({ st = 'open' }), '#ec8233', 'open colour')
eq(L.barColor({ st = 'paid' }), '#e3c04f', 'paid colour')
eq(L.barColor({ st = 'lost' }), '#5e5348', 'lost colour')
local rows = L.rows({ p = { { k = 'vigor', g = 2, bk = 'health', b = 25, rk = 'rolls', r = 2, ck = 'guardian', st = 'open' }, 'x' } })
eq(#rows, 1, 'rows skip junk')
eq(rows[1].title, 'Bargain of Vigor II', 'row title')
eq(rows[1].buff, 'Monsters: +25% health', 'row buff')
eq(#L.rows(nil), 0, 'no rows')
eq(L.checkpoints({ cp = 2, cps = 3 }), 'Checkpoints: 2 / 3', 'checkpoints')
eq(L.raresLeft({ rares = 4 }), 'Rares left: 4', 'rares left')

-- messages
eq(L.pickMessage('vigor').data.k, 'vigor', 'pick')
eq(L.pickMessage(''), nil, 'no empty pick')
eq(L.skipMessage().action, 'skip', 'skip')
eq(L.queryMessage().action, 'query', 'query')

-- pt-BR: every English text of the logic file has its line in pt_br.lua
local here = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
local f = io.open(here .. '../client_chaos_locale/pt_br.lua')
if f then
  local text = f:read('*a')
  f:close()
  local g = io.open(here .. 'bargainlogic.lua')
  local src = g:read('*a')
  g:close()
  for key in src:gmatch("tr%('([^']+)'") do
    eq(text:find('["' .. key .. '"]', 1, true) ~= nil, true, 'pt-BR of ' .. key)
  end
end
print('bargainlogic_test: ' .. n .. ' checks')
