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
-- under the character plate first when the window cannot stand beside it (UI tour 2026-12-10, second review: Pets,
-- Market, the Tower covered the plate's bars at 1280 x 720). Plate 12,12 248 x 84, "Map View" 355 x 195 at 925
local plate, mini = { x = 12, y = 12, width = 248, height = 84 }, { x = 925, y = 0, width = 355, height = 195 }
eq(F.clearTop(960, 1280, plate, mini), 96, 'a 960 wide window keeps under the plate')
eq(F.clearTop(820, 1280, plate, mini), 96, 'an 820 wide window too (room 264..921)')
eq(F.clearTop(640, 1280, plate, mini), nil, 'a 640 wide window may stand beside it')
eq(F.clearTop(820, 1280, plate, nil), nil, 'no minimap: the screen edge bounds the room (1016)')
eq(F.clearTop(1100, 1280, plate, nil), 96, 'wider than that room')
eq(F.clearTop(700, 1280, nil, mini), nil, 'no plate: nothing to clear')
eq(F.clearTop(0 / 0, 1280, plate, mini), nil, 'NaN width')
t = F.targets(640, 720, 52, 595, 96)
eq(t[1], 595 - 96 - 2 * F.MARGIN, '960 x 640 at 1280 x 720: between the plate and the globes first')
eq(t[2], 595 - 52 - 2 * F.MARGIN, 'then above the hotbar')
t = F.targets(520, 720, 52, 595, 96)
eq(t[1], 491, '520 tall: under the plate'); eq(t[2], nil, 'it fits above the hotbar')
eq(#F.targets(480, 720, 52, 595, 96), 0, 'fits under the plate already')
t = F.targets(560, 540, 38, 430, 96)
eq(t[1], 540 - 96 - 8, '960 x 540: too low between the plate and the hotbar: under the plate to the bottom first')
eq(t[2], 540 - 38 - 8, 'then under the bar')
t = F.targets(480, 540, 38, 430, 96)
eq(t[1], 436, 'a window that fits under the bar still goes under the plate (Deck of Cards, third review)')
eq(t[2], nil, 'and no more')
eq(#F.targets(430, 540, 38, 430, 96), 0, 'fits under the plate already')
t = F.targets(700, 720, 52, 595, 96)
eq(t[1], 491, '1280 x 720: between the plate and the globes first'); eq(t[2], 535, 'then above the hotbar')
eq(t[3], 616, 'then under the plate to the bottom'); eq(t[4], 660, 'then under the bar')
eq(F.targets(560, 400, 38, 300, 96)[1], 354, 'a tiny screen: under the plate is under PLATE_MIN, under the bar')
-- fifth review 2026-12-10: the room under the plate is a strict target (the Dungeons rail and the PvP cards were
-- squashed into it at 960 x 540)
local strict
t, strict = F.targets(560, 540, 38, 430, 96)
eq(strict[436], true, 'under the plate to the bottom: strict'); eq(strict[494], nil, 'under the bar: not strict')
t, strict = F.targets(700, 720, 52, 595, 96)
eq(strict[491], nil, 'between the plate and the globes: not strict'); eq(strict[616], true, '616: strict')
t, strict = F.targets(560, 540, 38)
eq(next(strict), nil, 'no plate: nothing strict')
eq(F.PLATE_NO.pvpWindow, true, 'the PvP window never goes under the plate')
eq(F.PLATE_NO.cardDeckWindow, nil, 'the Deck of Cards does (third review)')
-- the shown siblings that meet (a page shown after the fit is fitted again when it brings a new pair)
local items = {
  { parent = 0, shown = true, rect = { x = 0, y = 0, width = 400, height = 300 } },
  { parent = 1, shown = true, rect = { x = 0, y = 0, width = 400, height = 280 } },   -- the rows
  { parent = 1, shown = true, rect = { x = 0, y = 270, width = 120, height = 24 } },  -- a button over their bottom
  { parent = 1, shown = false, rect = { x = 0, y = 260, width = 120, height = 24 } }, -- hidden: never a pair
  { parent = 0, shown = true, rect = { x = 500, y = 0, width = 100, height = 100 } }, -- beside it: no pair
}
local pairs1 = F.overlapPairs(items)
eq(#pairs1, 1, 'one pair'); eq(pairs1[1][1], 2, 'the rows'); eq(pairs1[1][2], 3, 'and the button')
items[3].rect.y = 281
eq(#F.overlapPairs(items), 0, 'a button under the rows: no pair')
items[3].rect.y = 280
eq(#F.overlapPairs(items), 0, 'touching edges: no pair')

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
