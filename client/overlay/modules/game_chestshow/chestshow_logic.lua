-- The chest presence (O1032): the rules without client API, tested by chestshow_test.lua with luajit and lua5.3.
-- Pictures: client/tools/gen_chestshow_art.py (the counts and sizes here are the ones it draws; the test reads the files).
--   idle    smoke over every quest, event and Cursed chest in view that the viewer has not opened: the Cursed Chest's smoke and
--           motes rising, in the kind's colour (quest gold, event cyan, Cursed violet); no light column (owner 2026-12-16)
--   label   the chest's name over it ("Baú da Quest", "Baú do Evento", "Baú Amaldiçoado") on the kit's tooltip plate
--   opening a burst on the lid (12 frames), the chest sound, the loot flying out to the player (game_lootburst) and a reveal
--           card with the items in their rarity colours
-- The server (chestshow.lua) sends on opcode 118 (game_chestaura hands the messages on):
--   {action = 'chests', data = {c = [{p = [x, y, z], k = kind, o = 0 | 1}]}}   the chests in view, only when that changed
--   {action = 'chestopen', data = {p, k, r = [{i, n, c, q}], g}}                an opening for this player

ChestShowLogic = {}
local L = ChestShowLogic

L.DEFAULTS = { chestShow = true }
L.OPTION = 'chestShow'

function L.optionOn(value)
  if type(value) == 'boolean' then return value end
  return L.DEFAULTS.chestShow == true
end

-- ---------------------------------------------------------------- the pictures
L.ART = { w = 64, h = 128, footY = 112, footDrop = 4, lidY = 92, bigLidY = 91, tile = 32, idle = 24, idleMs = 100, burst = 12, burstMs = 60 }
L.KINDS = {
  quest = { color = '#ffb627', label = 'Quest Chest', order = 2 },
  event = { color = '#3fd3ff', label = 'Event Chest', order = 1 },
  cursed = { color = '#e0283c', label = 'Cursed Chest', order = 3 },
}
L.MAX_DRAW = 8     -- chest lights on the screen at once, the nearest first
L.RICH_CAP = 5     -- of them, the nearest this many animate; the others hold one frame (no timer work)
L.LABEL_CAP = 3    -- names over the nearest three
L.MAX_LIST = 16    -- entries of a message read
L.REVEAL_MS = 7000 -- the reveal card stays this long
L.FLIGHT_MAX = 8   -- items that fly out of the chest to the player

function L.idlePath(kind)
  return L.KINDS[kind] and ('/modules/game_chestshow/images/idle_' .. kind .. '.png') or nil
end

function L.burstPath(kind)
  return L.KINDS[kind] and ('/modules/game_chestshow/images/burst_' .. kind .. '.png') or nil
end

-- the owner's elemental chests of pair 122 (client/tools/sprites/gen_elemental_chests.py, 2026-12-17): client id -> its key.
-- Opening one plays its own strip over it: images/open_KEY.png, OPEN.frames frames of 64 x 128 at OPEN.ms (the lid lifts in three
-- frames, the open chest with particles rising, the lid back down); the 2 x 2 chest sits on rows 60..123 of a frame.
L.ELEMENTAL = { [48485] = 'void', [48486] = 'frost', [48487] = 'verdant', [48488] = 'shadow', [48489] = 'ember' }
L.OPEN = { frames = 17, ms = 100 }

function L.elementalKey(id)
  return L.ELEMENTAL[tonumber(id) or -1]
end

function L.openPath(key)
  return key and ('/modules/game_chestshow/images/open_' .. key .. '.png') or nil
end

-- the frame of the opening `age` ms after it started, nil when it is over
function L.openFrame(age)
  age = math.max(0, tonumber(age) or 0)
  local f = math.floor(age / L.OPEN.ms)
  if f >= L.OPEN.frames then return nil end
  return f
end

function L.clip(i)
  return string.format('%d 0 %d %d', i * L.ART.w, L.ART.w, L.ART.h)
end

-- the idle frame at a time: every chest of a kind in step
function L.idleFrame(nowMs)
  return math.floor((tonumber(nowMs) or 0) / L.ART.idleMs) % L.ART.idle
end

-- the burst frame `age` ms after the opening, nil when it is over
function L.burstFrame(age)
  age = tonumber(age) or 0
  if age < 0 then age = 0 end
  local f = math.floor(age / L.ART.burstMs)
  if f >= L.ART.burst then return nil end
  return f
end

-- size and margins of a chest light over a tile of tw x th screen px (Tile:addOverlayWidget, base patch 0041, draws in screen
-- pixels with the widget's centre at the tile's top left + spriteSize + margins; the same rule as game_lootbeams' LB.box).
-- big: a 2 x 2 chest, which the engine draws up and left of its tile: the light is 1.25 times as big, centred on the tile's
-- corner. Returns width, height, marginLeft, marginTop and the scale.
function L.box(tw, th, spr, big)
  local a = L.ART
  tw, th = tonumber(tw) or 64, tonumber(th) or 64
  if tw <= 0 then tw = 64 end
  if th <= 0 then th = 64 end
  spr = tonumber(spr) or 32
  if spr <= 0 then spr = 32 end
  local f = big and 1.25 or 1
  local sx, sy = tw / a.tile * f, th / a.tile * f
  local lift = (a.footY - a.h / 2 - a.footDrop) * sy
  local shift = big and 0.5 or 0
  local function rnd(v) return math.floor(v + 0.5) end
  return rnd(a.w * sx), rnd(a.h * sy), rnd(tw / 2 - spr - shift * tw), rnd(th / 2 - spr - lift - shift * th), sy
end

-- the opening strip over a 2 x 2 elemental chest: the light's box at its own scale, half a tile to the left (the engine draws
-- a 2 x 2 item up and to the left of its tile; the strip already holds the chest half a tile higher)
function L.openBox(tw, th, spr)
  local width, height, ml, mt, sy = L.box(tw, th, spr, false)
  tw = tonumber(tw) or 64
  if tw <= 0 then tw = 64 end
  return width, height, ml - math.floor(tw / 2 + 0.5), mt, sy
end

-- the name stands LABEL_GAP screen px over the closed chest (O1231): the bottom margin of the label inside the light's widget
-- of `height` px at scale sy. Its bottom edge is held, not its top: the plate keeps its size at every zoom, the chest does not.
-- lidY / bigLidY: the row of a frame where a one-tile chest's tile starts, and where the tallest 2 x 2 chest of pair 122 starts
-- (its art leaves 11 to 14 empty rows of 64 at the top).
L.LABEL_GAP = 4
function L.labelBottom(height, sy, big)
  local lid = (big and L.ART.bigLidY or L.ART.lidY) * (tonumber(sy) or 1)
  return math.floor(height - lid + L.LABEL_GAP + 0.5)
end

-- ---------------------------------------------------------------- the messages
local function pos3(v)
  if type(v) ~= 'table' then return nil end
  local x, y, z = tonumber(v[1] or v.x), tonumber(v[2] or v.y), tonumber(v[3] or v.z)
  if not x or not y or not z then return nil end
  return { x = math.floor(x), y = math.floor(y), z = math.floor(z) }
end
L.pos3 = pos3

function L.key(p)
  return p.x .. ',' .. p.y .. ',' .. p.z
end

-- 'chests' -> {[key] = {pos, kind, opened}}, or nil for another message
function L.parseChests(msg)
  if type(msg) ~= 'table' or msg.action ~= 'chests' then return nil end
  local data = type(msg.data) == 'table' and msg.data or {}
  local out, n = {}, 0
  for _, e in ipairs(type(data.c) == 'table' and data.c or {}) do
    if n >= L.MAX_LIST then break end
    local p = type(e) == 'table' and pos3(e.p) or nil
    if p and L.KINDS[e.k] then
      out[L.key(p)] = { pos = p, kind = e.k, opened = tonumber(e.o) == 1 }
      n = n + 1
    end
  end
  return out
end

L.RARITY_ORDER = { 'common', 'uncommon', 'magic', 'rare', 'legendary', 'divine', 'set', 'unique' }
local KNOWN = {}
for i, k in ipairs(L.RARITY_ORDER) do KNOWN[k] = i end
-- the kit's rarity colours (kit_tokens.lua, docs/UI_DESIGN_SYSTEM.md); ChaosKit wins when it is loaded (the colour-blind palettes)
L.RARITY_COLOR = { common = '#c8c8c8', uncommon = '#5ccf5c', magic = '#4a90ff', rare = '#a35cf0', legendary = '#ffd040',
  divine = '#c8e8ff', unique = '#e07b24', set = '#58c878' }

function L.rarityColor(q)
  local kit = rawget(_G, 'ChaosKit')
  local c = type(kit) == 'table' and type(kit.color) == 'function' and kit.color('rarity.' .. tostring(q)) or nil
  if type(c) == 'string' then return c end
  return L.RARITY_COLOR[q] or L.RARITY_COLOR.common
end

-- 'chestopen' -> {pos, kind, rows = [{id, name, count, rarity}], gold}, or nil
function L.parseOpen(msg)
  if type(msg) ~= 'table' or msg.action ~= 'chestopen' then return nil end
  local data = type(msg.data) == 'table' and msg.data or {}
  local p = pos3(data.p)
  if not p or not L.KINDS[data.k] then return nil end
  local rows = {}
  for _, r in ipairs(type(data.r) == 'table' and data.r or {}) do
    if #rows >= 12 then break end
    if type(r) == 'table' and type(r.n) == 'string' and r.n ~= '' then
      rows[#rows + 1] = { id = math.floor(tonumber(r.i) or 0), name = r.n:sub(1, 40),
        count = math.max(1, math.floor(tonumber(r.c) or 1)), rarity = KNOWN[r.q] and r.q or 'common' }
    end
  end
  return { pos = p, kind = data.k, rows = rows, gold = math.max(0, math.floor(tonumber(data.g) or 0)) }
end

-- the loot burst's group of a rarity (game_lootburst colours its flight by it; nil is a plain flight)
L.BURST_GROUP = { legendary = 'orange', divine = 'divine', set = 'set', unique = 'unique' }

-- the flights for game_lootburst: the items leave the chest one after another and land on the player's tile
function L.flights(open, playerPos)
  if not open or type(playerPos) ~= 'table' or playerPos.z ~= open.pos.z then return nil end
  local f = {}
  for i, r in ipairs(open.rows) do
    if #f >= L.FLIGHT_MAX then break end
    if r.id > 0 then
      f[#f + 1] = { id = r.id, c = r.count, to = { playerPos.x, playerPos.y, playerPos.z }, d = 120 + (i - 1) * 90, fl = 520,
        g = L.BURST_GROUP[r.rarity] }
    end
  end
  if #f == 0 then return nil end
  return { o = { open.pos.x, open.pos.y, open.pos.z }, f = f }
end

-- ---------------------------------------------------------------- which chests draw
-- the lights to show: chests = {[key] = {pos, kind, opened}} -> the unopened ones on the player's floor, nearest first (ties by
-- key, so the choice does not flicker), at most MAX_DRAW; each {key, pos, kind, rich, label}
function L.pick(chests, playerPos)
  if type(playerPos) ~= 'table' then return {} end
  local list = {}
  for key, c in pairs(chests or {}) do
    if not c.opened and c.pos.z == playerPos.z then
      list[#list + 1] = { key = key, pos = c.pos, kind = c.kind,
        dist = math.max(math.abs(c.pos.x - playerPos.x), math.abs(c.pos.y - playerPos.y)) }
    end
  end
  table.sort(list, function(a, b)
    if a.dist ~= b.dist then return a.dist < b.dist end
    return a.key < b.key
  end)
  local out = {}
  for i = 1, math.min(L.MAX_DRAW, #list) do
    local e = list[i]
    e.rich = i <= L.RICH_CAP
    e.label = i <= L.LABEL_CAP
    out[i] = e
  end
  return out
end

-- the floor aura of game_chestaura under a chest: the smoke of the pair 122 looks (quest_smoke under the gilded quest chest,
-- event_smoke under the rune-bound event chest, cursed_smoke under the Cursed Chest) and the gold sigil of the old reward chest
-- stay; an event chest on an older look (the reward chest or the big gold chest) wears this module's smoke only; an opened chest
-- no aura at all. art: the aura strip game_chestaura draws on the chest's tile (ChestAuraLogic.CHESTS[id].art), or nil
L.OWN_SMOKE = { quest_smoke = true, event_smoke = true }

function L.muteAura(c, art)
  if c.opened then return true end
  return c.kind == 'event' and not L.OWN_SMOKE[art]
end

-- the reveal card's lines: {title, rows = [{id, name, count, color}], gold}
function L.reveal(open)
  if not open then return nil end
  local def = L.KINDS[open.kind]
  local rows = {}
  for _, r in ipairs(open.rows) do
    rows[#rows + 1] = { id = r.id, name = r.name, count = r.count, color = L.rarityColor(r.rarity), rarity = r.rarity }
  end
  return { title = def.label, color = def.color, rows = rows, gold = open.gold }
end

-- the reveal card's height: padding, title and separator, a row of 44 px per item, the gold line
function L.revealHeight(rows, goldLine, mobile)
  local row = mobile and 52 or 44
  return 16 + 30 + (tonumber(rows) or 0) * row + (goldLine and 22 or 0) + 4
end

return L
