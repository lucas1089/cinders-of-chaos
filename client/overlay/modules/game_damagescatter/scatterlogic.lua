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
-- side, the side alternating hit by hit on each square (L.nextSide), so stacked hits fan out left and right instead of
-- overlapping; base patch 0241 also stands each number of a square's row on the side of its pull (chaostextrow.h);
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

-- the side of the next hit's pull: -1 (left) or 1 (right), turning over hit by hit (state: any table). With `key` (the
-- square of the hit, L.squareKey) the turn is kept per square (state.sides): one side for the whole client let an area
-- hit on an even number of monsters, or two monsters hit in turn, give each monster the same side on every hit, and
-- base patch 0241 stands every number of a square on the side of its drift. Without a key one turn for all (field side).
L.SIDE_KEEP_MS = 3000 -- a square's turn is forgotten this long after its last hit
L.SIDE_MAX = 64        -- squares kept at most (the oldest go first)

function L.squareKey(pos)
  if type(pos) ~= 'table' or pos.x == nil or pos.y == nil then return nil end
  return tostring(pos.x) .. ',' .. tostring(pos.y) .. ',' .. tostring(pos.z or 0)
end

function L.nextSide(state, key, now)
  if key == nil then
    local side = (state.side == 1) and -1 or 1
    state.side = side
    return side
  end
  local sides = state.sides
  if type(sides) ~= 'table' then
    sides = {}
    state.sides, state.sideCount = sides, 0
  end
  now = tonumber(now) or 0
  local entry = sides[key]
  if entry and now - entry.at > L.SIDE_KEEP_MS then entry = nil end
  local side = (entry and entry.side == 1) and -1 or 1
  if not sides[key] then
    if (state.sideCount or 0) >= L.SIDE_MAX then
      -- forget the squares that went quiet; if none did, the oldest one
      local oldestKey, oldestAt = nil, nil
      for k, e in pairs(sides) do
        if now - e.at > L.SIDE_KEEP_MS then
          sides[k] = nil
          state.sideCount = state.sideCount - 1
        elseif oldestAt == nil or e.at < oldestAt then
          oldestKey, oldestAt = k, e.at
        end
      end
      if state.sideCount >= L.SIDE_MAX and oldestKey then
        sides[oldestKey] = nil
        state.sideCount = state.sideCount - 1
      end
    end
    state.sideCount = (state.sideCount or 0) + 1
  end
  sides[key] = { side = side, at = now }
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
-- and the drift; each new hit on a square pulls to the other side than the hit before it on that square (L.nextSide).
-- Experience floats straight up (sx 0); a critical hit is a little slower and pulls CRIT_DRIFT times further and rises
-- CRIT_RISE times higher. Nil when the settings are off.
function L.pickImpact(group, settings, pos, now, rng, typeId, mode)
  if not settings or not settings.enabled then return nil end
  local same = L.sameGroup(group, pos, now)
  local dx, dy, speed = L.pick(group, settings, pos, now, rng)
  if not same or group.sx == nil then
    group.sx, group.sy = L.rollDrift(settings.level, rng, L.nextSide(group, L.squareKey(pos), now))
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

-- ---------------------------------------------------------------- the number font option (O893)
-- Options > Interface "Number font" (option `numberFont` of base patch 0235, a combo box index): the fonts the floating
-- numbers take. 1 pixel fonts by number type (the O877 table, the default); 2 one pixel font, the damage font in the
-- colour of each number; 3 the large 16 px pixel font for every number in its colour (a critical hit keeps the font's
-- own colours, white text); 4 classic, the fonts of before O877. Only the font changes, never the words or the motion.
L.FONT_MODES = { 'pixel', 'single', 'large', 'classic' }
L.FONT_MODE = { PIXEL = 1, SINGLE = 2, LARGE = 3, CLASSIC = 4 }
L.FONT_MODE_DEFAULT = 1
L.FONT_OPTION = 'numberFont'
-- the combo box texts, in the order of FONT_MODES (tr() keys; pt-BR in client_chaos_locale/pt_br.lua)
L.FONT_MODE_NAMES = { 'Pixel, by type', 'Pixel, one font', 'Pixel, large', 'Classic fonts' }

-- what sets each mode apart, the line under the preview of the Settings window (tr() keys, O1204)
L.FONT_MODE_HINTS = {
  'Each kind of number has its own font and colours.',
  'Every number in the small damage font: only the colour tells them apart.',
  'Every number in the big font of the critical hits.',
  'The plain fonts from before the pixel numbers.',
}

-- The font mode from the option value (an index 1..4, a mode name, or nil when the client has no base patch 0235) and
-- the O877 switch of g_settings (`legacyPixel`, read only when the option is missing: off gives classic).
function L.fontMode(value, legacyPixel)
  local n = tonumber(value)
  if n and n == n and n == math.floor(n) and L.FONT_MODES[n] then return n end
  if type(value) == 'string' then
    for i, name in ipairs(L.FONT_MODES) do
      if name == value then return i end
    end
  end
  if value == nil and legacyPixel ~= nil and not L.pixelWanted(legacyPixel) then return L.FONT_MODE.CLASSIC end
  return L.FONT_MODE_DEFAULT
end

-- What onImpactText does to a number in a font mode: font (or nil: leave it) and colour (a palette byte, or nil: keep
-- the server's). A pixel font the client has not loaded falls back to the classic table.
function L.styleForMode(fontMode, typeId, mode, colour, exists)
  fontMode = L.fontMode(fontMode)
  if fontMode == L.FONT_MODE.CLASSIC then return L.fontFor(typeId, exists), nil end
  if fontMode == L.FONT_MODE.PIXEL then return L.styleFor(typeId, mode, colour, true, exists) end
  local typed = L.pixelStyle(typeId, mode, colour)
  if not typed then return L.fontFor(typeId, exists), nil end
  local font, white = L.NUMBER_FONTS.damage, false
  if fontMode == L.FONT_MODE.LARGE then
    font, white = L.NUMBER_FONTS.critical, (tonumber(typeId) == L.TYPE.CRITICAL and isDamage(mode))
  end
  if type(exists) == 'function' and not exists(font) then return L.fontFor(typeId, exists), nil end
  return font, white and L.WHITE or nil
end

-- The preview row of the option: a sample of each kind of number (text, type, mode, the server's palette colour).
-- The base row shows the numbers only; the Settings window writes the label (a tr() key) under each (O1204).
L.PREVIEW = {
  { text = '1234', label = 'Damage', typeId = 0, mode = 21, colour = 180 }, -- a plain hit (red)
  { text = '2580', label = 'Critical hit', typeId = 1, mode = 21, colour = 180 }, -- a critical hit
  { text = '350', label = 'Healing', typeId = 0, mode = 23, colour = 30 },   -- a heal
  { text = '120', label = 'Mana', typeId = 4, mode = 41, colour = 5 },    -- mana
  { text = '45', label = 'Poison', typeId = 2, mode = 21, colour = 30 },    -- a poison tick
  { text = '60', label = 'Burn', typeId = 2, mode = 21, colour = 198 },   -- a burn tick
}
-- the font the client draws an animated text in when nobody sets one (the stock number font)
L.STOCK_FONT = 'verdana-11px-rounded'

-- the colour of a palette byte as '#rrggbb'
function L.hex(colour)
  local r, g, b = L.rgb(colour)
  return string.format('#%02x%02x%02x', r, g, b)
end

-- The rows of the preview for a font mode: { text, font, colour = '#rrggbb' } each; a number left to the stock font
-- gets STOCK_FONT (nil when the client has not loaded it either).
function L.previewRows(fontMode, exists)
  local rows = {}
  for _, s in ipairs(L.PREVIEW) do
    local font, colour = L.styleForMode(fontMode, s.typeId, s.mode, s.colour, exists)
    if not font and (type(exists) ~= 'function' or exists(L.STOCK_FONT)) then font = L.STOCK_FONT end
    rows[#rows + 1] = { text = s.text, label = s.label, font = font, colour = L.hex(colour or s.colour) }
  end
  return rows
end
