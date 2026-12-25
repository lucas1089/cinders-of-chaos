-- Run from the repo root: luajit client/overlay/modules/game_chestaura/chestaura_test.lua (and lua5.3)
-- Covers the pure rules (chestaura_logic.lua): the loop frame and its clip, the picture paths and the files the generator writes
-- (sizes of the strips), the floor and foot boxes, the range square (radius 4, 3, 5 and the passive tree's bonus: which tiles it covers,
-- the one widget that is sized and hosted for it), the visibility rules (party only, same floor, option), the server's message and the diffs;
-- the engine file on fakes: my own floor change.
local dir = arg[0]:match('^(.*)/[^/]*$') or '.'
dofile(dir .. '/chestaura_logic.lua')
local L = ChestAuraLogic

local fails, checks = 0, 0
local function eq(a, b, msg)
  checks = checks + 1
  if a ~= b then
    fails = fails + 1
    print('FAIL ' .. msg .. ': got ' .. tostring(a) .. ', want ' .. tostring(b))
  end
end

-- ---------------------------------------------------------------- the opcode and the option
eq(L.OPCODE, 118, 'opcode 118 (server ChaosOpcodes.templarAura)')
eq(L.optionOn(nil), true, 'option default on'); eq(L.optionOn(true), true, 'option true'); eq(L.optionOn(false), false, 'option false')
eq(L.optionOn('junk'), true, 'option junk is the default'); eq(L.optionOn(0), true, 'option number is the default')

-- ---------------------------------------------------------------- frames
eq(L.CHEST_FRAMES, 12, '12 frames a chest loop'); eq(L.FOOT_FRAMES, 24, '24 frames a foot turn'); eq(L.FOOT_FRAME_MS, 250, '250 ms a foot frame')
eq(L.frameIndex(0, 200, 12), 0, 'frame 0 at the start')
eq(L.frameIndex(199, 200, 12), 0, 'still frame 0 just before 200 ms'); eq(L.frameIndex(200, 200, 12), 1, 'frame 1 at 200 ms')
eq(L.frameIndex(2399, 200, 12), 11, 'the last frame'); eq(L.frameIndex(2400, 200, 12), 0, 'the loop wraps at 2.4 s')
eq(L.frameIndex(250 * 24 * 7 + 250 * 5, 250, 24), 5, 'foot frame after seven turns and five steps')
eq(L.frameIndex(123456789, 200, 12) >= 0 and L.frameIndex(123456789, 200, 12) < 12, true, 'always in range')
eq(L.frameIndex(nil, 200, 12), 0, 'nil time'); eq(L.frameIndex(100, 0, 12), 0, 'no frame length'); eq(L.frameIndex(100, 200, 0), 0, 'no frames')
eq(L.clip(0, 64), '0 0 64 64', 'clip of frame 0'); eq(L.clip(11, 64), '704 0 64 64', 'clip of frame 11 of a 64 px strip')
eq(L.clip(5, 128), '640 0 128 128', 'clip of a coffer frame'); eq(L.clip(23, 64), '1472 0 64 64', 'last foot frame')

-- ---------------------------------------------------------------- which chest, which picture
eq(L.chestOf(38758).art, 'reward_sigil', 'reward chest 38758'); eq(L.chestOf(38758).px, 64, 'one tile chest: 64 px')
eq(L.chestOf(38642).art, 'cursed_smoke', 'cursed chest 38642')
eq(L.chestOf(38657).art, 'coffer_smoke', 'the Sealed Coffer wears the big gold chest 38657')
eq(L.chestOf(38657).px, 128, 'the coffer aura is 128 px'); eq(L.chestOf(38657).big, true, 'the coffer is a 2 x 2 item')
eq(L.chestOf(38758).big, nil, 'the reward chest is one tile')
eq(L.chestOf(48483).art, 'quest_smoke', 'the gilded quest chest of pair 122 wears the gold smoke')
eq(L.chestOf(48484).art, 'event_smoke', 'the rune-bound event chest of pair 122 wears the cyan smoke')
eq(L.chestOf(48484).big, nil, 'the event chest of pair 122 is one tile')
eq(L.chestOf(4073), nil, 'the old coffer look 4073 has no aura'); eq(L.chestOf(19250), nil, 'the stock reward chest has none'); eq(L.chestOf(nil), nil, 'nil id')
eq(L.chestPath('reward_sigil'), '/modules/game_chestaura/images/chest/reward_sigil.png', 'chest path')
eq(L.footPath(1), '/modules/game_chestaura/images/foot/templar_sigil.png', 'foot path templar')
eq(L.footPath(2), '/modules/game_chestaura/images/foot/inquisitor_sigil.png', 'foot path inquisitor')
eq(L.footPath(3), '/modules/game_chestaura/images/foot/sentinel_sigil.png', 'foot path sentinel'); eq(L.footPath(4), nil, 'no fourth line'); eq(L.footPath(0), nil, 'no line 0')
eq(L.framePath(3), '/modules/game_chestaura/images/frame/sentinel.png', 'frame path')

-- the pictures the generator wrote: every strip is the size the logic assumes (PNG header: width at bytes 17-20, height at 21-24)
local function pngSize(path)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local h = f:read(24)
  f:close()
  if not h or #h < 24 or h:sub(2, 4) ~= 'PNG' then return nil end
  local function u32(s) local a, b, c, d = s:byte(1, 4); return ((a * 256 + b) * 256 + c) * 256 + d end
  return u32(h:sub(17, 20)), u32(h:sub(21, 24))
end
local function check_strip(path, frames, px, what)
  local w, h = pngSize(dir .. path:gsub('^/modules/game_chestaura', ''))
  eq(w, frames * px, what .. ': strip width'); eq(h, px, what .. ': strip height')
end
for id, def in pairs(L.CHESTS) do check_strip(L.chestPath(def.art), L.CHEST_FRAMES, def.px, 'chest ' .. id) end
for id, def in pairs(L.PICKUPS) do check_strip(L.artPath(def), L.CHEST_FRAMES, def.px, 'pickup ' .. id) end

-- ---------------------------------------------------------------- pickups and the two other cursed chest looks (O456)
eq(L.chestOf(44396).art, 'portal_glow', 'the Ember portal glows'); eq(L.chestOf(44397).art, 'globe_health', 'the health globe glows')
eq(L.chestOf(44398).art, 'globe_mana', 'the mana globe glows'); eq(L.chestOf(6068).art, 'bag_glint', 'the old loot bag glints'); eq(L.chestOf(19202).art, 'bag_glint', 'the loot bag (a plain pouch since O565) glints')
for _, id in ipairs({ 44396, 44397, 44398, 6068, 19202 }) do
  eq(L.chestOf(id).pickup, true, 'pickup ' .. id .. ' counts against the cap'); eq(L.chestOf(id).px, 64, 'pickup ' .. id .. ' is a 64 px strip')
  eq(L.chestOf(id).big, nil, 'pickup ' .. id .. ' is one tile')
  eq(L.CHESTS[id], nil, 'pickup ' .. id .. ' is no chest')
end
eq(L.chestOf(38758).pickup, nil, 'a chest is no pickup (no cap)')
eq(L.artPath(L.chestOf(44397)), '/modules/game_chestaura/images/pickup/globe_health.png', 'pickup strip path')
eq(L.artPath(L.chestOf(38758)), '/modules/game_chestaura/images/chest/reward_sigil.png', 'chest strip path')
eq(L.pickupPath('bag_glint'), '/modules/game_chestaura/images/pickup/bag_glint.png', 'pickup path')
-- the other two looks of the cursed chest: the same smoke, 2 x 2 items, centred on the corner like the coffer
for _, id in ipairs({ 38643, 38644 }) do
  eq(L.chestOf(id).art, 'cursed_smoke', 'cursed chest look ' .. id); eq(L.chestOf(id).big, true, id .. ' is a 2 x 2 item'); eq(L.chestOf(id).px, 64, id .. ' strip 64 px')
  local csize, cml, cmt = L.chestBox(L.chestOf(id), 32)
  eq(csize, 64, id .. ' widget 64 (its 2 x 2 footprint)'); eq(cml, -32, id .. ' centred on the corner of its tile'); eq(cmt, -32, id .. ' same vertically')
end
local psize, pml, pmt = L.chestBox(L.chestOf(6068), 32)
eq(psize, 64, 'bag widget 64'); eq(pml, -16, 'bag centred on its tile'); eq(pmt, -16, 'same vertically')
-- the cap: the nearest PICKUP_CAP win, ties by key, nothing flickers
eq(L.PICKUP_CAP, 24, 'cap of 24 pickup widgets')
local crowd = {}
for i = 1, 40 do crowd[#crowd + 1] = { key = 'k' .. string.format('%02d', i), dist = (i % 8) + 1 } end
local want = L.nearest(crowd, 24)
local n = 0
for _ in pairs(want) do n = n + 1 end
eq(n, 24, '40 bags in view: 24 glow')
local worst, bestOut = 0, 99
for _, e in ipairs(crowd) do
  if want[e.key] then worst = math.max(worst, e.dist) else bestOut = math.min(bestOut, e.dist) end
end
eq(worst <= bestOut, true, 'every bag that glows is at least as near as every bag that does not')
local again = L.nearest(crowd, 24)
local same = true
for _, e in ipairs(crowd) do if (want[e.key] == true) ~= (again[e.key] == true) then same = false end end
eq(same, true, 'the same crowd gives the same choice')
local few = L.nearest({ { key = 'a', dist = 3 }, { key = 'b', dist = 1 } }, 24)
eq(few.a and few.b, true, 'under the cap everything glows'); eq(next(L.nearest({}, 24)), nil, 'nothing in view: nothing'); eq(next(L.nearest({ { key = 'a', dist = 1 } }, 0)), nil, 'cap 0: nothing')
eq(L.distance({ x = 10, y = 10, z = 7 }, { x = 13, y = 8, z = 7 }), 3, 'Chebyshev distance'); eq(L.distance({ x = 1, y = 1, z = 7 }, { x = 1, y = 1, z = 6 }), nil, 'another floor')
for line = 1, #L.LINES do
  check_strip(L.footPath(line), L.FOOT_FRAMES, L.FOOT_PX, 'foot ' .. L.LINES[line])
  check_strip(L.framePath(line), 1, L.FRAME_PX, 'frame ' .. L.LINES[line])
end

-- ---------------------------------------------------------------- sizes (sprite pixels)
local size, ml, mt = L.floorBox(32, 2, 0)
eq(size, 64, 'a 64 px picture is two tiles'); eq(ml, -16, 'centred on the tile: margin half a tile back'); eq(mt, -16, 'same vertically')
size, ml, mt = L.chestBox(L.chestOf(38758), 32)
eq(size, 64, 'reward chest widget 64'); eq(ml, -16, 'reward chest centred on its tile')
size, ml, mt = L.chestBox(L.chestOf(38657), 32)
eq(size, 128, 'coffer widget 128 (four tiles)'); eq(ml, -32, 'coffer centred on the corner of its tile: the middle of the 2 x 2 footprint'); eq(mt, -32, 'same vertically')
size, ml, mt = L.chestBox(L.chestOf(38657), 64)
eq(size, 256, 'a 64 px sprite size doubles it'); eq(ml, -64, 'and the margin')
eq(L.FRAME_PX, 3 * L.FRAME_BORDER, 'the frame picture is 3 tiles across with a one tile border')
local fsize, fdy = L.footBox(32)
eq(fsize, 64, 'foot picture 64 map px'); eq(fdy, 12, 'the ring goes 12 px down to the feet')
fsize, fdy = L.footBox(64)
eq(fsize, 128, 'foot picture at 64 px sprites'); eq(fdy, 24, 'and the offset')

-- the range frame is one widget of (2r + 1) tiles; on the Templar's own tile it is centred like any floor widget
size, ml, mt = L.frameBox(32, 4, 0, 0)
eq(size, 9 * 32, 'radius 4: nine tiles across'); eq(ml, -16, 'hosted on the Templar tile: centred'); eq(mt, -16, 'centred vertically')
size = L.frameBox(32, 3, 0, 0); eq(size, 7 * 32, 'radius 3 (Inquisitor): seven tiles')
size = L.frameBox(32, 5, 0, 0); eq(size, 11 * 32, 'radius 5 (Sentinel): eleven tiles')
size = L.frameBox(32, 6, 0, 0); eq(size, 13 * 32, 'radius 6 (Sentinel with Bastion): thirteen tiles')
-- hosted one tile west and two north of the Templar: the margins move the centre by (1, 2) tiles
size, ml, mt = L.frameBox(32, 4, 1, 2)
eq(ml, 16, 'the Templar is one tile east of the host'); eq(mt, 48, 'and two tiles south of it')
size, ml, mt = L.frameBox(32, 4, -1, 0)
eq(ml, -48, 'the Templar is one tile west of the host'); eq(mt, -16, 'same row')
size, ml, mt = L.frameBox(64, 4, 0, 0)
eq(size, 9 * 64, 'at 64 px sprites'); eq(ml, -32, 'and the margin')

-- O506: the boxes are in map pixels, so the picture covers the tiles it is meant to at any zoom. The engine draws floor widgets
-- (base patch 0078, drawFloor) and creature widgets (Creature::draw) inside the map picture and scales that by tile / sprite,
-- so a widget of `size` map pixels is size * tile / 32 on the screen. Two zooms of a 1920 x 1080 map panel, 15 x 11 tiles
-- (98.18 px a tile) and 31 x 23 tiles (46.96 px a tile); the screen size in tiles must not move.
local function tiles_on_screen(sizeMap, tilePx) return sizeMap * tilePx / 32 / tilePx end
for _, tilePx in ipairs({ 1080 / 11, 1080 / 23 }) do
  local at = string.format(' at %.2f px tiles', tilePx)
  local sz, bx = L.chestBox(L.chestOf(38758), 32)
  eq(tiles_on_screen(sz, tilePx), 2, 'reward chest aura: two tiles' .. at); eq(bx + 32, 16, 'reward chest centre on its tile' .. at)
  sz = L.chestBox(L.chestOf(38657), 32)
  eq(tiles_on_screen(sz, tilePx), 4, 'coffer aura: four tiles' .. at)
  sz = L.chestBox(L.chestOf(6068), 32)
  eq(tiles_on_screen(sz, tilePx), 2, 'loot bag glint: two tiles' .. at)
  sz = L.frameBox(32, 4, 0, 0)
  eq(tiles_on_screen(sz, tilePx), 9, 'range frame, radius 4: nine tiles' .. at)
  sz = L.footBox(32)
  eq(tiles_on_screen(sz, tilePx), 2, 'foot picture: two tiles' .. at)
  sz = L.cursedBox(32, 1)
  eq(tiles_on_screen(sz, tilePx), 2, 'cursed smoke under a one tile creature: two tiles' .. at)
end

-- ---------------------------------------------------------------- the range square
local origin = { x = 1000, y = 2000, z = 7 }
for _, r in ipairs({ 3, 4, 5, 6 }) do
  local b = L.squareBounds(origin, r)
  eq(b.x1 - b.x0 + 1, 2 * r + 1, 'radius ' .. r .. ': (2r + 1) tiles wide'); eq(b.y1 - b.y0 + 1, 2 * r + 1, 'and tall')
  eq(b.x0, 1000 - r, 'west edge'); eq(b.y1, 2000 + r, 'south edge'); eq(b.z, 7, 'floor')
  eq(L.squareSize(r), (2 * r + 1) * (2 * r + 1), 'tiles covered')
end
eq(L.squareSize(4), 81, 'the Templar covers 9 x 9 tiles'); eq(L.squareSize(3), 49, 'the Inquisitor 7 x 7'); eq(L.squareSize(5), 121, 'the Sentinel 11 x 11')
-- a tile is inside when its Chebyshev distance is at most r (the server's M.distance), on the same floor
eq(L.inSquare({ x = 1004, y = 2004, z = 7 }, origin, 4), true, 'the corner is covered'); eq(L.inSquare({ x = 1005, y = 2000, z = 7 }, origin, 4), false, 'one past the edge')
eq(L.inSquare({ x = 996, y = 1996, z = 7 }, origin, 4), true, 'the other corner'); eq(L.inSquare({ x = 1000, y = 2005, z = 7 }, origin, 4), false, 'one past south')
eq(L.inSquare({ x = 1000, y = 2000, z = 7 }, origin, 4), true, 'the Templar itself'); eq(L.inSquare({ x = 1002, y = 2000, z = 6 }, origin, 4), false, 'another floor')
eq(L.inSquare(nil, origin, 4), false, 'nil tile')
local covered = 0
for dy = -8, 8 do
  for dx = -8, 8 do
    if L.inSquare({ x = 1000 + dx, y = 2000 + dy, z = 7 }, origin, 4) then covered = covered + 1 end
  end
end
eq(covered, 81, 'counting the tiles gives 81')
eq(L.keyPos('997,1997,7').x, 997, 'keyPos x'); eq(L.keyPos('nonsense'), nil, 'keyPos junk'); eq(L.keyPos(L.tileKey({ x = -1, y = 5, z = 0 })).x, -1, 'keyPos negative')

-- the host of the frame: the Templar's own tile when it is free, else the nearest free tile (rings of growing distance)
local taken = {}
local function free(p) return not taken[p.x .. ',' .. p.y] end
local host = L.pickHost(origin, free)
eq(host.x, 1000, 'the Templar tile hosts when free'); eq(host.y, 2000, 'same row'); eq(host.z, 7, 'same floor')
taken['1000,2000'] = true
host = L.pickHost(origin, free)
eq(host.x, 999, 'the next candidate is the north west neighbour'); eq(host.y, 1999, 'ring 1 starts at the top left')
for dy = -1, 1 do for dx = -1, 1 do taken[(1000 + dx) .. ',' .. (2000 + dy)] = true end end
host = L.pickHost(origin, free)
eq(math.max(math.abs(host.x - 1000), math.abs(host.y - 2000)), 2, 'all of ring 1 taken: a tile of ring 2')
for dy = -2, 2 do for dx = -2, 2 do taken[(1000 + dx) .. ',' .. (2000 + dy)] = true end end
eq(L.pickHost(origin, free), nil, 'nothing free within reach: no frame')
eq(L.pickHost(origin, free, 3) ~= nil, true, 'a longer reach finds one')
eq(L.hostNear({ x = 1002, y = 1998, z = 7 }, origin), true, 'a host two tiles away still serves'); eq(L.hostNear({ x = 1003, y = 2000, z = 7 }, origin), false, 'three away: look for a new one')
eq(L.hostNear({ x = 1000, y = 2000, z = 6 }, origin), false, 'another floor')

-- ---------------------------------------------------------------- what is visible
local me = { x = 100, y = 100, z = 7 }
eq(L.onScreen({ x = 107, y = 105, z = 7 }, me, 15, 11), true, 'the edge of a 15 x 11 view')
eq(L.onScreen({ x = 108, y = 100, z = 7 }, me, 15, 11, 0), false, 'a host takes margin 0: a tile past the edge is not drawn')
eq(L.onScreen({ x = 108, y = 100, z = 7 }, me, 15, 11), true, 'one tile past it (the margin)')
eq(L.onScreen({ x = 109, y = 100, z = 7 }, me, 15, 11), false, 'two tiles past'); eq(L.onScreen({ x = 100, y = 107, z = 7 }, me, 15, 11), false, 'too far south')
eq(L.onScreen({ x = 100, y = 100, z = 6 }, me, 15, 11), false, 'another floor'); eq(L.onScreen(nil, me, 15, 11), false, 'nil position')
eq(L.onScreen({ x = 100, y = 100, z = 7 }, me, 0, 0), false, 'no visible dimension')

local entry = { id = 5, line = 1, radius = 4, party = true }
eq(L.showSigil(true, entry, true), true, 'a Templar in view has its sigil')
eq(L.showSigil(true, { id = 6, line = 1, radius = 4, party = false }, true), true, 'the sigil needs no party')
eq(L.showSigil(false, entry, true), false, 'option off: no sigil'); eq(L.showSigil(true, entry, false), false, 'creature not in view: no sigil')
eq(L.showSigil(true, nil, true), false, 'the server did not name it: no sigil'); eq(L.showSigil(true, { id = 7, line = 9, radius = 4, party = true }, true), false, 'unknown line')
eq(L.showFrame(true, entry, me, me), true, 'a Templar in a party: the frame (the Templar and its members get party = true)')
eq(L.showFrame(true, { id = 6, line = 1, radius = 4, party = false }, me, me), false, 'solo or not in its party: no frame')
eq(L.showFrame(false, entry, me, me), false, 'option off: no frame')
eq(L.showFrame(true, entry, { x = 100, y = 100, z = 6 }, me), false, 'the Templar is on another floor: no frame')
eq(L.showFrame(true, entry, nil, me), false, 'no Templar position'); eq(L.showFrame(true, nil, me, me), false, 'no entry')
eq(L.showFrame(true, { id = 6, line = 1, radius = 0, party = true }, me, me), false, 'no radius: no frame')

-- ---------------------------------------------------------------- the server's list
local ok = L.parseSync({ action = 'sync', data = { t = { { i = 11, l = 1, r = 4, p = 1 }, { i = 12, l = 3, r = 6, p = 0 } } } })
eq(ok[11].line, 1, 'line'); eq(ok[11].radius, 4, 'radius'); eq(ok[11].party, true, 'party flag 1'); eq(ok[12].party, false, 'party flag 0'); eq(ok[12].radius, 6, 'bonus radius')
eq(L.parseSync({ action = 'other' }), nil, 'not a sync'); eq(L.parseSync(nil), nil, 'nil'); eq(L.parseSync('x'), nil, 'a string')
local e = L.parseSync({ action = 'sync', data = { t = {} } })
eq(next(e), nil, 'an empty list clears'); e = L.parseSync({ action = 'sync' })
eq(next(e), nil, 'no data is an empty list')
e = L.parseSync({ action = 'sync', data = { t = { { i = 0, l = 1, r = 4, p = 1 }, { i = 5, l = 4, r = 4, p = 1 }, { i = 6, l = 1, r = 0, p = 1 },
  { i = 'x', l = 1, r = 4 }, 'junk', { i = 7, l = 2, r = 99, p = true } } } })
eq(e[0], nil, 'creature id 0 dropped'); eq(e[5], nil, 'line 4 dropped'); eq(e[6], nil, 'radius 0 dropped'); eq(e[7].radius, L.MAX_RADIUS, 'a huge radius is capped')
eq(e[7].party, true, 'a boolean flag is accepted')
local rows = {}
for i = 1, 100 do rows[i] = { i = i, l = 1, r = 4, p = 0 } end
local n = 0
for _ in pairs(L.parseSync({ action = 'sync', data = { t = rows } })) do n = n + 1 end
eq(n, L.MAX_ROWS, 'at most ' .. L.MAX_ROWS .. ' rows')

local a = L.parseSync({ action = 'sync', data = { t = { { i = 1, l = 1, r = 4, p = 0 }, { i = 2, l = 2, r = 3, p = 1 } } } })
local b = L.parseSync({ action = 'sync', data = { t = { { i = 2, l = 2, r = 3, p = 0 }, { i = 3, l = 3, r = 5, p = 1 } } } })
local sd = L.syncDiff(a, b)
eq(table.concat(sd.added, ','), '3', 'added'); eq(table.concat(sd.removed, ','), '1', 'removed'); eq(table.concat(sd.changed, ','), '2', 'the party flag changed')
sd = L.syncDiff(a, a)
eq(#sd.added + #sd.removed + #sd.changed, 0, 'no change'); eq(#L.syncDiff(nil, a).added, 2, 'from nothing')

-- ---------------------------------------------------------------- cursed chest monsters (O341)
local cs = L.parseCursed({ action = 'cursed', data = { c = { 5, 9, 9, 0, 'x', -3, '12' } } })
eq(cs[5], true, 'cursed id 5'); eq(cs[9], true, 'cursed id 9'); eq(cs[12], true, 'a numeric string id is taken')
eq(cs[0], nil, 'id 0 dropped'); eq(cs[-3], nil, 'a negative id dropped')
local cn = 0
for _ in pairs(cs) do cn = cn + 1 end
eq(cn, 3, 'duplicates and junk dropped')
eq(next(L.parseCursed({ action = 'cursed', data = { c = {} } })), nil, 'an empty cursed list clears')
eq(next(L.parseCursed({ action = 'cursed' })), nil, 'no data is an empty cursed list')
eq(L.parseCursed({ action = 'sync', data = { t = {} } }), nil, 'a Templar sync is not a cursed list')
eq(L.parseCursed(nil), nil, 'nil'); eq(L.parseCursed('x'), nil, 'a string')
local many = {}
for i = 1, 200 do many[i] = i end
cn = 0
for _ in pairs(L.parseCursed({ action = 'cursed', data = { c = many } })) do cn = cn + 1 end
eq(cn, L.CURSED_MAX, 'at most ' .. L.CURSED_MAX .. ' ids')
eq(L.parseSync({ action = 'cursed', data = { c = { 1 } } }), nil, 'the Templar parser ignores a cursed message')
eq(L.cursedTiles(32), 1, 'a 32 px outfit is one tile'); eq(L.cursedTiles(33), 2, '33 px is two tiles'); eq(L.cursedTiles(64), 2, '64 px is two tiles')
eq(L.cursedTiles(nil), 1, 'unknown size: one tile'); eq(L.cursedTiles(0), 1, 'zero size: one tile'); eq(L.cursedTiles(900), L.CURSED_MAX_TILES, 'capped')
local csz, cml, cmt = L.cursedBox(32, 1)
eq(csz, 64, 'smoke under a 1x1 monster is 64 px'); eq(cml, 0, 'no left shift for 1x1'); eq(cmt, L.FOOT_DY, 'feet offset for 1x1')
local fsz, fdy = L.footBox(32)
eq(csz, fsz, 'the same size as the Templar foot picture'); eq(cmt, fdy, 'and the same feet margin')
csz, cml, cmt = L.cursedBox(32, 2)
eq(csz, 128, 'a 2x2 monster: 128 px'); eq(cml, -16, '2x2 pulled half a tile up and left'); eq(cmt, L.FOOT_DY - 16, '2x2 top margin')
eq(L.cursedBox(32, 9), L.cursedBox(32, L.CURSED_MAX_TILES), 'tiles are capped in the box')
eq(L.chestPath(L.CURSED_ART), '/modules/game_chestaura/images/chest/cursed_smoke.png', 'the same picture as the cursed chest')
eq(L.CHESTS[38642].art, L.CURSED_ART, 'the cursed chest uses that art')
eq(L.showCursed(true, 5, cs, true), true, 'shown for a named visible creature')
eq(L.showCursed(false, 5, cs, true), false, 'not with the option off')
eq(L.showCursed(true, 6, cs, true), false, 'not for an unnamed creature')
eq(L.showCursed(true, 5, cs, false), false, 'not for a creature out of view')
eq(L.showCursed(true, 5, nil, true), false, 'not without a list')

-- ---------------------------------------------------------------- Pyre Oath ring and burn (O518)
check_strip(L.pyreRingPath(), L.PYRE_RING_FRAMES, L.PYRE_RING_PX, 'pyre ring')
check_strip(L.burnPath(), L.BURN_FRAMES, L.BURN_PX, 'pyre burn')
eq(L.pyreRingPath(), '/modules/game_chestaura/images/pyre/ring.png', 'ring path')
eq(L.burnPath(), '/modules/game_chestaura/images/pyre/burn.png', 'burn path')
eq(L.PYRE_RING_FRAMES * L.PYRE_RING_FRAME_MS, 996, 'one ring loop is about a second (the ash and sparks loop once a second)')
eq(L.BURN_FRAMES * L.BURN_FRAME_MS, 1000, 'one burn is one 1 s tick')
-- the messages
local pm = L.parsePyre({ action = 'pyre', data = { p = { { i = 7, r = 2 }, { i = 9, r = 99 }, { i = 0, r = 2 }, { i = 8 }, 'x', { i = 10, r = 0.5 } } } })
eq(pm[7].radius, 2, 'radius from the message'); eq(pm[9].radius, L.PYRE_MAX_RADIUS, 'radius capped'); eq(pm[0], nil, 'creature id 0 skipped')
eq(pm[8], nil, 'no radius: skipped'); eq(pm[10], nil, 'radius under 1: skipped')
local pc = 0
for _ in pairs(pm) do pc = pc + 1 end
eq(pc, 2, 'two valid rows')
eq(next(L.parsePyre({ action = 'pyre', data = { p = {} } })), nil, 'an empty list clears')
eq(next(L.parsePyre({ action = 'pyre' })), nil, 'no data: empty')
eq(L.parsePyre({ action = 'sync', data = { t = {} } }), nil, 'a Templar sync is not a pyre list'); eq(L.parsePyre(nil), nil, 'nil')
eq(L.parsePyre({ action = 'cursed', data = { c = { 1 } } }), nil, 'a cursed list is not a pyre list')
eq(L.parseSync({ action = 'pyre', data = { p = { { i = 7, r = 2 } } } }), nil, 'the Templar parser ignores a pyre message')
eq(L.parseCursed({ action = 'burn', data = { b = { 1 } } }), nil, 'the cursed parser ignores a burn message')
local manyRows = {}
for i = 1, 100 do manyRows[i] = { i = i, r = 2 } end
pc = 0
for _ in pairs(L.parsePyre({ action = 'pyre', data = { p = manyRows } })) do pc = pc + 1 end
eq(pc, L.PYRE_MAX_ROWS, 'at most ' .. L.PYRE_MAX_ROWS .. ' rings')
local bm = L.parseBurn({ action = 'burn', data = { b = { 4, 5, 4, 'x', -1, 6 } } })
eq(bm[4] and bm[5] and bm[6], true, 'burn ids'); eq(bm[-1], nil, 'a negative id skipped')
eq(L.parseBurn({ action = 'pyre', data = { p = {} } }), nil, 'a pyre message is not a burn'); eq(L.parseBurn(nil), nil, 'nil burn')
local bigBurn = {}
for i = 1, 200 do bigBurn[i] = i end
pc = 0
for _ in pairs(L.parseBurn({ action = 'burn', data = { b = bigBurn } })) do pc = pc + 1 end
eq(pc, L.BURN_MAX, 'at most ' .. L.BURN_MAX .. ' burn ids')
-- the ring is drawn at the radius the server sends: the picture's circle is 64 px of 160, so radius 2 is the picture as it is
local psz, pdy = L.pyreBox(32, 2)
eq(psz, 160, 'radius 2: the 160 px picture at 1x'); eq(pdy, L.FOOT_DY, 'centred on the feet')
eq((L.pyreBox(32, 4)), 320, 'radius 4 (the keystone changed): the picture twice as big, the circle still at the reach')
eq((L.pyreBox(32, 1)), 80, 'radius 1: half'); eq((L.pyreBox(64, 2)), 320, 'twice the sprite size: twice the pixels')
eq((L.pyreBox(32, nil)), 160, 'no radius: the default'); eq((L.pyreBox(32, 99)), math.floor(160 * L.PYRE_MAX_RADIUS / 2), 'radius capped')
eq(L.PYRE_RING_PX / 2 > L.PYRE_REACH_SQM * L.SPRITE, true, 'the picture is wider than the circle')
eq(L.showPyre(true, pm[7], true), true, 'ring shown for a named visible creature'); eq(L.showPyre(false, pm[7], true), false, 'not with the option off')
eq(L.showPyre(true, nil, true), false, 'not for an unnamed creature'); eq(L.showPyre(true, pm[7], false), false, 'not for a creature out of view')
-- the burn box
local bs, bml, bmt = L.burnBox(32, 1)
eq(bs, 64, 'burn on a 1x1 monster is 64 px'); eq(bml, 0, 'no left shift'); eq(bmt, L.BURN_DY, 'centre a little above the tile centre')
bs, bml, bmt = L.burnBox(32, 2)
eq(bs, 128, '2x2 monster: 128 px'); eq(bml, -16, 'pulled up and left'); eq(bmt, L.BURN_DY - 16, '2x2 top margin')
eq(L.burnBox(32, 9), L.burnBox(32, L.CURSED_MAX_TILES), 'capped')
-- the burn's frames: one per 125 ms, the last held, then off
eq(L.burnFrame(0), 0, 'frame 0 at the tick'); eq(L.burnFrame(124), 0, 'still 0'); eq(L.burnFrame(125), 1, 'frame 1 at 125 ms')
eq(L.burnFrame(999), 7, 'the last frame at 999 ms'); eq(L.burnFrame(1100), 7, 'held when the next tick is late')
eq(L.burnFrame(L.BURN_HOLD_MS), nil, 'taken off after the hold'); eq(L.burnFrame(-50), 0, 'a clock step back: frame 0'); eq(L.burnFrame(nil), 0, 'nil: frame 0')
local burning = {}
local added = L.burnBegin(burning, { [3] = true, [1] = true }, 1000)
eq(table.concat(added, ','), '1,3', 'both are new, sorted'); eq(burning[1], 1000, 'begun at the tick'); eq(burning[3], 1000, 'begun at the tick (3)')
added = L.burnBegin(burning, { [3] = true, [8] = true }, 2000)
eq(table.concat(added, ','), '8', 'only the new one is added'); eq(burning[3], 2000, 'a burning monster begins again at the next tick'); eq(burning[1], 1000, 'one not named keeps its start')
eq(table.concat(L.burnExpire(burning, 2300), ','), '1', 'the one not struck again is over'); eq(burning[1], nil, 'and removed')
eq(table.concat(L.burnExpire(burning, 2400), ','), '', 'the others burn on')
eq(table.concat(L.burnExpire(burning, 4000), ','), '3,8', 'later both are over'); eq(next(burning), nil, 'empty')
local crowd = {}
for i = 1, L.BURN_MAX + 10 do crowd[i] = true end
local cb = {}
eq(#L.burnBegin(cb, crowd, 5), L.BURN_MAX, 'a crowd is capped at ' .. L.BURN_MAX)
eq(L.burnBegin(cb, { [999] = true }, 6)[1], nil, 'no room for one more'); eq(L.burnBegin(cb, { [1] = true }, 7)[1], nil, 'a burning one only restarts'); eq(cb[1], 7, 'restarted')

-- O1032: the chest presence messages of opcode 118 go to game_chestshow
eq(L.isChestShow({ action = 'chests', data = { c = {} } }), true, 'chests is a chest presence message')
eq(L.isChestShow({ action = 'chestopen', data = {} }), true, 'chestopen too')
eq(L.isChestShow({ action = 'cursed', data = {} }), false, 'cursed stays here')
eq(L.isChestShow(nil), false, 'nil')

-- ---------------------------------------------------------------- the engine file: my own moves
-- Class tables as the engine makes them: LocalPlayer reads Creature, and a handler another module put on LocalPlayer first
-- hides the one of Creature. A floor change finds the chests of the new floor at once, not at the next check.
do
  local function connect(obj, t)
    for name, fn in pairs(t) do
      if not obj[name] then
        obj[name] = fn
      else
        if type(obj[name]) == 'function' then obj[name] = { obj[name] } end
        table.insert(obj[name], fn)
      end
    end
  end
  local function disconnect(obj, t)
    for name, fn in pairs(t) do
      if obj[name] == fn then
        obj[name] = nil
      elseif type(obj[name]) == 'table' then
        for i, f in ipairs(obj[name]) do
          if f == fn then table.remove(obj[name], i) break end
        end
        if #obj[name] == 1 then obj[name] = obj[name][1] end
      end
    end
  end
  local function fire(obj, name, ...)
    local slot = obj[name]
    if type(slot) == 'function' then return slot(obj, ...) end
    for _, fn in ipairs(slot or {}) do fn(obj, ...) end
  end
  local creatureClass = {}
  local playerClass = setmetatable({}, { __index = creatureClass })
  local function other() end
  connect(playerClass, { onPositionChange = other })

  local me = setmetatable({ pos = { x = 100, y = 100, z = 7 } }, { __index = playerClass })
  function me.getId() return 5 end
  function me.getPosition(self) return self.pos end
  local function widget()
    local w = { dead = false }
    return setmetatable(w, { __index = function(_, k)
      if k == 'isDestroyed' then return function() return w.dead end end
      if k == 'destroy' then return function() w.dead = true end end
      return function() end
    end })
  end
  local tiles = {}
  local function chestTile(x, y, z)
    local t = { pos = { x = x, y = y, z = z } }
    function t.getPosition() return t.pos end
    function t.getItems() return { { getId = function() return 38758 end } } end
    function t.getFloorWidget() return t.widget end
    function t.setFloorWidget(_, w) t.widget = w end
    function t.removeFloorWidget() t.widget.dead = true t.widget = nil end
    tiles[L.tileKey(t.pos)] = t
    return t
  end
  local warned = {}
  local env = setmetatable({
    ChestAuraLogic = L, Creature = creatureClass, LocalPlayer = playerClass, Tile = { setFloorWidget = function() end },
    connect = connect, disconnect = disconnect, modules = {},
    cycleEvent = function() return {} end, removeEvent = function() end,
    g_clock = { millis = function() return 0 end }, g_logger = { warning = function(m) warned[#warned + 1] = m end },
    g_ui = { createWidget = widget },
    g_map = { getTile = function(p) return tiles[L.tileKey(p)] end, getCreatureById = function() return nil end },
    g_game = { isOnline = function() return true end, getLocalPlayer = function() return me end,
      enableTileThingLuaCallback = function() end, isTileThingLuaCallbackEnabled = function() return true end },
    ProtocolGame = { registerExtendedJSONOpcode = function() end, unregisterExtendedJSONOpcode = function() end },
  }, { __index = _G })
  local chunk
  if setfenv then
    chunk = assert(loadfile(dir .. '/chestaura.lua'))
    setfenv(chunk, env)
  else
    chunk = assert(loadfile(dir .. '/chestaura.lua', 't', env))
  end
  chunk()
  local here, below = chestTile(101, 100, 7), chestTile(102, 100, 8)
  env.init()
  eq(here.widget ~= nil, true, 'the chest in view has its aura at the start')
  local from = me.pos
  me.pos = { x = 101, y = 101, z = 8 }
  fire(me, 'onPositionChange', me.pos, from)
  eq(below.widget ~= nil, true, 'my floor change: the chest of the new floor has its aura at once')
  eq(here.widget, nil, 'and the one of the old floor is gone')
  eq(table.concat(warned, ' '), '', 'no error on the way')
  env.terminate()
  eq(playerClass.onPositionChange, other, 'terminate leaves the other handler alone')
  eq(rawget(creatureClass, 'onPositionChange'), nil, 'and nothing on Creature')
end

if fails > 0 then
  print(string.format('chestaura_test: %d of %d checks failed', fails, checks))
  os.exit(1)
end
print(string.format('chestaura_test: all %d checks passed', checks))
