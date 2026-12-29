-- Pure rules of game_statusfx (client/MANIFEST.md "Status layer (O597)"): the server's messages, which statuses a
-- creature shows (2 at most, by priority), the screen cap, the start / loop / stop timing of one status and where its
-- canvas goes on a creature. No engine call here (statusfx_test.lua runs it with plain Lua; server/tests/
-- status_vfx_test.lua reads the opcode).
StatusFxLogic = {}
local L = StatusFxLogic

L.OPCODE = 165                 -- server ChaosOpcodes.statusVfx
L.OPTION = 'statusEffects'     -- Options > Graphics "Status effects on creatures" (base patch 0205), default on
-- bit order of a mask (server chaos_status_vfx_ids.lua M.order)
L.ORDER = { 'burn', 'freeze', 'shock', 'poison', 'curse', 'root', 'soak', 'stun', 'confuse', 'haste', 'bless', 'regen',
  'shield', 'rage' }
-- which statuses win when a creature has more than CAP_CREATURE: what stops it first, then what hurts it, then the rest
L.PRIORITY = { 'stun', 'freeze', 'root', 'confuse', 'burn', 'shock', 'poison', 'curse', 'soak', 'shield', 'rage',
  'bless', 'regen', 'haste' }
L.CAP_CREATURE = 2
L.CAP_SCREEN = 24              -- statuses drawn at once; the creatures nearest the player win
L.CAP_SCREEN_MOBILE = 12
L.MAX_PAIRS = 256              -- pairs read from one message
L.FRAME_MS = 66                -- one phase of a status effect (the pair's own length)
L.SPRITE = 32
L.CANVAS = 64                  -- a status canvas: 2 x 2 tiles
L.TILES = 2
L.MAX_TILES = 3                -- widest creature the canvas grows with
-- the statuses that are pictures of this module (O1212, client/tools/gen_status_art.py PARTS and SIDES), not effects of
-- the pair: a back half under the outfit and a front half over it; frames of the start, the loop and the stop
L.ART = {
  burn = { start = 8, loop = 24, stop = 8 },
  shield = { start = 8, loop = 24, stop = 8 },
}
L.ART_COLS = 8
L.ART_SIDE = { 64, 96, 128 }   -- one sheet per size, never scaled
-- the point of a 64 px canvas that lies on the creature: a picture of the module has the body in its middle, an effect of
-- the pair stands on the feet, the stars and the question marks hang over the head
L.ANCHOR = {
  body = { 32, 32 },
  feet = { 32, 56 },
  head = { 33, 24 },
}
L.OVER_HEAD = { stun = true, confuse = true }
-- a look without a row in the tables: a class look's feet and head, px at 1x from the top left of the creature's tile
L.FEET = { 16, 20 }
L.HEAD = { -4, -7 }
L.RIDER = { -20, -32 }         -- a rider's head from the feet of the mount

local function num(v, d)
  v = tonumber(v)
  if v == nil or v ~= v or v == math.huge or v == -math.huge then return d end
  return v
end

function L.optionOn(value)
  return value ~= false
end

function L.hello(on)
  return { action = 'hello', data = { on = on and 1 or 0 } }
end

local function hasBit(mask, bit)
  return mask % (bit * 2) >= bit
end

L.BITS, L.RANK = {}, {}
do
  local b = 1
  for _, name in ipairs(L.ORDER) do
    L.BITS[name] = b
    b = b * 2
  end
  for i, name in ipairs(L.PRIORITY) do L.RANK[name] = i end
end

-- the statuses of a mask, the strongest first, at most `cap`
function L.pick(mask, cap)
  mask = math.floor(num(mask, 0))
  local out = {}
  if mask <= 0 then return out end
  for _, name in ipairs(L.PRIORITY) do
    if #out >= (cap or L.CAP_CREATURE) then break end
    if hasBit(mask, L.BITS[name]) then out[#out + 1] = name end
  end
  return out
end

-- the server's cfg message -> {on = bool, fx = {[status] = {start = {id, n}, loop = {id, n}, stop = {id, n}}}} (n = phases),
-- nil for any other message
function L.parseCfg(msg)
  if type(msg) ~= 'table' or msg.action ~= 'cfg' or type(msg.data) ~= 'table' then return nil end
  local d = msg.data
  local cfg = { on = d.on == 1, fx = {} }
  if not cfg.on then return cfg end
  local e, ms = d.e, d.ms
  if type(e) ~= 'table' or type(ms) ~= 'table' or #e ~= #L.ORDER * 3 or #ms ~= #e then
    cfg.on = false
    return cfg
  end
  for i, name in ipairs(L.ORDER) do
    local row = {}
    for j, part in ipairs({ 'start', 'loop', 'stop' }) do
      local k = (i - 1) * 3 + j
      local id = math.floor(num(e[k], 0))
      local n = math.floor(num(ms[k], 0) / L.FRAME_MS + 0.5)
      if id <= 0 or id > 65535 or n < 1 or n > 64 then
        cfg.on = false
        return cfg
      end
      row[part] = { id = id, n = n }
    end
    local art = L.ART[name]
    if art then
      row.start = { id = row.start.id, n = art.start, art = name, first = 0 }
      row.loop = { id = row.loop.id, n = art.loop, art = name, first = art.start }
      row.stop = { id = row.stop.id, n = art.stop, art = name, first = art.start + art.loop }
    end
    cfg.fx[name] = row
  end
  return cfg
end

-- the server's s message -> {{id, mask}, ...}, nil for any other message
function L.parseList(msg)
  if type(msg) ~= 'table' or msg.action ~= 's' or type(msg.data) ~= 'table' or type(msg.data.l) ~= 'table' then return nil end
  local l, out = msg.data.l, {}
  for i = 1, math.min(#l - 1, L.MAX_PAIRS * 2), 2 do
    local id, mask = math.floor(num(l[i], 0)), math.floor(num(l[i + 1], -1))
    if id > 0 and mask >= 0 and mask < 2 ^ #L.ORDER then out[#out + 1] = { id = id, mask = mask } end
  end
  return out
end

-- ---------------------------------------------------------------- the model
-- masks: creature id -> mask (never 0); shows: creature id -> {[status] = {part = 'start' | 'loop' | 'stop', t0}}
function L.newModel()
  return { masks = {}, shows = {} }
end

function L.setMask(model, id, mask)
  model.masks[id] = mask ~= 0 and mask or nil
end

-- the statuses of a creature against its mask: the ones that ended begin their stop, new ones begin their start (when
-- `allowed`, the screen cap, lets them). Returns the number of statuses the creature shows after it.
function L.sync(model, id, now, allowed)
  local want = {}
  for _, name in ipairs(L.pick(model.masks[id] or 0, L.CAP_CREATURE)) do want[name] = true end
  local shows = model.shows[id]
  local live = 0
  if shows then
    for name, s in pairs(shows) do
      if not want[name] and s.part ~= 'stop' then
        s.part, s.t0 = 'stop', now
      elseif want[name] and s.part ~= 'stop' then
        live = live + 1
      end
    end
  end
  if allowed ~= false then
    for _, name in ipairs(L.pick(model.masks[id] or 0, L.CAP_CREATURE)) do
      local s = shows and shows[name]
      if live >= L.CAP_CREATURE then break end
      if not s or s.part == 'stop' then
        shows = shows or {}
        model.shows[id] = shows
        shows[name] = { part = 'start', t0 = now }
        live = live + 1
      end
    end
  end
  local n = 0
  if shows then
    for _ in pairs(shows) do n = n + 1 end
  end
  return n
end

-- the effect and phase a show draws now: id, phase (0-based), its part of the row; nil when it is over (take it off). A start that ran out
-- becomes the loop.
function L.frame(show, row, now)
  if type(show) ~= 'table' or type(row) ~= 'table' then return nil end
  local e = row[show.part]
  if not e then return nil end
  local i = math.floor(math.max(0, now - show.t0) / L.FRAME_MS)
  if show.part == 'start' then
    if i < e.n then return e.id, i, e end
    show.part, show.t0 = 'loop', show.t0 + e.n * L.FRAME_MS
    e = row.loop
    i = math.floor(math.max(0, now - show.t0) / L.FRAME_MS)
  end
  if show.part == 'loop' then return e.id, i % e.n, e end
  if i < e.n then return e.id, i, e end
  return nil
end

-- drop the shows that are over; returns the number left on the creature
function L.reap(model, id, cfg, now)
  local shows = model.shows[id]
  if not shows then return 0 end
  local n = 0
  for name, s in pairs(shows) do
    if L.frame(s, cfg.fx[name], now) == nil then shows[name] = nil else n = n + 1 end
  end
  if n == 0 then model.shows[id] = nil end
  return n
end

-- the creatures that may start a new status: ids nearest first, until `cap` statuses are counted. Returns {[id] = true}.
function L.budget(model, idsNearestFirst, cap)
  local out, used = {}, 0
  for _, id in ipairs(idsNearestFirst) do
    local n = #L.pick(model.masks[id] or 0, L.CAP_CREATURE)
    if n > 0 then
      if used + n > cap then break end
      used = used + n
      out[id] = true
    end
  end
  return out
end

-- ---------------------------------------------------------------- drawing
-- The engine puts a creature widget's CENTRE on the creature's place (the middle of its tile, up and left by the look's
-- displacement) and reads no margin of it (creature.cpp drawTopWidgets), so a margin on that widget moves nothing: until
-- O1212 every status hung 12 px or more under the feet. The offset is a margin of the canvas INSIDE the widget instead.

-- facing 0..3 (north, east, south, west) of a direction 0..7: a diagonal shows its side view
function L.facing(dir)
  dir = num(dir, 2)
  if dir >= 0 and dir <= 3 then return dir end
  if dir == 4 or dir == 5 then return 1 end
  if dir == 6 or dir == 7 then return 3 end
  return 2
end

local function point(rows, id, facing, fallback)
  local row = type(rows) == 'table' and rows[id] or nil
  local k = facing * 2 + 1
  if type(row) == 'table' and type(row[k]) == 'number' and type(row[k + 1]) == 'number' then return row[k], row[k + 1] end
  return fallback[1], fallback[2]
end

-- the feet and the head of a look, px at 1x from the creature's PLACE (the centre of a creature widget).
-- look = {type, mount, facing, dx, dy}: dx, dy the displacement the engine moves the place by (0 for a look with a
-- negative one); feet and heads: the generated tables of game_cosmeticfx (CosmeticFootMarks) and client_chaos_wingfit
-- (ChaosHeadCentres.bodies), per look {nx, ny, ex, ey, sx, sy, wx, wy}
function L.body(look, feet, heads)
  local mounted = num(look.mount, 0) > 0
  local fx, fy = point(feet, mounted and look.mount or look.type, look.facing, L.FEET)
  local hx, hy
  if mounted then
    hx, hy = fx + L.RIDER[1], fy + L.RIDER[2]
  else
    hx, hy = point(heads, look.type, look.facing, L.HEAD)
  end
  local ox, oy = num(look.dx, 0) - L.SPRITE / 2, num(look.dy, 0) - L.SPRITE / 2
  return { fx = fx + ox, fy = fy + oy, hx = hx + ox, hy = hy + oy }
end

-- the size class 1..MAX_TILES of a canvas: by the length of the body from the feet to the head, and one under the width
-- of its picture (a spread wing or a long staff alone does not blow the canvas up)
function L.sizeOf(body, tiles)
  local dx, dy = body.hx - body.fx, body.hy - body.fy
  local len = math.sqrt(dx * dx + dy * dy)
  local k = len <= 42 and 1 or len <= 64 and 2 or 3
  return math.max(1, math.min(L.MAX_TILES, math.max(k, num(tiles, 1) - 1)))
end

function L.anchorOf(name)
  return L.ART[name] and 'body' or L.OVER_HEAD[name] and 'head' or 'feet'
end

-- where the canvas of a status goes: its side and the place of its top left corner from the creature's place, in px of
-- the engine's sprite size
function L.canvas(name, body, k, spriteSize)
  local unit = num(spriteSize, L.SPRITE) / L.SPRITE
  local side = L.ART_SIDE[k]
  local anchor = L.anchorOf(name)
  local a = L.ANCHOR[anchor]
  local x, y
  if anchor == 'body' then
    x, y = (body.fx + body.hx) / 2, (body.fy + body.hy) / 2
  elseif anchor == 'head' then
    x, y = body.hx, body.hy
  else
    x, y = (body.fx + body.hx) / 2, body.fy   -- upright art: over the middle of a leaning body, on its ground line
  end
  local s = side / L.CANVAS
  return math.floor(side * unit + 0.5), math.floor((x - a[1] * s) * unit + 0.5), math.floor((y - a[2] * s) * unit + 0.5)
end

-- the side of the creature widget (even, centred on the creature's place) that holds a canvas wherever it lies: the engine
-- draws no child outside its parent
function L.hostSide(body, k, spriteSize)
  local unit = num(spriteSize, L.SPRITE) / L.SPRITE
  local far = math.max(math.abs(body.fx), math.abs(body.fy), math.abs(body.hx), math.abs(body.hy))
  return 2 * math.ceil((far + L.ART_SIDE[k]) * unit)
end

-- the sheet of a picture status and the clip of a frame on it
function L.artPath(art, k, half)
  return '/modules/game_statusfx/images/' .. art .. '_' .. L.ART_SIDE[k] .. '_' .. half
end

function L.artClip(frame, k)
  local side = L.ART_SIDE[k]
  return string.format('%d %d %d %d', (frame % L.ART_COLS) * side, math.floor(frame / L.ART_COLS) * side, side, side)
end

-- tiles across of a creature drawn `px` pixels wide; up to a tile and a half counts as one tile (a player look on a
-- 64 px canvas is drawn 40 to 48 px wide and stands on its tile like a 32 px one)
function L.tilesOf(px, spriteSize)
  local spr = num(spriteSize, L.SPRITE)
  px = num(px, 0)
  if px <= 0 then return 1 end
  return math.max(1, math.min(L.MAX_TILES, math.ceil(px / spr - 0.51)))
end

-- the place in a thing's sprite list (1-based) of tile (w, h) of `phase`; w and h count from the bottom right tile
function L.spriteIndex(w, h, phase)
  return (phase * L.TILES + h) * L.TILES + w + 1
end

-- the pixel corner of tile (w, h) on a canvas whose tiles are `tile` px
function L.tileCorner(w, h, tile)
  return (L.TILES - 1 - w) * tile, (L.TILES - 1 - h) * tile
end

return L
