-- luajit questguide_core_test.lua && lua5.3 questguide_core_test.lua (CI runs it from the repo root)
-- The quest guide wisp's rules (O890): the option, targets, the server message, the picked marker,
-- reached, the path tiles and the tile ahead, the compass, the screen point, the edge arrow and the floor mark, the label,
-- the frame and the bob, the glide.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'questguide_core.lua')
local C = QuestGuideCore
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function ok(c, what) eq(not not c, true, what) end

eq(C.OPCODE, 123, 'opcode 123 (server ChaosOpcodes.questGuide)')

-- the option: off unless it is on, at every level (owner 2026-12-21)
eq(C.active(nil), false, 'no option (no base patch): off')
eq(C.active(false), false, 'off')
eq(C.active(true), true, 'on')
eq(C.active(true, false, 300), true, 'on at level 300: no level rule')
eq(C.active(true, nil, 1), true, 'on at level 1')
eq(C.hello(true).on, true, 'hello tells the server on')
eq(C.hello(nil).on, false, 'hello off without the option')

-- targets
local t = C.target({ x = 100.6, y = 200, z = 7, n = 'Troll', s = 'mainquest' })
ok(t and t.x == 100 and t.y == 200 and t.z == 7 and t.n == 'Troll' and t.s == 'mainquest', 'clean target')
eq(C.target({ x = 1, y = 2 }), nil, 'no floor')
eq(C.target({ x = 1, y = 2, z = 16 }), nil, 'floor out of range')
eq(C.target({ x = -5, y = 2, z = 7 }), nil, 'x out of range')
eq(C.target('x'), nil, 'not a table')
eq(C.target({ x = 1, y = 2, z = 7, n = 'a\nb' }).n, 'a b', 'control characters out of the name')
eq(C.target({ x = 1, y = 2, z = 7 }, 'pick').s, 'pick', 'source given')
eq(C.parse({ action = 'target', data = { x = 1, y = 2, z = 7 } }).x, 1, 'message with a target')
eq(C.parse({ action = 'target', data = {} }), false, 'empty target: false (none)')
eq(C.parse({ action = 'other' }), nil, 'not ours')
eq(C.parse(nil), nil, 'nil message')

local server, picked = { x = 1, y = 1, z = 7 }, { x = 9, y = 9, z = 7 }
eq(C.choose(server, picked), picked, 'the picked marker wins')
eq(C.choose(server, nil), server, 'else the server target')
eq(C.choose(nil, nil), nil, 'none')
ok(C.reached({ x = 10, y = 10, z = 7 }, { x = 11, y = 9, z = 7 }), 'one tile away: reached')
ok(not C.reached({ x = 10, y = 10, z = 7 }, { x = 12, y = 10, z = 7 }), 'two tiles: not yet')
ok(not C.reached({ x = 10, y = 10, z = 7 }, { x = 10, y = 10, z = 6 }), 'another floor: not reached')

-- path tiles (Otc directions: 0 N 1 E 2 S 3 W 4 NE 5 SE 6 SW 7 NW)
local me = { x = 100, y = 100, z = 7 }
local tiles = C.walk(me, { 1, 1, 5, 2 })
eq(#tiles, 4, 'four steps')
ok(tiles[1].x == 101 and tiles[1].y == 100, 'east')
ok(tiles[3].x == 103 and tiles[3].y == 101, 'south-east')
ok(tiles[4].x == 103 and tiles[4].y == 102 and tiles[4].z == 7, 'south, floor kept')
eq(#C.walk(me, { 1, 99, 1 }), 1, 'a bad direction ends the walk')
local w = C.walk(me, { 7, 6, 4, 0, 3 })
ok(w[1].x == 99 and w[1].y == 99, 'north-west')
ok(w[2].x == 98 and w[2].y == 100, 'south-west')
ok(w[3].x == 99 and w[3].y == 99, 'north-east')

local target = { x = 110, y = 100, z = 7 }
local g, mode = C.goalTile(me, target, { 1, 1, 1, 1, 1 })
ok(g.x == 101 and g.y == 100 and mode == 'path', 'one tile along the path: beside the character (O1206)')
g, mode = C.goalTile(me, target, { 2, 1 }, 3)
ok(g.x == 101 and g.y == 101 and mode == 'path', 'a short path: its last tile')
g, mode = C.goalTile(me, target, nil)
ok(g.x == 101 and g.y == 100 and mode == 'line', 'no path: one tile toward the target')
g, mode = C.goalTile(me, { x = 101, y = 100, z = 7 }, {})
ok(g.x == 101 and mode == 'line', 'never past the target')
g, mode = C.goalTile(me, { x = 100, y = 100, z = 7 }, {})
ok(g.x == 100 and mode == 'here', 'on the target')
g = C.goalTile(me, { x = 90, y = 80, z = 6 }, nil)
ok(g.z == 7 and g.x == 100 and g.y == 99, 'another floor: the line on my floor')
eq(C.goalTile(nil, target), nil, 'no position')

-- compass
eq(C.dir8(1, 0), 'e', 'east'); eq(C.dir8(0, -1), 'n', 'north'); eq(C.dir8(-1, 1), 'sw', 'south-west')
eq(C.dir8(5, 5), 'se', 'south-east'); eq(C.dir8(0, 0), nil, 'no direction')

-- screen geometry: a 15 x 11 view in 480 x 352 px at (10, 20)
local rect, vd = { x = 10, y = 20, width = 480, height = 352 }, { width = 15, height = 11 }
local tw, th = C.tileSize(rect, vd, true)
eq(tw, 32, 'tile 32 px'); eq(th, 32, 'square tiles')
local px, py = C.tilePoint(rect, vd, true, 0, 0)
eq(px, 250, 'centre x'); eq(py, 196, 'centre y')
px, py = C.tilePoint(rect, vd, true, 2, -1, { x = 0.5, y = 0 })
eq(px, 250 + 1.5 * 32, 'walk offset moves the point'); eq(py, 196 - 32, 'one tile up')
ok(C.inView(7, 5, vd) and not C.inView(8, 0, vd) and not C.inView(0, 6, vd), 'in view')

local dr = C.drawnRect({ x = 0, y = 0, width = 600, height = 352 }, vd, true)
ok(dr.width == 480 and dr.height == 352 and dr.x == 60 and dr.y == 0, 'aspect kept: a centred rect')
eq(C.drawnRect(rect, vd, false), rect, 'stretched: the panel itself')

-- the arrow
eq(C.indicator(me, { x = 103, y = 101, z = 7 }, rect, vd, true), nil, 'in view, same floor: no arrow')
local r = C.indicator(me, { x = 140, y = 100, z = 7 }, rect, vd, true)
ok(r and r.dir == 'e' and r.dist == 40 and not r.floor and not r.onTile, 'far east: an arrow')
-- O1123: beside the character, two tiles from it, not on the edge of the screen
eq(r.x, 250 + 64, 'two tiles right of the character'); eq(r.y, 196, 'level with the centre')
eq(r.side, 'right', 'label on the far side of the character')
eq(C.indicator(me, { x = 60, y = 100, z = 7 }, rect, vd, true).side, 'left', 'a left arrow: label on its left')
r = C.indicator(me, { x = 100, y = 40, z = 7 }, rect, vd, true)
ok(r.dir == 'n' and r.y == 196 - 64 and r.x == 250, 'far north: two tiles up')
r = C.indicator(me, { x = 160, y = 160, z = 7 }, rect, vd, true)
ok(r.dir == 'se' and r.x - 250 == 45 and r.y - 196 == 45, 'diagonal: on the same ring')
r = C.indicator(me, { x = 140, y = 110, z = 7 }, rect, vd, true)
ok(r.x > 250 + 60 and r.y > 196 + 12 and r.y < 196 + 20, 'the exact direction, not one of eight')
do -- a view too small for the ring: the arrow stays inside it
  local small, svd = { x = 0, y = 0, width = 96, height = 96 }, { width = 3, height = 3 }
  local a = C.indicator(me, { x = 140, y = 100, z = 7 }, small, svd, true)
  eq(a.x, 96 - C.EDGE_MARGIN, 'never past the edge')
end
eq(C.arrowSize(32), 16, 'small tiles: the picture as it is'); eq(C.arrowSize(64), 32, 'big tiles: twice the picture')
do -- the label beside the arrow, away from the character, inside the view
  local x, y = C.labelPoint({ x = 314, y = 196, side = 'right' }, 32, 80, 14, rect)
  ok(x == 314 + 20 and y == 189, 'right of a right arrow')
  x = C.labelPoint({ x = 186, y = 196, side = 'left' }, 32, 80, 14, rect)
  eq(x, 186 - 20 - 80, 'left of a left arrow')
  x = C.labelPoint({ x = 314, y = 196, side = 'right' }, 32, 400, 14, rect)
  eq(x + 400, 10 + 480 - 2, 'a long name stays in the view')
end
r = C.indicator(me, { x = 102, y = 100, z = 6 }, rect, vd, true)
ok(r and r.onTile and r.floor == 'up' and r.delta == 1, 'one floor up in view: on the tile, up')
eq(r.x, 250 + 64, 'its tile')
r = C.indicator(me, { x = 150, y = 100, z = 9 }, rect, vd, true)
ok(r and not r.onTile and r.floor == 'down' and r.delta == -2, 'two floors down, far: arrow, down')

do -- the wisp stands between the character and the arrow, never on the arrow (O1206): the drawn part of the pictures is rows
   -- 2-22 of 24 (wisp) and at most 7 px of 16 from the middle (arrow); the wisp bobs 2 px
  for _, tile in ipairs({ 32, 40, 48, 64, 96, 146 }) do
    local v = { x = 0, y = 0, width = 15 * tile, height = 11 * tile }
    local cx, cy = v.width / 2, v.height / 2
    for _, d in pairs(C.STEP) do
      local far = { x = me.x + d[1] * 60, y = me.y + d[2] * 60, z = 7 }
      local goal = C.goalTile(me, far, nil)
      local wx, wy = C.wispPoint(v, vd, true, goal.x - me.x, goal.y - me.y)
      local a = C.indicator(me, far, v, vd, true)
      local size, arrow = C.wispSize(tile), C.arrowSize(tile)
      local wr, ar = size * 10 / 24, arrow * 7 / 16
      local name = 'tile ' .. tile .. ' step ' .. d[1] .. ',' .. d[2]
      ok(math.sqrt((wx - cx) ^ 2 + (wy - cy) ^ 2) <= 1.3 * tile, name .. ': near the character')
      ok(math.abs(wx - a.x) >= wr + ar or math.abs(wy - a.y) >= wr + ar + 2, name .. ': clear of the arrow')
    end
  end
end

-- the label
eq(C.text('Warden Ysolde', 12, 0), 'Warden Ysolde 12', 'name and distance')
eq(C.text('Troll', 0, 1), 'Troll +1', 'here but one floor up')
eq(C.text('', 5, -2), '5 -2', 'no name')

-- frame, bob, glide
eq(C.frame(0), 0, 'frame 0'); eq(C.frame(99), 0, 'still 0'); eq(C.frame(100), 1, 'next at 100 ms')
eq(C.frame(799), 7, 'frame 7'); eq(C.frame(800), 0, 'loop')
local lo, hi = 9, -9
for ms = 0, 1600, 20 do local b = C.bob(ms); lo = math.min(lo, b); hi = math.max(hi, b) end
eq(lo, -2, 'bob down 2'); eq(hi, 2, 'bob up 2'); eq(C.bob(0), C.bob(1600), 'the bob loops')
local p = C.glide(nil, { x = 10, y = 10 }, 16)
ok(p.x == 10 and p.y == 10, 'first point taken')
p = C.glide({ x = 0, y = 0 }, { x = 100, y = 0 }, 16)
ok(p.x > 0 and p.x < 100, 'glides part of the way')
local q = C.glide({ x = 0, y = 0 }, { x = 100, y = 0 }, 32)
ok(q.x > p.x, 'a longer frame goes further')
p = C.glide({ x = 0, y = 0 }, { x = 1000, y = 0 }, 16)
eq(p.x, 1000, 'a far jump is taken at once')

print(string.format('questguide_core_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
