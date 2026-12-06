-- Place labels and interaction marks (O889), the pure part of game_placemarks (placemarks.lua draws them;
-- placemarkslogic_test.lua). The server (data/scripts/chaos/place_marks.lua, extended opcode 129) sends one list at the
-- hello; this file reads it, picks what is near the player, names the kind of an NPC, and gives the sizes and the glyph
-- of each kind. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
PlaceMarksLogic = {}
local L = PlaceMarksLogic

L.OPCODE = 129
L.OPTION = 'placeMarks'       -- Options > Interface "Place labels and marks" (base patch 0234)
L.TICK_MS = 400
L.SCAN_MS = 1200              -- the objects in view are looked up this often
L.MAX_LABELS = 24             -- at most this many labels drawn at once (the nearest)
L.MAX_MARKS = 40              -- marks over NPCs and objects at once

-- the glyph of each kind: a cell of the hub menu's bar atlas (client_chaos_topbar images/glyphs_bar, cells of 32,
-- topbar_glyph_index.lua; placemarkslogic_test.lua holds the cells equal) and its tint
L.ATLAS = '/modules/client_chaos_topbar/images/glyphs_bar'
L.CELL = 32
L.KINDS = {
  shop     = { glyph = 'stall',   cell = { 96, 160 }, color = '#e8c66a' },
  quest    = { glyph = 'scroll',  cell = { 192, 128 }, color = '#f2d36b' },
  travel   = { glyph = 'compass', cell = { 0, 32 },   color = '#7fc4ff' },
  bank     = { glyph = 'coins',   cell = { 32, 32 },  color = '#ffd24a' },
  service  = { glyph = 'gear',    cell = { 192, 32 }, color = '#cfc7b8' },
  depot    = { glyph = 'chest',   cell = { 160, 0 },  color = '#d9a35e' },
  mailbox  = { glyph = 'pack',    cell = { 160, 96 }, color = '#dfe4ff' },
  forge    = { glyph = 'anvil',   cell = { 0, 0 },    color = '#ff9a50' },
  roulette = { glyph = 'swirl',   cell = { 192, 160 }, color = '#d38cff' },
}

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v ~= math.floor(v) then return nil end
  return v
end

local function posOf(x, y, z)
  x, y, z = int(x), int(y), int(z)
  if not x or not y or not z or z < 0 or z > 15 then return nil end
  return { x = x, y = y, z = z }
end

function L.hello(on)
  return { action = 'hello', data = { on = on and 1 or 0 } }
end

-- the option's value: anything but false / 0 counts as on (the default is on)
function L.isOn(value)
  return not (value == false or value == 0 or value == '0' or value == 'false')
end

-- the server's list -> {labels = [{pos, en, pt}], npcs = {lower name = kind}, words = [{word, kind}],
-- objects = {client id (number) = kind}, points = [{pos, kind}]}; rows that do not read are left out
function L.parse(data)
  local out = { labels = {}, npcs = {}, words = {}, objects = {}, points = {} }
  if type(data) ~= 'table' then return out end
  for _, r in ipairs(type(data.l) == 'table' and data.l or {}) do
    local pos = type(r) == 'table' and posOf(r[1], r[2], r[3])
    if pos and type(r[4]) == 'string' and r[4] ~= '' then
      out.labels[#out.labels + 1] = { pos = pos, en = r[4], pt = type(r[5]) == 'string' and r[5] ~= '' and r[5] or r[4] }
    end
  end
  for name, kind in pairs(type(data.n) == 'table' and data.n or {}) do
    if type(name) == 'string' and L.KINDS[kind] then out.npcs[name:lower()] = kind end
  end
  for _, w in ipairs(type(data.w) == 'table' and data.w or {}) do
    if type(w) == 'table' and type(w[1]) == 'string' and L.KINDS[w[2]] then
      out.words[#out.words + 1] = { w[1]:lower(), w[2] }
    end
  end
  for id, kind in pairs(type(data.o) == 'table' and data.o or {}) do
    local n = int(id)
    if n and n > 0 and L.KINDS[kind] then out.objects[n] = kind end
  end
  for _, r in ipairs(type(data.p) == 'table' and data.p or {}) do
    local pos = type(r) == 'table' and posOf(r[1], r[2], r[3])
    if pos and L.KINDS[r[4]] then out.points[#out.points + 1] = { pos = pos, kind = r[4] } end
  end
  return out
end

function L.isPt(lang)
  return type(lang) == 'string' and lang:lower():sub(1, 2) == 'pt'
end

function L.labelText(label, lang)
  return L.isPt(lang) and label.pt or label.en
end

-- the kind of an NPC by name: the list, else a whole word of the name; nil = no mark
function L.npcKind(state, name)
  if type(name) ~= 'string' or name == '' then return nil end
  local lower = name:lower()
  if state.npcs[lower] then return state.npcs[lower] end
  local words = {}
  for w in lower:gmatch('%a+') do words[w] = true end
  for _, w in ipairs(state.words) do
    if words[w[1]] then return w[2] end
  end
  return nil
end

-- range = {left, right, top, bottom} around the player
function L.inRange(pos, ppos, range)
  if not pos or not ppos or pos.z ~= ppos.z then return false end
  local dx, dy = pos.x - ppos.x, pos.y - ppos.y
  return dx >= -range.left and dx <= range.right and dy >= -range.top and dy <= range.bottom
end

function L.rangeFromSize(w, h)
  w, h = tonumber(w) or 0, tonumber(h) or 0
  if w <= 0 or h <= 0 then return { left = 8, right = 9, top = 6, bottom = 7 } end
  local hw, hh = math.floor(w / 2), math.floor(h / 2)
  return { left = hw, right = hw + 1, top = hh, bottom = hh + 1 }
end

local function dist(a, b)
  return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the labels to draw: on the player's floor, in range, the nearest first, at most `max`
function L.visibleLabels(labels, ppos, range, max)
  local out = {}
  for _, l in ipairs(labels or {}) do
    if L.inRange(l.pos, ppos, range) then out[#out + 1] = l end
  end
  table.sort(out, function(a, b)
    local da, db = dist(a.pos, ppos), dist(b.pos, ppos)
    if da ~= db then return da < db end
    if a.pos.y ~= b.pos.y then return a.pos.y < b.pos.y end
    return a.pos.x < b.pos.x
  end)
  while #out > (max or L.MAX_LABELS) do out[#out] = nil end
  return out
end

function L.posKey(p)
  return p.x .. ',' .. p.y .. ',' .. p.z
end

-- the kind of a tile's objects: the first item of the list (by client id), else a fixed point on the tile
function L.objectKind(state, ids, pos, pointIndex)
  for _, id in ipairs(ids or {}) do
    local k = state.objects[id]
    if k then return k end
  end
  return pos and pointIndex and pointIndex[L.posKey(pos)] or nil
end

function L.pointIndex(state)
  local idx = {}
  for _, p in ipairs(state.points or {}) do idx[L.posKey(p.pos)] = p.kind end
  return idx
end

-- sizes: a phone gets bigger marks and a bigger label font (a finger, a small screen read at arm's length)
function L.sizes(mobile)
  if mobile then
    return { mark = 26, font = 'verdana-11px-rounded', labelHeight = 18, pad = 10 }
  end
  return { mark = 18, font = 'verdana-11px-rounded', labelHeight = 15, pad = 8 }
end

-- the margins that put a tile widget's centre on the centre of a tile of tw x th px: the engine centres a tile widget
-- on (tile corner + spriteSize px), spr = g_sprites.spriteSize() (game_tileoverlays tileoverlayslogic.lua TL.centre)
function L.centre(tw, th, spr)
  spr = tonumber(spr) or 32
  if spr <= 0 then spr = 32 end
  return math.floor((tw or 64) / 2 - spr + 0.5), math.floor((th or 64) / 2 - spr + 0.5)
end

-- the image clip of a kind's glyph
function L.clip(kind)
  local k = L.KINDS[kind]
  if not k then return nil end
  return string.format('%d %d %d %d', k.cell[1], k.cell[2], L.CELL, L.CELL)
end

-- the lift of a mark over its tile, in px: an NPC's mark sits over its head and name, an object's just above the tile
function L.markLift(kind, tileH, isNpc)
  tileH = tonumber(tileH) or 32
  if isNpc then return math.floor(tileH * 1.45 + 0.5) end
  return math.floor(tileH * 0.55 + 0.5)
end

return L
