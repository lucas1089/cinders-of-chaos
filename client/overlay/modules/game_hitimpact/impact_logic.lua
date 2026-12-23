-- game_hitimpact logic (O1093, client/MANIFEST.md "Weight of a hit"): how far a struck creature is thrown, how you lean into a
-- blow, which sparks fly and in what colour. Pure: no engine call (impact_test.lua runs it with plain Lua).
-- Owner 2026-12-23: "Hits terem um oomph". A hit reads as heavy when four things happen in the same instant: the body moves, the
-- picture stops, light bursts at the point of contact, and a low sound lands. The stop and the push of the view are
-- game_visualfx (hitstop_logic.lua), the low sound is game_chaossound's layer `heavy`; the body and the sparks are here.
HitImpactLogic = {}
local I = HitImpactLogic

-- Otc::MessageMode of g_map.onImpactText and the number types of the server (the same numbers as game_visualfx)
I.MODE = { DAMAGE_DEALT = 21, DAMAGE_RECEIVED = 22, DAMAGE_OTHERS = 25 }
I.TYPE = { NORMAL = 0, CRITICAL = 1 }

I.DEFAULT_INTENSITY = 60   -- the hit stop's slider (Options > Graphics > Effects): its default gives the numbers below

-- the knock, in pixels of a 32 px sprite
I.KNOCK = {
  min = 2,          -- the smallest hit still moves the body: that is what the hand feels
  max = 6,          -- a hit of FULL percent of its health
  full = 20,
  crit = 1.5,       -- a critical hit throws this much further ...
  critHold = 60,    -- ... and holds the body there this many ms
  cap = 10,         -- never further than this
  others = 0.6,     -- hits that are not yours, on anyone, are a share of it
  gap = 90,         -- the same creature is not thrown again inside this many ms (a critical hit is)
}
-- you lean into a blow on a monster next to you, unless you are walking
I.LUNGE = { px = 4, crit = 7, gap = 260 }

-- ---------------------------------------------------------------- the pictures (client/tools/gen_impact_art.py)
-- one row per heading (clockwise from north) for the blows, one row for the kill; w, h of a frame, tiles = its width in tiles
I.ART = {
  hit  = { file = 'hit',  w = 64, h = 64, frames = 5, ms = 34, rows = 8, tiles = 1.7 },
  crit = { file = 'crit', w = 80, h = 80, frames = 7, ms = 36, rows = 8, tiles = 2.5 },
  kill = { file = 'kill', w = 96, h = 96, frames = 8, ms = 38, rows = 1, tiles = 3.0 },
}
I.KINDS = { 'hit', 'crit', 'kill' }
I.MAX_ALIVE = 12    -- sparks alive at once; a plain hit waits for room, a critical hit or a kill pushes the oldest out
I.SPARK_GAP = 110   -- plain sparks on one creature at most this often
I.TICK_MS = 17
I.DIR = '/modules/game_hitimpact/images/'

local function num(v, d)
  v = tonumber(v)
  if v == nil or v ~= v or v == math.huge or v == -math.huge then return d end
  return v
end

local function clamp(v, lo, hi)
  if v < lo then return lo end
  if v > hi then return hi end
  return v
end

local function round(v) return math.floor(v + 0.5) end

-- an option value from the settings: a boolean is kept, anything else is the default (on)
function I.optionOn(value)
  if type(value) == 'boolean' then return value end
  return true
end

-- the slider as a factor: 1 at its default, 0 at 0, 1.67 at 100
function I.factor(intensity)
  return clamp(num(intensity, I.DEFAULT_INTENSITY), 0, 100) / I.DEFAULT_INTENSITY
end

-- ---------------------------------------------------------------- directions
-- the vector from a to b in tiles, or nil when one is unknown, they share a tile or stand on two floors
function I.vector(a, b)
  if type(a) ~= 'table' or type(b) ~= 'table' then return nil end
  if num(a.z, 0) ~= num(b.z, 0) then return nil end
  local dx, dy = num(b.x, 0) - num(a.x, 0), num(b.y, 0) - num(a.y, 0)
  if dx == 0 and dy == 0 then return nil end
  return dx, dy
end

local atan2 = math.atan2 or function(y, x) return math.atan(y, x) end

-- the row of a heading, 0 .. 7 clockwise from north (y grows to the south)
function I.heading(dx, dy)
  local turn = atan2(dx, -dy) / (2 * math.pi) * 8
  return round(turn) % 8
end

function I.adjacent(dx, dy)
  return math.max(math.abs(dx), math.abs(dy)) == 1
end

-- ---------------------------------------------------------------- the knock
-- mode, typeId: of the number; percent: the hit's share of the health as the server sends it (10000 = 100%).
-- -> pixels, hold ms; 0 for a number that is no blow (a burn tick, a heal, mana)
function I.knock(mode, typeId, percent, intensity)
  local K = I.KNOCK
  typeId = num(typeId, 0)
  if typeId ~= I.TYPE.NORMAL and typeId ~= I.TYPE.CRITICAL then return 0, 0 end
  if mode ~= I.MODE.DAMAGE_DEALT and mode ~= I.MODE.DAMAGE_RECEIVED and mode ~= I.MODE.DAMAGE_OTHERS then return 0, 0 end
  local f = I.factor(intensity)
  if f <= 0 then return 0, 0 end
  local share = clamp(num(percent, 0) / 100 / K.full, 0, 1)
  local px = K.min + (K.max - K.min) * share
  local crit = typeId == I.TYPE.CRITICAL
  if crit then px = px * K.crit end
  if mode ~= I.MODE.DAMAGE_DEALT then px = px * K.others end
  return clamp(round(px * f), 1, K.cap), crit and round(clamp(K.critHold * f, 0, 100)) or 0
end

function I.lunge(typeId, intensity)
  local px = num(typeId, 0) == I.TYPE.CRITICAL and I.LUNGE.crit or I.LUNGE.px
  return clamp(round(px * I.factor(intensity)), 0, I.KNOCK.cap)
end

-- a memory of "not again so soon" per creature; it forgets the old ones by itself
function I.newGate() return { at = {}, n = 0 } end

function I.pass(gate, now, id, gap)
  local last = gate.at[id]
  if last and now - last < gap and now >= last then return false end
  if not last then gate.n = gate.n + 1 end
  gate.at[id] = now
  if gate.n > 96 then
    gate.n = 0
    for k, t in pairs(gate.at) do
      if now - t > 2000 then gate.at[k] = nil else gate.n = gate.n + 1 end
    end
  end
  return true
end

-- ---------------------------------------------------------------- the sparks
-- which picture a number asks for: only your own blows burst, so a full screen of other players stays readable
function I.sparkFor(mode, typeId)
  if mode ~= I.MODE.DAMAGE_DEALT then return nil end
  typeId = num(typeId, 0)
  if typeId == I.TYPE.CRITICAL then return 'crit' end
  if typeId == I.TYPE.NORMAL then return 'hit' end
  return nil
end

-- r, g, b (0-255) of a colour as the Lua side gets it: '#rrggbb[aa]' or a table / object with r, g, b
function I.rgbOf(colour)
  if type(colour) == 'string' then
    local h = colour:match('^#(%x%x%x%x%x%x)%x?%x?$')
    if not h then return nil end
    return tonumber(h:sub(1, 2), 16), tonumber(h:sub(3, 4), 16), tonumber(h:sub(5, 6), 16)
  end
  local ok, r, g, b = pcall(function() return colour.r or colour[1], colour.g or colour[2], colour.b or colour[3] end)
  r, g, b = ok and tonumber(r), ok and tonumber(g), ok and tonumber(b)
  if not (r and g and b) then return nil end
  return r, g, b
end

-- The tint of the sparks: the hue of the number at full strength, a third of the way to white so the core stays hot. The red of
-- a plain physical hit becomes warm steel, and a grey or white number too: red sparks would read as blood on everything.
I.STEEL = { 255, 214, 160 }
function I.tint(colour)
  local r, g, b = I.rgbOf(colour)
  local out = I.STEEL
  if r then
    local hi, lo = math.max(r, g, b), math.min(r, g, b)
    local red = r == hi and g - lo < 40 and b - lo < 40
    if hi >= 60 and (hi - lo) / hi >= 0.3 and not red then
      local k = 255 / hi
      out = { r * k, g * k, b * k }
      for i = 1, 3 do out[i] = out[i] + (255 - out[i]) * 0.33 end
    end
  end
  return string.format('#%02x%02x%02x', round(clamp(out[1], 0, 255)), round(clamp(out[2], 0, 255)), round(clamp(out[3], 0, 255)))
end

function I.duration(kind)
  local a = I.ART[kind]
  return a and a.frames * a.ms or 0
end

-- the frame of a spark `age` ms old, nil when it is over
function I.frame(kind, age)
  local a = I.ART[kind]
  if not a or age >= a.frames * a.ms then return nil end
  return clamp(math.floor(age / a.ms), 0, a.frames - 1)
end

function I.clip(kind, frame, row)
  local a = I.ART[kind]
  return string.format('%d %d %d %d', frame * a.w, clamp(row or 0, 0, a.rows - 1) * a.h, a.w, a.h)
end

-- the middle of a creature's body from the middle of its tile, in tiles: a look of n tiles stands on its tile's lower right
-- corner and rises to the upper left, and even a small one has its chest above the middle
function I.bodyOffset(width)
  local n = clamp(num(width, 1), 1, 6) - 1
  return -0.3 * n, -0.15 - 0.3 * n
end

-- the size of a spark: a bigger body takes a bigger burst
function I.sparkTiles(kind, width)
  local a = I.ART[kind]
  return a.tiles * (1 + 0.18 * (clamp(num(width, 1), 1, 5) - 1))
end

-- the margins that put the middle of a widget on its tile's middle moved by (ox, oy) tiles (the rule of game_lootburst)
function I.margins(tw, th, ox, oy, spr)
  spr = num(spr, 32)
  if spr <= 0 then spr = 32 end
  return round(tw / 2 - spr + ox * tw), round(th / 2 - spr + oy * th)
end

return I
