-- The rules of the loot handed out in the Forge (O1084; forge_loot_config.lua). Pure logic, no engine calls: what a row may be, what a
-- monster's rows add to the gold of an hour of hunting, which rows the client pair of the server can show. Read by forge_loot.lua, the
-- test and the Forge itself (tools/forge/lootplan.lua). Lua 5.1 / LuaJIT and 5.3.
ChaosForgeLootCore = {}
local K = ChaosForgeLootCore

local function lin(points, x)
	local last = points[1]
	if x <= last[1] then
		return last[2]
	end
	for i = 2, #points do
		local p = points[i]
		if x <= p[1] then
			return last[2] + (p[2] - last[2]) * (x - last[1]) / (p[1] - last[1])
		end
		last = p
	end
	return last[2]
end
K.lin = lin

-- the pool of bounty_pool.lua by lower case name: {level, scaled, boss}
function K.levels(pool, pace, paceCfg)
	local out = {}
	for _, kind in ipairs({"bosses", "hunt"}) do
		for _, e in ipairs(pool[kind] or {}) do
			local level, scaled = pace.entryLevel(paceCfg, e)
			out[e.name:lower()] = {level = level, scaled = scaled, boss = kind == "bosses"}
		end
	end
	return out
end

-- what one monster is worth in the sums. ctx = {pace, paceCfg, kills = {base, scaled}, curve}
function K.pace(ctx, level, scaled, boss)
	local f = ctx.pace.factors(ctx.paceCfg, level, scaled)
	return {
		kills = boss and 1 or lin(scaled and ctx.kills.scaled or ctx.kills.base, level),
		notable = f.notable, -- the share of the rare drops the corpse keeps
		plain = math.min(1, f.loot * f.coins), -- and of the value of the common ones
		hour = lin(ctx.curve, level)
	}
end

-- the gold a row adds in an hour of killing that monster (one kill for a boss). worth: what an NPC pays for one, the average roll in it
function K.gold(p, chance, most, worth, notableChance)
	local keep = chance <= (notableChance or 1000) and p.notable or p.plain
	return p.kills * chance / 100000 * (1 + most) / 2 * worth * keep
end

-- what an average copy sells for: a piece of gear rolls a rarity and an item level (data/lib/chaos_item_prices.lua), the rest does not
function K.worth(ctx, price, level, gear)
	return gear and price * ctx.rarity * (1 + math.min(ctx.itemLevel.max, lin(ctx.itemLevel.curve, level)) / 200) or price
end

-- faults of a config: {{monster, id or 0, code, value}, ...} and the sums by monster. price(id) nil: nobody buys it.
-- known: nil or the levels of K.levels. each(monster, id, gold of the row at a price of 1): optional
function K.faults(cfg, ctx, price, known, each)
	local out, seen, sums = {}, {}, {}
	local function add(mon, id, code, value)
		out[#out + 1] = {mon, id, code, value}
	end
	for _, r in ipairs(cfg.rows or {}) do
		local name = type(r.monster) == "string" and r.monster or "?"
		local key = name:lower()
		if seen[key] then
			add(name, 0, "twice")
		end
		seen[key] = true
		local at = known and known[key]
		local level = at and at.level or r.level
		if type(level) ~= "number" or level < 1 then
			add(name, 0, "level")
			level = 1
		end
		local boss = at and at.boss or r.boss == true
		local p = K.pace(ctx, level, not at or at.scaled, boss)
		if #(r.items or {}) == 0 or #r.items > cfg.maxItems then
			add(name, 0, "many", cfg.maxItems)
		end
		local ids, total = {}, 0
		for _, it in ipairs(r.items or {}) do
			local id, chance, most = it[1], it[2], it[3] or 1
			if ids[id] then
				add(name, id, "again")
			end
			ids[id] = true
			if type(chance) ~= "number" or chance ~= math.floor(chance) or chance < cfg.minChance or chance > 100000 then
				add(name, id, "chance", cfg.minChance)
			elseif type(most) ~= "number" or most ~= math.floor(most) or most < 1 or most > 100 then
				add(name, id, "count")
			else
				local one = K.gold(p, chance, most, K.worth(ctx, 1, level, it[4] == "gear"), ctx.notableChance)
				if each then
					each(name, id, one)
				end
				if not price(id) then
					add(name, id, "price")
				else
					total = total + one * price(id)
				end
			end
		end
		local share = total / p.hour * 100
		sums[name] = {level = level, boss = boss, gold = total, share = share, hour = p.hour, kills = p.kills}
		if share > cfg.maxShare then
			add(name, 0, "gold", share)
		end
	end
	return out, sums
end

-- the rows this server can hand out: {{monster, id, chance, most}, ...}. pairs = {{first, last, pair}, ...}: the ids of a client pair
function K.rows(cfg, recorded, pairList)
	local out = {}
	if not cfg.enabled then
		return out
	end
	for _, r in ipairs(cfg.rows or {}) do
		for _, it in ipairs(r.items or {}) do
			local shown = true
			for _, p in ipairs(pairList or {}) do
				if it[1] >= p[1] and it[1] <= p[2] and recorded < p[3] then
					shown = false
				end
			end
			if shown then
				out[#out + 1] = {r.monster, it[1], it[2], it[3] or 1}
			end
		end
	end
	return out
end

-- the inputs from the repository's own files, run from server/; killsText: tools/spawn_tuning.json
function K.context(killsText)
	if not ChaosPaceCore then
		dofile("data/scripts/chaos/pace_core.lua")
	end
	local cfg = dofile("data/scripts/chaos/pace_config.lua")
	local kills = {}
	local block = killsText:match('"paceKillsPerHour"%s*:%s*(%b{})')
	for _, k in ipairs({"base", "scaled"}) do
		kills[k] = {}
		for a, b in block:match('"' .. k .. '"%s*:%s*(%b[])'):gmatch("%[%s*([%d%.]+)%s*,%s*([%d%.]+)%s*%]") do
			table.insert(kills[k], {tonumber(a), tonumber(b)})
		end
	end
	-- the average rarity roll of a dropped piece of gear (tools/gen_item_prices.py expected_rarity_mult)
	local gear, mult = dofile("data/scripts/chaos/loot_config.lua").gear, dofile("data/lib/chaos_item_prices_data.lua").rarityMult
	local left, rarity = gear.stockRollChance / 100, 1
	for i, c in ipairs(gear.stockChances) do
		local hit = left * math.floor(c) / 100
		rarity, left = rarity + hit * (mult[i] - 1), left - hit
	end
	return {pace = ChaosPaceCore, paceCfg = cfg, kills = kills, curve = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting,
		notableChance = (cfg.lootLevel or {}).notableChance, rarity = rarity,
		itemLevel = (ChaosItemMods or dofile("data/lib/chaos_item_mods.lua") or ChaosItemMods).config.itemLevel}
end

return K
