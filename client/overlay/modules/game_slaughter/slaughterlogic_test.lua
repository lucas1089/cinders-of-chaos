-- luajit slaughterlogic_test.lua (CI runs every client/overlay/modules/*/*_test.lua from the repo root, under LuaJIT and Lua 5.3)
local dir = (arg and arg[0] and arg[0]:match('^(.*[/\\])') or '')
dofile(dir .. 'slaughterlogic.lua')
local L = SlaughterLogic
local n = 0
local function eq(a, b, m) n = n + 1 if a ~= b then error((m or '') .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b), 2) end end

eq(L.OPCODE, 135, 'opcode')
-- every curse of the server has a name and a text here, and no other
local cfg = dofile(dir .. '../../../../server/data/scripts/chaos/slaughter_config.lua')
local keys = 0
for _, c in ipairs(cfg.curses) do
  keys = keys + 1
  local card = L.card({ k = c.key, r = 4, v = 28, xp = 10, loot = 48 })
  eq(card ~= nil and card.text:find('28%', 1, true) ~= nil, true, 'text of ' .. c.key)
  eq(card.reward, '+10% experience, +48% loot', 'reward')
end
for _ in pairs(L.CURSES) do keys = keys - 1 end
eq(keys, 0, 'the same curses on both sides')
eq(#L.RARITY, #cfg.rarities, 'rarities')
eq(L.card({ k = 'nope', r = 1 }), nil, 'unknown curse')
eq(L.card(nil), nil, 'no card')

local h = { st = 'wave', w = 7, c = 6, k = 3, n = 9, t = 15, gold = 1234567, items = 4, xp = 10, loot = 20, curses = { { k = 'fury', r = 2, v = 11 }, { k = 'horde', r = 1, v = 12 } } }
eq(L.title(h), 'Wave 7', 'title')
h.boss = true
eq(L.title(h), 'Wave 7: boss', 'boss')
eq(L.title({ st = 'wait', w = 7 }), 'Wave 8 is coming', 'pause')
eq(L.title({ st = 'rest', c = 5 }), 'Rest after wave 5', 'rest')
eq(L.title(nil), 'Slaughtering Grounds', 'no data')
eq(L.progress(h), 33, 'progress')
eq(L.progress({ st = 'rest', n = 3 }), 100, 'rest is full')
eq(L.progress({ st = 'wave', n = 0 }), 0, 'nothing to kill')
eq(L.status(h), '3 / 9 slain', 'status')
eq(L.urgent(h), true, 'under 20 s')
eq(L.urgent({ st = 'wait', t = 2 }), false, 'a pause is not urgent')
eq(L.bag(h), 'Locked: 1,234,567 gold, 4 items', 'bag')
eq(L.bonus(0, 0), 'No curse yet', 'no curse')
eq(L.bonus(10, 20), 'Curses: +10% experience, +20% loot', 'bonus')
eq(L.curseTip(h), 'Monsters deal 11% more damage\n12% more monsters in every wave', 'tooltip')
eq(L.clock(3725), '1:02:05', 'an hour')

eq(L.restIntro({ lead = true, fall = 50 }):find('50%', 1, true) ~= nil, true, 'the price of a fall')
eq(L.restIntro({ lead = false, fall = 50 }):find('leader', 1, true) ~= nil, true, 'who chooses')
eq(L.restNext({}), '', 'no boss')
eq(L.done({ how = 'stop', w = 10, keep = 100, gold = 5000, items = 3 }), 'You stopped after wave 10. You keep 100% of the loot: 5,000 gold and 3 items.', 'stop')
eq(L.done({ how = 'fall', w = 4, keep = 50 }):find('You fell after wave 4', 1, true), 1, 'fall')

local info = { bossEvery = 10, restEvery = 5, fall = 50, max = 4, mark = 20, mine = { { w = 12, t = 700, m = 0 }, { w = 25, t = 1500, m = 1100 } },
  boards = { solo_wave = { { p = 1, n = 'Ada', w = 12, t = 700 } }, group_time = { { p = 1, n = 'Ada, Bo', w = 25, t = 1100 } } } }
eq(L.boardRows(info, 'solo_wave')[1].value, 'Wave 12', 'waves')
eq(L.boardRows(info, 'solo_wave')[1].extra, '11:40', 'and their time')
eq(L.boardRows(info, 'group_time')[1].value, '18:20', 'time')
eq(#L.boardRows(info, 'solo_time'), 0, 'an empty ladder')
eq(#L.boardRows(nil, 'solo_time'), 0, 'no data')
eq(L.mine(info, 1), 'Solo: wave 12 in 11:40', 'my solo')
eq(L.mine(info, 2), 'Group: wave 25 in 25:00\nWave 20 in 18:20', 'my group on two lines')
eq(L.mine({}, 1), 'Solo: no result', 'none')
eq(L.mine({mark = 20, mine = {{w = 123, t = 3549, m = 1187}}}, 1),
  'Solo: wave 123 in 59:09\nWave 20 in 19:47', 'long record keeps both times')
eq(L.boardHint(info, 'solo_time'):find('wave 20', 1, true) ~= nil, true, 'hint')
eq(L.rules(info):find('up to 4', 1, true) ~= nil, true, 'rules')
eq(#L.BOARDS, 4, 'four ladders')
eq(L.message('take', 2).data.i, 2, 'message')
local g = L.gift({ item = { id = 3281, name = 'Doom Blade', r = 5, kind = 'legendary', tip = { name = 'x' } } })
eq(g.color, '#ffd040', 'the rarity colour of the tooltip')
eq(g.kind, 'Legendary item', 'kind')
eq(L.gift({}), nil, 'a card without an item')
eq(L.gift({ item = 7 }), nil, 'bad data')
eq(L.gift({ item = { id = 1, name = 'a', kind = 'odd', tip = 3 } }).tip, nil, 'a bad tooltip is none')
local marks = L.waveMarks(info)
eq(#marks, 10, 'the bar comes from the server boss interval')
eq(marks[5].state, 'stop', 'the stop matches the server rest interval')
eq(marks[10].state, 'boss', 'the last wave is a boss')
eq(#L.waveMarks({}), 0, 'no announced interval leaves the bar empty')

print('slaughterlogic_test: ' .. n .. ' checks ok')
