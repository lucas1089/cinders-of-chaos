-- game_damagescatter, pure logic (client/MANIFEST.md "Damage number scatter" and "Typed impact numbers"; tested by
-- scatterlogic_test.lua). Every animated number above the map (damage, healing, mana, experience) rises on the same
-- line, so an area hit or a group hunt stacks them into one column. Base patch 0081 lets Lua shift a number by a few
-- pixels and scale its speed; base patch 0100 adds a drift (the way and direction it floats), a font per number type
-- (the server tags each number) and numbers that follow their creature. This file decides how much. Settings are kept
-- per character (g_settings node SETTINGS_NODE, key "world/name").
-- No engine calls here: the engine file passes the clock and the settings in.
DamageScatterLogic = DamageScatterLogic or {}
local L = DamageScatterLogic

L.SETTINGS_NODE = 'chaosDamageScatter'
L.LEVELS = 3
L.DEFAULT = { enabled = true, level = 2 }
-- per level: the largest sideways and vertical shift in pixels, and how far the speed may stray (0.15 = 85% .. 115%)
-- Base patch 0100 adds the drift: sideways driftMin .. driftX pixels and a rise of riseMin .. riseMax pixels over the
-- life of the number (the stock rise is 48). O877 (owner: "go up and pull a little to the side"): every hit pulls to the
-- side, the side alternating hit by hit (L.nextSide), so stacked hits fan out left and right instead of overlapping;
-- driftMin keeps the pull from being nothing. The engine (base patch 0134, option "Soft damage numbers") eases the rise
-- and the pull together: 1 - (1 - u)^3, fast at the start and slowing down, with its pop and fade kept.
L.STRENGTH = {
  { x = 6,  y = 4,  speed = 0.08, driftMin = 3, driftX = 6,  riseMin = 44, riseMax = 52 },
  { x = 12, y = 8,  speed = 0.15, driftMin = 6, driftX = 14, riseMin = 40, riseMax = 56 },
  { x = 20, y = 12, speed = 0.25, driftMin = 9, driftX = 24, riseMin = 36, riseMax = 60 },
}
-- a critical hit pulls this much further to the side and rises this much higher (O877: "the crit drifts a bit more")
L.CRIT_DRIFT = 1.5
L.CRIT_RISE = 1.1
-- the texts of one hit (the physical number and the element number sit side by side) share one roll: texts on the same
-- square within this many milliseconds are one group
L.GROUP_MS = 80

function L.key(world, name)
  if type(name) ~= 'string' or name == '' then return nil end
  return (type(world) == 'string' and world ~= '' and world or '-') .. '/' .. name
end

-- a stored setting from anywhere (a hand-edited file): { enabled = bool, level = 1 .. LEVELS }
function L.sanitize(raw)
  local out = { enabled = L.DEFAULT.enabled, level = L.DEFAULT.level }
  if type(raw) ~= 'table' then return out end
  if type(raw.enabled) == 'boolean' then out.enabled = raw.enabled end
  local lv = tonumber(raw.level)
  if lv and lv == lv and lv ~= math.huge and lv ~= -math.huge then
    lv = math.floor(lv + 0.5)
    if lv < 1 then lv = 1 elseif lv > L.LEVELS then lv = L.LEVELS end
    out.level = lv
  end
  return out
end

-- the settings of one character out of the whole node
function L.settingsFor(node, key)
  if type(node) ~= 'table' or not key then return L.sanitize(nil) end
  return L.sanitize(node[key])
end

-- the node with this character's settings written in; only the known fields are kept
function L.withSettings(node, key, settings)
  local out = {}
  if type(node) == 'table' then
    for k, v in pairs(node) do out[k] = v end
  end
  if key then out[key] = L.sanitize(settings) end
  return out
end

-- a small generator of its own (Park-Miller; doubles keep it exact on LuaJIT and Lua 5.3), so the game's math.random
-- state is left alone. next() answers 0 <= r < 1.
function L.newRng(seed)
  local state = tonumber(seed) or 1
  state = math.floor(math.abs(state)) % 2147483647
  if state == 0 then state = 1 end
  local rng = {}
  function rng.next()
    state = (state * 16807) % 2147483647
    return (state - 1) / 2147483646
  end
  return rng
end

local function spread(r, limit)
  local v = (r * 2 - 1) * limit
  return v >= 0 and math.floor(v + 0.5) or -math.floor(-v + 0.5)
end

-- one roll for a level: dx, dy in pixels (up is negative) and the speed scale
function L.roll(level, rng)
  local s = L.STRENGTH[level] or L.STRENGTH[L.DEFAULT.level]
  local dx = spread(rng.next(), s.x)
  local dy = spread(rng.next(), s.y)
  local speed = 1 + (rng.next() * 2 - 1) * s.speed
  return dx, dy, speed
end

-- Group state: { x, y, z, at, dx, dy, speed }. For a text at pos (table x, y, z) at clock `now` (milliseconds) answer
-- dx, dy, speed: the roll of the group when the last text was on the same square within GROUP_MS, else a new roll.
-- Answers nil when the settings are off.
function L.sameGroup(group, pos, now)
  return type(pos) == 'table' and group.at ~= nil and now - group.at <= L.GROUP_MS and group.x == pos.x
    and group.y == pos.y and group.z == pos.z
end

function L.pick(group, settings, pos, now, rng)
  if not settings or not settings.enabled then return nil end
  if L.sameGroup(group, pos, now) then
    return group.dx, group.dy, group.speed
  end
  local dx, dy, speed = L.roll(settings.level, rng)
  group.x, group.y, group.z = pos and pos.x, pos and pos.y, pos and pos.z
  group.at, group.dx, group.dy, group.speed = now, dx, dy, speed
  return dx, dy, speed
end

-- ---------------------------------------------------------------- typed impact numbers (base patch 0100)
-- The number types the server sends (TextMessage typeId; server/src-patches/0051 ChaosImpactType, Chaos.impactType in
-- chaos_constants.lua). 6 and up are free for scripts (player:sendTextMessage(..., percent, typeId, creature)).
L.TYPE = { NORMAL = 0, CRITICAL = 1, CONDITION = 2, MANA_DRAIN = 3, MANA_GAIN = 4, ENERGY_SHIELD = 5 }
-- Otc::MessageMode of this client as g_map.onImpactText gets it (const.h; not the wire numbers 23..29 of 10.98)
L.MODE = {
  DAMAGE_DEALT = 21, DAMAGE_RECEIVED = 22, HEAL = 23, EXP = 24,
  DAMAGE_OTHERS = 25, HEAL_OTHERS = 26, EXP_OTHERS = 27, MANA = 41,
}
-- the font per type (a type not listed keeps the stock number font): a critical hit in the big bordered display font,
-- a damage-over-time tick in the small bordered one, so a tick never merges into a hit
L.FONTS = {
  [L.TYPE.CRITICAL] = 'chaos-display-16px',
  [L.TYPE.CONDITION] = 'chaos-outline-11px',
}
-- a critical hit floats a little slower, so it is read
L.CRIT_SPEED = 0.85

function L.isExperience(mode)
  return mode == L.MODE.EXP or mode == L.MODE.EXP_OTHERS
end

-- the font of a number type, or nil for the stock one; `exists(name)` tells whether the client has the font loaded
function L.fontFor(typeId, exists)
  local name = L.FONTS[tonumber(typeId) or -1]
  if not name then return nil end
  if type(exists) == 'function' and not exists(name) then return nil end
  return name
end

-- the side of the next hit's pull: -1 (left) or 1 (right), turning over hit by hit (state: any table, field side)
function L.nextSide(state)
  local side = (state.side == 1) and -1 or 1
  state.side = side
  return side
end

-- one drift for a level: sx (pixels sideways over the whole life) and sy (up: negative). With `side` (-1 or 1) the pull
-- goes that way, driftMin .. driftX pixels; without it either way, up to driftX (the roll before O877).
function L.rollDrift(level, rng, side)
  local s = L.STRENGTH[level] or L.STRENGTH[L.DEFAULT.level]
  local sx
  if side then
    local lo = s.driftMin or 0
    sx = side * (lo + math.floor(rng.next() * (s.driftX - lo + 1)))
    if sx > s.driftX then sx = s.driftX elseif sx < -s.driftX then sx = -s.driftX end
  else
    sx = spread(rng.next(), s.driftX)
  end
  local rise = s.riseMin + math.floor(rng.next() * (s.riseMax - s.riseMin + 1))
  if rise > s.riseMax then rise = s.riseMax end
  return sx, -rise
end

local function round(v)
  return v >= 0 and math.floor(v + 0.5) or -math.floor(-v + 0.5)
end

-- For an impact number: dx, dy, speed (as pick) and the drift sx, sy. The texts of one hit share the shift, the speed
-- and the drift; each new hit pulls to the other side (L.nextSide). Experience floats straight up (sx 0); a critical
-- hit is a little slower and pulls CRIT_DRIFT times further and rises CRIT_RISE times higher. Nil when the settings are
-- off.
function L.pickImpact(group, settings, pos, now, rng, typeId, mode)
  if not settings or not settings.enabled then return nil end
  local same = L.sameGroup(group, pos, now)
  local dx, dy, speed = L.pick(group, settings, pos, now, rng)
  if not same or group.sx == nil then
    group.sx, group.sy = L.rollDrift(settings.level, rng, L.nextSide(group))
  end
  local sx, sy = group.sx, group.sy
  if tonumber(typeId) == L.TYPE.CRITICAL then
    speed = speed * L.CRIT_SPEED
    sx, sy = round(sx * L.CRIT_DRIFT), round(sy * L.CRIT_RISE)
  end
  if L.isExperience(mode) then sx = 0 end
  return dx, dy, speed, sx, sy
end

-- ---------------------------------------------------------------- pixel number fonts (O877)
-- The fonts of client/overlay/data/fonts/numbers (client/tools/gen_number_fonts.py, a CC0 pack, docs/CREDITS.md).
-- The client multiplies a glyph by the text colour: a font that carries its own colours is shown with white text
-- (`white`), the damage font (white to warm grey) keeps the element colour the server sends. Poison (recoloured green
-- by the generator) and burn are the damage-over-time ticks of those elements; other ticks take the damage font in
-- their colour. Gold and XP fonts are built but not used: no gold number exists, and the XP teal is the heal cyan, so
-- experience keeps its white on the damage font.
L.NUMBER_FONTS = {
  damage = 'chaos-number-damage-8px',
  critical = 'chaos-number-critical-16px',
  heal = 'chaos-number-heal-8px',
  mana = 'chaos-number-mana-8px',
  poison = 'chaos-number-poison-8px',
  burn = 'chaos-number-burn-8px',
}
L.WHITE = 215 -- the client's 216 colour palette byte of white (Color::from8bit)
L.PIXEL_DEFAULT = true -- the new fonts unless the player turned them off (g_settings key PIXEL_KEY)
L.PIXEL_KEY = 'chaosPixelNumberFonts'

local function isDamage(mode)
  return mode == L.MODE.DAMAGE_DEALT or mode == L.MODE.DAMAGE_RECEIVED or mode == L.MODE.DAMAGE_OTHERS
end

local function isHeal(mode)
  return mode == L.MODE.HEAL or mode == L.MODE.HEAL_OTHERS
end

-- the r, g, b of a text colour: a Color table {r, g, b} from AnimatedText:getColor(), or a palette byte
function L.rgb(colour)
  if type(colour) == 'table' then
    return tonumber(colour.r) or 0, tonumber(colour.g) or 0, tonumber(colour.b) or 0
  end
  local b = tonumber(colour)
  if not b then return 255, 255, 255 end
  b = math.floor(b) % 216
  return math.floor(b / 36) % 6 * 51, math.floor(b / 6) % 6 * 51, b % 6 * 51
end

-- the element a tick colour shows: 'poison' (green: TEXTCOLOR_LIGHTGREEN), 'burn' (orange: TEXTCOLOR_ORANGE) or nil
function L.tickElement(colour)
  local r, g, b = L.rgb(colour)
  if g >= 200 and r <= 102 and b <= 102 then return 'poison' end
  if r >= 200 and g >= 100 and g <= 204 and b <= 60 then return 'burn' end
  return nil
end

-- The pixel font of a number and whether its text turns white: font, white. Nil for a number this table leaves to the
-- stock font (a mode it does not know).
function L.pixelStyle(typeId, mode, colour)
  typeId = tonumber(typeId) or 0
  local F = L.NUMBER_FONTS
  if isHeal(mode) then return F.heal, true end
  if mode == L.MODE.MANA or typeId == L.TYPE.MANA_GAIN or typeId == L.TYPE.MANA_DRAIN then return F.mana, true end
  if L.isExperience(mode) then return F.damage, false end
  if not isDamage(mode) then return nil, false end
  if typeId == L.TYPE.CRITICAL then return F.critical, true end
  if typeId == L.TYPE.CONDITION then
    local e = L.tickElement(colour)
    if e then return F[e], true end
  end
  return F.damage, false
end

-- the switch as g_settings keeps it: on unless set to false
function L.pixelWanted(value)
  if value == nil then return L.PIXEL_DEFAULT end
  return value ~= false and value ~= 'false' and value ~= 0
end

-- What onImpactText does to a number: font (or nil: leave it) and colour (a palette byte, or nil: leave it).
-- `pixel` picks the new fonts, else the fonts of before O877 (L.FONTS); `exists(name)` tells whether the client has
-- the font loaded (a missing pixel font falls back to the old table, so a client without the files looks as before).
function L.styleFor(typeId, mode, colour, pixel, exists)
  if pixel then
    local font, white = L.pixelStyle(typeId, mode, colour)
    if font and (type(exists) ~= 'function' or exists(font)) then
      return font, white and L.WHITE or nil
    end
  end
  return L.fontFor(typeId, exists), nil
end

-- the option "Damage numbers follow the creature" (Options > Interface, `attachedImpactText`): on unless set to false
function L.attachedWanted(value)
  return value ~= false
end
