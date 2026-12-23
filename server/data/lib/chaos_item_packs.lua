-- chaos_item_packs.lua: the 535 item pack icons of client pair 100 in the game, behind one gate (O866, O867). Loaded with
--     ChaosItemPacks = dofile("data/lib/chaos_item_packs.lua")
-- (data/scripts/chaos/item_packs.lua, data/scripts/chaos/loot.lua for the pack uniques, cursedchest.lua for the chest pieces).
-- Plain Lua, no engine calls at load (server/tests/item_packs_test.lua). Lua 5.1 / LuaJIT and 5.3.
-- Overview: server/README.md "Pack items in loot and uniques (O867)".
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 100 or more, read from the file at load (M.PAIR100). A client on
-- pair 99 or older has no items 45497-46031 and would draw a blank item, so below 100 nothing here gives one: no loot rows, no chest
-- piece, no tool action, and loot.lua skips the uniques that carry `pair = 100`. The install step (itempacks, install_item_packs.py)
-- waits for the same record (client_pair.py PAIR_ITEM_PACKS). The owner raises the record when pair 100 ships.
--
-- What it holds (data/lib/chaos_item_packs_gear.lua, generated from server/data/items/item_packs_gear.csv of tools/item_packs_gear.py):
-- every icon's gear kind, level, element, classes and numbers (the equipment sets' curves at its level) and its loot tier:
--   hunt    monster loot: every hunt monster of bounty_pool.lua whose level is near the piece's (`window`) gets a row; a monster
--           shares `monsterChance` (per 100000) over the hunt pieces near its level, at least `minChance` each. Containers, tools
--           and lights are hunt pieces too, at a plain level.
--   boss    boss loot: the bosses near the piece's level (bounty_pool.lua bosses and the boss sources of chaos_gear_sets.lua) share
--           `bossChance` over the boss pieces near them, at least two bosses per piece.
--   chest   a Cursed Chest that opens may add one piece of this tier near its level (`chest`).
--   unique  the 44 pack uniques: entries of chaos_unique_items.lua with pair = 100 (boss-only, bosses near their level).
-- The chaos loot layer rolls rarity, item level and modifiers for every one of them as for any gear drop.

local M = {}

M.PAIR = 100

-- the pair recorded in a config.lua text, or nil (the same reading as server/tools/client_pair.py parse)
function M.parsePair(text)
	if type(text) ~= "string" then
		return nil
	end
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*$") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*")
	return v and tonumber(v) or nil
end

-- the recorded pair of the server's config.lua (nil when it cannot be read: no engine, a test, a missing key)
function M.recordedPair(path)
	local f = io.open(path or "config.lua", "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	return M.parsePair(text)
end

M.recorded = M.recordedPair() or 0
-- the gate, read once at load; tests set it by hand
M.PAIR100 = M.recorded >= M.PAIR

-- does content that needs client pair `pair` show on this server (nil = any pair)
function M.pairAllows(pair)
	pair = tonumber(pair)
	if not pair then
		return true
	end
	if pair == M.PAIR then
		return M.PAIR100 == true
	end
	return M.recorded >= pair
end

local ok, data = pcall(dofile, "data/lib/chaos_item_packs_gear.lua")
M.items = ok and type(data) == "table" and data or {first = 49497, last = 50031, pieces = {}}

-- O1103: the staffs and armour of client pair 113 (tools/loot_icons2_gear.py) drop with the pack pieces and share their chances, so
-- a monster gives no more gear than before
function M.addPieces(extra)
	for _, p in ipairs(extra and extra.pieces or {}) do
		M.items.pieces[#M.items.pieces + 1] = p
		if M.byId then
			M.byId[p.id] = p
		end
	end
end
if M.recorded >= 113 then
	local ok2, extra = pcall(dofile, "data/lib/chaos_loot_icons2_gear.lua")
	M.addPieces(ok2 and extra or nil)
end

M.config = {
	-- monster loot: the total chance per kill (per 100000) a hunt monster shares over the hunt pieces near its level; no row under
	-- minChance. A piece is near when the monster's level is in [level x (1 - below), level x (1 + above) + aboveFlat].
	monsterChance = 400,
	minChance = 10,
	window = {below = 0.25, above = 0.5, aboveFlat = 20},
	-- boss loot: the total a boss shares over the boss pieces near it; a boss is near when its level is in [level x lo, level x hi],
	-- and every piece has at least `minBosses` (the closest ones)
	bossChance = 6000,
	bossWindow = {lo = 0.6, hi = 1.6},
	minBosses = 2,
	-- Cursed Chest: percent of opened chests that add one chest piece; the piece's level in [level x (1 - below), level x (1 + above)]
	chest = {chance = 25, below = 0.3, above = 0.2}
}

-- id -> piece
M.byId = {}
for _, p in ipairs(M.items.pieces or {}) do
	M.byId[p.id] = p
end

function M.piece(id)
	return M.byId[tonumber(id) or 0]
end

function M.isPack(id)
	id = tonumber(id) or 0
	return id >= (M.items.first or 0) and id <= (M.items.last or -1)
end

-- the pieces of a tier, in id order
function M.tier(tier)
	local out = {}
	for _, p in ipairs(M.items.pieces or {}) do
		if p.tier == tier then
			out[#out + 1] = p
		end
	end
	return out
end

local function near(p, level, w)
	return level >= p.level * (1 - w.below) and level <= p.level * (1 + w.above) + (w.aboveFlat or 0)
end

-- the hunt monsters {name, level} of a bounty pool table (bounty_pool.lua); the bosses: its bosses plus extra {name, level}
function M.huntMonsters(pool)
	local out = {}
	local seen = {}
	for _, m in ipairs(pool and pool.hunt or {}) do
		if m.name and not seen[m.name] then
			seen[m.name] = true
			out[#out + 1] = {m.name, tonumber(m.level) or 0}
		end
	end
	return out
end

function M.bosses(pool, extra)
	local out, seen = {}, {}
	local function add(name, level)
		if name and not seen[name] then
			seen[name] = true
			out[#out + 1] = {name, tonumber(level) or 0}
		end
	end
	for _, m in ipairs(pool and pool.bosses or {}) do
		add(m.name, m.level)
	end
	for _, b in ipairs(extra or {}) do
		add(b[1], b[2])
	end
	table.sort(out, function(a, b)
		if a[2] == b[2] then
			return a[1] < b[1]
		end
		return a[2] < b[2]
	end)
	return out
end

-- the boss sources of chaos_gear_sets.lua as {name, level}
function M.gearSetBosses(G)
	local out = {}
	if type(G) ~= "table" or type(G.sources) ~= "table" then
		return out
	end
	local keys = {}
	for k in pairs(G.sources) do
		keys[#keys + 1] = k
	end
	table.sort(keys)
	for _, k in ipairs(keys) do
		for _, b in ipairs(G.sources[k].bosses or {}) do
			out[#out + 1] = {b[1], b[2]}
		end
	end
	return out
end

-- the bosses a boss piece drops from: those in bossWindow of its level, at least minBosses (the closest)
function M.bossesFor(p, bosses, cfg)
	cfg = cfg or M.config
	local out = {}
	for _, b in ipairs(bosses) do
		if b[2] >= p.level * cfg.bossWindow.lo and b[2] <= p.level * cfg.bossWindow.hi then
			out[#out + 1] = b
		end
	end
	if #out < cfg.minBosses then
		local all = {}
		for i, b in ipairs(bosses) do
			all[i] = b
		end
		table.sort(all, function(a, b)
			local da, db = math.abs(a[2] - p.level), math.abs(b[2] - p.level)
			if da == db then
				return a[1] < b[1]
			end
			return da < db
		end)
		out = {}
		for i = 1, math.min(cfg.minBosses, #all) do
			out[i] = all[i]
		end
	end
	return out
end

-- the loot rows {monster, item id, chance per 100000}: hunt pieces on the hunt monsters, boss pieces on the bosses (the gate is the
-- caller's business). monsters / bosses: lists of {name, level}.
function M.lootRows(monsters, bosses, cfg)
	cfg = cfg or M.config
	local rows = {}
	local hunt = M.tier("hunt")
	local placed = {}
	for _, m in ipairs(monsters or {}) do
		local list = {}
		for _, p in ipairs(hunt) do
			if near(p, m[2], cfg.window) then
				list[#list + 1] = p
			end
		end
		if #list > 0 then
			local each = math.floor(cfg.monsterChance / #list)
			if each >= cfg.minChance then
				for _, p in ipairs(list) do
					rows[#rows + 1] = {m[1], p.id, each}
				end
			else
				-- more pieces than the share holds: minChance rows, monsterChance in all, the pieces placed least so far
				-- first and then the closest in level, so every piece of a crowded band drops somewhere
				table.sort(list, function(a, b)
					local pa, pb = placed[a.id] or 0, placed[b.id] or 0
					if pa ~= pb then
						return pa < pb
					end
					local da, db = math.abs(a.level - m[2]), math.abs(b.level - m[2])
					if da == db then
						return a.id < b.id
					end
					return da < db
				end)
				for i = 1, math.floor(cfg.monsterChance / cfg.minChance) do
					rows[#rows + 1] = {m[1], list[i].id, cfg.minChance}
					placed[list[i].id] = (placed[list[i].id] or 0) + 1
				end
			end
		end
	end
	local perBoss = {}
	local bossOrder = {}
	for _, p in ipairs(M.tier("boss")) do
		for _, b in ipairs(M.bossesFor(p, bosses or {}, cfg)) do
			if not perBoss[b[1]] then
				perBoss[b[1]] = {}
				bossOrder[#bossOrder + 1] = b[1]
			end
			local l = perBoss[b[1]]
			l[#l + 1] = p
		end
	end
	for _, name in ipairs(bossOrder) do
		local l = perBoss[name]
		local each = math.max(cfg.minChance, math.floor(cfg.bossChance / #l))
		for _, p in ipairs(l) do
			rows[#rows + 1] = {name, p.id, each}
		end
	end
	return rows
end

-- the chest pieces near a level, in id order
function M.chestPieces(level, cfg)
	cfg = cfg or M.config
	level = tonumber(level) or 0
	local out = {}
	for _, p in ipairs(M.tier("chest")) do
		if near(p, level, cfg.chest) then
			out[#out + 1] = p
		end
	end
	return out
end

-- one opened Cursed Chest of area level `level`: the id of the chest piece it adds, or nil. rnd(a, b) -> integer in [a, b].
function M.rollChest(level, rnd, cfg)
	cfg = cfg or M.config
	if not M.PAIR100 then
		return nil
	end
	local list = M.chestPieces(level, cfg)
	if #list == 0 or rnd(1, 100) > cfg.chest.chance then
		return nil
	end
	return list[rnd(1, #list)].id
end

-- the tool pieces that share a stock action: action name -> {ids}
function M.tools()
	local out = {}
	for _, p in ipairs(M.items.pieces or {}) do
		local action = type(p.use) == "string" and p.use:match("^tool:(%a+)$")
		if action then
			out[action] = out[action] or {}
			table.insert(out[action], p.id)
		end
	end
	return out
end

-- the stock tool functions (data/actions/lib/actions.lua of the base) a pack tool calls
M.toolFunction = {rope = "onUseRope", shovel = "onUseShovel", pick = "onUsePick", machete = "onUseMachete",
	scythe = "onUseScythe", crowbar = "onUseCrowbar"}

return M
