-- ChaosSpellPreviewCore: the pure rules of the spell preview of the Spellbook (O890; engine spellpreview.lua; data
-- spellpreview_data.lua from client/tools/gen_spell_previews.py; test spellpreview_core_test.lua; client/MANIFEST.md
-- "Spell previews (O890)"). No engine calls.
--
-- The stage: a few floor tiles, the caster on tile (0, 0), the target `d` tiles east (the distance the spell script was run
-- with), and the spell's steps: an effect on a tile, a projectile between two tiles, the area effect on every hit tile of the
-- spell's area (the matrix the server sends with the Spellbook, centred on the caster or the target, a "front" area turned
-- from north to east, the way the caster faced in the run). Each step starts at its delay; an effect lasts its phases x
-- FRAME_MS, a projectile flies FLIGHT_MS x sqrt(tiles) (the engine's missile time). The loop pauses PAUSE_MS and starts again.
-- A thing is drawn as the map draws it: its bottom-right tile on the tile, its other tiles up and to the left, moved by its
-- displacement.

ChaosSpellPreviewCore = ChaosSpellPreviewCore or {}
local P = ChaosSpellPreviewCore

P.FRAME_MS = 100   -- one phase of an effect (docs/SPRITE_STYLE.md: 100 ms phases)
P.FLIGHT_MS = 150  -- a projectile: this x the square root of its length in tiles (Missile::setPath)
P.PAUSE_MS = 600   -- the stage rests between two loops
P.MIN_TILE, P.MAX_TILE = 10, 32
P.MAX_ITEMS = 160  -- an area of 121 tiles and its steps at most

local function num(v, d)
  v = tonumber(v)
  if not v or v ~= v then return d or 0 end
  return v
end

-- the steps of a spell id from the data table (nil: no preview); dist: the target's tiles east
function P.stepsOf(data, id)
  local spells = type(data) == 'table' and data.spells or nil
  local s = spells and spells[tonumber(id) or -1]
  if type(s) ~= 'table' or type(s.s) ~= 'table' or #s.s == 0 then return nil end
  return s.s, math.max(0, math.floor(num(s.d, data.dist or 3)))
end

-- the hit tiles of the spell's area from the caster: area (rows of 0 / 1 / 2 / 3: 1 hit, 2 centre, 3 centre and hit),
-- center ('caster' | 'target'), target ('area' | 'front' | ...), dist. A front area faces north in the matrix: turned to east.
function P.areaTiles(spell, dist)
  local area = type(spell) == 'table' and spell.area
  local out = {}
  if type(area) ~= 'table' or #area == 0 then return out end
  local cr, cc
  for r, row in ipairs(area) do
    for c, v in ipairs(type(row) == 'table' and row or {}) do
      v = num(v)
      if v == 2 or v == 3 then cr, cc = r, c end
    end
  end
  if not cr then
    cr = math.floor((#area + 1) / 2)
    cc = math.floor(((type(area[cr]) == 'table' and #area[cr] or 1) + 1) / 2)
  end
  local ox = (spell.center == 'target') and (dist or 0) or 0
  local front = spell.target == 'front'
  for r, row in ipairs(area) do
    for c, v in ipairs(type(row) == 'table' and row or {}) do
      v = num(v)
      if v == 1 or v == 3 then
        local dx, dy = c - cc, r - cr
        if front then dx, dy = -dy, dx end
        out[#out + 1] = { x = ox + dx, y = dy }
      end
    end
  end
  return out
end

-- does the stage show a target creature: a spell that reaches out (a projectile, or a step on a tile away from the caster
-- when the spell needs a target or its area is centred on it)
function P.hasTarget(spell, steps)
  if type(spell) == 'table' and (spell.needTarget == true or spell.target == 'single' or spell.center == 'target') then
    return true
  end
  for _, st in ipairs(steps or {}) do
    if st[1] == 'm' then return true end
  end
  return false
end

-- the length of a projectile's flight
function P.flightMs(fx, fy, tx, ty)
  local d = math.sqrt((tx - fx) ^ 2 + (ty - fy) ^ 2)
  return math.max(P.FLIGHT_MS, math.floor(P.FLIGHT_MS * math.sqrt(math.max(1, d)) + 0.5))
end

-- the timeline: items {kind = 'e' | 'm', id, x, y (an effect's tile) | fx, fy, tx, ty (a projectile), start, dur} and the
-- loop length. phasesOf(kind, id) -> the thing's phases (nil: 1). area: P.areaTiles
function P.timeline(steps, area, phasesOf)
  local items, last = {}, 0
  local function add(it)
    if #items >= P.MAX_ITEMS then return end
    items[#items + 1] = it
    last = math.max(last, it.start + it.dur)
  end
  for _, st in ipairs(type(steps) == 'table' and steps or {}) do
    local kind, id = st[1], math.floor(num(st[2]))
    if id > 0 then
      local phases = math.max(1, num(phasesOf and phasesOf(kind == 'm' and 'm' or 'e', id), 1))
      if kind == 'e' then
        add({ kind = 'e', id = id, x = num(st[3]), y = num(st[4]), start = num(st[5]), dur = phases * P.FRAME_MS })
      elseif kind == 'm' then
        local fx, fy, tx, ty = num(st[3]), num(st[4]), num(st[5]), num(st[6])
        add({ kind = 'm', id = id, fx = fx, fy = fy, tx = tx, ty = ty, start = num(st[7]), dur = P.flightMs(fx, fy, tx, ty) })
      elseif kind == 'a' then
        for _, t in ipairs(area or {}) do
          add({ kind = 'e', id = id, x = t.x, y = t.y, start = num(st[3]), dur = phases * P.FRAME_MS })
        end
      end
    end
  end
  if #items == 0 then return { items = items, total = 0 } end
  return { items = items, total = last + P.PAUSE_MS }
end

-- what plays `ms` into the loop: {{item, ms = into it, frac = 0..1}}
function P.activeAt(tl, ms)
  local out = {}
  if type(tl) ~= 'table' or num(tl.total) <= 0 then return out end
  local t = num(ms) % tl.total
  for _, it in ipairs(tl.items) do
    if t >= it.start and t < it.start + it.dur then
      local l = t - it.start
      out[#out + 1] = { item = it, ms = l, frac = it.dur > 0 and l / it.dur or 1 }
    end
  end
  return out
end

-- the phase of an effect `ms` into it (the last held), of a projectile (its phases looped at FRAME_MS)
function P.phaseAt(item, ms, phases)
  phases = math.max(1, num(phases, 1))
  if item.kind == 'm' then return math.floor(num(ms) / P.FRAME_MS) % phases end
  return math.max(0, math.min(phases - 1, math.floor(num(ms) / P.FRAME_MS)))
end

-- the direction pattern of a projectile flying (dx, dy): x, y in 0..2 (the 8 sectors of the engine)
function P.missilePattern(dx, dy)
  if dx == 0 and dy == 0 then return 1, 1 end
  local a = math.atan2 and math.atan2(-dy, dx) or math.atan(-dy, dx)
  local sector = math.floor((a * 180 / math.pi + 360 + 22.5) / 45) % 8 -- 0 E, 1 NE, 2 N, 3 NW, 4 W, 5 SW, 6 S, 7 SE
  local pat = { [0] = { 2, 1 }, { 2, 0 }, { 1, 0 }, { 0, 0 }, { 0, 1 }, { 0, 2 }, { 1, 2 }, { 2, 2 } }
  return pat[sector][1], pat[sector][2]
end

-- where a playing item is: the tile (fractions for a projectile in flight) and the pattern x, y
function P.place(a)
  local it = a.item
  if it.kind == 'm' then
    local f = math.max(0, math.min(1, a.frac))
    local px, py = P.missilePattern(it.tx - it.fx, it.ty - it.fy)
    return it.fx + (it.tx - it.fx) * f, it.fy + (it.ty - it.fy) * f, px, py
  end
  return it.x, it.y, nil, nil
end

-- the sprite of tile (w, h) of a frame (ThingType::getSpriteIndex), 0 when none; info: {w, h, layers, px, py, pz, phases,
-- sprites}
function P.spriteAt(info, w, h, layer, x, y, z, phase)
  if type(info) ~= 'table' or type(info.sprites) ~= 'table' then return 0 end
  local phases = math.max(1, num(info.phases, 1))
  local idx = ((((((phase % phases) * math.max(1, num(info.pz, 1)) + z) * math.max(1, num(info.py, 1)) + y)
    * math.max(1, num(info.px, 1)) + x) * math.max(1, num(info.layers, 1)) + layer) * math.max(1, num(info.h, 1)) + h)
    * math.max(1, num(info.w, 1)) + w
  return num(info.sprites[idx + 1])
end

-- the tiles the stage covers, x1 / y1 exclusive: caster, target, the spell's hit tiles (area: P.areaTiles), every item's
-- thing (its tiles up and left of its tile); sizeOf(kind, id) -> w, h of the thing (nil: 1, 1)
function P.extent(tl, sizeOf, target, area)
  local x0, y0, x1, y1 = 0, 0, 1, 1
  local function add(l, t, r, b)
    x0, y0, x1, y1 = math.min(x0, l), math.min(y0, t), math.max(x1, r), math.max(y1, b)
  end
  if target then add(target.x, target.y, target.x + 1, target.y + 1) end
  for _, t in ipairs(type(area) == 'table' and area or {}) do add(t.x, t.y, t.x + 1, t.y + 1) end
  for _, it in ipairs(type(tl) == 'table' and tl.items or {}) do
    local w, h = 1, 1
    if sizeOf then w, h = sizeOf(it.kind, it.id) end
    w, h = math.max(1, num(w, 1)), math.max(1, num(h, 1))
    if it.kind == 'm' then
      add(math.min(it.fx, it.tx), math.min(it.fy, it.ty), math.max(it.fx, it.tx) + 1, math.max(it.fy, it.ty) + 1)
    else
      add(it.x - (w - 1), it.y - (h - 1), it.x + 1, it.y + 1)
    end
  end
  return x0, y0, x1, y1
end

-- the stage's layout in a box of w x h px: the tile size T (MIN_TILE..MAX_TILE, the extent fitted) and the pixel of tile
-- (0, 0)'s top left (tileX, tileY); the extent is centred, a part that does not fit is cut at the box
function P.layout(x0, y0, x1, y1, w, h)
  local cols, rows = math.max(1, x1 - x0), math.max(1, y1 - y0)
  local T = math.floor(math.min(w / cols, h / rows))
  T = math.max(P.MIN_TILE, math.min(P.MAX_TILE, T))
  local ox = math.floor((w - cols * T) / 2 + 0.5)
  local oy = math.floor((h - rows * T) / 2 + 0.5)
  return { T = T, tileX = ox - x0 * T, tileY = oy - y0 * T, x0 = x0, y0 = y0, x1 = x1, y1 = y1, w = w, h = h }
end

-- the top left px of sprite tile (w, h) (counted from the bottom right) of a thing on tile (ox, oy), its displacement moved
function P.tilePixel(L, ox, oy, w, h, dispX, dispY)
  local s = L.T / 32
  return math.floor(L.tileX + (ox - w) * L.T - num(dispX) * s + 0.5), math.floor(L.tileY + (oy - h) * L.T - num(dispY) * s + 0.5)
end

-- the floor tiles of the stage: every tile of the extent, `hit` when the spell's area hits it
function P.floor(L, area)
  local hit = {}
  for _, t in ipairs(area or {}) do hit[t.x .. ',' .. t.y] = true end
  local out = {}
  for y = L.y0, L.y1 - 1 do
    for x = L.x0, L.x1 - 1 do
      out[#out + 1] = { x = x, y = y, hit = hit[x .. ',' .. y] == true }
    end
  end
  return out
end

return P
