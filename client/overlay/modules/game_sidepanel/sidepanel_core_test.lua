-- luajit client/overlay/modules/game_sidepanel/sidepanel_core_test.lua (or lua5.3)
local dir = arg[0]:match('^(.*/)') or ''
local S = dofile(dir .. 'sidepanel_core.lua')
local n = 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then error(what .. ': ' .. tostring(a) .. ', not ' .. tostring(b), 2) end
end

local function on(t)
  local s = { option = true, phone = false, online = true, width = 1280, height = 720 }
  for k, v in pairs(t or {}) do s[k] = v end
  return S.shows(s)
end
eq(on(), true, 'a computer in the game')
eq(on({ option = false }), false, 'the option off')
eq(S.shows({ online = true, width = 1280, height = 720 }), true, 'an option never saved is on')
eq(on({ phone = true }), false, 'never on a phone')
eq(on({ online = false }), false, 'not at the login')
eq(on({ width = 1079 }), false, 'a narrow screen')
eq(on({ height = 599 }), false, 'a low screen')
eq(on({ inventory = true }), false, 'the inventory shows the same bag')
eq(on({ covered = true }), false, 'under a window over the whole game')

eq(S.PAD * 2 + S.COLS * S.CELL, S.WIDTH, 'six cells fill the width')
eq(S.layout(200), nil, 'no room for two rows')
for room = 260, 1200 do
  local l = S.layout(room)
  if l then
    assert(l.height <= room, 'inside its room at ' .. room)
    assert(l.rows >= S.MIN_ROWS and l.rows <= S.MAX_ROWS, 'rows at ' .. room)
    assert(l.bag >= S.DOLL_ROWS * S.CELL + S.HEAD, 'the bag is under the equipment')
    if l.skills then assert(l.skills >= l.bag + l.rows * S.CELL, 'the skills are under the bag') end
  end
end
eq(S.layout(500).skills ~= nil, true, 'at 1280 x 720 the skills fit')
eq(S.layout(900).rows, 5, 'at most five rows')

local root = { x = 0, y = 0, width = 1280, height = 720 }
local mini = { x = 1054, y = 6, width = 220, height = 200 }
local p = S.place(root, mini, nil, nil)
eq(p.x, 1280 - S.WIDTH - S.EDGE, 'at the right edge')
eq(p.y, 212, 'under the minimap')
eq(p.room, 720 - 6 - 212, 'to the bottom')
eq(S.place(root, mini, nil, { x = 300, y = 600, width = 680, height = 110 }).room, p.room, 'a hotbar in the middle takes nothing')
eq(S.place(root, mini, nil, { x = 300, y = 600, width = 900, height = 110 }).room, 600 - 6 - 212, 'it stops above a hotbar under it')
eq(S.place(root, nil, { x = 400, y = 0, width = 480, height = 30 }, nil).y, 6, 'a menu bar in the middle is not in the way')
eq(S.place(root, nil, { x = 400, y = 0, width = 800, height = 30 }, nil).y, 36, 'under a menu bar that reaches it')

local page, pages = S.page(62, 18, 9)
eq(page, 3, 'the last page') eq(pages, 4, 'four pages')
page, pages = S.page(0, 18, 2)
eq(page, 0, 'no bag, first page') eq(pages, 1, 'no bag, one page')

eq(S.dockRect(mini, nil), mini, 'without the panel the tracker docks under the minimap')
local d = S.dockRect(mini, { x = 1052, y = 212, width = 222, height = 450 })
eq(d.x + d.width, 1046, 'with it left of the panel') eq(d.y, mini.y, 'at the same height')
print('sidepanel core: ' .. n .. ' checks')
