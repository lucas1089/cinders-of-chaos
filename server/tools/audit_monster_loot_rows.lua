-- The run-time half of tools/audit_monster_loot.py (server/README.md "Monster loot audit (O1046)"): prints, from the repository
-- alone, the loot rows the startup scripts add with MonsterType:addLoot (class_loot.lua, jewelry.lua, fist_weapons.lua,
-- weapons800.lua, gear_sets.lua, item_packs.lua, forge_loot.lua), the hunting level and the notable share the engine keeps (pace_core.lua
-- P.entryLevel, P.factors) of every pool monster, the stock rarity roll and the hunting level's rarity roll of loot_config.lua.
-- Run from server/:  luajit tools/audit_monster_loot_rows.lua
-- Output lines (tab separated):  row SOURCE MONSTER ID CHANCE  |  pool MONSTER LEVEL SCALED NOTABLE  |
-- stock ROLLCHANCE C1 C2 ...  |  levelrarity LEGENDARYSHARE LEVEL:PERCENT ...
-- Lua 5.1 / LuaJIT and 5.3.
local pool = dofile("data/scripts/chaos/bounty_pool.lua")
local paceCfg = dofile("data/scripts/chaos/pace_config.lua")
local okPC = pcall(dofile, "data/scripts/chaos/pace_core.lua")
local PC = okPC and ChaosPaceCore or nil
local function levelOf(e)
	if PC and PC.entryLevel then
		local ok, l = pcall(PC.entryLevel, paceCfg, e)
		if ok and tonumber(l) then
			return l
		end
	end
	return tonumber(e.level) or 1
end

local lines = {}
local function rows(src, list)
	for _, r in ipairs(list or {}) do
		lines[#lines + 1] = table.concat({"row", src, r[1], r[2], r[3]}, "\t")
	end
end
local function try(src, fn)
	local ok, err = pcall(fn)
	if not ok then
		io.stderr:write(src .. ": " .. tostring(err) .. "\n")
	end
end

try("class", function() rows("class", dofile("data/lib/chaos_class_loot.lua").lootRows(pool, levelOf)) end)
try("jewelry", function() rows("jewelry", dofile("data/lib/chaos_jewelry.lua").lootRows(pool, levelOf)) end)
try("fist", function()
	dofile("data/lib/chaos_fist_weapons.lua")
	rows("fist", ChaosFistWeapons.loot)
end)
try("weapons800", function() rows("weapons800", dofile("data/lib/chaos_weapons800.lua").loot) end)
try("gearsets", function()
	ChaosGearSets = ChaosGearSets or dofile("data/lib/chaos_gear_sets.lua")
	if ChaosGearSets.PAIR28 then
		rows("gearsets", ChaosGearSets.lootRows())
	end
end)
try("packs", function()
	local P = dofile("data/lib/chaos_item_packs.lua")
	if P.PAIR100 then
		rows("packs", P.lootRows(P.huntMonsters(pool), P.bosses(pool, P.gearSetBosses(ChaosGearSets))))
	end
end)

try("forge", function()
	local list = {}
	for _, r in ipairs(dofile("data/scripts/chaos/forge_loot_core.lua").rows(dofile("data/scripts/chaos/forge_loot_config.lua"), math.huge)) do
		list[#list + 1] = r
	end
	rows("forge", list)
end)

-- a Rare+ drop is a notable drop (P.levelPlan): the engine keeps P.factors(...).notable of it, max(loot, smooth notable)
try("pool", function()
	for _, e in ipairs(pool.hunt or {}) do
		local level, scaled = levelOf(e), false
		if PC and PC.entryLevel then
			level, scaled = PC.entryLevel(paceCfg, e)
		end
		local keep = PC and PC.factors and PC.factors(paceCfg, level, scaled, false).notable or 1
		lines[#lines + 1] = table.concat({"pool", e.name, level, scaled and 1 or 0, keep}, "\t")
	end
end)
local g = dofile("data/scripts/chaos/loot_config.lua").gear
lines[#lines + 1] = "stock\t" .. g.stockRollChance .. "\t" .. table.concat(g.stockChances, "\t")
-- the hunting level's rarity roll (loot.lua L.levelRarityChance): legendaryShare, then the points {level, percent}
local lr = g.levelRarity or {}
local pts = {}
for _, p in ipairs(lr.points or {}) do
	pts[#pts + 1] = p[1] .. ":" .. p[2]
end
lines[#lines + 1] = "levelrarity\t" .. (tonumber(lr.legendaryShare) or 0) .. "\t" .. table.concat(pts, "\t")
io.write(table.concat(lines, "\n"), "\n")
