-- chaos_monster_loot.lua: adds loot rows {monster, item id, chance per 100000} to the monster types at startup, as item_packs.lua does,
-- so no monster file changes (O1104: brews.lua, vaultkeys.lua). Each name of `what` runs once per server run. Lua 5.1 / 5.3.
local M = {}
ChaosMonsterLootDone = ChaosMonsterLootDone or {}

-- returns added, skipped; a missing monster or item is said once
function M.add(what, rows)
	if ChaosMonsterLootDone[what] then
		return 0, 0
	end
	ChaosMonsterLootDone[what] = true
	local added, skipped, said = 0, 0, {}
	for _, row in ipairs(rows) do
		local mt, it = MonsterType(row[1]), ItemType(row[2])
		local ok = false
		if mt and it and it:getId() == row[2] then
			local loot = Loot()
			loot:setId(row[2])
			loot:setChance(row[3])
			loot:setMaxCount(1)
			ok = mt:addLoot(loot) and true or false
		else
			local why = mt and ("no item " .. row[2]) or ("no monster " .. row[1])
			if not said[why] then
				said[why] = true
				print("[Chaos " .. what .. "] skipped: " .. why)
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

return M
