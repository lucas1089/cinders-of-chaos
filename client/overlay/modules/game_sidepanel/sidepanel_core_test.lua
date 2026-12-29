-- luajit client/overlay/modules/game_sidepanel/sidepanel_core_test.lua (or lua5.3)
local dir = arg[0]:match('^(.*/)') or ''
local S = dofile(dir .. 'sidepanel_core.lua')
local n = 0
local function eq(a, b, what)
  n = n + 1
  if a ~= b then error(what .. ': ' .. tostring(a) .. ', not ' .. tostring(b), 2) end
end

local function on(t)
  local s = { phone = false, online = true, width = 1280, height = 720 }
  for k, v in pairs(t or {}) do s[k] = v end
  return S.shows(s)
end
eq(on(), true, 'a computer in the game')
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

-- the arrow and the pin (O1219)
local st = S.start(true, false)
eq(st.out, true, 'pinned: out at the login') eq(S.leave(st, false, 99999), false, 'and never goes back by itself')
S.pull(st)
eq(st.out, false, 'the arrow puts it away') eq(st.pinned, true, 'the pin stays') eq(S.tucked(st), true, 'which the next login keeps')
eq(S.start(true, true).out, false, 'put away at the last login')
st = S.start(false, false)
eq(st.out, false, 'not pinned: at the edge at the login') eq(S.tucked(st), false, 'nothing to keep')
S.pull(st)
eq(st.out, true, 'the arrow pulls it out')
eq(S.leave(st, false, S.LEAVE_MS - 1), false, 'the mouse just left')
eq(S.leave(st, true, 300), false, 'and came back') eq(S.leave(st, false, S.LEAVE_MS - 1), false, 'the time starts again')
eq(S.leave(st, false, 1), true, 'away long enough') eq(st.out, false, 'it goes back')
S.pull(st) S.setPinned(st, true, true)
eq(st.out and st.pinned, true, 'the pin keeps it')
S.setPinned(st, false, true) eq(st.out, true, 'taking the pin out leaves it under the mouse')
S.setPinned(st, true) S.setPinned(st, false) eq(st.out, false, 'the option off in the settings puts it away')
S.setPinned(st, true) eq(st.out, true, 'the option on brings it out')
for _, out in ipairs({ true, false }) do
  local m = S.slide(out)
  eq(#m, S.SLIDE_STEPS, 'the steps') eq(m[#m], out and S.EDGE or -S.WIDTH, 'the last step is the rest place')
  for i = 2, #m do eq(m[i] ~= m[i - 1] and (m[i] > m[i - 1]) == out, true, 'one way only') end
end
eq(S.handleMargin(S.EDGE), S.WIDTH + S.EDGE, 'the tab at the panel') eq(S.handleMargin(-S.WIDTH), 0, 'the tab at the screen edge')
local r = S.covers(root, 212, true, 450)
eq(r.x, 1280 - S.EDGE - S.WIDTH - S.HANDLE, 'out: the panel and its tab') eq(r.x + r.width, 1280, 'to the edge')
eq(S.covers(root, 212, false, 76).x, 1280 - S.HANDLE, 'away: the tab alone')
print('sidepanel core: ' .. n .. ' checks')
