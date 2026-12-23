-- luajit lagspot_test.lua && lua5.3 lagspot_test.lua (CI runs every client module test from the repo root)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'lagspot.lua')
local L = LagSpot
local fails, count = 0, 0
local function eq(a, b, what)
  count = count + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- the text
eq(L.isLagText('Low lag (32 ms)'), true, 'English')
eq(L.isLagText('Lag baixo (120 ms)'), true, 'pt-BR')
eq(L.isLagText('High lag ( 999 ms ) '), true, 'spaces')
eq(L.isLagText('Level 50'), false, 'another label')
eq(L.isLagText('(ms)'), false, 'no number')
eq(L.isLagText(nil), false, 'no text')

-- a phone (UI tour 2026-12-10): the plate 8,8 296 x 100, the label over the portrait
local root = { x = 0, y = 0, width = 960, height = 540 }
local plate = { x = 8, y = 8, width = 296, height = 100 }
local bar = { x = 298, y = 0, width = 307, height = 52 }
local mini = { x = 605, y = 0, width = 355, height = 195 }
local label = { x = 10, y = 30, width = 110, height = 16 }
local p = L.place(label, plate, { bar, mini }, root)
eq(p ~= nil, true, 'over the portrait: moved')
local r = p and { x = p.x, y = p.y, width = 110, height = 16 }
local function over(a, b)
  return math.min(a.x + a.width, b.x + b.width) > math.max(a.x, b.x) and math.min(a.y + a.height, b.y + b.height) > math.max(a.y, b.y)
end
eq(r and over(r, plate), false, 'clear of the plate')
eq(r and over(r, bar), false, 'clear of the menu bar')
eq(r and over(r, mini), false, 'clear of the minimap')
eq(p and p.y, 108 - 16, 'right of the plate, level with its bottom (its top row is under the menu bar)')
-- 1280 x 720: the bar further right, right of the plate level with its top
root = { x = 0, y = 0, width = 1280, height = 720 }
plate = { x = 12, y = 12, width = 248, height = 84 }
p = L.place({ x = 14, y = 14, width = 110, height = 16 }, plate, { { x = 460, y = 0, width = 360, height = 52 } }, root)
eq(p and p.x, 12 + 248 + L.GAP, 'desktop: right of the plate'); eq(p and p.y, 12, 'level with its top')
-- clear already: left alone
eq(L.place({ x = 400, y = 300, width = 110, height = 16 }, plate, {}, root), nil, 'clear of the HUD: left where it is')
-- no free spot: left alone
local wall = { x = 0, y = 0, width = 1280, height = 720 }
eq(L.place({ x = 14, y = 14, width = 110, height = 16 }, plate, { wall }, root), nil, 'no free spot: left')
-- the plate in the list too (screenfit hudRects lists it): same result
p = L.place({ x = 14, y = 14, width = 110, height = 16 }, plate, { plate }, root)
eq(p and p.x, 266, 'the plate listed as HUD as well')
eq(L.place(nil, plate, {}, root), nil, 'no label rect')
-- UI audit 2026-12-16: the label at the screen's top edge (its top rows cut) moves L.EDGE pixels in
p = L.place({ x = 0, y = -2, width = 110, height = 16 }, plate, {}, root)
eq(p and p.x, 266, 'clipped at the top over the plate: right of the plate')
eq(p and p.y, 12, 'level with its top, inside the margin')
p = L.place({ x = -3, y = 300, width = 110, height = 16 }, plate, {}, root)
eq(p and p.x, L.EDGE, 'cut at the left edge: moved in')
p = L.place({ x = 400, y = 0, width = 110, height = 16 }, plate, {}, root)
eq(p and p.y, L.EDGE, 'a label at y 0 away from the HUD: moved down too')
eq(L.place({ x = 400, y = L.EDGE, width = 110, height = 16 }, plate, {}, root), nil, 'at the margin already: left')
eq(L.place({ x = 14, y = 14, width = 110, height = 16 }, nil, {}, root), nil, 'no plate: nothing covered')

-- the label's box holds its icon too (O1097: only the label moved and the box put it back under the plate)
local u = L.union({ { x = 0, y = 0, width = 15, height = 15 }, { x = 27, y = 1, width = 90, height = 16 }, { x = 5, y = 5, width = 0, height = 9 } })
eq(u.x == 0 and u.y == 0 and u.width == 117 and u.height == 17, true, 'icon and label')
eq(L.union({}), nil, 'nothing')
eq(L.union(nil), nil, 'no list')

print(string.format('lagspot: %d checks, %d failed', count, fails))
if fails > 0 then os.exit(1) end
