-- Loot filter: pure logic (no engine calls), shared by lootfilter.lua and server/tests/lootfilter_test.lua.
--   ChaosLootFilter.defaults()               a fresh settings table (see below)
--   ChaosLootFilter.pack(s) / unpack(v)       settings <-> one int32 storage value (unset / negative = defaults)
--   ChaosLootFilter.sanitize(t)               settings from client input (clamped, unknown keys dropped)
--   ChaosLootFilter.applyPreset(name)         settings of a preset ("leveling", "endgame", "strict", "all"), or nil
--   ChaosLootFilter.classify(info, s)         "highlight" | "normal" | "dim" for one item
--   ChaosLootFilter.routeRow / routeOf / decide  O869: the one action of an item in the lean loot chain (hide / show / loot /
--                                             explode / sell); packRoutes / unpackRoutes / sanitizeRoutes; encodeCode / decodeCode
--                                             / extractCode: the shareable filter code "LF1-..."
--   ChaosLootFilter.rayEffect(info, cfg)      effect name of the loot ray for an item, or nil (rayEffects only)
--   ChaosLootFilter.beamCandidate(info, cfg)  may this item give its corpse a loot beam (drawn by the client)
--   ChaosLootFilter.beamItems(entries, left, cfg)  indexes of the tracked entries still inside that may beam
--   ChaosLootFilter.signature(info)           key used to match a tracked entry to an item still in the corpse
--   ChaosLootFilter.reconcile(entries, present)  remaining count per tracked entry, given what the corpse holds now
--   ChaosLootFilter.inReach(from, to, range)  same floor and within range.x / range.y squares
--   ChaosLootFilter.label(info)               "[Legendary] Dawnforged Helmet" / "[Unique] Soulreaper" / "Gold Coin"
--   ChaosLootFilter.ruleHits / countHits      which filter rules (F.RULES) an item / a kill matched (the rule counters)
--   ChaosLootFilter.packSound / unpackSound   sound per rule, volume, mute, hunt tracker flag <-> one int32 storage value
--   ChaosLootFilter.pickSound(hits, snd)      the alert sound of a kill;  resetPlan(scope, rule)  what a reset clears
--   ChaosLootFilter.look(outfit, shaders, fallback) / parseShaders(xml)   the monster icon of a loot row (client outfit table)
-- info = {id, rarity = 0 or a stored id of data/lib/chaos_rarity.lua (1, 2, 3, 4, 5, 10), unique = bool, set = bool (a set piece, O677), orb = bool, power = bool (a legendary power: always glows), category = "equipment"|"currency"|"supplies"|"other", name, count,
--         level = item level, bestTier = the best modifier tier on it (0 = none)}
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosLootFilter = ChaosLootFilter or {}
local F = ChaosLootFilter

if not ChaosRarity then
	dofile("data/lib/chaos_rarity.lua")
end

-- The rarities (data/lib/chaos_rarity.lua): Common, Uncommon, Magic, Rare, Legendary, Divine in rank order (Unique is
-- the unique flag of an item, F.UNIQUE_COLOR). Each row has its stored id; the client module game_lootfilter has the
-- same list. An old item that still carries one of the 15 ids is read as the rarity it became (F.row, ChaosRarity.canon).
F.RARITY = {}
for rank = 1, ChaosRarity.STORED do
	local r = ChaosRarity.list[rank]
	F.RARITY[rank] = {id = r.id, name = r.name, color = r.color}
end
F.MAX_RARITY = F.RARITY[#F.RARITY].id -- 10: the highest stored id; the thresholds below are stored ids too

-- the row of a rarity number (any of the 15 old ids), nil for none
function F.row(rarity)
	local rank = ChaosRarity.rank(rarity)
	return rank > 0 and F.RARITY[rank] or nil
end

-- the stored id of a rarity number (0 = none)
function F.id(rarity)
	local c = ChaosRarity.canon(rarity)
	return c == ChaosRarity.UNIQUE and 0 or c
end
F.UNIQUE_COLOR = "#e07b24"
F.ORB_COLOR = "#4fd8d0"
F.CATEGORIES = {"equipment", "currency", "supplies", "other"}

-- ---------------------------------------------------------------- settings
-- highlight  equipment with rarity >= highlight gets a glow (0 = no rarity glow; uniques and orbs always glow)
-- dim        equipment with rarity < dim is dimmed (0 = nothing dimmed by rarity; rarity 0 = no rarity at all)
-- lootMin    retired (O869: was the Rarity Autoloot's "leave list gear below"); kept in the packed value, read by nothing
-- lootFrom   retired (O869: was the Rarity Autoloot floor, at most F.LOOT_FROM_MAX); kept in the packed value, read by nothing
-- routes     O869: one action per item row (F.ROUTE_ROWS), packed in their own storage (lootfilter_config.lua routeStorage)
-- show       per category; a category switched off is dimmed (equipment at or above `highlight` still glows)
-- icons      the Loot console tab shows item icons (click to loot) instead of the text lines
-- notify     the "Rare drop: [Legendary] ..." line for highlighted items
-- tier       equipment with a modifier of this tier or better glows whatever its rarity (0 = off, 1..8 = T1..T8)
function F.defaults()
	return {highlight = 3, dim = 0, lootMin = 0, lootFrom = 0,
		show = {equipment = true, currency = true, supplies = true, other = true}, icons = true, notify = true, tier = 0,
		routes = F.routeDefaults()}
end
F.MAX_TIER = 8
F.LOOT_FROM_MAX = 4 -- O749 (owner 2026-11-24, "Híbrido"): the Rarity Autoloot floor goes up to Rare (stored id 4) and takes up to Rare

-- O869 (owner 2026-12-05, "lean loot chain"): the presets set the display rules AND the routes (F.ROUTE_ROWS); "hunter" is the old key
-- of "endgame" (a client that kept it still gets a preset)
F.PRESETS = {
	{key = "leveling", name = "Leveling", desc = "Basics and gear up to Magic are looted, junk and Common gear sold, Rare and better fly."},
	{key = "endgame", name = "Endgame", desc = "Rare+ glows; basics looted, junk and gear up to Magic sold for gold, Rare and better fly."},
	{key = "strict", name = "Strict", desc = "Legendary+ glows; basics looted, junk and gear up to Magic hidden, Rare and better fly."},
	{key = "all", name = "Show all", desc = "Only gold is taken: everything else is shown in the bag, Rare and better fly."}
}

function F.applyPreset(name)
	local s = F.defaults()
	if name == "leveling" then
		s.highlight, s.dim = 3, 0
		s.routes = F.sanitizeRoutes({supplies = "loot", materials = "loot", orbs = "loot", other = "sell", common = "sell",
			uncommon = "loot", magic = "loot", rare = "explode"})
		return s
	elseif name == "endgame" or name == "hunter" then
		s.highlight, s.dim = 4, 2
		s.routes = F.sanitizeRoutes({supplies = "loot", materials = "loot", orbs = "loot", other = "sell", common = "sell",
			uncommon = "sell", magic = "sell", rare = "explode"})
		return s
	elseif name == "strict" then
		s.highlight, s.dim = 5, 4
		s.show.supplies, s.show.other = false, false
		s.routes = F.sanitizeRoutes({supplies = "loot", materials = "loot", orbs = "loot", other = "hide", common = "hide",
			uncommon = "hide", magic = "hide", rare = "explode"})
		return s
	elseif name == "all" then
		s.routes = F.sanitizeRoutes({supplies = "show", materials = "show", orbs = "show", other = "show", common = "show",
			uncommon = "show", magic = "show", rare = "explode"})
		return s
	end
	return nil
end

local function clampRarity(v, default)
	v = tonumber(v)
	if not v or v ~= v then
		return default
	end
	v = math.floor(v)
	if v < 0 then
		return 0
	end
	if v > ChaosRarity.MAX_LEGACY then
		return F.MAX_RARITY
	end
	-- a threshold saved before the seven rarities (6 .. 15) means the rarity it became
	return F.id(v)
end

local function bool(v, default)
	if v == nil then
		return default
	end
	return v == true or v == 1 or v == "1" or v == "true"
end

function F.sanitize(t)
	local d = F.defaults()
	if type(t) ~= "table" then
		return d
	end
	local s = {
		highlight = clampRarity(t.highlight, d.highlight),
		dim = clampRarity(t.dim, d.dim),
		lootMin = clampRarity(t.lootMin, d.lootMin),
		lootFrom = math.min(F.LOOT_FROM_MAX, clampRarity(t.lootFrom, d.lootFrom)), -- O749: a floor above Rare saved before is Rare
		show = {},
		icons = bool(t.icons, d.icons),
		notify = bool(t.notify, d.notify),
		tier = math.max(0, math.min(F.MAX_TIER, math.floor(tonumber(t.tier) or d.tier)))
	}
	if s.tier ~= s.tier then
		s.tier = d.tier
	end
	s.routes = F.sanitizeRoutes(t.routes)
	local show = type(t.show) == "table" and t.show or {}
	for _, c in ipairs(F.CATEGORIES) do
		s.show[c] = bool(show[c], true)
	end
	return s
end

-- bits: highlight 0-3, dim 4-7, lootMin 8-11, lootFrom 12-15, show 16-19 (CATEGORIES order), icons 20, notify 21,
-- tier 22-25.
-- Arithmetic only (no bit library: Lua 5.1 and 5.3 both run it). Fits easily in a positive int32 storage value.
function F.pack(s)
	s = F.sanitize(s)
	local v = s.highlight + s.dim * 16 + s.lootMin * 256 + s.lootFrom * 4096
	local bit = 65536
	for _, c in ipairs(F.CATEGORIES) do
		if s.show[c] then
			v = v + bit
		end
		bit = bit * 2
	end
	if s.icons then
		v = v + 1048576
	end
	if s.notify then
		v = v + 2097152
	end
	return v + s.tier * 4194304
end

function F.unpack(v)
	v = tonumber(v)
	if not v or v < 0 or v ~= v then
		return F.defaults()
	end
	v = math.floor(v)
	local function field(shift, size)
		return math.floor(v / shift) % size
	end
	local s = {highlight = field(1, 16), dim = field(16, 16), lootMin = field(256, 16), lootFrom = field(4096, 16), show = {}}
	local bit = 65536
	for _, c in ipairs(F.CATEGORIES) do
		s.show[c] = field(bit, 2) == 1
		bit = bit * 2
	end
	s.icons = field(1048576, 2) == 1
	s.notify = field(2097152, 2) == 1
	s.tier = field(4194304, 16)
	return F.sanitize(s)
end

-- ---------------------------------------------------------------- routes (O869, the lean loot chain)
-- Owner 2026-12-05 (pt-BR, summary): one chain, one decision. Every item of a kill gets ONE action from the filter:
--   hide     stays in the loot bag (the fallback container) and is dimmed
--   show     stays in the loot bag, shown as usual (loot it by hand)
--   loot     autoloot: a carried pouch that collects it, else the backpack; no room = it stays in the bag
--   explode  flies to the ground around the death tile (loot_explosion.lua), with the beams; inside an instance or with the
--            explosion off nothing flies, so it is looted instead (O756)
--   sell     sold at once at the NPC price, the gold to the bank (the Auto Seller's kill sale, folded in); an item no NPC
--            buys, a locked, named or store-bound item is looted instead
-- The rows (one action each). Gold is not a row: every coin goes to the bank (autoloot.lua 2.6). Legendary and Divine gear,
-- set pieces, uniques and cards are not rows either: they always explode (loot_explosion_config.lua alwaysExplode, the
-- owner's floor of O749). The player's own lists still win: an id on the autoloot list is looted, an id on the Auto
-- Seller list is sold (the autoloot list first: a listed item is never destroyed).
local ALL5 = {hide = true, show = true, loot = true, explode = true, sell = true}
F.ROUTE_ROWS = {
	{key = "supplies", name = "Supplies (potions, runes, food)", allow = ALL5},
	{key = "materials", name = "Crafting materials, gems, keys", allow = ALL5},
	{key = "orbs", name = "Orbs", allow = {hide = true, show = true, loot = true, explode = true}}, -- never sold (pouches.lua neverSell)
	{key = "other", name = "Other loot", allow = ALL5},
	{key = "common", rank = 1, name = "Common gear", allow = ALL5},
	{key = "uncommon", rank = 2, name = "Uncommon gear", allow = ALL5},
	{key = "magic", rank = 3, name = "Magic gear", allow = ALL5},
	{key = "rare", rank = 4, name = "Rare gear", allow = ALL5}
}
F.ACTIONS = {"hide", "show", "loot", "explode", "sell"} -- the stored code is the place in this list (0 = the row's default)
F.ACTION_NAMES = {hide = "Hide", show = "Show", loot = "Autoloot", explode = "Explode", sell = "Sell"}
local ACTION_CODE = {}
for i, a in ipairs(F.ACTIONS) do
	ACTION_CODE[a] = i
end

-- Default (owner 2026-12-27, O1195: a new player did not know that orbs must be looted): coins go to the bank, orbs and crafting
-- materials to the backpack, free for everyone; every other row stays in the bag ("show") until the player chooses.
F.ROUTE_DEFAULTS = {supplies = "show", materials = "loot", orbs = "loot", other = "show", common = "show", uncommon = "show",
	magic = "show", rare = "show"}

function F.routeDefaults()
	local out = {}
	for _, r in ipairs(F.ROUTE_ROWS) do
		out[r.key] = F.ROUTE_DEFAULTS[r.key]
	end
	return out
end

function F.routeRowByKey(key)
	for _, r in ipairs(F.ROUTE_ROWS) do
		if r.key == key then
			return r
		end
	end
	return nil
end

-- routes from client input or a code: every row present, an action the row does not allow is its default
function F.sanitizeRoutes(t)
	local out = F.routeDefaults()
	if type(t) ~= "table" then
		return out
	end
	for _, r in ipairs(F.ROUTE_ROWS) do
		local a = t[r.key]
		if type(a) == "number" and a == a then
			a = F.ACTIONS[math.floor(a)]
		end
		if type(a) == "string" and r.allow[a] then
			out[r.key] = a
		end
	end
	return out
end

-- 3 bits per row in F.ROUTE_ROWS order (0 = default); 8 rows = 24 bits, plus ROUTE_MARK: saved with the defaults of O1195, a
-- positive int32 storage value
local ROUTE_MARK = 16777216 -- 2 ^ 24
-- every row "show", without the mark: what a save of the display settings alone wrote before O1195 (nobody chose it)
local OLD_ALL_SHOW = 0
for i = 0, #F.ROUTE_ROWS - 1 do
	OLD_ALL_SHOW = OLD_ALL_SHOW + ACTION_CODE.show * 8 ^ i
end
function F.packRoutes(routes)
	routes = F.sanitizeRoutes(routes)
	local v, mul = ROUTE_MARK, 1
	for _, r in ipairs(F.ROUTE_ROWS) do
		v = v + ACTION_CODE[routes[r.key]] * mul
		mul = mul * 8
	end
	return v
end

function F.unpackRoutes(v)
	v = tonumber(v)
	if not v or v < 0 or v ~= v or v == OLD_ALL_SHOW then
		return F.routeDefaults()
	end
	v = math.floor(v)
	local t, mul = {}, 1
	for _, r in ipairs(F.ROUTE_ROWS) do
		t[r.key] = F.ACTIONS[math.floor(v / mul) % 8] -- 0, 6, 7: nil = the default
		mul = mul * 8
	end
	return F.sanitizeRoutes(t)
end

-- the route row of an item: "gold" | "fixed" (always explodes) | a key of F.ROUTE_ROWS
-- info as F.classify reads it, plus gold = a coin, material = a crafting material / gem / key, card, set
function F.routeRow(info)
	if type(info) ~= "table" then
		return "other"
	end
	if info.gold then
		return "gold"
	end
	local rank = ChaosRarity.rank(info.rarity or 0)
	if info.unique or info.set or info.card or (info.category == "equipment" and rank >= 5) then
		return "fixed"
	end
	if info.orb then
		return "orbs"
	end
	if info.material then
		return "materials"
	end
	if info.category == "equipment" then
		if rank <= 1 then
			return "common" -- gear without a rarity is with the Common gear
		end
		return F.ROUTE_ROWS[4 + rank].key
	end
	if info.category == "supplies" then
		return "supplies"
	end
	if info.category == "currency" then
		return "orbs"
	end
	return "other"
end

-- the action of an item under these routes, before the lists and the place (F.decide): "loot" for gold, "explode" for a
-- fixed item
function F.routeOf(info, routes)
	local row = F.routeRow(info)
	if row == "gold" then
		return "loot"
	end
	if row == "fixed" then
		return "explode"
	end
	return (routes and routes[row]) or F.ROUTE_DEFAULTS[row] or "show"
end

-- THE decision of the lean chain for one item of a kill.
-- ctx = {onLootList = bool, onSellList = bool, explodes = bool (the explosion runs for this corpse: on, a loot bag, not in an
-- instance), sellable = bool (nil = assume yes; false: no NPC buys it, or it is locked, named, store-bound, an orb / gem / key)}
-- Returns "hide" | "show" | "loot" | "explode" | "sell".
function F.decide(info, routes, ctx)
	ctx = ctx or {}
	local row = F.routeRow(info)
	local action
	if row == "gold" then
		return "loot"
	elseif row == "fixed" then
		action = "explode"
	elseif ctx.onLootList then
		action = "loot"
	elseif ctx.onSellList then
		action = "sell"
	else
		action = F.routeOf(info, routes)
	end
	if action == "explode" and not ctx.explodes then
		return "loot" -- nothing flies here (an instance, the explosion off): it is looted, as the pouches did before O749 (O756)
	end
	if action == "sell" and (ctx.sellable == false or info.unique or info.orb) then
		return "loot"
	end
	return action
end

-- ---------------------------------------------------------------- the filter code (share a filter as a short string)
-- "LF1-" .. base64url(payload), payload = display settings (F.pack, 4 bytes, high first), routes (F.packRoutes, 4 bytes),
-- checksum (3 bytes): h = (h * 257 + x) % 16777213 over the characters of "LF1" and every byte before it (the build code's rule,
-- buildshare_core.lua). 11 bytes = 15 characters after "LF1-". The sounds, the counters and the display options (icons, notify)
-- are the importer's own and are not taken from a code.
F.CODE_PREFIX = "LF1"
local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
local B64_DECODE = {}
for i = 1, #B64 do
	B64_DECODE[B64:sub(i, i)] = i - 1
end

local function codeSum(bytes, count)
	local h = 0
	for i = 1, #F.CODE_PREFIX do
		h = (h * 257 + F.CODE_PREFIX:byte(i)) % 16777213
	end
	for i = 1, count do
		h = (h * 257 + bytes[i]) % 16777213
	end
	return h
end

local function put32(bytes, v)
	v = math.floor(v)
	for shift = 3, 0, -1 do
		bytes[#bytes + 1] = math.floor(v / 256 ^ shift) % 256
	end
end

local function b64(bytes)
	local out = {}
	for i = 1, #bytes, 3 do
		local a, b, c = bytes[i], bytes[i + 1], bytes[i + 2]
		local n = a * 65536 + (b or 0) * 256 + (c or 0)
		local chars = b == nil and 2 or (c == nil and 3 or 4)
		for k = 1, chars do
			local index = math.floor(n / 64 ^ (4 - k)) % 64
			out[#out + 1] = B64:sub(index + 1, index + 1)
		end
	end
	return table.concat(out)
end

local function unb64(text)
	local bytes, n, bits = {}, 0, 0
	for i = 1, #text do
		local v = B64_DECODE[text:sub(i, i)]
		if not v then
			return nil
		end
		n = n * 64 + v
		bits = bits + 6
		if bits >= 8 then
			bits = bits - 8
			local p = 2 ^ bits
			bytes[#bytes + 1] = math.floor(n / p) % 256
			n = n % p
		end
	end
	return bytes
end

function F.encodeCode(s)
	s = F.sanitize(s)
	local bytes = {}
	put32(bytes, F.pack(s))
	put32(bytes, F.packRoutes(s.routes))
	local h = codeSum(bytes, #bytes)
	bytes[#bytes + 1] = math.floor(h / 65536) % 256
	bytes[#bytes + 1] = math.floor(h / 256) % 256
	bytes[#bytes + 1] = h % 256
	return F.CODE_PREFIX .. "-" .. b64(bytes)
end

-- the first filter code inside any text (a chat line), or nil
function F.extractCode(text)
	if type(text) ~= "string" then
		return nil
	end
	return text:match(F.CODE_PREFIX .. "%-[%w%-_]+")
end

-- settings (display + routes) of a code, or nil and the reason (English; the glue translates it)
function F.decodeCode(text)
	local code = F.extractCode(text)
	if not code then
		return nil, "That is not a loot filter code."
	end
	local bytes = unb64(code:sub(#F.CODE_PREFIX + 2))
	if not bytes or #bytes ~= 11 then
		return nil, "That loot filter code is damaged."
	end
	local h = codeSum(bytes, 8)
	if bytes[9] ~= math.floor(h / 65536) % 256 or bytes[10] ~= math.floor(h / 256) % 256 or bytes[11] ~= h % 256 then
		return nil, "That loot filter code is damaged."
	end
	local function get32(at)
		return ((bytes[at] * 256 + bytes[at + 1]) * 256 + bytes[at + 2]) * 256 + bytes[at + 3]
	end
	local s = F.unpack(get32(1))
	s.routes = F.unpackRoutes(get32(5))
	return s
end

-- ---------------------------------------------------------------- rules
function F.classify(info, s)
	if info.unique or info.orb or info.power then
		return "highlight"
	end
	if s.routes and F.routeOf(info, s.routes) == "hide" then
		return "dim" -- O869: a row the filter hides is dimmed (it stays in the loot bag, still lootable by hand)
	end
	local category = info.category or "other"
	local shown = not (s.show and s.show[category] == false)
	if category == "equipment" then
		local r = F.id(info.rarity)
		if s.highlight > 0 and r >= s.highlight then
			return "highlight"
		end
		if (s.tier or 0) > 0 and (tonumber(info.bestTier) or 0) >= s.tier then
			return "highlight"
		end
		if not shown or r < s.dim then
			return "dim"
		end
		return "normal"
	end
	return shown and "normal" or "dim"
end

function F.color(info)
	if info.unique then
		return F.UNIQUE_COLOR
	end
	local r = F.row(info.rarity)
	if r then
		return r.color
	end
	if info.orb then
		return F.ORB_COLOR
	end
	return nil
end

-- cfg = {rayUniques = bool, rayMinRarity = n, rayUniqueEffect = name, rayBands = {{from = n, effect = name}, ...}}
function F.rayEffect(info, cfg)
	if info.unique or info.set then -- a set piece rays as a unique does (O677: only Legendary, Divine, set and unique)
		return cfg.rayUniques and cfg.rayUniqueEffect or nil
	end
	local r = F.id(info.rarity)
	if r < 1 or r < math.max(F.BEAM_MIN_RARITY or 5, cfg.rayMinRarity or math.huge) then
		return nil
	end
	local best, bestFrom
	for _, band in ipairs(cfg.rayBands or {}) do
		if r >= band.from and (not bestFrom or band.from > bestFrom) then
			best, bestFrom = band.effect, band.from
		end
	end
	return best
end

-- Loot beams (client game_lootbeams): the client draws a light pillar over a corpse, coloured by the best item still
-- inside that the player's own loot filter makes glow. The server only says which items may beam; the filter, the
-- colour and the look are the client's. Only Legendary and Divine, a set piece and a unique beam (O677, owner 2026-11-19); Common,
-- Uncommon, Magic, Rare and orbs never do, whatever the config says (F.BEAM_MIN_RARITY is the floor of beamMinRarity).
-- cfg = {beamMinRarity = n, beamUniques = bool}
F.BEAM_MIN_RARITY = 5
function F.beamCandidate(info, cfg)
	if type(info) ~= "table" then
		return false
	end
	if info.set then
		return true -- a set piece, whatever its rarity
	end
	if info.unique then
		return cfg.beamUniques ~= false
	end
	if info.power then
		return true -- a legendary power always glows
	end
	if info.orb then
		return false
	end
	local r = F.id(info.rarity)
	return r >= F.BEAM_MIN_RARITY and r >= (tonumber(cfg.beamMinRarity) or F.BEAM_MIN_RARITY)
end

-- entries = {{info, count}, ...} as tracked; left = {remaining count per entry}. Returns {i, ...} in entry order.
function F.beamItems(entries, left, cfg)
	local out = {}
	for i, e in ipairs(entries or {}) do
		if (tonumber(left and left[i]) or 0) > 0 and F.beamCandidate(e.info, cfg) then
			out[#out + 1] = i
		end
	end
	return out
end

-- ---------------------------------------------------------------- tracking
function F.signature(info)
	return string.format("%d:%d:%s", tonumber(info.id) or 0, F.id(info.rarity), info.unique and (info.name or "?") or "")
end

-- entries = {{sig, count}, ...} (the kill as it dropped, in corpse order); present = {[sig] = count still in the corpse}.
-- Identical items are interchangeable, so the earliest entries keep what is left. Returns {remaining, ...}.
function F.reconcile(entries, present)
	local left = {}
	for k, v in pairs(present) do
		left[k] = v
	end
	local out = {}
	for i, e in ipairs(entries) do
		local avail = left[e.sig] or 0
		local take = math.min(e.count or 1, avail)
		out[i] = take
		left[e.sig] = avail - take
	end
	return out
end

-- sightClear (optional): false = a wall, door or bars between them; only the squares next to the player skip it
-- the sweep's decay check (lootfilter.lua): a tracked kill is due when its id falls in this sweep's slot, so each
-- corpse is still checked every `every` sweeps but every sweep takes a share instead of all at once every
-- `every`-th sweep (300 players x 50 tracked kills was 0.2-0.9 s in one task); a kill with a ray is due every sweep
function F.decayDue(id, tick, every, rays)
	every = math.max(1, math.floor(tonumber(every) or 1))
	return rays and true or (tonumber(id) or 0) % every == (tonumber(tick) or 0) % every
end

-- a cheap fingerprint of a corpse's contents: {{id, count}, ...} in container order -> "id:count,..."; the full
-- reconcile (itemInfo of every item) runs only when it differs from the last one seen
function F.fingerprint(items)
	local parts = {}
	for i, it in ipairs(items or {}) do
		parts[i] = tostring(it[1]) .. ":" .. tostring(it[2])
	end
	return table.concat(parts, ",")
end

function F.inReach(from, to, range, sightClear)
	if not from or not to or from.z ~= to.z then
		return false
	end
	local dx, dy = math.abs(from.x - to.x), math.abs(from.y - to.y)
	if sightClear == false and (dx > 1 or dy > 1) then
		return false
	end
	return dx <= range.x and dy <= range.y
end

function F.label(info)
	local name = info.name or "item"
	if info.unique then
		return "[Unique] " .. name
	end
	local r = F.row(info.rarity)
	if r then
		return "[" .. r.name .. "] " .. name
	end
	return name
end

-- "Rare drop" line for an item, or nil when it is not worth a line under these settings.
function F.dropLine(info, s, lang)
	if not s.notify or F.classify(info, s) ~= "highlight" then
		return nil
	end
	if info.orb and not info.unique then
		return nil -- orbs glow, but a line per orb would spam the chat
	end
	local count = tonumber(info.count) or 1
	local body = (count > 1 and (count .. "x ") or "") .. F.label(info)
	if ChaosI18n and ChaosI18n.text then
		return ChaosI18n.text(lang, info.unique and "Unique drop: %s" or "Rare drop: %s", body)
	end
	return (info.unique and "Unique drop: " or "Rare drop: ") .. body
end

-- ---------------------------------------------------------------- rule counters and sounds
-- The filter's rules (the reasons an item glows), in priority order: the first matched rule with a sound plays it.
--   unique  a unique item            power  a legendary power (not on a unique)
--   rarity  gear at or above the "Glow on gear from" rarity (off when that is Off)
--   tier    gear with a modifier of the "Glow on a modifier of" tier or better (off when that is Off)
--   orb     an orb (currency that always glows)
-- An item can match several rules (a Legendary with a power counts for power and rarity). Counts are items: a stack
-- of 3 orbs adds 3.
F.RULES = {
	{key = "unique", name = "Uniques"},
	{key = "power", name = "Legendary powers"},
	{key = "rarity", name = "Rarity glow"},
	{key = "tier", name = "Modifier tier"},
	{key = "orb", name = "Orbs"}
}
-- alert sounds (client game_lootfilter/sounds/<file>.ogg, made by client/tools/gen_lootfilter_sounds.py); 0 = none
F.SOUNDS = {
	{key = "chime", name = "Chime"},
	{key = "bell", name = "Bell"},
	{key = "ping", name = "Ping"},
	{key = "drum", name = "Drum"},
	{key = "fanfare", name = "Fanfare"}
}
F.MAX_SOUND = 7 -- 3 bits per rule in the packed value

function F.ruleHits(info, s)
	local out = {}
	if info.unique then
		out[#out + 1] = "unique"
		return out
	end
	if info.power then
		out[#out + 1] = "power"
	end
	if info.category == "equipment" then
		local r = F.id(info.rarity)
		if (s.highlight or 0) > 0 and r >= s.highlight then
			out[#out + 1] = "rarity"
		end
		if (s.tier or 0) > 0 and (tonumber(info.bestTier) or 0) >= s.tier then
			out[#out + 1] = "tier"
		end
	end
	if info.orb then
		out[#out + 1] = "orb"
	end
	return out
end

-- {rule = items} of a list of item infos (one kill); rules that matched nothing are absent
function F.countHits(infos, s)
	local hits = {}
	for _, info in ipairs(infos or {}) do
		local n = math.max(1, math.floor(tonumber(info.count) or 1))
		for _, k in ipairs(F.ruleHits(info, s)) do
			hits[k] = (hits[k] or 0) + n
		end
	end
	return hits
end

local COUNTER_MAX = 2000000000 -- a storage value is an int32

function F.addCounts(counts, hits)
	for _, r in ipairs(F.RULES) do
		local n = tonumber(hits[r.key]) or 0
		if n > 0 then
			counts[r.key] = math.min(COUNTER_MAX, (tonumber(counts[r.key]) or 0) + n)
		end
	end
	return counts
end

-- every rule present (0 when nothing counted)
function F.counts(c)
	local out = {}
	for _, r in ipairs(F.RULES) do
		local v = tonumber(c and c[r.key]) or 0
		out[r.key] = v > 0 and math.floor(v) or 0
	end
	return out
end

function F.isRule(key)
	for _, r in ipairs(F.RULES) do
		if r.key == key then
			return true
		end
	end
	return false
end

-- sound settings: sound per rule (0 = none, 1..#F.SOUNDS), volume 0..100, mute all, show the counters in the hunt tracker
function F.soundDefaults()
	return {rules = {unique = 5, power = 1, rarity = 0, tier = 0, orb = 0}, vol = 70, mute = false, hunt = true}
end

function F.sanitizeSound(t)
	local d = F.soundDefaults()
	if type(t) ~= "table" then
		return d
	end
	local out = {rules = {}, vol = d.vol, mute = bool(t.mute, d.mute), hunt = bool(t.hunt, d.hunt)}
	local rules = type(t.rules) == "table" and t.rules or {}
	for _, r in ipairs(F.RULES) do
		local v = tonumber(rules[r.key])
		if not v or v ~= v then
			out.rules[r.key] = d.rules[r.key]
		else
			v = math.floor(v)
			out.rules[r.key] = (v >= 0 and v <= #F.SOUNDS) and v or 0
		end
	end
	local vol = tonumber(t.vol)
	if vol and vol == vol then
		out.vol = math.max(0, math.min(100, math.floor(vol)))
	end
	return out
end

-- bits: the rules' sounds 3 bits each (F.RULES order) 0-14, volume 15-21, mute 22, hunt 23
function F.packSound(t)
	t = F.sanitizeSound(t)
	local v, mul = 0, 1
	for _, r in ipairs(F.RULES) do
		v = v + t.rules[r.key] * mul
		mul = mul * 8
	end
	v = v + t.vol * 32768
	if t.mute then
		v = v + 4194304
	end
	if t.hunt then
		v = v + 8388608
	end
	return v
end

function F.unpackSound(v)
	v = tonumber(v)
	if not v or v < 0 or v ~= v then
		return F.soundDefaults()
	end
	v = math.floor(v)
	local out = {rules = {}}
	local mul = 1
	for _, r in ipairs(F.RULES) do
		out.rules[r.key] = math.floor(v / mul) % 8
		mul = mul * 8
	end
	out.vol = math.floor(v / 32768) % 128
	out.mute = math.floor(v / 4194304) % 2 == 1
	out.hunt = math.floor(v / 8388608) % 2 == 1
	return F.sanitizeSound(out)
end

-- the sound a kill plays: the first rule (F.RULES order) that matched and has a sound; nil when muted or silent
function F.pickSound(hits, snd)
	if not snd or snd.mute or (tonumber(snd.vol) or 0) <= 0 then
		return nil
	end
	for _, r in ipairs(F.RULES) do
		local id = tonumber(snd.rules and snd.rules[r.key]) or 0
		if (tonumber(hits and hits[r.key]) or 0) > 0 and id > 0 and F.SOUNDS[id] then
			return F.SOUNDS[id].key, r.key
		end
	end
	return nil
end

-- reset: scope "session" | "total" | "all", rule nil = every rule. Returns the rules whose counters were cleared
function F.resetPlan(scope, rule)
	if scope ~= "session" and scope ~= "total" and scope ~= "all" then
		return nil
	end
	if rule ~= nil and rule ~= "" and not F.isRule(rule) then
		return nil
	end
	local rules = {}
	for _, r in ipairs(F.RULES) do
		if rule == nil or rule == "" or rule == r.key then
			rules[#rules + 1] = r.key
		end
	end
	return {session = scope ~= "total", total = scope ~= "session", rules = rules}
end

-- ---------------------------------------------------------------- the monster icon of a loot row
-- data/XML/shaders.xml text -> {[id] = name} (the client knows a shader by its name; the engine's Lua has no lookup)
function F.parseShaders(xml)
	local out = {}
	if type(xml) ~= "string" then
		return out
	end
	for tag in xml:gmatch("<shader%s[^>]*>") do
		local id = tonumber(tag:match('%sid%s*=%s*"(%d+)"'))
		local name = tag:match('%sname%s*=%s*"([^"]*)"')
		if id and name and name ~= "" then
			out[id] = name
		end
	end
	return out
end

-- the look of a killed monster for the client's UICreature (outfit table names), from Creature:getOutfit()
-- (or MonsterType:getOutfit()); nil when it has none. `fallback` is used when `o` has neither a look type nor an item look.
-- Item looks (lookTypeEx) go as auxType; mounts are left out (the icon is item sized); a tier shader goes by name.
function F.look(o, shaderNames, fallback)
	local function n(v, max)
		v = math.floor(tonumber(v) or 0)
		if v ~= v or v < 0 or v > max then
			return 0
		end
		return v
	end
	if type(o) ~= "table" or (n(o.lookType, 65535) == 0 and n(o.lookTypeEx, 65535) == 0) then
		if fallback ~= nil then
			return F.look(fallback, shaderNames)
		end
		return nil
	end
	local t = {type = n(o.lookType, 65535), head = n(o.lookHead, 255), body = n(o.lookBody, 255),
		legs = n(o.lookLegs, 255), feet = n(o.lookFeet, 255), addons = n(o.lookAddons, 3)}
	local aux = n(o.lookTypeEx, 65535)
	if aux > 0 then
		t.type, t.auxType = 0, aux
	end
	local shader = n(o.lookShader, 65535)
	if shader > 0 and type(shaderNames) == "table" and shaderNames[shader] then
		t.shader = shaderNames[shader]
	end
	return t
end

return F
