-- Cinders Forge, loot in bulk (O1084): what a loot plan does to the gold of an hour, by the server's own rules
-- (server/data/scripts/chaos/forge_loot_core.lua). Run from server/. Input: the text of a forge_loot_config.lua, a line "--PRICES--",
-- then "id price" lines. Output, tab separated: fault MONSTER ID CODE VALUE | sum MONSTER LEVEL BOSS GOLD SHARE HOUR | unit MONSTER ID GOLD
-- (the gold of a row when the item sells for 1) | level NAME LEVEL BOSS LOOK (with the argument "levels": the pool, no input read)
dofile("data/scripts/chaos/forge_loot_core.lua")
local K = ChaosForgeLootCore
local f = assert(io.open("tools/spawn_tuning.json"))
local ctx = K.context(f:read("*a"))
f:close()
local known = K.levels(dofile("data/scripts/chaos/bounty_pool.lua"), ctx.pace, ctx.paceCfg)
local out = {}
local function line(...)
	local t = {...}
	for i = 1, #t do
		t[i] = tostring(t[i])
	end
	out[#out + 1] = table.concat(t, "\t")
end
if arg[1] == "levels" then
	local pool = dofile("data/scripts/chaos/bounty_pool.lua")
	for _, kind in ipairs({"hunt", "bosses"}) do
		for _, e in ipairs(pool[kind]) do
			local k = known[e.name:lower()]
			line("level", e.name, k.level, k.boss, e.look or 0)
		end
	end
else
	local text = io.read("*a")
	local cut = text:find("--PRICES--", 1, true)
	local cfg = assert((loadstring or load)(text:sub(1, cut - 1)))()
	local prices = {}
	for id, p in text:sub(cut):gmatch("(%d+) (%d+)") do
		prices[tonumber(id)] = tonumber(p)
	end
	local faults, sums = K.faults(cfg, ctx, function(id) return prices[id] end, known, function(mon, id, gold) line("unit", mon, id, gold) end)
	for _, e in ipairs(faults) do
		line("fault", e[1], e[2], e[3], e[4] or "")
	end
	for name, s in pairs(sums) do
		line("sum", name, s.level, s.boss, s.gold, s.share, s.hour)
	end
end
table.sort(out)
print(table.concat(out, "\n"))
