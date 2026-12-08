-- luajit client/overlay/modules/game_fightboard/fightboardlogic_test.lua (and lua5.3), from the repo root
dofile('client/overlay/modules/game_fightboard/fightboardlogic.lua')
local L = FightBoardLogic

local n = 0
local function eq(a, b, m)
  n = n + 1
  if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end
end
local function short(v) return tostring(v) end

-- a board from the server, cleaned
local b = L.clean({ k = 'wb:3', t = 'The Ashen King', total = 1000, of = 3, heal = 1,
  top = { { n = 'Ann', d = 600, s = 600, h = 50 }, { n = 'Bob', d = 300, s = 300 }, { n = 'Cid', d = 100, s = 100 } },
  me = { r = 2, d = 300, s = 300 } })
eq(b.k, 'wb:3', 'key') eq(b.t, 'The Ashen King', 'title') eq(#b.top, 3, 'rows') eq(b.heal, true, 'healing counted')
eq(b.top[1].h, 50, 'healing of a row') eq(b.top[2].h, nil, 'no healing sent') eq(b.me.r, 2, 'own rank')
eq(L.meShown(b), true, 'the own row is in the top')
eq(L.clean(nil), nil, 'nothing') eq(L.clean({ t = 'x' }), nil, 'no key') eq(L.clean({ k = '' }), nil, 'an empty key')
local junk = L.clean({ k = 'x', top = { 'bad', { n = 5, d = -3, s = 5000 } }, me = { r = 0, d = 'a' } })
eq(#junk.top, 1, 'a row that is no table is left out') eq(junk.top[1].n, '?', 'a name that is no text')
eq(junk.top[1].d, 0, 'no negative damage') eq(junk.top[1].s, 1000, 'a share is at most 100%') eq(junk.me.r, 1, 'rank at least 1')
local many = { k = 'x', top = {} }
for i = 1, 20 do many.top[i] = { n = 'P' .. i, d = 100 - i, s = 10 } end
eq(#L.clean(many).top, L.MAX_ROWS, 'at most the rows the panel has')
eq(#L.clean({ k = 'x', t = string.rep('a', 80) }).t, L.NAME_MAX, 'a long title is cut')
eq(L.clean({ k = 'x', top = { { n = 'A\nB' } } }).top[1].n, 'AB', 'no control characters')

-- texts
eq(L.shareText(345), '34.5%', 'share') eq(L.shareText(1000), '100.0%', 'all') eq(L.shareText(0), '0.0%', 'none')
eq(L.valueText({ d = 600, s = 600, h = 50 }, true, short), '600  60.0%  +50', 'value with healing')
eq(L.valueText({ d = 600, s = 600, h = 50 }, false, short), '600  60.0%', 'healing only when counted')
eq(L.valueText({ d = 600, s = 600, h = 0 }, true, short), '600  60.0%', 'no healing done')
local far = L.clean({ k = 'x', top = { { n = 'A', d = 9, s = 900 } }, me = { r = 12, d = 1, s = 1, h = 4 }, heal = 1 })
eq(L.meShown(far), false, 'the own row is below the top') eq(L.meLine(far, short), '#12  1  (0.1%)  +4', 'own line')
eq(L.meLine({ top = {} }, short), nil, 'not in the fight yet')

-- bars
eq(L.barFrac(300, 600), 0.5, 'half the leader') eq(L.barFrac(600, 600), 1, 'the leader') eq(L.barFrac(5, 0), 0, 'no leader')

-- settings
eq(L.sanitize(nil).on, true, 'on by default') eq(L.sanitize({ on = false }).on, false, 'off')
eq(L.sanitize({ on = 'false' }).on, false, 'off as text') eq(L.sanitize({ on = 'x' }).on, true, 'junk keeps it on')

print('fightboardlogic_test: ' .. n .. ' checks OK')
