-- luajit pzborder_test.lua && lua5.3 pzborder_test.lua (from anywhere; CI runs it from the repo root)
-- The edge of the protection zone (O1256): pzborderlogic.lua (what is asked and when, the answer read, what is in view, the
-- line) and pzborder.lua on a fake engine: a widget per edge tile, taken back out of view, a boss mark or a stain on the tile.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local env = dofile(dir .. '../../../tools/sandbox_load.lua').load(dir, 'game_placemarks', { 'pzborderlogic', 'pzborder' })
local L, B = env.PzBorderLogic, env.PzBorder
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function read(path)
  local f = io.open(dir .. '../../../../server/data/scripts/chaos/' .. path, 'r')
  if not f then return nil end
  local s = f:read('*a'); f:close()
  return s
end
local core, cfg = read('pz_border_core.lua'), read('pz_border_config.lua')
if core and cfg then
  eq(tonumber(core:match('K%.SIZE = (%d+)')), L.SIZE, 'the square of the server')
  eq(tonumber(cfg:match('maxChunks = (%d+)')) >= L.MAX_ASK, true, 'the server takes every square of a question')
  eq(tonumber(cfg:match('limitMs = (%d+)')) < L.TICK_MS, true, 'the server takes a question a tick')
  -- the farthest square of the widest view (31 tiles) is inside the server's reach
  eq(tonumber(cfg:match('reach = (%d+)')) >= 16 + L.AHEAD + L.SIZE, true, 'the reach')
end

local range = { left = 8, right = 9, top = 6, bottom = 7 }
local pos = { x = 104, y = 104, z = 7 }
local st = L.newState()
local q = L.ask(st, pos, range, 0)
eq(q.action, 'pz', 'action'); eq(q.data.z, 7, 'floor'); eq(q.data.k[1][1] .. ',' .. q.data.k[1][2], '6,6', 'the own square first')
eq(#q.data.k <= L.MAX_ASK, true, 'at most MAX_ASK')
local total = #q.data.k
while true do
  local more = L.ask(st, pos, range, 1)
  if not more then break end
  total = total + #more.data.k
end
eq(total, 9, 'every square round the player once'); eq(L.ask(st, pos, range, L.RETRY_MS) ~= nil, true, 'no answer: asked again')
eq(L.answer(st, { z = 7, k = { { 6, 6, { 0, 9, 5, 1, 300, 1, 7, 16, 8, 0 } }, { 5, 6, {} }, 'x', { 1.5, 2, {} } } }, 10), 2, 'two rows read')
local v = L.visible(st, pos, range)
eq(#v, 0, 'eight up, the view shows six')
v = L.visible(st, { x = 100, y = 100, z = 7 }, range)
eq(#v, 2, 'both in view'); eq(v[1].x .. ',' .. v[1].y .. ',' .. v[1].mask, '96,96,9', 'place and sides')
eq(#L.visible(st, { x = 100, y = 100, z = 6 }, range), 0, 'another floor')
eq(L.answer(st, nil, 0) + L.answer(st, { z = 7 }, 0), 0, 'no answer')
eq(table.concat({ tostring(L.sides(9)) , tostring(select(4, L.sides(9))), tostring(select(2, L.sides(9))) }, ' '), 'true true false', 'sides')
eq(L.lineWidth(64, 32), 2, 'the line at 64 px a tile'); eq(L.lineWidth(200, 32), 1, 'close'); eq(L.lineWidth(20, 32), 3, 'far')
eq(L.lineWidth(nil), 2, 'no size')

-- a fake engine
local clock, tiles, live = 0, {}, 0
local W = {}
W.__index = function(_, k)
  return W[k] or function(self, value) self[k] = value end
end
function W:isDestroyed() return rawget(self, 'gone') == true end
function W:destroy() if not self:isDestroyed() then self.gone = true; live = live - 1 end end
local function widget() live = live + 1; return setmetatable({}, W) end
Tile = {}
function Tile:setFloorWidget(w) self.w = w end
function Tile:getFloorWidget() return self.w end
function Tile:removeFloorWidget() if self.w then self.w:destroy(); self.w = nil end end
g_ui = { createWidget = widget }
g_clock = { millis = function() return clock end }
g_map = { getTile = function(p)
  local k = p.x .. ',' .. p.y .. ',' .. p.z
  tiles[k] = tiles[k] or setmetatable({}, { __index = Tile })
  return tiles[k]
end }
local sent = {}
local e = { range = range, tilePx = 64, spriteSize = 32, send = function(m) sent[#sent + 1] = m end }
local here = { x = 100, y = 100, z = 7 }
B.tick(here, e)
eq(#sent, 1, 'asks'); eq(B.count(), 0, 'nothing yet')
B.onAnswer({ z = 7, k = { { 6, 6, { 0, 9, 5, 1, 6, 1 } } } })
tiles['101,96,7'] = setmetatable({}, { __index = Tile })
local stain = widget()
tiles['101,96,7'].w = stain
B.tick(here, e)
eq(B.count(), 2, 'a widget per edge tile'); eq(tiles['101,96,7'].w, stain, 'a stain keeps its tile')
local corner = tiles['96,96,7'].w
eq(corner.setBorderWidthTop, 2, 'line up'); eq(corner.setBorderWidthLeft, 2, 'line left'); eq(corner.setBorderWidthRight, 0, 'none right')
eq(corner.setPhantom, true, 'takes no mouse')
tiles['101,96,7']:removeFloorWidget()
B.tick(here, e)
eq(B.count(), 3, 'the stain is gone: the line is drawn')
-- a boss mark takes the tile and gives it back (game_telegraph)
local mark = widget()
tiles['96,96,7']:setFloorWidget(mark)
B.tick(here, e)
eq(tiles['96,96,7'].w, mark, 'the boss mark stays'); eq(corner:isDestroyed(), false, 'the line waits')
mark:destroy()
tiles['96,96,7']:setFloorWidget(corner)
B.tick(here, e)
eq(tiles['96,96,7'].w, corner, 'back')
corner:destroy() -- the engine cleans a tile that leaves the screen
tiles['96,96,7'].w = nil
B.tick(here, e)
eq(tiles['96,96,7'].w ~= nil and tiles['96,96,7'].w ~= corner, true, 'made again')
B.tick({ x = 100, y = 100, z = 6 }, e)
eq(B.count(), 0, 'another floor'); eq(live, 0, 'no widget left'); eq(tiles['96,96,7'].w, nil, 'the tile is free')
B.tick(here, e)
eq(B.count(), 3, 'back on the floor')
B.reset()
eq(live, 0, 'all gone at the end of the game')
Tile = {}
sent = {}
B.tick(here, e)
eq(#sent, 0, 'an engine without floor widgets asks nothing')

print(string.format('pzborder_test: %d checks, %d failures', checks, fails))
if fails > 0 then os.exit(1) end
