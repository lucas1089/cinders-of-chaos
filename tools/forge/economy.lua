-- Cinders Forge, the economy simulator (O1153): the gold of an hour by level, by the server's own models, of the tree this runs in.
-- Run from a server/ folder: economy.lua LATE.lua, where LATE.lua is loot_bands.py's table of our own monsters for this tree. Input, the
-- what-ifs, one a line, tab separated: price ID GOLD | chance ID TIMES | loot MONSTER TIMES | all TIMES.
-- Output, tab separated: hunt LEVEL GOLD | cfg LEVEL GOLD (hunt_gold_config.lua) | faucet GROUP LEVEL OWN KILLS RATIO NAME | limit N
-- tax SALE LISTING | item ID MONSTERS | monster NAME | missing WHAT NAME
local out = {}
local function line(...)
	local t = {...}
	for i = 1, #t do
		t[i] = tostring(t[i])
	end
	out[#out + 1] = table.concat(t, "\t")
end
local price, chance, times, all = {}, {}, {}, 1
for text in io.lines() do
	local k, a, b = text:match("^(%w+)\t([^\t]+)\t?([^\t]*)$")
	if k == "price" then
		price[tonumber(a)] = tonumber(b)
	elseif k == "chance" then
		chance[tonumber(a)] = tonumber(b)
	elseif k == "loot" then
		times[a:lower()] = tonumber(b)
	elseif k == "all" then
		all = tonumber(a)
	end
end

ChaosLootModelLib = true
local L = dofile("tools/loot_model.lua")
local ctx = L.load({late = dofile(arg[1])})
local prices = dofile("data/lib/chaos_item_prices_data.lua").prices
local seen, hit = {}, {}
-- the curve is measured round its bands: a monster of a level between two of them is in no sum
local function counts(level)
	for _, band in ipairs(L.CURVE_BANDS) do
		local lo, hi = L.bandRange(band)
		if level >= lo and level <= hi then return true end
	end
	return false
end
for _, list in ipairs({ctx.data, ctx.late}) do
	for _, mon in ipairs(list) do
		local more = (times[mon.name:lower()] or 1) * all
		local used = counts(mon.level)
		if used then
			hit[mon.name:lower()] = true
			line("monster", mon.name)
		end
		local mine = {}
		for _, e in ipairs(mon.loot) do
			local id = e[1]
			if used and not mine[id] then
				mine[id], seen[id] = true, (seen[id] or 0) + 1
			end
			-- the base monsters' table keeps the price of the day it was made: the tree's own price counts
			if e[4] ~= "coin" and e[5] > 0 then
				e[5] = price[id] or prices[id] or e[5]
			end
			-- a chance over 100% becomes more of the drop: the model adds the entry again
			e[2] = e[2] * (chance[id] or 1) * more
		end
		for i = 1, #mon.loot do
			local e = mon.loot[i]
			while e[2] > 100000 do
				mon.loot[#mon.loot + 1] = {e[1], math.min(100000, e[2] - 100000), e[3], e[4], e[5]}
				e[2] = e[2] - 100000
				if e[2] > 100000 then
					mon.loot[#mon.loot][2] = 100000
				else
					e[2] = 100000
				end
			end
		end
	end
end
for id in pairs(price) do
	if not seen[id] then line("missing", "item", id) end
end
for id in pairs(chance) do
	if not seen[id] then line("missing", "item", id) end
end
for name in pairs(times) do
	if not hit[name] then line("missing", "monster", name) end
end
for id, n in pairs(seen) do
	line("item", id, n)
end

-- the items the Forge added to monsters (forge_loot_config.lua, O1084) are not in the models' tables: their gold an hour comes on top
local extra = {}
if io.open("data/scripts/chaos/forge_loot_core.lua") then
	dofile("data/scripts/chaos/forge_loot_core.lua")
	local K = ChaosForgeLootCore
	local f = assert(io.open("tools/spawn_tuning.json"))
	local fc = K.context(f:read("*a"))
	f:close()
	local cfg = dofile("data/scripts/chaos/forge_loot_config.lua")
	for _, r in ipairs(cfg.rows or {}) do
		for _, it in ipairs(r.items or {}) do
			it[2] = math.floor(math.min(100000, it[2] * (chance[it[1]] or 1) * (times[r.monster:lower()] or 1) * all))
		end
	end
	local _, sums = K.faults(cfg, fc, function(id) return price[id] or prices[id] or 0 end, K.levels(dofile("data/scripts/chaos/bounty_pool.lua"), fc.pace, fc.paceCfg))
	for name, s in pairs(sums) do
		if not s.boss then
			extra[name:lower()] = s.gold
		end
	end
end
for _, band in ipairs(L.CURVE_BANDS) do
	local lo, hi = L.bandRange(band)
	local w, add = 0, 0
	for _, list in ipairs({ctx.data, ctx.late}) do
		for _, mon in ipairs(list) do
			if mon.level >= lo and mon.level <= hi then
				w, add = w + mon.spawns, add + mon.spawns * (extra[mon.name:lower()] or 0)
			end
		end
	end
	line("hunt", band, L.band(ctx, band, nil, true).sale + add / math.max(1, w))
end
for _, p in ipairs(dofile("data/scripts/chaos/hunt_gold_config.lua").hunting) do
	line("cfg", p[1], p[2])
end

ChaosGoldFaucetsLib = true
local F = dofile("tools/gold_faucets_model.lua")
for _, r in ipairs(F.build()) do
	line("faucet", r.group, r.level, r.own, r.kills, r.ratio, r.name)
end
line("limit", dofile("data/scripts/chaos/gold_faucets_balance_config.lua").limit)
local m = dofile("data/scripts/chaos/market_config.lua")
line("tax", m.tax.gold, m.listingFee.pct)
print(table.concat(out, "\n"))
