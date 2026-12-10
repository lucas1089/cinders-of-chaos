-- luajit fit_logic_test.lua && lua5.3 fit_logic_test.lua (from anywhere; CI runs it from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'fit_logic.lua')
local F = WindowFitLogic
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the heights to try
local t = F.targets(560, 540, 38)
eq(#t, 2, '560 on 540 with a bar: two tries'); eq(t[1], 540 - 38 - 8, 'under the bar first'); eq(t[2], 532, 'then the screen')
t = F.targets(500, 540, 38)
eq(#t, 1, '500: only under the bar'); eq(t[1], 494, 'under the bar')
eq(#F.targets(490, 540, 38), 0, 'fits: nothing to do')
eq(#F.targets(560, 720, 38), 0, '1280 x 720: fits')
t = F.targets(600, 540, nil)
eq(#t, 1, 'no bar: one try'); eq(t[1], 532, 'the screen')
eq(#F.targets(0 / 0, 540, 38), 0, 'NaN height')
-- above the hotbar first, when that room is a desktop's (UI tour 2026-12-10: Atlas, Dungeons over the hotbar at 720)
t = F.targets(640, 720, 38, 610)
eq(t[1], 610 - 38 - 2 * F.MARGIN, '1280 x 720: above the hotbar first'); eq(t[2], nil, 'then nothing: it fits under the bar')
t = F.targets(700, 720, 38, 610)
eq(t[1], 564, 'taller: above the hotbar'); eq(t[2], 720 - 38 - 8, 'then under the bar')
eq(#F.targets(560, 720, 38, 610), 0, 'clear of the hotbar already')
t = F.targets(560, 540, 38, 430)
eq(t[1], 540 - 38 - 8, '960 x 540: the room above the hotbar is too low, under the bar')
eq(#F.targets(600, 0, 38), 0, 'no screen yet')

-- shares of the stretchable parts
local s = F.shares({ { x = 0, y = 50, width = 200, height = 300 }, { x = 220, y = 50, width = 200, height = 300 } }, 40)
eq(s[1], 40, 'side by side: each gives all'); eq(s[2], 40, 'side by side: the other too')
s = F.shares({ { x = 0, y = 50, width = 200, height = 300 }, { x = 0, y = 360, width = 200, height = 100 } }, 40)
eq(s[1], 30, 'one above the other: by height (300 of 400)'); eq(s[2], 10, 'the lower one (100 of 400)')
eq(F.shares({ { x = 0, y = 0, width = 100, height = 60 } }, 40), nil, 'a list would get lower than the minimum')
s = F.shares({ { x = 0, y = 0, width = 100, height = 30 } }, 0)
eq(next(s), nil, 'nothing to give')

-- verify
local function item(parent, x, y, w, h, shown) return { parent = parent, rect = { x = x, y = y, width = w, height = h }, shown = shown ~= false } end
local winB, winA = { x = 0, y = 0, width = 400, height = 560 }, { x = 0, y = 0, width = 400, height = 500 }
-- a list anchored to the button below it, the button to the bottom: both follow the window
local before = { item(0, 10, 40, 380, 460), item(0, 300, 510, 90, 30) }
local after = { item(0, 10, 40, 380, 400), item(0, 300, 450, 90, 30) }
eq(F.verify(before, after, winB, winA), true, 'stretched list, button moved up')
-- a fixed list: the button moved over it
after = { item(0, 10, 40, 380, 460), item(0, 300, 450, 90, 30) }
local ok, why = F.verify(before, after, winB, winA)
eq(ok, false, 'button over a fixed list'); eq(why ~= nil, true, 'a reason')
-- a fixed panel stacked from the top: runs under the bottom
before = { item(0, 10, 40, 380, 460), item(0, 300, 510, 90, 30) }
after = { item(0, 10, 40, 380, 460), item(0, 300, 510, 90, 30) }
eq(F.verify(before, after, winB, winA), false, 'a button under the bottom')
-- hidden widgets are not judged
after = { item(0, 10, 40, 380, 400), item(0, 300, 510, 90, 30, false) }
before[2].shown = false
eq(F.verify(before, after, winB, winA), true, 'a hidden widget is not judged')
-- something already under the bottom before (an ornament with a negative margin) may stay as far under
before = { item(0, -12, -9, 6, 579) }
after = { item(0, -12, -9, 6, 519) }
eq(F.verify(before, after, winB, winA), true, 'an edge that sticks out as before')
-- squeezed to nothing
before = { item(0, 10, 40, 380, 100) }
after = { item(0, 10, 40, 380, 20) }
eq(F.verify(before, after, winB, winA), false, 'a list squeezed under the minimum')
-- siblings that met before (a label on a panel) may meet as much
before = { item(0, 10, 40, 380, 460), item(0, 20, 50, 100, 16) }
after = { item(0, 10, 40, 380, 400), item(0, 20, 50, 100, 16) }
eq(F.verify(before, after, winB, winA), true, 'siblings that met before')
-- widgets of different parents never count as neighbours
before = { item(0, 10, 40, 380, 200), item(1, 300, 300, 90, 30) }
after = { item(0, 10, 40, 380, 200), item(1, 300, 100, 90, 30) }
eq(F.verify(before, after, winB, winA), true, 'different parents')
eq(F.verify({ item(0, 0, 0, 1, 1) }, {}, winB, winA), false, 'the widgets changed')
-- a part of a window's own list may go below F.MIN_PART: its floor is the listed height
before = { item(0, 10, 40, 380, 100) }
after = { item(0, 10, 40, 380, 20) }
after[1].floor = 16
eq(F.verify(before, after, winB, winA), true, 'a listed part goes down to its floor')
after[1].floor = 30
eq(F.verify(before, after, winB, winA), false, 'but not under it')

-- ---------------------------------------------------------------- F.floors
local function named(id, parent, h) local it = item(parent, 0, 0, 100, h) it.id = id return it end
local items = { named('plate', 0, 24), named(nil, 1, 24), named('list', 0, 120), named('other', 0, 80) }
local fl = F.floors(items, { { id = 'plate', height = 16 }, { id = 'list', floor = 30 } })
eq(fl[1], 16, 'a listed part: its height')
eq(fl[2], 16, 'inside a listed part: one row')
eq(fl[3], 30, 'a stretched part: its floor')
eq(fl[4], nil, 'not listed: the general floor')
-- every row of F.PARTS names an id and a height or a floor
for win, spec in pairs(F.PARTS) do
  for _, e in ipairs(spec) do
    eq(type(e.id) == 'string' and (type(e.height) == 'number' or type(e.floor) == 'number'), true, win .. ': a row')
  end
end

if fails > 0 then error(fails .. ' failure(s)') end
print('fit_logic_test: OK')
