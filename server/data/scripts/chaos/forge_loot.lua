-- Loot handed out in the Forge (O1084, forge_loot_config.lua): at startup each row is added to its monster type with
-- MonsterType:addLoot, as gear_sets.lua and item_packs.lua do, so no monster file changes. A row whose item the recorded client pair
-- does not have waits; a missing monster or item is said once and skipped. No opcode, no storage key, no table.
-- Lua 5.1 / LuaJIT. Assumed engine API (TFS 1.4): GlobalEvent, MonsterType, ItemType, Loot.
if not ChaosForgeLootCore then
	dofile("data/scripts/chaos/forge_loot_core.lua")
end
ChaosForgeLoot = ChaosForgeLoot or {}
local M = ChaosForgeLoot

-- {first id, last id, client pair} of the item sets that came with a pair
function M.pairList()
	local out = {}
	for _, name in ipairs({"chaos_loot_icons_ids", "chaos_loot_icons2_ids"}) do
		local ok, t = pcall(dofile, "data/lib/" .. name .. ".lua")
		if ok and type(t) == "table" and t.first then
			out[#out + 1] = {t.first, t.last, t.PAIR}
		end
	end
	return out
end

function M.rows()
	local packs = ChaosItemPacks or dofile("data/lib/chaos_item_packs.lua")
	return ChaosForgeLootCore.rows(dofile("data/scripts/chaos/forge_loot_config.lua"), packs.recorded or 0, M.pairList())
end

-- once per server run; returns added, skipped
function M.addAll(rows)
	if M.done then
		return 0, 0
	end
	M.done = true
	local added, skipped, said = 0, 0, {}
	for _, row in ipairs(rows or M.rows()) do
		local mt, it = MonsterType(row[1]), ItemType(row[2])
		local ok = false
		if mt and it and it:getId() == row[2] then
			local loot = Loot()
			loot:setId(row[2])
			loot:setChance(row[3])
			loot:setMaxCount(row[4])
			ok = mt:addLoot(loot) and true or false
		else
			local why = mt and ("no item " .. row[2]) or ("no monster " .. row[1])
			if not said[why] then
				said[why] = true
				print("[Chaos forge loot] skipped: " .. why)
			end
		end
		if ok then
			added = added + 1
		else
			skipped = skipped + 1
		end
	end
	return added, skipped
end

local startup = GlobalEvent("ChaosForgeLoot")
function startup.onStartup()
	local added, skipped = M.addAll()
	if added + skipped > 0 then
		print(string.format("[Chaos forge loot] %d loot rows added to the monster types (%d skipped)", added, skipped))
	end
	return true
end
startup:register()
