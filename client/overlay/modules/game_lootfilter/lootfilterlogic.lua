-- Loot filter rules on the client (no client API, tested by lootfilter_test.lua). Mirror of the server's
-- server/data/scripts/chaos/lootfilter_core.lua (classify, color, label): keep both in step. The server stays the
-- authority for autoloot and click-to-loot; the client uses these rules only to draw.
-- info = {r = rarity 0 or an id (1 2 3 4 5 10; an old item 1..15), u = unique (0/1 or bool), o = orb (0/1 or bool), g = category, nm = name, c = count,
--         t = the best modifier tier on it (1..8, nil = none), il = item level}
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

LootFilterLogic = {}
local L = LootFilterLogic

-- One run per key while one is pending: a burst of calls (one container packet per item of a big Auto Seller sale or
-- Loot Bag sort, each calling onSizeChange and onRemoveItem) becomes one scheduled run. schedule(fn) puts fn on the
-- event queue (addEvent in the client). Returns request(key, fn): true when it scheduled a run, false when one for
-- that key was already pending (that run reads the state when it runs, so it sees every change).
function L.coalescer(schedule)
  local pending = {}
  return function(key, fn)
    if pending[key] then return false end
    pending[key] = true
    schedule(function()
      pending[key] = nil
      fn()
    end)
    return true
  end
end

-- The seven rarities (server/data/lib/chaos_rarity.lua): an item carries the id 1 Common, 2 Uncommon, 3 Magic, 4 Rare,
-- 5 Legendary or 10 Divine (Unique is the unique flag). An item saved before the seven rarities may carry 6 .. 9 (they
-- became Legendary) or 11 .. 15 (Divine), so L.RARITY has a row for every id 1 .. 15; L.RARITY_IDS are the ids of today, in
-- order, for the lists the player picks from.
local COMMON = { name = 'Common', color = '#c8c8c8' }
local UNCOMMON = { name = 'Uncommon', color = '#5ccf5c' }
local MAGIC = { name = 'Magic', color = '#4a90ff' }
local RARE = { name = 'Rare', color = '#a35cf0' }
local LEGENDARY = { name = 'Legendary', color = '#ffd040' }
local DIVINE = { name = 'Divine', color = '#c8e8ff' }
L.RARITY = {
  [1] = COMMON, [2] = UNCOMMON, [3] = MAGIC, [4] = RARE,
  [5] = LEGENDARY, [6] = LEGENDARY, [7] = LEGENDARY, [8] = LEGENDARY, [9] = LEGENDARY,
  [10] = DIVINE, [11] = DIVINE, [12] = DIVINE, [13] = DIVINE, [14] = DIVINE, [15] = DIVINE,
}
L.RARITY_IDS = { 1, 2, 3, 4, 5, 10 }
L.MAX_RARITY = 10
-- O749: the old Rarity Autoloot floor cap (retired by O869, kept for a saved value)
L.LOOT_FROM_MAX = 4

-- the id of today's rarity for any id (0 stays 0; an id above 15 is the highest)
function L.canon(id)
  id = math.floor(tonumber(id) or 0)
  if id <= 0 then return 0 end
  if id > 15 then return L.MAX_RARITY end
  local row = L.RARITY[id]
  for _, c in ipairs(L.RARITY_IDS) do
    if L.RARITY[c] == row then return c end
  end
  return 0
end
L.MAX_TIER = 8
L.UNIQUE_COLOR = '#e07b24'
L.ORB_COLOR = '#4fd8d0'
L.CATEGORIES = { 'equipment', 'currency', 'supplies', 'other' }
L.CATEGORY_NAMES = { equipment = 'Equipment', currency = 'Currency (orbs, coins)', supplies = 'Supplies (potions, runes)', other = 'Other' } -- tr() of a value where shown

local function flag(v)
  return v == true or v == 1 or v == '1'
end

-- O869 (owner 2026-12-05, the lean loot chain): one action per item row, free for everyone. Mirror of lootfilter_core.lua
-- F.ROUTE_ROWS / F.ACTIONS / F.ROUTE_DEFAULTS / F.routeRow / F.routeOf: keep both in step. The server decides; the client
-- draws the combos and dims a hidden row.
local ALL5 = { hide = true, show = true, loot = true, explode = true, sell = true }
L.ROUTE_ROWS = {
  { key = 'supplies', name = 'Supplies (potions, runes, food)', allow = ALL5 },
  { key = 'materials', name = 'Crafting materials, gems, keys', allow = ALL5 },
  { key = 'orbs', name = 'Orbs', allow = { hide = true, show = true, loot = true, explode = true } },
  { key = 'other', name = 'Other loot', allow = ALL5 },
  { key = 'common', rank = 1, name = 'Common gear', allow = ALL5 },
  { key = 'uncommon', rank = 2, name = 'Uncommon gear', allow = ALL5 },
  { key = 'magic', rank = 3, name = 'Magic gear', allow = ALL5 },
  { key = 'rare', rank = 4, name = 'Rare gear', allow = ALL5 },
}
L.ACTIONS = { 'hide', 'show', 'loot', 'explode', 'sell' }
L.ACTION_NAMES = { hide = 'Hide', show = 'Show', loot = 'Autoloot', explode = 'Explode', sell = 'Sell' } -- tr() where shown
L.ROUTE_DEFAULTS = { supplies = 'show', materials = 'loot', orbs = 'loot', other = 'show', common = 'show', uncommon = 'show',
  magic = 'show', rare = 'show' }

function L.routeDefaults()
  local out = {}
  for _, r in ipairs(L.ROUTE_ROWS) do out[r.key] = L.ROUTE_DEFAULTS[r.key] end
  return out
end

-- every row present; an action the row does not allow is its default
function L.sanitizeRoutes(t)
  local out = L.routeDefaults()
  if type(t) ~= 'table' then return out end
  for _, r in ipairs(L.ROUTE_ROWS) do
    local a = t[r.key]
    if type(a) == 'string' and r.allow[a] then out[r.key] = a end
  end
  return out
end

-- the allowed actions of a row, in L.ACTIONS order (the combo's options)
function L.routeActions(key)
  local out = {}
  for _, r in ipairs(L.ROUTE_ROWS) do
    if r.key == key then
      for _, a in ipairs(L.ACTIONS) do
        if r.allow[a] then out[#out + 1] = a end
      end
    end
  end
  return out
end

-- the rank of a rarity id: 1..5, Divine 6
function L.rank(id)
  local c = L.canon(id)
  return c == 10 and 6 or c
end

-- the route row of a wire row: 'gold' | 'fixed' (always flies) | a key of L.ROUTE_ROWS
function L.routeRow(info)
  if type(info) ~= 'table' then return 'other' end
  if flag(info.gd) then return 'gold' end
  local rank = L.rank(info.r)
  if flag(info.u) or flag(info.st) or flag(info.cd) or (info.g == 'equipment' and rank >= 5) then return 'fixed' end
  if flag(info.o) then return 'orbs' end
  if flag(info.m) then return 'materials' end
  if info.g == 'equipment' then
    if rank <= 1 then return 'common' end
    return L.ROUTE_ROWS[4 + rank].key
  end
  if info.g == 'supplies' then return 'supplies' end
  if info.g == 'currency' then return 'orbs' end
  return 'other'
end

function L.routeOf(info, routes)
  local row = L.routeRow(info)
  if row == 'gold' then return 'loot' end
  if row == 'fixed' then return 'explode' end
  return (routes and routes[row]) or L.ROUTE_DEFAULTS[row] or 'show'
end

function L.defaults()
  return { highlight = 3, dim = 0, lootMin = 0, lootFrom = 0,
    show = { equipment = true, currency = true, supplies = true, other = true }, icons = true, notify = true, tier = 0,
    routes = L.routeDefaults() }
end

-- settings as received from the server (JSON), with every field present
function L.normalize(s)
  local d = L.defaults()
  if type(s) ~= 'table' then return d end
  local out = { show = {} }
  for _, k in ipairs({ 'highlight', 'dim', 'lootMin', 'lootFrom' }) do
    local v = tonumber(s[k])
    out[k] = v and L.canon(math.max(0, v)) or d[k] -- a threshold saved with an old id (6 .. 15) is the rarity it became
  end
  out.lootFrom = math.min(L.LOOT_FROM_MAX, out.lootFrom) -- O749: a floor above Rare is Rare
  out.routes = L.sanitizeRoutes(s.routes)
  local show = type(s.show) == 'table' and s.show or {}
  for _, c in ipairs(L.CATEGORIES) do
    out.show[c] = show[c] ~= false
  end
  out.icons = s.icons ~= false
  out.notify = s.notify ~= false
  local t = tonumber(s.tier)
  out.tier = t and t == t and math.max(0, math.min(L.MAX_TIER, math.floor(t))) or d.tier
  return out
end

function L.classify(info, s)
  if flag(info.u) or flag(info.o) then
    return 'highlight'
  end
  if s.routes and L.routeOf(info, s.routes) == 'hide' then
    return 'dim' -- O869: a row the filter hides stays in the loot bag, dimmed
  end
  local category = info.g or 'other'
  local shown = not (s.show and s.show[category] == false)
  if category == 'equipment' then
    local r = L.canon(info.r)
    if s.highlight > 0 and r >= s.highlight then return 'highlight' end
    if (s.tier or 0) > 0 and (tonumber(info.t) or 0) >= s.tier then return 'highlight' end
    if not shown or r < s.dim then return 'dim' end
    return 'normal'
  end
  return shown and 'normal' or 'dim'
end

-- Does a peek row describe the item now in the slot? The rows are kept by slot index until the next peek answers
-- (60 ms plus the round trip, or never when a request is dropped), and the slots shift when an item leaves. A match on
-- the client id alone gave the next copy of the same item the old row (owner 2026-11-02: a plain Nightmare Blade in a
-- Legendary one's slot wore the gold frame). With the item custom attributes (feature 126, attrsOn) the item says its
-- own rarity (key 1) and unique flag (key 4): a row that disagrees belongs to another item. Without them, the id only.
function L.rowFits(row, item, attrsOn)
  if type(row) ~= 'table' or not item then return false end
  local okId, id = pcall(function() return item:getId() end)
  if not okId or tonumber(row.id) == nil or tonumber(row.id) ~= tonumber(id) then return false end
  if not attrsOn or not item.getCustomAttribute then return true end
  local function attr(key)
    local ok, v = pcall(item.getCustomAttribute, item, key)
    return ok and tonumber(v) or 0
  end
  if L.canon(row.r) ~= L.canon(attr(1)) then return false end
  return flag(row.u) == (attr(4) > 0)
end

function L.color(info)
  if flag(info.u) then return L.UNIQUE_COLOR end
  local r = L.RARITY[tonumber(info.r) or 0]
  if r then
    local acc = rawget(_G, 'ChaosAccess') -- the Accessibility palettes (client_chaos_access, O876)
    if type(acc) == 'table' and acc.rarity then return acc.rarity(info.r, r.color) end
    return r.color
  end
  if flag(info.o) then return L.ORB_COLOR end
  return nil
end

-- How a highlighted slot glows. 'soft' for orbs: a thin, faint ring on the slot edge only
-- (images/lf_glow_soft.png), no extra frame, so the orb sprite stays clear (owner request
-- 2026-10-21: the bright teal glow hid the orb). 'glow' for gear and uniques: the soft wide
-- glow (images/lf_glow.png) as before.
function L.glowStyle(info)
  if flag(info.u) or L.RARITY[tonumber(info.r) or 0] then return 'glow' end
  if flag(info.o) then return 'soft' end
  return 'glow'
end

function L.rarityName(r)
  local e = L.RARITY[tonumber(r) or 0]
  return e and tr(e.name) or nil
end

function L.label(info)
  local name = info.nm or 'item'
  if flag(info.u) then return '[' .. tr('Unique') .. '] ' .. name end
  local r = L.rarityName(info.r)
  if r then return '[' .. r .. '] ' .. name end
  return name
end

-- tooltip text of a loot channel icon
function L.tooltip(info)
  local count = tonumber(info.c) or 1
  local lines = { (count > 1 and (count .. 'x ') or '') .. L.label(info) }
  if type(info.x) == 'string' and info.x ~= '' then
    lines[#lines + 1] = info.x -- item level and the modifiers with their tiers (server lootfilter.lua)
  end
  local left = tonumber(info.left)
  if left and left <= 0 then
    lines[#lines + 1] = tr('Looted (or gone)')
  else
    if left and left < count then lines[#lines + 1] = tr('%s left in the corpse', left) end
    lines[#lines + 1] = count > 1 and tr('Click: loot all   Shift+click: loot one') or tr('Click: loot')
  end
  return table.concat(lines, '\n')
end

-- threshold combo text: 0 = Off, else "<Name>+"
function L.thresholdText(v, offText)
  local r = L.RARITY[v]
  if not r then return offText or 'Off' end
  return tr(r.name) .. '+'
end

-- keep at most `max` entries of an ordered list of keys; returns the keys dropped from the front
function L.trim(list, max)
  local dropped = {}
  while #list > max do
    dropped[#dropped + 1] = table.remove(list, 1)
  end
  return dropped
end

-- "HH:MM:SS" of a unix time
function L.clock(t)
  return os.date('%H:%M:%S', t)
end

-- ---------------------------------------------------------------- loot feed rows (icons only)
-- A row is the killed monster's icon followed by the item icons; no text. The server sends the monster's look
-- (kill.look, lootfilter_core.lua F.look) in the outfit names the client's UICreature takes.
local OUTFIT_FIELDS = { type = 65535, auxType = 65535, head = 255, body = 255, legs = 255, feet = 255, addons = 3 }

-- the outfit table for UICreature:setOutfit, or nil when there is nothing to draw
function L.outfit(look)
  if type(look) ~= 'table' then return nil end
  local out = {}
  for k, max in pairs(OUTFIT_FIELDS) do
    local v = tonumber(look[k]) or 0
    v = math.floor(v)
    out[k] = (v == v and v >= 0 and v <= max) and v or 0
  end
  if out.type == 0 and out.auxType == 0 then return nil end
  if type(look.shader) == 'string' and look.shader ~= '' then out.shader = look.shader end
  return out
end

-- tooltip of the monster icon: its name and the kill time
function L.killTip(name, t, empty)
  local lines = { (type(name) == 'string' and name ~= '') and name or tr('Unknown creature'), tr('Killed at %s', L.clock(t)) }
  if empty then lines[#lines + 1] = tr('Nothing to loot') end
  return table.concat(lines, '\n')
end

-- what one row draws: {k, outfit, tip, empty, items = [info in the server's order, every n set]}; nil without a kill id
function L.feedRow(data, now)
  if type(data) ~= 'table' then return nil end
  local k = tonumber(data.k)
  if not k then return nil end
  local items = {}
  if type(data.items) == 'table' then
    for _, info in ipairs(data.items) do
      if type(info) == 'table' then
        info.n = tonumber(info.n) or (#items + 1)
        items[#items + 1] = info
      end
    end
  end
  local empty = #items == 0
  return { k = k, outfit = L.outfit(data.look), tip = L.killTip(data.m, now, empty), empty = empty, items = items }
end

-- the count an item icon shows (what is left in the corpse; the dropped count once all of it is gone) and whether it is gone
function L.iconCount(info)
  local count = tonumber(info.c) or 1
  local left = tonumber(info.left) or count
  return left > 0 and left or count, left <= 0
end

-- ---------------------------------------------------------------- rule counters and sounds
-- Mirror of lootfilter_core.lua F.RULES / F.SOUNDS / F.pickSound. The server counts (kill.hits, counts) and saves the
-- sound settings; the client plays the sound of a kill and draws the counters.
L.RULES = {
  { key = 'unique', name = 'Uniques', color = '#e07b24' },
  { key = 'power', name = 'Legendary powers', color = '#ffd040' },
  { key = 'rarity', name = 'Rarity glow', color = '#a35cf0' },
  { key = 'tier', name = 'Modifier tier', color = '#4a90ff' },
  { key = 'orb', name = 'Orbs', color = '#4fd8d0' },
}
-- id -> file (/modules/game_lootfilter/sounds/<key>.ogg); 0 = none
L.SOUNDS = {
  { key = 'chime', name = 'Chime' },
  { key = 'bell', name = 'Bell' },
  { key = 'ping', name = 'Ping' },
  { key = 'drum', name = 'Drum' },
  { key = 'fanfare', name = 'Fanfare' },
}
L.SOUND_DIR = '/modules/game_lootfilter/sounds/'

function L.soundDefaults()
  return { rules = { unique = 5, power = 1, rarity = 0, tier = 0, orb = 0 }, vol = 70, mute = false, hunt = true }
end

-- the sound settings as received from the server (or edited in the window), every field present and in range
function L.normalizeSound(t)
  local d = L.soundDefaults()
  if type(t) ~= 'table' then return d end
  local out = { rules = {}, vol = d.vol, mute = flag(t.mute), hunt = t.hunt == nil and d.hunt or flag(t.hunt) }
  local rules = type(t.rules) == 'table' and t.rules or {}
  for _, r in ipairs(L.RULES) do
    local v = tonumber(rules[r.key])
    if v == nil or v ~= v then
      out.rules[r.key] = d.rules[r.key]
    else
      v = math.floor(v)
      out.rules[r.key] = (v >= 0 and v <= #L.SOUNDS) and v or 0
    end
  end
  local vol = tonumber(t.vol)
  if vol and vol == vol then out.vol = math.max(0, math.min(100, math.floor(vol))) end
  return out
end

-- every rule present (0 when nothing counted)
function L.counts(c)
  local out = {}
  for _, r in ipairs(L.RULES) do
    local v = tonumber(type(c) == 'table' and c[r.key] or nil) or 0
    out[r.key] = v > 0 and math.floor(v) or 0
  end
  return out
end

-- the file and the gain (0..1) a kill plays, or nil: the first rule in L.RULES order that matched and has a sound
function L.pickSound(hits, snd)
  if type(snd) ~= 'table' or snd.mute or (tonumber(snd.vol) or 0) <= 0 or type(hits) ~= 'table' then return nil end
  for _, r in ipairs(L.RULES) do
    local id = tonumber(snd.rules and snd.rules[r.key]) or 0
    local s = L.SOUNDS[id]
    if s and (tonumber(hits[r.key]) or 0) > 0 then
      return L.SOUND_DIR .. s.key .. '.ogg', math.max(0, math.min(1, (tonumber(snd.vol) or 0) / 100)), r.key
    end
  end
  return nil
end

-- the file of one sound id (the window's play button), or nil for none
function L.soundFile(id)
  local s = L.SOUNDS[tonumber(id) or 0]
  return s and (L.SOUND_DIR .. s.key .. '.ogg') or nil
end

local function lnum(text) local c = rawget(_G, 'ChaosLocale') if c and c.localize then return c.localize(text) end return text end
-- 1234567 -> "1,234,567"
function L.number(n)
  local s = tostring(math.floor(tonumber(n) or 0))
  local out = s:reverse():gsub('(%d%d%d)', '%1,'):reverse()
  if out:sub(1, 1) == ',' then out = out:sub(2) end
  return lnum(out)
end

-- the counter line of a rule in the window
function L.countLine(counts, key)
  local s = counts and counts.session and tonumber(counts.session[key]) or 0
  local t = counts and counts.total and tonumber(counts.total[key]) or 0
  return tr('Session %s   Total %s', L.number(s), L.number(t))
end

-- the hunt tracker's rows: { {key, name, color, session, total} } (every rule, in order)
function L.huntRows(counts)
  local out = {}
  local s, t = L.counts(counts and counts.session), L.counts(counts and counts.total)
  for _, r in ipairs(L.RULES) do
    out[#out + 1] = { key = r.key, name = r.name, color = r.color, session = s[r.key], total = t[r.key] }
  end
  return out
end

-- The Filter page on a short screen (UI tour 2026-12-10, 960 x 540: the window is made about 476 high, the Preview icons
-- were cut and "Changes are saved..." lay over the Preview heading). A desktop window of 960 x 540 does not take the
-- $mobile rules (a phone's), so lootfilter.lua picks the short layout by the room the screen leaves
-- (ChaosTheme.screenRoom): the Presets heading beside its buttons, no preset caption, the Loot Bag button on the code
-- row, the saved note in the Preview heading's tooltip, smaller gaps. L.FULL_HEIGHT is the window's height in the style.
L.FULL_HEIGHT = 560
function L.shortLayout(room)
  return type(room) == 'number' and room == room and room > 0 and room < L.FULL_HEIGHT
end
-- ---------------------------------------------------------------- the loot feed in its own window (O1217)
L.FEED_NODE = 'chaos_lootfeed' -- g_settings node: { [character] = { detached, x, y, width, height } }
L.FEED_W, L.FEED_H = 260, 190
L.FEED_MIN_W, L.FEED_MIN_H = 130, 90
L.FEED_MAX_W, L.FEED_MAX_H = 700, 600

local function feedNum(v)
  v = tonumber(v)
  if v and v == v and v ~= math.huge and v ~= -math.huge then return math.floor(v) end
  return nil
end

-- the rect of the window inside a parent of pw x ph (x, y from the parent's corner), all of it on screen.
-- No place yet: the left edge, half way down.
function L.feedRect(r, pw, ph)
  r = type(r) == 'table' and r or {}
  pw, ph = feedNum(pw) or 0, feedNum(ph) or 0
  local w = math.max(L.FEED_MIN_W, math.min(L.FEED_MAX_W, feedNum(r.width) or L.FEED_W))
  local h = math.max(L.FEED_MIN_H, math.min(L.FEED_MAX_H, feedNum(r.height) or L.FEED_H))
  if pw > 0 then w = math.min(w, pw) end
  if ph > 0 then h = math.min(h, ph) end
  local x, y = feedNum(r.x) or 12, feedNum(r.y) or math.floor((ph - h) / 2)
  return { x = math.max(0, math.min(pw - w, x)), y = math.max(0, math.min(ph - h, y)), width = w, height = h }
end

function L.feedSettings(node, name)
  local e = type(node) == 'table' and name and node[name] or nil
  if type(e) ~= 'table' then e = {} end
  local x, y = feedNum(e.x), feedNum(e.y)
  if not (x and y) then x, y = nil, nil end
  return { detached = e.detached == true or e.detached == 'true' or e.detached == 1, x = x, y = y,
           width = feedNum(e.width) or L.FEED_W, height = feedNum(e.height) or L.FEED_H }
end

function L.feedStore(node, name, s)
  node = type(node) == 'table' and node or {}
  if not name then return node end
  node[name] = { detached = s.detached == true, x = s.x, y = s.y, width = s.width, height = s.height }
  return node
end

