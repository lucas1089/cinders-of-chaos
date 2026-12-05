-- luajit altarlogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
dofile((arg and arg[0] and arg[0]:match('^(.*[/\\])') or '') .. 'altarlogic.lua')
local L = AltarLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 161, 'opcode')
for _, k in ipairs({ 'tithe', 'hoard', 'kindle', 'orbfire', 'smolder' }) do
  eq(type(L.NAMES[k]), 'function', 'name of ' .. k)
  eq(L.name({ k = k }) ~= '', true, 'name text of ' .. k)
end
eq(L.name({ k = 'tithe' }), 'Ember Tithe', 'tithe name')
eq(L.name({ k = 'nope' }), 'A deal of the embers', 'unknown key')

eq(L.group(0), '0', 'group 0')
eq(L.group(999), '999', 'group 999')
eq(L.group(1000), '1,000', 'group 1000')
eq(L.group(1234567), '1,234,567', 'group a million')

eq(L.upside({ hp = 30, p = 8 }), 'Monsters near the altar: +30% health (up to 8 of them)', 'upside')
eq(L.reward({ kind = 'gold', n = 51583 }), 'The last of them drops 51,583 gold', 'gold')
eq(L.reward({ kind = 'rare' }), 'The last of them drops a Rare item', 'rare')
eq(L.reward({ kind = 'orbs', m = 10, ch = 250 }), 'An orb on your kills for 10 minutes (2.5% a kill)', 'orbs')
eq(L.reward({ kind = 'x' }), '', 'unknown kind')

local list = L.choices({ c = { { k = 'tithe' }, { k = '' }, { k = 'hoard' }, { k = 'kindle' } } })
eq(#list, 2, 'at most two')
eq(list[2].k, 'hoard', 'empty keys skipped')
eq(#L.choices(nil), 0, 'no data')
eq(#L.choices({ c = 'x' }), 0, 'bad list')

eq(L.timeLeft(29.7), '29 s left', 'time left')
eq(L.timeLeft(-3), '0 s left', 'never below 0')

local m = L.pickMessage('tithe')
eq(m.action, 'pick', 'pick action')
eq(m.data.k, 'tithe', 'pick key')
eq(L.pickMessage(''), nil, 'no empty pick')
eq(L.skipMessage().action, 'skip', 'skip')

print('altarlogic_test: ' .. n .. ' checks ok')
