-- Run from server/: luajit tools/wandering_paths_numbers.lua (or lua5.3)
-- The Wandering Paths' numbers for tools/wandering_paths_model.py (O964), one JSON object:
--   limit, levels, options (bits), and per level: the curve an hour, the gold option prices, the goblin and coffer gold,
--   the coins share, and per option set (bits 0, each option, every option) the expected path (P.expect) and the gold
--   rows of P.goldRow solo and for a party of gold_faucets_balance_config.lua `party`.
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/wandering_paths_config.lua")
dofile("data/scripts/chaos/wandering_paths_core.lua")
local P = ChaosWanderingPathsCore
local BC = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
local HUNT = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting
local gob = dofile("data/scripts/chaos/treasure_goblin_config.lua")
local wc = BC.wanderingPaths

local function enc(v)
	local t = type(v)
	if t == "table" then
		if #v > 0 or next(v) == nil then
			local out = {}
			for i = 1, #v do
				out[i] = enc(v[i])
			end
			return "[" .. table.concat(out, ",") .. "]"
		end
		local keys = {}
		for k in pairs(v) do
			keys[#keys + 1] = tostring(k)
		end
		table.sort(keys)
		local out = {}
		for _, k in ipairs(keys) do
			out[#out + 1] = string.format("%q:%s", k, enc(v[k]))
		end
		return "{" .. table.concat(out, ",") .. "}"
	elseif t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return "null"
		end
		if v == math.floor(v) and math.abs(v) < 1e15 then
			return string.format("%d", v)
		end
		return string.format("%.10g", v)
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "string" then
		return string.format("%q", v)
	end
	return "null"
end

local function hunt(L)
	return P.hunting(HUNT, L)
end

local all = 0
local sets = {{name = "plain", bits = 0, keys = {}}}
for _, k in ipairs(P.OPTIONS) do
	local b = cfg.options[k].bit
	all = all + b
	sets[#sets + 1] = {name = k, bits = b, keys = {k}}
end
sets[#sets + 1] = {name = "all", bits = all, keys = P.OPTIONS}

local levels = {}
for _, L in ipairs({400, 1000, 1500, 2000, 2500}) do
	local row = {level = L, hunt = hunt(L), coin = P.lerp(BC.coinShare, L),
		goblin = (gob.loot.gold.base + gob.loot.gold.perLevel * L) * BC.goblin.variantGold * BC.goblin.rollMean,
		coffer = P.cofferGold(cfg, HUNT, L), prices = {}, rerolls = {}, sets = {}}
	for _, k in ipairs(P.OPTIONS) do
		row.prices[k] = P.price(cfg, HUNT, k, L)
	end
	for n = 0, cfg.options.reroll.max - 1 do
		row.rerolls[#row.rerolls + 1] = P.price(cfg, HUNT, "reroll", L, n)
	end
	for _, s in ipairs(sets) do
		local e = P.expect(cfg, L, s.bits, wc.seeds)
		local price = 0
		for _, k in ipairs(s.keys) do
			price = price + row.prices[k]
		end
		local inp = {level = L, e = e, hunt = hunt, coin = row.coin, goblin = row.goblin, coffer = row.coffer,
			around = wc.around, share = wc.share, price = price}
		local gross = P.goldRow({level = L, e = e, hunt = hunt, coin = row.coin, goblin = row.goblin, coffer = row.coffer,
			around = wc.around, share = wc.share, price = 0})
		inp.party = 1
		local solo = P.goldRow(inp)
		inp.party = BC.party
		local party = P.goldRow(inp)
		row.sets[#row.sets + 1] = {name = s.name, bits = s.bits, price = price, e = e, gross = gross, solo = solo,
			party = party}
	end
	-- a whole reroll's path is a new seed: the mean path is the same, only the price is paid
	levels[#levels + 1] = row
end

-- O979: the survival side, per level: the tier, the top of the window and of the window a bought raise gives (the hunt's
-- level against the character's), every stack of the hit modifiers at its top value on the plain roll and on a harder one (P.hitStacks)
local survival = {}
for _, L in ipairs({400, 700, 1000, 1500, 2000, 2500}) do
	local t = P.tierOf(cfg, L)
	survival[#survival + 1] = {level = L, tier = t, top = cfg.window[2], raised = cfg.window[2] + cfg.options.raise.shift,
		plain = P.hitStacks(cfg, t, false), harder = P.hitStacks(cfg, t, true)}
end

print(enc({survival = survival, limit = BC.limit, party = BC.party, around = wc.around, share = wc.share, seeds = wc.seeds,
	minutes = cfg.minutes, options = P.OPTIONS, levels = levels,
	minutesOf = {raise = cfg.options.raise.minutes, addmod = cfg.options.addmod.minutes,
		harder = cfg.options.harder.minutes, reroll = cfg.options.reroll.minutes}}))
